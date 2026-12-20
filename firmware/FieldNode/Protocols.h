#pragma once
// Hardware-independent decoders. Tests replay wire data without an ESP32.
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

namespace field {
struct Soil {
  uint16_t moisture10, ec, ph10, n, p, k;
  int16_t temperature10;
};

inline uint16_t crc16(const uint8_t *data, size_t count) {
  uint16_t crc = 0xffff;
  while (count--) {
    crc ^= *data++;
    for (int bit = 0; bit < 8; ++bit)
      crc = (crc >> 1) ^ ((crc & 1) ? 0xa001 : 0);
  }
  return crc;
}

inline void requestSoil(uint8_t id, uint8_t *out) {
  const uint8_t read[] = {id, 3, 0, 0, 0, 7};
  memcpy(out, read, sizeof read);
  uint16_t crc = crc16(read, sizeof read);
  out[6] = crc & 255;
  out[7] = crc >> 8;
}

inline bool decodeSoil(const uint8_t *buf, size_t len, uint8_t id, Soil &result) {
  if (len != 19 || buf[0] != id || buf[1] != 3 || buf[2] != 14 ||
      crc16(buf, len) != 0) return false;
  uint16_t reg[7];
  for (int i = 0; i < 7; ++i)
    reg[i] = (uint16_t(buf[3 + i*2]) << 8) | buf[4 + i*2];
  int16_t temp = int16_t(reg[1]);
  if (reg[0] > 1000 || temp < -400 || temp > 800 || reg[2] > 20000 ||
      reg[3] < 30 || reg[3] > 90 || reg[4] > 2999 || reg[5] > 2999 || reg[6] > 2999)
    return false;
  result = {reg[0], reg[2], reg[3], reg[4], reg[5], reg[6], temp};
  return true;
}

enum class Frame { pending, good, bad };

struct Depth {
  uint8_t bytes[4] = {};
  uint8_t used = 0;
  int mm = 0, distance = 0;
  Frame feed(uint8_t c, int bed) {
    if (!used && c != 0xff) return Frame::pending;
    bytes[used++] = c;
    if (used < 4) return Frame::pending;
    used = 0;
    if (uint8_t(255 + bytes[1] + bytes[2]) != c) {
      // Retain a possible new header after a dropped byte.
      used = c == 255 ? 1 : 0;
      return Frame::bad;
    }
    distance = int(bytes[1])*256 + bytes[2];
    if (distance < 30 || distance > 4500 || distance > bed + 10) return Frame::bad;
    mm = distance < bed ? bed - distance : 0;
    return Frame::good;
  }
  float percent(int span) const {
    return mm >= span ? 100.0f : 100.0f * mm / span;
  }
};

inline bool decimal(const char *s, int digits) {
  int count = 0;
  while (*s >= '0' && *s <= '9') { ++count; ++s; }
  if (!count || (digits && count != digits)) return false;
  if (*s == '.') {
    ++s;
    if (!*s) return false;
    while (*s >= '0' && *s <= '9') ++s;
  }
  return !*s;
}

inline bool coordinate(const char *s, const char *hem, bool lat, double &out) {
  if (!decimal(s, lat ? 4 : 5) || strlen(hem) != 1 ||
      !strchr(lat ? "NS" : "EW", *hem)) return false;
  double raw = atof(s);
  int degrees = int(raw / 100);
  double minutes = raw - degrees * 100;
  if (minutes >= 60 || degrees + minutes/60 > (lat ? 90 : 180)) return false;
  out = (degrees + minutes/60) * ((*hem == 'S' || *hem == 'W') ? -1 : 1);
  return true;
}

struct GPS {
  char line[100] = {};
  size_t used = 0;
  double lat = 0, lon = 0, timeUTC = -1;

  Frame feed(char c) {
    if (c == '$') used = 0;
    if (!used && c != '$') return Frame::pending;
    if (used >= sizeof(line)-1) { used = 0; return Frame::bad; }
    if (c != '\r' && c != '\n') { line[used++] = c; return Frame::pending; }
    line[used] = 0;
    used = 0;
    if (strncmp(line, "$GPGGA,", 7) && strncmp(line, "$GNGGA,", 7)) return Frame::pending;
    char *end = strchr(line, '*');
    if (!end || strlen(end) != 3 || strspn(end+1, "0123456789ABCDEFabcdef") != 2)
      return Frame::bad;
    uint8_t sum = 0;
    for (char *p = line+1; p < end; ++p) sum ^= *p;
    if (sum != strtoul(end+1, nullptr, 16)) return Frame::bad;
    *end = 0;
    // Preserve empty fields. A missing coordinate must never shift later fields.
    char *fields[9] = {line};
    for (int i = 1; i < 9; ++i) {
      char *comma = strchr(fields[i-1], ',');
      if (!comma) return Frame::bad;
      *comma = 0;
      fields[i] = comma + 1;
    }
    char *comma = strchr(fields[8], ',');
    if (comma) *comma = 0;
    double x, y;
    if (!decimal(fields[1], 6) || strlen(fields[6]) != 1 || !strchr("1245", fields[6][0]) ||
        strlen(fields[7]) > 2 || !*fields[7] || strspn(fields[7],"0123456789") != strlen(fields[7]) ||
        atoi(fields[7]) < 4 || !decimal(fields[8], 0) || atof(fields[8]) <= 0 || atof(fields[8]) > 5 ||
        !coordinate(fields[2], fields[3], true, x) || !coordinate(fields[4], fields[5], false, y))
      return Frame::bad;
    double utc = atof(fields[1]);
    if (utc >= 240000 || int(utc/100)%100 >= 60 || int(utc)%100 >= 60) return Frame::bad;
    if (utc == timeUTC) return Frame::pending;
    timeUTC = utc;
    lat = x;
    lon = y;
    return Frame::good;
  }
};

struct Fresh {
  bool valid = false;
  uint32_t received = 0;
  void update(Frame status, uint32_t now) {
    if (status == Frame::pending) return;
    valid = status == Frame::good;
    received = now;
  }
  bool check(uint32_t now, uint32_t limit) {
    if (now - received > limit) valid = false;
    return valid;
  }
};
} // namespace field
