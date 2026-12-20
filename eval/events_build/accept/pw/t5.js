// Acceptance 5: regression. Canned replies except the last step; /sleep, /session_send, /session_start stubbed.
async (page) => {
  const R = {};
  // a. typed turn
  R.typed = await page.evaluate(async () => { const T = __t, W = ms => new Promise(r => setTimeout(r, ms)); tuneClose(); openDrawer(false); setVoiceOn(false); setMicOn(false); T.board = null; T.events = null;
    await T.until(() => !busy && !speaking && !ttsBusy, 6000); await W(800); T.chatText = 'It is a quarter past nine.';
    const c0 = T.calls.length, m0 = T.msgs().length; const box = document.getElementById('in'); box.value = 'What time is it?'; box.dispatchEvent(new Event('input', { bubbles: true }));
    box.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', bubbles: true, cancelable: true })); await W(2500);
    const cs = T.calls.slice(c0); return { chats: cs.filter(c => c.path === '/chat').length, last: (cs.find(c => c.path === '/chat') || {}).last, lines: T.msgs().slice(m0).map(x => x.slice(0, 80)), boxEmptied: box.value === '' }; });
  // b. "Luke, what time is it" said over a long spoken reply
  R.interrupt = await page.evaluate(async () => { const T = __t, W = ms => new Promise(r => setTimeout(r, ms)); setVoiceOn(true); setMicOn(true); await W(2500);
    await T.until(() => !busy && !speaking && !ttsBusy, 8000); T.chatText = ''; const m0 = T.msgs().length;
    send('Tell me how the evening went.', undefined, false);
    const started = await T.until(() => speaking && audioEl && !audioEl.paused && audioEl.currentTime > 0.05, 12000); await W(2600);
    const c0 = T.calls.length, p0 = T.plays.length, sayingBefore = nowSaying.text; T.chatText = 'It is a quarter past nine.';
    const t0 = T.now(); await T.play('wake', 0.4); await W(6000);
    const cs = T.calls.slice(c0);
    return { startedSpeaking: started, wasSaying: (sayingBefore || '').slice(0, 60), heard: cs.filter(c => c.path === '/transcribe').map(c => c.reply), chats: cs.filter(c => c.path === '/chat').map(c => c.last.slice(-40)), cancels: cs.filter(c => c.path === '/speak_cancel').length,
      spokenAfter: cs.filter(c => c.path === '/speak' && c.status === 200).map(c => (c.spoken || '').slice(0, 50)), oldResumed: T.plays.slice(p0).filter(p => p.resumed).length, lines: T.msgs().slice(m0).map(x => x.slice(0, 90)), heardLine: document.getElementById('heard').textContent }; });
  // c. hold-to-talk with the real key
  await page.evaluate(async () => { const T = __t; await T.until(() => !busy && !speaking && !ttsBusy, 10000); setVoiceOn(false); await new Promise(r => setTimeout(r, 1500)); window.__c0 = T.calls.length; window.__m0 = T.msgs().length; });
  await page.mouse.click(600, 400);
  await page.keyboard.down('ControlRight'); await page.waitForTimeout(400);
  const hd = await page.evaluate(async () => { const o = { holdOn: hold.on, plate: document.getElementById('statetext').textContent }; await __t.play('hold', 0.4); return o; });
  await page.waitForTimeout(200); await page.keyboard.up('ControlRight'); await page.waitForTimeout(4000);
  R.hold = await page.evaluate((hd) => { const T = __t, cs = T.calls.slice(window.__c0); return { during: hd, heard: cs.filter(c => c.path === '/transcribe').map(c => c.reply), chats: cs.filter(c => c.path === '/chat').length, lines: T.msgs().slice(window.__m0).map(x => x.slice(0, 80)), holdOn: hold.on }; }, hd);
  // d. "goes to sleep." heard while idle
  R.sleep = await page.evaluate(async () => { const T = __t, W = ms => new Promise(r => setTimeout(r, ms)); await T.until(() => !busy && !speaking && !ttsBusy, 8000); await W(1000);
    const c0 = T.calls.length; handleHeard('goes to sleep.'); await W(2500); const cs = T.calls.slice(c0);
    const o = { sleepPosts: cs.filter(c => c.path === '/sleep').map(c => c.stubbed ? 'stubbed' : 'REAL'), chats: cs.filter(c => c.path === '/chat').length, asleepPage, plate: document.getElementById('statetext').textContent };
    wakePage(true); await W(2500); o.awakeAgain = !asleepPage; o.plateAfter = document.getElementById('statetext').textContent; setMicOn(false); return o; });
  // e, f. a board with several questions; said once
  R.questions = await page.evaluate(async () => { const T = __t, W = ms => new Promise(r => setTimeout(r, ms)); await T.until(() => !busy && !speaking && !ttsBusy, 8000); await W(5200);
    const qs = ['Should it keep the old layer names?', 'Which of the two fonts goes on the title page?', 'May it delete the three unused test files?'];
    const p = () => T.proj('Lapwing', { state: 'needs_you', age_s: 30, ask_id: 'lap-1', question: qs[0], questions: qs, running: false });
    const m0 = T.msgs().length, show = async (w) => { T.setBoard([p(), T.proj('Kestrel', { state: 'running' })]); await refreshBoard(); await W(w); };
    await show(3000); const row = [...document.querySelectorAll('#sessList > *')].find(e => /Lapwing/.test(e.innerText));
    const o = { rowQuestions: [...row.querySelectorAll('.pq li, .pq .qi, .pq > *')].map(e => e.textContent.trim()).filter(Boolean), multi: row.querySelector('.pq').className, actions: [...row.querySelectorAll('.pacts .pbtn')].map(b => b.textContent), said1: T.msgs().slice(m0).map(x => x.slice(0, 140)) };
    for (let i = 0; i < 5; i++) await show(700);
    o.saidAfterSixLooks = T.msgs().slice(m0).filter(x => /Lapwing/.test(x)).length; o.pendingAnswer = !!pendingAnswer;
    // the same report worded differently by the summary (same ask_id): still once
    qs[0] = 'Keep the old layer names?'; await show(1500); o.saidAfterReword = T.msgs().slice(m0).filter(x => /Lapwing/.test(x)).length;
    o.sessionSends = T.calls.filter(c => c.path === '/session_send').length; if (pendingAnswer) dropAnswer(true); return o; });
  await page.screenshot({ path: '.playwright-mcp/accept/a5-questions.png' });
  return R;
}
