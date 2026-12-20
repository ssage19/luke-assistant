// Acceptance 3b: stand-in board. Permission wait (unsure/sure/once/no ANSWER/cleared), finished line (once, watch only).
async (page) => {
  return await page.evaluate(async () => { const T = __t, W = ms => new Promise(r => setTimeout(r, ms)), R = {};
    setVoiceOn(false); await W(300);
    const perm = (name, askId, sure, waitS, wants) => T.proj(name, { state: 'needs_you', wait: 'permission', wait_sure: !!sure, wait_s: waitS || 0, wants: wants || 'npm run …', ask_id: askId,
      question: 'It is waiting for your permission to run a command in its window.', questions: ['It is waiting for your permission to run a command in its window.'] });
    const show = async (ps, wait) => { T.setBoard(ps); await refreshBoard(); await W(wait || 1200); };
    const row = name => [...document.querySelectorAll('#sessList > *')].find(e => e.innerText.includes(name));
    const acts = async name => { const r = row(name); return r ? [...r.querySelectorAll('.pacts .pbtn')].map(b => b.textContent.trim()) : null; };
    const lines = re => T.msgs().filter(x => re.test(x)).length;
    const m0 = T.msgs().length;
    // 1. a request not yet confirmed: on the row, nothing said
    await show([perm('Kestrel', 'ask-1', false, 2)], 2500);
    R.unsure = { row: row('Kestrel').innerText.replace(/\s+/g, ' '), said: lines(/Kestrel is waiting/), actions: await acts('Kestrel') };
    // 2. confirmed: one line
    await show([perm('Kestrel', 'ask-1', true, 7)], 2500);
    R.sure = { row: row('Kestrel').innerText.replace(/\s+/g, ' '), said: lines(/Kestrel is waiting/), line: T.msgs().slice(m0), actions: await acts('Kestrel'), pendingAnswer: !!pendingAnswer };
    // 3. the same wait seen again five times: still one line
    for (let i = 0; i < 5; i++) await show([perm('Kestrel', 'ask-1', true, 9 + i * 2)], 700);
    R.again = { said: lines(/Kestrel is waiting/) };
    // a question row for comparison: it does have ANSWER
    await show([perm('Kestrel', 'ask-1', true, 20), T.proj('Osprey', { state: 'needs_you', age_s: 2000, ask_id: 'q-1', question: 'Should it keep the old name?', questions: ['Should it keep the old name?'] })], 1500);
    R.compare = { kestrel: await acts('Kestrel'), osprey: await acts('Osprey') };
    // 4. the session carries on: the row is RUNNING, nothing more said
    await show([T.proj('Kestrel', { state: 'running' })], 1500);
    R.cleared = { row: row('Kestrel').innerText.replace(/\s+/g, ' ').slice(0, 60), cls: row('Kestrel').className, said: lines(/Kestrel is waiting/) };
    // 5. the next prompt of the same project half a minute later (another ask_id): not said again within two minutes
    await show([perm('Kestrel', 'ask-2', true, 7)], 2500);
    R.nextPrompt = { row: row('Kestrel').innerText.replace(/\s+/g, ' ').slice(0, 40), said: lines(/Kestrel is waiting/) };
    // 6. finished work. Not said: short run; nobody shown away and this window not in front; watch off.
    const fin = (name, id, ran, age, away) => T.proj(name, { state: 'done', running: false, age_s: age, finished: { id, ran_s: ran, age_s: age, away: !!away } });
    T.focus = false;
    await show([fin('Heron', 'f-short', 60, 6, true)], 2500); R.finShort = lines(/has finished/);
    await show([fin('Heron', 'f-here', 400, 6, false)], 2500); R.finNotAway = lines(/has finished/);
    S.watch = false; await show([fin('Wren', 'f-off', 400, 6, true)], 2500); R.finWatchOff = lines(/has finished/); S.watch = true;
    await show([fin('Wren', 'f-off', 400, 8, true)], 2500); R.finWatchBackOn_sameId = lines(/has finished/);
    // said: long run, away
    await show([fin('Egret', 'f-1', 400, 6, true)], 3000); R.finSaid = { n: lines(/has finished/), line: T.msgs().filter(x => /has finished/.test(x)) };
    for (let i = 0; i < 5; i++) await show([fin('Egret', 'f-1', 400, 9 + i, true)], 700);
    R.finAgain = lines(/has finished/);
    // said when this window is in front though nobody is shown away
    T.focus = true; await show([fin('Heron', 'f-here', 400, 20, false)], 3000); R.finInFront = { n: lines(/has finished/), line: T.msgs().filter(x => /Heron has finished/.test(x)) }; T.focus = false;
    R.posts = T.calls.filter(c => c.m === 'POST').map(c => c.path);
    R.allNew = T.msgs().slice(m0);
    return R; });
}
