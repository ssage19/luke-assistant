/* LUKE web phone app (2026-12-18). Talks only to /phone/ on the address it was loaded from (Luke's phone listener,
   published on the tailnet by `tailscale serve`). The token lives in localStorage and goes in the Authorization header;
   there are no cookies. Every piece of server text is put in the page as text (textContent), never as HTML.
   Look and motion: docs/design.md (Apple-style, 2026-12-18). Icons: Lucide (ISC), drawn with createElementNS.

   The icon paths in ICONS are from Lucide (https://lucide.dev). ISC License. Copyright (c) Lucide Contributors;
   portions (arrow-up, check, chevron-*, search, square, terminal) derived from Feather, MIT, Copyright (c) 2013 Cole Bemis.
   Permission to use, copy, modify, and/or distribute this software for any purpose with or without fee is hereby granted,
   provided that the above copyright notice and this permission notice appear in all copies. THE SOFTWARE IS PROVIDED
   "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH REGARD TO THIS SOFTWARE. */
'use strict';
(() => {
  const VERSION = 'web-1';
  const $ = (id) => document.getElementById(id);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  // ---------------------------------------------------------------- small helpers
  function h(tag, props, ...kids) {
    const e = document.createElement(tag);
    if (props) for (const [k, v] of Object.entries(props)) {
      if (v == null || v === false) continue;
      if (k === 'class') e.className = v;
      else if (k === 'text') e.textContent = v;
      else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? '' : String(v));
    }
    for (const c of kids.flat()) if (c != null && c !== false) e.append(c instanceof Node ? c : document.createTextNode(String(c)));
    return e;
  }
  const store = {
    get(k) { try { return localStorage.getItem('luke.' + k); } catch (_) { return null; } },
    set(k, v) { try { if (v == null) localStorage.removeItem('luke.' + k); else localStorage.setItem('luke.' + k, v); } catch (_) { /* private mode */ } },
  };
  function ago(s) {
    s = Math.max(0, Math.round(s || 0));
    if (s < 60) return 'just now'; if (s < 3600) return Math.round(s / 60) + ' min ago';
    if (s < 86400) return Math.round(s / 3600) + ' h ago'; return Math.round(s / 86400) + ' d ago';
  }
  function clock(t) { try { return new Date(t * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }); } catch (_) { return ''; } }

  // ---------------------------------------------------------------- icons (Lucide, ISC licence) and motion
  const ICONS = {
    'message-circle': [['path', { d: 'M7.9 20A9 9 0 1 0 4 16.1L2 22Z' }]],
    'layout-list': [['rect', { width: 7, height: 7, x: 3, y: 3, rx: 1 }], ['rect', { width: 7, height: 7, x: 3, y: 14, rx: 1 }],
      ['path', { d: 'M14 4h7' }], ['path', { d: 'M14 9h7' }], ['path', { d: 'M14 15h7' }], ['path', { d: 'M14 20h7' }]],
    terminal: [['path', { d: 'm4 17 6-6-6-6' }], ['path', { d: 'M12 19h8' }]],
    settings: [['path', { d: 'M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z' }],
      ['circle', { cx: 12, cy: 12, r: 3 }]],
    mic: [['path', { d: 'M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z' }], ['path', { d: 'M19 10v2a7 7 0 0 1-14 0v-2' }], ['path', { d: 'M12 19v3' }]],
    square: [['rect', { width: 14, height: 14, x: 5, y: 5, rx: 2 }]],
    'arrow-up': [['path', { d: 'm5 12 7-7 7 7' }], ['path', { d: 'M12 19V5' }]],
    'chevron-down': [['path', { d: 'm6 9 6 6 6-6' }]],
    'chevron-up': [['path', { d: 'm18 15-6-6-6 6' }]],
    'chevron-left': [['path', { d: 'm15 18-6-6 6-6' }]],
    'chevron-right': [['path', { d: 'm9 18 6-6-6-6' }]],
    'wifi-off': [['path', { d: 'M12 20h.01' }], ['path', { d: 'M8.5 16.429a5 5 0 0 1 7 0' }], ['path', { d: 'M5 12.859a10 10 0 0 1 5.17-2.69' }],
      ['path', { d: 'M19 12.859a10 10 0 0 0-2.007-1.523' }], ['path', { d: 'M2 8.82a15 15 0 0 1 4.177-2.643' }],
      ['path', { d: 'M22 8.82a15 15 0 0 0-11.288-3.764' }], ['path', { d: 'm2 2 20 20' }]],
    search: [['circle', { cx: 11, cy: 11, r: 8 }], ['path', { d: 'm21 21-4.3-4.3' }]],
    check: [['path', { d: 'M20 6 9 17l-5-5' }]],
    smartphone: [['rect', { width: 14, height: 20, x: 5, y: 2, rx: 2, ry: 2 }], ['path', { d: 'M12 18h.01' }]],
    'folder-plus': [['path', { d: 'M12 10v6' }], ['path', { d: 'M9 13h6' }],
      ['path', { d: 'M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z' }]],
    plus: [['path', { d: 'M5 12h14' }], ['path', { d: 'M12 5v14' }]],
    'calendar-days': [['path', { d: 'M8 2v4' }], ['path', { d: 'M16 2v4' }], ['rect', { width: 18, height: 18, x: 3, y: 4, rx: 2 }], ['path', { d: 'M3 10h18' }],
      ['path', { d: 'M8 14h.01' }], ['path', { d: 'M12 14h.01' }], ['path', { d: 'M16 14h.01' }], ['path', { d: 'M8 18h.01' }], ['path', { d: 'M12 18h.01' }], ['path', { d: 'M16 18h.01' }]],
    'monitor-up': [['path', { d: 'm9 10 3-3 3 3' }], ['path', { d: 'M12 13V7' }], ['rect', { width: 20, height: 14, x: 2, y: 3, rx: 2 }], ['path', { d: 'M12 17v4' }], ['path', { d: 'M8 21h8' }]],
  };
  const NS = 'http://www.w3.org/2000/svg';
  function icon(name) {
    const s = document.createElementNS(NS, 'svg');
    for (const [k, v] of Object.entries({ viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': 1.75,
      'stroke-linecap': 'round', 'stroke-linejoin': 'round', class: 'i', 'aria-hidden': 'true', focusable: 'false' })) s.setAttribute(k, String(v));
    for (const [tag, at] of ICONS[name] || []) {
      const c = document.createElementNS(NS, tag);
      for (const [k, v] of Object.entries(at)) c.setAttribute(k, String(v));
      s.append(c);
    }
    return s;
  }
  function swapIcon(a, b, alt) { return h('span', { class: 'swap' + (alt ? ' alt' : ''), 'aria-hidden': 'true' }, icon(a), icon(b)); }
  const RM = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
  const motion = () => !RM.matches;
  /** one short pulse on the element that took an action (occasional moments only: docs/design.md motion 1 and 10) */
  function pulse(el) {
    if (!el || !motion()) return;
    el.classList.remove('pulse'); void el.offsetWidth; el.classList.add('pulse');
    el.addEventListener('animationend', () => el.classList.remove('pulse'), { once: true });
  }

  // ---------------------------------------------------------------- motion on the phone apps (2026-12-19)
  // Short (0.15-0.3 s), only when something changes, never at rest, all of it off under reduced motion (end state only).
  const EASE = 'cubic-bezier(.32,.72,0,1)';
  /** 3. accordion glide: the element's height goes from what it was to what it will be, so what is below slides.
      set(open) puts the element in its open or closed state; when closing, the content stays visible until the end. */
  function glide(el, set, open) {
    if (!el || !motion() || !el.isConnected || (!open && !el.getClientRects().length)) { set(open); return; }
    if (el._glideEnd) el._glideEnd();
    const h0 = el.offsetHeight;
    set(open);
    const h1 = el.offsetHeight;
    if (Math.abs(h1 - h0) < 1) return;
    if (!open) set(true);                               // closing: keep it shown while it shrinks
    heightRun(el, h0, h1, open ? null : () => set(false));
  }
  /** after a change made elsewhere (a card resolved, "n more waiting"): the box's height eases from what it was */
  function easeHeight(el, h0) {
    if (!el || !motion() || el._glideEnd || h0 == null || !el.getClientRects().length) return;
    const h1 = el.offsetHeight;
    if (Math.abs(h1 - h0) >= 1) heightRun(el, h0, h1, null);
  }
  function heightRun(el, h0, h1, after) {
    el.classList.add('gliding');
    el.style.transition = 'none'; el.style.height = h0 + 'px';
    void el.offsetHeight;
    el.style.transition = 'height .3s ' + EASE;
    el.style.height = h1 + 'px';
    let t = 0;
    const end = () => {
      clearTimeout(t); el.removeEventListener('transitionend', onEnd); el._glideEnd = null;
      el.style.transition = ''; el.style.height = ''; el.classList.remove('gliding');      // ends at its natural (auto) height
      if (after) after();
    };
    const onEnd = (e) => { if (e.target === el && e.propertyName === 'height') end(); };
    el.addEventListener('transitionend', onEnd);
    t = setTimeout(end, 420);
    el._glideEnd = end;
  }
  /** 4. filter reflow (FLIP): items keyed by data-flip glide from where they were to where they are now; a new one
      fades in. Only items that moved animate, so a poll that changes nothing animates nothing. */
  function flip(box, mutate) {
    if (!box || !motion() || !box.getClientRects().length) { mutate(); return; }
    const before = new Map();
    for (const c of box.querySelectorAll('[data-flip]')) { const r = c.getBoundingClientRect(); if (r.height) before.set(c.dataset.flip, r); }
    mutate();
    if (!before.size) return;
    for (const c of box.querySelectorAll('[data-flip]')) {
      const b = before.get(c.dataset.flip), a = c.getBoundingClientRect();
      if (!a.height) continue;
      if (!b) { c.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 150, easing: 'ease-out' }); continue; }
      const dx = b.left - a.left, dy = b.top - a.top;
      if (Math.abs(dx) < 1 && Math.abs(dy) < 1) continue;
      c.animate([{ transform: `translate(${dx}px,${dy}px)` }, { transform: 'none' }], { duration: 300, easing: EASE });
    }
  }
  /** 8. first appearance only: the items fade up 8 px one after another (30 ms apart, the first eight; the rest together) */
  const REVEALED = new Set(), REVEAL_UNTIL = {};
  function reveal(name, items) {
    items = items.filter((e) => e && !e.hidden && !e.classList.contains('skel'));
    if (REVEALED.has(name) || !items.length) return;
    REVEALED.add(name);
    if (!motion()) return;
    items.forEach((el, i) => el.animate([{ opacity: 0, transform: 'translateY(8px)' }, { opacity: 1, transform: 'none' }],
      { duration: 250, delay: Math.min(i, 8) * 30, easing: EASE, fill: 'backwards' }));
    REVEAL_UNTIL[name] = Date.now() + 250 + Math.min(items.length - 1, 8) * 30 + 30;
  }
  /** a poll that lands while the list is still fading up waits for it to finish, so the reveal is not cut short */
  function heldForReveal(name, fn) {
    const left = (REVEAL_UNTIL[name] || 0) - Date.now();
    if (left <= 0) return false;
    clearTimeout(S.timers['rv' + name]); S.timers['rv' + name] = setTimeout(fn, left);
    return true;
  }
  /** 2. a tab's count: springs in when it goes up, simply changes when it goes down */
  function setBadge(el, n) {
    const was = +(el.dataset.n || 0);
    el.dataset.n = String(n); el.hidden = !n; el.textContent = n || '';
    if (n > was && motion()) {
      el.classList.remove('pop'); void el.offsetWidth; el.classList.add('pop');
      el.dataset.pops = String(+(el.dataset.pops || 0) + 1);
      el.addEventListener('animationend', () => el.classList.remove('pop'), { once: true });
    }
  }
  /** 1. the selected tab's marker slides to it (placed without motion the first time) */
  function moveTabMark(tab) {
    const m = $('tabMark'); if (!m) return;
    const names = [...document.querySelectorAll('#tabs button')].map((b) => b.dataset.tab);
    const i = names.indexOf(tab === 'session' ? 'sessions' : tab === 'record' ? 'settings' : tab);
    m.hidden = i < 0;
    if (i < 0) return;
    m.style.setProperty('--ti', String(i));
    if (!m.classList.contains('ready')) requestAnimationFrame(() => requestAnimationFrame(() => m.classList.add('ready')));
  }
  /** 9. the header compacts while you read back up the conversation, and returns at its end (one class, set in a frame) */
  let hdrRaf = 0;
  function headerCompact() {
    hdrRaf = 0;
    const se = document.scrollingElement || document.documentElement;
    const on = S.tab === 'luke' && se.scrollHeight - window.innerHeight - window.scrollY > 120;
    const bar = $('bar');
    if (bar.classList.contains('compact') !== on) bar.classList.toggle('compact', on);
  }
  function onScroll() { if (!hdrRaf) hdrRaf = requestAnimationFrame(headerCompact); }

  const S = {
    token: store.get('token'), device: store.get('device') || '', tab: 'luke', seq: 0, feed: [], board: [], boardLoaded: false,
    sessions: [], sessionsLoaded: false, inbox: [], sessionId: null, session: null, live: null, conn: 'unknown', connNote: '',
    mic: 'idle', holding: false, speaking: false, voice: store.get('voice') === 'luke' ? 'luke' : 'off', prefs: null,
    open: new Set(), answer: null, feedRunning: false, feedCtl: null, sessBusy: false, freeFor: null, timers: {},
    // presentation only (2026-12-18): what was already drawn, what is shown before the server confirms it
    seen: new Set(), primed: false, seenQ: new Set(), qPrimed: false, promptSeen: '', pendingYou: null, sessPending: null,
    answering: null, pulseKey: '', query: '',
    // (2026-12-19) folds the user opened; whether "n more waiting" is open
    qOpen: new Set(), replyOpen: new Set(), cardsMore: false,
    // live cards, answers, header status (2026-12-18)
    status: null, pressed: new Map(), cardEls: new Map(), cardGone: new Map(), cardFirst: {}, earlier: false, pairing: '',
    // 1.3 (2026-12-21): Today, the list, workbench jobs, scheduled work, connections, the record
    today: null, tasks: null, wb: null, sched: null, conns: null, ledger: null, taskBusy: new Map(), tdLine: null, tdDraft: '',
  };

  // ---------------------------------------------------------------- the API
  class ApiError extends Error {
    constructor(status, error, message, body) { super(message); this.status = status; this.error = error; this.body = body || {}; }
  }
  const FRIENDLY = {
    unpaired: 'This phone is not paired, or was removed on the PC.', bad_code: 'That code is not right.',
    no_code: 'No pairing code is active. Make a new one on the PC.', locked: 'Too many wrong codes. Make a new code on the PC.',
    slow_down: 'Too many requests. Wait a moment.', expired: 'The confirmation ran out. Review it again.',
    used: 'That confirmation was already used.', mismatch: 'The text changed after review. Review it again.',
    permission_wait: 'It is waiting for permission. Answer it in Sessions.', not_linked: 'That session is not linked to Luke.',
    stale: 'That question has changed. Look at it again before you answer.', no_ack: 'The session did not confirm it received the message.',
    busy: 'Luke is still answering.', not_found: 'That session is not open any more.',
    gone: 'That question is no longer on its screen.', changed: 'The question on its screen has changed. Look again.',
    origin: 'This page may only be opened from Luke\'s own address.',
  };
  async function api(method, route, body, opt = {}) {
    const headers = { Accept: 'application/json' };
    if (opt.auth !== false) {
      if (!S.token) throw new ApiError(401, 'unpaired', FRIENDLY.unpaired);
      headers.Authorization = 'Bearer ' + S.token;
    }
    let payload;
    if (body instanceof Blob) { payload = body; headers['Content-Type'] = opt.type || 'application/octet-stream'; }
    else if (body !== undefined) { payload = JSON.stringify(body); headers['Content-Type'] = 'application/json'; }
    let r;
    try {
      // strict-origin: the page's own policy is no-referrer, and under it the Fetch standard sends a POST's Origin as
      // "null", which Luke refuses (Edge sends the real origin anyway; Safari may follow the standard).
      r = await fetch('/phone/' + route, { method, headers, body: payload, cache: 'no-store', credentials: 'omit',
        referrerPolicy: 'strict-origin', signal: opt.signal });
    } catch (e) {
      if (e && e.name === 'AbortError') throw e;
      throw new ApiError(0, 'network', 'Luke cannot be reached.');
    }
    if (!r.ok) {
      let d = {};
      try { d = await r.json(); } catch (_) { /* empty */ }
      const word = d.error || ({ 401: 'unpaired', 404: 'not_found', 429: 'slow_down' })[r.status] || 'http_' + r.status;
      throw new ApiError(r.status, word, d.message || FRIENDLY[word] || 'Luke answered ' + r.status + '.', d);
    }
    if (opt.raw) return r;
    const t = await r.text();
    return t ? JSON.parse(t) : {};
  }
  /** No word from Luke himself (no connection, or the network's own error page): something posted may still have arrived,
      so nothing says it was not sent (1.3.1). */
  const noWord = (e) => !(e instanceof ApiError) || e.status === 0 || /^http_5/.test(e.error);
  const notSent = (e, name) => noWord(e) ? 'Luke didn’t answer, so that may have gone to ' + name + '. Check there before you send it again.' : e.message;
  /** -> true when the phone was unpaired (callers stop). */
  function failed(e, quiet) {
    if (!e || e.name === 'AbortError') return false;
    if (e.status === 401) { forget('This phone was removed on the PC, or Luke no longer knows it. Pair it again.'); return true; }
    if (e.status === 0) setConn('off', 'The PC may be asleep or off, or Tailscale is off on the PC or this phone.');
    else if (e.status >= 502 && e.status <= 504) setConn('off', 'Your PC is on, but Luke isn\'t running on it. Start Luke on the PC.');
    else if (!quiet) toast(e.message, true);
    return false;
  }

  // ---------------------------------------------------------------- the bar, the banner, the tabs
  function setConn(c, note) {
    const was = S.conn;
    S.conn = c; S.connNote = note || '';
    const p = $('connPlate');
    p.className = 'conn' + (c === 'on' ? ' on' : c === 'off' ? ' off' : '');
    p.textContent = !S.token ? 'Not paired' : c === 'on' ? 'Online' : c === 'off' ? 'Offline' : 'Connecting';
    if (was !== c && (S.tab === 'luke' || S.tab === 'settings' || S.tab === 'board' || S.tab === 'sessions' || S.tab === 'today')) render();
  }
  function setAct() {
    const a = $('actPlate');
    let t = '', cls = 'act';
    if (S.mic === 'rec') { t = 'Listening'; cls += ' rec'; } else if (S.mic === 'send') { t = 'Heard'; cls += ' rec'; }
    else if (S.live && S.live.state === 'thinking') t = 'Thinking';
    else if (S.live && S.live.state === 'writing') t = 'Writing';
    else if (S.speaking) { t = 'Speaking'; cls += ' cloud'; }
    else if (S.live && S.live.state === 'error') { t = 'Failed'; cls += ' bad'; }
    // (2026-12-19) no "n need you" in the header: the tab badges say it. The word is for screen readers; the line shows it.
    a.textContent = t; a.className = cls + ' sr';
    voiceLine();
  }
  function toast(text, bad) {
    const t = $('toast');
    t.textContent = text; t.className = 'banner' + (bad ? ' bad' : ''); t.hidden = false;
    clearTimeout(S.timers.toast);
    S.timers.toast = setTimeout(() => { t.hidden = true; }, 4500);
  }
  function needCount() {
    return S.board.filter((p) => p.state === 'needs_you' || p.wait === 'permission').length;
  }
  function counts() {
    const nb = needCount(), ns = S.sessions.filter((s) => s.state === 'prompt' || (s.questions || []).length).length;
    setBadge($('boardCount'), nb); setBadge($('sessCount'), ns);
    setAct();
  }

  // ---------------------------------------------------------------- his voice line (the one continuous animation)
  const VL = { level: 0, raf: 0, slow: 0, mode: '', w: 0 };
  function vlMode() {
    if (S.mic === 'rec') return 'listen';
    if (S.speaking) return 'speak';
    if (S.mic === 'send' || (S.live && (S.live.state === 'thinking' || S.live.state === 'writing'))) return 'think';
    return 'idle';
  }
  /** the line's colours change with Settings > Appearance; the canvas reads them, so the next frame must repaint */
  function voiceLine(force) {
    const mode = vlMode();
    if (!force && mode === VL.mode && VL.w) return;
    VL.mode = mode;
    const bar = $('bar');
    for (const m of ['idle', 'think', 'listen', 'speak']) bar.classList.toggle('m-' + m, m === mode);
    cancelAnimationFrame(VL.raf); VL.raf = 0; clearInterval(VL.slow); VL.slow = 0;
    if (!motion() || document.visibilityState !== 'visible') { drawLine(0); return; }
    if (mode === 'idle') {                        // at rest: a soft breath, at most 10 frames a second
      drawLine(performance.now());
      VL.slow = setInterval(() => drawLine(performance.now()), 100);
      return;
    }
    const tick = (t) => { drawLine(t); VL.raf = requestAnimationFrame(tick); };
    VL.raf = requestAnimationFrame(tick);
  }
  function drawLine(t) {
    const c = $('voiceLine'); if (!c) return;
    const dpr = window.devicePixelRatio || 1, w = c.clientWidth, hgt = c.clientHeight;
    if (!w) return;
    if (c.width !== Math.round(w * dpr) || c.height !== Math.round(hgt * dpr)) { c.width = Math.round(w * dpr); c.height = Math.round(hgt * dpr); }
    VL.w = w;
    const g = c.getContext('2d'), css = getComputedStyle(document.documentElement), mode = VL.mode;
    const col = (n, d) => css.getPropertyValue(n).trim() || d;
    const mid = hgt / 2, glow = col('--glow', '0') === '1';
    g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, w, hgt);
    // (2026-12-19) no tick ruler any more: the line alone, calm, is the signature
    const colour = mode === 'listen' ? col('--listen', '#ff9f0a') : mode === 'speak' ? col('--purple', '#bf5af2') : col('--core', '#45e0f5');
    const s = t / 1000, live = motion() && t;
    // at rest the line breathes: brighter and, in dark, a wider glow, on a 3.2 s cycle; still when motion is off
    const breath = live && mode === 'idle' ? 0.5 + 0.5 * Math.sin(s * Math.PI * 2 / 3.2) : 0.5;
    g.lineCap = 'round';
    let amp = 0, k = 0.045, speed = 2, pos = -1;
    if (mode === 'idle') { amp = 0.6; k = 0.02; speed = 0.4; }                         // a very slow ripple
    else if (mode === 'think') pos = ((s % 1.6) / 1.6) * w * 1.2 - w * 0.1;            // the travelling pulse
    else if (mode === 'listen') { amp = Math.min(mid - 2, 1.5 + VL.level * 120); VL.level *= 0.9; k = 0.07; speed = 6; }
    else if (mode === 'speak') { amp = Math.min(mid - 2, 2 + 5 * Math.abs(Math.sin(s * 7.3) * Math.sin(s * 3.1))); k = 0.06; speed = 5; }
    if (!live) { amp = 0; pos = -1; }
    const bw = Math.max(10, w * 0.06), rich = mode === 'listen' || mode === 'speak';
    const trace = (alpha, width, a, phase) => {
      g.globalAlpha = alpha; g.lineWidth = width; g.strokeStyle = colour;
      g.beginPath();
      for (let x = 0; x <= w; x += 2) {
        const env = Math.sin(Math.PI * x / w);            // flat at both ends, like the mark
        let y = mid + a * env * env * Math.sin(x * k - s * speed + phase);
        if (pos > -1) { const d = (x - pos) / bw; y -= (mid - 2) * Math.exp(-d * d) * env; }
        if (x) g.lineTo(x, y); else g.moveTo(x, y);
      }
      g.stroke();
    };
    if (glow) { g.shadowColor = colour; g.shadowBlur = mode === 'idle' ? 3 + 6 * breath : 7; }   // a soft glow, dark only
    if (rich) trace(0.4, 1.25, amp * 0.7, 1.9);                                        // the second, fainter trace
    trace(mode === 'idle' ? 0.55 + 0.35 * breath : 1, mode === 'idle' ? 1.5 : 2, amp, 0);
    g.globalAlpha = 1; g.shadowBlur = 0;
  }

  // ---------------------------------------------------------------- screens
  function show(tab, opts = {}) {
    if (!S.token) tab = 'pair';
    const was = S.tab;
    S.tab = tab;
    for (const v of document.querySelectorAll('.view')) v.hidden = v.id !== 'v-' + tab;
    $('tabs').hidden = tab === 'pair';
    for (const b of document.querySelectorAll('#tabs button')) {
      const cur = b.dataset.tab === tab || (tab === 'session' && b.dataset.tab === 'sessions') || (tab === 'record' && b.dataset.tab === 'settings');
      if (cur) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
    }
    moveTabMark(tab);
    if (tab !== 'luke') $('bar').classList.remove('compact');
    if (tab === 'pair' && was !== 'pair' && motion()) { const v = $('v-pair'); v.classList.remove('enter'); void v.offsetWidth; v.classList.add('enter'); }
    if (!opts.keepHash) {
      const want = tab === 'session' && S.sessionId ? '#session=' + encodeURIComponent(S.sessionId) : '#' + tab;
      if (location.hash !== want) history.replaceState(null, '', want);
    }
    render();
    if (tab === 'settings') { reveal('settings', [...$('v-settings').children].filter((e) => e.tagName !== 'H2')); loadConns(); refreshSchedule(); }
    loops();
    if ((tab === 'luke' || tab === 'session') && !opts.noScroll) scrollEnd();
    else if (was !== tab) window.scrollTo(0, 0);
  }
  function render() {
    counts();
    if (S.tab === 'pair') renderPair();
    else if (S.tab === 'luke') { renderCards(); renderConvo(); renderLive(); }
    else if (S.tab === 'board') renderBoard();
    else if (S.tab === 'sessions') renderSessions();
    else if (S.tab === 'session') renderSession();
    else if (S.tab === 'settings') renderSettings();
    else if (S.tab === 'today') renderToday();
    else if (S.tab === 'record') renderRecord();
  }
  /** re-render a list without losing keyboard focus: the focused control's data-key is focused again afterwards */
  function keepFocus(fn) {
    const k = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.key : null;
    fn();
    if (k) { const e = document.querySelector('[data-key="' + CSS.escape(k) + '"]'); if (e) e.focus({ preventScroll: true }); }
  }
  function skeleton(n) {
    const out = [];
    for (let i = 0; i < n; i++) out.push(h('div', { class: 'skel', 'aria-hidden': 'true' }, h('span'), h('span')));
    return out;
  }
  function offlineCard() {
    return h('div', { class: 'offline', role: 'status' }, icon('wifi-off'), h('h3', { text: 'Luke can\'t be reached' }),
      h('p', { text: S.connNote || 'The PC may be asleep or off, or Tailscale is off on the PC or this phone.' }),
      h('button', { class: 'btn', type: 'button', text: 'Check Again', onclick: checkConn }));
  }

  // ---------------------------------------------------------------- pairing
  function guessName() {
    const ua = navigator.userAgent || '';
    const dev = /iPhone/.test(ua) ? 'iPhone' : /iPad/.test(ua) ? 'iPad' : /Android/.test(ua) ? 'Android' : 'Browser';
    return 'Web — ' + dev;
  }
  function renderPair() {
    const note = store.get('pairNote');
    $('pairNote').hidden = !note; $('pairNote').textContent = note || '';
    if (!$('pairName').value) $('pairName').value = guessName();
    setConn(S.conn);
  }
  /** inline check of the code as it is typed and when the field is left (docs/design.md, everyday UX 7) */
  // (2026-12-19) the code as six boxes: a digit moves on, Backspace on an empty box goes back, a pasted or filled-in
  // code fills them all (5. OTP auto-advance). codeValue() is what the single field's value was.
  const otpBoxes = () => [...document.querySelectorAll('#pairCode input')];
  function codeValue() { return otpBoxes().map((i) => i.value).join(''); }
  /** puts the digits of s into the boxes from box `from` on; -> the index of the box to focus next */
  function setCode(s, from = 0) {
    const bs = otpBoxes(), d = String(s || '').replace(/\D/g, '');
    if (!d) { if (!from) for (const b of bs) b.value = ''; return from; }
    if (d.length >= 6) from = 0;                       // a whole code: always from the first box
    let i = from;
    for (const ch of d.slice(0, 6 - from)) bs[i++].value = ch;
    for (const b of bs) b._v = b.value;
    return Math.min(i, 5);
  }
  function firstEmpty() { const bs = otpBoxes(), i = bs.findIndex((b) => !b.value); return bs[i < 0 ? 5 : i]; }
  function otpInit() {
    const bs = otpBoxes();
    bs.forEach((inp, i) => {
      inp._v = '';
      inp.addEventListener('focus', () => { try { inp.select(); } catch (_) { /* none */ } });
      inp.addEventListener('input', () => {
        const raw = inp.value;
        let d = raw.replace(/\D/g, '');
        const bad = raw !== d;
        if (d.length === 2 && inp._v && d.includes(inp._v)) d = d[0] === inp._v ? d[1] : d[0];      // typed over a digit
        if (d.length > 1) { const next = setCode(d, i); bs[next].focus(); }
        else { inp.value = d; inp._v = d; if (d && i < 5) bs[i + 1].focus(); }
        checkCode(false, bad);
      });
      inp.addEventListener('paste', (e) => {
        const t = (e.clipboardData && e.clipboardData.getData('text')) || '';
        const d = t.replace(/\D/g, '');
        if (!d) return;
        e.preventDefault();
        bs[setCode(d, i)].focus(); checkCode(false);
      });
      inp.addEventListener('keydown', (e) => {
        if (e.key === 'Backspace' && !inp.value && i > 0) { e.preventDefault(); bs[i - 1].value = ''; bs[i - 1]._v = ''; bs[i - 1].focus(); checkCode(false); }
        else if (e.key === 'ArrowLeft' && i > 0) { e.preventDefault(); bs[i - 1].focus(); }
        else if (e.key === 'ArrowRight' && i < 5) { e.preventDefault(); bs[i + 1].focus(); }
      });
    });
    $('pairCode').addEventListener('focusout', (e) => { if (!$('pairCode').contains(e.relatedTarget)) checkCode(true); });
  }
  function checkCode(final, bad) {
    const grp = $('pairCode'), hint = $('pairCodeHint'), n = codeValue().length;
    const invalid = (on) => { for (const e of [grp, ...otpBoxes()]) if (on) e.setAttribute('aria-invalid', 'true'); else e.removeAttribute('aria-invalid'); };
    if (bad) { hint.textContent = 'Digits only.'; hint.className = 'hint bad'; return false; }
    if (n === 6) { hint.textContent = 'Six digits. Press Pair.'; hint.className = 'hint good'; invalid(false); return true; }
    if (final && n) { hint.textContent = 'The code has six digits; this has ' + n + '.'; hint.className = 'hint bad'; invalid(true); return false; }
    hint.textContent = 'Six digits, from Luke\'s Settings on the PC.'; hint.className = 'hint'; invalid(false);
    return false;
  }
  async function pair(ev) {
    if (ev) ev.preventDefault();
    const code = codeValue(), err = $('pairErr');
    if (code.length !== 6) { checkCode(true); firstEmpty().focus(); return; }
    err.textContent = ''; $('pairBtn').disabled = true; $('pairBtn').textContent = 'Pairing…';
    try {
      const hi = await api('GET', 'hello', undefined, { auth: false });
      if (!hi || hi.api < 1) throw new ApiError(0, 'api', 'This address does not speak the phone API.');
      const r = await api('POST', 'pair', { code, device_name: ($('pairName').value || guessName()).slice(0, 60), app_version: VERSION }, { auth: false });
      S.token = r.token; S.device = r.device_id || '';
      store.set('token', S.token); store.set('device', S.device); store.set('pairNote', null);
      S.seq = 0; S.feed = []; S.board = []; S.boardLoaded = false; setCode(''); checkCode(false);
      S.primed = false; S.seen.clear();
      setConn('on');
      show('luke');
      if ('Notification' in window && Notification.permission === 'granted') pushOn(true);
      else toast('Paired. Turn on notifications in Settings to hear from Luke while this page is closed.');
    } catch (e) {
      err.textContent = e.error === 'bad_code' && e.body.tries_left != null ? e.message + ' ' + e.body.tries_left + ' tries left.'
        : e.status === 0 ? 'Luke can\'t be reached at this address. Check that Luke is running and Tailscale is on.' : e.message;
    } finally {
      $('pairBtn').disabled = false; $('pairBtn').textContent = 'Pair';
    }
  }
  function forget(why) {
    S.token = null; store.set('token', null); store.set('device', null); store.set('pairNote', why || null);
    if (S.feedCtl) S.feedCtl.abort();
    S.feed = []; S.board = []; S.sessions = []; S.inbox = []; S.live = null; S.seq = 0; S.pendingYou = null; S.status = null;
    // 1.3: nothing of the PC's day, list, jobs, schedule or record stays on an unpaired phone
    S.today = S.tasks = S.wb = S.sched = S.conns = S.ledger = S.tdLine = null; S.taskBusy.clear();
    for (const el of S.cardEls.values()) el.remove();
    S.cardEls.clear(); S.pressed.clear(); S.cardGone.clear();
    statusArea();
    pushLocalOff();
    show('pair');
  }

  // ---------------------------------------------------------------- the feed (long poll)
  async function feedLoop() {
    if (S.feedRunning) return;
    S.feedRunning = true;
    let first = true;
    try {
      while (S.token && document.visibilityState === 'visible') {
        try {
          S.feedCtl = new AbortController();
          const f = await api('GET', 'feed?since=' + S.seq + '&wait=' + (first ? 0 : 25), undefined, { signal: S.feedCtl.signal });
          first = false;
          setConn('on');
          if (typeof f.seq === 'number' && f.seq < S.seq) { S.seq = 0; S.feed = []; continue; }     // Luke started afresh
          if (f.items && f.items.length) addFeed(f.items);
          else if (!S.primed) { S.primed = true; if (S.tab === 'luke') renderConvo(); }
          if (typeof f.seq === 'number') S.seq = Math.max(S.seq, f.seq);
        } catch (e) {
          if (e && e.name === 'AbortError') break;
          if (failed(e, true)) break;
          await sleep(3000);
        }
      }
    } finally { S.feedRunning = false; }
  }
  function addFeed(items) {
    const have = new Set(S.feed.map((i) => i.seq));
    let events = false;
    for (const it of items) if (!have.has(it.seq)) { S.feed.push(it); if (it.kind === 'event') events = true; }
    S.feed.sort((a, b) => a.seq - b.seq);
    if (S.feed.length > 200) S.feed = S.feed.slice(-200);
    if (!S.primed) { for (const it of S.feed) S.seen.add(it.seq); S.primed = true; }     // what was there on opening: no motion
    if (S.live && S.live.state === 'done' && S.feed.some((i) => i.turn && i.turn === S.live.turn)) S.live = null;
    const pend = S.pendingYou;
    if (pend && pend.state !== 'failed' && S.feed.some((i) => i.kind === 'you' && i.text.trim() === pend.text && i.seq > pend.after)) S.pendingYou = null;
    if (events) { refreshBoard(); refreshSessions(); }
    const ev = (re) => items.some((i) => i.kind === 'event' && re.test(i.event || ''));
    if (ev(/^(?:reminder|missed|task)$/)) refreshTasks();           // a reminder's card comes from the list itself
    if (ev(/^result$/)) { refreshWorkbench(); refreshSchedule(); }
    // (1.3.1) not while you write in a card's Reply box: the line about its new question threw you away from it
    if (S.tab === 'luke') { renderCards(); renderConvo(); renderLive(); if (!(document.activeElement && document.activeElement.closest('.lcreply'))) scrollEnd(); }
    counts();
  }
  const EVENTS = {
    needs_you: ['Needs you', 'hot'], permission: ['Permission', 'hot'], finished: ['Done', 'done'], stalled: ['Stalled', 'bad'],
    sent: ['Sent to Claude', 'cloud'], asking: ['Waiting for you', 'hot'], not_sent: ['Not sent', 'bad'], limit: ['Usage limit', 'bad'],
    away: ['Away mode', 'hot'], opened: ['Opened', 'cloud'], waiting: ['Waiting at the PC', 'hot'], answered: ['Answered', 'cloud'],
    missed: ['Missed', 'hot'], task: ['', ''], connection: ['', ''], schedule: ['', ''],
  };
  // A session asking, a permission, a question and the usage limit are live cards at the top (2026-12-18), never
  // feed bubbles: the card goes with the thing itself, and leaves one quiet line when it is over.
  const COVERED = new Set(['needs_you', 'permission', 'asking', 'limit', 'reminder']);
  // 1.3: a workbench result is a card (until dismissed or copied back); a brief, a hand-off and a scheduled run's
  // result are Luke's own lines
  const covered = (i) => i.kind === 'event' && (COVERED.has(i.event) || (i.event === 'result' && !!i.job_id));
  const LUKE_EVENTS = new Set(['brief', 'handoff', 'result']);
  function startOfToday() { const d = new Date(); d.setHours(0, 0, 0, 0); return d.getTime() / 1000; }
  function renderConvo() {
    const box = $('convo');
    box.replaceChildren();
    if (S.conn === 'off') box.append(offlineCard());
    const heard = S.live && S.live.heard;
    const items = S.feed.filter((i) => !(S.live && i.kind === 'luke' && i.turn && i.turn === S.live.turn)
      && !(heard && i.kind === 'you' && i.text === heard) && !covered(i))
      .map((it) => ({ t: it.t || 0, it }))
      .concat(quietLoad().map((q) => ({ t: q.t / 1000, q })))
      .sort((a, b) => a.t - b.t);
    if (!items.length && !S.live && !S.pendingYou) {
      if (S.conn !== 'off') box.append(S.primed || !S.token ? h('div', { class: 'empty', text: 'Nothing said yet.' })
        : h('div', { class: 'list' }, skeleton(2)));
      return;
    }
    // today shown; anything older behind "Show earlier (n)", as on the PC
    const t0 = startOfToday(), old = items.filter((x) => x.t && x.t < t0), today = items.filter((x) => !x.t || x.t >= t0);
    if (old.length) {
      const wrap = h('div', { class: 'earlier', id: 'feedEarlier' });
      wrap.hidden = !S.earlier;
      box.append(h('button', { class: 'showearlier', id: 'showEarlier', type: 'button', 'aria-expanded': S.earlier ? 'true' : 'false', 'aria-controls': 'feedEarlier',
        text: S.earlier ? 'Hide earlier' : 'Show earlier (' + old.length + ')',
        onclick: () => glide($('convo'), (v) => { S.earlier = v; renderConvo(); }, !S.earlier) }), wrap);
      if (S.earlier) { for (const x of old) wrap.append(feedNode(x)); foldQuiet(wrap); }
    }
    for (const x of today) box.append(feedNode(x));
    foldQuiet(box); foldReplies();
  }
  // ---------------------------------------------------------------- the PC's message style (2026-12-19; 07-messages.css)
  // Three or more quiet lines in a row fold into one closed row: "n updates from your sessions · latest h:mm · Show".
  // Which runs are open is kept by the time of the run's first line, so a re-render keeps them as they were.
  function foldQuiet(root) {
    let run = [];
    const flush = () => {
      if (run.length >= 3) {
        const key = run[0].dataset.t || '', open = S.qOpen.has(key), last = run[run.length - 1];
        const list = h('div', { class: 'qfoldlist', id: 'qf-' + key });
        list.hidden = !open;
        const at = last.dataset.t ? clock(+last.dataset.t) : '';
        const btn = h('button', { class: 'qfoldbtn', type: 'button', 'aria-expanded': open ? 'true' : 'false', 'aria-controls': 'qf-' + key },
          h('span', { class: 'qfc', text: run.length + ' updates from your sessions' }), at ? h('span', { class: 'qft', text: 'latest ' + at }) : null,
          h('span', { class: 'qfa', text: open ? 'Hide' : 'Show' }));
        btn.addEventListener('click', () => {
          const on = list.hidden;
          glide(list, (v) => { list.hidden = !v; }, on);            // the run opens with its height (motion 3)
          if (on) S.qOpen.add(key); else S.qOpen.delete(key);
          btn.setAttribute('aria-expanded', on ? 'true' : 'false'); btn.lastChild.textContent = on ? 'Hide' : 'Show';
        });
        const f = h('div', { class: 'qfold' }, btn, list);
        run[0].before(f);
        list.append(...run);
      }
      run = [];
    };
    for (const e of [...root.children]) { if (e.classList.contains('qline') && !e.classList.contains('qmem')) run.push(e); else flush(); }
    flush();
  }
  // Luke's newest reply is always whole; an older one longer than about eight lines is cut to its first lines with a
  // fade and "Show all". One you opened stays open (by its seq).
  const REPLY_FOLD = { chars: 520, lines: 8 };
  const replyLong = (t) => String(t || '').length > REPLY_FOLD.chars || String(t || '').split('\n').length > REPLY_FOLD.lines;
  function foldReplies() {
    const all = [...document.querySelectorAll('#convo .msg.luke')];
    const newest = S.live && (S.live.text || S.live.state === 'thinking') ? null : all[all.length - 1];
    for (const el of all) {
      const old = el.querySelector(':scope > .rfold'); if (old) old.remove();
      el.classList.remove('clamped');
      if (el === newest || !replyLong(el.dataset.raw)) continue;
      const key = el.dataset.seq, open = S.replyOpen.has(key);
      el.classList.toggle('clamped', !open);
      const b = h('button', { class: 'rfold', type: 'button', 'aria-expanded': open ? 'true' : 'false', text: open ? 'Show less' : 'Show all' });
      b.addEventListener('click', () => {
        const on = el.classList.contains('clamped');
        glide(el.querySelector(':scope > .text'), (v) => el.classList.toggle('clamped', !v), on);
        if (on) S.replyOpen.add(key); else S.replyOpen.delete(key);
        b.setAttribute('aria-expanded', on ? 'true' : 'false'); b.textContent = on ? 'Show less' : 'Show all';
      });
      el.append(b);
    }
  }
  function feedNode(x) {
    if (x.q) return quietEl(x.q.text, x.q.t / 1000, '', x.q);
    const it = x.it;
    const when = h('time', { text: clock(it.t) }), fresh = !S.seen.has(it.seq);
    let node;
    if (it.kind === 'you') {
      // your words: a tinted bubble on the right ("You" for screen readers only)
      node = h('div', { class: 'msg you' }, h('div', { class: 'who' }, h('span', { class: 'wn sr', text: 'You' }),
        it.via === 'phone' ? phoneMark('from') : it.via === 'pc' ? h('span', { text: 'at the PC' }) : null, when),
      h('div', { class: 'text', text: it.text }));
    } else if (it.kind === 'luke') {
      // Luke: a blue-into-cyan rail on the left under a small blue LUKE
      node = h('div', { class: 'msg luke', 'data-seq': it.seq, 'data-raw': it.text || '' }, h('div', { class: 'who' }, h('span', { class: 'wn', text: 'Luke' }),
        it.turn ? phoneMark('to') : null, when), lukeText(it.text));
      if (it.event === 'reply' && it.project_id) node.append(actRow('Open Session', () => openSessionFor(it.project_id)));
    } else if (it.kind === 'event' && LUKE_EVENTS.has(it.event)) {
      // 1.3: the brief, "Continue X on your phone" and a scheduled run's result: Luke's lines, with Open Session
      node = h('div', { class: 'msg luke', 'data-seq': it.seq, 'data-raw': it.text || '' }, h('div', { class: 'who' }, h('span', { class: 'wn', text: 'Luke' }), when),
        lukeText(it.text || ''));
      const sid = it.event === 'handoff' ? it.session_id : it.event === 'result' && it.run_id ? runSession(it.run_id) : '';
      if (sid) node.append(actRow('Open Session', () => openSession(sid)));
      else if (it.event === 'handoff' && it.project_id) node.append(actRow('Show Project', () => openProject(it.project_id)));
    } else if (it.event === 'learned' && it.memory_id) {
      node = memLine(it);                // "Noted: …" with Undo (Luke learns from what you say, 2026-12-19)
    } else {
      // what was done (sent, opened, finished, away…): one quiet line, long ones cut to one line with More
      const [label] = EVENTS[it.event] || [String(it.event || 'Update'), ''];
      node = quietEl(it.text, it.t, label);
    }
    if (fresh && S.primed) node.classList.add('fresh');
    S.seen.add(it.seq);
    return node;
  }
  function phoneMark(how) {
    const s = h('span', { class: 'phico', role: 'img', 'aria-label': how === 'to' ? 'to your phone' : 'from your phone', title: how === 'to' ? 'to your phone' : 'from your phone' }, icon('smartphone'));
    return s;
  }
  // A memory Luke learned: saved at once, never asked about; Undo forgets it (only a learned one, by its id).
  const UNDONE = new Set();
  function memLine(it) {
    const tx = h('span', { class: 'qtx' });
    const gone = UNDONE.has(it.memory_id);
    setLong(tx, gone ? 'Forgotten.' : it.text, { max: 90 });
    const b = gone ? null : h('button', { class: 'qundo', type: 'button', text: 'Undo', 'aria-label': 'Undo: forget this' });
    if (b) b.addEventListener('click', async () => {
      b.disabled = true;
      try {
        await api('POST', 'memory/forget', { id: it.memory_id });
        UNDONE.add(it.memory_id); setLong(tx, 'Forgotten.', { max: 90 }); b.remove();
      } catch (e) { b.disabled = false; if (!failed(e, true)) toast(e.message || 'That could not be undone.', true); }
    });
    return h('div', { class: 'qline qmem', 'data-t': it.t ? String(Math.round(it.t)) : '' }, tx, b, it.t ? h('time', { text: clock(it.t) }) : null);
  }
  function quietEl(text, t, label, q) {
    const tx = h('span', { class: 'qtx' });
    setLong(tx, label ? label + ' · ' + text : text, { max: 90 });
    // 1.3: a change to your list (a snooze) can be taken back from its line
    const b = q && q.change && !q.gone ? h('button', { class: 'qundo', type: 'button', text: 'Undo', 'aria-label': 'Undo this change to your list' }) : null;
    if (b) quietUndo(q, tx, b);
    return h('div', { class: 'qline' + (b ? ' qmem' : ''), 'data-t': t ? String(Math.round(t)) : '' }, tx, b, t ? h('time', { text: clock(t) }) : null);
  }
  /** long things shorten: one line with "…" and More / Less (the PC page's setLong, built with h()) */
  function setLong(el, text, opt) {
    opt = opt || {}; text = String(text || '');
    const long = !!text && (!!opt.fit || text.length > (opt.max || 90) || /\n/.test(text));
    el.replaceChildren(); el.classList.toggle('lt', long); el.classList.remove('open');
    if (!long) { el.textContent = text; return el; }
    const t = h('span', { class: 'ltx', text });
    const b = h('button', { class: 'ltb', type: 'button', 'aria-expanded': 'false', text: 'More' });
    b.addEventListener('click', (e) => {
      e.stopPropagation();
      const on = !el.classList.contains('open');
      glide(el, (v) => el.classList.toggle('open', v), on);
      b.setAttribute('aria-expanded', on ? 'true' : 'false'); b.textContent = on ? 'Less' : 'More';
    });
    el.append(t, b);
    if (opt.fit && !/\n/.test(text)) requestAnimationFrame(() => { if (t.clientWidth && !el.classList.contains('open')) b.hidden = t.scrollWidth <= t.clientWidth + 1; });
    return el;
  }
  // quiet lines ("Heron Yard — allowed 1:42 PM"): kept on this phone, the last 40, two days
  function quietLoad() {
    try { const a = JSON.parse(store.get('quietLines') || '[]'); return Array.isArray(a) ? a.filter((x) => x && typeof x.text === 'string' && +x.t) : []; } catch (_) { return []; }
  }
  function addQuiet(text, t, extra) {
    // after the newest line it follows, even when this phone's clock is a little behind the PC's (feed times are the PC's)
    const last = S.feed.length ? (S.feed[S.feed.length - 1].t || 0) * 1000 + 1 : 0;
    t = Math.max(t || Date.now(), last);
    const a = quietLoad().filter((x) => x.t > Date.now() - 2 * 86400000);
    a.push(Object.assign({ t, text: String(text).slice(0, 300) }, extra || {}));
    store.set('quietLines', JSON.stringify(a.slice(-40)));
    if (S.tab === 'luke') renderConvo();
  }
  function actRow(label, fn) {
    return h('div', { class: 'act-row' }, h('button', { class: 'btn plain', type: 'button', onclick: fn }, label, icon('chevron-right')));
  }
  function scrollEnd() { requestAnimationFrame(() => window.scrollTo(0, document.body.scrollHeight)); }

  // ---------------------------------------------------------------- live cards (2026-12-18; the PC page's 38-cards.js)
  // One card per project at the top of the Luke tab, built from what the app already reads (sessions, the board, the
  // feed's usage and finished lines), changed in place, gone when the thing is over (leaving one quiet line).
  const YESNO_RE = /^(?:should|shall|can|could|do|does|did|is|are|was|were|will|would|may|might|must|want|have|has|ok(?:ay)?)\b/i;
  /** a question you can answer with a yes or a no: it opens like one and does not offer a choice ("A or B?") */
  function isYesNo(q) { const s = String(q || '').trim().replace(/^[“"'(]+/, ''); return YESNO_RE.test(s) && !/\bor\b[^?]{0,80}\?\s*[”"’']?$/i.test(s); }
  const Q_NONE_RE = /^(?:there (?:is|are) )?(?:nothing|none|no (?:\w+ )?(?:questions?|decisions?|actions?|input|answers?|replies|requests?|blockers?)|not (?:waiting|blocked))\b|\b(?:nothing|no one|none)\b[^?]{0,40}\b(?:waiting|needed|pending|needs? you|for you|required)\b/i;
  const Q_OPEN_RE = /^(?:should|shall|can|could|do|does|did|is|are|was|were|will|would|may|might|must|which|what|how|where|when|who|whom|whose|why|whether|have|has|want|ok(?:ay)?|(?:please\s+)?(?:confirm|approve|choose|pick|decide|select|review|tell me|let me know))\b/i;
  function isQuestion(q) {
    const s = String(q || '').trim().replace(/^(?:\s*(?:[-*•–]|\(?(?:\d{1,2}|[A-Za-z])[.)])\s+)+/, '').replace(/[\s"'“”‘’)\]*_.!]+$/, '').replace(/^[\s"'“”‘’(\[*_]+/, '');
    if (!s || Q_NONE_RE.test(s)) return false;
    return /\?$/.test(s) || Q_OPEN_RE.test(s) || /\b(?:please (?:confirm|approve|choose|pick|decide)|let me know (?:which|whether|if)|waiting (?:on|for) your (?:approval|decision|answer|go-ahead))\b/i.test(s);
  }
  /** a shell line with several commands ("git commit … && git log … && for w in …") is a list of one-liners */
  function splitCmds(cmd) {
    cmd = String(cmd || '').trim(); if (!cmd) return [];
    const out = []; let cur = '', q = '', i = 0;
    const push = () => { const s = cur.trim(); cur = ''; if (!s) return; if (out.length && /^(?:do|done|then|fi|else|elif|esac|\|)\b/.test(s)) out[out.length - 1] += ' ; ' + s; else out.push(s); };
    while (i < cmd.length) {
      const c = cmd[i], two = cmd.slice(i, i + 2);
      if (q) { cur += c; if (c === '\\' && q === '"' && i + 1 < cmd.length) { cur += cmd[i + 1]; i += 2; continue; } if (c === q) q = ''; i++; continue; }
      if (c === '"' || c === "'") { q = c; cur += c; i++; continue; }
      if (two === '&&' || two === '||') { push(); i += 2; continue; }
      if (c === ';' || c === '\n') { push(); i++; continue; }
      cur += c; i++;
    }
    push(); return out;                                    // all of them (1.3.1): what is left out would be allowed unseen
  }
  const NUMW = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve'];
  const numWord = (n) => NUMW[n] || String(n);
  /** (1.3.1) Luke could not read the whole command: it is not allowed from here, only declined in its session */
  const CUT = 'Only the first part of this command fits here. Allow it at the PC.';
  const allows = (p, o) => p.kind === 'permission' && !/^no\b/i.test(String(o.label || ''));
  const PKIND = { trust: 'Trust this folder?', plan: 'Approve the plan?', resume: 'Resume the conversation?', permission: 'Permission', ask: 'A question', question: 'A question' };
  const CARD_ORDER = { perm: 0, ask: 1, reminder: 2, prompt: 3, question: 4, window: 5, result: 6, usage: 7, done: 8 };     // the PC's order (1.3)
  const RESULT_MS = 12 * 3600000;
  const CARDS_SHOWN = 2;
  const CARD_GONE_MS = 2500, CARD_DONE_MS = 90000, CARD_PRESS_MS = 60000, USAGE_MS = 3 * 3600000;
  const cardKey = (pid, name) => 'p:' + (pid || norm(name));
  function dismissed() { try { return new Set(JSON.parse(store.get('dismissed') || '[]')); } catch (_) { return new Set(); } }
  function dismiss(k) { const d = [...dismissed(), k].slice(-60); store.set('dismissed', JSON.stringify(d)); }
  function optsOf(p) {
    return (p.options || []).map((o) => ({ n: o.n, label: String(o.label || o.text || '').replace(/^\d+\.\s*/, ''),
      free: !!o.free || /^type something/i.test(String(o.label || '')), chat: !!o.chat || /^chat about this/i.test(String(o.label || '')) }));
  }
  function cardsModel() {
    const out = new Map(), now = Date.now();
    // 1. a prompt on the screen of a session in Luke's window: answerable here
    for (const s of S.sessions) {
      if (s.state !== 'prompt' || !s.prompt) continue;
      const p = s.prompt, k = cardKey(s.project_id, s.name || s.folder), name = s.name || s.folder;
      const base = { key: k, name, sid: s.id, sig: p.sig || '', pid: s.project_id || '', resolves: true, open: true };
      if (!p.sure) { out.set(k, Object.assign(base, { kind: 'prompt', word: 'Needs you', title: name + ' has a prompt open', note: 'Luke can’t read it with certainty: open its session.', opts: [] })); continue; }
      const opts = optsOf(p);
      if (p.kind === 'permission') {
        const cmds = splitCmds(p.command);
        const yes = p.cut ? null : opts.find((o) => o.n === 1 && /^yes\b/i.test(o.label)) || opts.find((o) => /^yes\b/i.test(o.label));
        const no = p.cut ? null : opts.slice().reverse().find((o) => /^no/i.test(o.label));
        out.set(k, Object.assign(base, { kind: 'perm', word: 'Permission', cmds, yes, no, note: p.cut ? CUT : '', text: cmds.length ? '' : (p.title || p.question || ''),
          title: cmds.length > 1 ? `${name} wants to run ${numWord(cmds.length)} commands` : cmds.length ? `${name} wants to run a command` : `${name} wants your permission` }));
        continue;
      }
      if (p.kind === 'ask' || p.kind === 'question') {
        out.set(k, Object.assign(base, { kind: 'ask', word: 'Asking', title: name + ' is asking', text: String(p.question || p.title || ''),
          opts: opts.filter((o) => !o.chat && !o.free).slice(0, 6), free: opts.find((o) => o.free) || null }));
        continue;
      }
      out.set(k, Object.assign(base, { kind: 'prompt', word: 'Prompt', title: name + ': ' + (PKIND[p.kind] || 'a prompt'),
        text: String(p.question || p.title || ''), opts: opts.filter((o) => !o.chat && !o.free).slice(0, 4) }));
    }
    // 2. what the board says is waiting on you, for projects whose screen is not here (or not at a prompt)
    for (const p of S.board) {
      if (p.state !== 'needs_you' && p.wait !== 'permission') continue;
      const k = cardKey(p.id, p.name); if (out.has(k)) continue;
      const s = sessionFor(p.id);
      if (s && s.state === 'working') continue;                 // at work again: whatever was asked has been answered
      const base = { key: k, name: p.name, pid: p.id, row: p, resolves: true };
      if (p.wait === 'permission') {
        if (s && s.hosted) continue;                            // its screen here is the truth, and it shows no prompt
        const cmds = splitCmds(p.wants);
        out.set(k, Object.assign(base, { kind: 'perm', word: 'Permission', cmds, note: 'It is in a window of its own on the PC: allow or deny it there.',
          title: cmds.length > 1 ? `${p.name} wants to run ${numWord(cmds.length)} commands` : cmds.length ? `${p.name} wants to run a command` : `${p.name} wants your permission` }));
        continue;
      }
      if (p.wait === 'window') { out.set(k, Object.assign(base, { kind: 'window', word: 'Needs you', title: p.name + ' is asking you something', note: 'It is asking in its own window on the PC: answer it there.' })); continue; }
      const qs = (p.questions || []).filter(isQuestion);
      if (!qs.length) continue;
      out.set(k, Object.assign(base, { kind: 'question', word: 'Needs you', qs, ask: p.ask_id || '', yesno: qs.length === 1 && isYesNo(qs[0]),
        title: qs.length > 1 ? `${p.name} has ${numWord(qs.length)} questions` : p.name + ' is asking' }));
    }
    // 1.3: a reminder that has come due (from your list: it goes when it is done or snoozed, wherever that was done)
    for (const t of (S.tasks && S.tasks.tasks) || []) {
      if (t.state !== 'open' || !t.fired_t) continue;
      const k = 'r:' + t.id;
      out.set(k, { key: k, kind: 'reminder', name: t.text, title: t.text, task: t, resolves: true, goneWhat: 'cleared',
        text: t.every && t.every.label ? cap(t.every.label) : (t.due_label || '') });
    }
    // 1.3: a workbench job's result, until it is dismissed, copied back at the PC or started again
    const jobs = new Map(((S.wb && S.wb.jobs) || []).map((j) => [j.id, j]));
    for (const i of S.feed) {
      if (i.kind !== 'event' || i.event !== 'result' || !i.job_id || now - (i.t || 0) * 1000 > RESULT_MS) continue;
      const k = 'w:' + i.job_id, j = jobs.get(i.job_id);
      if (dismissed().has(k) || (j && j.state !== 'done' && j.state !== 'failed')) continue;
      const name = i.name || (j && j.name) || 'A job';
      const sid = j && j.session_id && S.sessions.some((x) => x.id === j.session_id) ? j.session_id : '';
      out.set(k, { key: k, dk: k, kind: 'result', name, dismiss: true, sid, open: !!sid,
        title: name + (j && j.state === 'failed' ? ' didn’t finish' : ' is done'), text: (j && wbLine(j)) || i.text || '', note: j ? wbNote(j) : '' });
    }
    // 3. the account's usage: Claude Code's own line, once for every session that shows it (3 hours)
    const lim = S.feed.slice().reverse().find((i) => i.kind === 'event' && i.event === 'limit' && now - (i.t || 0) * 1000 < USAGE_MS);
    if (lim) {
      const hit = !/\bnear|approach|\d+%/i.test(lim.text || ''), dk = 'u:' + norm(lim.text).slice(0, 80);
      if (!dismissed().has(dk)) out.set('usage', { key: 'usage', dk, kind: 'usage', word: hit ? 'Usage limit' : 'Near the limit', name: 'Claude', dismiss: true,
        title: hit ? 'Your Claude account has hit its usage limit' : 'Your Claude account is near its usage limit', text: lim.text || '' });
    }
    // 4. a long run that has finished: for a minute and a half, then one quiet line
    for (const i of S.feed) {
      if (i.kind !== 'event' || i.event !== 'finished' || now - (i.t || 0) * 1000 > CARD_DONE_MS) continue;
      const k = 'done:' + i.seq; if (dismissed().has(k) || out.has(cardKey(i.project_id, i.name))) continue;
      out.set(k, { key: k, dk: k, kind: 'done', word: 'Done', name: i.name || 'A project', pid: i.project_id || '', title: (i.name || 'A project') + ' has finished', dismiss: true });
    }
    return out;
  }
  /** (1.3.1) which prompt or question a card is about. An answer, and the mark a press leaves, belong to that one: never
      to whatever the same project asks next. */
  function askOf(c) { return c.kind === 'question' ? 'q:' + (c.ask || '') : c.kind === 'perm' || c.kind === 'ask' || c.kind === 'prompt' ? 's:' + (c.sig || '') : ''; }
  function markOf(c) { const m = S.pressed.get(c.key); return m && (!m.id || m.id === askOf(c)) ? m : null; }
  const takesWords = (c) => !c.over && ((c.kind === 'question' && !!c.pid) || (c.kind === 'ask' && !!c.sid && !!c.free));
  function cardSig(c) { const pr = markOf(c); return JSON.stringify([c.kind, c.title, c.text, c.note, c.cmds, c.qs, (c.opts || []).map((o) => o.n + o.label), c.sig, c.ask, c.yesno, !!c.free, !!c.over, pr ? pr.what : '']); }
  /** (2026-12-19) the cards glide to their new places when one resolves or moves (4. filter reflow), and the strip's
      height eases so the conversation below slides instead of jumping */
  function renderCards(noEase) {
    const host = $('cards'); if (!host) return;
    const ease = !noEase && S.primed && S.tab === 'luke' && !host._glideEnd;
    const h0 = ease ? (host.hidden ? 0 : host.offsetHeight) : null;
    flip(host, renderCardsNow);
    if (ease) easeHeight(host, h0);
  }
  function renderCardsNow() {
    const host = $('cards'); if (!host) return;
    let model; try { model = cardsModel(); } catch (e) { return; }
    const now = Date.now();
    for (const [k, c] of model) {
      S.cardGone.delete(k); if (!S.cardFirst[k]) S.cardFirst[k] = now;
      let el = S.cardEls.get(k);
      if (!el) { el = h('div', { class: 'lcard', 'data-key': k, 'data-flip': k }); S.cardEls.set(k, el); host.append(el);
        if (S.primed && motion()) { el.classList.add('wipe'); el.addEventListener('animationend', () => el.classList.remove('wipe'), { once: true }); } }
      const m = S.pressed.get(k);
      if (m && !markOf(c)) { S.pressed.delete(k); if (m.sent) addQuiet(m.line); else m.dropped = true; }     // it asks something new: this one is live
      cardFill(el, c);
    }
    for (const [k, el] of [...S.cardEls]) {
      if (model.has(k)) continue;
      const box = el._reply;                 // (1.3.1) words you have written are never taken away with the card
      if (box && (box.sending || box.inp.value.trim())) {
        if (!box.sending) cardFill(el, Object.assign({}, el._c, { over: true, title: el._c.name + ' isn’t asking that any more', note: 'Your words are still here.' }));
        continue;
      }
      const g = S.cardGone.get(k);
      if (g == null) { S.cardGone.set(k, now); clearTimeout(S.timers.cards); S.timers.cards = setTimeout(renderCards, CARD_GONE_MS + 150); continue; }
      if (now - g < CARD_GONE_MS) continue;
      S.cardGone.delete(k); S.cardEls.delete(k); delete S.cardFirst[k];
      const c = el._c, pr = S.pressed.get(k); S.pressed.delete(k); el.remove();
      // (the line's own time sits beside it)
      if ((pr && pr.noLine) || (c && c.over)) { /* its own line (with Undo) is already there; or its title said it had gone */ }
      else if (c && c.kind === 'reminder') addQuiet(`${c.name} — ${pr && pr.what ? pr.what : c.goneWhat}`);
      else if (c && c.resolves) addQuiet(`${c.name} — ${pr && pr.what ? pr.what : c.kind === 'perm' ? 'permission answered' : 'answered'}`);
      else if (c && c.kind === 'done') addQuiet(`${c.name} — finished`);
    }
    const order = [...S.cardEls.entries()].sort((a, b) => (CARD_ORDER[a[1]._c.kind] - CARD_ORDER[b[1]._c.kind]) || (S.cardFirst[a[0]] - S.cardFirst[b[0]]));
    order.forEach(([, el], i) => { if (host.children[i] !== el) host.insertBefore(el, host.children[i] || null); });
    // (2026-12-19) at most two cards shown whole; the rest wait behind "n more waiting"
    const extra = Math.max(0, order.length - CARDS_SHOWN);
    if (!extra) S.cardsMore = false;
    order.forEach(([, el], i) => { el.hidden = i >= CARDS_SHOWN && !S.cardsMore; });
    let more = $('cardsMore');
    if (extra) {
      if (!more) {
        more = h('button', { class: 'cardsmore', id: 'cardsMore', type: 'button' });
        more.addEventListener('click', () => glide(host, (v) => { S.cardsMore = v; renderCards(true); }, !S.cardsMore));
      }
      host.append(more);
      more.textContent = S.cardsMore ? 'Show fewer' : extra + ' more waiting';
      more.setAttribute('aria-expanded', S.cardsMore ? 'true' : 'false');
    } else if (more) more.remove();
    host.hidden = !S.cardEls.size;
  }
  function cardFill(el, c) {
    el._c = c; const sig = cardSig(c); if (el._sig === sig) return;
    const pr = markOf(c), wipe = el.classList.contains('wipe'), box = el._reply, about = askOf(c) + (c.over ? ' over' : '');
    // not while you write in it, unless it asks something else by now (1.3.1: the old question used to stay on screen)
    if (box && el.contains(box.f) && !pr && el._about === about) return;
    el._sig = sig; el._about = about;
    const at = box && box.inp === document.activeElement ? [box.inp.selectionStart, box.inp.selectionEnd] : null;
    const moved = !!box && (c.over || box.id !== askOf(c));
    el.className = 'lcard k-' + c.kind + (wipe ? ' wipe' : '') + (pr ? ' answered' : '');
    el.setAttribute('role', 'group'); el.setAttribute('aria-label', (c.kind === 'reminder' ? 'Reminder: ' : '') + c.title);
    el.replaceChildren();
    // (2026-12-19) the title alone: the status word beside it ("Needs you", "Permission") said the same thing again
    const head = h('div', { class: 'lch' }, h('span', { class: 'lctitle', text: c.title + (pr ? ' · ' + (pr.label || 'Answered') : '') }));
    if (c.dismiss) head.append(h('button', { class: 'lcx', type: 'button', 'aria-label': 'Dismiss', title: 'Dismiss', text: '✕',
      onclick: () => { dismiss(c.dk || c.key); S.cardGone.set(c.key, 0); renderCards(); } }));
    el.append(head);
    if (c.cmds && c.cmds.length) {
      // the first command and the last (the one that matters is often at the end); those between behind "+n more"
      const n = c.cmds.length, mid = (i) => i > 0 && i < n - 1;
      const ol = h('ol', { class: 'lccmds' }); c.cmds.forEach((cm, i) => { const li = setLong(h('li', { value: i + 1 }), cm, { fit: true }); li.hidden = mid(i); ol.append(li); });
      el.append(ol);
      if (n > 2) {
        const more = h('button', { class: 'ltb lcmore', type: 'button', 'aria-expanded': 'false', text: '+' + (n - 2) + ' more' });
        more.addEventListener('click', () => {
          const on = more.getAttribute('aria-expanded') !== 'true';
          glide(ol, (v) => [...ol.querySelectorAll('li[value]')].forEach((li, i) => { if (!mid(i)) return; li.hidden = !v; const t = li.querySelector('.ltx'), b = li.querySelector('.ltb'); if (v && !li.classList.contains('open')) b.hidden = t.scrollWidth <= t.clientWidth + 1; }), on);     // More only where a line is cut: it could not be measured while hidden
          more.setAttribute('aria-expanded', on ? 'true' : 'false'); more.textContent = on ? 'Less' : '+' + (n - 2) + ' more';
        });
        ol.insertBefore(h('li', { class: 'lcgap' }, more), ol.lastChild);
      }
    }
    if (c.text) el.append(setLong(h('div', { class: 'lcq' }), c.text, { max: 140 }));
    if (c.qs) { const box = h(c.qs.length > 1 ? 'ol' : 'div', { class: 'lcqs' }); for (const q of c.qs) box.append(setLong(h(c.qs.length > 1 ? 'li' : 'div', { class: 'lcq' }), q, { max: 140 })); el.append(box); }
    if (c.note) el.append(h('div', { class: 'lcnote', text: c.note }));
    const row = h('div', { class: 'lcacts' }); el._row = row;
    const btn = (label, cls, go, desc) => { const b = h('button', { class: 'btn small' + (cls ? ' ' + cls : ''), type: 'button', text: label, 'aria-label': desc || null }); b.disabled = !!pr; b.addEventListener('click', () => { if (!b.disabled) go(b); }); row.append(b); return b; };
    if (c.over) { /* nothing to answer any more */ }
    else if (c.kind === 'perm' && c.sid) {
      if (c.yes) btn('Allow', 'prominent', () => cardPress(c, c.yes, 'allowed'), `Allow: press ${c.yes.n} (${c.yes.label}) in ${c.name}`);
      if (c.no) btn('Deny', 'danger', () => cardPress(c, c.no, 'denied'), `Deny: press ${c.no.n} (${c.no.label}) in ${c.name}`);
    }
    if (!c.over && (c.kind === 'ask' || c.kind === 'prompt') && c.sid) (c.opts || []).forEach((o, i) => btn(o.label || String(o.n), i === 0 && c.kind === 'ask' ? 'prominent' : '', () => cardPress(c, o, 'answered “' + o.label + '”'), `Answer ${c.name}: ${o.label}`));
    if (c.kind === 'ask' && takesWords(c)) btn('Reply…', 'reply', () => cardReplyBox(c, el));
    if (c.kind === 'question' && !c.over) {
      if (c.yesno) { btn('Yes', 'prominent', () => cardAnswer(c, 'Yes.')); btn('No', '', () => cardAnswer(c, 'No.')); }
      btn('Reply…', 'reply' + (c.yesno ? '' : ' prominent'), () => cardReplyBox(c, el));
    }
    if (c.kind === 'reminder') {
      btn('Done', 'prominent', () => taskPress(c, 'done', {}), `Mark “${c.title}” done`);
      btn('Snooze 10 min', '', () => taskPress(c, 'snooze', { minutes: 10 }), 'Remind me again in ten minutes');
      const later = btn('Later…', '', () => taskLater(c, el, row, later), 'Choose a later time');
      later.setAttribute('aria-haspopup', 'true'); later.setAttribute('aria-expanded', 'false');
    }
    if (c.open && c.sid) btn(c.kind === 'result' ? 'Open Session' : 'Open', 'plain', () => openSession(c.sid), 'Open ' + c.name + '’s session');
    if ((c.kind === 'window' || (c.kind === 'perm' && !c.sid)) && c.pid) btn('Show', 'plain', () => openProject(c.pid), 'Show ' + c.name + ' in Projects');
    if (moved && !pr) btn('Close', 'plain', () => { el._reply = null; el._sig = ''; el._about = ''; if (c.over) S.cardGone.set(c.key, 0); renderCards(); }, 'Close your answer to ' + c.name);
    if (row.childNodes.length) el.append(row);
    if (box && !box.sending && !pr) {                    // the box you had open, with your words in it
      if (c.over ? box.said() === FRIENDLY.stale : moved && !box.said()) box.say(c.over ? '' : FRIENDLY.stale);
      box.go.disabled = !takesWords(c);
      el.insertBefore(box.f, row.parentNode === el ? row : null);
      if (at) { box.inp.focus({ preventScroll: true }); try { box.inp.setSelectionRange(at[0], at[1]); } catch (_) { /* none */ } }
    }
  }
  // Optimistic: the card says "· Answered" at once and its buttons go; it corrects itself if the answer did not take.
  function cardMark(c, what) {
    const m = { what, t: Date.now(), id: askOf(c), line: c.name + ' — ' + what };
    S.pressed.set(c.key, m);
    const el = S.cardEls.get(c.key); if (el) { el._sig = ''; cardFill(el, el._c); if (markOf(el._c)) pulse(el); }
    if (S.tab === 'board') renderBoard();
    setTimeout(() => { if (S.pressed.get(c.key) === m) cardUnmark(c, m); }, CARD_PRESS_MS);
    return m;
  }
  /** it went: the mark stands, an unsent answer to the same question is let go */
  function cardSent(c, m) {
    m.sent = true; if (m.dropped) addQuiet(m.line);
    const el = S.cardEls.get(c.key); if (el && el._reply && el._reply.id === m.id) el._reply = null;
  }
  /** it did not: only its own mark is taken back (another question's may stand there by now) */
  function cardUnmark(c, m) {
    if (S.pressed.get(c.key) === m) S.pressed.delete(c.key);
    const el = S.cardEls.get(c.key); if (el) el._sig = '';
    renderCards(); if (S.tab === 'board') renderBoard();
  }
  async function cardPress(c, o, what) {
    const m = cardMark(c, what);
    try { await api('POST', 'session/answer', { id: c.sid, sig: c.sig, n: o.n }); cardSent(c, m); }
    catch (e) {
      cardUnmark(c, m);
      if (!failed(e, true)) toast(c.name + ': ' + (noWord(e) ? 'Luke didn’t answer, so I can’t tell whether that was pressed. Open its session to see.' : 'nothing was pressed — ' + e.message), true);
    }
    refreshSessions();
  }
  /** a project's question: your answer goes to the conversation that asked, as a reply (POST /phone/reply), with the
      question it was given to ('' when it answers none): Luke refuses it (409) when something else is asked by now, or
      when it went nowhere. boxed: from the Reply box, which says so itself. -> null, or why it did not go {why, moved} */
  async function cardAnswer(c, text, boxed) {
    const m = cardMark(c, 'answered “' + text.replace(/[.]$/, '').slice(0, 40) + '”');
    try {
      const r = await api('POST', 'reply', { project_id: c.pid, text, ask_id: c.ask || '' });
      cardSent(c, m); if (r && r.text) toast(r.text);
      setTimeout(refreshBoard, 2500);
      return null;
    } catch (e) {
      const why = notSent(e, c.name), moved = e.error === 'stale', look = refreshBoard();
      cardUnmark(c, m); if (!failed(e, true) && !boxed) toast(why, true);
      if (moved) await look;
      return { why, moved };
    }
  }
  async function cardFree(c, text) {
    const m = cardMark(c, 'answered “' + text.slice(0, 40) + '”');
    try { await api('POST', 'session/answer', { id: c.sid, sig: c.sig, n: c.free.n, text }); cardSent(c, m); refreshSessions(); return null; }
    catch (e) {
      const why = notSent(e, c.name), moved = e.error === 'changed' || e.error === 'gone', look = refreshSessions();
      cardUnmark(c, m); failed(e, true);
      if (moved) await look;
      return { why, moved };
    }
  }
  /** Your own words to a card. The box belongs to the question it was opened on (1.3.1): when that changes it says so, once,
      under the box. Words changed after that are for the question on the card; untouched ones go nowhere on the first Send,
      so you see what is asked now. What you wrote stays until it has gone. */
  function cardReplyBox(c, el) {
    if (el._reply) { el._reply.inp.focus(); return; }
    // (2026-12-19) a floating label (7): the words in the box become a small label above what you write
    const inp = h('input', { type: 'text', placeholder: ' ', maxlength: 2000, enterkeyhint: 'send' });
    const go = h('button', { class: 'btn small prominent', type: 'button', text: 'Send' });
    const note = h('div', { class: 'lcnote lcin-note', role: 'status' });
    const f = h('div', { class: 'lcreply' }, h('div', { class: 'lcin' }, h('label', { class: 'fl' }, inp, h('span', { class: 'fl-l', text: 'Your answer to ' + c.name })), go), note);
    const r = { id: askOf(c), c, f, inp, go, sending: false, typed: 0, said: () => note.textContent, say: (s) => { if (note.textContent !== s) note.textContent = s; } };
    // told that it has changed, with the new question on the card: from here on the words are for that one
    const look = (why) => { if (takesWords(el._c)) { r.id = askOf(el._c); r.c = el._c; } r.say(why); };
    const send = async () => {
      const t = inp.value.trim(); if (!t || r.sending || go.disabled) return;
      if (r.id !== askOf(el._c)) { look(FRIENDLY.stale); pulse(note); return; }
      inp.blur(); r.sending = true; f.remove();
      const bad = await (r.c.kind === 'ask' ? cardFree(r.c, t) : cardAnswer(r.c, t, true));
      r.sending = false;
      if (!bad) { if (el._reply === r) el._reply = null; return; }
      if (bad.moved) look(bad.why); else r.say(bad.why);
      el._sig = ''; renderCards();
    };
    go.addEventListener('click', send);
    inp.addEventListener('input', () => {
      // an edit under the note means you have read it, unless you were simply still typing when the question changed
      const on = Date.now() - r.typed < 1000; r.typed = Date.now();
      if (!on && r.id !== askOf(el._c) && takesWords(el._c) && r.said() === FRIENDLY.stale) look('');
    });
    inp.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); send(); } else if (e.key === 'Escape') { f.remove(); el._reply = null; } });
    el._reply = r; el.insertBefore(f, el._row); inp.focus();
  }

  // ---------------------------------------------------------------- one line per session: what it is doing (2026-12-18)
  function sessSummary(s) {
    if (!s) return '';
    const p = S.board.find((b) => b.id === s.project_id), gist = p && p.standing ? String(p.standing).replace(/\s+/g, ' ').trim() : '';
    if (s.state === 'gone') return 'Ended. Its conversation is kept on the PC.';
    if (s.state === 'prompt' && s.prompt) {
      const pr = s.prompt;
      if (!pr.sure) return 'A prompt is open on its screen';
      if (pr.kind === 'permission') return 'Waiting for your permission' + (pr.command ? ': ' + splitCmds(pr.command).join(' · ') : '');
      if (pr.kind === 'ask' || pr.kind === 'question') return 'Asking you: ' + (pr.question || pr.title || '');
      return 'Waiting at a prompt: ' + (PKIND[pr.kind] || pr.kind);
    }
    const others = S.sessions.filter((x) => x.id !== s.id && (x.state === 'prompt' || (x.questions || []).some(isQuestion))).length;
    if (s.state === 'working') return ['Working', gist, others ? numWord(others) + (others > 1 ? ' others need you' : ' other needs you') : 'nothing needs you'].filter(Boolean).join(' · ');
    const q = (s.questions || []).find(isQuestion);
    if (q) return 'Asking you: ' + q;
    if (s.state === 'input') return ['Ready for your next message', gist].filter(Boolean).join(' · ');
    if (s.state === 'open') return ['Open in a window on the PC', gist].filter(Boolean).join(' · ');
    return 'Starting';
  }

  // ---------------------------------------------------------------- status in the header: only an "Away" chip (2026-12-19)
  // The provider and the project in focus were a second line under his name; they went (Settings > More has the model).
  async function refreshStatus() {
    try { S.status = await api('GET', 'status'); statusArea(); if (S.tab === 'settings') renderSettings(); } catch (e) { failed(e, true); }
  }
  /** Away mode's line in Settings: the check is promised only while Luke has not said it is missing (guard, 1.3.1) */
  function awayLine() {
    const a = (S.status && S.status.away) || {};
    if (a.guard !== false) return 'Risky commands ask you first.';
    if (a.on && !a.can_install && a.text) return a.text;                          // the PC's own reason (hooks are off there…)
    return a.on ? 'On, but risky commands won’t wait for you: its check isn’t in place on your PC.' : 'The check that holds risky commands isn’t set up on your PC.';
  }
  function statusArea() {
    const st = S.status;
    $('stAway').hidden = !(S.token && st && st.away && st.away.on);
  }

  // ---------------------------------------------------------------- talking to Luke
  const busy = () => (S.live && S.live.state !== 'done' && S.live.state !== 'error') || S.mic !== 'idle';
  function renderLive() {
    const box = $('live');
    box.replaceChildren();
    const l = S.live, p = S.pendingYou;
    composerButtons();
    const talk = $('talkBtn');
    talk.disabled = !!(S.live && busy() && S.mic === 'idle');
    // (2026-12-19) no caption on the button: its name says it, and the box says what is happening while you hold it
    $('talkLabel').textContent = S.mic === 'rec' ? 'Release to Send' : S.mic === 'send' ? 'Sending…' : busy() ? 'Wait for Luke' : 'Hold to Talk';
    $('sayText').placeholder = S.mic === 'rec' ? 'Listening… let go to send' : 'Message Luke';
    talk.classList.toggle('on', S.mic === 'rec');
    $('talkIcon').classList.toggle('alt', S.mic === 'rec');
    setAct();
    // what you said, shown at once (Doherty: before the server answers)
    if (p) box.append(h('div', { class: 'msg you' }, h('div', { class: 'who' }, h('span', { class: 'wn sr', text: 'You' })), h('div', { class: 'text', text: p.text }),
      h('div', { class: 'state-line' + (p.state === 'failed' ? ' bad' : ''), text: p.state === 'sending' ? 'Sending…' : p.state === 'sent' ? 'Sent' : 'Not sent. ' + (p.error || '') })));
    if (S.mic === 'send') box.append(h('div', { class: 'msg you' }, h('div', { class: 'who' }, h('span', { class: 'wn sr', text: 'You' })),
      h('div', { class: 'state-line', text: 'Heard. Working out what you said…' })));
    if (!l) return;
    if (l.heard) box.append(h('div', { class: 'msg you' }, h('div', { class: 'who' }, h('span', { class: 'wn sr', text: 'You' }), h('span', { text: 'said' })),
      h('div', { class: 'text heard', text: l.heard })));
    const err = l.state === 'error';
    const card = h('div', { class: 'msg luke live-reply' }, h('div', { class: 'who' }, h('span', { class: 'wn', text: 'Luke' }),
      h('span', { text: err ? 'could not answer' : l.state === 'thinking' ? 'thinking…' : l.state === 'writing' ? 'writing…' : '' })));
    if (l.text) card.append(lukeText(l.text));
    if (err) card.append(h('div', { class: 'state-line bad', text: l.error || 'Luke could not answer.' }));
    const row = h('div', { class: 'row' });
    if (S.speaking) row.append(h('button', { class: 'btn plain', type: 'button', text: 'Stop Voice', onclick: stopAudio }));
    if (!busy()) row.append(h('button', { class: 'btn plain', type: 'button', text: 'Dismiss', onclick: () => { S.live = null; renderConvo(); renderLive(); } }));
    if (row.childNodes.length) card.append(row);
    box.append(card);
  }
  /** the send arrow shows only when there is text; otherwise the talk button sits there (2026-12-19) */
  function composerButtons() {
    const has = !!$('sayText').value.trim();
    $('sayBtn').hidden = !has; $('talkBtn').hidden = has && S.mic === 'idle';
    $('sayBtn').disabled = busy() || !has;
  }
  async function say(ev) {
    if (ev) ev.preventDefault();
    const box = $('sayText'), text = box.value.trim();
    if (!text || busy()) return;
    unlockAudio(); stopAudio();
    S.pendingYou = { text, state: 'sending', after: S.seq };
    S.live = { turn: '', heard: '', text: '', state: 'thinking' };
    box.value = ''; grow(box); renderLive(); scrollEnd();
    try {
      const r = await api('POST', 'chat', { text, speak: S.voice === 'luke' });
      if (S.pendingYou && S.pendingYou.text === text) S.pendingYou.state = 'sent';
      await follow(r.turn, '');
    } catch (e) {
      if (e.status === 409) box.value = text;
      if (S.pendingYou && S.pendingYou.text === text) { S.pendingYou.state = 'failed'; S.pendingYou.error = e.message; }
      S.live = { turn: '', heard: '', text: '', state: 'error', error: e.message }; renderLive();
      failed(e, true);
    }
  }
  async function follow(id, heard) {
    S.live = { turn: id, heard, text: '', state: 'thinking' }; renderConvo(); renderLive(); scrollEnd();
    let got = 0, misses = 0;
    const until = Date.now() + 180000;
    while (Date.now() < until) {
      let p;
      try { p = await api('GET', 'turn?id=' + encodeURIComponent(id) + '&after=' + got); } catch (e) {
        if (e.status === 401 || e.status === 404 || ++misses > 10) throw e;
        await sleep(1000); continue;
      }
      misses = 0;
      if (!S.live || S.live.turn !== id) return;
      S.live.text += p.text || ''; got = p.length || S.live.text.length;
      S.live.state = p.state; S.live.error = p.error || '';
      renderLive(); scrollEnd();
      if (p.state === 'done' || p.state === 'error') { if (p.state === 'done') speakTurn(id); return; }
      await sleep(400);
    }
    S.live.state = 'error'; S.live.error = 'Luke took too long.'; renderLive();
  }

  // ---------------------------------------------------------------- his voice
  let audioEl = null, silent = null;
  function silentUrl() {
    if (silent) return silent;
    const b = new ArrayBuffer(44 + 320), v = new DataView(b);
    wavHeader(v, 160, 16000);
    silent = URL.createObjectURL(new Blob([b], { type: 'audio/wav' }));
    return silent;
  }
  function unlockAudio() {           // iPhone: a sound may only start inside a tap; this one is silent and unlocks the element
    try {
      if (!audioEl) audioEl = new Audio();
      if (S.speaking) return;
      audioEl.src = silentUrl();
      const p = audioEl.play(); if (p) p.catch(() => {});
    } catch (_) { /* no audio */ }
  }
  function stopAudio() {
    if (audioEl) { try { audioEl.pause(); } catch (_) { /* none */ } }
    if (S.speaking) { S.speaking = false; renderLive(); }
  }
  async function speakTurn(id) {
    if (S.voice !== 'luke') return;
    try {
      const r = await api('GET', 'speak?turn=' + encodeURIComponent(id), undefined, { raw: true });
      if (r.status === 204) return;
      const blob = await r.blob();
      if (!blob.size) return;
      if (!audioEl) audioEl = new Audio();
      const url = URL.createObjectURL(blob);
      audioEl.src = url;
      audioEl.onended = audioEl.onerror = () => { S.speaking = false; URL.revokeObjectURL(url); renderLive(); };
      S.speaking = true; renderLive();
      await audioEl.play();
    } catch (_) { S.speaking = false; renderLive(); }
  }

  // ---------------------------------------------------------------- hold to talk (16 kHz mono 16-bit WAV)
  const REC = { stream: null, ctx: null, node: null, src: null, sink: null, chunks: [], rate: 48000, t0: 0 };
  function wavHeader(v, frames, rate) {
    const w = (o, s) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); };
    w(0, 'RIFF'); v.setUint32(4, 36 + frames * 2, true); w(8, 'WAVE'); w(12, 'fmt ');
    v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, rate, true);
    v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, 'data'); v.setUint32(40, frames * 2, true);
  }
  function to16k(chunks, rate) {
    let n = 0; for (const c of chunks) n += c.length;
    const all = new Float32Array(n); let o = 0;
    for (const c of chunks) { all.set(c, o); o += c.length; }
    if (rate === 16000) return all;
    const ratio = rate / 16000, outN = Math.floor(n / ratio), out = new Float32Array(outN);
    for (let i = 0; i < outN; i++) {           // average over each output sample's span: a simple low-pass before decimating
      const a = Math.floor(i * ratio), b = Math.max(a + 1, Math.min(n, Math.floor((i + 1) * ratio)));
      let s = 0; for (let j = a; j < b; j++) s += all[j];
      out[i] = s / (b - a);
    }
    return out;
  }
  function wav16(f) {
    const b = new ArrayBuffer(44 + f.length * 2), v = new DataView(b);
    wavHeader(v, f.length, 16000);
    for (let i = 0; i < f.length; i++) { const s = Math.max(-1, Math.min(1, f[i])); v.setInt16(44 + i * 2, s < 0 ? s * 32768 : s * 32767, true); }
    return new Blob([b], { type: 'audio/wav' });
  }
  function level(chunk) {             // the microphone's level for the voice line (nothing is kept)
    let s = 0; for (let i = 0; i < chunk.length; i += 4) s += chunk[i] * chunk[i];
    VL.level = Math.max(VL.level, Math.sqrt(s / Math.max(1, chunk.length / 4)));
  }
  async function micDown(ev) {
    if (ev) ev.preventDefault();
    if (S.mic !== 'idle' || busy()) return;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { toast('This browser cannot use the microphone here.', true); return; }
    S.holding = true; unlockAudio(); stopAudio();
    S.mic = 'rec'; REC.chunks = []; REC.t0 = Date.now(); REC.up = 0; REC.ready = false; renderLive();
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
      REC.stream = stream;
      const Ctx = window.AudioContext || window.webkitAudioContext;
      const ctx = new Ctx(); REC.ctx = ctx; REC.rate = ctx.sampleRate;
      if (ctx.state === 'suspended') await ctx.resume();
      REC.src = ctx.createMediaStreamSource(stream);
      REC.sink = ctx.createGain(); REC.sink.gain.value = 0; REC.sink.connect(ctx.destination);
      if (ctx.audioWorklet && window.AudioWorkletNode) {
        await ctx.audioWorklet.addModule('rec-worklet.js');
        REC.node = new AudioWorkletNode(ctx, 'luke-rec');
        REC.node.port.onmessage = (m) => { REC.chunks.push(m.data); level(m.data); };
      } else {
        REC.node = ctx.createScriptProcessor(4096, 1, 1);
        REC.node.onaudioprocess = (e) => { const d = new Float32Array(e.inputBuffer.getChannelData(0)); REC.chunks.push(d); level(d); };
      }
      REC.src.connect(REC.node); REC.node.connect(REC.sink);
      REC.ready = true;
      clearTimeout(S.timers.rec);
      S.timers.rec = setTimeout(() => { if (S.mic === 'rec') micUp(); }, 29500);
      if (!S.holding) micUp();                 // let go before the microphone was open
    } catch (e) {
      REC.ready = false; closeMic(); S.mic = 'idle'; renderLive();
      toast(e && e.name === 'NotAllowedError' ? 'The microphone is not allowed for this page. Allow it in the browser\'s site settings.' : 'The microphone could not be opened.', true);
    }
  }
  function closeMic() {
    try { if (REC.src) REC.src.disconnect(); if (REC.node) REC.node.disconnect(); } catch (_) { /* gone */ }
    if (REC.stream) REC.stream.getTracks().forEach((t) => t.stop());
    if (REC.ctx) REC.ctx.close().catch(() => {});
    REC.stream = REC.ctx = REC.node = REC.src = REC.sink = null;
  }
  async function micUp(ev) {
    if (ev) ev.preventDefault();
    if (S.holding) { S.holding = false; REC.up = Date.now(); }
    if (S.mic !== 'rec' || !REC.ready) return;          // still opening: micDown finishes the job when it is ready
    REC.ready = false;
    clearTimeout(S.timers.rec);
    const chunks = REC.chunks, rate = REC.rate, held = (REC.up || Date.now()) - REC.t0;
    closeMic();
    const f = to16k(chunks, rate);
    if (held < 400 || f.length < 16000 * 0.3) { S.mic = 'idle'; renderLive(); toast('Hold the button while you speak.'); return; }
    S.mic = 'send'; S.live = { turn: '', heard: '', text: '', state: 'thinking' }; renderLive(); scrollEnd();
    try {
      const r = await api('POST', 'voice?speak=' + (S.voice === 'luke' ? 1 : 0), wav16(f.length > 480000 ? f.subarray(0, 480000) : f), { type: 'audio/wav' });
      S.mic = 'idle';
      if (!r.turn || !r.heard) { S.live = { turn: '', heard: '', text: '', state: 'error', error: 'Luke did not catch that. Hold the button and try again.' }; renderLive(); return; }
      await follow(r.turn, r.heard);
    } catch (e) {
      S.mic = 'idle'; S.live = { turn: '', heard: '', text: '', state: 'error', error: e.message }; renderLive();
      failed(e, true);
    }
  }

  // ---------------------------------------------------------------- projects (the board)
  const STATUS = (p) => p.wait === 'permission' ? ['Permission', 'hot'] : p.state === 'needs_you' ? ['Needs you', 'hot']
    : p.state === 'running' ? ['Running', 'run'] : p.state === 'done' ? ['Done', 'done'] : p.state === 'stalled' ? ['Stalled', 'bad'] : ['Quiet', ''];
  const ORDER = (p) => p.wait === 'permission' ? 0 : p.state === 'needs_you' ? 1 : p.state === 'stalled' ? 2 : p.state === 'running' ? 3 : p.state === 'done' ? 4 : 5;
  async function refreshBoard() {
    try {
      const b = await api('GET', 'board');
      S.board = (b.projects || []).slice().sort((a, c) => ORDER(a) - ORDER(c) || (a.age_s || 0) - (c.age_s || 0));
      S.boardLoaded = true; setConn('on');
      if (S.tab === 'board') renderBoard();
      if (S.tab === 'luke') renderCards();
      answerChanged(); counts();
    } catch (e) { failed(e, true); }
  }
  function sessionFor(pid) { return S.sessions.find((s) => s.project_id === pid); }
  /** what a message to this project will do, said before it is written (everyday UX 3) */
  function sendCost(p) {
    if (p.wait === 'permission') return 'It is waiting for permission: allow it in Sessions or at the PC.';
    if (!p.can_send) return p.send_note || '';
    if (p.opens === 'open') return p.send_note || 'Not open on the PC: sending reopens its conversation first.';
    if (p.state === 'running') return 'It is working: an answer goes in when it is free.';
    return 'An answer goes straight in.';
  }
  function renderBoard() {
    const box = $('boardList');
    if (heldForReveal('board', renderBoard)) return;
    // rows glide to their new places when states change (4); the first real list fades up row by row (8)
    flip(box, () => keepFocus(() => {
      box.replaceChildren();
      if (S.conn === 'off' && !S.board.length) { box.append(offlineCard()); return; }
      if (!S.board.length) {
        if (!S.boardLoaded) { box.append(...skeleton(3), h('span', { class: 'sr', role: 'status', text: 'Asking Luke what the projects are doing.' })); return; }
        box.append(h('div', { class: 'empty', text: 'Nothing on the board in the last day.' }));
        return;
      }
      for (const p of S.board) box.append(projectRow(p));
    }));
    if (S.tab === 'board' && S.board.length) reveal('board', [...box.children]);
    S.qPrimed = true;
  }
  function projectRow(p) {
    const [label, cls] = STATUS(p), open = S.open.has(p.id), qs = p.questions || [];
    const chev = swapIcon('chevron-down', 'chevron-up', open);
    // (2026-12-19) one line per row: the name and its state (a coloured badge only when it needs you); the rest opens
    const head = h('button', { class: 'head', type: 'button', 'aria-expanded': open ? 'true' : 'false', 'aria-controls': 'd-' + p.id, 'data-key': 'p:' + p.id },
      h('span', { class: 'title' }, h('span', { class: 'name', text: p.name })),
      h('span', { class: cls === 'hot' ? 'status hot' : 'sword', text: label }),
      h('span', { class: 'chev' }, chev));
    const row = h('div', { class: 'prow' + (open ? ' open' : ''), id: 'p-' + p.id, 'data-flip': 'p:' + p.id }, head);
    const inner = h('div', { class: 'inner' });
    const sub = p.standing || p.purpose || '';
    if (sub) inner.append(h('div', { class: 'line2', text: sub }));
    if (p.wait === 'permission') inner.append(setLong(h('div', { class: 'line2' }), 'Waiting for permission' + (p.wants ? ': ' + splitCmds(p.wants).join(' · ') : '') + '.', { fit: true }));
    qs.forEach((q, i) => {
      const key = p.id + '|' + q;
      const qd = h('div', { class: 'q' + (S.qPrimed && !S.seenQ.has(key) ? ' wipe' : '') },
        h('div', { class: 'qtext' }, qs.length > 1 ? h('span', { class: 'qn', text: (i + 1) + '.' }) : null, q));
      S.seenQ.add(key);
      const card = { key: cardKey(p.id, p.name), name: p.name, pid: p.id, kind: 'question', ask: p.ask_id || '' }, pressed = markOf(card);
      if (pressed) qd.append(h('span', { class: 'status cloud', text: 'Answered' }));
      else if (p.wait !== 'permission' && qs.length === 1 && isYesNo(q) && isQuestion(q)) {
        // Yes / No / Reply… on a yes-or-no question, as on the PC: Yes and No go to the conversation that asked
        const acts = h('div', { class: 'qacts' },
          h('button', { class: 'btn small prominent', type: 'button', text: 'Yes', 'data-key': 'y:' + key, 'aria-label': 'Yes to ' + p.name, onclick: () => cardAnswer(card, 'Yes.') }),
          h('button', { class: 'btn small', type: 'button', text: 'No', 'data-key': 'n:' + key, 'aria-label': 'No to ' + p.name, onclick: () => cardAnswer(card, 'No.') }));
        if (p.can_send) acts.append(h('button', { class: 'btn small', type: 'button', text: 'Reply…', 'data-key': 'a:' + key, onclick: () => startAnswer(p, q) }));
        qd.append(acts);
      } else if (p.can_send && p.wait !== 'permission') qd.append(h('button', { class: 'btn small', type: 'button', text: 'Answer', 'data-key': 'a:' + key, onclick: () => startAnswer(p, q) }));
      inner.append(qd);
    });
    const cost = sendCost(p);
    if (cost && (qs.length || !p.can_send)) inner.append(h('p', { class: 'cost', text: cost }));
    inner.append(h('div', { class: 'meta', text: [p.linked ? 'Linked to Luke' : 'Not linked', ago(p.age_s)].filter(Boolean).join(' · ') }));
    const s = sessionFor(p.id);
    if (s) inner.append(h('div', { class: 'act-row' }, h('button', { class: 'btn plain', type: 'button', 'data-key': 'o:' + p.id, onclick: (e) => openSession(s.id, e.currentTarget.closest('.prow')) }, 'Open Session', icon('chevron-right'))));
    inner.append(h('div', { class: 'act-row' }, h('button', { class: 'btn plain', type: 'button', 'data-key': 'h:' + p.id, onclick: () => handOff({ project_id: p.id }) },
      icon('monitor-up'), 'Continue on PC')));
    row.append(h('div', { class: 'detail', id: 'd-' + p.id, role: 'region', 'aria-label': p.name }, inner));
    // expand in place: the same element grows (docs/design.md motion 2); no re-render, so the eye never loses it
    head.addEventListener('click', () => {
      const now = !row.classList.contains('open');
      if (now) S.open.add(p.id); else S.open.delete(p.id);
      row.classList.toggle('open', now); head.setAttribute('aria-expanded', now ? 'true' : 'false'); chev.classList.toggle('alt', now);
    });
    return row;
  }
  function openProject(pid) { S.open.add(pid); show('board'); refreshBoard().then(() => { const r = $('p-' + pid); if (r) r.scrollIntoView({ block: 'center' }); }); }

  // two steps: prepare (Luke says exactly what will be sent and where) -> Send. A sheet over a dimmed screen.
  function startAnswer(p, q) { S.answer = { p, q, text: '', step: 'write', prepared: null, error: '' }; renderAnswer(); }
  /** (1.3.1) the project asks something else by now: the open sheet says so; what you have written is not touched */
  function answerChanged() {
    const a = S.answer; if (!a || !a.p.ask_id || (a.step !== 'write' && a.step !== 'review')) return;
    const p = S.board.find((x) => x.id === a.p.id); if (!p || (p.ask_id || '') === a.p.ask_id) return;
    a.error = 'This question has changed since you opened your answer.';
    const er = $('answerPanel').querySelector('.err'); if (er) er.textContent = a.error;
  }
  /** Luke refused it because the question has changed: back to writing, your words kept, under what it asks now */
  async function answerStale(a, why) {
    await refreshBoard();
    const p = S.board.find((x) => x.id === a.p.id);
    if (p) { a.p = p; const qs = p.questions || []; a.q = qs.map((q, i) => qs.length > 1 ? (i + 1) + '. ' + q : q).join(' '); }
    a.step = 'write'; a.error = why;
  }
  function closeAnswer() { S.answer = null; clearInterval(S.timers.drain); renderAnswer(); }
  function renderAnswer() {
    const wrap = $('answerPanel'), a = S.answer;
    const had = !wrap.hidden;
    wrap.hidden = !a; wrap.replaceChildren(); document.body.classList.toggle('typing', !!a);
    if (!a) return;
    const title = a.step === 'review' || a.step === 'sending' ? 'Review' : a.step === 'sent' ? 'Sent' : 'Answer';
    const sheet = h('div', { class: 'sheet', role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': 'ansTitle' });
    if (had) sheet.style.animation = 'none';           // a new step, not a new sheet
    const scrim = h('div', { class: 'scrim', 'aria-hidden': 'true', onclick: () => { if (a.step !== 'sending') closeAnswer(); } });
    if (had) scrim.style.animation = 'none';
    const head = h('div', { class: 'sheet-head' },
      a.step === 'sent' ? h('span') : h('button', { class: 'btn plain', type: 'button', text: 'Cancel', onclick: closeAnswer }),
      h('h2', { id: 'ansTitle', text: title }),
      h('span', { class: 'step', text: a.step === 'sent' ? '' : (a.step === 'review' || a.step === 'sending' ? 'Step 2 of 2' : 'Step 1 of 2') }));
    sheet.append(h('div', { class: 'grabber', 'aria-hidden': 'true' }), head);
    rubberBand(sheet, [sheet.firstChild, head], () => a.step !== 'sending' && closeAnswer());
    sheet.append(h('div', { class: 'list' }, h('div', { class: 'cell' }, h('span', { class: 'cell-title', text: 'To' }),
      h('span', { class: 'cell-value' }, h('span', { class: 'status cloud', text: a.p.name })))));
    if (a.q) sheet.append(h('div', { class: 'label', text: 'Question' }), h('div', { class: 'list' }, h('div', { class: 'cell', text: a.q })));
    if (a.step === 'write' || a.step === 'preparing') {
      // (2026-12-19) a floating label: "Your answer" sits in the box and moves up, small, once you write (7)
      const ta = h('textarea', { id: 'ansText', rows: 4, maxlength: 2000, placeholder: ' ' });
      ta.value = a.text; ta.addEventListener('input', () => { a.text = ta.value; rb.disabled = !ta.value.trim(); });
      const rb = h('button', { class: 'btn prominent block', type: 'button', text: a.step === 'preparing' ? 'Checking…' : 'Review', onclick: review });
      rb.disabled = a.step === 'preparing' || !a.text.trim();
      const cost = sendCost(a.p);
      sheet.append(h('label', { class: 'fl' }, ta, h('span', { class: 'fl-l', text: 'Your answer' })), cost ? h('p', { class: 'cost', text: cost }) : null, h('p', { class: 'err', text: a.error }), rb);
      setTimeout(() => ta.focus(), 0);
    } else if (a.step === 'review' || a.step === 'sending') {
      const pr = a.prepared, bar = h('div', { class: 'drain', 'aria-hidden': 'true' });
      sheet.append(h('div', { class: 'label', text: 'Exact text that will be sent' }), h('div', { class: 'exact', text: pr.text }), bar);
      const where = pr.target.name + (pr.target.folder && pr.target.folder !== pr.target.name ? ' · ' + pr.target.folder : '');
      sheet.append(h('p', { class: 'cost', text: 'Goes to ' + where + '.' + (pr.target.note ? ' ' + pr.target.note : '') }), h('p', { class: 'err', text: a.error }));
      const sb = h('button', { class: 'btn prominent block', type: 'button', text: a.step === 'sending' ? 'Sending…' : 'Send', onclick: confirmSend });
      sb.disabled = a.step === 'sending';
      sheet.append(sb, h('button', { class: 'btn plain', type: 'button', text: 'Edit', onclick: () => { a.step = 'write'; a.error = ''; renderAnswer(); } }));
      const end = a.until;
      clearInterval(S.timers.drain);
      const tick = () => { const left = Math.max(0, end - Date.now()); bar.style.transform = 'scaleX(' + (left / ((pr.expires_in || 120) * 1000)) + ')'; if (!left) { clearInterval(S.timers.drain); a.step = 'write'; a.error = 'The confirmation ran out. Review it again.'; renderAnswer(); } };
      tick(); S.timers.drain = setInterval(tick, 1000);
    } else if (a.step === 'sent') {
      sheet.append(h('div', { class: 'list' }, h('div', { class: 'cell stack' }, h('span', { class: 'cell-sub', text: 'Delivered to' }),
        h('span', { class: 'cell-title', text: a.sentTo || a.p.name }), h('div', { class: 'exact', text: a.prepared.text }))),
      h('button', { class: 'btn prominent block', type: 'button', text: 'Done', onclick: () => { closeAnswer(); refreshBoard(); } }));
    }
    wrap.append(scrim, sheet);
  }
  /** drag a sheet by its grabber: it follows down, resists up (rubber band), springs back or closes (motion 4) */
  function rubberBand(sheet, handles, close) {
    let y0 = null, dy = 0;
    const move = (e) => {
      if (y0 == null) return;
      dy = e.clientY - y0;
      sheet.style.transform = 'translateY(' + (dy > 0 ? dy : -Math.sqrt(-dy) * 2.5) + 'px)';
    };
    const up = () => {
      if (y0 == null) return;
      y0 = null; sheet.classList.remove('drag');
      if (dy > 140) { close(); return; }
      sheet.classList.add('back'); sheet.style.transform = '';
      setTimeout(() => sheet.classList.remove('back'), 400);
    };
    for (const hd of handles) {
      hd.addEventListener('pointerdown', (e) => {
        if (e.target.closest('button')) return;
        y0 = e.clientY; dy = 0; sheet.classList.add('drag'); sheet.classList.remove('back');
        try { hd.setPointerCapture(e.pointerId); } catch (_) { /* none */ }
      });
      hd.addEventListener('pointermove', move);
      hd.addEventListener('pointerup', up);
      hd.addEventListener('pointercancel', up);
    }
  }
  async function review() {
    const a = S.answer; if (!a || !a.text.trim()) return;
    a.step = 'preparing'; a.error = ''; renderAnswer();
    try {
      a.prepared = await api('POST', 'send/prepare', { project_id: a.p.id, ask_id: a.p.ask_id || '', text: a.text.trim() });
      a.until = Date.now() + (a.prepared.expires_in || 120) * 1000; a.step = 'review';
    } catch (e) { if (e.error === 'stale') await answerStale(a, e.message); else { a.step = 'write'; a.error = e.message; } failed(e, true); }
    renderAnswer();
  }
  async function confirmSend() {
    const a = S.answer; if (!a || !a.prepared) return;
    a.step = 'sending'; renderAnswer();
    try {
      const r = await api('POST', 'send', { confirm_id: a.prepared.confirm_id, text: a.prepared.text });
      clearInterval(S.timers.drain); a.step = 'sent'; a.sentTo = r.name;
    } catch (e) { if (e.error === 'stale') await answerStale(a, e.message); else { a.step = 'write'; a.error = notSent(e, a.p.name); } failed(e, true); }
    renderAnswer();
  }

  // ---------------------------------------------------------------- New Task: a project, or a folder (1.2.0)
  // A project from GET /phone/projects, or a folder under "Where new projects go" (GET /phone/folders: names only,
  // two levels), with New Folder (POST /phone/folder/new, git init unless switched off). The task starts with
  // POST /phone/new {key, prompt}: the phone sends keys, never a path.
  const NAME_BAD = /[<>:"/\\|?*\u0000-\u001f\u007f]/;
  const RESERVED = /^(con|prn|aux|nul|com[1-9]|lpt[1-9])$/i;
  function folderNameProblem(v) {
    const n = String(v || '').trim();
    if (!n) return 'Give the folder a name.';
    if (n.length > 64) return 'That name is too long (64 characters at most).';
    if (NAME_BAD.test(n)) return 'A folder name can’t hold < > : " / \\ | ? *';
    if (/^[.$~-]/.test(n) || /[. ]$/.test(n)) return 'A folder name can’t start with . $ ~ - or end with a dot or a space.';
    if (RESERVED.test(n.split('.')[0])) return 'Windows keeps that name for itself.';
    return '';
  }
  function openTask() {
    S.task = { mode: 'projects', projects: null, f: null, root: '', path: '', pick: null, prompt: '', mk: null, error: '', busy: false, loading: false };
    renderTask(); loadTaskProjects();
  }
  function closeTask() { S.task = null; renderTask(); }
  async function loadTaskProjects() {
    const t = S.task;
    try { const r = await api('GET', 'projects'); if (S.task !== t) return; t.projects = r.projects || []; }
    catch (e) { if (S.task !== t) return; t.projects = []; t.error = e.message; failed(e, true); }
    renderTask();
  }
  async function loadFolders(root, path) {
    const t = S.task; t.loading = true; renderTask();
    try {
      const q = new URLSearchParams(); if (root) q.set('root', root); if (path) q.set('path', path);
      const qs = q.toString().replace(/\+/g, '%20');           // the route check refuses "+": spaces as %20
      const r = await api('GET', 'folders' + (qs ? '?' + qs : ''));
      if (S.task !== t) return;
      t.f = r; t.root = r.root || ''; t.path = r.path || ''; t.error = '';
    } catch (e) { if (S.task !== t) return; t.error = e.message; if (!t.f) t.f = { roots: [], entries: [], message: e.message }; failed(e, true); }
    t.loading = false; renderTask();
  }
  function choice(t, key, label, sub, opener, name) {
    const on = !!t.pick && t.pick.key === key;
    return h('div', { class: 'cell pickrow' + (on ? ' on' : ''), 'data-flip': 'k:' + key },
      h('button', { class: 'pickbtn', type: 'button', role: 'radio', 'aria-checked': on ? 'true' : 'false',
        onclick: () => { t.pick = { key, name: name || label }; renderTask(); } },
        h('span', { class: 'cell-main' }, h('span', { class: 'cell-title', text: label }), sub ? h('span', { class: 'cell-sub', text: sub }) : null),
        h('span', { class: 'tick', 'aria-hidden': 'true' }, on ? icon('check') : null)),
      opener ? h('button', { class: 'opener', type: 'button', 'aria-label': 'Open ' + label, onclick: opener }, icon('chevron-right')) : null);
  }
  function taskProjects(t) {
    if (!t.projects) return [h('div', { class: 'list' }, ...skeleton(3))];
    if (!t.projects.length) return [h('div', { class: 'empty', text: 'No projects yet. Make one under Folders.' })];
    return [h('div', { class: 'list pick', role: 'radiogroup', 'aria-label': 'Project' },
      ...t.projects.slice(0, 40).map((p) => choice(t, p.key, p.name, p.folder && p.folder !== p.name ? p.folder : '')))];
  }
  function taskFolders(t) {
    const f = t.f, out = [];
    if (!f) return [h('div', { class: 'list' }, ...skeleton(3))];
    if (!f.roots || !f.roots.length) return [h('div', { class: 'empty', text: f.message || 'Choose where new projects go on the PC: Settings › Phones.' })];
    if (f.roots.length > 1) {
      out.push(h('div', { class: 'places', role: 'radiogroup', 'aria-label': 'Place' }, ...f.roots.map((r) =>
        h('button', { class: 'place', type: 'button', role: 'radio', 'aria-checked': r.key === t.root ? 'true' : 'false', title: r.path_hint || '',
          text: r.name || r.path_hint, onclick: () => { if (r.key === t.root && !t.path) return; t.pick = null; t.mk = null; loadFolders(r.key, ''); } }))));
    }
    out.push(h('div', { class: 'crumb' },
      t.path ? h('button', { class: 'btn plain', type: 'button', onclick: () => { t.mk = null; loadFolders(t.root, ''); } }, icon('chevron-left'), 'Back') : null,
      h('span', { class: 'here', text: f.here || '' }), t.loading ? h('span', { class: 'sr', role: 'status', text: 'Loading folders.' }) : null));
    const list = h('div', { class: 'list pick', role: 'radiogroup', 'aria-label': 'Folder' });
    if (f.here_key) list.append(choice(t, f.here_key, 'Use ' + (t.path || f.here), 'This folder itself', null, t.path || f.here));
    for (const e of f.entries || []) {
      list.append(choice(t, e.key, e.name, e.git ? 'Git repository' : '', e.kids ? () => { t.mk = null; loadFolders(t.root, e.name); } : null));
    }
    if (!(f.entries || []).length && !f.here_key) list.append(h('div', { class: 'cell', text: 'No folders here yet.' }));
    out.push(list);
    if (f.can_create) out.push(newFolderBlock(t));
    return out;
  }
  function newFolderBlock(t) {
    if (!t.mk) {
      return h('div', { class: 'act-row' }, h('button', { class: 'btn plain', type: 'button', onclick: () => {
        t.mk = { name: '', git: true, gh: false, err: '', busy: false }; renderTask(); setTimeout(() => { const i = $('mkName'); if (i) i.focus(); }, 0);
      } }, icon('folder-plus'), 'New Folder'));
    }
    const m = t.mk;
    const inp = h('input', { id: 'mkName', type: 'text', maxlength: 64, placeholder: ' ', autocomplete: 'off', autocapitalize: 'words',
      enterkeyhint: 'done', 'aria-describedby': 'mkErr' });
    inp.value = m.name;
    const err = h('p', { class: 'err', id: 'mkErr', role: 'alert', text: m.err });
    const mb = h('button', { class: 'btn small', type: 'button', text: m.busy ? 'Making…' : 'Make Folder', onclick: makeFolder });
    mb.disabled = m.busy || !!folderNameProblem(m.name);
    inp.addEventListener('input', () => {
      m.name = inp.value; m.err = m.name.trim() ? folderNameProblem(m.name) : '';
      err.textContent = m.err; mb.disabled = m.busy || !!folderNameProblem(m.name);
    });
    inp.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); makeFolder(); } });
    // 1.2.1: a private GitHub repo (off by default), only when the PC's GitHub CLI is signed in and git is on
    const gh = t.f.github || null, ghOk = !!(gh && gh.ready);
    const ghSub = h('span', { class: 'cell-sub', text: ghOk ? 'As ' + gh.user + ' on GitHub.' : (gh && gh.why) || '' });
    const ghSw = h('button', { class: 'switch', type: 'button', role: 'switch', id: 'mkGh', 'aria-label': 'Create a private GitHub repo',
      'aria-checked': m.gh ? 'true' : 'false', onclick: () => { m.gh = !m.gh; ghSw.setAttribute('aria-checked', m.gh ? 'true' : 'false'); pulse(ghSw); } });
    ghSw.disabled = !ghOk || !m.git;
    const sw = h('button', { class: 'switch', type: 'button', role: 'switch', 'aria-label': 'Start a git repository', 'aria-checked': m.git ? 'true' : 'false',
      onclick: () => { m.git = !m.git; sw.setAttribute('aria-checked', m.git ? 'true' : 'false'); pulse(sw);
        if (!m.git) { m.gh = false; ghSw.setAttribute('aria-checked', 'false'); } ghSw.disabled = !ghOk || !m.git; } });
    return h('div', { class: 'mk' }, h('div', { class: 'label', text: 'New folder in ' + (t.f.here || '') }),
      h('label', { class: 'fl' }, inp, h('span', { class: 'fl-l', text: 'Folder name' })), err,
      h('div', { class: 'list' }, h('div', { class: 'cell' }, h('span', { class: 'cell-main' }, h('span', { class: 'cell-title', text: 'Start a git repository' }),
        h('span', { class: 'cell-sub', text: 'So Claude’s changes show as diffs on the phone.' })), sw),
        gh ? h('div', { class: 'cell' + (ghOk ? '' : ' off') }, h('span', { class: 'cell-main' }, h('span', { class: 'cell-title', text: 'Create a private GitHub repo' }), ghSub), ghSw) : null),
      h('div', { class: 'mkbtns' }, h('button', { class: 'btn plain', type: 'button', text: 'Cancel', onclick: () => { t.mk = null; renderTask(); } }), mb));
  }
  async function makeFolder() {
    const t = S.task, m = t && t.mk; if (!m || m.busy) return;
    const why = folderNameProblem(m.name); if (why) { m.err = why; renderTask(); return; }
    m.busy = true; renderTask();
    try {
      const r = await api('POST', 'folder/new', { root: t.root, path: t.path, name: m.name.trim(), git: m.git, github: !!(m.git && m.gh) });
      if (S.task !== t) return;
      t.mk = null; t.pick = { key: r.key, name: r.name };
      const cap = (x) => x ? ' ' + x.charAt(0).toUpperCase() + x.slice(1) + (/[.!?]$/.test(x) ? '' : '.') : '';
      toast('Made ' + r.name + (r.github_url ? ' and a private GitHub repo.' : r.git ? ', a git repository.' : '.') + cap(r.note) + cap(r.github_note), !!(r.github_note && !r.github_url));
      await loadFolders(t.root, t.path);
      return;
    } catch (e) { if (S.task !== t) return; m.busy = false; m.err = e.message; failed(e, true); }
    renderTask();
  }
  async function startTask() {
    const t = S.task; if (!t || !t.pick || t.busy) return;
    t.busy = true; t.error = ''; renderTask();
    try {
      const r = await api('POST', 'new', { key: t.pick.key, prompt: t.prompt.trim() });
      closeTask(); toast('Started a new session in ' + r.name + '.');
      await refreshSessions();
      if (r.session_id) openSession(r.session_id);
    } catch (e) { if (S.task !== t) return; t.busy = false; t.error = e.message; failed(e, true); renderTask(); }
  }
  function renderTask() {
    const wrap = $('taskPanel'), t = S.task, had = !wrap.hidden;
    const keep = document.activeElement && document.activeElement.id;           // a re-render keeps the field you were in
    wrap.hidden = !t; wrap.replaceChildren(); document.body.classList.toggle('typing', !!t || !!S.answer);
    if (!t) return;
    const sheet = h('div', { class: 'sheet task', role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': 'taskTitle' });
    const scrim = h('div', { class: 'scrim', 'aria-hidden': 'true', onclick: () => { if (!t.busy) closeTask(); } });
    if (had) { sheet.style.animation = 'none'; scrim.style.animation = 'none'; }
    const head = h('div', { class: 'sheet-head' }, h('button', { class: 'btn plain', type: 'button', text: 'Cancel', onclick: closeTask }),
      h('h2', { id: 'taskTitle', text: 'New Task' }), h('span'));
    sheet.append(h('div', { class: 'grabber', 'aria-hidden': 'true' }), head);
    rubberBand(sheet, [sheet.firstChild, head], () => !t.busy && closeTask());
    sheet.append(h('div', { class: 'segmented', role: 'radiogroup', 'aria-label': 'Where it runs' },
      ...[['projects', 'Projects'], ['folders', 'Folders']].map(([k, lab]) => h('button', { type: 'button', role: 'radio', 'aria-checked': t.mode === k ? 'true' : 'false', text: lab,
        onclick: () => { if (t.mode === k) return; t.mode = k; t.error = ''; t.mk = null; renderTask(); if (k === 'folders' && !t.f) loadFolders('', ''); } }))));
    sheet.append(...(t.mode === 'projects' ? taskProjects(t) : taskFolders(t)));
    const ta = h('textarea', { id: 'taskText', rows: 3, maxlength: 4000, placeholder: ' ' });
    ta.value = t.prompt; ta.addEventListener('input', () => { t.prompt = ta.value; });
    const sb = h('button', { class: 'btn prominent block', type: 'button', text: t.busy ? 'Starting…' : 'Start', onclick: startTask });
    sb.disabled = t.busy || !t.pick;
    sheet.append(h('div', { class: 'label', text: t.pick ? 'Runs in ' + t.pick.name : 'Choose where it runs' }),
      h('label', { class: 'fl' }, ta, h('span', { class: 'fl-l', text: 'First instruction (optional)' })),
      h('p', { class: 'err', role: 'alert', text: t.error }), sb);
    wrap.append(scrim, sheet);
    if (keep && (keep === 'mkName' || keep === 'taskText')) { const el = $(keep); if (el) { el.focus(); try { el.setSelectionRange(el.value.length, el.value.length); } catch (_) { /* none */ } } }
  }

  // ---------------------------------------------------------------- sessions and the inbox
  async function refreshSessions() {
    try {
      const l = await api('GET', 'sessions');           // (the inbox group went 2026-12-19: the cards show the same)
      S.sessions = l.sessions || []; S.sessionsLoaded = true; setConn('on');
      if (S.tab === 'sessions') renderSessions();
      if (S.tab === 'luke') renderCards();
      if (S.tab === 'session') { const sum = $('sessSum'); if (sum && S.session) setLong(sum, sessSummary(Object.assign({}, S.sessions.find((x) => x.id === S.sessionId) || {}, S.session)), { fit: true }); }
      counts();
    } catch (e) { failed(e, true); }
  }
  const SSTATE = { input: ['Ready', 'run'], working: ['Working', 'run'], prompt: ['Asking you', 'hot'], open: ['In a window', ''] };
  const norm = (s) => String(s || '').toLowerCase().replace(/[^a-z0-9]/g, '');
  /** forgiving match (everyday UX 5): words run together, and a letter or two off, anywhere in the name */
  function fuzzy(q, text) {
    const a = norm(q), b = norm(text);
    if (!a || b.includes(a)) return true;
    const k = a.length < 4 ? 0 : a.length < 8 ? 1 : 2;
    if (!k) return false;
    let prev = new Array(b.length + 1).fill(0);           // edit distance of a against the best substring of b
    for (let i = 1; i <= a.length; i++) {
      const cur = [i];
      for (let j = 1; j <= b.length; j++) cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      prev = cur;
    }
    return Math.min(...prev) <= k;
  }
  function recent() { try { return JSON.parse(store.get('recent') || '[]').filter((x) => typeof x === 'string'); } catch (_) { return []; } }
  function noteRecent(id) { store.set('recent', JSON.stringify([id, ...recent().filter((x) => x !== id)].slice(0, 6))); }
  function sessionRow(s) {
    const [label, cls] = SSTATE[s.state] || ['Open', ''];
    // (2026-12-19) one line: name and state; the summary line is in the session view. A badge only when it needs you.
    const need = s.state === 'prompt' || (s.questions || []).some(isQuestion);
    return h('button', { class: 'srow', type: 'button', 'data-key': 's:' + s.id, 'data-flip': 's:' + s.id, 'aria-label': (s.name || s.folder) + ', ' + (need ? 'asking you' : label.toLowerCase()), onclick: (e) => openSession(s.id, e.currentTarget) },
      h('span', { class: 'grow' }, h('span', { class: 'name', text: s.name || s.folder })),
      h('span', { class: need ? 'status hot' : 'sword', text: need ? 'Asking you' : label }), h('span', { class: 'chev' }, icon('chevron-right')));
  }
  function renderSessions() {
    const list = $('sessList'), rl = $('recentList');
    if (heldForReveal('sessions', renderSessions)) return;
    flip($('v-sessions'), () => keepFocus(() => {
      list.replaceChildren(); rl.replaceChildren();
      $('sessSearchWrap').hidden = S.sessions.length < 4 && !S.query;
      if (!S.sessions.length) {
        $('recentWrap').hidden = true; $('sessTitle').hidden = true;
        if (S.conn === 'off') list.append(offlineCard());
        else if (S.sessionsLoaded) list.append(h('div', { class: 'empty', text: 'No session is open on the PC.' }));
        else list.append(...skeleton(2), h('span', { class: 'sr', role: 'status', text: 'Asking Luke which sessions are open.' }));
        return;
      }
      const shown = S.sessions.filter((s) => fuzzy(S.query, (s.name || '') + ' ' + (s.folder || '')));
      // recently viewed (everyday UX 10): only worth a group when the list is longer than a glance
      const rec = !S.query && S.sessions.length > 3 ? recent().map((id) => S.sessions.find((s) => s.id === id)).filter(Boolean).slice(0, 3) : [];
      $('recentWrap').hidden = !rec.length; $('sessTitle').hidden = !rec.length;
      for (const s of rec) rl.append(sessionRow(s));
      const rest = shown.filter((s) => !rec.includes(s));
      if (!rest.length) list.append(h('div', { class: 'empty', text: S.query ? 'No session matches “' + S.query + '”.' : 'All open sessions are under Recent.' }));
      for (const s of rest) list.append(sessionRow(s));
    }));
    if (S.tab === 'sessions' && S.sessions.length) reveal('sessions', [...rl.children, ...list.children].filter((e) => e.classList.contains('srow')));
  }
  async function openSessionFor(pid) {
    await refreshSessions();
    const s = sessionFor(pid);
    if (s) openSession(s.id); else { toast('That session is not open any more.'); openProject(pid); }
  }
  /** a row becomes its session: a shared-element transition where the browser has one (motion 2), else a quick fade */
  function openSession(id, fromEl) {
    const go = () => {
      if (S.sessionId !== id) { S.session = null; $('sessText').value = ''; S.freeFor = null; S.sessPending = null; S.answering = null; S.promptSeen = ''; }
      S.sessionId = id; $('sessErr').textContent = '';
      noteRecent(id);
      show('session');
      loadSession();
    };
    if (fromEl && document.startViewTransition && motion()) {
      fromEl.style.viewTransitionName = 'luke-session';
      const t = document.startViewTransition(() => { fromEl.style.viewTransitionName = ''; go(); $('sessHead').style.viewTransitionName = 'luke-session'; });
      t.finished.finally(() => { $('sessHead').style.viewTransitionName = ''; });
    } else {
      go();
      if (fromEl && motion()) { const v = $('v-session'); v.classList.remove('fresh'); void v.offsetWidth; v.classList.add('fresh'); }
    }
  }
  async function loadSession() {
    const id = S.sessionId; if (!id) return;
    try {
      const v = await api('GET', 'session?id=' + encodeURIComponent(id) + '&n=40');
      if (S.sessionId !== id) return;
      const was = S.session ? S.session.messages.length : -1;
      S.session = v; setConn('on');
      const pend = S.sessPending;
      if (pend && pend.state !== 'failed' && (v.messages || []).slice(-6).some((m) => m.role === 'user' && String(m.text || '').trim() === pend.text)) S.sessPending = null;
      if (S.answering && (!v.prompt || v.prompt.sig !== S.answering.sig)) S.answering = null;
      if (S.tab === 'session') { renderSession(); if (v.messages.length !== was) scrollEnd(); }
    } catch (e) {
      if (e.status === 404 && S.sessionId === id) { S.session = { id, name: S.session ? S.session.name : '', state: 'gone', messages: S.session ? S.session.messages : [] }; renderSession(); }
      else failed(e, true);
    }
  }
  /** (1.3.1) Luke's own line: a list or bold drawn as such (md(), text nodes only, never HTML); anything else as plain text */
  const LIST_LINE_RE = /^\s*(?:[-*•]|\d{1,2}[.)])\s+\S/m;
  function lukeText(text) {
    const t = String(text || '');
    if (!LIST_LINE_RE.test(t) && !/\*\*[^*\n]+\*\*/.test(t)) return h('div', { class: 'text', text: t });
    return h('div', { class: 'text md' }, md(t));
  }
  function md(text) {               // a small, safe reading of the session's markdown: paragraphs, headings, bullets, code
    const out = document.createDocumentFragment(), lines = String(text || '').split('\n');
    let i = 0, list = null;
    const inline = (s) => {
      const p = document.createDocumentFragment();
      for (const part of s.split(/(`[^`]+`)/)) {
        if (/^`[^`]+`$/.test(part)) { p.append(h('code', { text: part.slice(1, -1) })); continue; }
        for (const b of part.split(/(\*\*[^*]+\*\*)/)) p.append(/^\*\*[^*]+\*\*$/.test(b) ? h('b', { text: b.slice(2, -2) }) : document.createTextNode(b));
      }
      return p;
    };
    while (i < lines.length) {
      const ln = lines[i];
      if (/^\s*```/.test(ln)) {
        const code = []; i++;
        while (i < lines.length && !/^\s*```/.test(lines[i])) code.push(lines[i++]);
        i++; list = null; out.append(h('pre', null, h('code', { text: code.join('\n') }))); continue;
      }
      const hd = ln.match(/^(#{1,4})\s+(.*)$/);
      if (hd) { list = null; out.append(h(hd[1].length <= 2 ? 'h3' : 'h4', null, inline(hd[2]))); i++; continue; }
      const li = ln.match(/^\s*(?:[-*•]|\d+[.)])\s+(.*)$/);
      if (li) { if (!list) { list = h('ul'); out.append(list); } list.append(h('li', null, inline(li[1]))); i++; continue; }
      if (!ln.trim()) { list = null; i++; continue; }
      const para = [ln]; i++;
      while (i < lines.length && lines[i].trim() && !/^\s*(```|#{1,4}\s|[-*•]\s|\d+[.)]\s)/.test(lines[i])) para.push(lines[i++]);
      list = null; out.append(h('p', null, inline(para.join('\n'))));
    }
    return out;
  }
  function renderSession() {
    const v = S.session, row = S.sessions.find((s) => s.id === S.sessionId) || {};
    $('sessName').textContent = (v && v.name) || row.name || 'Session';
    const st = v ? v.state : row.state;
    setLong($('sessSum'), v || row.id ? sessSummary(Object.assign({}, row, v || {}, { state: st })) : '', { fit: true });
    $('sessSum').hidden = !!(v && v.prompt);          // (2026-12-19) the prompt card below says it already
    $('sessStop').hidden = st !== 'working';
    $('sessHand').hidden = st === 'gone' || !(String(S.sessionId || '').startsWith('host:') || (v && v.project_id) || row.project_id);
    const msgs = $('msgs');
    msgs.replaceChildren();
    if (!v) msgs.append(h('div', { class: 'list' }, skeleton(2)), h('span', { class: 'sr', role: 'status', text: 'Reading the session.' }));
    else if ((!v.messages || !v.messages.length) && !S.sessPending) msgs.append(h('div', { class: 'empty', text: 'Nothing said in this session yet.' }));
    else for (const m of v.messages || []) {
      const node = h('div', { class: 'smsg ' + (m.role === 'user' ? 'user' : 'assistant') },
        h('div', { class: 'who' }, h('span', { class: 'wn' + (m.role === 'user' && !m.answer ? ' sr' : ''), text: m.role === 'user' ? (m.answer ? 'You answered' : 'You') : 'Claude' })));
      if (m.role === 'user') node.append(h('div', { class: 'text', text: m.text })); else node.append(md(m.text));
      msgs.append(node);
    }
    const sp = S.sessPending;
    if (sp) msgs.append(h('div', { class: 'smsg user pending' }, h('div', { class: 'who' }, h('span', { class: 'wn sr', text: 'You' })), h('div', { class: 'text', text: sp.text }),
      h('div', { class: 'state-line' + (sp.state === 'failed' ? ' bad' : ''), text: sp.state === 'sending' ? 'Sending…' : sp.state === 'queued' ? 'Sent. It goes in when the session is free.' : sp.state === 'sent' ? 'Sent' : 'Not sent.' })));
    renderPrompt(v && v.prompt);
    msgs.classList.toggle('dim', !!(v && v.prompt));            // stage the focus: the question stays lit (motion 6)
    const gone = st === 'gone';
    $('sessText').disabled = gone; $('sessSend').disabled = gone || S.sessBusy;
    const free = v && v.prompt && S.freeFor === v.prompt.sig;
    $('sessSend').textContent = free ? 'Answer' : 'Send';
    $('sessText').placeholder = free ? 'Your own answer' : gone ? 'This session is closed' : 'Write to this session';
    $('sessCost').textContent = gone ? 'This session is closed. Its conversation is kept on the PC.'
      : free ? 'Your words answer its question.'
        : v && v.prompt ? 'It is asking you something above. Answer that first.'
          : st === 'working' ? 'It is working. What you send goes in when it is free.'
            : st === 'open' ? 'Typed into its own window on the PC.' : '';
  }
  function renderPrompt(p) {
    const box = $('promptBox');
    box.replaceChildren();
    if (!p) return;
    const isNew = p.sig !== S.promptSeen; S.promptSeen = p.sig;
    const card = h('div', { class: 'pcard' + (isNew ? ' wipe' : ''), role: 'group', 'aria-label': 'Question from the session' },
      h('div', { class: 'ptitle', text: p.title || (p.kind === 'permission' ? 'Permission' : 'Question') }));
    if (p.question) card.append(h('div', { class: 'pq', text: p.question }));
    if (p.command) card.append(h('div', { class: 'pcmd', text: p.command }));
    for (const d of p.detail || []) card.append(h('div', { class: 'meta', text: d }));
    const opts = h('div', { class: 'opts' });
    const ans = S.answering && S.answering.sig === p.sig ? S.answering : null;
    for (const o of p.options || []) {
      if (o.chat) continue;
      const chosen = ans && ans.n === o.n;
      const b = h('button', { class: 'opt' + (o.selected ? ' sel' : '') + (chosen ? ' chosen' : ''), type: 'button', onclick: () => {
        if (o.free) { S.freeFor = p.sig; renderSession(); $('sessText').focus(); return; }
        answerPrompt(p.sig, o.n);
      } }, h('span', { class: 'n', text: o.n + '.' }), h('span', { class: 'lbl' }, o.label || '', o.desc ? h('span', { class: 'd', text: o.desc }) : null),
      chosen ? h('span', { class: 'done', text: ans.state === 'answered' ? 'Answered' : 'Answering…' }) : null);
      if (o.selected) b.setAttribute('aria-current', 'true');
      b.disabled = S.sessBusy || !p.sure || !!ans || (!!p.cut && allows(p, o));
      opts.append(b);
      if (chosen && !ans.pulsed) { ans.pulsed = true; requestAnimationFrame(() => pulse(b)); }
    }
    card.append(opts);
    if (!p.sure) card.append(h('div', { class: 'meta', text: 'Luke cannot read this prompt with certainty. Answer it at the PC.' }));
    else if (p.cut) card.append(h('div', { class: 'meta', text: CUT }));
    box.append(card);
  }
  async function answerPrompt(sig, n, text) {
    const id = S.sessionId; if (!id || S.sessBusy) return;
    S.sessBusy = true; $('sessErr').textContent = '';
    S.answering = { sig, n, state: 'answering', pulsed: false };          // optimistic: shown at once, corrected on error
    renderSession();
    try {
      const r = await api('POST', 'session/answer', Object.assign({ id, sig, n }, text ? { text } : {}));
      S.freeFor = null; $('sessText').value = '';
      if (S.answering) S.answering.state = 'answered';
      if (text) toast(r.chose ? 'Answered: ' + r.chose : 'Answered.');
    } catch (e) { S.answering = null; $('sessErr').textContent = e.message; failed(e, true); }
    S.sessBusy = false;
    await loadSession(); refreshSessions();
  }
  async function sessSend(ev) {
    ev.preventDefault();
    const box = $('sessText'), text = box.value.trim(), v = S.session;
    if (!text || S.sessBusy || !S.sessionId) return;
    if (v && v.prompt && S.freeFor === v.prompt.sig) {
      const o = (v.prompt.options || []).find((x) => x.free);
      if (o) { answerPrompt(v.prompt.sig, o.n, text); return; }
    }
    S.sessBusy = true; $('sessErr').textContent = '';
    S.sessPending = { text, state: 'sending' };
    box.value = ''; grow(box); renderSession(); scrollEnd();
    try {
      const r = await api('POST', 'session/send', { id: S.sessionId, text });
      if (S.sessPending && S.sessPending.text === text) S.sessPending.state = r.queued ? 'queued' : 'sent';
    } catch (e) {
      if (S.sessPending && S.sessPending.text === text) S.sessPending = null;
      if (!box.value) { box.value = text; grow(box); }
      $('sessErr').textContent = e.message; failed(e, true);
    }
    S.sessBusy = false;
    await loadSession();
  }
  async function stopSession() {
    const id = S.sessionId; if (!id) return;
    try { await api('POST', 'session/interrupt', { id }); toast('Stopped. It is waiting for you.'); } catch (e) { toast(e.message, true); failed(e, true); }
    loadSession(); refreshSessions();
  }

  // ---------------------------------------------------------------- notifications (Web Push)
  function b64ToBytes(s) {
    const p = (s + '='.repeat((4 - (s.length % 4)) % 4)).replace(/-/g, '+').replace(/_/g, '/');
    const raw = atob(p), out = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
    return out;
  }
  const pushPossible = () => 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
  const isIos = () => /iPhone|iPad|iPod/.test(navigator.userAgent || '');
  const standalone = () => (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches) || navigator.standalone === true;
  async function registration() {
    if (!('serviceWorker' in navigator)) return null;
    try { return await navigator.serviceWorker.register('sw.js', { scope: './' }); } catch (_) { return null; }
  }
  async function pushState() {
    if (!pushPossible()) return isIos() && !standalone() ? 'ios-install' : 'unsupported';
    if (Notification.permission === 'denied') return 'denied';
    const reg = await registration();
    const sub = reg && await reg.pushManager.getSubscription();
    return sub ? 'on' : 'off';
  }
  async function pushOn(quiet) {
    try {
      if (!pushPossible()) { toast(isIos() ? 'On iPhone: Share, then Add to Home Screen; open LUKE from there to turn notifications on.' : 'This browser cannot show notifications.', true); return; }
      const perm = Notification.permission === 'granted' ? 'granted' : await Notification.requestPermission();
      if (perm !== 'granted') { if (!quiet) toast('Notifications are not allowed for this page. Allow them in the browser\'s site settings.', true); renderSettings(); return; }
      const reg = await registration();
      if (!reg) throw new Error('no service worker');
      await navigator.serviceWorker.ready;
      const { key } = await api('GET', 'webpush/key');
      let sub = await reg.pushManager.getSubscription();
      if (sub) {
        const have = sub.options && sub.options.applicationServerKey ? new Uint8Array(sub.options.applicationServerKey) : null, want = b64ToBytes(key);
        if (have && (have.length !== want.length || have.some((x, i) => x !== want[i]))) { await sub.unsubscribe(); sub = null; }
      }
      if (!sub) sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64ToBytes(key) });
      const j = sub.toJSON();
      await api('POST', 'webpush/subscribe', { endpoint: j.endpoint, keys: j.keys });
      if (!quiet) S.pulseKey = 'push';
    } catch (e) {
      if (!failed(e, true) && !quiet) toast(e instanceof ApiError ? e.message : 'Notifications could not be turned on.', true);
    }
    renderSettings();
  }
  async function pushLocalOff() {
    try { const reg = await registration(); const sub = reg && await reg.pushManager.getSubscription(); if (sub) await sub.unsubscribe(); } catch (_) { /* none */ }
  }
  async function pushOff() {
    try { if (S.token) await api('POST', 'webpush/unsubscribe', {}); } catch (e) { failed(e, true); }
    await pushLocalOff();
    S.pulseKey = 'push'; renderSettings();
  }
  const PREFS = [['needs_you', 'A project needs you'], ['permission', 'A permission or question is waiting'], ['finished', 'A long run has finished'], ['luke', 'Luke says something while the PC page is closed'],
    ['reminder', 'Reminders'], ['brief', 'Morning and evening brief'], ['handoff', 'Hand-off from the PC'], ['result', 'Results']];     // 1.3
  async function renderSettings() {
    if (S.tab !== 'settings') return;
    $('setAddr').textContent = location.host; $('setDev').textContent = S.device || '—';
    $('setConn').textContent = S.conn === 'on' ? 'Online' : S.conn === 'off' ? 'Offline' : 'Connecting';
    $('voiceBtn').setAttribute('aria-checked', S.voice === 'luke' ? 'true' : 'false');
    // the model Luke thinks with: shown, never changed here (2026-12-18)
    const prov = (S.status && S.status.provider) || null;
    $('setProv').textContent = prov ? prov.label : '—';
    $('setModel').textContent = prov ? (prov.model || 'Its default') : '—';
    const aw = $('awayBtn'); if (aw) aw.setAttribute('aria-checked', S.status && S.status.away && S.status.away.on ? 'true' : 'false');
    $('awaySub').textContent = awayLine();
    const look = document.documentElement.getAttribute('data-theme') || 'dark';
    for (const b of document.querySelectorAll('[data-appearance]')) b.setAttribute('aria-checked', b.dataset.appearance === look ? 'true' : 'false');
    renderConns(); renderSched();
    const st = await pushState(), btn = $('pushBtn'), note = $('pushNote');
    $('pushMeta').textContent = st === 'on' ? 'On' : 'Off';
    btn.hidden = st === 'unsupported' || st === 'denied' || st === 'ios-install';
    btn.setAttribute('aria-checked', st === 'on' ? 'true' : 'false');
    btn.removeAttribute('aria-busy');
    if (S.pulseKey === 'push') { S.pulseKey = ''; pulse(btn); }
    // (2026-12-19) a note only when something is in the way; on and off speak for themselves
    note.textContent = {
      on: '',
      off: '',
      denied: 'Notifications are blocked for this page. Allow them in the browser\'s site settings.',
      unsupported: 'This browser cannot show notifications for a page.',
      'ios-install': 'On iPhone, notifications need LUKE on the home screen: Share, then Add to Home Screen, then open it from there.',
    }[st];
    const rows = $('prefRows');
    if (!S.prefs) { try { S.prefs = await api('GET', 'prefs'); } catch (e) { failed(e, true); } }
    rows.replaceChildren();
    $('prefWrap').hidden = !(S.prefs && st === 'on');
    if (S.prefs && st === 'on') for (const [k, label] of PREFS) {
      const sw = h('button', { class: 'switch', type: 'button', role: 'switch', 'aria-label': label, 'aria-checked': S.prefs[k] ? 'true' : 'false', onclick: async () => {
        const want = Object.assign({}, S.prefs, { [k]: !S.prefs[k] });
        sw.setAttribute('aria-checked', want[k] ? 'true' : 'false'); pulse(sw);       // live: applies as it changes, no Save
        try { S.prefs = await api('POST', 'prefs', want); } catch (e) { failed(e); }
        renderSettings();
      } });
      rows.append(h('div', { class: 'cell' }, h('span', { class: 'cell-title', text: label, 'aria-hidden': 'true' }), sw));
    }
  }
  async function checkConn() {
    try {
      const r = await api('GET', 'hello', undefined, { auth: !!S.token });
      setConn(r.paired ? 'on' : 'off', r.paired ? '' : 'Luke answers, but does not know this phone. Pair it again.');
      toast(r.paired ? 'Luke answers. This phone is paired.' : 'Luke answers, but does not know this phone.');
      if (r.paired) loops();
    } catch (e) { failed(e); }
    render();
  }

  // ================================================================ 1.3 (2026-12-21): Today, your list and reminders,
  // workbench results, scheduled work, the record, connections and hand-off. Every time, count and line is worked out
  // on the PC; the phone draws it and counts down to the next event from the PC's own clock (doc.t).
  const TD = { fetched: 0, fresh: 0, brief: false };
  const cap = (s) => { s = String(s || ''); return s ? s.charAt(0).toUpperCase() + s.slice(1) : s; };
  const errText = (e, d) => (e && e.body && e.body.text) || (e && e.message) || d;
  async function refreshTasks() {
    try { S.tasks = await api('GET', 'tasks'); } catch (e) { failed(e, true); return; }
    if (S.tab === 'luke') renderCards();
    if (S.tab === 'today') renderToday();
  }
  async function refreshWorkbench() {
    try { S.wb = await api('GET', 'workbench'); } catch (e) { failed(e, true); return; }
    if (S.tab === 'luke') renderCards();
    if (S.tab === 'today') renderToday();
  }
  async function refreshSchedule() {
    try { S.sched = await api('GET', 'schedule'); } catch (e) { failed(e, true); return; }
    if (S.tab === 'today') renderToday();
    if (S.tab === 'settings') renderSched();
  }
  /** a scheduled run's session, while it is open */
  function runSession(rid) {
    const r = ((S.sched && S.sched.runs) || []).find((x) => x.id === rid);
    return r && r.alive && r.session_id ? r.session_id : '';
  }
  async function refreshToday(fresh) {
    const now = Date.now();
    if (fresh && now - TD.fresh < 15000) fresh = false;            // pull to refresh: at most every 15 s
    if (fresh) TD.fresh = now;
    let d = null;
    await Promise.all([
      api('GET', 'today' + (fresh ? '?fresh=1' : '')).then((r) => { d = r; }, (e) => failed(e, true)),
      refreshTasks(), refreshWorkbench(), refreshSchedule()]);
    if (d) { S.today = d; TD.fetched = Date.now(); setConn('on'); }
    if (S.tab === 'today') renderToday();
  }
  /** "in 25 min": from the PC's clock at fetch time plus the time since, so a phone clock that is off does not matter */
  function nextIn(n) {
    if (!n || !S.today) return '';
    if (n.now) return 'Now';
    const base = S.today.t && n.start ? n.start - S.today.t : (n.in_s || 0);
    const left = Math.round(base - (Date.now() - TD.fetched) / 1000);
    if (left <= 60) return left > -600 ? 'Starting now' : '';
    const m = Math.round(left / 60);
    if (m < 60) return 'in ' + m + ' min';
    return 'in ' + Math.floor(m / 60) + ' h' + (m % 60 ? ' ' + (m % 60) + ' min' : '');
  }
  function tdTick() { const e = $('tdIn'); if (e && S.today) e.textContent = nextIn(S.today.next); }
  const hm = (e) => (e.all_day ? 'All day' : (e.start_hm || '') + (e.end_hm ? '–' + e.end_hm : ''));
  function group(title, rows, after) {
    rows = [rows].flat().filter(Boolean);
    if (!rows.length) return null;
    return [h('h3', { class: 'group-title', text: title }), h('div', { class: 'list' }, rows), ...[after].flat().filter(Boolean)];
  }
  function renderToday() {
    if (S.tab !== 'today') return;
    if (heldForReveal('today', renderToday)) return;
    const box = $('todayBody'), d = S.today, add = $('tdAdd');
    const focused = !!add && document.activeElement === add;
    if (add) S.tdDraft = add.value;
    $('todayDay').textContent = d ? (d.day_label || '') : '';
    keepFocus(() => {
      box.replaceChildren();
      if (!d) {
        if (S.conn === 'off') box.append(offlineCard());
        else box.append(h('div', { class: 'list' }, skeleton(3)), h('span', { class: 'sr', role: 'status', text: 'Reading your day.' }));
        return;
      }
      for (const g of [tdBrief(d), tdNext(d), tdCalendar(d), tdList(d), tdMail(d), tdNeeds(d), tdOvernight(d), tdResults(d)]) if (g) box.append(...g);
      box.append(...tdFoot(d));
    });
    const a2 = $('tdAdd'); if (a2) { a2.value = S.tdDraft; if (focused) a2.focus({ preventScroll: true }); }
    if (d) reveal('today', [...box.children]);
  }
  function tdBrief(d) {
    const plain = d.brief && d.brief.plain;
    if (!plain) return null;
    // no voice for arbitrary text on the phone (only a reply of Luke's can be spoken): the brief is shown instead
    const b = h('button', { class: 'btn plain', type: 'button', id: 'tdBriefBtn', 'aria-expanded': TD.brief ? 'true' : 'false', 'aria-controls': 'tdBrief',
      text: TD.brief ? 'Hide Brief' : 'Show Brief' });
    const text = h('div', { class: 'brief', id: 'tdBrief', text: plain });
    text.hidden = !TD.brief;
    b.addEventListener('click', () => {
      const on = !TD.brief;
      glide(text, (v) => { TD.brief = v; text.hidden = !v; }, on);
      b.setAttribute('aria-expanded', on ? 'true' : 'false'); b.textContent = on ? 'Hide Brief' : 'Show Brief';
    });
    return [h('div', { class: 'act-row' }, b), text];
  }
  function tdNext(d) {
    const n = d.next;
    if (!n) return null;
    return group('Next', h('div', { class: 'cell stack td-next' }, h('span', { class: 't', text: n.title || '' }),
      h('div', { class: 'td-when' }, h('span', { text: hm(n) }), h('span', { class: 'td-in', id: 'tdIn', text: nextIn(n) }), n.where ? h('span', { text: n.where }) : null)));
  }
  function tdCalendar(d) {
    const c = d.calendar || {}, items = c.items || [], byId = new Map(items.map((e) => [e.id, e]));
    const rows = items.map((e) => {
      const ov = (e.overlaps || []).map((id) => (byId.get(id) || {}).title).filter(Boolean);
      return h('div', { class: 'cell td-row' + (e.past ? ' past' : '') }, h('span', { class: 'td-time', text: hm(e) }),
        h('span', { class: 'td-main' }, h('span', { class: 't', text: e.title || '' }), e.where ? h('span', { class: 's', text: e.where }) : null,
          ov.length ? h('span', { class: 'td-warn', text: 'Overlaps ' + ov.join(', ') }) : null),
        e.now ? h('span', { class: 'td-now', text: 'Now' }) : null);
    });
    const hasCal = (d.sources || []).some((x) => x.kind === 'calendar');
    if (!rows.length && hasCal) rows.push(h('div', { class: 'cell' }, h('span', { class: 'cell-sub', text: 'Nothing on the calendar today.' })));
    for (const n of c.errors || []) rows.push(h('div', { class: 'cell' }, h('span', { class: 'cell-sub td-bad', text: 'Couldn’t read ' + n + '.' })));
    return group('Calendar', rows);
  }
  function tdMail(d) {
    const m = d.mail || {}, c = m.counts || {};
    const rows = (m.items || []).map((x) => h('div', { class: 'cell td-row' },
      h('span', { class: 'td-main' }, h('span', { class: 't', text: [x.from_name || x.from_addr || '', x.subject || ''].filter(Boolean).join(' · ') })),
      h('span', { class: 'td-t2', text: x.date_hm || '' })));
    for (const n of m.errors || []) rows.push(h('div', { class: 'cell' }, h('span', { class: 'cell-sub td-bad', text: 'Couldn’t read ' + n + '.' })));
    const more = [c.cc ? c.cc + ' more in CC' : '', c.fyi ? c.fyi + (c.fyi === 1 ? ' newsletter' : ' newsletters') : ''].filter(Boolean).join(' · ');
    if (!rows.length && !more) return null;
    if (!rows.length) rows.push(h('div', { class: 'cell' }, h('span', { class: 'cell-sub', text: 'Nothing from people today.' })));
    return group('Mail', rows, more ? h('p', { class: 'footnote', id: 'tdMailMore', text: more }) : null);
  }
  function tdList(d) {
    const fromDoc = [...((d.tasks && d.tasks.overdue) || []), ...((d.tasks && d.tasks.today) || [])];
    const all = S.tasks ? (S.tasks.tasks || []) : fromDoc, open = all.filter((t) => t.state === 'open');
    open.sort((a, b) => (a.due || 9e12) - (b.due || 9e12));
    const rows = open.slice(0, 30).map(taskRow);
    const inp = h('input', { id: 'tdAdd', type: 'text', placeholder: ' ', maxlength: 600, enterkeyhint: 'done', autocomplete: 'off', 'aria-describedby': 'tdAddHint' });
    const form = h('form', { class: 'tdadd', autocomplete: 'off' }, h('label', { class: 'fl' }, inp, h('span', { class: 'fl-l', text: 'Add to your list' })),
      h('button', { class: 'btn small prominent', type: 'submit', text: 'Add' }));
    form.addEventListener('submit', (e) => { e.preventDefault(); addTask(); });
    rows.push(h('div', { class: 'cell stack' }, form));
    const done = S.tasks ? all.filter((t) => t.state === 'done').length : (d.tasks && d.tasks.done_today) || 0;
    const after = [];
    if (S.tdLine) {
      const l = S.tdLine, u = l.change ? h('button', { class: 'qundo', type: 'button', text: 'Undo', 'aria-label': 'Undo: ' + l.text }) : null;
      if (u) u.addEventListener('click', async () => {
        u.disabled = true;
        try { const r = await api('POST', 'task', { op: 'undo', id: l.change }); S.tdLine = { text: r.text || 'Undone.' }; }
        catch (e) { u.disabled = false; if (!failed(e, true)) toast(errText(e, 'That couldn’t be undone.'), true); return; }
        refreshTasks();
      });
      after.push(h('div', { class: 'tdline', role: 'status' }, h('span', { text: l.text }), u));
    }
    after.push(h('p', { class: 'footnote', id: 'tdAddHint', text: 'Say when in the words, like “call the garage at five”.' + (done ? ' Done today: ' + done + '.' : '') }));
    return group('Your list', rows, after);
  }
  function taskRow(t) {
    const busy = S.taskBusy.get(t.id), sub = t.every && t.every.label ? cap(t.every.label) : (t.due_label || '');
    return h('div', { class: 'cell tk' + (t.overdue ? ' overdue' : '') + (busy === 'done' ? ' done' : ''), 'data-flip': 't:' + t.id },
      h('button', { class: 'check', type: 'button', 'aria-pressed': busy === 'done' ? 'true' : 'false', 'aria-label': 'Mark “' + t.text + '” done',
        'data-key': 'tc:' + t.id, onclick: () => taskOp(t, 'done') }),
      h('span', { class: 'td-main' }, h('span', { class: 't', text: t.text }), sub ? h('span', { class: 's', text: (t.overdue ? 'Overdue · ' : '') + sub }) : null),
      h('button', { class: 'tkx', type: 'button', text: '✕', title: 'Drop', 'aria-label': 'Drop “' + t.text + '”', 'data-key': 'tx:' + t.id, onclick: () => taskOp(t, 'drop') }));
  }
  /** a tap on your list is your own action: no question. Optimistic: crossed out at once, back if Luke refuses. */
  async function taskOp(t, op) {
    if (S.taskBusy.has(t.id)) return;
    S.taskBusy.set(t.id, op); renderToday();
    let r = null;
    try { r = await api('POST', 'task', { op, id: t.id }); } catch (e) {
      S.taskBusy.delete(t.id); renderToday();
      if (!failed(e, true)) toast(errText(e, 'That didn’t change.'), true);
      return;
    }
    S.taskBusy.delete(t.id);
    S.tdLine = { text: r.text || 'Done.', change: r.change || '' };
    await refreshTasks();
  }
  async function addTask() {
    const inp = $('tdAdd'), text = inp ? inp.value.trim() : '';
    if (!text) return;
    try {
      const r = await api('POST', 'task', { op: 'add', text, when: text });
      S.tdDraft = ''; if (inp) inp.value = '';
      S.tdLine = { text: r.text || 'Added.', change: r.change || '' };
    } catch (e) { if (!failed(e, true)) S.tdLine = { text: errText(e, 'That couldn’t be added.') }; }
    await refreshTasks();
    renderToday();
  }
  function tdNeeds(d) {
    const ps = (d.projects && d.projects.needs_you) || [];
    return group('Needs you', ps.map((p) => h('button', { class: 'cell td-row', type: 'button', 'data-key': 'tn:' + p.id, onclick: () => openProject(p.id) },
      h('span', { class: 'td-main' }, h('span', { class: 't', text: p.name || '' }),
        h('span', { class: 's', text: p.wait === 'permission' ? 'Waiting for permission' : ((p.questions || []).find(isQuestion) || 'Needs you') })),
      h('span', { class: 'chev' }, icon('chevron-right')))));
  }
  function tdOvernight(d) {
    const ps = (d.projects && d.projects.overnight) || [];
    return group('While you were away', ps.map((p) => h('div', { class: 'cell td-row' },
      h('span', { class: 'td-main' }, h('span', { class: 't', text: p.name || '' }), p.did ? setLong(h('span', { class: 's' }), p.did, { max: 140 }) : null))));
  }
  const WB_WORD = { open: ['Starting', ''], working: ['Working', 'run'], done: ['Done', 'run'], copied_back: ['Copied back', ''], failed: ['Failed', 'bad'], stopped: ['Stopped', 'bad'] };
  const COPY_BACK = 'Copy back at the PC.';
  /** a job's line: what it made, or for one that did not finish why; and the note while there is something to copy back */
  const wbLine = (j) => j.state === 'failed' ? cap(j.line || j.summary || '') : j.summary || j.line || '';
  const wbNote = (j) => { const res = j.result || {}; return (j.state === 'done' || j.state === 'failed') && ((res.new || []).length || (res.changed || []).length) ? COPY_BACK : ''; };
  const RUN_CLS = { running: 'run', needs_you: 'hot', finished: 'run', stopped: 'bad', missed: 'bad', failed: 'bad' };
  function resultRow(o) {
    const open = !!o.sid && S.sessions.some((s) => s.id === o.sid);
    return h('div', { class: 'cell stack' },
      h('div', { class: 'td-row' }, h('span', { class: 'td-main' }, h('span', { class: 't', text: o.name }),
        o.line ? h('span', { class: 's', text: o.line }) : null, o.note ? h('span', { class: 's', text: o.note }) : null),
      h('span', { class: 'word ' + (o.cls || ''), text: o.word })),
      open ? h('div', { class: 'act-row' }, h('button', { class: 'btn plain', type: 'button', onclick: () => openSession(o.sid) }, 'Open Session', icon('chevron-right'))) : null);
  }
  function tdResults(d) {
    const rows = [], now = Date.now() / 1000;
    if (S.wb) {
      for (const j of (S.wb.jobs || []).filter((x) => x.state === 'working' || x.state === 'open' || now - (x.created || 0) < 3 * 86400).slice(0, 6)) {
        const [word, cls] = WB_WORD[j.state] || [cap(j.state), ''];
        rows.push(resultRow({ name: j.name || 'A job', word, cls, line: wbLine(j), sid: j.session_id, note: wbNote(j) }));
      }
    } else {
      for (const r of (d.results || []).filter((x) => x.kind === 'workbench')) {
        const [word, cls] = WB_WORD[r.state] || [cap(r.state), ''];
        // the word beside it says Stopped already
        rows.push(resultRow({ name: r.name, word, cls, line: cap(String(r.line || '').replace(/^stopped:\s*/i, '')), note: (r.actions || []).includes('copy_back') ? COPY_BACK : '' }));
      }
    }
    for (const r of (d.results || []).filter((x) => x.kind === 'schedule')) {
      rows.push(resultRow({ name: r.name || 'A scheduled run', word: r.state_word || cap(r.state), cls: RUN_CLS[r.state] || '', line: r.line,
        sid: r.alive && r.term ? 'host:' + r.term : '' }));
    }
    return group('Results', rows);
  }
  function tdFoot(d) {
    const out = [];
    if (d.privacy) out.push(h('p', { class: 'footnote', text: d.privacy }));
    out.push(h('div', { class: 'tdfoot' }, h('span', { text: 'Updated ' + clock(d.t || TD.fetched / 1000) }),
      h('button', { class: 'btn plain', type: 'button', id: 'tdRefresh', text: 'Refresh', onclick: () => refreshToday(true) })));
    return out;
  }
  // pull to refresh on Today (a fresh read, at most every 15 s)
  function pullInit() {
    let y0 = null, armed = false;
    const note = () => $('todayPull');
    window.addEventListener('touchstart', (e) => { y0 = S.tab === 'today' && window.scrollY <= 0 && e.touches.length === 1 ? e.touches[0].clientY : null; armed = false; }, { passive: true });
    window.addEventListener('touchmove', (e) => {
      if (y0 == null) return;
      const on = e.touches[0].clientY - y0 > 70;
      if (on !== armed) { armed = on; note().hidden = !on; }
    }, { passive: true });
    window.addEventListener('touchend', () => { if (armed) { note().hidden = true; refreshToday(true); } y0 = null; armed = false; }, { passive: true });
  }

  // ---------------------------------------------------------------- reminder cards: Done / Snooze 10 min / Later…
  const TASK_LATER = [['In 1 hour', 'in 1 hour'], ['This evening', 'this evening'], ['Tomorrow morning', 'tomorrow morning']];
  function taskLater(c, el, row, opener) {
    const old = el.querySelector('.lcmenu');
    if (old) { old.remove(); opener.setAttribute('aria-expanded', 'false'); return; }
    const m = h('div', { class: 'lcmenu', role: 'group', 'aria-label': 'Remind me later' });
    for (const [label, when] of TASK_LATER) {
      m.append(h('button', { class: 'btn small', type: 'button', text: label, onclick: () => { m.remove(); taskPress(c, 'snooze', { when }); },
        onkeydown: (e) => { if (e.key === 'Escape') { m.remove(); opener.focus(); } } }));
    }
    el.insertBefore(m, row.nextSibling); opener.setAttribute('aria-expanded', 'true'); m.firstChild.focus();
  }
  async function taskPress(c, op, extra) {
    const t = c.task;
    if (!t) return null;
    S.pressed.set(c.key, { what: op === 'done' ? 'done' : 'snoozed', label: op === 'done' ? 'Done' : 'Snoozed', noLine: op === 'snooze', t: Date.now() });
    const el = S.cardEls.get(c.key);
    if (el) { el._sig = ''; cardFill(el, c); pulse(el); }
    let r = null;
    try { r = await api('POST', 'task', Object.assign({ op, id: t.id }, extra || {})); } catch (e) {
      S.pressed.delete(c.key);
      if (el) { el._sig = ''; cardFill(el, c); }
      if (!failed(e, true)) toast(errText(e, 'That didn’t change just now.'), true);
      return null;
    }
    if (op === 'snooze') addQuiet(r.text || 'Snoozed.', Date.now(), { change: r.change || '' });
    await refreshTasks();
    return r;
  }
  async function taskFromLink(id, op) {
    await refreshTasks();
    const t = ((S.tasks && S.tasks.tasks) || []).find((x) => x.id === id && x.state === 'open');
    if (!t) { toast('That reminder has already been dealt with.'); return; }
    const r = await taskPress({ key: 'r:' + t.id, kind: 'reminder', name: t.text, title: t.text, task: t }, op, op === 'snooze' ? { minutes: 10 } : {});
    if (r) toast(r.text || (op === 'done' ? 'Done.' : 'Snoozed.'));
  }
  function quietUndo(q, tx, b) {
    b.addEventListener('click', async () => {
      b.disabled = true;
      try {
        const r = await api('POST', 'task', { op: 'undo', id: q.change });
        const a = quietLoad();
        for (const x of a) if (x.t === q.t && x.change === q.change) { x.gone = 1; x.text = String(r.text || 'Undone.').slice(0, 300); }
        store.set('quietLines', JSON.stringify(a));
        setLong(tx, r.text || 'Undone.', { max: 90 }); b.remove();
        refreshTasks();
      } catch (e) { b.disabled = false; if (!failed(e, true)) toast(errText(e, 'That couldn’t be undone.'), true); }
    });
  }

  // ---------------------------------------------------------------- hand-off: Continue on PC
  async function handOff(body) {
    try { await api('POST', 'handoff', Object.assign({ to: 'pc' }, body)); toast('It opens when you’re at your desk.'); return true; } catch (e) {
      if (!failed(e, true)) toast(e.status === 404 ? 'That isn’t open on the PC any more.' : errText(e, 'That couldn’t be handed over.'), true);
      return false;
    }
  }

  // ---------------------------------------------------------------- Settings › More: connections and scheduled work
  const CONN_KIND = { mail: 'Email', calendar: 'Calendar', notes: 'Notes', mcp: 'MCP' };
  async function loadConns() {
    try { S.conns = (await api('GET', 'connections')).connections || []; } catch (e) { if (e.status !== 404) failed(e, true); S.conns = S.conns || []; }
    renderConns();
  }
  function renderConns() {
    const wrap = $('connWrap'), list = $('connList'), cs = S.conns || [];
    wrap.hidden = !cs.length;
    keepFocus(() => {
      list.replaceChildren();
      for (const c of cs) {
        const last = c.last || {}, bad = last.ok === false;
        const lastTxt = bad ? 'couldn’t read' : last.ok && last.t ? 'read ' + ago(Date.now() / 1000 - last.t) : '';
        const sw = h('button', { class: 'switch', type: 'button', role: 'switch', 'aria-checked': c.on ? 'true' : 'false', 'aria-labelledby': 'cn-' + c.id, 'data-key': 'cn:' + c.id });
        sw.addEventListener('click', () => toggleConn(c, sw));
        list.append(h('div', { class: 'cell' }, h('span', { class: 'cell-main' }, h('span', { class: 'cell-title', id: 'cn-' + c.id, text: c.name }),
          h('span', { class: 'cell-sub' }, CONN_KIND[c.kind] || 'Connection', lastTxt ? ' · ' : '', lastTxt ? h('span', { class: 'conn-last' + (bad ? ' bad' : ''), text: lastTxt }) : null)), sw));
      }
    });
  }
  async function toggleConn(c, sw) {
    const want = !c.on;
    c.on = want; sw.setAttribute('aria-checked', want ? 'true' : 'false'); pulse(sw);       // live, optimistic
    try { const r = await api('POST', 'connections/toggle', { id: c.id, on: want }); c.on = typeof r.on === 'boolean' ? r.on : want; } catch (e) {
      c.on = !want;
      if (!failed(e, true)) toast(c.name + ' didn’t change: ' + errText(e, 'Luke did not answer.'), true);
    }
    renderConns();
  }
  function renderSched() {
    const wrap = $('schedWrap'), list = $('schedList'), ts = (S.sched && S.sched.timed) || [];
    wrap.hidden = !ts.length;
    keepFocus(() => {
      list.replaceChildren();
      for (const t of ts) {
        const x = h('button', { class: 'tkx', type: 'button', text: '✕', title: 'Cancel', 'aria-label': 'Cancel: ' + (t.line || ''), 'data-key': 'sd:' + t.id });
        x.addEventListener('click', () => dropSched(t, x));
        list.append(h('div', { class: 'cell' }, h('span', { class: 'cell-main' }, setLong(h('span', { class: 'cell-title' }), t.line || '', { max: 90 }),
          t.next_label ? h('span', { class: 'cell-sub', text: 'Next: ' + t.next_label }) : null), x));
      }
    });
  }
  async function dropSched(t, x) {
    x.disabled = true;
    const keep = S.sched.timed.slice();
    S.sched.timed = keep.filter((y) => y.id !== t.id); renderSched();
    try { const r = await api('POST', 'schedule/drop', { id: t.id }); toast(r.text || 'Done. I’ve dropped that.'); } catch (e) {
      S.sched.timed = keep; renderSched();
      if (!failed(e, true)) toast(errText(e, 'That couldn’t be cancelled.'), true);
    }
    refreshSchedule();
  }

  // ---------------------------------------------------------------- the record (read only: Undo is at the PC)
  const PURPOSE = { reply: 'A reply', phone_reply: 'A reply on the phone', brief: 'The brief', tools: 'Reading a connection', board_summary: 'A project summary',
    learn: 'Learning from what you said', condition: 'Checking a condition', gist: 'A session’s answer', summary: 'A summary', schedule_summary: 'A scheduled run’s summary' };
  const WHO = { pc: 'at the PC', phone: 'from your phone', settings: 'in Settings', trigger: 'by an instruction', schedule: 'on a schedule', system: 'by Luke' };
  const RESULT = { failed: ['Failed', 'bad'], asked: ['Asked you first', 'hot'], refused: ['Refused', 'bad'] };
  function openRecord() {
    S.ledger = S.ledger || { tab: 'actions', days: 1, data: null, err: '', loading: '' };
    show('record');
    loadLedger();
  }
  async function loadLedger() {
    const L = S.ledger, key = L.tab + ':' + L.days;
    L.loading = key; L.err = ''; renderRecord();
    try { const r = await api('GET', 'ledger?tab=' + L.tab + '&days=' + L.days + '&limit=200'); if (L.loading === key) L.data = r; } catch (e) {
      if (L.loading === key) L.err = e.message;
      failed(e, true);
    }
    if (L.loading === key) L.loading = '';
    renderRecord();
  }
  function recSentence(t) {
    if (!t) return '';
    const n = t.actions | 0, k = t.sent | 0;
    const a = n ? `Today Luke did ${numWord(n)} ${n === 1 ? 'thing' : 'things'} for you` : 'Luke has done nothing for you today';
    const b = k ? `${numWord(k)} ${k === 1 ? 'request' : 'requests'} left this PC${t.since_hm ? ', the first at ' + t.since_hm : ''}` : 'nothing left this PC';
    return a + '; ' + b + '.';
  }
  function renderRecord() {
    if (S.tab !== 'record' || !S.ledger) return;
    const L = S.ledger, d = L.data;
    for (const b of document.querySelectorAll('[data-rectab]')) b.setAttribute('aria-selected', b.dataset.rectab === L.tab ? 'true' : 'false');
    for (const b of document.querySelectorAll('[data-recdays]')) b.setAttribute('aria-checked', +b.dataset.recdays === L.days ? 'true' : 'false');
    $('recSum').textContent = d && d.today ? recSentence(d.today) : '';
    const list = $('recList');
    list.setAttribute('aria-labelledby', L.tab === 'sent' ? 'recTabSent' : 'recTabActions');
    list.replaceChildren();
    if (!d || d.tab !== L.tab || +d.days !== L.days) {
      list.append(...(L.err && !L.loading ? [h('div', { class: 'empty', text: L.err })] : skeleton(3)));
      return;
    }
    const items = d.items || [];
    if (!items.length) { list.append(h('div', { class: 'empty', text: L.tab === 'sent' ? 'Nothing left this PC in that time.' : 'Luke did nothing for you in that time.' })); return; }
    for (const it of items) list.append(L.tab === 'sent' ? recSent(it, L.days) : recAct(it, L.days));
  }
  function recAct(it, days) {
    const [res, cls] = RESULT[it.result] || ['', ''];
    return h('div', { class: 'cell rec-row' + (it.undone ? ' undone' : '') },
      h('div', { class: 'top' }, h('span', { class: 'when', text: days === 1 ? (it.t_hm || clock(it.t)) : (it.t_label || it.t_hm || '') }), h('span', { class: 'l', text: it.line || '' }),
        it.undone ? h('span', { class: 'word', text: 'Undone' }) : res ? h('span', { class: 'word ' + cls, text: res }) : null),
      it.said ? h('span', { class: 's', text: 'Your words: “' + it.said + '”' }) : null,
      h('span', { class: 's', text: cap([WHO[it.who] || '', it.name || ''].filter(Boolean).join(' · ')) }));
  }
  function recSent(it, days) {
    const src = (it.sources || []).join(', '), wh = it.withheld || [];
    return h('div', { class: 'cell rec-row' },
      h('div', { class: 'top' }, h('span', { class: 'when', text: days === 1 ? (it.t_hm || clock(it.t)) : (it.t_label || it.t_hm || '') }),
        h('span', { class: 'l', text: PURPOSE[it.purpose] || cap(String(it.purpose || 'A request').replace(/_/g, ' ')) }),
        it.profile ? h('span', { class: 'word hot', text: 'Profile shared' }) : null),
      h('span', { class: 's', text: [it.provider, it.model].filter(Boolean).concat([(it.chars | 0).toLocaleString() + ' characters']).join(' · ') }),
      src ? h('span', { class: 's', text: 'From ' + src }) : null,
      wh.length ? h('span', { class: 's', text: 'Held back: ' + wh.join(', ') }) : null);
  }

  // ---------------------------------------------------------------- loops (only while on screen)
  function loops() {
    clearInterval(S.timers.board); clearInterval(S.timers.sess); clearInterval(S.timers.one); clearInterval(S.timers.status);
    clearInterval(S.timers.tasks); clearInterval(S.timers.today); clearInterval(S.timers.tdTick);
    if (!S.token || document.visibilityState !== 'visible') { if (S.feedCtl) S.feedCtl.abort(); return; }
    feedLoop();
    refreshBoard(); refreshSessions(); refreshStatus();
    // the Luke tab's cards are live: sessions and the board are read as often as on their own tabs
    S.timers.board = setInterval(refreshBoard, S.tab === 'board' || S.tab === 'luke' ? 8000 : 30000);
    S.timers.sess = setInterval(refreshSessions, S.tab === 'sessions' || S.tab === 'luke' ? 5000 : 30000);
    S.timers.status = setInterval(refreshStatus, 30000);
    if (S.tab === 'session') S.timers.one = setInterval(loadSession, 2500);
    // 1.3: the list (a reminder's card), and Today while it is on screen
    if (!S.tasks) refreshTasks();            // then on its timer and when the feed says the list changed
    if (!S.wb) refreshWorkbench();
    S.timers.tasks = setInterval(refreshTasks, S.tab === 'luke' || S.tab === 'today' ? 15000 : 60000);
    if (S.tab === 'today') {
      if (!S.today || Date.now() - TD.fetched > 60000) refreshToday(false);
      S.timers.today = setInterval(() => refreshToday(false), 60000);
      S.timers.tdTick = setInterval(tdTick, 30000);
    }
  }

  // ---------------------------------------------------------------- where a link or a notification points
  async function route(hash) {
    const q = new URLSearchParams(String(hash || '').replace(/^#/, ''));
    if (q.has('pair')) {
      // the QR code on the PC (2026-12-18): https://<pc>/phone/app/#pair=NNNNNN fills the code in and pairs at once.
      // The code leaves the address bar first (it is single-use, five minutes, but need not sit in the history).
      const code = String(q.get('pair') || '').replace(/\D/g, '').slice(0, 6);
      history.replaceState(null, '', location.pathname + location.search);
      if (S.token) { show('luke'); toast('This phone is already paired. To pair it again, unpair it in Settings first.'); return; }
      show('pair');
      setCode(''); setCode(code);                        // the six boxes, filled from the link
      if (checkCode(code.length > 0) && code.length === 6) pair();
      return;
    }
    if (!S.token) { show('pair'); return; }
    if (q.has('task')) {
      // a reminder notification's Done / Snooze (1.3): carried out here (the service worker holds no token), only while
      // that reminder is still open on the PC
      const id = q.get('task'), op = q.get('op');
      history.replaceState(null, '', '#luke');
      show('luke');
      if (op === 'done' || op === 'snooze') await taskFromLink(id, op);
      return;
    }
    if (q.has('record')) { openRecord(); return; }
    if (q.has('session')) {
      const id = q.get('session'), n = parseInt(q.get('answer') || '', 10), sig = q.get('sig') || '';
      openSession(id);
      if (n > 0 && sig) {                // a notification's option button: answered here, where it can be seen
        history.replaceState(null, '', '#session=' + encodeURIComponent(id));
        S.sessionId = id; await answerPrompt(sig, n);
      }
      return;
    }
    if (q.has('board')) {
      const pid = q.get('board'), rep = q.get('reply'), ask = q.get('ask') || '';
      if (rep === 'yes' || rep === 'no') {
        // a notification's Yes / No (2026-12-18): answered here, and only while the board still asks that question
        history.replaceState(null, '', '#board');
        await refreshBoard();
        const p = S.board.find((x) => x.id === pid);
        openProject(pid);
        if (!p || !ask || p.ask_id !== ask) { toast('That question has changed. Look again.', true); return; }
        // a link alone never answers (2026-12-19): one tap to confirm what goes, and to whom
        if (!window.confirm(`Answer ${p.name}: “${rep === 'yes' ? 'Yes.' : 'No.'}”?`)) return;
        await cardAnswer({ key: cardKey(p.id, p.name), name: p.name, pid: p.id, kind: 'question', ask }, rep === 'yes' ? 'Yes.' : 'No.');
        return;
      }
      openProject(pid); return;
    }
    for (const t of ['luke', 'today', 'board', 'sessions', 'settings']) if (q.has(t)) { show(t, { keepHash: true }); return; }
    show(S.token ? 'luke' : 'pair');
  }

  function grow(t) { t.style.height = 'auto'; t.style.height = Math.min(t.scrollHeight + 2, window.innerHeight * 0.4) + 'px'; }

  // ---------------------------------------------------------------- start
  function init() {
    for (const e of document.querySelectorAll('[data-icon]')) e.append(icon(e.dataset.icon));
    $('pairForm').addEventListener('submit', pair);
    otpInit();
    window.addEventListener('scroll', onScroll, { passive: true });
    $('pairName').addEventListener('blur', () => { if (!$('pairName').value.trim()) $('pairName').value = guessName(); });
    $('composer').addEventListener('submit', say);
    $('sessForm').addEventListener('submit', sessSend);
    for (const t of [$('sayText'), $('sessText')]) {
      t.addEventListener('input', () => { grow(t); if (t.id === 'sayText') composerButtons(); });
      t.addEventListener('focus', () => document.body.classList.add('typing'));
      t.addEventListener('blur', () => { if (!S.answer) document.body.classList.remove('typing'); });
    }
    $('sayText').addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); say(); } });
    const talk = $('talkBtn');
    talk.addEventListener('pointerdown', (e) => { if (e.button === 0 || e.pointerType !== 'mouse') { try { talk.setPointerCapture(e.pointerId); } catch (_) { /* none */ } micDown(e); } });
    talk.addEventListener('pointerup', micUp);
    talk.addEventListener('pointercancel', micUp);
    talk.addEventListener('contextmenu', (e) => e.preventDefault());
    talk.addEventListener('keydown', (e) => { if ((e.key === ' ' || e.key === 'Enter') && !e.repeat) micDown(e); });
    talk.addEventListener('keyup', (e) => { if (e.key === ' ' || e.key === 'Enter') micUp(e); });
    for (const b of document.querySelectorAll('#tabs button')) b.addEventListener('click', () => show(b.dataset.tab));
    $('sessBack').addEventListener('click', () => { S.sessionId = null; S.session = null; show('sessions'); });
    $('sessStop').addEventListener('click', stopSession);
    $('sessHand').addEventListener('click', () => {
      const id = String(S.sessionId || ''), row = S.sessions.find((x) => x.id === id) || {}, draft = $('sessText').value.slice(0, 2000);
      handOff(id.startsWith('host:') ? { session_id: id, draft } : { project_id: (S.session && S.session.project_id) || row.project_id, draft });
    });
    $('recordBtn').addEventListener('click', openRecord);
    $('recBack').addEventListener('click', () => show('settings'));
    for (const b of document.querySelectorAll('[data-rectab]')) b.addEventListener('click', () => { S.ledger.tab = b.dataset.rectab; loadLedger(); });
    for (const b of document.querySelectorAll('[data-recdays]')) b.addEventListener('click', () => { S.ledger.days = +b.dataset.recdays; loadLedger(); });
    pullInit();
    $('newTaskBtn').addEventListener('click', openTask);
    $('sessSearch').addEventListener('input', () => { S.query = $('sessSearch').value.trim(); renderSessions(); });
    $('checkBtn').addEventListener('click', checkConn);
    // Settings > More opens and closes with its height (3. accordion glide); the summary still toggles it without motion
    $('setMore').querySelector('summary').addEventListener('click', (e) => {
      if (!motion()) return;
      e.preventDefault();
      const d = $('setMore');
      glide(d, (v) => { d.open = v; }, !d.open);
    });
    $('awayBtn').addEventListener('click', async () => {
      const b = $('awayBtn'), on = !(S.status && S.status.away && S.status.away.on);
      b.setAttribute('aria-checked', on ? 'true' : 'false'); pulse(b);           // live: applies as it changes
      try {
        const r = await api('POST', 'away', { on });
        S.status = Object.assign({}, S.status || {}, { away: r });               // the switch and the line under it say what is so: no toast as well
      } catch (e) { if (!failed(e, true)) toast(e.message, true); }
      statusArea(); renderSettings();
    });
    $('pushBtn').addEventListener('click', async () => { $('pushBtn').setAttribute('aria-busy', 'true'); if ((await pushState()) === 'on') pushOff(); else pushOn(false); });
    $('voiceBtn').addEventListener('click', () => {      // Speak replies: a switch (was Off / In Luke's Voice), live
      S.voice = S.voice === 'luke' ? 'off' : 'luke'; store.set('voice', S.voice); if (S.voice === 'luke') unlockAudio();
      pulse($('voiceBtn')); renderSettings();
    });
    $('unpairBtn').addEventListener('click', () => { $('unpairAsk').hidden = false; $('unpairBtn').hidden = true; $('unpairNo').focus(); });
    $('unpairNo').addEventListener('click', () => { $('unpairAsk').hidden = true; $('unpairBtn').hidden = false; $('unpairBtn').focus(); });
    $('unpairYes').addEventListener('click', async () => {
      try { await api('POST', 'webpush/unsubscribe', {}); } catch (_) { /* gone anyway */ }
      try { await api('POST', 'unpair', {}); } catch (_) { /* gone anyway */ }
      $('unpairAsk').hidden = true; $('unpairBtn').hidden = false;
      forget('Unpaired. Remove it on the PC too if it is still listed.');
    });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && S.answer && S.answer.step !== 'sending') closeAnswer(); });
    document.addEventListener('visibilitychange', () => { voiceLine(true); if (document.visibilityState === 'visible') { loops(); if (S.tab === 'session') loadSession(); } else loops(); });
    window.addEventListener('resize', () => voiceLine(true));
    if (RM.addEventListener) RM.addEventListener('change', () => voiceLine(true));
    const SCHEME = window.matchMedia ? window.matchMedia('(prefers-color-scheme: light)') : null;
    if (SCHEME && SCHEME.addEventListener) SCHEME.addEventListener('change', () => voiceLine(true));
    for (const b of document.querySelectorAll('[data-appearance]')) b.addEventListener('click', () => {
      store.set('appearance', b.dataset.appearance === 'dark' ? null : b.dataset.appearance);    // dark: the default, nothing stored
      if (window.lukeAppearance) window.lukeAppearance(b.dataset.appearance);                     // live: applies as it changes
      voiceLine(true); renderSettings();
    });
    window.addEventListener('hashchange', () => route(location.hash));
    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.addEventListener('message', (m) => { if (m.data && typeof m.data.open === 'string') route(m.data.open); });
      registration();
    }
    setConn('unknown');
    route(location.hash);
    if (S.token && pushPossible() && Notification.permission === 'granted') pushOn(true);    // keep Luke's copy of the subscription current
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
