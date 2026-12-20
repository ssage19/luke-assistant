// Acceptance check set-up. Run with browser_run_code_unsafe BEFORE the first navigation to Luke's page.
// Network level (context.route): POST /session_start, /session_send, /sleep, /model and any speech request never reach
// the server. Page level (init script): spoken replies and the microphone are off, the greeting is skipped, the board,
// channel list and needs-you queue are stand-ins, and the model call is answered here unless __t.real is set.
async (page) => {
  const ctx = page.context();
  globalThis.__lukeBlocked = [];
  await ctx.unrouteAll().catch(() => {});
  await ctx.route(/127\.0\.0\.1:8750\/(session_start|session_send|sleep|model|tts|speak|say)(\?|$)/, async (route) => {
    const rq = route.request();
    if (rq.method() !== 'POST') return route.continue();
    globalThis.__lukeBlocked.push({ url: rq.url().replace(/^https?:\/\/[^/]+/, ''), body: (rq.postData() || '').slice(0, 400) });
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: false, stub: true, message: 'stubbed in test' }) });
  });
  await page.addInitScript(() => {
    try {
      const s = JSON.parse(localStorage.getItem('luke.settings') || '{}'); s.voiceOn = false; s.micOn = false;
      if (sessionStorage.getItem('t.watchoff')) s.watch = false; else s.watch = true;
      localStorage.setItem('luke.settings', JSON.stringify(s)); sessionStorage.setItem('luke.quiet', '1');
      if (!sessionStorage.getItem('t.keep')) { ['luke.needsSeen', 'luke.needsAsked', 'luke.needsV', 'luke.history'].forEach(k => localStorage.removeItem(k)); }
    } catch (e) {}
    let first = { projects: [] };
    try { const b = sessionStorage.getItem('t.board'); if (b) first = JSON.parse(b); } catch (e) {}
    const T = window.__t = { calls: [], board: first, channels: [], reply: '(test reply)', boards: 0, real: false, errors: [] };
    window.addEventListener('error', e => T.errors.push(String(e.message)));
    window.addEventListener('unhandledrejection', e => T.errors.push('rejection: ' + String(e.reason && e.reason.message || e.reason)));
    const realFetch = window.fetch.bind(window);
    const json = o => new Response(JSON.stringify(o), { status: 200, headers: { 'Content-Type': 'application/json' } });
    window.fetch = async (url, opt) => {
      const u = String(url), m = ((opt && opt.method) || 'GET').toUpperCase(), full = u.replace(/^https?:\/\/[^/]+/, ''), path = full.split('?')[0];
      if (m === 'POST' && ['/session_start', '/session_send', '/sleep', '/model'].includes(path)) {
        T.calls.push({ path, stubbed: true, body: String(opt.body || '').slice(0, 400) });
        return json({ ok: false, stub: true, message: 'stubbed in test' });
      }
      if (m === 'POST' && path === '/v1/chat/completions') {
        const body = String(opt.body || ''); let msgs = [];
        try { msgs = JSON.parse(body).messages || []; } catch (e) {}
        const all = msgs.map(x => typeof x.content === 'string' ? x.content : JSON.stringify(x.content)).join('\n');
        T.calls.push({ path, stubbed: !T.real, asking: (all.match(/What it is asking the user[^\n]*/g) || []), dos: (all.match(/\[\[do:[^\n]*/g) || []), chars: all.length });
        if (!T.real) return new Response('data: ' + JSON.stringify({ choices: [{ delta: { content: T.reply } }] }) + '\n\ndata: [DONE]\n\n', { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
      }
      if (path === '/board') { T.boards++; return json(T.board); }
      if (path === '/needs_you') return json({ needs_you: [] });
      if (path === '/channels') return json({ channels: T.channels });
      if (path === '/tts' || path === '/speak') { T.calls.push({ path, tts: true }); return new Response('', { status: 204 }); }
      return realFetch(url, opt);
    };
    try { navigator.mediaDevices.getUserMedia = async () => { throw new Error('no microphone in the test'); }; } catch (e) {}
  });
  await page.setViewportSize({ width: 1500, height: 950 });
  return 'routes and init script added';
}
