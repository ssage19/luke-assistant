// Playwright set-up for the "every open question" browser check: run with browser_run_code_unsafe before navigating.
// Nothing here is part of Luke. Spoken replies, the microphone and the greeting are off in the test profile. No session
// is opened, no message is sent to one, he is never put to sleep, the mode is never switched and no model is called:
// those POSTs are answered here. The board and the channel list are stand-ins, so no real project is involved and no
// summary is paid for.
async (page) => {
  await page.addInitScript(() => {
    try {
      const s = JSON.parse(localStorage.getItem('luke.settings') || '{}'); s.voiceOn = false; s.micOn = false; s.watch = true;
      localStorage.setItem('luke.settings', JSON.stringify(s)); sessionStorage.setItem('luke.quiet', '1');
      if (!sessionStorage.getItem('t.keep')) { ['luke.needsSeen', 'luke.needsAsked', 'luke.needsV', 'luke.history'].forEach(k => localStorage.removeItem(k)); }
      const seed = sessionStorage.getItem('t.seed'); if (seed) { const o = JSON.parse(seed); Object.keys(o).forEach(k => localStorage.setItem(k, o[k])); sessionStorage.removeItem('t.seed'); }
    } catch (e) {}
    let first = { projects: [] };
    try { const b = sessionStorage.getItem('t.board'); if (b) first = JSON.parse(b); } catch (e) {}
    const T = window.__t = { calls: [], board: first, channels: [], reply: '(test reply)', boards: 0 };
    const realFetch = window.fetch.bind(window);
    const json = o => new Response(JSON.stringify(o), { status: 200, headers: { 'Content-Type': 'application/json' } });
    window.fetch = async (url, opt) => {
      const u = String(url), m = ((opt && opt.method) || 'GET').toUpperCase(), full = u.replace(/^https?:\/\/[^/]+/, ''), path = full.split('?')[0];
      if (m === 'POST' && ['/session_start', '/session_send', '/sleep', '/model'].includes(path)) {
        T.calls.push({ path, stubbed: true, body: opt.body });
        return json({ ok: false, stub: true, message: 'stubbed in test' });
      }
      if (m === 'POST' && path === '/v1/chat/completions') {
        const body = String(opt.body || '');
        T.calls.push({ path, stubbed: true, asking: (JSON.parse(body).messages.map(x => x.content).join('\n').match(/What it is asking the user[^\n]*/g) || []) });
        return new Response('data: ' + JSON.stringify({ choices: [{ delta: { content: T.reply } }] }) + '\n\ndata: [DONE]\n\n', { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
      }
      if (path === '/board') { T.boards++; return json(T.board); }
      if (path === '/needs_you') return json({ needs_you: [] });
      if (path === '/channels') return json({ channels: T.channels });
      if (path === '/tts' || path === '/speak') { T.calls.push({ path, tts: true }); }
      return realFetch(url, opt);
    };
    navigator.mediaDevices.getUserMedia = async () => { throw new Error('no microphone in the test'); };
  });
  await page.setViewportSize({ width: 1500, height: 950 });
  return 'init script added';
}
