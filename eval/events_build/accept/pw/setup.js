// Acceptance check: Playwright init script, added BEFORE the first navigation.
// Never real: POST /session_start, /session_send, /sleep, /memory, /vocab, /access, /wake_listen, /model for anything but
// claude. Replies are canned unless __t.chatReal. /board and /needs_you are the REAL ones unless __t.board is set.
// Spoken replies start off. Nothing reaches the speakers (zero gain before every destination). The microphone is a
// stand-in stream the test plays stock-voice clips into (optional fan noise, optional copy of Luke's own voice).
// Besides the page-side log (__t.calls), every request the browser really makes is recorded by Playwright in page.__net.
async (page) => {
  if (!page.__net) { page.__net = [];
    page.context().on('request', r => { try { const pd = r.postDataBuffer(); page.__net.push({ t: Date.now(), m: r.method(), url: r.url(), type: r.resourceType(), post: pd ? pd.length : 0, ct: (r.headers()['content-type'] || '') }); } catch (e) {} }); }
  await page.addInitScript(() => {
    if (location.origin !== 'http://127.0.0.1:8750') return;
    try {
      if (!localStorage.getItem('acc.keep')) { localStorage.clear();
        localStorage.setItem('luke.settings', JSON.stringify({ voiceOn: false, micOn: false, watch: true, barge: true, stt: 'local', endWait: 'quick' })); localStorage.setItem('acc.keep', '1'); }
      localStorage.setItem('luke.lastBrief', String(Date.now())); localStorage.setItem('luke.lastGreeting', 'x');
    } catch (e) {}
    const T = window.__t = { calls: [], log: [], beacons: [], board: null, events: null, focus: false, gum: 0, chats: 0, chatReal: false, chatText: '', chatGap: 60, leak: 0, plays: [] };
    const t0 = performance.now(), now = () => Math.round(performance.now() - t0); T.now = now;
    const realFetch = T.realFetch = window.fetch.bind(window);
    const json = o => new Response(JSON.stringify(o), { status: 200, headers: { 'Content-Type': 'application/json' } });
    T.LONG = 'Certainly. The first thing to know is that the workshop bench is clear and every project is steady this evening. The second thing is that the garden shed build finished without a single warning, which is unusual for that project. After that, the kitchen timer experiment ran for a full hour and nothing overheated. Finally, the long report on the weather station is ready to read whenever you would like to go through it together.';
    const sse = (text, signal) => { const words = text.split(/(?<=\s)/), enc = new TextEncoder(); let i = 0, timer = null;
      return new Response(new ReadableStream({ start(c) { const step = () => { if (signal && signal.aborted) { try { c.error(new DOMException('aborted', 'AbortError')); } catch (e) {} return; }
            if (i >= words.length) { c.enqueue(enc.encode('data: [DONE]\n\n')); c.close(); return; }
            c.enqueue(enc.encode('data: ' + JSON.stringify({ choices: [{ delta: { content: words[i++] } }] }) + '\n\n')); timer = setTimeout(step, T.chatGap); };
          if (signal) signal.addEventListener('abort', () => { clearTimeout(timer); try { c.error(new DOMException('aborted', 'AbortError')); } catch (e) {} });
          timer = setTimeout(step, 150); } }), { status: 200, headers: { 'Content-Type': 'text/event-stream' } }); };
    window.fetch = async (url, opt) => { opt = opt || {};
      const u = String(url), m = (opt.method || 'GET').toUpperCase(), full = u.replace(/^https?:\/\/[^/]+/, ''), path = full.split('?')[0];
      const host = /^https?:\/\//.test(u) ? new URL(u).host : location.host;
      const b = opt.body, kind = b == null ? '' : typeof b === 'string' ? 'text' : 'binary', size = b == null ? 0 : typeof b === 'string' ? b.length : (b.byteLength || b.size || 0);
      const rec = { m, path, host, kind, size, at: now(), tune: !!(window.tune && (tune.on || tune.open)) }; if (path !== '/stats') T.calls.push(rec);
      if (kind === 'text' && path !== '/speak') rec.body = b.slice(0, 400);
      if (m === 'POST' && ['/session_start', '/session_send', '/sleep'].includes(path)) { rec.stubbed = true; return json(path === '/session_send' ? { ok: true, stub: true, sent: true, name: 'Test Project' } : { ok: true, stub: true }); }
      if (m === 'POST' && ['/memory', '/vocab', '/access', '/wake_listen'].includes(path)) { rec.blocked = true; return json({ ok: false, stub: true, notes: [] }); }
      if (m === 'POST' && path === '/model') { let mode = ''; try { mode = JSON.parse(b).mode; } catch (e) {} if (mode !== 'claude') { rec.blocked = true; return json({ ok: false, stub: true }); } }
      if (m === 'POST' && path.endsWith('/chat/completions')) { T.chats++; let last = ''; try { const ms = JSON.parse(b).messages; last = ms[ms.length - 1].content; } catch (e) {} rec.last = String(last).slice(-300); rec.path = '/chat';
        if (!T.chatReal) { rec.canned = true; return sse(T.chatText || T.LONG, opt.signal); } rec.real = true; }
      if (path === '/board' && T.board) { rec.fake = true; return json(T.board); }
      if (path === '/needs_you' && T.board) { rec.fake = true; return json([]); }
      let r; try { r = await realFetch(url, opt); } catch (e) { rec.error = e.name; throw e; } rec.status = r.status;
      if (path === '/speak') { try { rec.spoken = decodeURIComponent(r.headers.get('X-Luke-Spoken') || ''); } catch (e) {} }
      if (path === '/transcribe') { try { rec.reply = (await r.clone().json()).text; } catch (e) {} }
      if (path === '/stats' && T.events) { try { const s = await r.clone().json(); s.events = T.events; return json(s); } catch (e) {} }
      return r; };
    const sb = navigator.sendBeacon ? navigator.sendBeacon.bind(navigator) : null;
    navigator.sendBeacon = (url, data) => { T.beacons.push({ url: String(url), data: typeof data === 'string' ? data.slice(0, 200) : '(binary)', at: now() }); return sb ? sb(url, data) : false; };
    Document.prototype.hasFocus = function () { return !!T.focus; };
    const conn = AudioNode.prototype.connect;                 // silence: nothing reaches the speakers
    AudioNode.prototype.connect = function (dst, ...a) { if (dst instanceof AudioDestinationNode) { const g = this.context.createGain(); g.gain.value = 0; conn.call(this, g); return conn.call(g, dst); } return conn.call(this, dst, ...a); };
    const play = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function () { const rec = { at: now(), resumed: this.currentTime > 0.02 }; T.plays.push(rec); this.addEventListener('playing', () => { rec.playing = now(); }, { once: true });
      this.addEventListener('ended', () => { rec.ended = now(); }, { once: true }); return play.call(this); };
    const mk = () => { if (!T.ac) { T.ac = new AudioContext(); T.dest = T.ac.createMediaStreamDestination(); T.noiseGain = T.ac.createGain(); T.noiseGain.gain.value = 0; conn.call(T.noiseGain, T.dest);
        const sr = T.ac.sampleRate, n = T.ac.createBuffer(1, sr * 4, sr), d = n.getChannelData(0); let lp = 0, ss = 0;      // a fan: low rumble, a blade tone, hiss; RMS 1
        for (let i = 0; i < d.length; i++) { const w = Math.random() * 2 - 1; lp = lp * 0.93 + w * 0.07; d[i] = lp * 3 + 0.25 * Math.sin(2 * Math.PI * 310 * i / sr) + 0.2 * w; ss += d[i] * d[i]; }
        const k = 1 / Math.sqrt(ss / d.length); for (let i = 0; i < d.length; i++) d[i] *= k;
        const src = T.ac.createBufferSource(); src.buffer = n; src.loop = true; conn.call(src, T.noiseGain); src.start();
        const h = T.ac.createBuffer(1, sr * 2, sr), hd = h.getChannelData(0); for (let i = 0; i < hd.length; i++) hd[i] = (Math.random() * 2 - 1) * 0.0012;      // the room: a very quiet hiss
        const hs = T.ac.createBufferSource(); hs.buffer = h; hs.loop = true; conn.call(hs, T.dest); hs.start(); } };
    navigator.mediaDevices.getUserMedia = async (c) => { T.gum++; T.constraints = c; mk(); if (T.ac.state === 'suspended') await T.ac.resume().catch(() => {}); return T.dest.stream.clone(); };
    T.setNoise = level => { mk(); T.noiseGain.gain.value = level; };
    const start = AudioBufferSourceNode.prototype.start;      // his voice coming back: a long buffer the page plays is also played into the microphone at T.leak
    AudioBufferSourceNode.prototype.start = function (...a) { try { if (T.leak > 0 && T.ac && this.context !== T.ac && this.buffer && this.buffer.duration > 4) {
        const s = T.ac.createBufferSource(), g = T.ac.createGain(); g.gain.value = T.leak; s.buffer = this.buffer; conn.call(s, g); conn.call(g, T.dest); start.call(s); T.log.push({ ev: 'leak', at: now(), gain: T.leak }); } } catch (e) {}
      return start.apply(this, a); };
    T.clips = {};
    T.clip = async (name, text, voice, rate) => { mk();
      const r = await realFetch('/speak', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text, voice: voice || 'en_US-ryan-high', rate: rate || 0.95 }) });
      const buf = await T.ac.decodeAudioData(await r.arrayBuffer()); T.clips[name] = buf; return +buf.duration.toFixed(2); };
    T.rms = name => { const d = T.clips[name].getChannelData(0); let s = 0, n = 0; for (let i = 0; i < d.length; i++) if (Math.abs(d[i]) > 0.003) { s += d[i] * d[i]; n++; } return Math.sqrt(s / Math.max(1, n)); };
    T.make = (name, parts) => { const sr = T.ac.sampleRate, segs = parts.map(p => { if (typeof p === 'number') return new Float32Array(Math.round(p * sr));
        const b = T.clips[p[0]].getChannelData(0), o = new Float32Array(b.length); for (let i = 0; i < b.length; i++) o[i] = b[i] * (p[1] == null ? 1 : p[1]); return o; });
      const n = segs.reduce((a, s) => a + s.length, 0), out = T.ac.createBuffer(1, n, sr), d = out.getChannelData(0); let o = 0;
      for (const s of segs) { d.set(s, o); o += s.length; } T.clips[name] = out; return +(n / sr).toFixed(2); };
    T.play = (name, gain) => new Promise(res => { const s = T.ac.createBufferSource(), g = T.ac.createGain(); g.gain.value = gain == null ? 1 : gain; s.buffer = T.clips[name]; conn.call(s, g); conn.call(g, T.dest);
      T.log.push({ ev: 'clip', name, at: now() }); s.onended = () => res(); start.call(s); });
    // helpers
    T.msgs = () => [...document.querySelectorAll('#log > *')].map(e => e.innerText.replace(/\s+/g, ' ').trim()).filter(Boolean);
    T.count = re => T.msgs().filter(x => re.test(x)).length;
    T.rows = () => [...document.querySelectorAll('#sessList > *')].map(e => e.innerText.replace(/\s+/g, ' ').trim());
    T.until = async (fn, ms) => { const t = Date.now(); while (Date.now() - t < ms) { try { if (fn()) return true; } catch (e) {} await new Promise(r => setTimeout(r, 50)); } return false; };
    T.proj = (name, over) => Object.assign({ name, folder: 'D:\\Fake\\' + name, id: name.toLowerCase().replace(/\W/g, '').slice(0, 8), state: 'running', age_s: 20, purpose: 'Stand-in project.', standing: 'Working.',
      question: '', questions: [], ask_id: '', turn: 't1', live: true, wait: '', wants: '', wait_s: 0, wait_sure: false, finished: null, linked: false, chan_id: '', chans: 0, running: true, summarised: true, pending: false, stale: false }, over || {});
    T.seq = 1000; T.setBoard = (ps, more) => { T.board = { projects: ps }; T.seq++; T.events = Object.assign({ seq: T.seq, age_s: 0, sessions: 1, received: 5, hooks: true }, more || {}); };
    window.addEventListener('error', e => T.log.push({ ev: 'pageerror', msg: String(e.message), at: now() }));
  });
  await page.setViewportSize({ width: 1500, height: 900 });
  return 'init script added; net log on';
}
