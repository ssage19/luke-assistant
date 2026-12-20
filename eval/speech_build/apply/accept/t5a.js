async (page) => {
  const R = {};
  // A. soft "Luke" through the page's own capture, idle, spoken replies off
  R.soft = await page.evaluate(async () => { const A = window.__acc, T = window.__t; await A.quiet(); setVoiceOn(false); T.chatText = 'Noted.';
    const cmds = ['Luke, what needs me?', 'Luke, how full is the disk?', 'Luke, tell me a joke.', 'Luke, where does Yarrow Panel stand?', 'Luke, say that again.', 'Luke, is anything waiting on me?', 'Luke, what did I ask you to remember?', 'Luke, how hot is the graphics card?'];
    const voices = ['en_US-ryan-high', 'en_US-joe-medium', 'en_US-norman-medium', 'en_GB-alan-medium', 'kokoro-lewis (British)', 'kokoro-michael (American)'];
    const out = [];
    for (const [i, cmd] of cmds.entries()) { const v = voices[i % voices.length]; await T.clip('sf', cmd, v);
      const b = T.clips.sf, d = b.getChannelData(0), sr = b.sampleRate, win = Math.round(sr * 0.02); const env = [];
      for (let k = 0; k + win < d.length; k += win) { let s = 0; for (let j = 0; j < win; j++) s += d[k + j] * d[k + j]; env.push(Math.sqrt(s / win)); }
      let on = env.findIndex(e => e > 0.01), cut = on + 18, mx = 0; for (let k = on; k < Math.min(env.length, on + 30); k++) { mx = Math.max(mx, env[k]); if (k > on + 8 && env[k] < 0.25 * mx) { cut = k; break; } }
      let rms = 0; for (let j = 0; j < d.length; j++) rms += d[j] * d[j]; rms = Math.sqrt(rms / d.length);
      for (let j = 0; j < cut * win; j++) d[j] *= 0.25;      // the name 12 dB down
      await A.quiet(); const c0 = T.calls.length, m0 = A.msgs().length; await T.play('sf', 0.03 / rms * 0.8); await new Promise(r => setTimeout(r, 2300));
      const cs = T.calls.slice(c0); out.push({ voice: v, said: cmd, nameEnds_s: +(cut * 0.02).toFixed(2), heard: cs.filter(c => c.path === '/transcribe').map(c => c.reply && c.reply.text).join(' | '), line: $('heard').textContent, turn: cs.filter(c => c.path === '/chat').length, shown: A.msgs().slice(m0).map(x => x.slice(0, 70))[0] || '' }); }
    return out; });
  // B. hold-to-talk with the real key
  await page.evaluate(async () => { const A = window.__acc, T = window.__t; await A.quiet(); await T.clip('hold', 'What is on my list for today?', 'en_US-norman-medium'); window.__c0 = T.calls.length; window.__m0 = A.msgs().length; });
  await page.mouse.click(700, 300);
  await page.keyboard.down('ControlRight'); await page.waitForTimeout(350);
  R.holdDuring = await page.evaluate(async () => { const T = window.__t; const st = { holdOn: hold.on, line: $('heard').textContent, plate: $('statetext').textContent }; await T.play('hold', 0.4); return st; });
  await page.waitForTimeout(150); await page.keyboard.up('ControlRight'); await page.waitForTimeout(2600);
  R.holdAfter = await page.evaluate(() => { const A = window.__acc, T = window.__t, cs = T.calls.slice(window.__c0); return { heard: cs.filter(c => c.path === '/transcribe').map(c => c.reply && c.reply.text), turn: cs.filter(c => c.path === '/chat').length, shown: A.msgs().slice(window.__m0).map(x => x.slice(0, 80)), holdOn: hold.on }; });
  // E. correct the misheard line (FIX on the spoken turn)
  R.fix = await page.evaluate(async () => { const A = window.__acc, T = window.__t; const c0 = T.calls.length, m0 = A.msgs().length;
    const btn = [...document.querySelectorAll('#log .fix')].pop(); if (!btn) return { error: 'no fix control on the spoken line' };
    btn.click(); await new Promise(r => setTimeout(r, 200)); const ta = document.querySelector('#log .fixin'); if (!ta) return { error: 'no field opened' };
    const was = ta.value; ta.value = 'What is on my desk for today?'; ta.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); await new Promise(r => setTimeout(r, 1800));
    const cs = T.calls.slice(c0); return { fieldHeld: was, vocabPost: cs.filter(c => c.path === '/vocab').map(c => c.body), blocked: cs.filter(c => c.path === '/vocab').every(c => c.blocked), turn: cs.filter(c => c.path === '/chat').map(c => (c.last || '').slice(-60)), lastLines: A.msgs().slice(-2).map(x => x.slice(0, 80)) }; });
  // C. "Goes to sleep." without his name, idle
  R.sleep = await page.evaluate(async () => { const A = window.__acc, T = window.__t; const out = [];
    for (const [phrase, v] of [['Goes to sleep.', 'en_US-ryan-high'], ['Goes to sleep.', 'en_GB-alan-medium'], ['Good night.', 'en_US-joe-medium']]) { await T.clip('gs', phrase, v); await A.quiet(); const c0 = T.calls.length; await T.play('gs', 0.4); await new Promise(r => setTimeout(r, 3200));
      const cs = T.calls.slice(c0); out.push({ phrase, voice: v, heard: cs.filter(c => c.path === '/transcribe').map(c => c.reply && c.reply.text), sleepStub: cs.filter(c => c.path === '/sleep' && c.stubbed).length, asleep: asleepPage, overlay: $('asleep').classList.contains('show'), hint: $('sleepHint').textContent, line: $('heard').textContent, chat: cs.filter(c => c.path === '/chat').length });
      if (asleepPage) { wakePage(true); await new Promise(r => setTimeout(r, 1000)); } }
    return out; });
  return R;
}
