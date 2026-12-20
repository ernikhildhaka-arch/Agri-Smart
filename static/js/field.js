const zones = document.querySelector('#zones');
const local = (en, hi) => document.documentElement.lang === 'hi' ? hi : en;
const toggle = document.querySelector('#notify-toggle');
const notice = document.querySelector('#notify-state');
let refreshing = false;
let notifications = false;
let known = new Map();

function showPreference() {
  toggle.textContent = notifications ? local('Disable browser alerts', 'ब्राउज़र की चेतावनियाँ बंद करें') : local('Enable browser alerts', 'ब्राउज़र में चेतावनियाँ चालू करें');
  notice.textContent = notifications
    ? local('New live alerts can appear on this device while this tab stays open. Background delivery may be delayed.', 'इस टैब के खुले रहने पर नई चेतावनियाँ मिल सकती हैं। दूसरे टैब में काम करते समय देरी हो सकती है।')
    : local('Alerts appear on this page. Browser alerts are optional for live devices.', 'चेतावनियाँ इसी पेज पर दिखती हैं। जुड़े उपकरणों के लिए ब्राउज़र की चेतावनियाँ भी चालू कर सकते हैं।');
}

if (window.isSecureContext && 'Notification' in window) {
  toggle.hidden = false;
  notifications = Notification.permission === 'granted' && sessionStorage.getItem('field-notify') === 'yes';
  showPreference();
  toggle.addEventListener('click', async () => {
    if (notifications) {
      notifications = false;
    } else {
      try {
        notifications = (await Notification.requestPermission()) === 'granted';
      } catch {
        notifications = false;
      }
    }
    sessionStorage.setItem('field-notify', notifications ? 'yes' : 'no');
    showPreference();
    if (Notification.permission !== 'granted') notice.textContent = local('Browser alerts unavailable. Check this page for updates.', 'ब्राउज़र में चेतावनियाँ उपलब्ध नहीं हैं। नई जानकारी के लिए यह पेज देखें।');
  });
}

function updateAlerts(root, initial = false) {
  const active = new Map();
  root.querySelectorAll('[data-demo="false"] [data-alert]').forEach(node => {
    const id = node.dataset.alert;
    const text = node.querySelector('span').textContent;
    active.set(id, text);
    if (initial || !notifications || known.get(id) === text) return;
    try {
      new Notification(local('Agri Smart · ', 'एग्री स्मार्ट · ') + node.closest('.zone').dataset.field, {body: text, tag: 'field-' + id});
    } catch {
      notice.textContent = local('This browser could not display notifications. Check this page for alerts.', 'ब्राउज़र सूचनाएँ नहीं दिखा पाया। चेतावनियाँ इस पेज पर देखें।');
    }
  });
  known = active;
}

async function refreshZones() {
  if (refreshing || (document.hidden && !notifications) || !zones.childElementCount) return;
  refreshing = true;
  const abort = new AbortController();
  const timer = setTimeout(() => abort.abort(), 12000);
  try {
    const response = await fetch(location.href, {cache: 'no-store', signal: abort.signal});
    const next = new DOMParser().parseFromString(await response.text(), 'text/html').querySelector('#zones');
    if (!response.ok || !next) throw new Error('Refresh failed');
    updateAlerts(next);
    for (const card of Array.from(zones.children)) {
      const updated = next.querySelector('#' + card.id);
      if (!updated) {
        card.remove();
        continue;
      }
      // Preserve open controls without preventing new water or insect alerts.
      for (const selector of ['.placement', '.credentials']) {
        const open = card.querySelector(selector + '[open]');
        if (open) updated.querySelector(selector)?.replaceWith(open);
      }
      for (const details of card.querySelectorAll('details[open][data-stop]')) {
        const replacement = updated.querySelector('[data-stop="' + details.dataset.stop + '"]');
        if (replacement) replacement.replaceWith(details);
      }
      for (const selector of ['.water-panel', '.soil-panel']) {
        if (card.querySelector(selector + ' details[open]')) {
          const details = updated.querySelector(selector + ' details');
          if (details) details.open = true;
        }
      }
      card.replaceWith(updated);
    }
  } catch {
    zones.querySelectorAll('.tag').forEach(tag => tag.textContent = local('Refresh failed · last known values', 'नई रीडिंग नहीं मिली · पिछली जानकारी'));
    zones.querySelectorAll('[data-pump]').forEach(node => node.textContent = local('Unknown', 'अज्ञात'));
  } finally {
    clearTimeout(timer);
    refreshing = false;
  }
}

updateAlerts(zones, true);
setInterval(refreshZones, 15000);
document.addEventListener('visibilitychange', refreshZones);
