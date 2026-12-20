# Agri-Smart hardware and wiring guide for India

Use a classic ESP32-WROOM-32 DevKit with the GPIO labels below. Check the metal module marking and both sides of the board before buying anything. These pin numbers do not transfer directly to the ESP8266, ESP32-C3, ESP32-S3 or boards that reserve GPIO16/17 for PSRAM.

These are indicative Indian retail prices in rupees for one station, rounded to whole rupees. Confirm the variant, stock, tax and delivery at checkout. Subtract compatible parts you already own. Budget allowances are estimates. No physical hardware has been tested with these sketches.

## 1. Build a tabletop irrigation demo first

| Quantity | Part and example listing | Approx. cost | Connection to [FieldNode](../firmware/FieldNode/FieldNode.ino) |
| --- | --- | ---: | --- |
| 1 | [Classic ESP32 30-pin development board](https://robocraze.com/products/nodemcu-32-wifi-bluetooth-esp32-development-board30-pin) | ₹399 | USB data cable to computer for programming and power |
| 1 | [Capacitive analog moisture probe](https://robu.in/product-category/soil-sensor/) | ₹49 | Select a 3.3 V model. VCC to 3V3, GND to GND, AO to GPIO34 |
| 1 | [40 mm water level strip](https://sparkinnovation.co.in/product/water-level-depth-detection-sensor-module-for-arduino/) | ₹38 | + to 3V3, − to GND, S to GPIO35. Only wet the sensing traces |
| 1 | [Selectable trigger relay module](https://www.thingbits.in/products/1-channel-relay-module-with-high-low-trigger-optocoupler/1208) | ₹93 | Choose the 3.3 V compatible version for the DC demo. GPIO26 to IN through a compatible interface. Select HIGH trigger |
| 1 | [3–6 V mini submersible pump](https://probots.co.in/3-6v-mini-water-pump-submersible-for-diy-hobby-projects-120l-h.html) | ₹69 | Separate fused 5 V DC circuit through normally open relay contacts |
| 1 | [5 V 2 A DC adapter](https://techtonics.in/product/5v-2a-power-supply-adapter/) | ₹170 | Mini pump supply, with a matching low-voltage connector |
| 1 set | Dry-contact permit switch, LED, 330 Ω resistor, pull-down, wire, terminal blocks, fuse, suppression, tubing, regulated relay supply if needed | ₹250–600 allowance | Permit switch between GPIO27 and GND. Open means stop |

**Parts subtotal ₹818. Allow ₹1,070–1,420 with accessories.** With the ESP32 already available, allow ₹670–1,020. Assumes an existing computer, USB cable, Wi-Fi and multimeter.

### Low-voltage connections

1. Start with motor and relay disconnected. Wire GPIO26 through a 330 Ω resistor to the long LED lead, then the short lead to GND. Fit a pull-down such as 10 kΩ on the active-high control input and verify that it stays OFF during reset. Keep GPIO27 open.
2. Use 3.3 V logic. Measure analog outputs before connecting them. Keep each in the usable ADC range and below 3.3 V. Never put a 5 V, 12 V or industrial output directly on a GPIO. See [Espressif electrical limits](https://docs.espressif.com/projects/esp-faq/en/latest/hardware-related/hardware-design.html).
3. After the LED tests below, disconnect power. Supply the relay module at its marked voltage from a suitably rated regulated supply. For a common-reference module, connect its input ground to ESP GND. For a truly isolated driver follow its input-side diagram and preserve isolation. Never power a coil from a GPIO. Check that the input cannot pull the ESP pin above 3.3 V.
4. For the **5 V DC mini pump only**, connect adapter positive through an appropriate fuse to COM, NO to pump positive, and pump negative to adapter negative. Use contacts rated for the DC motor's starting current and suitable inductive suppression. For a simple brushed DC pump, a correctly rated flyback diode goes across the motor with the band toward positive. Keep the adapter and electronics dry. Keep the pump submerged while running.

### Commission the software

1. In **IoT Monitoring → Add a field sensor or rover → ESP · Irrigation**, choose the field, save the API path and copy the one-time device key. Copy [example.h](../firmware/FieldNode/example.h) to `secrets.h`. Set Wi-Fi, SERVER, API_PATH and DEVICE_KEY. Use an address reachable from the ESP32, with HTTPS and the correct ROOT_CA. See [network and Arduino setup](FIELD_SETUP.md) for private lab testing.
2. Leave `ENABLE_OUTPUT = false`. Upload the sketch. Open Serial Monitor at 115200 baud. Record GPIO34 readings in representative dry and wet soil at the same insertion depth. Record GPIO35 at the empty and chosen full marks. Set DRY, WET, EMPTY and FULL. Keep electronics above the waterline. Replace the example SOIL_START, SOIL_STOP and WATER_LIMIT using validated local limits.
3. Confirm readings and chart history first. With **only the LED connected**, set `ENABLE_OUTPUT = true` and upload again. Leave permission open until the first valid upload, then close it. Test dry soil with low water, wet soil, high water, open permit, server loss and reset. Confirm OFF at every stop. Repeat with the relay and no motor, then test the mini pump under supervision.
4. The sketch reports about every 10 seconds and on state changes. The current limits include a 60-second run lockout, 120-second soak period and 25-second acknowledgement timeout. Reopen permission to clear the timeout after investigating. These are demo settings. The dashboard does not rewrite the ESP thresholds. Runtime records the command duration. A disconnected pump can still show runtime. Use independent feedback to confirm actual pumping.

## 2. Upgrade to one outdoor monitoring station

The following basket replaces the two tabletop probes. Use the [FieldNode digital sensor setup](FIELD_SETUP.md#digital-field-sensors). Select the installed sensors when downloading secrets.h. Disabled digital inputs use the original analog probes. Keep the motor physically disconnected during integration.

| Part and example listing | Approx. cost | Purpose |
| --- | ---: | --- |
| Classic ESP32 as above | ₹399 | One fixed node per independently monitored zone |
| [ZTS-3002 7-in-1 RS485 Modbus soil probe](https://kspelectronics.in/product/zts-3002-soil-multi-parameter-sensor-rs485/) | ₹4,800 | Reported N, P, K, pH, moisture, soil temperature and electrical conductivity |
| [3.3 V MAX3485 module](https://techtonics.in/product/max3485-ttl-to-rs485-converter-module-3-3v/) | ₹195 | Short bench RS485 link. Consider isolated surge-protected hardware for field cables |
| [DFRobot A02YYUW ultrasonic sensor](https://evelta.com/a02yyuw-waterproof-ultrasonic-sensor/) | ₹2,331 | Trial measurement of exposed standing water in a paddy |
| [12 V 2 A adapter](https://techtonics.in/product/12v-2a-dc-power-supply-adapter/) and [LM2596 converter](https://techtonics.in/product/lm2596-2a-dc-dc-buck-step-down-converter-module-dc-4-040-to-1-3-37v-with-led-voltmeter/) | ₹279 | Dry, protected supply location. Regulate to 5 V for a compatible DevKit input |
| [Float switch](https://robu.in/product-category/level-sensors/) | ₹119 | Separate low-level interlock for a supply tank where applicable |
| Weatherproof box, glands, mounts, staff gauge, terminals, fusing, low-voltage cable | ₹1,000–2,500 allowance | Cost depends on cable length, installation and enclosure |

**Electronics subtotal ₹8,123. Allow ₹9,125–10,625 per pilot station** with the listed accessories, assuming existing Wi-Fi and protected power. This excludes the pump, starter, electrical work, surge isolation upgrades, battery or solar system, mobile data, laboratory testing and development labour. Obtain site quotes for these items. A Wi-Fi hotspot or 4G router can connect the ESP32 where farm Wi-Fi is unavailable.

### Expansion connections

| Signal | Classic ESP32 connection | Setup |
| --- | --- | --- |
| Probe power and RS485 | For the listed 4.5–30 V model, use regulated 12 V at its supply terminals. Connect A to A and B to B on the converter. Check the actual vendor pinout | Verify model, cable functions, Modbus address, baud, parity, register map, scaling and units before purchase |
| [MAX3485](https://www.analog.com/en/products/max3485.html) with manual direction | VCC to 3V3, GND to GND, RO to GPIO16 (RX2), DI to GPIO17 (TX2), DE and /RE together to GPIO25 | High for transmit, low for receive. Use a common signal reference for a non-isolated bench link. An automatic-direction board uses different control wiring |
| [A02YYUW](https://wiki.dfrobot.com/sen0311) | VCC to 3V3, GND to GND, TX to GPIO33 as remapped UART0 RX. Set the sensor RX mode per its manual | Enable USE_A02YYUW. Set BED_MM and SPAN_MM. Serial Monitor output uses 9600 baud on GPIO1 |
| [DHT22 module](https://techtonics.in/product/dht22-temperature-and-humidity-measurement-sensor-module/) for air, optional ₹125 | 3V3, GND, DATA to GPIO21 with a 3.3 V pull-up if absent | Add an air sensor driver. Keep soil temperature separate from air temperature |
| [NEO-6M GPS breakout](https://techtonics.in/product/neo-6m-gps-module-with-eprom/), optional ₹285 | 3.3 V logic TX to GPIO32 (UART1), GND to GND. Leave RX disconnected. Reserve GPIO23 | Verify breakout supply. Set USE_GPS and enable field matching after mapping each field. GPS mode keeps the pump disabled |
| [YF-S201 flow meter](https://robu.in/product-tag/flow-sensor/), optional ₹219 | Use a conditioned 3.3 V pulse input such as spare GPIO18 on this fixed node | Count and calibrate pulses. Its 1–30 L/min range is only for suitably sized lines. Size a farm meter for actual pipe diameter and flow |

Measure the buck output before connecting the board. Avoid simultaneous USB and external power unless the board supports both. Keep the 12 V supply away from GPIO and 3V3. Connect the independent tank interlock through a suitable protected controller. A field high-water switch is a separate input or interlock. A single float cannot give a continuous water-depth chart.

### Measure water in the field

Mount the ultrasonic head vertically on a rigid post above an unobstructed patch. Keep the highest water surface comfortably beyond the manufacturer's 3 cm blind zone. Check that leaves, bunds and supports stay outside the beam. Measure the dry bed distance and compare several readings against a marked staff gauge. For example, a 50 cm bed distance and a 44 cm water-surface distance give 6 cm of standing water. Recalibrate after moving the sensor.

The current API uses a 0–100% water span. A tested 10 cm span would represent 6 cm as 60%. This is an example conversion, not an irrigation target. The chart uses the calibrated percentage and shows centimetres in the latest depth, point tooltips and recent readings. Invalid echoes inhibit the relay. If vegetation or mud makes the reading unreliable, trial a shallow-range level transmitter with a compatible industrial interface. Use root-zone moisture for non-flooded crops. One spot does not represent the entire farm.

For moving between fields, stop the controller and use **Change field or location settings** or pre-register non-overlapping GPS matching areas. Confirm the crop and local limits at each location. GPS identifies a mapped location. The soil probe cannot tell which crop is planted or directly classify soil texture. Use a soil report for texture or measured sand, silt and clay proportions.

The app can receive moisture, pH, N, P, K and their stated units. The dashboard and CSV show soil temperature and conductivity separately. Validate the probe against a local laboratory before using readings for agronomy. Do not convert mg/kg directly to kg/ha or use an unverified reading to determine a fertilizer dose. See the [Indian Soil Health Card guidance](https://soilhealth.dac.gov.in/files/FAQ_Final_English.pdf) and [research on field nitrate measurement](https://www.mdpi.com/1424-8220/22/23/9288).

### Real farm motor

Have a qualified electrician read the nameplate and check voltage, phase, HP/kW, full-load current, starter type and remote input. Ask for an isolated, fail-off control interface, correctly rated contactor or starter, overload and dry-run protection, earthing, appropriate residual-current protection and an independent emergency disconnect. Require a safe restart test after power loss. Keep the ESP on the isolated low-voltage side. Never connect mains or the pump power circuit to a breadboard or hobby relay.

A [2 HP single-phase starter example](https://www.industrybuying.com/pumps-control-panel-mivan-technologies-PUM.WAT.927625813) was listed at ₹3,185. This is a price reference only. Verify the remote interface and protection features independently. See [pump starter protection and automation inputs](https://www.franklinwater.com/products/drives-starters-and-protection/starters/pumping-applications/ssp-smartstart-pump-starter/) and [KPDCL electrical precautions](https://kpdcl.jk.gov.in/page/aElJM1lMbTkrcVhET0NsdFRhbDkvQT09).

## 3. Inspect four sugarcane plants at a time

Use a second classic ESP32 with [CaneRover](../firmware/CaneRover/CaneRover.ino) if the irrigation station stays online. Start with a manually pushed frame. Mount four contact probes at the actual plant spacing. Stop, insert the probes, press SCAN, wait for upload confirmation, lift all probes and move to the next four plants.

| Part | Approx. cost | Rover pins or interface |
| --- | ---: | --- |
| ESP32 and four basic moisture probes | ₹399 + ₹196 | AO to GPIO32, 33, 34 and 35 in plant order. Calibrate each probe separately |
| SCAN button and optional wet contacts | Local parts | GPIO21 to GND to scan. Four optional active-low contacts on GPIO13, 14, 18 and 19 |
| [HC-SR501 PIR](https://techtonics.in/product/pir-motion-sensor-hc-sr501-motion-detector-pyroelectric-infrared-module/) | ₹75 | Verify 3.3 V output to GPIO23. General movement only. GPIO22 expects an active-low flow alarm from a controller, not raw flow pulses |
| [ESP32-CAM with OV2640](https://edigitronix.com/p/esp32-cam-wifi-bluetooth-ov2640-module) | ₹449 | Separate board with its own regulated supply and Wi-Fi. Add a programmer if needed |
| [4WD acrylic chassis with motors](https://probots.co.in/4wd-clear-acrylic-smart-robot-chassis-car-kit.html) | ₹649 | Tabletop motion demonstration only. Use a suitably sized field frame for real rows |
| [TB6612FNG dual driver](https://techtonics.in/product/tb6612fng-ultra-small-dual-dc-motor-driver-module/) | ₹149 each | Example only. Size each channel to motor stall current. Two dual drivers give four channels. Direction and PWM wiring need a separate design |

**Example powered tabletop parts ₹2,066** including two example drivers, camera and PIR. Add a suitable battery, protection, charger, regulator, encoder pickup, switches, emergency stop, wiring and probe-lift hardware. Obtain quotes for a field chassis and weatherproof mechanics.

The reference sketch uses GPIO26 for driver enable, GPIO25 for encoder pulses, GPIO27 for hold-to-move and GPIO4 for safe-to-move. Keep ENABLE_DRIVE false until independent stop, obstacle and probe-lift interlocks work. Optional inputs are disabled by default. This is supervised movement. It does not steer itself or insert probes automatically.

For plant health, bee or wasp observations, capture a close image for each plant and associate it with the correct row, stop and plant number. A human or a validated external image model must supply the result. Test the camera at working distance before committing to the optics. The PIR cannot identify insects. A future drone could provide geotagged overhead images using its own flight controller, positioning, camera and power system. Price that system separately after defining image resolution, area and flight time. Keep contact measurements on the ground.
