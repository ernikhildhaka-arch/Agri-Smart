// Run with a host C++11 compiler. No Arduino or third-party libraries needed.
#include "../FieldNode/Protocols.h"
#include <assert.h>
#include <stdio.h>
using namespace field;

Frame sentence(GPS &gps, const char *body) {
  uint8_t sum = 0;
  for (const char *p = body; *p; ++p) sum ^= *p;
  char line[150];
  snprintf(line, sizeof line, "$%s*%02X", body, sum);
  for (const char *p = line; *p; ++p) gps.feed(*p);
  return gps.feed('\r');
}

int main() {
  uint8_t request[8];
  requestSoil(1, request);
  uint8_t expected[] = {1,3,0,0,0,7,4,8};
  assert(!memcmp(expected, request, sizeof expected));
  uint8_t frame[] = {1,3,14,2,146,255,155,3,232,0,56,0,75,0,28,0,90,167,204};
  Soil s;
  assert(decodeSoil(frame, sizeof frame, 1, s));
  assert(s.moisture10 == 658 && s.temperature10 == -101 && s.ph10 == 56);
  assert(s.ec == 1000 && s.n == 75 && s.p == 28 && s.k == 90);
  assert(!decodeSoil(frame, 18, 1, s));
  assert(!decodeSoil(frame, 19, 2, s));
  frame[3] = 5;
  assert(!decodeSoil(frame, 19, 1, s));
  uint16_t crc = crc16(frame, 17);
  frame[17] = crc & 255;
  frame[18] = crc >> 8;
  assert(!decodeSoil(frame, 19, 1, s)); // invalid moisture with correct CRC

  Depth d;
  auto echo = [&](int mm, int error) {
    d.feed(0xff, 500);
    d.feed(mm >> 8, 500);
    d.feed(mm & 255, 500);
    return d.feed((255 + (mm >> 8) + mm + error) & 255, 500);
  };
  assert(echo(440, 0) == Frame::good && d.mm == 60 && d.percent(100) == 60);
  assert(echo(500, 0) == Frame::good && d.mm == 0);
  assert(echo(380, 0) == Frame::good && d.percent(100) == 100);
  assert(echo(440, 1) == Frame::bad);
  assert(echo(20, 0) == Frame::bad && echo(650, 0) == Frame::bad);

  GPS g;
  const char *valid = "GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,";
  assert(sentence(g, valid) == Frame::good);
  assert(fabs(g.lat - 48.1173) < 1e-6 && fabs(g.lon - 11.5166667) < 1e-6);
  assert(sentence(g, valid) == Frame::pending); // frozen timestamp
  assert(sentence(g, "GNGGA,123520,1830.000,S,07342.000,W,2,06,1.0,0") == Frame::good);
  assert(fabs(g.lat + 18.5) < 1e-6 && fabs(g.lon + 73.7) < 1e-6);
  assert(sentence(g, "GPGGA,123521,,,,,0,00,99.99,") == Frame::bad);
  assert(sentence(g, "GPGGA,123522,1860.0,N,07342.0,E,1,08,1.2,") == Frame::bad);
  for (const char *p = "$GPGGA,123523,1830.0,N,07342.0,E,1,08,1.2,*zz"; *p; ++p) g.feed(*p);
  assert(g.feed('\n') == Frame::bad);
  Fresh fix;
  fix.update(Frame::good, 0xfffffffe);
  assert(fix.check(2, 5) && !fix.check(4, 5));
  fix.update(Frame::good, 50);
  fix.update(Frame::bad, 51);
  assert(!fix.check(52, 5));
  puts("ZTS-3002, A02YYUW, GPS and freshness checks passed");
}
