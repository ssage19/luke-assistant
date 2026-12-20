// Acceptance check (hands-free sessions): Playwright init script, added BEFORE the first navigation.
// POST /sleep is never real. POST /model is real only for "claude". POST /session_start and /session_send are REAL
// only for the one scratch folder D:\LUKE\eval\handsfree_build\scratch\Heron Yard (the folder in the body, or a
// channel whose folder is exactly that); for every other folder they are answered by a stub and recorded.
// Spoken replies and the microphone are off. The profile's own luke.* values are kept in luke.accept.orig once and
// put back by the test at the end. __t.fake / __t.board / __t.channels let a test answer from made-up data.
async (page) => {
  await page.addInitScript(() => {
    try {
      if (!localStorage.getItem('luke.accept.orig')) {
        const keep = {}; for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); if (/^luke\./.test(k)) keep[k] = localStorage.getItem(k); }
        localStorage.setItem('luke.accept.orig', JSON.stringify(keep));
      }
      const s = JSON.parse(localStorage.getItem('luke.settings') || '{}'); s.voiceOn = false; s.micOn = false;
      localStorage.setItem('luke.settings', JSON.stringify(s));
      localStorage.setItem('luke.askOffer', '1');
    } catch (e) {}
    const T = window.__t = { calls: [], fake: null, board: null, channels: null, lines: [], chat: null };
    const ONLY = 'd:\\luke\\eval\\handsfree_build\\scratch\\heron yard';
    const norm = f => String(f || '').toLowerCase().replace(/\//g, '\\').replace(/\\+$/, '');
    const mine = f => norm(f) === ONLY;
    const realFetch = window.fetch.bind(window);
    const json = o => new Response(JSON.stringify(o), { status: 200, headers: { 'Content-Type': 'application/json' } });
    window.fetch = async (url, opt) => {
      const u = String(url), m = ((opt && opt.method) || 'GET').toUpperCase(), full = u.replace(/^https?:\/\/[^/]+/, ''), path = full.split('?')[0];
      let body = {}; try { body = opt && typeof opt.body === 'string' ? JSON.parse(opt.body) : {}; } catch (e) {}
      if (m === 'POST' && path === '/sleep') { T.calls.push({ path, stubbed: true, at: Date.now() }); return json({ ok: true, stub: true }); }
      if (m === 'POST' && path === '/model') { const mode = body.mode; T.calls.push({ path, mode, blocked: mode !== 'claude' }); if (mode !== 'claude') return json({ ok: false, stub: true }); }
      if (m === 'POST' && path === '/session_start') {
        if (T.fake && T.fake.start) { T.calls.push({ path, fake: true, body, at: Date.now() }); return json(typeof T.fake.start === 'function' ? T.fake.start(body) : T.fake.start); }
        if (!mine(body.folder)) { T.calls.push({ path, stubbed: true, body, at: Date.now() }); return json({ ok: true, stub: true, mode: 'resume', tag: 'stub', name: String(body.folder).split(/[\\/]/).pop(), folder: body.folder, session: '' }); }
        T.calls.push({ path, real: true, body, at: Date.now() });
        const r = await realFetch(url, opt), d = await r.clone().json(); T.calls.push({ path, answer: d, at: Date.now() }); return r;
      }
      if (path === '/session_started' && ((T.fake && T.fake.started) || /tag=stub\b/.test(full))) return json((T.fake && T.fake.started) || { known: true, linked: null, exited: null, waiting: false, age_s: 1 });
      if (m === 'POST' && path === '/session_send') {
        let ok = false;
        try { const live = (await (await realFetch('/channels')).json()).channels || []; const c = live.find(x => x.id === body.to); ok = !!c && mine(c.cwd); } catch (e) {}
        if (!ok) { T.calls.push({ path, stubbed: true, body, at: Date.now() }); return json({ ok: true, stub: true, name: 'stub' }); }
        T.calls.push({ path, real: true, body, at: Date.now() });
        const r = await realFetch(url, opt), d = await r.clone().json(); T.calls.push({ path, answer: d, at: Date.now() }); return r;
      }
      if (m === 'POST' && path === '/v1/chat/completions') {
        T.calls.push({ path, at: Date.now() });
        if (T.chat) {            // a canned model reply (for the forged action line test): one SSE stream, the shape the page reads
          const text = typeof T.chat === 'function' ? T.chat(body) : T.chat;
          if (text != null) {
            const enc = new TextEncoder(), parts = String(text).match(/[\s\S]{1,24}/g) || [''];
            const stream = new ReadableStream({ start(c) { for (const p of parts) c.enqueue(enc.encode('data: ' + JSON.stringify({ choices: [{ delta: { content: p } }] }) + '\n\n')); c.enqueue(enc.encode('data: [DONE]\n\n')); c.close(); } });
            return new Response(stream, { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
          }
        }
      }
      if (path === '/board' && T.board) return json(typeof T.board === 'function' ? T.board() : T.board);
      if (path === '/channels' && T.channels) return json({ channels: T.channels });
      return realFetch(url, opt);
    };
    // every line that appears in the conversation, with the moment it appeared
    const watch = () => { const log = document.getElementById('log'); if (!log) return setTimeout(watch, 50);
      const seen = new WeakSet(), note = n => { if (seen.has(n)) return; seen.add(n); const rec = { at: Date.now(), text: '' }; T.lines.push(rec);
        const upd = () => { rec.text = n.innerText.replace(/\s+/g, ' ').trim(); }; upd(); new MutationObserver(upd).observe(n, { childList: true, subtree: true, characterData: true }); };
      new MutationObserver(ms => { for (const mu of ms) for (const n of mu.addedNodes) if (n.nodeType === 1 && n.classList && n.classList.contains('msg')) note(n); }).observe(log, { childList: true });
    };
    document.addEventListener('DOMContentLoaded', watch);
  });
  await page.setViewportSize({ width: 1500, height: 900 });
  return 'init script added';
}
