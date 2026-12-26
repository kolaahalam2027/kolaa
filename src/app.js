/* Kolaa — staff app shell for the Kolaahalam Guest Help Desk.
   Shows the live help desk full screen (so every update made there appears here at once),
   keeps the phone signed in, and rings Kolaa's chime for guest requests and escalations.
   Runs as the Android app (Capacitor) and as the iPhone / browser home-screen app (PWA). */
import { Capacitor, SystemBars, SystemBarsStyle, SystemBarType } from '@capacitor/core';
import { EXEC_URL, FIREBASE, VAPID_KEY, APP_VERSION, APK_URL, SITE_URL } from './config.js';

const native = Capacitor.isNativePlatform();
const platform = native ? Capacitor.getPlatform() : 'web';
const ua = navigator.userAgent;
const isIOS = /iPhone|iPad|iPod/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
const isAndroid = /Android/i.test(ua);
const standalone = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
const $ = (s) => document.querySelector(s);
const LS = {
  get(k) { try { return localStorage.getItem('kolaa_' + k); } catch (e) { return null; } },
  set(k, v) { try { if (v == null) localStorage.removeItem('kolaa_' + k); else localStorage.setItem('kolaa_' + k, v); } catch (e) {} }
};

/* ── this phone ── */
let dev = LS.get('dev');
if (!dev) { dev = 'k' + Array.from(crypto.getRandomValues(new Uint8Array(18)), (b) => b.toString(16).padStart(2, '0')).join(''); LS.set('dev', dev); }
const S = { page: null, origin: '*', signedIn: false, push: LS.get('push'), ticket: new URLSearchParams(location.search).get('ticket'), model: '', shown: false, messaging: null };
if (S.ticket) history.replaceState(null, '', location.pathname);

function guessModel() {
  if (isIOS) { const v = (ua.match(/OS (\d+)_/) || [])[1]; return 'iPhone' + (v ? ' · iOS ' + v : ''); }
  const m = ua.match(/Android (\d+)[^;)]*;\s*([^;)]+?)(?:\s+Build|\))/); if (m) return m[2].trim() + ' · Android ' + m[1];
  return /Mac/.test(ua) ? 'Mac browser' : /Windows/.test(ua) ? 'Windows browser' : 'Browser';
}
S.model = guessModel();

/* ── sounds: Kolaa's chime (new), alert (escalation) and soft (closed) ── */
const SND = {};
['kolaa_chime', 'kolaa_alert', 'kolaa_soft'].forEach((n) => { const a = new Audio('sounds/' + n + '.mp3'); a.preload = 'auto'; SND[n] = a; });
let unlocked = false;
function unlockAudio() {
  if (unlocked) return; unlocked = true;
  Object.values(SND).forEach((a) => { a.muted = true; const p = a.play(); if (p && p.then) p.then(() => { a.pause(); a.currentTime = 0; a.muted = false; }).catch(() => { a.muted = false; }); });
}
addEventListener('pointerdown', unlockAudio, { once: true, capture: true });
function ring(name) { const a = SND[name] || SND.kolaa_chime; try { a.currentTime = 0; a.muted = false; const p = a.play(); if (p && p.catch) p.catch(() => {}); } catch (e) {} if (navigator.vibrate) navigator.vibrate(name === 'kolaa_alert' ? [90, 60, 90, 60, 160] : [60, 40, 60]); }

/* ── Android: the page paints the strips behind the system bars, so their icons follow what is shown there ──
   status bar: always navy → light icons (set once by the app). Navigation bar: navy splash → light gesture line,
   cream help desk / "No connection" → dark gesture line. */
let navDark = null;
function navBar(dark) {
  if (!native || navDark === dark) return; navDark = dark;
  SystemBars.setStyle({ style: dark ? SystemBarsStyle.Dark : SystemBarsStyle.Light, bar: SystemBarType.NavigationBar }).catch(() => {});
}

/* ── the help desk frame ── */
const desk = $('#desk');
const TEST = location.hostname === 'localhost' && new URLSearchParams(location.search).get('desk');   // local preview only
let loadTimer = null, slowTimer = null;
function loadDesk() {
  $('#offline').classList.remove('show');
  S.page = null; desk.classList.remove('ready');
  desk.src = TEST || EXEC_URL;
  clearTimeout(slowTimer); slowTimer = setTimeout(() => { $('#loadmsg').textContent = 'Still connecting… good things take a moment.'; }, 9000);
  clearTimeout(loadTimer); loadTimer = setTimeout(() => { if (!S.page) { if (!navigator.onLine) showOffline(); else reveal(); } }, 25000);
}
desk.addEventListener('load', () => { setTimeout(() => { if (!S.page) reveal(); }, 12000); });
function reveal() {
  clearTimeout(slowTimer); clearTimeout(loadTimer);
  desk.classList.add('ready');
  setTimeout(() => { $('#splash').classList.add('gone'); navBar(false); afterReveal(); }, 250);
}
function showOffline() { $('#offline').classList.add('show'); $('#splash').classList.add('gone'); navBar(false); }
$('#retry').onclick = () => { $('#splash').classList.remove('gone'); navBar(true); $('#loadmsg').textContent = 'Reconnecting…'; loadDesk(); };
addEventListener('offline', () => { if (!S.page) showOffline(); });
addEventListener('online', () => { if ($('#offline').classList.contains('show')) loadDesk(); });

function toPage(m) { if (!S.page) return; m.kolaa = 'shell'; try { S.page.postMessage(m, S.origin); } catch (e) {} }
function pageOrigin(o) { if (TEST) return o === new URL(TEST, location.href).origin; return /^https:\/\/[a-z0-9-]+-script\.googleusercontent\.com$/.test(o); }   // the help desk's own frame only

addEventListener('message', (e) => {
  const m = e.data; if (!m || m.kolaa !== 'page' || !pageOrigin(e.origin)) return;
  if (m.type === 'hello') {
    S.page = e.source; S.origin = e.origin;
    toPage({ type: 'hello', dev, platform, model: S.model, push: S.push || null, key: LS.get('key'), ticket: S.ticket || null, v: APP_VERSION });
    S.ticket = null; reveal(); return;
  }
  if (e.source !== S.page) return;
  if (m.type === 'remember') LS.set('key', m.key);
  else if (m.type === 'forget') { LS.set('key', null); S.signedIn = false; $('#pill').classList.remove('show'); }
  else if (m.type === 'signedin') { S.signedIn = true; offerAlerts(); }
  else if (m.type === 'askPush') showAlertsSheet();
  else if (m.type === 'chrome' && /^#[0-9a-f]{6}$/i.test(m.bottom || '')) {
    document.querySelector('#app .bot').style.background = m.bottom;
    const n = parseInt(m.bottom.slice(1), 16), lum = (0.299 * (n >> 16) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255)) / 255;
    if ($('#splash').classList.contains('gone')) navBar(lum < 0.55);
  }
  else if (m.type === 'exit' && native) import('@capacitor/app').then(({ App }) => App.minimizeApp()).catch(() => {});
});

function openTicket(t) { if (!t) return; if (S.page) toPage({ type: 'open', ticket: t }); else S.ticket = t; }
function setPush(token) {
  if (!token || token === S.push) { if (token) toPage({ type: 'push', token }); return; }
  S.push = token; LS.set('push', token); toPage({ type: 'push', token }); $('#pill').classList.remove('show');
}

/* ── in-app banner when an alert arrives while Kolaa is open ── */
let bannerT = null;
function foreground(data, notif) {
  data = data || {}; notif = notif || {};
  const title = data.title || notif.title || 'Kolaa', body = data.body || notif.body || '';
  ring(data.sound || 'kolaa_chime');
  const b = $('#banner');
  b.querySelector('img').src = 'kolaa/' + (data.pose || 'wave') + '.png';
  b.querySelector('.t').textContent = title; b.querySelector('.b').textContent = body.replace(/\n/g, ' · ');
  b.classList.toggle('esc', /^ESC/.test(data.kind || ''));
  b.onclick = (ev) => { if (ev.target.closest('.x')) { b.classList.remove('show'); return; } b.classList.remove('show'); openTicket(data.ticket); };
  b.classList.add('show'); clearTimeout(bannerT); bannerT = setTimeout(() => b.classList.remove('show'), /^ESC/.test(data.kind || '') ? 12000 : 7000);
  toPage({ type: 'alert', title, ticket: data.ticket || '' });
}

/* ── bottom sheets ── */
function sheet(html, onShow) {
  const s = $('#sheet'), sc = $('#scrim');
  s.innerHTML = '<div class="grab"></div>' + html;
  requestAnimationFrame(() => { s.classList.add('show'); sc.classList.add('show'); });
  sc.onclick = closeSheet; if (onShow) onShow(s);
}
function closeSheet() { $('#sheet').classList.remove('show'); $('#scrim').classList.remove('show'); }
const shareIcon = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12M7.5 7.5 12 3l4.5 4.5"/><path d="M6 11H5a1 1 0 0 0-1 1v8a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-8a1 1 0 0 0-1-1h-1"/></svg>';
const plusIcon = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3.5" y="3.5" width="17" height="17" rx="4"/><path d="M12 8v8M8 12h8"/></svg>';

function showInstallIOS() {
  sheet('<div class="hd"><img src="kolaa/welcome.png" alt=""><div><h2 id="sh-t">Put Kolaa on your iPhone</h2><p>Install it once to get alerts with sound — it opens full screen like any app.</p></div></div>' +
    '<ol class="steps"><li><span class="n">1</span><span>Tap ' + shareIcon + ' <b>Share</b> in Safari\'s toolbar</span></li><li><span class="n">2</span><span>Choose ' + plusIcon + ' <b>Add to Home Screen</b></span></li><li><span class="n">3</span><span>Open <b>Kolaa</b> from your home screen and sign in</span></li></ol>' +
    '<div class="acts"><button class="btn gh" id="sh-later">Use in Safari for now</button></div>',
  () => { $('#sh-later').onclick = closeSheet; });
}
function showInstallAndroid() {
  if (!APK_URL) return;
  sheet('<div class="hd"><img src="kolaa/welcome.png" alt=""><div><h2 id="sh-t">Get the Kolaa app</h2><p>The Android app keeps you signed in and rings Kolaa\'s chime for every guest request.</p></div></div>' +
    '<ol class="steps"><li><span class="n">1</span><span>Download <b>Kolaa.apk</b> below</span></li><li><span class="n">2</span><span>Open it and allow “Install unknown apps” for your browser when asked</span></li><li><span class="n">3</span><span>Open <b>Kolaa</b> and sign in with your User ID and PIN</span></li></ol>' +
    '<div class="acts"><button class="btn gh" id="sh-later">Not now</button><a class="btn pri" id="sh-dl" style="text-align:center;text-decoration:none" href="' + APK_URL + '">Download app</a></div>',
  () => { $('#sh-later').onclick = closeSheet; $('#sh-dl').onclick = () => setTimeout(closeSheet, 400); });
}

function alertsSupported() {
  if (native) return true;
  return 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window && (!isIOS || standalone);
}
function showAlertsSheet() {
  if (!alertsSupported()) { if (isIOS && !standalone) showInstallIOS(); return; }
  const blocked = !native && Notification.permission === 'denied';
  sheet('<div class="hd"><img src="kolaa/wave.png" alt=""><div><h2 id="sh-t">' + (blocked ? 'Alerts are blocked' : 'Turn on Kolaa alerts') + '</h2><p>' +
    (blocked ? (isIOS ? 'Open iPhone <b>Settings → Notifications → Kolaa</b> and switch on <b>Allow Notifications</b> and <b>Sounds</b>.' : 'Open your browser\'s site settings for Kolaa and allow notifications.')
      : 'Kolaa rings when a guest needs your team, and when a request is escalated to you — even when your phone is locked.') + '</p></div></div>' +
    '<div class="chips"><span class="chip"><i style="background:#5E8A84"></i>New requests</span><span class="chip"><i style="background:#c0392b"></i>Escalations</span><span class="chip"><i style="background:#C9A25A"></i>Closed requests you logged</span></div>' +
    '<div class="acts"><button class="btn gh" id="sh-later">' + (blocked ? 'Close' : 'Not now') + '</button>' + (blocked ? '' : '<button class="btn pri" id="sh-on">Turn on alerts</button>') + '</div>',
  () => {
    $('#sh-later').onclick = () => { closeSheet(); if (!S.push && S.signedIn) $('#pill').classList.add('show'); };
    if ($('#sh-on')) $('#sh-on').onclick = () => { unlockAudio(); enableAlerts(true).then((ok) => { closeSheet(); if (ok) { ring('kolaa_chime'); foregroundHello(); } else if (S.signedIn) $('#pill').classList.add('show'); }); };
  });
}
function foregroundHello() {
  const b = $('#banner'); b.querySelector('img').src = 'kolaa/laugh.png';
  b.querySelector('.t').textContent = 'Alerts are on!'; b.querySelector('.b').textContent = 'You will hear this chime for new guest requests.';
  b.classList.remove('esc'); b.onclick = () => b.classList.remove('show'); b.classList.add('show'); clearTimeout(bannerT); bannerT = setTimeout(() => b.classList.remove('show'), 4000);
}
$('#pill').onclick = () => { $('#pill').classList.remove('show'); showAlertsSheet(); };

function offerAlerts() {
  if (S.push) { enableAlerts(false); return; }                        // refresh the token quietly
  if (native) { enableAlerts(true); return; }                         // Android asks with its own system dialog
  if (!alertsSupported()) return;
  if (Notification.permission === 'granted') { enableAlerts(false); return; }
  if (LS.get('asked') && Date.now() - Number(LS.get('asked')) < 864e5) { $('#pill').classList.add('show'); return; }
  LS.set('asked', String(Date.now())); setTimeout(showAlertsSheet, 900);
}

/* ── turning alerts on ── */
async function enableAlerts(ask) {
  try { return native ? await nativeAlerts(ask) : await webAlerts(ask); } catch (e) { console.warn('alerts', e); return false; }
}
let swReg = null;
async function sw() {
  if (swReg || !('serviceWorker' in navigator)) return swReg;
  try { swReg = await navigator.serviceWorker.register('sw.js', { scope: './' }); } catch (e) { swReg = null; }
  return swReg;
}
async function webAlerts(ask) {
  if (!alertsSupported()) return false;
  let perm = Notification.permission;
  if (perm === 'default' && ask) perm = await Notification.requestPermission();   // first await: still inside the tap
  if (perm !== 'granted') return false;
  const [{ initializeApp }, msg] = await Promise.all([import('firebase/app'), import('firebase/messaging')]);
  if (!(await msg.isSupported())) return false;
  if (!S.messaging) {
    S.messaging = msg.getMessaging(initializeApp(FIREBASE));
    msg.onMessage(S.messaging, (p) => foreground(p.data, p.notification));
  }
  const reg = await sw(); await navigator.serviceWorker.ready;
  const token = await msg.getToken(S.messaging, { vapidKey: VAPID_KEY, serviceWorkerRegistration: reg });
  if (token) setPush(token);
  return !!token;
}

let nativeReady = null;
async function nativeAlerts(ask) {
  const { PushNotifications } = await import('@capacitor/push-notifications');
  if (!nativeReady) {
    nativeReady = (async () => {
      const ch = [
        { id: 'kolaa_requests', name: 'Guest requests', description: 'New, urgent, reopened and transferred guest requests', importance: 5, sound: 'kolaa_chime.wav' },
        { id: 'kolaa_escalations', name: 'Escalations', description: 'Requests past their target time (Level 1, Level 2, Final)', importance: 5, sound: 'kolaa_alert.wav' },
        { id: 'kolaa_updates', name: 'Closed requests', description: 'A request you logged has been closed', importance: 3, sound: 'kolaa_soft.wav' }
      ];
      for (const c of ch) { try { await PushNotifications.createChannel({ ...c, visibility: 1, vibration: true, lights: true, lightColor: '#C9A25A' }); } catch (e) {} }
      await PushNotifications.addListener('registration', (t) => setPush(t.value));
      await PushNotifications.addListener('registrationError', (e) => console.warn('push registration', e));
      await PushNotifications.addListener('pushNotificationReceived', (n) => foreground(n.data, { title: n.title, body: n.body }));
      await PushNotifications.addListener('pushNotificationActionPerformed', (a) => openTicket(a.notification && a.notification.data && a.notification.data.ticket));
    })();
  }
  await nativeReady;
  let p = await PushNotifications.checkPermissions();
  if (p.receive !== 'granted' && ask) p = await PushNotifications.requestPermissions();
  if (p.receive !== 'granted') { if (S.signedIn) $('#pill').classList.add('show'); return false; }
  await PushNotifications.register();
  $('#pill').classList.remove('show');
  return true;
}

/* ── first screen extras ── */
function afterReveal() {
  if (S.shown) return; S.shown = true;
  if (!native && isIOS && !standalone && !sessionStorage.getItem('kolaa_ios_hint')) { sessionStorage.setItem('kolaa_ios_hint', '1'); setTimeout(showInstallIOS, 1200); }
  else if (!native && isAndroid && !standalone && APK_URL && !sessionStorage.getItem('kolaa_apk_hint')) { sessionStorage.setItem('kolaa_apk_hint', '1'); setTimeout(showInstallAndroid, 1200); }
}

/* ── Android: offer a newer Kolaa app when one is published (the help desk itself always updates by itself) ── */
async function checkUpdate() {
  if (!SITE_URL) return;
  try {
    const [{ App }, r] = await Promise.all([import('@capacitor/app'), fetch(SITE_URL + 'version.json', { cache: 'no-store' })]);
    const v = await r.json(), me = Number((await App.getInfo()).build || 0);
    if (!v.apkCode || Number(v.apkCode) <= me || LS.get('skip') === String(v.apkCode)) return;
    setTimeout(() => sheet('<div class="hd"><img src="kolaa/cool.png" alt=""><div><h2 id="sh-t">A new Kolaa is ready</h2><p>Version ' + (v.apkName || v.apkCode) + ' has improvements for the app itself. It takes a minute to install.</p></div></div>' +
      '<div class="acts"><button class="btn gh" id="sh-later">Later</button><button class="btn pri" id="sh-up">Update now</button></div>', () => {
      $('#sh-later').onclick = () => { LS.set('skip', String(v.apkCode)); closeSheet(); };
      $('#sh-up').onclick = () => { closeSheet(); window.open(SITE_URL + 'Kolaa.apk', '_system'); };
    }), 4000);
  } catch (e) {}
}

/* ── app life-cycle ── */
document.addEventListener('visibilitychange', () => { if (!document.hidden) toPage({ type: 'wake' }); });
if ('serviceWorker' in navigator && !native) {
  navigator.serviceWorker.addEventListener('message', (e) => { const m = e.data || {}; if (m.kolaa === 'sw' && m.type === 'open') openTicket(m.ticket); });
  sw();
}
if (native) {
  import('@capacitor/app').then(({ App }) => {
    App.addListener('backButton', () => { if ($('#sheet').classList.contains('show')) return closeSheet(); toPage({ type: 'back' }); });
    App.addListener('resume', () => toPage({ type: 'wake' }));
  });
  navBar(true);   // light gesture line over the navy splash (the status bar keeps light icons throughout)
  nativeAlerts(false);   // listeners first, so a tap on a notification that launched the app opens that request
  checkUpdate();
  import('@capacitor/device').then(({ Device }) => Device.getInfo()).then((i) => { S.model = [i.manufacturer, i.model].filter(Boolean).join(' ') + ' · Android ' + (i.osVersion || ''); }).catch(() => {});
}
if (TEST) window.__kolaa = { foreground, showAlertsSheet, showInstallIOS, showInstallAndroid };
loadDesk();
