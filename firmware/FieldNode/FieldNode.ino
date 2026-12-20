// Classic ESP32 DevKit. Use only a protected, isolated low-voltage control input.
#include "Network.h"
#include "Sensors.h"

Sensors sensors;

constexpr int SOIL = 34, LEVEL = 35, RELAY = 26, PERMIT = 27;
constexpr bool ENABLE_OUTPUT = false;   // commission with an LED first
constexpr int ON_LEVEL = HIGH;          // requires external pull to OFF during reset
constexpr int DRY = 3200, WET = 1200, EMPTY = 450, FULL = 3000;
constexpr int START = SOIL_START, STOP = SOIL_STOP, WATER_LIMIT = 80;
constexpr uint32_t RUN_LIMIT = 60000, SOAK = 120000, LINK_LIMIT = 25000;
static_assert(START < STOP && STOP <= 100 && START >= 0 && DRY != WET && EMPTY != FULL, "Check calibration");
static_assert(!USE_GPS || !ENABLE_OUTPUT, "Portable GPS mode requires monitoring only");

struct Sample {
  float moisture, water;
  bool on;
  uint32_t ms, seq;
  const char *reason;
  field::Soil probe;
  int depthMM;
  double lat, lon;
  uint32_t fixAt;
};
QueueHandle_t pending;
volatile uint32_t lastAck = 0;
bool running = false, tripped = false, armed = false;
uint32_t started, stopped, lastTick, lastReport, accumulated, sequence;
const char *reason = "disabled";

void uploader(void *) {
  for (;;) {
    Sample s;
    if (xQueueReceive(pending, &s, portMAX_DELAY) != pdTRUE) continue;
    if (USE_GPS && millis() - s.fixAt > 3500) continue;
    String body = "{\"sample_id\":\"" + bootId + "-" + String(s.seq) + "\"";
    if (s.moisture >= 0) body += ",\"soil_moisture\":" + String(s.moisture);
    if (s.water >= 0) body += ",\"water_level\":" + String(s.water);
    if (USE_A02YYUW && s.water >= 0)
      body += ",\"water_depth_cm\":" + String(s.depthMM / 10.0, 1);
    if (USE_ZTS3002 && s.moisture >= 0) {
      body += ",\"soil_temperature_c\":" + String(s.probe.temperature10 / 10.0, 1);
      body += ",\"ec_us_cm\":" + String(s.probe.ec);
      body += ",\"ph\":" + String(s.probe.ph10 / 10.0, 1);
      body += ",\"nitrogen\":" + String(s.probe.n);
      body += ",\"phosphorus\":" + String(s.probe.p);
      body += ",\"potassium\":" + String(s.probe.k);
      body += ",\"npk_unit\":\"mg/kg\",\"npk_source\":\"zts3002\"";
    }
    if (USE_GPS) {
      body += ",\"latitude\":" + String(s.lat, 7) + ",\"longitude\":" + String(s.lon, 7);
      body += ",\"accuracy_m\":" + String(GPS_MARGIN_M);
    }
    body += String(",\"pump_on\":") + (s.on ? "true" : "false");
    body += ",\"runtime_ms\":" + String(s.ms) + ",\"reason\":\"" + s.reason + "\"}";
    if (sendSample(body)) lastAck = millis();
    else Serial.println("Missing interval. Check WiFi, server and device key.");
  }
}

int readPercent(int pin, int zero, int hundred) {
  int raw = analogRead(pin);
  if (raw < 30 || raw > 4060 || raw < min(zero, hundred)-150 || raw > max(zero, hundred)+150) return -1;
  return constrain(map(raw, zero, hundred, 0, 100), 0, 100);
}

void setup() {
  digitalWrite(RELAY, !ON_LEVEL);
  pinMode(RELAY, OUTPUT);
  digitalWrite(RELAY, !ON_LEVEL);
  pinMode(PERMIT, INPUT_PULLUP);
  sensors.begin();
  pending = xQueueCreate(1, sizeof(Sample));
  if (!pending) while (true) delay(1000);
  connectNetwork();
  xTaskCreate(uploader, "telemetry", 12288, nullptr, 1, nullptr);
  lastTick = millis();
}

void loop() {
  uint32_t now = millis();
  sensors.poll(now);
  float soil = USE_ZTS3002
    ? (sensors.soilTime.check(now, 3000) ? sensors.soil.moisture10 / 10.0f : -1)
    : readPercent(SOIL, DRY, WET);
  float water = USE_A02YYUW
    ? (sensors.waterTime.check(now, 1000) ? sensors.depth.percent(SPAN_MM) : -1)
    : readPercent(LEVEL, EMPTY, FULL);
  bool located = !USE_GPS || sensors.fixTime.check(now, 3500);
  bool wasOn = running;
  if (running) accumulated += now - lastTick;
  lastTick = now;
  bool permit = digitalRead(PERMIT) == LOW;
  uint32_t ack = lastAck;
  bool link = WiFi.status() == WL_CONNECTED && ack && now - ack < LINK_LIMIT;
  if (!permit) { armed = true; tripped = false; }
  if (running && now - started >= RUN_LIMIT) tripped = true;
  running = false;
  if (!located || soil < 0 || water < 0) { reason = "fault"; armed = false; }
  else if (water >= WATER_LIMIT) reason = "water";
  else if (!ENABLE_OUTPUT) reason = "disabled";
  else if (tripped) reason = "timeout";
  else if (!link) { reason = "offline"; armed = false; }
  else if (!permit || !armed) reason = "interlock";
  else if (soil >= STOP) reason = "target";
  else if (!wasOn && stopped && now - stopped < SOAK) reason = "cooldown";
  else if (wasOn || soil < START) { running = true; reason = "dry"; }
  else reason = "idle";
  if (running && !wasOn) started = now;
  if (!running && wasOn) stopped = now;
  digitalWrite(RELAY, running ? ON_LEVEL : !ON_LEVEL);
  static bool reportedFault = true;
  bool fault = !located || soil < 0 || water < 0;
  // Allow the first Modbus round trip before reporting a startup fault.
  bool initial = !sequence && (!fault || (!USE_ZTS3002 && !USE_A02YYUW) || now >= 3000);
  bool interval = initial || now - lastReport >= 10000;
  if (located && (interval || wasOn != running || (fault != reportedFault && now - lastReport >= 1000))) {
    Sample s{soil, water, running, accumulated, ++sequence, reason, sensors.soil,
             sensors.depth.mm, sensors.gps.lat, sensors.gps.lon, sensors.fixTime.received};
    xQueueOverwrite(pending, &s);
    Serial.printf("ADC %d/%d soil %.1f%% field %.1f%% relay %d reason %s\n",
                  USE_ZTS3002 ? -1 : analogRead(SOIL), USE_A02YYUW ? -1 : analogRead(LEVEL),
                  soil, water, running, reason);
    if (USE_A02YYUW && water >= 0) Serial.printf("Distance %d mm, depth %d mm\n", sensors.depth.distance, s.depthMM);
    if (USE_ZTS3002 && soil < 0) Serial.println("Check Modbus ID, baud, wiring and register map.");
    if (USE_A02YYUW && water < 0) Serial.println("Check ultrasonic frames, clearance and bed calibration.");
    reportedFault = fault;
    accumulated = 0;
    lastReport = now;
  } else if (!located && now - lastReport >= 5000) {
    Serial.println("Waiting for a fresh GPS fix. Upload paused.");
    lastReport = now;
  }
  delay(50);
}
