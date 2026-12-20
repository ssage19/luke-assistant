// Playwright init script for the "Tune to my voice" browser tests (pasted inline before the first navigation).
// Never real: POST /session_start, /session_send, /sleep, /memory, /vocab, /access, /wake_listen, /model for anything but claude.
// Replies come from a canned stream. Nothing reaches the speakers. The microphone is a stream the test plays stock-voice
// clips into, with an optional fan noise and an optional copy of whatever the page plays (T.leak) as "his voice coming back".
// Every request the page makes is logged in T.calls (method, path, kind and size of the body).
async (page) => {
  await page.addInitScript(() => {
    try {
      const s = JSON.parse(localStorage.getItem('luke.settings') || '{}'); if (!localStorage.getItem('t.keep')) { s.voiceOn = false; s.micOn = false; s.watch = false; s.barge = true; s.stt = 'local'; s.endWait = 'quick'; s.voice = ''; delete s.micBar; delete s.leadIn; delete s.talkBar; delete s.sttModel; }
      localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('t.keep', '1');
      localStorage.setItem('luke.lastBrief', String(Date.now())); localStorage.setItem('luke.lastGreeting', 'x');
    } catch (e) {}
    const T = window.__t = { calls: [], log: [], gum: 0, chats: 0, leak: 0, noise: 0 };
    const t0 = performance.now(), now = () => Math.round(performance.now() - t0); T.now = now;
    const realFetch = T.realFetch = window.fetch.bind(window);
    const json = o => new Response(JSON.stringify(o), { status: 200, headers: { 'Content-Type': 'application/json' } });
    const sse = (text) => { const enc = new TextEncoder(); return new Response(new ReadableStream({ start(c) {
      c.enqueue(enc.encode('data: ' + JSON.stringify({ choices: [{ delta: { content: text } }] }) + '\n\n')); c.enqueue(enc.encode('data: [DONE]\n\n')); c.close(); } }), { status: 200, headers: { 'Content-Type': 'text/event-stream' } }); };
    window.fetch = async (url, opt) => { opt = opt || {};
      const u = String(url), m = (opt.method || 'GET').toUpperCase(), full = u.replace(/^https?:\/\/[^/]+/, ''), path = full.split('?')[0];
      const host = /^https?:\/\//.test(u) ? new URL(u).host : location.host;
      const b = opt.body, kind = b == null ? '' : typeof b === 'string' ? 'text' : 'binary', size = b == null ? 0 : typeof b === 'string' ? b.length : (b.byteLength || b.size || 0);
      const rec = { m, path, host, kind, size, at: now(), tune: !!(window.tune && (tune.on || tune.open)) }; T.calls.push(rec);
      if (kind === 'text' && path !== '/speak') rec.body = b.slice(0, 400);
      if (m === 'POST' && ['/session_start', '/session_send', '/sleep'].includes(path)) { rec.stubbed = true; return json({ ok: true, stub: true }); }
      if (m === 'POST' && ['/memory', '/vocab', '/access', '/wake_listen'].includes(path)) { rec.blocked = true; return json({ ok: false, stub: true, notes: [] }); }
      if (m === 'POST' && path === '/model') { let mode = ''; try { mode = JSON.parse(b).mode; } catch (e) {} if (mode !== 'claude') { rec.blocked = true; return json({ ok: false, stub: true }); } }
      if (m === 'POST' && path.endsWith('/chat/completions')) { T.chats++; rec.canned = true; return sse('It is a quarter past nine.'); }
      const r = await realFetch(url, opt); rec.status = r.status;
      if (path === '/transcribe') { try { rec.reply = (await r.clone().json()).text; } catch (e) {} }
      return r; };
    const conn = AudioNode.prototype.connect;                 // silence: nothing reaches the speakers
    AudioNode.prototype.connect = function (dst, ...a) { if (dst instanceof AudioDestinationNode) { const g = this.context.createGain(); g.gain.value = 0; conn.call(this, g); return conn.call(g, dst); } return conn.call(this, dst, ...a); };
    const mk = () => { if (!T.ac) { T.ac = new AudioContext(); T.dest = T.ac.createMediaStreamDestination(); T.noiseGain = T.ac.createGain(); T.noiseGain.gain.value = 0; conn.call(T.noiseGain, T.dest);
        const sr = T.ac.sampleRate, n = T.ac.createBuffer(1, sr * 4, sr), d = n.getChannelData(0); let lp = 0, ss = 0;      // a fan: low rumble, a blade tone, hiss; RMS 1
        for (let i = 0; i < d.length; i++) { const w = Math.random() * 2 - 1; lp = lp * 0.93 + w * 0.07; d[i] = lp * 3 + 0.25 * Math.sin(2 * Math.PI * 310 * i / sr) + 0.2 * w; ss += d[i] * d[i]; }
        const k = 1 / Math.sqrt(ss / d.length); for (let i = 0; i < d.length; i++) d[i] *= k;
        const src = T.ac.createBufferSource(); src.buffer = n; src.loop = true; conn.call(src, T.noiseGain); src.start();
        const h = T.ac.createBuffer(1, sr * 2, sr), hd = h.getChannelData(0); for (let i = 0; i < hd.length; i++) hd[i] = (Math.random() * 2 - 1) * 0.0012;      // the room: a very quiet hiss
        const hs = T.ac.createBufferSource(); hs.buffer = h; hs.loop = true; conn.call(hs, T.dest); hs.start(); } };
    navigator.mediaDevices.getUserMedia = async (c) => { T.gum++; T.constraints = c; mk(); if (T.ac.state === 'suspended') await T.ac.resume().catch(() => {}); return T.dest.stream.clone(); };
    T.setNoise = level => { mk(); T.noiseGain.gain.value = level; };
    // his voice coming back: whatever long buffer the page plays is also played into the microphone at T.leak
    const start = AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start = function (...a) { try { if (T.leak > 0 && T.ac && this.context !== T.ac && this.buffer && this.buffer.duration > 4) {
        const s = T.ac.createBufferSource(), g = T.ac.createGain(); g.gain.value = T.leak; s.buffer = this.buffer; conn.call(s, g); conn.call(g, T.dest); start.call(s); T.log.push({ ev: 'leak', at: now(), gain: T.leak }); } } catch (e) {}
      return start.apply(this, a); };
    T.clips = {};
    T.clip = async (name, text, voice, rate) => { mk();
      const r = await realFetch('/speak', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text, voice: voice || 'en_US-ryan-high', rate: rate || 0.95 }) });
      const buf = await T.ac.decodeAudioData(await r.arrayBuffer()); T.clips[name] = buf; return +buf.duration.toFixed(2); };
    T.rms = name => { const d = T.clips[name].getChannelData(0); let s = 0, n = 0; for (let i = 0; i < d.length; i++) if (Math.abs(d[i]) > 0.003) { s += d[i] * d[i]; n++; } return Math.sqrt(s / Math.max(1, n)); };
    // join clips: parts are [name, gain] or a number of seconds of silence
    T.make = (name, parts) => { const sr = T.ac.sampleRate, segs = parts.map(p => { if (typeof p === 'number') return new Float32Array(Math.round(p * sr));
        const b = T.clips[p[0]].getChannelData(0), o = new Float32Array(b.length); for (let i = 0; i < b.length; i++) o[i] = b[i] * (p[1] == null ? 1 : p[1]); return o; });
      const n = segs.reduce((a, s) => a + s.length, 0), out = T.ac.createBuffer(1, n, sr), d = out.getChannelData(0); let o = 0;
      for (const s of segs) { d.set(s, o); o += s.length; } T.clips[name] = out; return +(n / sr).toFixed(2); };
    T.play = (name, gain) => new Promise(res => { const s = T.ac.createBufferSource(), g = T.ac.createGain(); g.gain.value = gain == null ? 1 : gain; s.buffer = T.clips[name]; conn.call(s, g); conn.call(g, T.dest);
      T.log.push({ ev: 'clip', name, at: now() }); s.onended = () => res(); start.call(s); });
  });
  await page.setViewportSize({ width: 1500, height: 900 });
  return 'init script added';
}
