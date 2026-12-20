// Playwright init script for the speech page tests (pasted inline into browser_run_code before the first navigation).
// Never real: POST /session_start, /session_send, /sleep, /memory, /vocab, /access, /model for anything but claude.
// Replies come from a canned stream unless __t.chatReal is set. The page is silenced (every connection to the speakers
// goes through a zero gain), the microphone is a stream the test plays clips into, and speech calls are logged with times.
async (page) => {
  await page.addInitScript(() => {
    try {
      const s = JSON.parse(localStorage.getItem('luke.settings') || '{}'); s.voiceOn = false; s.micOn = false; s.watch = true; s.barge = true; s.stt = 'local'; s.endWait = 'quick'; s.voice = '';
      localStorage.setItem('luke.settings', JSON.stringify(s));
      localStorage.setItem('luke.lastBrief', String(Date.now()));
      localStorage.removeItem('luke.history'); localStorage.removeItem('anorak.history');
    } catch (e) {}
    const T = window.__t = { calls: [], log: [], board: null, channels: null, briefing: null, gum: 0, chatReal: false, chatText: '', chatGap: 60, chats: 0, plays: [] };
    const t0 = performance.now(), now = () => Math.round(performance.now() - t0);
    T.now = now;
    const realFetch = T.realFetch = window.fetch.bind(window);
    const json = o => new Response(JSON.stringify(o), { status: 200, headers: { 'Content-Type': 'application/json' } });
    const LONG = 'Certainly. The first thing to know is that the workshop bench is clear and every project is steady this evening. The second thing is that the garden shed build finished without a single warning, which is unusual for that project. After that, the kitchen timer experiment ran for a full hour and nothing overheated. Finally, the long report on the weather station is ready to read whenever you would like to go through it together.';
    T.LONG = LONG;
    const sse = (text, signal) => { const words = text.split(/(?<=\s)/), enc = new TextEncoder(); let i = 0, timer = null;
      return new Response(new ReadableStream({
        start(c) { const step = () => { if (signal && signal.aborted) { try { c.error(new DOMException('aborted', 'AbortError')); } catch (e) {} return; }
            if (i >= words.length) { c.enqueue(enc.encode('data: [DONE]\n\n')); c.close(); return; }
            c.enqueue(enc.encode('data: ' + JSON.stringify({ choices: [{ delta: { content: words[i++] } }] }) + '\n\n')); timer = setTimeout(step, T.chatGap); };
          if (signal) signal.addEventListener('abort', () => { clearTimeout(timer); try { c.error(new DOMException('aborted', 'AbortError')); } catch (e) {} });
          timer = setTimeout(step, 150); } }), { status: 200, headers: { 'Content-Type': 'text/event-stream' } }); };
    window.fetch = async (url, opt) => {
      opt = opt || {};
      const u = String(url), m = (opt.method || 'GET').toUpperCase(), full = u.replace(/^https?:\/\/[^/]+/, ''), path = full.split('?')[0];
      const body = typeof opt.body === 'string' ? opt.body : (opt.body ? '(binary)' : '');
      if (m === 'POST' && ['/session_start', '/session_send', '/sleep'].includes(path)) { T.calls.push({ path, stubbed: true, body, at: now() });
        return json(path === '/session_send' ? { ok: true, stub: true, sent: true, name: 'Test Project' } : { ok: true, stub: true }); }
      if (m === 'POST' && ['/memory', '/vocab', '/access', '/wake'].includes(path)) { T.calls.push({ path, blocked: true, body: body.slice(0, 200), at: now() }); return json({ ok: false, stub: true, notes: [] }); }
      if (m === 'POST' && path === '/model') { let mode = ''; try { mode = JSON.parse(body).mode; } catch (e) {}
        T.calls.push({ path, mode, at: now(), blocked: mode !== 'claude' }); if (mode !== 'claude') return json({ ok: false, stub: true }); }
      if (m === 'POST' && path.endsWith('/chat/completions')) { T.chats++; let last = ''; try { const ms = JSON.parse(body).messages; last = ms[ms.length - 1].content; } catch (e) {}
        T.calls.push({ path: '/chat', at: now(), real: !!T.chatReal, last: last.slice(-300) });
        if (!T.chatReal) return sse(T.chatText || LONG, opt.signal); }
      if (path === '/board' && T.board) return json(T.board);
      if (path === '/channels' && T.channels) return json({ channels: T.channels });
      if (path === '/briefing' && T.briefing) return json(T.briefing);
      if (m === 'POST' && ['/speak', '/speak_cancel', '/speak_warm', '/transcribe'].includes(path)) {
        const rec = { path, at: now(), body: body.slice(0, 500) }; T.calls.push(rec);
        try { const r = await realFetch(url, opt); rec.status = r.status; rec.ms = now() - rec.at;
          if (path === '/speak') { rec.spoken = decodeURIComponent(r.headers.get('X-Luke-Spoken') || ''); rec.synth = r.headers.get('X-Luke-Synth-Ms'); }
          else { try { rec.reply = await r.clone().json(); } catch (e) {} }
          return r; } catch (e) { rec.error = e.name; rec.ms = now() - rec.at; throw e; } }
      if (m === 'POST') T.calls.push({ path, at: now(), body: body.slice(0, 300) });
      return realFetch(url, opt);
    };
    // silence: nothing reaches the speakers, timing is unchanged
    const conn = AudioNode.prototype.connect;
    AudioNode.prototype.connect = function (dst, ...a) { if (dst instanceof AudioDestinationNode) { const g = this.context.createGain(); g.gain.value = 0; conn.call(this, g); return conn.call(g, dst); } return conn.call(this, dst, ...a); };
    const play = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function () { const rec = { at: now(), resumed: this.currentTime > 0.02 }; T.plays.push(rec); this.addEventListener('playing', () => { rec.playing = now(); }, { once: true });
      this.addEventListener('ended', () => { rec.ended = now(); }, { once: true }); return play.call(this); };
    // the microphone: a stream the test plays clips into (a very quiet hiss stands for the room)
    navigator.mediaDevices.getUserMedia = async () => { T.gum++;
      if (!T.ac) { T.ac = new AudioContext(); T.dest = T.ac.createMediaStreamDestination();
        const n = T.ac.createBuffer(1, T.ac.sampleRate * 2, T.ac.sampleRate), d = n.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * 0.0015;
        const src = T.ac.createBufferSource(); src.buffer = n; src.loop = true; src.connect(T.dest); src.start(); }
      if (T.ac.state === 'suspended') await T.ac.resume().catch(() => {});
      return T.dest.stream.clone(); };
    // clips: stock voices from Luke's own /speak (no page id, so never abandoned), kept on this PC
    T.clips = {};
    T.clip = async (name, text, voice, rate) => { if (!T.ac) { T.ac = new AudioContext(); T.dest = T.ac.createMediaStreamDestination(); }
      const r = await realFetch('/speak', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text, voice: voice || 'en_US-ryan-high', rate: rate || 0.95 }) });
      const buf = await T.ac.decodeAudioData(await r.arrayBuffer()); T.clips[name] = buf; return +buf.duration.toFixed(2); };
    // cut a clip, or join clips with silences: parts are [name, fromSeconds, toSeconds] or a number of seconds of silence
    T.make = (name, parts, gain) => { const sr = T.ac.sampleRate, segs = parts.map(p => { if (typeof p === 'number') return new Float32Array(Math.round(p * sr));
        const b = T.clips[p[0]].getChannelData(0); return b.slice(Math.round((p[1] || 0) * sr), p[2] ? Math.round(p[2] * sr) : b.length); });
      const n = segs.reduce((a, s) => a + s.length, 0), out = T.ac.createBuffer(1, n, sr), d = out.getChannelData(0); let o = 0;
      for (const s of segs) { for (let i = 0; i < s.length; i++) d[o + i] = s[i] * (gain || 1); o += s.length; } T.clips[name] = out; return +(n / sr).toFixed(2); };
    T.noise = (name, secs, level) => { const sr = T.ac.sampleRate, n = Math.round(secs * sr), out = T.ac.createBuffer(1, n, sr), d = out.getChannelData(0); let lp = 0;
      for (let i = 0; i < n; i++) { lp = lp * 0.9 + (Math.random() * 2 - 1) * 0.1; const env = Math.sin(Math.PI * i / n) ** 0.5 * Math.exp(-3 * i / n); d[i] = lp * env * (level || 1) * 4; } T.clips[name] = out; return secs; };
    T.play = (name, gain) => new Promise(res => { const s = T.ac.createBufferSource(), g = T.ac.createGain(); g.gain.value = gain || 1; s.buffer = T.clips[name]; s.connect(g); g.connect(T.dest);
      T.log.push({ ev: 'clip', name, at: now(), dur: +s.buffer.duration.toFixed(2) }); s.onended = () => { T.log.push({ ev: 'clipEnd', name, at: now() }); res(); }; s.start(); });
    T.mark = (ev, x) => T.log.push({ ev, at: now(), ...(x || {}) });
  });
  await page.setViewportSize({ width: 1500, height: 900 });
  return 'init script added';
}
