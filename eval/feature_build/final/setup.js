// Final acceptance check: Playwright init script. Real server, real board, real Claude replies.
// Stubbed: POST /session_start, /session_send, /sleep (never real), POST /model for anything but claude.
// Optional overrides set from the test: __t.board (object) replaces /board; __t.channels replaces /channels.
async (page) => {
  await page.addInitScript(() => {
    try {
      const s = JSON.parse(localStorage.getItem('luke.settings') || '{}'); s.voiceOn = false; s.micOn = false;
      localStorage.setItem('luke.settings', JSON.stringify(s));
    } catch (e) {}
    const T = window.__t = { calls: [], board: null, channels: null, gum: 0, transcribeStub: null };
    const realFetch = window.fetch.bind(window);
    const json = o => new Response(JSON.stringify(o), { status: 200, headers: { 'Content-Type': 'application/json' } });
    window.fetch = async (url, opt) => {
      const u = String(url), m = ((opt && opt.method) || 'GET').toUpperCase(), full = u.replace(/^https?:\/\/[^/]+/, ''), path = full.split('?')[0];
      if (m === 'POST' && ['/session_start', '/session_send', '/sleep'].includes(path)) {
        T.calls.push({ path, stubbed: true, body: opt.body, at: Date.now() });
        if (path === '/session_send') return json({ ok: true, stub: true, sent: true });
        return json({ ok: true, stub: true });
      }
      if (m === 'POST' && path === '/model') {
        let mode = ''; try { mode = JSON.parse(opt.body).mode; } catch (e) {}
        T.calls.push({ path, mode, at: Date.now(), blocked: mode !== 'claude' });
        if (mode !== 'claude') return json({ ok: false, stub: true });
      }
      if (m === 'POST' && path === '/v1/chat/completions') T.calls.push({ path, at: Date.now(), body: opt.body });
      if (path === '/board' && T.board) { T.calls.push({ path, fake: true }); return json(T.board); }
      if (path === '/channels' && T.channels) return json({ channels: T.channels });
      if (path === '/transcribe' && T.transcribeStub) { T.calls.push({ path, stubbed: true }); return json(T.transcribeStub); }
      if (m === 'POST' && !['/v1/chat/completions'].includes(path)) T.calls.push({ path, at: Date.now(), body: typeof opt.body === 'string' ? opt.body.slice(0, 400) : '(binary)' });
      return realFetch(url, opt);
    };
    navigator.mediaDevices.getUserMedia = async () => {
      T.gum++;
      if (!T.ac) { T.ac = new AudioContext(); T.dest = T.ac.createMediaStreamDestination(); const o = T.ac.createConstantSource(); o.offset.value = 0; o.connect(T.dest); o.start(); }
      if (T.ac.state === 'suspended') await T.ac.resume().catch(() => {});
      return T.dest.stream.clone();
    };
  });
  await page.setViewportSize({ width: 1500, height: 900 });
  return 'init script added';
}
