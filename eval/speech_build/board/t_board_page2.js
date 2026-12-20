// Browser check, part 2 (after t_board_setup.js): what happens at load.
//  a. a project that has already been waiting more than 15 minutes when the window opens is kept quiet, and stays quiet
//     when the summary then rewords its list;
//  b. two new projects, the older with several questions: one line;
//  c. a question said by the page as it was before this change (old key in luke.needsSeen) is not said again after the update;
//  d. control for c: the same board with nothing stored IS announced, so (c) was quiet because of the stored key.
async (page) => {
  const R = {};
  const said = () => page.evaluate(() => history.filter(h => h.role === 'assistant').map(h => h.content));
  const poll = async (n) => { for (let i = 0; i < n; i++) { await page.evaluate(() => refreshBoard()); await page.waitForTimeout(350); } };
  const base = { folder: 'D:\\Stand In\\X', state: 'needs_you', purpose: 'A stand-in project.', standing: 'Waiting.', linked: false, chan_id: '', chans: 0, running: false, summarised: true, pending: false, stale: false, turn: 't' };
  const P = (o) => ({ ...base, ...o, question: (o.questions || [])[0] || '' });
  const Q4 = ['Should the death to the back release the sword, yes or no?', 'Should the plates be closed as a stated limit, or three pieces re-made?',
    'May it turn off the plugin’s analytics in the game’s config?', 'Should the laptop get the new engine and build tools?'];
  const load = async (board, seed) => {
    await page.evaluate(([b, s]) => { sessionStorage.setItem('t.board', JSON.stringify(b)); if (s) sessionStorage.setItem('t.seed', JSON.stringify(s)); }, [board, seed || null]);
    await page.reload(); await page.waitForTimeout(19000);
  };

  // a
  await load({ projects: [P({ name: 'Old Timer', id: 'dddd4444', age_s: 2000, summarised: false, ask_id: 'G', questions: ['Still waiting on you: the sword, yes or no?', 'The plates: close or re-make?'] })] });
  R.a_boards = await page.evaluate(() => __t.boards);
  R.a_said = await said();
  R.a_row = await page.evaluate(() => { const el = boardRows.get('dddd4444'); return el && [...el.querySelectorAll('.pqi')].length; });
  await page.evaluate((q) => { __t.board = { projects: [{ ...__t.board.projects[0], summarised: true, questions: q, question: q[0], age_s: 2030 }] }; }, Q4);
  await poll(4);
  R.a_said_after_reword = await said();
  R.a_row_after = await page.evaluate(() => { const el = boardRows.get('dddd4444'); return el && [...el.querySelectorAll('.pqi')].length; });

  // b
  await page.evaluate(([p1, p2]) => { __t.board = { projects: [__t.board.projects[0], p1, p2] }; },
    [P({ name: 'Alpha', id: 'a1a1a1a1', age_s: 50, ask_id: 'A1', questions: Q4.slice(0, 3) }), P({ name: 'Beta', id: 'b2b2b2b2', age_s: 30, ask_id: 'B1', questions: ['Should it ship the build?'] })]);
  await poll(1); await page.waitForTimeout(600);
  R.b_said = await said();
  await page.evaluate(() => { if (pendingAnswer) dropAnswer(true); });
  await poll(5);
  R.b_after5 = (await said()).length;

  // c
  const legacy = { projects: [P({ name: 'Legacy', id: 'eeee5555', age_s: 100, ask_id: 'H', questions: ['Should it fix both now?', 'Should it also add tests?'] })] };
  await load(legacy, { 'luke.needsSeen': JSON.stringify({ 'eeee5555|shoulditfixbothnow': Date.now() - 60000 }) });
  R.c_said = await said();
  R.c_stored = await page.evaluate(() => ({ seen: Object.keys(JSON.parse(localStorage.getItem('luke.needsSeen') || '{}')), v: localStorage.getItem('luke.needsV') }));
  await poll(3);
  R.c_said_after = await said();

  // d
  await load(legacy);
  R.d_said = await said();
  R.calls = await page.evaluate(() => __t.calls.map(c => c.path));
  return R;
}
