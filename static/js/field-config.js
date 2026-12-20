// The one-time device key stays in this page and the user's local file.
const form = document.querySelector('#field-config');
const calibration = document.querySelector('#calibration');
const {soil, water, bed, span, gps} = form.elements;

function updateConfig() {
  calibration.hidden = calibration.disabled = !water.checked;
  document.querySelector('#gps-note').hidden = !gps.checked;
  const tooClose = water.checked && bed.valueAsNumber - span.valueAsNumber <= 30;
  const warning = document.documentElement?.lang === 'hi' ? 'पूरा पानी भरने पर 30 मिमी से ज़्यादा दूरी रखें।' : 'Leave more than 30 mm of clearance at full depth.';
  span.setCustomValidity(tooClose ? warning : '');
}

form.hidden = false;
form.addEventListener('input', updateConfig);
updateConfig();
form.addEventListener('submit', event => {
  event.preventDefault();
  updateConfig();
  if (!form.reportValidity()) return;
  const config = `// Private FieldNode configuration. Keep this file out of Git.
#define WIFI_NAME "YOUR_WIFI"
#define WIFI_PASSWORD "YOUR_PASSWORD"
#define SERVER "https://your-server.example"
#define ROOT_CA ""
#define LAB_HTTP false
${document.querySelector('#device-settings').textContent.trim()}
#define USE_ZTS3002 ${Number(soil.checked)}
#define ZTS_ID 1
#define ZTS_BAUD 4800
#define USE_A02YYUW ${Number(water.checked)}
#define BED_MM ${water.checked ? bed.valueAsNumber : 0}
#define SPAN_MM ${water.checked ? span.valueAsNumber : 0}
#define USE_GPS ${Number(gps.checked)}
#define GPS_MARGIN_M 10
`;
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([config], {type: 'text/plain'}));
  link.download = 'secrets.h';
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
});
