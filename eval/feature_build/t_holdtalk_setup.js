// Playwright set-up for the hold-to-talk tests: run with browser_run_code_unsafe before anything else.
// Nothing here is part of Luke. It (1) keeps spoken replies and the greeting off in the test profile, (2) stubs the
// POSTs that must never really happen in a test, (3) records the calls the tests look at, and (4) replaces the
// microphone with a stream the test can play a synthesized clip into, so the real capture chain runs end to end.
async (page) => {
  await page.addInitScript(() => {
    try {
      const s = JSON.parse(localStorage.getItem('luke.settings') || '{}'); s.voiceOn = false; s.micOn = false;
      localStorage.setItem('luke.settings', JSON.stringify(s)); sessionStorage.setItem('luke.quiet', '1');
    } catch (e) {}
    const T = window.__t = { calls: [], gum: 0, sends: [] };
    const realFetch = window.fetch.bind(window);
    window.fetch = async (url, opt) => {
      const u = String(url), m = ((opt && opt.method) || 'GET').toUpperCase(), path = u.replace(/^https?:\/\/[^/]+/, '').split('?')[0];
      if (m === 'POST' && ['/session_start', '/session_send', '/sleep'].includes(path)) {
        T.calls.push({ path, stubbed: true, body: opt.body });
        return new Response(JSON.stringify({ ok: false, stub: true, message: 'stubbed in test' }), { status: 200, headers: { 'Content-Type': 'application/json' } });
      }
      if (m === 'POST' && path === '/v1/chat/completions') {      // no model call in these tests
        T.calls.push({ path, stubbed: true });
        return new Response('data: {"choices":[{"delta":{"content":"(test reply)"}}]}\n\ndata: [DONE]\n\n', { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
      }
      if (path === '/transcribe' && T.transcribeStub) {
        T.calls.push({ path, stubbed: true, bytes: opt.body.byteLength });
        return new Response(JSON.stringify(T.transcribeStub), { status: 200, headers: { 'Content-Type': 'application/json' } });
      }
      const r = await realFetch(url, opt);
      if (path === '/transcribe' || path === '/vocab') {
        let body = null; try { body = await r.clone().json(); } catch (e) {}
        T.calls.push({ path, method: m, bytes: opt && opt.body && opt.body.byteLength, sent: (opt && typeof opt.body === 'string') ? opt.body : undefined, reply: body });
      }
      return r;
    };
    // The fake microphone: silence until T.play(arrayBuffer) plays a clip into it.
    navigator.mediaDevices.getUserMedia = async () => {
      T.gum++;
      if (T.gumError) { const e = new Error('denied in test'); e.name = T.gumError; throw e; }
      if (!T.ac) { T.ac = new AudioContext(); T.dest = T.ac.createMediaStreamDestination(); const o = T.ac.createConstantSource(); o.offset.value = 0; o.connect(T.dest); o.start(); }
      if (T.ac.state === 'suspended') await T.ac.resume().catch(() => {});
      const st = T.dest.stream.clone(); T.live = (T.live || []); T.live.push(st); return st;
    };
    T.load = async (text, voice) => {
      const r = await realFetch('/speak', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text, voice: voice || 'en_GB-alan-medium' }) });
      if (!r.ok) throw new Error('speak ' + r.status);
      if (!T.ac) { T.ac = new AudioContext(); T.dest = T.ac.createMediaStreamDestination(); const o = T.ac.createConstantSource(); o.offset.value = 0; o.connect(T.dest); o.start(); }
      return await T.ac.decodeAudioData(await r.arrayBuffer());
    };
    T.play = (buf) => { const n = T.ac.createBufferSource(); n.buffer = buf; n.connect(T.dest); n.start(); return buf.duration; };
  });
  return 'init script added';
}
