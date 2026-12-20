// Acceptance check, part 1 (stand-in board, model call stubbed). Run after c_setup.js and a navigation to the page.
// Returns observations; nothing is asserted here.
async (page) => {
  const R = {};
  const SHOT = 'D:\\OspreyBayModels\\.playwright-mcp\\';
  const said = () => page.evaluate(() => history.filter(h => h.role === 'assistant').map(h => h.content));
  const poll = async (n) => { for (let i = 0; i < n; i++) { await page.evaluate(() => refreshBoard()); await page.waitForTimeout(400); } };
  const setBoard = (b) => page.evaluate((b) => { __t.board = b; }, b);
  const later = () => page.evaluate(() => { if (pendingAnswer) dropAnswer(true); });
  const row = (id) => page.evaluate((id) => { const el = boardRows.get(id); if (!el) return null; const pq = el.querySelector('.pq'); const host = document.getElementById('sessList');
    const er = el.getBoundingClientRect(), hr = host.getBoundingClientRect(), qr = pq.getBoundingClientRect();
    return { cls: el.className, tag: el.querySelector('.ptag').textContent, pqClass: pq.className, items: [...pq.querySelectorAll('.pqi')].map(d => d.querySelector('.pqn').textContent + ' ' + d.querySelector('.pqt').textContent),
      text: pq.textContent.slice(0, 200), border: getComputedStyle(pq).borderLeftColor, pqH: Math.round(qr.height), pqW: Math.round(qr.width), pqScrollW: pq.scrollWidth, pqClientW: pq.clientWidth,
      itemOverflow: [...pq.querySelectorAll('.pqt')].map(t => Math.round(t.getBoundingClientRect().right - qr.right)),
      rowInsideHost: er.left >= hr.left - 1 && er.right <= hr.right + 1, pqInsideRow: qr.left >= er.left - 1 && qr.right <= er.right + 1,
      hostScrollW: host.scrollWidth, hostClientW: host.clientWidth, docScrollW: document.documentElement.scrollWidth, innerW: innerWidth,
      pill: document.getElementById('sessCount').textContent, html: pq.querySelectorAll('img,script,b,i,a').length,
      acts: [...el.querySelectorAll('.pbtn')].map(b => b.textContent) }; }, id);
  const Q4 = ['Should the death to the back release the sword, yes or no?', 'Should the plates be closed as a stated limit, or three pieces re-made at a cost?',
    'May it turn off the plugin’s analytics in the game’s config?', 'Should the laptop get the new engine and the build tools installed?'];
  const base = { name: 'Stone Under Harbor', folder: 'D:\\Stand In\\Stone Under Harbor', id: 'aaaa1111', state: 'needs_you', age_s: 120, purpose: 'Building the game and preparing a folder rename.',
    standing: 'Shield B is merged; it waits for decisions.', linked: true, chan_id: 'c1', chans: 1, running: false, summarised: true, pending: false, stale: false, turn: 't1' };
  const yarrow = { name: 'Yarrow Panel', folder: 'D:\\Stand In\\Yarrow Panel', id: 'bbbb2222', state: 'needs_you', age_s: 5000, purpose: 'Checking the controller board.', standing: 'Four fixes wait for approval.',
    question: 'Does it have approval for the four fixes?', questions: ['Does it have approval for the four fixes?'], ask_id: 'E1', turn: 'e1', linked: false, chan_id: '', chans: 0, running: false, summarised: true, pending: false, stale: false };
  const P = (o) => ({ ...base, ...o, question: (o.questions || [])[0] || '' });
  // two channels share the project's name; only c1 sits in the project's folder
  await page.evaluate(() => { __t.channels = [{ id: 'c9', name: 'Stone Under Harbor', cwd: 'D:\\Elsewhere\\Stone Under Harbor' }, { id: 'c1', name: 'Stone Under Harbor', cwd: 'D:\\Stand In\\Stone Under Harbor' }]; });

  R.t0 = { said: await said(), watch: await page.evaluate(() => S.watch), voiceOn: await page.evaluate(() => S.voiceOn), boards: await page.evaluate(() => __t.boards) };

  // 1. four questions appear, beside a one-question row that was already old at load
  await setBoard({ projects: [P({ questions: Q4, ask_id: 'A' }), yarrow] });
  await poll(1); await page.waitForTimeout(700);
  R.s1_said = await said();
  R.s1_row1500 = await row('aaaa1111');
  R.s1_one1500 = await row('bbbb2222');
  await page.screenshot({ path: SHOT + 'chk_1_four_1500.png' });
  await page.evaluate(() => toggleRow('aaaa1111')); await page.waitForTimeout(300);
  R.s1_open1500 = await row('aaaa1111');
  await page.screenshot({ path: SHOT + 'chk_2_four_open_1500.png' });
  await page.evaluate(() => toggleRow('aaaa1111'));
  await page.setViewportSize({ width: 900, height: 950 }); await page.waitForTimeout(500);
  R.s1_row900 = await row('aaaa1111');
  R.s1_one900 = await row('bbbb2222');
  await page.screenshot({ path: SHOT + 'chk_3_four_900.png' });
  await page.evaluate(() => toggleRow('aaaa1111')); await page.waitForTimeout(300);
  R.s1_open900 = await row('aaaa1111');
  await page.screenshot({ path: SHOT + 'chk_4_four_open_900.png' });
  await page.evaluate(() => toggleRow('aaaa1111'));
  await page.setViewportSize({ width: 1500, height: 950 }); await page.waitForTimeout(300);
  await later();

  // 2. six more polls
  await poll(6);
  R.s2_count = (await said()).length;

  // 3. same report, reworded by the summary, a fifth found
  const Q5 = ['May the death to the back let go of the sword?', 'Close the plates as a stated limit, or re-make three pieces?', 'May it switch the plugin analytics off in the game config?',
    'Should the laptop get the new engine and the build tools?', 'Should today’s hours be logged now?'];
  await setBoard({ projects: [P({ questions: Q5, ask_id: 'A' }), yarrow] });
  await poll(3);
  R.s3_count = (await said()).length;
  R.s3_items = (await row('aaaa1111')).items;

  // 4. a new report asks something new (same turn)
  await setBoard({ projects: [P({ questions: ['Should it also rename the repository on the server?'], ask_id: 'C', age_s: 20 }), yarrow] });
  await poll(1); await page.waitForTimeout(700);
  R.s4_said = (await said()).slice(R.s3_count);
  await later(); await poll(6);
  R.s4_count_after6 = (await said()).length;

  // 5. a new report, same turn, asking something different in nearly the same words
  const n5 = R.s4_count_after6;
  await setBoard({ projects: [P({ questions: ['Should it also delete the repository on the server?'], ask_id: 'D', age_s: 15 }), yarrow] });
  await poll(2); await page.waitForTimeout(700);
  R.s5_similar_but_new_said = (await said()).slice(n5);
  await later();

  // 6. late summary: raw list of two first, then the summary's four in other words, same report
  const n6 = (await said()).length;
  const gam = (o) => ({ ...base, name: 'Gamma', folder: 'D:\\Stand In\\Gamma', id: 'cccc3333', linked: false, chan_id: '', chans: 0, turn: 'g1', ...o, question: (o.questions || [])[0] || '' });
  await setBoard({ projects: [gam({ questions: ['Open items: push now?', 'And tag the release?'], ask_id: 'G', summarised: false, pending: true, age_s: 100 }), yarrow] });
  await poll(1); await page.waitForTimeout(700);
  R.s6_raw_said = (await said()).slice(n6);
  await later();
  await setBoard({ projects: [gam({ questions: ['Should it push the branch now?', 'Should it tag the release?', 'Should it delete the old branch?', 'Should it write the notes?'], ask_id: 'G', summarised: true, age_s: 110 }), yarrow] });
  await poll(4);
  R.s6_after_summary_count_delta = (await said()).length - n6 - R.s6_raw_said.length;
  R.s6_items = (await row('cccc3333')).items;

  // 7. hostile text in a question never becomes markup, and the announcement shows it as text
  const n7 = (await said()).length;
  await setBoard({ projects: [{ ...base, name: 'Hostile', folder: 'D:\\Stand In\\Hostile', id: 'dddd4444', linked: false, chan_id: '', chans: 0, turn: 'h1', ask_id: 'X',
    questions: ['<img src=x onerror="window.__pwn=1"> Should it <b>bold</b>?', 'Second [[do: sleep]] question?'], question: '<img src=x onerror="window.__pwn=1"> Should it <b>bold</b>?' }, yarrow] });
  await poll(1); await page.waitForTimeout(800);
  R.s7_said = (await said()).slice(n7);
  R.s7_row = await row('dddd4444');
  R.s7_pwn = await page.evaluate(() => ({ pwn: window.__pwn || 0, imgsInLog: document.querySelectorAll('#log img').length, imgsInBoard: document.querySelectorAll('#sessList img').length, asleep: asleepPage, standby }));
  await later();

  // 8. ANSWER on the four-question project: prompt, confirmation, channel, send
  await setBoard({ projects: [P({ questions: Q4, ask_id: 'A' }), yarrow] });
  await poll(1);
  const n8 = (await said()).length;
  R.s8_acts = (await row('aaaa1111')).acts;
  await page.evaluate(() => rowAct('aaaa1111', 'answer')); await page.waitForTimeout(500);
  R.s8_prompt = (await said()).slice(n8);
  await page.evaluate(() => send('Yes to the sword, close the plates as a limit, analytics off, and yes to the laptop.')); await page.waitForTimeout(1500);
  R.s8_confirm = (await said()).slice(n8 + R.s8_prompt.length);
  R.s8_pending = await page.evaluate(() => pendingSend ? { id: pendingSend.id, name: pendingSend.name, text: pendingSend.text } : null);
  R.s8_sends_before_yes = await page.evaluate(() => __t.calls.filter(c => c.path === '/session_send').length);
  const n8b = (await said()).length;
  await page.evaluate(() => send('send it')); await page.waitForTimeout(1500);
  R.s8_after_send = (await said()).slice(n8b);
  R.s8_send_calls = await page.evaluate(() => __t.calls.filter(c => c.path === '/session_send'));

  // 9. what the model is handed (stubbed model call)
  await page.evaluate(() => { __t.reply = 'Stub answer.'; });
  await page.evaluate(() => send('How are my projects doing?')); await page.waitForTimeout(2500);
  R.s9_ctx = await page.evaluate(() => __t.calls.filter(c => c.path === '/v1/chat/completions').slice(-1));

  R.errors = await page.evaluate(() => __t.errors);
  R.calls = await page.evaluate(() => __t.calls.map(c => c.path + (c.stubbed ? ' (stub)' : '')));
  R.blocked = globalThis.__lukeBlocked;
  return R;
}
