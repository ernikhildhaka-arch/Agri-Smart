# Agri Smart AI field setup

## Try the demo without hardware

Complete the [local installation](../README.md#run-locally-on-windows) first. If the development server is already running, go straight to the dashboard. Otherwise, run these commands in PowerShell from the project root.

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

1. [Sign in](http://127.0.0.1:8000/accounts/login/) and open **My Farm**. Add a farm and enter a current crop, such as sugarcane.
2. Open [IoT Monitoring](http://127.0.0.1:8000/iot/) and select **Add a field sensor or rover**. Choose the farm, name the zone and select **Demo · Irrigation**.
3. On the new device, select **Dry**, **Target** and **Standing water** in that order. Each button adds a fixed interval immediately. The timer does not advance between clicks.

| Action | Reported relay state | Time added | Running total |
| --- | --- | --- | --- |
| Dry | ON | 30 seconds | 00:00:30 |
| Target | OFF | 2 minutes | 00:02:30 |
| Standing water | OFF, with a high-water alert | 15 seconds | 00:02:45 |

The relay state describes the end of the interval. A sample can therefore show OFF and still include time spent running. Select **Normal** to clear current alerts. **Timeout** demonstrates a run-limit alert.

### Scan four plants at a time

1. Add a second device to the same farm and select **Demo · Four-plant rover**.
2. Select **Scan next 4 plants** twice. The first stop covers plants 1–4 in row 1. The second covers plants 5–8. Expand an earlier stop to compare readings.
3. Choose **Use moisture** on any plant to open the crop form. Review the sample date, moisture and soil type. Enter the remaining measurements from a soil test. Saved suggestions from a demo device carry a demo label.
4. Select **Download CSV** to export the full history for that device. Each rover stop produces four rows. The dashboard displays the latest 12 stops.

Keep simulated data separate from live measurements. A simulation can show an in-app bee or wasp alert. Browser notifications are reserved for live devices.

## Water history and alerts

On a new demo device, select **Normal**, then **Rising water** within five minutes. With the default settings the level increases from 10% to 22%. Select **Standing water** to see the high-water warning. The chart shows the measured percentage of the probe span, with the configured limit in orange. Select **Recent water readings** for exact times and values.

- Choose **1 hour**, **24 hours** or **7 days**. The horizontal axis spans the first and last samples in the selected period. Large histories use minimum and maximum values per time interval to preserve peaks. Net change equals the last value minus the first.
- Set **High field water alert** and **Rapid rise alert** under **My Farm → Edit**. The default high-water limit is 80% of probe span. The early warning compares the latest level with the lowest level in the previous five minutes. It triggers on a rise of at least 10 percentage points by default. A falling reading clears the early warning. High water takes priority.
- The dashboard evaluates limits as new readings arrive. These are example alert values. The ESP uses its own local relay settings. Editing a field cannot change the firmware or start a pump.
- The page polls every 15 seconds while visible. On supported browsers over HTTPS or localhost, **Enable browser alerts** requests permission for notifications about new or changed live alerts. Keep the tab open. Browsers may delay background updates, and brief events can occur between polls. The app provides no SMS or offline delivery.

## Portable devices and field matching

1. Create a separate farm record for each field. Set its current crop and soil type. The page identifies a rice field from the crop saved in that record. The soil model suggests a possible crop independently.
2. Without GPS, stop the controller, open **Change field or location settings**, choose the new field and save before sending readings. The chart and alerts follow the current field. The CSV retains the field ID and recorded crop for each sample. Readings that predate this feature use the original device assignment and have a blank crop history.
3. With a GPS-capable gateway, enter each field's centre latitude, longitude and matching radius in metres. Use small, non-overlapping circles within field boundaries. Enable **Match each upload by GPS** on the live device. Only enable this if the device can include a fresh position with every report.
4. Include numeric `latitude`, `longitude` and, if available, `accuracy_m` at the top level of the sample. The server accepts exactly one match among the owner's fields. The reported accuracy circle must fit inside it. Without an accuracy value the server uses the point alone. Missing, ambiguous or out-of-range positions return HTTP 400. The server stores the matched field, not the incoming GPS coordinates.

FieldNode can send a fresh GPS fix with each report. Keep GPS disabled for the supplied CaneRover sketch. Recheck the water reference height, soil placement and controller settings after every move.

## Remove a zone

Select **Remove zone** next to **Download CSV**. Check the device and farm name, stop any connected equipment locally, then export the history if needed. **Cancel** leaves the zone unchanged. **Permanently remove zone** revokes access and deletes all readings, scans and alerts for this device, including samples from earlier placements. Other devices and farms remain available. Removing a zone cannot directly stop equipment.

## Soil sample and fertilizer planning

Send nitrogen, phosphorus, potassium, nutrient units, pH and soil moisture in the same irrigation sample to enable automatic ranking. Use a calibrated instrument or laboratory results. A water-only report leaves the last soil sample visible with its timestamp. Once a live soil sample is over 45 seconds old, the automatic suggestion is withheld until another fresh sample arrives.

| Input | Format |
| --- | --- |
| `nitrogen`, `phosphorus`, `potassium` | Non-negative numeric measurements on the same reporting basis |
| `npk_unit` | `mg/kg`, `ppm` or `kg/ha`. Values pass through unchanged. |
| `ph`, `soil_moisture`, `water_level` | pH from 0 to 14 and percentages from 0 to 100 |
| `soil_temperature_c`, `ec_us_cm` | Soil temperature in °C and conductivity in µS/cm, separate from air measurements |
| `npk_source` | FieldNode marks ZTS-3002 estimates as `zts3002` with all three nutrients |
| `water_depth_cm` | Physical depth in centimetres, paired with calibrated `water_level`. Hover over a plot point or open Recent water readings for depth |
| `soil_type` or `texture` | A reported texture name or measured sand, silt and clay percentages totalling 100. Omit both to use the farm profile. |
| `ratings` | Optional soil-test interpretations for individual nutrients. Accepted values are `low`, `adequate` and `high`. |

The app calculates the texture class from particle fractions using the [USDA Soil Survey Manual](https://www.nrcs.usda.gov/sites/default/files/2022-09/SSM-ch3.pdf#page=40). A moisture reading alone cannot supply these fractions. The [crop experiment](INDIA_DATA.md) uses a dataset with unverified units and limited texture categories. The soil-only model performed poorly. Its ranking must not determine fertilizer rates or irrigation settings.

The panel distinguishes the crop on the farm from a suggested crop. For transplanted lowland rice, the [Tamil Nadu Agricultural University nutrient guide](https://www.agritech.tnau.ac.in/agriculture/agri_cropproduction_cereals_rice_tranpudlow_mainfield_nutrient_mgmt_inorganic.html) describes soil-test-based planning and split applications. The app uses supplied test ratings to flag nutrients for review. Confirm specific products and doses through a [local soil test](https://soilhealth.dac.gov.in/files/Manual/14072023Manual_Class_9_10.pdf) and agricultural extension advice.

## Plant and insect observations

Use the rover endpoint for groups of four plants from a cart or a future drone camera system. Every plant needs at least one observation. Omit moisture for an image-only inspection. Missing readings remain unknown. A **Needs inspection** label flags an out-of-range moisture reading, standing water or a reported pest or disease. **No visual flags** only reflects the supplied checks.

An observer or external detector can provide `insect` as `bee`, `swarm`, `wasp`, `hornet`, `danger`, `unknown` or `none`. Put it inside a plant record for a rover or at the top level for a fixed station. A live rover also supports manual entries under **Save visual check**. Review the row and plant number before acknowledging an alert. An acknowledgement records that someone saw the report. It cannot establish that the area is safe. See [NIOSH outdoor worker guidance](https://www.cdc.gov/niosh/outdoor-workers/about/insects-and-scorpions.html).

Motion sensors and the optional leaf classifier cannot identify insects. The integration accepts observations from external systems. It does not implement drone flight, autonomous navigation or insect recognition.

## Hardware compatibility and safety

These reference sketches target a **classic ESP32 DevKit (ESP32-WROOM)**. They are separate programs for a fixed irrigation node and a mobile rover. Simultaneous operation requires two controllers. Do not flash an ESP8266, ESP32-C3 or ESP32-S3 with these pin assignments. Confirm the exact board, sensor output voltage, calibration, motor controller, relay polarity and power ratings first.

**Disconnect all pumps and traction motors for first power-up.** A pin at the wrong polarity can energize a relay even in monitoring mode. Use only 3.3 V compatible signals at ESP inputs. Never drive a pump, motor or bare relay coil from a GPIO. Have a qualified electrician provide a correctly rated isolated motor starter, overload and independent source dry-run protection, an emergency disconnect and a fail-off circuit during reset or power loss. The field probe does not detect an empty supply tank. Keep a separate hardwired stop independent of firmware and Wi-Fi. Do not operate unattended. See the [ESP32 datasheet](https://www.espressif.com/sites/default/files/documentation/esp32_datasheet_en.pdf), [Espressif ADC guide](https://docs.espressif.com/projects/arduino-esp32/en/latest/api/adc.html) and an [example of motor protection functions](https://www.franklinwater.com/products/drives-starters-and-protection/starters/pumping-applications/ssp-smartstart-pump-starter/).

## Connect a device

1. In **IoT Monitoring**, add **ESP · Irrigation** or **ESP · Four-plant rover**. Copy the URL path and device key. The page shows the key only once. If you lose it, stop the controller and select **Device credentials → Replace device key**. The old key stops working immediately. The device keeps its history.
2. In Arduino IDE, install **esp32 by Espressif Systems** and select the matching classic board and USB port. Both sketches compiled with version 2.0.17. Open [FieldNode](../firmware/FieldNode/FieldNode.ino) or [CaneRover](../firmware/CaneRover/CaneRover.ino). Copy the sketch's `example.h` to `secrets.h`. Replace the matching definitions with the values from registration. Keep `secrets.h` private.
3. Set `WIFI_NAME`, `WIFI_PASSWORD` and `SERVER`. Omit the trailing slash from the server address. For HTTPS, set `ROOT_CA` to the trusted certificate in PEM format.

For an isolated bench test over HTTP, use `ipconfig` to find the laptop's Wi-Fi IPv4 address. Set `SERVER` to that address with the protocol and port, for example `http://192.168.1.20:8000`, and set `LAB_HTTP` to `true`. Add the laptop's actual IP address to `ALLOWED_HOSTS` in `.env`, for example `ALLOWED_HOSTS=localhost,127.0.0.1,192.168.1.20`. HTTP exposes the device key to anyone who can observe the traffic. Use the following command only on a private test network. Never expose the development server to the public internet.

```powershell
.\.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000
```

### Verify the connection and calibrate the probes

With the motors disconnected, upload the sketch and open Serial Monitor at 115200 baud, or 9600 when A02YYUW is enabled. Look for HTTP 201 after a reading. If the controller cannot reach the server, check Wi-Fi, the host address, private network firewall rules and the server certificate.

Measure each probe at its actual endpoints using the raw analogue-to-digital converter (ADC) values in Serial Monitor. Update `DRY` and `WET` for the soil probes and `EMPTY` and `FULL` for the field water probe. Upload the revised sketch and repeat the measurements. The resulting percentage is relative to the probe range. Measuring volumetric water content requires separate calibration. The controller rejects extreme readings, but a floating or stuck probe can still appear plausible. Include independent hardware fault detection.

## Digital field sensors

Select **ESP · Irrigation**. On the one-time key page, choose the connected sensors and download **secrets.h** into `firmware/FieldNode`. Fill in Wi-Fi and server settings locally. For an existing setup, edit the matching settings in the private file without replacing its key. No additional Arduino libraries are required. Confirm the exact board and sensor labels before connecting anything.

| Option in secrets.h | Wiring on classic ESP32-WROOM | Behaviour |
| --- | --- | --- |
| `USE_ZTS3002 1` | MAX3485 RO → GPIO16, DI ← GPIO17, DE and /RE together ← GPIO25. Use 3.3 V logic, A to A, B to B and a suitable probe supply | Replaces analog GPIO34. Set `ZTS_ID` and `ZTS_BAUD` to the actual settings, initially 1 and 4800 |
| `USE_A02YYUW 1` | Sensor TX → GPIO33, 3V3 and GND. Leave the sensor RX floating for processed output | Replaces GPIO35. UART0 receives on GPIO33 after boot, keeping debug TX on GPIO1 at 9600. USB serial input is unavailable during operation |
| `USE_GPS 1` | NEO-6M breakout 3.3 V logic TX → GPIO32, GND to GND. Power the breakout as marked. Leave RX disconnected and reserve GPIO23 for UART1 TX | Set **Match each upload by GPS** in the zone. Use monitoring only with motor output disabled |

All three can run together using the classic ESP32's three hardware UARTs. Keep the 12 V supply away from ESP inputs. [Check the power and converter details](HARDWARE_INDIA.md#expansion-connections). A sensor disabled in the configuration does not supply simulated readings. Each unused digital probe falls back to its analog input.

1. **Soil.** Compare the [ZTS-3002 register table](https://robu-prod-media.s3.ap-south-1.amazonaws.com/uploads/2025/04/R224073R224074-ZTS-3002-TR-N01.pdf#page=5) with the exact unit. The driver reads registers 0–6 using Modbus RTU function 03, 8N1 every two seconds. It validates CRC, address, function, length and ranges. Moisture, signed temperature and pH use tenths. Conductivity and N, P, K use whole units. NPK registers can represent conductivity-based estimates or previously written values. The driver never writes to the probe.
2. **Water.** Measure the sensor face to the dry bed in millimetres for `BED_MM`. Set `SPAN_MM` to the water depth corresponding to 100%. A 500 mm mounting height and a 100 mm span with a 440 mm echo produce 6 cm and 60%. These are examples. Confirm against a ruler at several heights. Keep the highest surface more than 30 mm below the sensor. Recheck calibration after moving. The driver checks [A02YYUW UART frames](https://wiki.dfrobot.com/sen0311/docs/21651). Percentages saturate at 100% while physical depth remains visible.
3. **GPS.** Configure the [NEO-6M](https://content.u-blox.com/sites/default/files/products/documents/NEO-6_DataSheet_%28GPS.G6-HW-09005%29.pdf#page=22) for 9600 baud NMEA GGA. Test outdoors. FieldNode checks the checksum, fix type, timestamp progression, coordinates, at least four satellites and HDOP up to 5. A missing fix pauses uploads after 3.5 seconds. A reported invalid fix pauses them immediately. `GPS_MARGIN_M` is a configurable position allowance, initially 10 metres. Choose it from local measurements. An HTTP 400 can mean GPS matching is off, the radius is too small or multiple fields overlap.
4. **Fault tests.** Disconnect each probe separately with the pump isolated. Check the serial diagnostics and dashboard. A failed soil response or stale ultrasonic input invalidates the channel and inhibits the relay. Reconnect and verify fresh samples. Confirm the field, water span and crop before trusting any chart. For stationary irrigation disable GPS in both places and commission the local controls below.

For a host test without sensors, compile and run `firmware/tests/protocols.cpp` using a C++11 compiler with assertions enabled. The fixtures cover Modbus frames, ultrasonic checksums, GPS quality and stale data.

## Fixed field controller

| Classic ESP32 GPIO | Function |
| --- | --- |
| 34 | Analog soil moisture |
| 35 | Analog standing water level in the field |
| 26 | Isolated active-high enable by default, with independent hardware bias to OFF |
| 27 | Active-low run permission switch. Open disables operation |

The sample sugarcane profile starts below 55% and stops at 75%. Standing water at 80% of probe span takes priority. These are demonstration settings. Confirm thresholds by soil, rooting depth, growth stage and actual field readings with an agronomist. See [sensor placement and calibration](https://extension.umn.edu/natural-resources/conservation/agricultural-soil-and-water/irrigation/soil-moisture-sensors-for-irrigation-scheduling). The setup page copies the farm profile once. Changing the crop in Django does not reprogram the ESP. Keep the two configurations aligned.

- Leave ENABLE_OUTPUT false until commissioned. Verify OFF on boot with a meter. With the pump still disconnected use an isolated indicator and confirm ON_LEVEL and the boot bias before enabling output for tests.
- Wait for a valid reading and upload with permission open. Closing permission then allows a dry-soil start. Local control checks about every 100 ms. A sensor fault, open permission, high water, target reached, Wi-Fi loss or missing server acknowledgement for 25 seconds stops the relay. A fault or link loss requires reopening and closing permission once healthy.
- A 60-second run trips a lockout. Inspect before resetting via the permission switch. A two-minute soak delay follows a stop. Holding the switch closed can allow another cycle after a normal stop. Verify every case on a bench before considering a supervised field test.
- No web command can start the pump. The UI shows the last reported output and goes stale after 45 seconds. Ten-second samples and changes report interval milliseconds. Offline gaps can undercount. The chart groups by receipt day in India, including intervals crossing midnight. Use an independent flow or current sensor to confirm actual pumping.

## Four-plant rover

| GPIO | Signal |
| --- | --- |
| 32, 33, 34, 35 | Four independently calibrated contact moisture probes in plant order |
| 13, 14, 18, 19 | Optional active-low wet switches, one per plant |
| 23 | Optional active-high PIR movement at the stop |
| 22 | Optional active-low unexpected-flow alarm from an independent flow monitor |
| 21 | Active-low scan button |
| 26, 25 | Isolated forward driver enable and wheel encoder pulses |
| 27, 4 | Hold-to-move button and independent safe-to-move input, both active-low |

1. Set ROW and use a fresh row number for each new pass. Mark the physical starting point. Stop number persists per row. Position four probes at the four root zones, wait for readings to settle and press SCAN. Lift probes before moving. The sketch retries the same payload until accepted. Rebooting before acknowledgement can lose a sample.
2. Start with a manually pushed cart. For optional powered indexing, use a suitable low-voltage driver, physical emergency stop, independent obstacle and probe-lift interlock, and a wheel encoder. Calibrate FOUR_PLANTS_TICKS against the measured distance for four plant spacings. Keep ENABLE_DRIVE false until tested with wheels raised. Once enabled, after an accepted scan release and hold the move button to advance. Encoder count, release, interlock opening or five-second timeout stops motion. Realign manually after a partial move. Check wheel slip and plant spacing at every stop. There is no autonomous steering, obstacle recognition, GPS or automatic probe insertion.
3. Enable HAS_LEVEL, HAS_PIR and HAS_FLOW_ALARM only for connected sensors. PIR indicates motion only. The external flow monitor must distinguish normal irrigation from abnormal flow. A flag is a reason to inspect that stop, not proof of an animal or a leak. Missing channels display a dash.
4. Record a manual pest or disease observation per plant. For optional photo screening see [Indian data and training](INDIA_DATA.md). The sketch has no camera driver. A separate detector may supply boolean pest and disease fields inside each plant object.

## API examples

Send JSON to `POST /iot/api/<device_id>/readings/` using the path shown during registration. Set `Content-Type: application/json` and send the device key in the `X-IOT-API-KEY` header. Demo devices reject live uploads.

Use a unique `sample_id` for each new observation, including after a reboot. Reuse that ID when retrying the same observation. IDs accept 1–48 letters, digits, underscores or hyphens.

**Irrigation sample.** Send the relay state in `pump_on`. The `runtime_ms` field counts milliseconds of relay activity during the latest interval only, from 0 to 60,000. A positive value requires a sample ID.

```json
{
  "sample_id": "boot7-24",
  "soil_moisture": 75,
  "water_level": 30,
  "pump_on": false,
  "runtime_ms": 4600,
  "reason": "target"
}
```

**Multi-sensor sample.** These values demonstrate the format. The optional test ratings must come from a separate interpretation of the soil test. For GPS mode, add the three position fields described above.

```json
{
  "sample_id": "field-203",
  "nitrogen": 68,
  "phosphorus": 24,
  "potassium": 56,
  "npk_unit": "mg/kg",
  "soil_temperature_c": 24.1,
  "ec_us_cm": 810,
  "water_depth_cm": 3.4,
  "ph": 6.4,
  "soil_moisture": 65,
  "water_level": 34,
  "texture": {"sand": 40, "silt": 40, "clay": 20},
  "ratings": {"phosphorus": "low"}
}
```

**Rover sample.** Each scan needs exactly four plants. The example covers plants 5–8 in row 3. Movement and unexpected flow apply to the entire stop. A missing optional observation means the device did not measure it.

```json
{
  "sample_id": "trip7-2",
  "scan": {
    "row": 3,
    "batch": 2,
    "movement": true,
    "flow": false,
    "plants": [
      {"moisture": 55, "wet": false},
      {"moisture": 64, "insect": "bee"},
      {"moisture": 52, "pest": true},
      {"moisture": 72, "disease": false}
    ]
  }
}
```

| HTTP status | Meaning |
| --- | --- |
| 201 | The server saved the sample. |
| 200 | The server already received this sample ID for this device. It skipped the duplicate. |
| 400 | Check the JSON structure, measurement ranges and sample ID. |
| 401 | Check the device path and key. Confirm that you registered a live device. |
| 405 | Send a POST request. |
