async (page) => {
  const R = {};
  const said = () => page.evaluate(() => history.filter(h => h.role === 'assistant').map(h => h.content));
  const poll = async (n) => { for (let i = 0; i < n; i++) { await page.evaluate(() => refreshBoard()); await page.waitForTimeout(350); } };
  const Q4 = ['Should the death to the back release the sword, yes or no?', 'Should the plates be closed as a stated limit, or three pieces re-made?',
    'May it turn off the plugin’s analytics in the game’s config?', 'Should the laptop get the new engine and build tools?'];
  const proj = { name: 'Stand In Project', folder: 'D:\Stand In\Stand In Project', id: 'aaaa1111', state: 'needs_you', age_s: 120, purpose: 'Building the game and preparing a folder rename.',
    standing: 'Shield B is merged; it waits for decisions.', linked: true, chan_id: 'c1', chans: 1, running: false, summarised: true, pending: false, stale: false, turn: 't1', questions: Q4, question: Q4[0], ask_id: 'ACC1' };
  await page.evaluate(async () => { await window.__acc.quiet(); setVoiceOn(true); __t.channels = [{ id: 'c1', name: 'Stand In Project', cwd: 'D:\Stand In\Stand In Project' }]; window.__c0 = __t.calls.length; });
  const before = (await said()).length;
  await page.evaluate((p) => { __t.board = { projects: [p] }; }, proj);
  await poll(1); await page.waitForTimeout(5000);
  const s1 = await said(); R.announced = s1.slice(before);
  R.spokenAloud = await page.evaluate(() => __t.calls.slice(window.__c0).filter(c => c.path === '/speak' && c.status === 200).map(c => c.spoken));
  R.followOpen = await page.evaluate(() => ({ followWindow: Date.now() < followUntil, pendingAnswer: !!pendingAnswer, line: $('heard').textContent }));
  await poll(6); await page.waitForTimeout(500);
  R.afterSixMorePolls = (await said()).length - before;
  // the same report reworded by the summary: still once
  await page.evaluate((p) => { __t.board = { projects: [{ ...p, questions: ['May the death to the back let go of the sword?', p.questions[1], p.questions[2], p.questions[3]], question: 'May the death to the back let go of the sword?' }] }; }, proj);
  await poll(3); R.afterReworded = (await said()).length - before;
  R.row = await page.evaluate(() => { const el = boardRows.get('aaaa1111'); if (!el) return null; const pq = el.querySelector('.pq');
    return { tag: el.querySelector('.ptag').textContent, pqClass: pq.className, items: [...pq.querySelectorAll('.pqi')].map(d => d.textContent.trim().slice(0, 70)), pill: document.getElementById('sessCount').textContent }; });
  await page.evaluate(() => toggleRow && toggleRow('aaaa1111')); await page.waitForTimeout(300);
  await page.screenshot({ path: 'D:\OspreyBayModels\.playwright-mcp\accept-board-questions.png' });
  await page.evaluate(async () => { if (pendingAnswer) dropAnswer(true); __t.board = null; __t.channels = null; setVoiceOn(false); await window.__acc.quiet(); refreshBoard(); });
  // F. Settings: the new control
  await page.evaluate(() => $('gearBtn').click()); await page.waitForTimeout(400);
  R.settings = await page.evaluate(() => { const sel = $('s-endwait'), row = sel.closest('.row') || sel.parentElement; const lab = (row.querySelector('label') || row).innerText.split('\n')[0];
    const voices = [...$('s-voice').options].map(o => o.textContent);
    return { label: lab, options: [...sel.options].map(o => o.value + ' = ' + o.textContent), value: sel.value, visible: sel.getBoundingClientRect().height > 0, endBlocks: VAD.endBlocks, voices }; });
  await page.evaluate(() => { $('s-endwait').scrollIntoView({ block: 'center' }); }); await page.waitForTimeout(200);
  await page.selectOption('#s-endwait', 'patient');
  R.changed = await page.evaluate(() => ({ S: S.endWait, stored: JSON.parse(localStorage.getItem('luke.settings')).endWait, endBlocks: VAD.endBlocks }));
  await page.screenshot({ path: 'D:\OspreyBayModels\.playwright-mcp\accept-settings.png' });
  return R;
}
