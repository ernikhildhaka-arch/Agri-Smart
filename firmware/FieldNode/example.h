// Copy to secrets.h. Replace API_PATH and DEVICE_KEY with the lines from Add device.
#define WIFI_NAME "YOUR_WIFI"
#define WIFI_PASSWORD "YOUR_PASSWORD"
#define SERVER "http://192.168.1.20:8000"
#define API_PATH "/iot/api/REPLACE/readings/"
#define DEVICE_KEY "REPLACE"
#define SOIL_START 55 // Example only. Replace with validated thresholds.
#define SOIL_STOP 75
#define LAB_HTTP false  // true only on an isolated private test network
#define ROOT_CA ""      // PEM for your HTTPS server

// Opt in independently. The original analog inputs remain active for disabled probes.
#ifndef USE_ZTS3002
#define USE_ZTS3002 0  // 1 for ZTS-3002-TR-ECTHNPKPH-N01 on MAX3485
#define ZTS_ID 1
#define ZTS_BAUD 4800
#endif
#ifndef USE_A02YYUW
#define USE_A02YYUW 0  // 1 for UART ultrasonic, Serial Monitor changes to 9600
#define BED_MM 0       // Measure the sensor face to the dry bed before enabling
#define SPAN_MM 0      // Depth corresponding to 100% of the water chart
#endif
#ifndef USE_GPS
#define USE_GPS 0      // 1 for NEO-6M and GPS field matching, monitoring only
#define GPS_MARGIN_M 10 // Location uncertainty allowance, not a measured accuracy
#endif
