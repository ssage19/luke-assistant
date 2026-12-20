// Review 2: Playwright init script (pasted inline BEFORE the first navigation).
// Never real: POST /session_start, /session_send, /sleep, /memory, /vocab, /access, /wake_listen, /model for anything
// but claude. Replies are canned. /board is always the stand-in (T.board), so no summary is ever asked for.
// /stats is the real one with `events` replaced by T.events when set. Spoken replies are off; nothing reaches the
// speakers; the microphone is a quiet hiss. document.hasFocus() answers T.focus. sendBeacon is recorded and passed on.
async (page) => {
  await page.addInitScript(() => {
    try {
      const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
      if (!localStorage.getItem('t.keep')) { s.voiceOn = false; s.micOn = false; s.watch = true; s.barge = true; s.stt = 'local'; s.endWait = 'quick'; delete s.micBar; delete s.leadIn; delete s.talkBar; delete s.sttModel; delete s.listenPrev; }
      localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('t.keep', '1');
      localStorage.setItem('luke.lastBrief', String(Date.now())); localStorage.setItem('luke.lastGreeting', 'x');
    } catch (e) {}
    const T = window.__t = { calls: [], beacons: [], board: { projects: [] }, events: null, focus: false, gum: 0, chats: 0 };
    const realFetch = T.realFetch = window.fetch.bind(window);
    const json = o => new Response(JSON.stringify(o), { status: 200, headers: { 'Content-Type': 'application/json' } });
    const sse = (text) => { const enc = new TextEncoder(); return new Response(new ReadableStream({ start(c) {
      c.enqueue(enc.encode('data: ' + JSON.stringify({ choices: [{ delta: { content: text } }] }) + '\n\n')); c.enqueue(enc.encode('data: [DONE]\n\n')); c.close(); } }), { status: 200, headers: { 'Content-Type': 'text/event-stream' } }); };
    window.fetch = async (url, opt) => { opt = opt || {};
      const u = String(url), m = (opt.method || 'GET').toUpperCase(), full = u.replace(/^https?:\/\/[^/]+/, ''), path = full.split('?')[0];
      const b = opt.body, rec = { m, path, at: Date.now() }; if (path !== '/stats') T.calls.push(rec);
      if (typeof b === 'string' && path !== '/speak') rec.body = b.slice(0, 300);
      if (m === 'POST' && ['/session_start', '/session_send', '/sleep'].includes(path)) { rec.stubbed = true; return json({ ok: true, stub: true }); }
      if (m === 'POST' && ['/memory', '/vocab', '/access', '/wake_listen'].includes(path)) { rec.blocked = true; return json({ ok: false, stub: true, notes: [] }); }
      if (m === 'POST' && path === '/model') { let mode = ''; try { mode = JSON.parse(b).mode; } catch (e) {} if (mode !== 'claude') { rec.blocked = true; return json({ ok: false, stub: true }); } }
      if (m === 'POST' && path.endsWith('/chat/completions')) { T.chats++; rec.canned = true; return sse('It is a quarter past nine.'); }
      if (path === '/board') { rec.fake = true; return json(T.board); }
      if (path === '/needs_you') { rec.fake = true; return json([]); }
      const r = await realFetch(url, opt); rec.status = r.status;
      if (path === '/stats' && T.events) { try { const s = await r.clone().json(); s.events = T.events; return json(s); } catch (e) {} }
      return r; };
    const sb = navigator.sendBeacon ? navigator.sendBeacon.bind(navigator) : null;
    navigator.sendBeacon = (url, data) => { T.beacons.push({ url: String(url), data: typeof data === 'string' ? data : '(binary)' }); return sb ? sb(url, data) : false; };
    Document.prototype.hasFocus = function () { return !!T.focus; };
    const conn = AudioNode.prototype.connect;                 // silence: nothing reaches the speakers
    AudioNode.prototype.connect = function (dst, ...a) { if (dst instanceof AudioDestinationNode) { const g = this.context.createGain(); g.gain.value = 0; conn.call(this, g); return conn.call(g, dst); } return conn.call(this, dst, ...a); };
    navigator.mediaDevices.getUserMedia = async () => { T.gum++;
      if (!T.ac) { T.ac = new AudioContext(); T.dest = T.ac.createMediaStreamDestination();
        const sr = T.ac.sampleRate, h = T.ac.createBuffer(1, sr * 2, sr), hd = h.getChannelData(0); for (let i = 0; i < hd.length; i++) hd[i] = (Math.random() * 2 - 1) * 0.0012;
        const hs = T.ac.createBufferSource(); hs.buffer = h; hs.loop = true; conn.call(hs, T.dest); hs.start(); }
      if (T.ac.state === 'suspended') await T.ac.resume().catch(() => {});
      return T.dest.stream.clone(); };
    // helpers for the tests
    T.proj = (name, over) => Object.assign({ name, folder: 'D:\\Fake\\' + name, id: name.toLowerCase().replace(/\W/g, '').slice(0, 8), state: 'running', age_s: 20, purpose: 'Stand-in project.', standing: 'Working.',
      question: '', questions: [], ask_id: '', turn: 't1', live: true, wait: '', wants: '', wait_s: 0, wait_sure: false, finished: null, linked: false, chan_id: '', chans: 0, running: true, summarised: true, pending: false, stale: false }, over || {});
    T.perm = (name, askId, sure, waitS, wants) => T.proj(name, { state: 'needs_you', wait: 'permission', wait_sure: !!sure, wait_s: waitS || 0, wants: wants || 'npm run …', ask_id: askId,
      question: 'It is waiting for your permission to run a command in its window.', questions: ['It is waiting for your permission to run a command in its window.'] });
    T.seq = 1; T.setBoard = (ps, more) => { T.board = { projects: ps }; T.seq++; T.events = Object.assign({ seq: T.seq, age_s: 0, sessions: 1, received: 5, hooks: true }, more || {}); };
    T.said = () => [...document.querySelectorAll('#log *')].map(e => e.childElementCount ? '' : (e.textContent || '').trim()).filter(Boolean);
    T.count = re => (document.getElementById('log').innerText.match(re) || []).length;
  });
  await page.setViewportSize({ width: 1500, height: 900 });
  return 'init script added';
}
