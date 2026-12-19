/* Kolaa service worker: offline shell + background alerts (Firebase Cloud Messaging). */
import { initializeApp } from 'firebase/app';
import { getMessaging } from 'firebase/messaging/sw';
import { FIREBASE } from './config.js';

const CACHE = 'kolaa-' + __BUILD__;
const SHELL = ['./', './index.html', './app.js', './manifest.webmanifest', './icons/icon-192.png', './icons/icon-512.png', './icons/badge-96.png',
  './kolaa/hero.png', './kolaa/wave.png', './kolaa/cry.png', './kolaa/welcome.png', './kolaa/laugh.png',
  './sounds/kolaa_chime.mp3', './sounds/kolaa_alert.mp3', './sounds/kolaa_soft.mp3'];

self.addEventListener('install', (e) => { e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).catch(() => {}).then(() => self.skipWaiting())); });
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k.startsWith('kolaa-') && k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', (e) => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== 'GET' || u.origin !== self.location.origin) return;
  if (r.mode === 'navigate' || u.pathname.endsWith('.html') || u.pathname.endsWith('/') || u.pathname.endsWith('.js') || u.pathname.endsWith('.webmanifest')) {
    // fresh first, so updates arrive at once; fall back to the saved copy when offline
    e.respondWith(fetch(r).then((res) => { const cp = res.clone(); caches.open(CACHE).then((c) => c.put(r, cp)); return res; })
      .catch(() => caches.match(r, { ignoreSearch: true }).then((m) => m || caches.match('./index.html'))));
    return;
  }
  e.respondWith(caches.match(r).then((m) => m || fetch(r).then((res) => { if (res.ok) { const cp = res.clone(); caches.open(CACHE).then((c) => c.put(r, cp)); } return res; })));
});

// Tapping an alert opens that request (registered before Firebase's own handler).
self.addEventListener('notificationclick', (e) => {
  e.stopImmediatePropagation();
  e.notification.close();
  const raw = e.notification.data || {}, fcm = raw.FCM_MSG || {};
  const d = fcm.data || raw || {};
  const ticket = d.ticket || '';
  const link = d.link || (fcm.fcmOptions && fcm.fcmOptions.link) || (fcm.notification && fcm.notification.click_action) || './';
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((cs) => {
    const c = cs.find((x) => new URL(x.url).origin === self.location.origin);
    if (c) { c.postMessage({ kolaa: 'sw', type: 'open', ticket }); return c.focus(); }
    return self.clients.openWindow(ticket ? './?ticket=' + encodeURIComponent(ticket) : link);
  }));
});

getMessaging(initializeApp(FIREBASE));   // shows alerts that arrive while Kolaa is closed or in the background
