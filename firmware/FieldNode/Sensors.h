#pragma once
#include "Protocols.h"

// Older secrets.h files keep the original analog profile.
#ifndef USE_ZTS3002
#define USE_ZTS3002 0
#endif
#ifndef USE_A02YYUW
#define USE_A02YYUW 0
#endif
#ifndef USE_GPS
#define USE_GPS 0
#endif
#ifndef BED_MM
#define BED_MM 0
#endif
#ifndef SPAN_MM
#define SPAN_MM 0
#endif
#ifndef ZTS_ID
#define ZTS_ID 1
#endif
#ifndef ZTS_BAUD
#define ZTS_BAUD 4800
#endif
#ifndef GPS_MARGIN_M
#define GPS_MARGIN_M 10
#endif
static_assert(!USE_ZTS3002 || (ZTS_ID >= 1 && ZTS_ID <= 247 && ZTS_BAUD >= 1200), "Check Modbus settings");
static_assert(!USE_GPS || (GPS_MARGIN_M > 0 && GPS_MARGIN_M <= 10000), "Check GPS margin");
static_assert(!USE_A02YYUW || (BED_MM <= 4500 && SPAN_MM > 0 && BED_MM - SPAN_MM > 30),
              "Measure BED_MM and SPAN_MM, allowing more than 30 mm clearance above full water");

struct Sensors {
  field::GPS gps;
  field::Soil soil = {};
  field::Depth depth;
  field::Fresh soilTime, waterTime, fixTime;
  static constexpr int direction = 25;
  uint8_t reply[19];
  size_t received = 0;
  uint32_t requested = 0;
  bool waiting = false;

  void begin() {
    // UART0 RX is remapped after boot. USB TX debugging remains on GPIO1.
    if (USE_A02YYUW) Serial.begin(9600, SERIAL_8N1, 33, 1);
    else Serial.begin(115200);
    if (USE_GPS) Serial1.begin(9600, SERIAL_8N1, 32, 23);
    if (USE_ZTS3002) {
      pinMode(direction, OUTPUT);
      digitalWrite(direction, LOW);
      Serial2.begin(ZTS_BAUD, SERIAL_8N1, 16, 17);
    }
  }

  void pollSoil(uint32_t now) {
    if (waiting && now - requested >= 800) {
      waiting = false;
      soilTime.valid = false;
    }
    if (waiting) {
      while (Serial2.available() && received < sizeof reply)
        reply[received++] = Serial2.read();
      if (received == sizeof reply) {
        waiting = false;
        bool ok = field::decodeSoil(reply, received, ZTS_ID, soil);
        soilTime.update(ok ? field::Frame::good : field::Frame::bad, now);
      }
    }
    if (!waiting && now - requested >= 2000) {
      for (int i = 0; i < 256 && Serial2.available(); ++i) Serial2.read();
      uint8_t query[8];
      field::requestSoil(ZTS_ID, query);
      digitalWrite(direction, HIGH);
      delayMicroseconds(20);
      Serial2.write(query, sizeof query);
      Serial2.flush(true); // Finish TX before releasing the bus, preserve RX.
      digitalWrite(direction, LOW);
      requested = now;
      received = 0;
      waiting = true;
    }
  }

  void poll(uint32_t now) {
    if (USE_A02YYUW)
      for (int i = 0; i < 128 && Serial.available(); ++i)
        waterTime.update(depth.feed(Serial.read(), BED_MM), now);
    if (USE_GPS)
      for (int i = 0; i < 256 && Serial1.available(); ++i)
        fixTime.update(gps.feed(Serial1.read()), now);
    if (USE_ZTS3002) pollSoil(now);
  }
};
