// Classic ESP32, four contact probes, optional supervised four-plant indexed drive.
#include "Network.h"
#include <Preferences.h>

constexpr int SOIL[] = {32, 33, 34, 35};
constexpr int DRY[] = {3200, 3200, 3200, 3200};
constexpr int WET[] = {1200, 1200, 1200, 1200};
constexpr int LEVEL[] = {13, 14, 18, 19};
constexpr int PIR = 23, FLOW_ALARM = 22, SCAN = 21;
constexpr bool HAS_LEVEL = false, HAS_PIR = false, HAS_FLOW_ALARM = false;
constexpr bool ENABLE_DRIVE = false;
constexpr int DRIVER_ENABLE = 26, ENCODER = 25, HOLD = 27, SAFE_TO_MOVE = 4;
constexpr uint32_t FOUR_PLANTS_TICKS = 400, MAX_MOVE_MS = 5000;
constexpr int ROW = 1;
volatile uint32_t ticks = 0;
Preferences prefs;
String payload, rowKey;
uint32_t batch, lastAttempt = 0;
bool moved = false;
void IRAM_ATTR pulse() { ++ticks; }

String flag(bool enabled, bool value) {
  if (!enabled) return "null";
  return value ? "true" : "false";
}

String snapshot() {
  String json = "{\"sample_id\":\"" + bootId + "-" + String(batch) + "\",\"scan\":{\"row\":" + String(ROW);
  json += ",\"batch\":" + String(batch) + ",\"movement\":" + flag(HAS_PIR, digitalRead(PIR) == HIGH);
  json += ",\"flow\":" + flag(HAS_FLOW_ALARM, digitalRead(FLOW_ALARM) == LOW) + ",\"plants\":[";
  for (int i=0; i<4; ++i) {
    int raw = analogRead(SOIL[i]);
    Serial.printf("Probe %d ADC %d\n", i+1, raw);
    if (raw < 30 || raw > 4060 || DRY[i] == WET[i] ||
        raw < min(DRY[i], WET[i])-150 || raw > max(DRY[i], WET[i])+150) {
      Serial.printf("Probe %d invalid, repeat stop\n", i+1);
      return "";
    }
    int moisture = constrain(map(raw, DRY[i], WET[i], 0, 100), 0, 100);
    if (i) json += ",";
    json += "{\"moisture\":" + String(moisture) + ",\"wet\":" + flag(HAS_LEVEL, digitalRead(LEVEL[i]) == LOW) + "}";
  }
  return json + "]}}";
}

void setup() {
  digitalWrite(DRIVER_ENABLE, LOW);
  pinMode(DRIVER_ENABLE, OUTPUT);
  digitalWrite(DRIVER_ENABLE, LOW);
  Serial.begin(115200);
  for (int pin : LEVEL) pinMode(pin, INPUT_PULLUP);
  for (int pin : {FLOW_ALARM, SCAN, ENCODER, HOLD, SAFE_TO_MOVE}) pinMode(pin, INPUT_PULLUP);
  pinMode(PIR, INPUT_PULLDOWN);
  attachInterrupt(digitalPinToInterrupt(ENCODER), pulse, RISING);
  prefs.begin("cane", false);
  rowKey = "row" + String(ROW);
  batch = prefs.getUInt(rowKey.c_str(), 1);
  connectNetwork();
  Serial.printf("Place probes at row %d stop %u, press SCAN.\n", ROW, batch);
}

void loop() {
  static bool released = false, advanceReady = false;
  if (digitalRead(SCAN) == HIGH) released = true;
  if (!payload.length() && released && digitalRead(SCAN) == LOW && (!ENABLE_DRIVE || !advanceReady)) {
    released = false;
    payload = snapshot();
    lastAttempt = millis() - 5000;
  }
  if (payload.length() && millis() - lastAttempt >= 5000) {
    lastAttempt = millis();
    if (sendSample(payload)) {
      payload = "";
      prefs.putUInt(rowKey.c_str(), ++batch);
      advanceReady = true;
      moved = false;
      Serial.println("Saved. Lift probes before advancing four plants.");
    }
  }
  // One segment per deliberate press. Release, open safety input or timeout cuts drive.
  if (ENABLE_DRIVE && advanceReady) {
    if (digitalRead(HOLD) == HIGH) moved = true;
    if (moved && digitalRead(HOLD) == LOW && digitalRead(SAFE_TO_MOVE) == LOW) {
      moved = false;
      ticks = 0;
      uint32_t start = millis();
      digitalWrite(DRIVER_ENABLE, HIGH);
      while (ticks < FOUR_PLANTS_TICKS && millis()-start < MAX_MOVE_MS &&
             digitalRead(HOLD) == LOW && digitalRead(SAFE_TO_MOVE) == LOW) delay(2);
      digitalWrite(DRIVER_ENABLE, LOW);
      advanceReady = false;
      released = false;
      Serial.println("Stopped. Verify position manually, lower probes, press SCAN.");
    }
  }
  delay(25);
}
