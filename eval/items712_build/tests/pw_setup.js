// items712 test init script (from sessions_build). Only the 'luke-term-pop' BroadcastChannel is allowed. Real only for D:\LUKE\eval\sessions_build\scratch\...: /term/open, /term/answer,
// /term/send, /term/close, /session_start, /session_send. /board is stubbed with scratch rows only. /sleep, /memory,
// /access, /vocab, /wake_listen POST stubbed; /model only "claude". Speech and mic off. No BroadcastChannel.
async (page) => {
  await page.addInitScript(() => {
    try { const BC = window.BroadcastChannel; window.BroadcastChannel = function (name) { if (name !== 'luke-term-pop') return { postMessage() {}, close() {}, addEventListener() {}, onmessage: null }; return new BC(name); }; } catch (e) {}
    try { const s = JSON.parse(localStorage.getItem('luke.settings') || '{}'); s.voiceOn = false; s.micOn = false;
      localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('luke.askOffer', '1'); sessionStorage.removeItem('luke.opening'); } catch (e) {}
    const T = window.__t = { calls: [], reply: null, board: { projects: [] }, refused: [] };
    const SCRATCH = 'd:/luke/eval/items712_build/scratch/';
    const inScratch = f => String(f || '').toLowerCase().split(String.fromCharCode(92)).join('/').startsWith(SCRATCH);
    const realFetch = window.fetch.bind(window);
    const json = o => new Response(JSON.stringify(o), { status: 200, headers: { 'Content-Type': 'application/json' } });
    const sse = text => { const enc = new TextEncoder(); const parts = String(text).match(/[\s\S]{1,12}/g) || [];
      return new Response(new ReadableStream({ async start(c) { for (const p of parts) { c.enqueue(enc.encode('data: ' + JSON.stringify({ choices: [{ delta: { content: p } }] }) + '\n\n')); } c.enqueue(enc.encode('data: [DONE]\n\n')); c.close(); } }), { status: 200, headers: { 'Content-Type': 'text/event-stream' } }); };
    const hostedFolder = async id => { try { const k = (await (await realFetch('/term/key')).json()).key; const d = await (await realFetch('/term/state', { headers: { 'X-Luke-Key': k } })).json(); const r = (d.sessions || []).find(x => x.id === id); return r ? r.folder : ''; } catch (e) { return ''; } };
    window.fetch = async (url, opt) => {
      const u = String(url), m = ((opt && opt.method) || 'GET').toUpperCase(), full = u.replace(/^https?:\/\/[^/]+/, ''), path = full.split('?')[0];
      let body = {}; try { body = opt && typeof opt.body === 'string' ? JSON.parse(opt.body) : {}; } catch (e) {}
      const rec = o => T.calls.push({ path, at: Date.now(), ...o });
      if (m === 'POST' && ['/sleep', '/memory', '/access', '/vocab', '/wake_listen'].includes(path)) { rec({ stubbed: true, body }); return json({ ok: true, stub: true, notes: [], folders: [], removed: '' }); }
      if (path.startsWith('/voice_check')) return json({ ok: false, stub: true });
      if (m === 'POST' && path === '/model' && body.mode !== 'claude') { rec({ blocked: true }); return json({ ok: false, stub: true }); }
      if (m === 'POST' && (path === '/term/open' || path === '/session_start')) {
        if (!inScratch(body.folder)) { rec({ refused: true, body }); T.refused.push(body.folder); return json({ ok: false, message: 'test: not a scratch folder' }); }
        rec({ real: true, body }); const r = await realFetch(url, opt); rec({ answer: await r.clone().json() }); return r; }
      if (m === 'POST' && ['/term/answer', '/term/send', '/term/close'].includes(path)) {
        const f = await hostedFolder(body.id); if (!inScratch(f + '/')) { rec({ refused: true, body }); return json({ ok: false, error: 'test: not scratch' }); }
        rec({ real: true, body }); const r = await realFetch(url, opt); rec({ answer: await r.clone().json() }); return r; }
      if (m === 'POST' && path === '/session_send') {
        let ok = false; try { const live = (await (await realFetch('/channels')).json()).channels || []; const c = live.find(x => x.id === body.to); ok = !!c && inScratch(c.cwd + '/'); } catch (e) {}
        if (!ok) { rec({ stubbed: true, body }); return json({ ok: false, stub: true, message: 'stub' }); }
        rec({ real: true, body }); const r = await realFetch(url, opt); rec({ answer: await r.clone().json() }); return r; }
      if (m === 'POST' && path === '/term/preset') { if (!inScratch(body.folder + '/')) { rec({ refused: true, body }); return json({ ok: false, error: 'test: not scratch' }); } rec({ real: true, body }); }
      if (m === 'POST' && path === '/term/notify') { rec({ real: true, body }); }
      if (m === 'POST' && path === '/v1/chat/completions') { const msgs = body.messages || [], last = msgs[msgs.length - 1] || {}; rec({ chat: true, last: String(last.content || '').slice(-400) });
        if (T.reply != null) return sse(typeof T.reply === 'function' ? T.reply(String(last.content || '')) : T.reply); }
      if (path === '/board') return json(T.board);
      if (path === '/needs_you') return json({ needs_you: [] });
      return realFetch(url, opt);
    };
  });
  await page.setViewportSize({ width: 1600, height: 900 });
  return 'init script added';
}
