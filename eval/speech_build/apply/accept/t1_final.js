async (page) => {
  return await page.evaluate(async () => { const A = window.__acc, T = window.__t, out = [], sl = ms => new Promise(r => setTimeout(r, ms));
    const row = r => ({ test: r.name, heard: r.transcripts.join(' | '), line: r.heardLine, you: (r.newLines.find(x => /^YOU/.test(x)) || '').replace(/^YOU [\d:]+ [AP]M (FIX )?/, ''), luke: (r.newLines.find(x => /^LUKE/.test(x)) || '').replace(/^LUKE [\d:]+ [AP]M (COPY )?/, '').slice(0, 60),
      toSession: r.sessionSend.length, sleepCalls: r.sleep, modelTurns: r.chat.length, oldResumed: r.resumedOld, saidAfter: r.saidAloudAfterClipStart.slice(1).map(s => s.at - r.clipMs + ' ms after: ' + s.text.slice(0, 40)), pendingSend: r.after.pendingSend, asleep: r.after.asleepPage, carryOn: r.after.carryOn, speaking: r.after.speaking });
    const V = ['en_US-joe-medium', 'en_US-norman-medium', 'kokoro-michael (American)'];
    for (const v of V) { await T.clip('c', 'Luke, go to sleep.', v); out.push(row(await A.run('SLEEP ' + v, 'long', 'c', { wait: 4500 }))); if (asleepPage) { wakePage(true); await sl(1200); } }
    for (const v of V) { await T.clip('c', 'Luke, brief me.', v); out.push(row(await A.run('BRIEF ' + v, 'long', 'c', { wait: 3200 }))); }
    for (const v of V) { await T.clip('c', 'Luke, what time is it in Tokyo?', v); out.push(row(await A.run('TOKYO ' + v, 'long', 'c', { wait: 3500 }))); }
    for (const v of V) { await T.clip('c', 'Luke, send it.', v); out.push(row(await A.run('LUKE SEND IT ' + v, 'confirm', 'c', { after: 2500, wait: 3200 }))); }
    for (const v of V.slice(0, 2)) { await T.clip('c', 'Send it.', v); const r = row(await A.run('SEND IT (no name) ' + v, 'confirm', 'c', { after: 2500, wait: 1500 }));
      r.lineRightAfter = $('heard').textContent; const c0 = T.calls.length; await A.until(() => !speaking && !ttsBusy, 3000); await sl(500); await T.play('c'); await sl(3000);
      const cs = T.calls.slice(c0); r.thenInQuiet = { heard: cs.filter(c => c.path === '/transcribe').map(c => c.reply && c.reply.text).join(' | '), toSession: cs.filter(c => c.path === '/session_send').length, luke: A.msgs().slice(-1)[0].replace(/^LUKE [\d:]+ [AP]M (COPY )?/, '').slice(0, 40) }; out.push(r); }
    for (const n of ['thud', 'cough']) { const r = row(await A.run('NOISE ' + n, 'long', n, { wait: 2600 })); out.push(r); }
    out.push(row(await A.run('SOMEONE ELSE bins', 'long', 'other', { wait: 3800 })));
    out.push(row(await A.run('SOMEONE ELSE kettle', 'long', 'other2', { wait: 3800 })));
    await T.clip('c', 'Yes, send it.', 'en_US-joe-medium'); out.push(row(await A.run('SOMEONE ELSE "Yes, send it." over his question', 'confirm', 'c', { after: 2500, wait: 1500 }))); out[out.length - 1].lineRightAfter = $('heard').textContent;
    await T.clip('c', 'Sounds good to me.', 'en_US-norman-medium'); out.push(row(await A.run('SOMEONE ELSE "Sounds good to me." over his question', 'confirm', 'c', { after: 2500, wait: 3200 })));
    await T.clip('own1', 'The first thing to know is that the workshop bench is clear and every project is steady this evening.', 'en_GB-alan-medium', 0.909);
    const echo = async (lagMs, after) => { await A.quiet(); T.chatText = ''; send('Tell me how the evening went.', undefined, false);
      await A.until(() => speaking && audioEl && !audioEl.paused && audioEl.currentTime > 0.05, 9000); await sl(after);
      const c0 = T.calls.length, m0 = A.msgs().length, p0 = T.plays.length; const s = T.ac.createBufferSource(); s.buffer = T.clips.own1; s.connect(T.dest); s.start(0, Math.max(0, audioEl.currentTime - 0.75));
      let stopped = null; const w = setInterval(() => { if (audioEl.paused && stopped === null) { stopped = Date.now(); setTimeout(() => { try { s.stop(); } catch (e) {} }, lagMs); } }, 10);
      await sl(3500); clearInterval(w); try { s.stop(); } catch (e) {} const cs = T.calls.slice(c0);
      return { test: 'ECHO of his own voice, stops ' + lagMs + ' ms after he pauses', pausedHim: stopped !== null, heard: cs.filter(c => c.path === '/transcribe').map(c => c.reply && c.reply.text).join(' | '), modelTurns: cs.filter(c => c.path === '/chat').length, carriedOn: T.plays.slice(p0).filter(p => p.resumed).length > 0, speaking, line: $('heard').textContent }; };
    for (const [lag, after] of [[120, 1000], [120, 2200], [200, 1500], [200, 3000], [350, 1200], [350, 2600]]) out.push(await echo(lag, after));
    out.push(row(await A.run('RECORDING of his whole sentence (5.7 s, goes on after he pauses)', 'long', 'own1', { after: 1500, wait: 3000 })));
    await A.quiet(); return out; });
}
