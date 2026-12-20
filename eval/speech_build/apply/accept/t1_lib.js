async (page) => {
  return await page.evaluate(() => {
    const T = window.__t, sleepMs = ms => new Promise(r => setTimeout(r, ms));
    const A = window.__acc = { results: [] };
    A.until = async (fn, ms) => { const t = Date.now(); while (Date.now() - t < ms) { if (fn()) return true; await sleepMs(50); } return false; };
    A.quiet = async () => { stop(); pendingSend = null; pendingStart = null; pendingAccess = null; if (pendingAnswer) dropAnswer(true); followUntil = 0; armed = false; lastTurn = null; dropCarryOn();
      await A.until(() => !busy && !speaking && !ttsBusy && !(vad && vad.utt) && !sttPending, 6000); await sleepMs(900); updateMic(); };
    A.msgs = () => [...document.querySelectorAll('#log > *')].map(e => e.innerText.replace(/\s+/g, ' ').trim()).filter(Boolean);
    // start: 'long' = a typed turn with the canned long reply; 'confirm' = he asks "… Send it?" about a long message
    A.run = async (name, start, clip, opt) => { opt = opt || {};
      await A.quiet();
      if (asleepPage) return { name, error: 'page is asleep' };
      T.chatText = ''; T.briefing = { hours: 16, items: [] };
      if (start === 'long') send('Tell me how the evening went.', undefined, false);
      else if (start === 'confirm') offerSend('tell Test Project the plan', { id: 't1', name: 'Test Project', cwd: 'D:\Test Project' },
        'Please run the whole test suite again from the top, then rebuild the documentation, check the links on every page, and tell me which of the three warnings from yesterday are still there', '', false);
      const mark0 = T.now();
      const ok = await A.until(() => speaking && audioEl && !audioEl.paused && audioEl.currentTime > 0.05, 9000);
      await sleepMs(opt.after || 2600);
      T.chatText = 'It is a quarter past nine in the morning in Tokyo, sir.';
      const m0 = A.msgs().length, c0 = T.calls.length, p0 = T.plays.length, tClip = T.now(), sayingBefore = nowSaying.text, replyBefore = (echoText || '').length;
      const st0 = { speaking, paused: audioEl && audioEl.paused, pendingSend: !!pendingSend };
      const said = []; const sam = setInterval(() => { if (speaking && audioEl && !audioEl.paused && nowSaying.text && (!said.length || said[said.length - 1].text !== nowSaying.text)) said.push({ at: T.now() - tClip, text: nowSaying.text }); }, 60);
      await T.play(clip, opt.gain);
      const clipEnd = T.now();
      await sleepMs(opt.wait || 3800);
      clearInterval(sam);
      const calls = T.calls.slice(c0).map(c => ({ path: c.path, at: c.at - tClip, stubbed: c.stubbed, body: c.path === '/speak' ? undefined : (c.body || c.last || '').slice(0, 160), reply: c.reply && c.reply.text, status: c.status, spoken: c.spoken }));
      const plays = T.plays.slice(p0).map(p => ({ at: p.at - tClip, resumed: p.resumed }));
      const r = { name, start, clip, startedSpeaking: ok, before: st0, sayingBefore,
        heardLine: $('heard').textContent, transcripts: calls.filter(c => c.path === '/transcribe').map(c => c.reply),
        newLines: A.msgs().slice(m0), sessionSend: calls.filter(c => c.path === '/session_send'), sleep: calls.filter(c => c.path === '/sleep').length, chat: calls.filter(c => c.path === '/chat').map(c => c.body),
        briefing: T.calls.slice(c0).some(c => c.path === '/briefing'), cancel: calls.filter(c => c.path === '/speak_cancel').length,
        resumedOld: plays.filter(p => p.resumed).length, saidAloudAfterClipStart: said, speak204: calls.filter(c => c.path === '/speak' && c.status === 204).length,
        after: { speaking, paused: audioEl && audioEl.paused, saying: nowSaying.text, pendingSend: !!pendingSend, asleepPage, carryOn: !!$('carryOn'), busy }, clipMs: clipEnd - tClip };
      A.results.push(r); return r; };
    return 'lib ready; modelUp=' + modelUp + ' state=' + $('statetext').textContent;
  });
}
