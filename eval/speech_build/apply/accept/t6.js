async (page) => {
  const R = await page.evaluate(async () => { const A = window.__acc, T = window.__t, out = {}, sl = ms => new Promise(r => setTimeout(r, ms));
    // briefing over him, six voices
    out.brief = [];
    for (const v of ['en_US-ryan-high', 'en_US-joe-medium', 'en_US-norman-medium', 'en_GB-alan-medium', 'kokoro-lewis (British)', 'kokoro-michael (American)']) { await T.clip('c', 'Luke, brief me.', v);
      const r = await A.run('BRIEF ' + v, 'long', 'c', { wait: 3000 }); out.brief.push({ voice: v, heard: r.transcripts.join(' | '), briefing: r.newLines.some(x => /Nothing has moved/.test(x)), modelTurns: r.chat.length, oldResumed: r.resumedOld }); }
    // idle "Luke, go to sleep" from the voice whose name is written "Wook"/"Wuk"
    out.sleepIdle = [];
    for (let i = 0; i < 3; i++) { await T.clip('c', 'Luke, go to sleep.', 'en_US-ryan-high'); await A.quiet(); const c0 = T.calls.length; await T.play('c', 0.4); await sl(3000); const cs = T.calls.slice(c0);
      out.sleepIdle.push({ heard: cs.filter(c => c.path === '/transcribe').map(c => c.reply && c.reply.text).join(' | '), sleepStub: cs.filter(c => c.path === '/sleep').length, asleep: asleepPage }); if (asleepPage) { wakePage(true); await sl(1000); } }
    // time from a typed turn to his first sound, and from an interruption to the next reply's first sound, for two voices
    out.timing = [];
    for (const voice of ['en_GB-alan-medium', 'kokoro-george (British)']) { S.voice = voice; saveSettings(); warmVoice(); await sl(voice.startsWith('kokoro') ? 6000 : 1500);
      for (let i = 0; i < 3; i++) { await A.quiet(); T.chatText = ''; const p0 = T.plays.length, t0 = T.now(); send('Tell me how the evening went.', undefined, false);
        await A.until(() => T.plays.slice(p0).some(p => p.playing), 15000); const first = T.plays.slice(p0).find(p => p.playing);
        // sentence pauses as played: end of one piece to the start of the next
        await A.until(() => T.plays.slice(p0).filter(p => p.ended).length >= 2 && T.plays.slice(p0).filter(p => p.playing).length >= 3, 30000);
        const ps = T.plays.slice(p0).filter(p => !p.resumed); const gaps = []; for (let k = 0; k + 1 < ps.length && ps[k].ended && ps[k + 1].playing; k++) gaps.push(ps[k + 1].playing - ps[k].ended);
        // interrupt with a named question; the next reply's first sound
        await T.clip('c', 'Luke, what time is it in Tokyo?', 'en_US-norman-medium'); T.chatText = 'It is a quarter past nine in the morning in Tokyo, sir.';
        const p1 = T.plays.length, c1 = T.calls.length; await T.play('c'); const tEnd = T.now();
        await A.until(() => T.plays.slice(p1).some(p => p.playing && !p.resumed && nowSaying.text.startsWith('It is')), 15000); const nx = T.plays.slice(p1).find(p => p.playing && !p.resumed);
        const cs = T.calls.slice(c1), tr = cs.find(c => c.path === '/transcribe'), ch = cs.find(c => c.path === '/chat'), sp = cs.find(c => c.path === '/speak' && /quarter/.test(c.spoken || ''));
        out.timing.push({ voice, typedToFirstSound_ms: first ? first.playing - t0 : null, gapsBetweenPieces_ms: gaps.slice(0, 3), afterInterrupt: { clipEndToFirstSound_ms: nx ? nx.playing - tEnd : null, transcribeSentAfterClipEnd_ms: tr ? tr.at - tEnd : null, transcribe_ms: tr && tr.ms, chatSentAfterClipEnd_ms: ch ? ch.at - tEnd : null, speakAskedAfterClipEnd_ms: sp ? sp.at - tEnd : null, speak_ms: sp && sp.ms, cancels: cs.filter(c => c.path === '/speak_cancel').length, dropped204: cs.filter(c => c.path === '/speak' && c.status === 204).length } }); } }
    S.voice = ''; saveSettings(); await A.quiet(); setVoiceOn(false); setMicOn(false);
    return out; });
  await page.screenshot({ path: 'D:\OspreyBayModels\.playwright-mcp\accept-after-interruptions.png' });
  return R;
}
