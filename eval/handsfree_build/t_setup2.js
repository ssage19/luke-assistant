// Hands-free build: Playwright init script (pasted inline into browser_run_code_unsafe before the first navigation).
// POST /sleep is never real. POST /model is real only for "claude". POST /session_start and /session_send are REAL
// only for the scratch folder D:\LUKE\eval\handsfree_build\scratch\... (the folder in the body, or a channel whose
// folder is there); for anything else they are answered by a stub and recorded. Spoken replies and the mic are off.
// __t.fake = {start: {...}, started: {...}} makes /session_start and /session_started answer from the test instead
// (for the timeout and failure wording), still without touching any real folder.
async (page) => {
  await page.addInitScript(() => {
    try {
      const s = JSON.parse(localStorage.getItem('luke.settings') || '{}'); s.voiceOn = false; s.micOn = false;
      localStorage.setItem('luke.settings', JSON.stringify(s));
      localStorage.setItem('luke.askOffer', '1'); sessionStorage.removeItem('luke.opening');
    } catch (e) {}
    const T = window.__t = { calls: [], fake: null, board: null, channels: null };
    const SCRATCH = 'd:\\luke\\eval\\handsfree_build\\scratch\\';
    const inScratch = f => String(f || '').toLowerCase().replace(/\//g, '\\').startsWith(SCRATCH);
    const realFetch = window.fetch.bind(window);
    const json = o => new Response(JSON.stringify(o), { status: 200, headers: { 'Content-Type': 'application/json' } });
    window.fetch = async (url, opt) => {
      const u = String(url), m = ((opt && opt.method) || 'GET').toUpperCase(), full = u.replace(/^https?:\/\/[^/]+/, ''), path = full.split('?')[0];
      let body = {}; try { body = opt && typeof opt.body === 'string' ? JSON.parse(opt.body) : {}; } catch (e) {}
      if (m === 'POST' && path === '/sleep') { T.calls.push({ path, stubbed: true }); return json({ ok: true, stub: true }); }
      if (m === 'POST' && path === '/model') { const mode = body.mode; T.calls.push({ path, mode, blocked: mode !== 'claude' }); if (mode !== 'claude') return json({ ok: false, stub: true }); }
      if (m === 'POST' && path === '/session_start') {
        if (T.fake && T.fake.start) { T.calls.push({ path, fake: true, body, at: Date.now() }); return json(typeof T.fake.start === 'function' ? T.fake.start(body) : T.fake.start); }
        if (!inScratch(body.folder)) { T.calls.push({ path, stubbed: true, body, at: Date.now() }); return json({ ok: true, stub: true, mode: 'resume', tag: 'stub', name: String(body.folder).split(/[\\/]/).pop(), folder: body.folder, session: '' }); }
        T.calls.push({ path, real: true, body, at: Date.now() });
        const r = await realFetch(url, opt), d = await r.clone().json(); T.calls.push({ path, answer: d, at: Date.now() }); return r;
      }
      if (path === '/session_started' && ((T.fake && T.fake.started) || /tag=stub\b/.test(full))) return json((T.fake && T.fake.started) || { known: true, linked: null, exited: null, waiting: false, age_s: 1 });
      if (m === 'POST' && path === '/session_send') {
        let ok = false;
        try { const live = (await (await realFetch('/channels')).json()).channels || []; const c = live.find(x => x.id === body.to); ok = !!c && inScratch(c.cwd + '\\'); } catch (e) {}
        if (!ok) { T.calls.push({ path, stubbed: true, body, at: Date.now() }); return json({ ok: true, stub: true, name: 'stub' }); }
        T.calls.push({ path, real: true, body, at: Date.now() });
        const r = await realFetch(url, opt), d = await r.clone().json(); T.calls.push({ path, answer: d, at: Date.now() }); return r;
      }
      if (m === 'POST' && path === '/v1/chat/completions') T.calls.push({ path, at: Date.now() });
      if (path === '/board' && T.board) return json(T.board);
      if (path === '/channels' && T.channels) return json({ channels: T.channels });
      return realFetch(url, opt);
    };
  });
  await page.setViewportSize({ width: 1500, height: 900 });
  return 'init script added';
}
