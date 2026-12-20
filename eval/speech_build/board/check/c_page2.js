// Acceptance check, part 2 (after the sameQ fix): new-but-similar question, rewording in a new report, reload, watch off.
async (page) => {
  const R = {};
  const said = () => page.evaluate(() => history.filter(h => h.role === 'assistant').map(h => h.content));
  const poll = async (n) => { for (let i = 0; i < n; i++) { await page.evaluate(() => refreshBoard()); await page.waitForTimeout(400); } };
  const setBoard = (b) => page.evaluate((b) => { __t.board = b; sessionStorage.setItem('t.board', JSON.stringify(b)); }, b);
  const later = () => page.evaluate(() => { if (pendingAnswer) dropAnswer(true); });
  const base = { name: 'Stone Under Harbor', folder: 'D:\\Stand In\\Stone Under Harbor', id: 'aaaa1111', state: 'needs_you', age_s: 120, purpose: 'Building the game and preparing a folder rename.',
    standing: 'Shield B is merged; it waits for decisions.', linked: true, chan_id: 'c1', chans: 1, running: false, summarised: true, pending: false, stale: false, turn: 't1' };
  const P = (o) => ({ ...base, ...o, question: (o.questions || [])[0] || '' });

  // fresh start
  await page.evaluate(() => { sessionStorage.removeItem('t.keep'); sessionStorage.removeItem('t.watchoff'); sessionStorage.setItem('t.board', JSON.stringify({ projects: [] })); });
  await page.reload(); await page.waitForTimeout(9000);
  R.fresh = { said: await said(), stub: await page.evaluate(() => !!window.__t), voiceOn: await page.evaluate(() => S.voiceOn) };

  // 1. a question
  await setBoard({ projects: [P({ questions: ['Should it also rename the repository on the server?'], ask_id: 'C', age_s: 20 })] });
  await poll(1); await page.waitForTimeout(700);
  R.s1 = await said(); await later();
  // 2. a new report, same turn, one word different: a different question
  await setBoard({ projects: [P({ questions: ['Should it also delete the repository on the server?'], ask_id: 'D', age_s: 15 })] });
  await poll(1); await page.waitForTimeout(700);
  R.s2_new = (await said()).slice(R.s1.length); await later();
  await poll(6);
  const n2 = (await said()).length; R.s2_count_after6 = n2;
  // 3. a new report, same turn, the same question in fewer words
  await setBoard({ projects: [P({ questions: ['Should it delete the repository on the server?'], ask_id: 'E', age_s: 10 })] });
  await poll(3); await page.waitForTimeout(500);
  R.s3_reworded_new_report = (await said()).slice(n2);
  // 4. four questions in a new report after he wrote in the session (turn changed)
  const Q4 = ['Should the death to the back release the sword, yes or no?', 'Should the plates be closed as a stated limit, or three pieces re-made at a cost?',
    'May it turn off the plugin’s analytics in the game’s config?', 'Should the laptop get the new engine and the build tools installed?'];
  const n4 = (await said()).length;
  await setBoard({ projects: [P({ questions: Q4, ask_id: 'F', age_s: 30, turn: 't2' })] });
  await poll(1); await page.waitForTimeout(700);
  R.s4_said = (await said()).slice(n4); await later();
  // 5. reload the page with what it stored: the same board says nothing again
  const n5 = (await said()).length;
  await page.evaluate(() => sessionStorage.setItem('t.keep', '1'));
  await page.reload(); await page.waitForTimeout(9000);
  await poll(6);
  R.s5_after_reload = { before: n5, after: (await said()).length, row: await page.evaluate(() => { const el = boardRows.get('aaaa1111'); return el ? el.querySelectorAll('.pqi').length : -1; }) };
  // 6. watch off: a new project asks, nothing is said; switched back on, still nothing for that report
  await page.evaluate(() => sessionStorage.setItem('t.watchoff', '1'));
  await page.reload(); await page.waitForTimeout(9000);
  R.s6_watch = await page.evaluate(() => S.watch);
  const n6 = (await said()).length;
  const delta = { ...base, name: 'Delta', folder: 'D:\\Stand In\\Delta', id: 'eeee5555', linked: false, chan_id: '', chans: 0, turn: 'd1', ask_id: 'W', age_s: 40, questions: ['Should it ship today?', 'Should it tag the release?'], question: 'Should it ship today?' };
  await setBoard({ projects: [P({ questions: Q4, ask_id: 'F', age_s: 60, turn: 't2' }), delta] });
  await poll(6); await page.waitForTimeout(500);
  R.s6_off_said = (await said()).slice(n6);
  R.s6_row_items = await page.evaluate(() => { const el = boardRows.get('eeee5555'); return el ? el.querySelectorAll('.pqi').length : -1; });
  await page.evaluate(() => { S.watch = true; }); await poll(4); await page.waitForTimeout(4500); await poll(1);
  R.s6_on_again_said = (await said()).slice(n6);
  R.errors = await page.evaluate(() => __t.errors);
  R.calls = await page.evaluate(() => __t.calls.map(c => c.path + (c.stubbed ? ' (stub)' : '')));
  R.blocked = globalThis.__lukeBlocked;
  return R;
}
