/* LUKE web phone app: the service worker. It shows Web Push notifications, opens the right screen when one is tapped,
   and keeps a copy of the app's own files so the app opens (and says it is offline) when the PC cannot be reached.
   It never touches the /phone/ API and holds no token: an option button on a notification opens the app, which answers. */
'use strict';
const CACHE = 'luke-web-14';
const SHELL = ['./', 'index.html', 'app.css', 'app.js', 'theme.js', 'rec-worklet.js', 'manifest.webmanifest', 'icons/mark.png', 'icons/icon-192.png',
  'icons/badge-72.png'];
const BASE = new URL('./', self.registration.scope).pathname;          // /phone/app/

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).catch(() => {}).then(() => self.skipWaiting()));
});
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== self.location.origin || !u.pathname.startsWith(BASE)) return;     // the API: never
  e.respondWith(fetch(e.request).then((r) => {
    if (r.ok) { const copy = r.clone(); caches.open(CACHE).then((c) => c.put(e.request, copy)).catch(() => {}); }
    return r;
  }).catch(() => caches.match(e.request, { ignoreSearch: true }).then((r) => r || caches.match('index.html'))));
});

// a question you can answer with a yes or a no (the app's and the PC page's isYesNo)
const YESNO_RE = /^(?:should|shall|can|could|do|does|did|is|are|was|were|will|would|may|might|must|want|have|has|ok(?:ay)?)\b/i;
const isYesNo = (q) => { const s = String(q || '').trim().replace(/^[“"'(]+/, ''); return YESNO_RE.test(s) && !/\bor\b[^?]{0,80}\?\s*[”"’']?$/i.test(s); };
const PING = { needs_you: 'Something needs you.', permission: 'Something is waiting for your answer.', finished: 'Something has finished.', luke: 'Luke has said something.',
  reminder: 'A reminder has come due.', brief: 'Your brief is ready.', handoff: 'Something to continue on your phone.', result: 'A result is ready.' };

self.addEventListener('push', (e) => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (_) { d = {}; }
  const ping = !!d.ping;
  const title = ping ? 'LUKE' : String(d.title || 'LUKE').slice(0, 80);
  const body = ping ? (PING[d.kind] || 'Something new. Open LUKE to see it.') : String(d.body || '').slice(0, 240);
  let url = '#luke';
  if (d.kind === 'brief' || d.kind === 'result') url = '#today';                     // 1.3: the brief and results open Today
  else if (!ping && d.session_id) url = '#session=' + encodeURIComponent(d.session_id);
  else if (!ping && d.project_id) url = '#board=' + encodeURIComponent(d.project_id);
  // (1.3.1) the PC sends at most 200 characters: a command that fills them may go on, so it is looked at first (a tap opens it)
  const whole = !d.cut && String(d.body || '').length < 200;
  let actions = !ping && whole && d.session_id && d.sig && Array.isArray(d.options)
    ? d.options.slice(0, 2).map((o) => ({ action: 'opt-' + (o.n | 0), title: ((o.n | 0) + '. ' + String(o.label || '')).slice(0, 40) })) : [];
  // a project's yes-or-no question (2026-12-18): Yes and No open the app, which answers while the question still stands
  if (!ping && !d.session_id && d.kind === 'needs_you' && d.project_id && d.ask_id && isYesNo(d.body)) actions = [{ action: 'yes', title: 'Yes' }, { action: 'no', title: 'No' }];
  // a reminder (1.3): Done and Snooze open the app, which acts on it while it is still open on the PC
  if (!ping && d.kind === 'reminder' && d.task_id) actions = [{ action: 'done', title: 'Done' }, { action: 'snooze', title: 'Snooze 10 min' }];
  e.waitUntil(self.registration.showNotification(title, {
    body, tag: ping ? 'luke' : d.kind === 'reminder' && d.task_id ? 'r:' + d.task_id : String(d.project_id || d.kind || 'luke'), renotify: true,
    icon: 'icons/icon-192.png', badge: 'icons/badge-72.png',
    data: { url, session_id: d.session_id || '', sig: d.sig || '', project_id: d.project_id || '', ask_id: d.ask_id || '', task_id: d.task_id || '' }, actions,
  }));
});

self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  const d = e.notification.data || {};
  let url = d.url || '#luke';
  const m = /^opt-(\d+)$/.exec(e.action || '');
  if (m && d.session_id && d.sig) url = '#session=' + encodeURIComponent(d.session_id) + '&answer=' + m[1] + '&sig=' + encodeURIComponent(d.sig);
  else if ((e.action === 'done' || e.action === 'snooze') && d.task_id) url = '#task=' + encodeURIComponent(d.task_id) + '&op=' + e.action;
  else if ((e.action === 'yes' || e.action === 'no') && d.project_id) url = '#board=' + encodeURIComponent(d.project_id) + '&reply=' + e.action + '&ask=' + encodeURIComponent(d.ask_id || '');
  const target = new URL(BASE + url, self.location.origin).href;
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((cs) => {
    const c = cs.find((x) => new URL(x.url).pathname.startsWith(BASE));
    if (c) { c.postMessage({ open: url }); return c.focus(); }
    return self.clients.openWindow(target);
  }));
});
