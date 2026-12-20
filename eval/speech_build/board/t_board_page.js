// Browser check of "every open question" (run after t_board_setup.js and a navigation to the page, once the page has settled).
// The board is a stand-in. Returns what was observed; nothing is asserted here, the numbers are read by the person running it.
async (page) => {
  const R = {};
  const said = () => page.evaluate(() => history.filter(h => h.role === 'assistant').map(h => h.content));
  const poll = async (n) => { for (let i = 0; i < n; i++) { await page.evaluate(() => refreshBoard()); await page.waitForTimeout(350); } };
  const setBoard = (b) => page.evaluate((b) => { __t.board = b; }, b);
  const row = (id) => page.evaluate((id) => { const el = boardRows.get(id); if (!el) return null; const pq = el.querySelector('.pq');
    return { cls: el.className, tag: el.querySelector('.ptag').textContent, pqClass: pq.className, items: [...pq.querySelectorAll('.pqi')].map(d => d.querySelector('.pqn').textContent + ' ' + d.querySelector('.pqt').textContent),
      text: pq.textContent, border: getComputedStyle(pq).borderLeftColor, h: Math.round(pq.getBoundingClientRect().height), pill: document.getElementById('sessCount').textContent,
      acts: [...el.querySelectorAll('.pbtn')].map(b => b.textContent) }; }, id);
  const later = () => page.evaluate(() => { if (pendingAnswer) dropAnswer(true); });
  const Q4 = ['Should the death to the back release the sword, yes or no?', 'Should the plates be closed as a stated limit, or three pieces re-made?',
    'May it turn off the plugin’s analytics in the game’s config?', 'Should the laptop get the new engine and build tools?'];
  const base = { name: 'Stone Under Harbor', folder: 'D:\\Stand In\\Stone Under Harbor', id: 'aaaa1111', state: 'needs_you', age_s: 120, purpose: 'Building the game and preparing a folder rename.',
    standing: 'Shield B is merged; it waits for decisions.', linked: true, chan_id: 'c1', chans: 1, running: false, summarised: true, pending: false, stale: false, turn: 't1' };
  const one = { name: 'Yarrow Panel', folder: 'D:\\Stand In\\Yarrow Panel', id: 'bbbb2222', state: 'needs_you', age_s: 5000, purpose: 'Checking the controller board.', standing: 'Four fixes wait for approval.',
    question: 'Does it have approval for the four fixes?', questions: ['Does it have approval for the four fixes?'], ask_id: 'E1', turn: 'e1', linked: false, chan_id: '', chans: 0, running: false, summarised: true, pending: false, stale: false };
  const P = (o) => ({ ...base, ...o, question: (o.questions || [])[0] || '' });
  await page.evaluate(() => { __t.channels = [{ id: 'c1', name: 'Stone Under Harbor', cwd: 'D:\\Stand In\\Stone Under Harbor' }]; });

  // 1. a project newly needs him, with four questions
  R.before = await said();
  await setBoard({ projects: [P({ questions: Q4, ask_id: 'A' })] });
  await poll(1); await page.waitForTimeout(600);
  R.s1_said = await said();
  R.s1_row = await row('aaaa1111');
  await page.screenshot({ path: 'D:\\OspreyBayModels\\.playwright-mcp\\board_q_1_four_closed.png' });
  await page.evaluate(() => toggleRow('aaaa1111')); await page.waitForTimeout(300);
  R.s1_row_open = await row('aaaa1111');
  await page.screenshot({ path: 'D:\\OspreyBayModels\\.playwright-mcp\\board_q_2_four_open.png' });
  await page.evaluate(() => toggleRow('aaaa1111'));
  await later();

  // 2. five more polls of the same board
  await poll(5);
  R.s2_said = (await said()).length;

  // 3. the same report, its list reworded by the summary and a fifth question found
  const Q5 = ['May the death to the back let go of the sword?', 'Close the plates as a stated limit, or re-make three pieces?', 'May it switch the plugin analytics off in the game config?',
    'Should the laptop get the new engine and the build tools?', 'Should today’s hours be logged now?'];
  await setBoard({ projects: [P({ questions: Q5, ask_id: 'A' })] });
  await poll(3);
  R.s3_said = (await said()).length;
  R.s3_row = await row('aaaa1111');

  // 4. a NEW report that only asks the same things again (other words), no word from him in between
  await setBoard({ projects: [P({ questions: ['Should the death to the back release the sword?', 'Should the plates be closed as a stated limit or re-made?'], ask_id: 'B', age_s: 30 })] });
  await poll(3);
  R.s4_said = (await said()).length;

  // 5. a NEW report asking something new
  await setBoard({ projects: [P({ questions: ['Should it also rename the repository on the server?'], ask_id: 'C', age_s: 20 })] });
  await poll(1); await page.waitForTimeout(600);
  R.s5_said = await said();
  R.s5_row = await row('aaaa1111');
  await later(); await poll(5);
  R.s5_after5 = (await said()).length;

  // 6. he answers there, it goes back to work, and later asks the very same thing again in a new report
  await setBoard({ projects: [P({ questions: [], ask_id: '', state: 'running', age_s: 5, running: true, turn: 't2' })] });
  await poll(2);
  await setBoard({ projects: [P({ questions: ['Should it also rename the repository on the server?'], ask_id: 'D', age_s: 15, turn: 't2' })] });
  await poll(1); await page.waitForTimeout(600);
  R.s6_said = await said();
  await later();

  // 7. two projects at once: one with one question (looks as it always did), one with several; the context lines for the model
  await setBoard({ projects: [P({ questions: Q4, ask_id: 'F', age_s: 40, turn: 't3' }), { ...one, ask_id: 'E2', age_s: 60, id: 'cccc3333' }] });
  await poll(1); await page.waitForTimeout(600);
  R.s7_said = (await said()).slice(-1);
  R.s7_single_row = await row('cccc3333');
  R.s7_multi_row = await row('aaaa1111');
  await page.screenshot({ path: 'D:\\OspreyBayModels\\.playwright-mcp\\board_q_3_one_and_four.png' });
  await later();

  // 8. ANSWER on the project with several questions, then an answer: the confirmation names the project; nothing is sent
  await page.evaluate(() => rowAct('aaaa1111', 'answer')); await page.waitForTimeout(500);
  R.s8_prompt = (await said()).slice(-1);
  await page.evaluate(() => send('Yes to the sword, close the plates as a limit, analytics off, and leave the laptop for now')); await page.waitForTimeout(2500);
  R.s8_confirm = (await said()).slice(-1);
  R.s8_pending = await page.evaluate(() => pendingSend ? { to: pendingSend.name || pendingSend.to || '', keys: Object.keys(pendingSend) } : null);
  R.s8_sent_before_cancel = await page.evaluate(() => __t.calls.filter(c => c.path === '/session_send').length);
  await page.evaluate(() => send('cancel')); await page.waitForTimeout(1500);
  R.s8_after_cancel = (await said()).slice(-1);
  R.s8_sent = await page.evaluate(() => __t.calls.filter(c => c.path === '/session_send').length);

  // 9. what the model is handed about them
  await page.evaluate(() => send('Luke, what are my projects waiting on?')); await page.waitForTimeout(3000);
  R.s9_ctx = await page.evaluate(() => (__t.calls.filter(c => c.path === '/v1/chat/completions').slice(-1)[0] || {}).asking);
  R.calls = await page.evaluate(() => __t.calls.map(c => c.path));
  R.total_said = (await said()).length;
  R.stored = await page.evaluate(() => ({ seen: Object.keys(JSON.parse(localStorage.getItem('luke.needsSeen') || '{}')), asked: JSON.parse(localStorage.getItem('luke.needsAsked') || '{}'), v: localStorage.getItem('luke.needsV') }));
  return R;
}
