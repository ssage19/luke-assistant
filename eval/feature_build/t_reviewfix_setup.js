// Playwright set-up for the review-fix browser tests: run with browser_run_code_unsafe before navigating.
// Nothing here is part of Luke. Spoken replies, hands-free and the greeting are off in the test profile. No session
// is ever opened, no message is ever sent to one, he is never put to sleep and no model is called: those POSTs are
// answered here. The board, the channel list and the folder look-up are answered from test data, so no real project
// is involved and no summary is paid for.
async (page) => {
  await page.addInitScript(() => {
    try {
      const s = JSON.parse(localStorage.getItem('luke.settings') || '{}'); s.voiceOn = false; s.micOn = false;
      localStorage.setItem('luke.settings', JSON.stringify(s)); sessionStorage.setItem('luke.quiet', '1');
      localStorage.removeItem('luke.needsSeen'); localStorage.removeItem('luke.history');
      const boot = sessionStorage.getItem('t.boot'); if (boot) window.__boot = JSON.parse(boot);
    } catch (e) {}
    const B = window.__boot || {};
    const T = window.__t = { calls: [], gum: 0, board: { projects: [] }, channels: [], target: null, look: null, reply: '(test reply)', talk: B.talk || null, gumDelay: 0 };
    const realFetch = window.fetch.bind(window);
    const json = o => new Response(JSON.stringify(o), { status: 200, headers: { 'Content-Type': 'application/json' } });
    window.fetch = async (url, opt) => {
      const u = String(url), m = ((opt && opt.method) || 'GET').toUpperCase(), full = u.replace(/^https?:\/\/[^/]+/, ''), path = full.split('?')[0];
      const q = new URLSearchParams(full.split('?')[1] || '');
      if (m === 'POST' && ['/session_start', '/session_send', '/sleep', '/model'].includes(path)) {
        T.calls.push({ path, stubbed: true, body: opt.body });
        return json({ ok: false, stub: true, message: 'stubbed in test' });
      }
      if (m === 'POST' && path === '/v1/chat/completions') {
        T.calls.push({ path, stubbed: true, said: (JSON.parse(opt.body).messages.slice(-1)[0].content || '').split('[The user says:]\n').pop() });
        return new Response('data: ' + JSON.stringify({ choices: [{ delta: { content: T.reply } }] }) + '\n\ndata: [DONE]\n\n', { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
      }
      if (path === '/board') { T.calls.push({ path }); return json(T.board); }
      if (path === '/channels') return json({ channels: T.channels });
      if (path === '/session_target') { T.calls.push({ path, q: q.get('q') }); return json(T.target || { folder: null, name: null, suggest: [], running: false, linked: false }); }
      if (path === '/project_look') { T.calls.push({ path, name: q.get('name') }); return json(T.look || { ok: false, reason: 'not_found', text: '[PROJECT FILES — not read]' }); }
      if (path === '/transcribe' && T.transcribeStub) { T.calls.push({ path, stubbed: true }); return json(T.transcribeStub); }
      const r = await realFetch(url, opt);
      if (path === '/stats' && T.talk) { const d = await r.clone().json(); d.talk = T.talk; return json(d); }
      return r;
    };
    navigator.mediaDevices.getUserMedia = async () => {
      T.gum++;
      if (T.gumDelay) await new Promise(r => setTimeout(r, T.gumDelay));
      if (!T.ac) { T.ac = new AudioContext(); T.dest = T.ac.createMediaStreamDestination(); const o = T.ac.createConstantSource(); o.offset.value = 0; o.connect(T.dest); o.start(); }
      if (T.ac.state === 'suspended') await T.ac.resume().catch(() => {});
      return T.dest.stream.clone();
    };
  });
  return 'init script added';
}
