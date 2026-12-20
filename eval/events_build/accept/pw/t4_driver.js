// Installs the test driver in the page (after t_setup.js and a navigation) and makes the stock-voice clips.
// __d.run(cond, stopAt) reads the lines the panel shows into the fake microphone under a made-up condition:
//   gain        level of the voice (the stock clip is about 0.19 RMS; 0.26 gives about 0.05 in the cutter's units)
//   softName    the name is said this much quieter than the rest, followed by namePause seconds of quiet
//   pause       seconds of quiet in the middle of every line of six words or more
//   noise       fan noise in the room (RMS); leak: how much of Luke's own voice comes back; voice: spoken replies on
async (page) => {
  return await page.evaluate(async () => { const T = __t, W = ms => new Promise(r => setTimeout(r, ms)); const D = window.__d = { st: 'idle' };
    D.prep = async () => { const d = await (await T.realFetch('/voice_check')).json(); D.lines = d.lines;
      for (const l of d.lines) { if (l.kind === 'room') continue; const t = l.text, id = l.id; await T.clip(id, t);
        const m = t.match(/^Luke, (.*)$/); if (m) { await T.clip(id + 'n', 'Luke.'); await T.clip(id + 'r', m[1][0].toUpperCase() + m[1].slice(1)); }
        const body = m ? m[1] : t, w = body.split(' '); const cut = body.includes(', ') ? body.indexOf(', ') + 1 : w.slice(0, Math.ceil(w.length / 2)).join(' ').length;
        if (w.length >= 6) { await T.clip(id + 'a', (m ? 'Luke, ' : '') + body.slice(0, cut)); await T.clip(id + 'b', body.slice(cut).trim()); } }
      await T.clip('wake', 'Luke, what time is it?'); await T.clip('hold', 'What time is it in Tokyo?');
      D.lvl = T.rms('l01'); return { n: d.lines.length, lvl: D.lvl, clips: Object.keys(T.clips).length }; };
    D.build = (l, c) => { const id = l.id, g = c.gain; let parts;
      if (c.softName && /^Luke,/.test(l.text)) {      // the first 0.36 s of the sentence (the name) turned down, then a pause. (A separate "Luke." clip is not heard as the name by any engine.)
        const b = T.clips[id].getChannelData(0), sr = T.ac.sampleRate; let on = 0; while (on < b.length && Math.abs(b[on]) < 0.02) on++;
        const k = on + Math.round(0.36 * sr), gap = Math.round(c.namePause * sr), out = T.ac.createBuffer(1, b.length + gap, sr), d = out.getChannelData(0);
        for (let i = 0; i < k; i++) d[i] = b[i] * g * c.softName; for (let i = k; i < b.length; i++) d[i + gap] = b[i] * g;
        T.clips['x' + id] = out; return 'x' + id; }
      if (c.pause && T.clips[id + 'a']) parts = [[id + 'a', g], c.pause, [id + 'b', g]];
      else parts = [[id, g]];
      T.make('x' + id, parts); return 'x' + id; };
    D.run = async (c, stopAt) => { D.st = 'running'; D.c = c; D.ev = []; D.asks = 0; D.res = null; D.t0 = T.now(); D.during = { transcribes: 0, holdTried: null };
      T.setNoise(c.noise || 0); T.leak = c.leak || 0; if (c.voice) S.voiceOn = true;
      tuneOpen(); await W(700); D.intro = { hint: $('tuneHint').textContent, line: $('tuneLine').textContent, note: $('tuneNote').textContent, row: $('tuneRow').innerText };
      $('tuneGo').click(); let last = -1, cued = false;
      for (let k = 0; k < 6000; k++) { await W(50);
        if (!tune.open) { D.st = 'closed'; return; }
        if (!tune.on) { if ($('tuneList').classList.contains('show')) { D.st = 'result'; break; } if (/could not/i.test($('tuneHint').textContent)) { D.st = 'failed'; D.fail = $('tuneLine').textContent; return; } continue; }
        const l = tune.lines[tune.i]; if (!l) continue;
        if (tune.phase === 'ask') { D.asks++; D.ev.push({ ask: l.id }); if (c.onAsk) { D.st = 'asked'; return; } $('tuneAgain').click(); last = -1; continue; }
        if (l.kind === 'echo') { if (tune.marks && tune.marks.cue && !cued) { cued = true; await W(c.react || 500); T.play(D.build(l, { gain: c.overGain || c.gain })); } continue; }
        if (tune.phase === 'wait' && tune.i !== last && tune.n > TUNE.settle) { last = tune.i;
          if (stopAt != null && tune.i >= stopAt) { D.st = 'stopping'; return; }
          if (c.silentAt === tune.i) continue;
          await W(c.react || 300); D.ev.push({ i: tune.i, id: l.id, at: T.now() }); T.play(D.build(l, c)); } }
      D.t1 = T.now(); T.setNoise(0); T.leak = 0;
      D.res = { hint: $('tuneHint').textContent, items: [...document.querySelectorAll('.tuneitem')].map(e => ({ change: e.classList.contains('change'), say: e.children[1].firstChild.textContent, ev: e.querySelector('small').textContent })), row: $('tuneRow').innerText, rec: tune.rec, note: $('tuneNote').textContent }; };
    D.wait = async (secs) => { for (let k = 0; k < secs; k++) { if (D.st !== 'running') break; await W(1000); } return { st: D.st, i: tune.i, phase: tune.phase, hint: $('tuneHint').textContent, asks: D.asks, played: D.ev.length, res: D.res, fail: D.fail }; };
    return await D.prep(); });
}
