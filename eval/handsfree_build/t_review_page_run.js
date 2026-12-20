// Review fixes, page half. NOTHING real is opened or sent: /session_start and /session_started answer from the test
// (__t.fake), /session_send is stubbed, the model is never called (no send() that reaches it). Run by Playwright.
async (page) => {
  const res = await page.evaluate(async (part) => {
  const T = window.__t, F = 'D:\\LUKE\\eval\\handsfree_build\\scratch\\Pelican Works', out = [], nap = ms => new Promise(r => setTimeout(r, ms));
  const SID = '6e073de0-c822-47d0-91a4-8bf15f0fff23', OTHER = 'aaaaaaaa-1111-2222-3333-444444444444';
  const check = (name, cond, got) => out.push((cond ? 'ok   ' : 'FAIL ') + name + (cond ? '' : '   got: ' + JSON.stringify(got)));
  const last = n => [...document.querySelectorAll('#log .msg')].slice(-(n || 1)).map(m => m.innerText.replace(/\s+/g, ' ').replace(/^(LUKE|YOU) \d\d:\d\d [AP]M (COPY )?/, '$1: '));
  const starts = () => T.calls.filter(c => c.path === '/session_start'), sends = () => T.calls.filter(c => c.path === '/session_send');
  const reset = async () => { pendingSend = null; pendingStart = null; pendingPick = null; pendingAnswer = null; queuedTell = null; pendingAskOff = null; lastSent = null; sessLog = [];
    if (opening) opening.done = true; opening = null; try { sessionStorage.removeItem('luke.opening'); } catch (e) {} closeRows(); T.calls.length = 0; turnInfo = { voice: false, fixed: false, barge: false, named: true, t: Date.now() }; await nap(50); };
  const ans = (mode, extra) => Object.assign({ ok: true, mode: mode || 'resume', tag: 'stub', name: 'Pelican Works', folder: F, session: SID, pid: 0 }, extra || {});
  const fakeOpen = (mode, linkAfterMs, extra) => { T.fake = { start: ans(mode, extra), started: { known: true, linked: null, exited: null, waiting: false, age_s: 1 } };
    if (linkAfterMs != null) setTimeout(() => { if (T.fake) T.fake.started.linked = { id: 'fake-chan', name: 'Pelican Works', cwd: F }; }, linkAfterMs); };
  const fakeFork = linkAfterMs => { T.fake = { start: b => b.fork_ok ? ans('fork') : ans('fork', { needs_ok: true, tag: '' }), started: { known: true, linked: null, exited: null, waiting: false, age_s: 1 } };
    if (linkAfterMs != null) setTimeout(() => { if (T.fake) T.fake.started.linked = { id: 'fake-chan', name: 'Pelican Works', cwd: F }; }, linkAfterMs); };
  const heard = (text, extra) => { lastHeard = Object.assign({ text, raw: '', fixed: [], repaired: false, t: Date.now() }, extra || {}); };
  const say = async (text, ms) => { heard(text); handleHeard(text, false); await nap(ms || 500); };
  const chan = (id, session, extra) => Object.assign({ id, name: 'Pelican Works', cwd: F, connected_s: 120, pid: '1', session, tag: '' }, extra || {});
  const saveAsk = S.askSend, realPickup = window.watchPickup, saveBoard = board, saveProjects = projects.slice(); window.watchPickup = async () => {};
  const clean = () => { turnInfo = { voice: false, fixed: false, barge: false, named: true, t: Date.now() }; };
  try {
  if (part === 1) {
  // ---- A. an answer goes to the conversation that asked, never to another session linked in the same folder
  for (const ask of [false, true]) { S.askSend = ask; const tag = ask ? ' (Ask on)' : ' (Ask off)';
    await reset(); T.channels = [chan('other-chan', OTHER)]; fakeOpen('resume'); clean();
    await tellCommand('yes, push it', 'Pelican Works', 'yes, push it', true, { folder: F, sid: '6e073de0' }); await nap(500);
    check('the only linked session there is a different conversation: nothing goes to it' + tag, sends().length === 0 && !(pendingSend && pendingSend.id === 'other-chan'), [sends(), pendingSend]);
    check('… the conversation that asked is the one reopened' + tag, starts().length === 1 && starts()[0].body.session === '6e073de0' && starts()[0].body.context === true && /^LUKE: (Reopening|Bringing) Pelican Works/.test(last()[0]), [starts(), last()]);
    await reset(); T.channels = [chan('other-chan', OTHER), chan('asker-chan', SID)]; clean();
    await tellCommand('yes, push it', 'Pelican Works', 'yes, push it', true, { folder: F, sid: SID }); await nap(500);
    check('the asker is linked beside another: it goes to the asker' + tag, ask ? (pendingSend && pendingSend.id === 'asker-chan' && sends().length === 0) : (sends().length === 1 && sends()[0].body.to === 'asker-chan'), [sends(), pendingSend]);
    await reset(); T.channels = [chan('mystery-chan', '')]; clean();
    await tellCommand('yes, push it', 'Pelican Works', 'yes, push it', true, { folder: F, sid: SID }); await nap(500);
    check('he cannot tell which conversation the linked window holds: he asks, whatever the setting' + tag, sends().length === 0 && pendingSend && pendingSend.id === 'mystery-chan' && /^LUKE: I can’t tell whether the Pelican Works session linked to me is the one that asked\. To Pelican Works: “Yes, push it” Send it\?/.test(last()[0]), [sends(), last()]); }
  S.askSend = false; await reset(); T.channels = [chan('other-chan', OTHER)]; fakeOpen('linked', null, { linked_pid: 77, tag: '' }); clean();
  await openFor({ folder: F, name: 'Pelican Works', session: SID, msg: 'Yes, push it', ask: false, needsContext: true }); await nap(400);
  check('server says "linked" but the linked window in the folder is another conversation: nothing sent', sends().length === 0 && !pendingSend && /Nothing was sent\.$/.test(last()[0]), [sends(), last()]);
  await reset(); T.channels = []; fakeOpen('resume', null, { session: OTHER }); clean();
  await openFor({ folder: F, name: 'Pelican Works', session: SID, msg: 'Yes, push it', ask: false, needsContext: true }); await nap(400);
  check('the server found a different conversation from the one that asked: refused, nothing opened or sent', !opening && sends().length === 0 && /^LUKE: I can’t find the conversation that asked in Pelican Works.*Nothing was sent\.$/.test(last()[0]), last());

  // ---- B. a copy of an open conversation is never opened without a yes
  S.askSend = true; await reset(); T.channels = []; fakeFork(1500); clean();
  await tellCommand('yes, push it', 'Pelican Works', 'yes, push it', true, { folder: F, sid: SID }); await nap(500);
  check('an answer for a session open in an unreachable window: he says where it must be answered and offers a copy', /^LUKE: The Pelican Works session that asked is open in a window I can’t reach, so it needs your answer there\. Or shall I send “Yes, push it” to a linked copy of it\?/.test(last()[0]) && !!pendingStart && !opening && starts().length === 1 && !starts()[0].body.fork_ok, [last(), starts()]);
  await say('Luke, no'); check('"no": nothing opened, nothing sent', !pendingStart && !opening && starts().length === 1 && /^LUKE: Understood\. Nothing was sent\.$/.test(last()[0]), last());
  await reset(); fakeFork(1500); board = { projects: [{ name: 'Pelican Works', folder: F, state: 'running', sid: SID, id: '6e073de0', open: true }] }; clean();
  await send('tell Pelican Works to also push the four commits'); await nap(500);
  check('a tell while it is working there: he says it is busy and asks', /^LUKE: Pelican Works is busy in a window I can’t reach\. Send “Also push the four commits” to a linked copy beside it\?/.test(last()[0]) && !!pendingStart && !opening, last());
  await say('Luke, yes go ahead', 700);
  check('yes: the copy is opened with fork_ok, and he says the old window is still open', starts().length === 2 && starts()[1].body.fork_ok === true && /^LUKE: Opening a linked copy of Pelican Works\. Its old window is still open\.$/.test(last()[0]) && sends().length === 0, [starts().map(s => s.body), last()]);
  await nap(3500);
  check('… the one yes also confirmed the message that was read out: it goes on the link, said back', sends().length === 1 && sends()[0].body.text === 'Also push the four commits' && /^LUKE: Sent to .*: “Also push the four commits”$/.test(last()[0]), [sends(), last()]);
  board = saveBoard;

  // ---- C. a project named by the model and not by you: no window without a question
  await reset(); T.channels = []; fakeOpen('resume', 1500); clean();
  await runActions([{ verb: 'resume_session', args: ['Pelican Works'] }], 'tell me what it reported', false, '', turnInfo); await nap(500);
  check('resume_session for a project you did not name: asked, nothing opened', starts().length === 0 && !!pendingStart && /^LUKE: Open Pelican Works\?/.test(last()[0]), [starts(), last()]);
  await say('Luke, no'); check('… no: nothing opened', starts().length === 0 && /Nothing was opened\.$/.test(last()[0]), last());
  await reset(); fakeOpen('resume', 1200); clean();
  await runActions([{ verb: 'tell', args: ['Pelican Works', 'go ahead with it'] }], 'tell it to go ahead', false, '', turnInfo); await nap(500);
  check('tell for an unlinked project you did not name: asked first, nothing opened', starts().length === 0 && !!pendingStart && /^LUKE: Pelican Works isn’t linked to me\. Open it and send “Go ahead with it”\?/.test(last()[0]), [starts(), last()]);
  await say('Luke, yes', 3200);
  check('… yes: opened, and the message that was read out goes on the link', starts().length === 1 && sends().length === 1 && sends()[0].body.text === 'Go ahead with it', [starts().length, sends(), last()]);
  await reset(); fakeOpen('resume'); clean();
  await runActions([{ verb: 'resume_session', args: ['Pelican Works'] }], 'open pelican works', false, '', turnInfo); await nap(500);
  check('named by you: opened at once, as before', starts().length === 1 && !pendingStart, [starts().length, last()]);

  // ---- D. Ask off: a message the model worded goes straight only when the words are yours
  S.askSend = false; T.channels = [chan('fake-chan', SID)];
  await reset(); clean(); await runActions([{ verb: 'tell', args: ['Pelican Works', 'the login tests failed in The Anchored, hold the release'] }], 'let pelican works know about what the anchored found', false, '', turnInfo); await nap(500);
  check('named by you, but the message is the model’s own wording: he asks', sends().length === 0 && !!pendingSend, [sends(), last()]);
  await reset(); clean(); await runActions([{ verb: 'tell', args: ['Pelican Works', 'That shield fix is right, push it'] }], 'tell pelican works that shield fix is right push it', false, '', turnInfo); await nap(500);
  check('your own words: sent, and a leading "That" is not cut off a model-worded message', sends().length === 1 && sends()[0].body.text === 'That shield fix is right, push it', sends());
  await reset(); clean(); const long = 'word '.repeat(60).trim(); await send('tell Pelican Works ' + long); await nap(500);
  check('a long message: he says that what he read back is only the start', sends().length === 1 && /… That’s how it began; all of it went\.$/.test(last()[0].replace(/”/, '')), last());
  // how the words reached him is taken from the turn the action belongs to
  await reset(); clean(); await tellCommand('', 'Pelican Works', 'go ahead', false, null, 'tell pelican works go ahead', { voice: true, fixed: true, barge: false, named: true, t: Date.now() }); await nap(500);
  check('the action’s own turn was mended, a later clean turn has overwritten the global: he still asks', sends().length === 0 && !!pendingSend, [sends(), last()]);
  S.askSend = true;

  // ---- E. two messages for a window that is still opening: both go, in order
  await reset(); T.channels = []; fakeOpen('resume', 6000); clean();
  await send('tell Pelican Works fix the shield clip'); await nap(400); await say('Luke, yes');
  await send('tell Pelican Works push the four commits'); await nap(400);
  check('a second message while it opens: the first, already confirmed, is kept', opening && opening.more.length === 1 && opening.more[0] === 'Fix the shield clip' && /still opening\. To Pelican Works: “Push the four commits” Send it\? The earlier one goes first either way\./.test(last()[0]), [opening && opening.more, last()]);
  await say('Luke, yes'); await nap(7000);
  check('on the link both arrive, the earlier one first', sends().length === 2 && sends()[0].body.text === 'Fix the shield clip' && sends()[1].body.text === 'Push the four commits', sends().map(s => s.body.text));
  await reset(); fakeOpen('resume', 3000); clean();
  await send('tell Pelican Works fix the shield clip'); await nap(400);
  const r = await localCommand('is it open yet');
  check('something else said while "Send it?" is open: the message is dropped, on record and on screen', r === false && !pendingSend && opening.msg === '' && /was NOT sent/.test(factsText()) && /Left unsent/.test(document.getElementById('toast').textContent), [r, factsText(), document.getElementById('toast').textContent]);
  await nap(4000); check('… and nothing goes when the window links', sends().length === 0, sends());
  }
  if (part === 2) {
  // ---- F. "no, wait, cancel" after the yes, and with the question off
  S.askSend = true; await reset(); T.channels = []; fakeOpen('resume', 4000); clean();
  await send('tell Pelican Works delete the old builds'); await nap(400); await say('Luke, yes');
  check('(yes kept)', opening && opening.confirmed && /It goes the moment/.test(last()[0]), last());
  await say('Luke, no wait, cancel');
  check('cancel after the yes: called back, and he says what is true', opening && !opening.msg && !opening.confirmed && /^LUKE: Understood\. Nothing was sent\. Pelican Works’s window is still opening\.$/.test(last()[0]), last());
  await nap(4500); check('… nothing goes on the link', sends().length === 0, sends());
  S.askSend = false; await reset(); fakeOpen('resume', 4000); clean();
  await send('tell Pelican Works delete the old builds'); await nap(400);
  check('(Ask off: promised at once)', opening && opening.confirmed && sends().length === 0, last());
  await say('Luke, cancel that');
  check('Ask off: a cancel before the link is heard', opening && !opening.msg && /Nothing was sent\./.test(last()[0]), last());
  await nap(4500); check('… nothing goes on the link', sends().length === 0, sends());
  await reset(); T.channels = [chan('fake-chan', SID)]; clean(); await send('tell Pelican Works delete the old builds'); await nap(500);
  await say('Luke, no wait');
  check('Ask off, already delivered: "It has already gone"', sends().length === 1 && /^LUKE: It has already gone to /.test(last()[0]), last());
  S.askSend = true;

  // ---- G. the start-up prompt line never lands on top of his own question
  await reset(); T.channels = []; fakeOpen('resume'); T.fake.started.waiting = true; clean();
  await send('tell Pelican Works fix the shield clip'); await nap(11500);
  check('"Send it?" is open and the window is at the prompt: he does not speak over his question', /Send it\? SEND CANCEL$/.test(last()[0]) && !!pendingSend, last());
  await say('Luke, yes');
  check('the reply to the yes carries it: one line', /^LUKE: It goes once Enter is pressed in Pelican Works’s window\.$/.test(last()[0]), last());
  await nap(7000); check('… and it is not said again', /^LUKE: It goes once Enter is pressed/.test(last()[0]), last());
  await reset(); fakeOpen('resume'); T.fake.started.waiting = true; clean();
  await startCommand('', F, true, false, { sid: SID }); await nap(12000);
  check('a plain open at the prompt: he says what it needs', /^LUKE: Pelican Works’s window is waiting at Claude Code’s start-up prompt\. It needs Enter there\.$/.test(last()[0]), last());
  T.fake.started.exited = { code: 0, secs: 40 }; await nap(2000);
  check('closed after a while: not "as soon as it started"', /^LUKE: Pelican Works closed again before it linked\.$/.test(last()[0]), last());
  await reset(); fakeOpen('resume'); clean(); await startCommand('', F, true, false, { sid: SID }); await nap(300);
  T.fake.started.exited = { code: -1, secs: 12, closed: true }; await nap(2000);
  check('its window was closed: said so', /^LUKE: Pelican Works’s window was closed before it linked\.$/.test(last()[0]), last());

  // ---- H. the context beside every question, and an open that came without its message
  const ctx = liveContext();
  check('the live context no longer says "open it first"', !/needs a session started or resumed there first/.test(ctx) && /A tell to a project that is not linked opens its conversation by itself/.test(ctx), ctx.slice(-900));
  await reset(); fakeOpen('resume', 1200); clean();
  await runActions([{ verb: 'resume_session', args: ['Pelican Works'] }], 'are you able to send that to pelican works', true, 'One moment.', turnInfo); await nap(3500);
  check('asked to pass something on, only an open arrived: once it links he asks what to pass on, aloud', starts().length === 1 && /^LUKE: Pelican Works is linked\. What should I pass on\?$/.test(last()[0]), last());
  check('what he opened is on record for the model', /Pelican Works linked: you reopened its own earlier conversation by its id/.test(liveContext()), factsText());

  // ---- I. two project names at the start of the words: he asks which
  await reset(); T.channels = [chan('fake-chan', SID)]; projects.push({ name: 'Pelican Works Web' }); clean();
  await send('tell Pelican Works Web to deploy'); await nap(500);
  check('"tell Pelican Works Web to deploy" with Pelican Works linked: both named, nothing sent', sends().length === 0 && !pendingSend && !!pendingPick && /^LUKE: Pelican Works Web, or Pelican Works\?/.test(last()[0]), last());
  check('pickIndex by name: the longest name said wins; ordinals work', pickIndex('Pelican Works Web', pendingPick.cands) === 0 && pickIndex('Pelican Works', pendingPick.cands) === 1 && pickIndex('the second', pendingPick.cands) === 1 && pickIndex('whichever', pendingPick.cands) === -1);
  await say('Luke, the second one');
  check('"the second one": Pelican Works, with the question', pendingSend && pendingSend.id === 'fake-chan' && pendingSend.text === 'Web to deploy' && sends().length === 0, [pendingSend, last()]);
  S.askSend = false; await reset(); clean(); await send('tell Pelican Works Web to deploy'); await nap(500);
  check('Ask off: still nothing goes straight when the name is unclear', sends().length === 0 && !!pendingPick, [sends(), last()]);
  S.askSend = true; projects.length = 0; saveProjects.forEach(p => projects.push(p));

  // ---- J. a new session asked for together with a message
  await reset(); T.channels = []; fakeOpen('new'); clean();
  await runActions([{ verb: 'start_session', args: ['Pelican Works'] }, { verb: 'tell', args: ['Pelican Works', 'run the tests'] }], 'spin up a fresh one in pelican works and have it run the tests', false, '', turnInfo); await nap(600);
  check('model: start_session + tell, "fresh" in your words: a NEW conversation gets the message', starts().length === 1 && starts()[0].body.fresh === true && !starts()[0].body.session && /^LUKE: Opening a new session in Pelican Works\. To Pelican Works: “Run the tests” Send it\?/.test(last()[0]), [starts().map(s => s.body), last()]);
  await reset(); fakeOpen('new'); clean();
  await send('start a new session in Pelican Works and tell it to run the tests'); await nap(600);
  check('"start a new session in X and tell it to …": the message is not lost', starts().length === 1 && starts()[0].body.fresh === true && /^LUKE: Opening a new session in Pelican Works\. To Pelican Works: “Run the tests” Send it\?/.test(last()[0]), [starts().map(s => s.body), last()]);

  // ---- K. the question can be switched by voice; the offer; the kept message that expires; a window still coming up
  await reset(); S.askSend = true; clean(); await say('Luke, stop asking me before you send things');
  check('"stop asking me before you send": off, and he says what he will do', S.askSend === false && /^LUKE: Understood\. I’ll send what you dictate and say back what I sent\.$/.test(last()[0]), [S.askSend, last()]);
  await say('Luke, ask me before sending anything to a session');
  check('"ask me before sending": on again', S.askSend === true && /I’ll ask before I send anything to a session\.$/.test(last()[0]), [S.askSend, last()]);
  heard('Luke, send them without asking', { repaired: true }); handleHeard('Luke, send them without asking', false); await nap(500);
  check('heard through a mended transcript: he asks instead of switching it off', S.askSend === true && !!pendingAskOff && /^LUKE: Stop asking before I send to a session\?$/.test(last()[0]), [S.askSend, last()]);
  await say('Luke, no'); check('… no: he keeps asking', S.askSend === true && /I’ll keep asking\.$/.test(last()[0]), last());
  await reset(); T.channels = [chan('fake-chan', SID)]; localStorage.setItem('luke.sendYes', '2'); localStorage.removeItem('luke.askOffer'); clean();
  await send('tell Pelican Works carry on'); await nap(400); await say('Luke, yes');
  check('after a few confirmed sends he offers once to stop asking', /^LUKE: Sent to .*\. Shall I stop asking first, and just say back what I sent\?$/.test(last()[0]) && !!pendingAskOff && localStorage.getItem('luke.askOffer') === '1', last());
  await say('Luke, yes please'); check('… yes: switched off', S.askSend === false, [S.askSend, last()]);
  S.askSend = true; saveSettings(); applySettingsUI();
  await reset(); T.channels = []; queuedTell = { name: 'Pelican Works', folder: F, text: 'Run the tests', t: Date.now() - 601000 }; checkQueuedTell(); await nap(300);
  check('a kept message that expires: he says so', !queuedTell && /^LUKE: I’ve let go of the message I was keeping for Pelican Works\. It was never sent\.$/.test(last()[0]), last());
  await reset(); T.fake = { start: ans('resume', { already: true, tag: 'stub' }), started: { known: true, linked: null, exited: null, waiting: false, age_s: 30 } }; clean();
  await send('tell Pelican Works carry on'); await nap(500);
  check('the server says his earlier window for this is still coming up: no second one, the message attached', starts().length === 1 && /^LUKE: Pelican Works is still opening\. To Pelican Works: “Carry on” Send it\?/.test(last()[0]) && opening && !opening.done, last());

  // ---- L. "I spoke too soon" reads more than "-ing" openings
  await reset(); T.channels = []; projects.push({ name: 'The Anchored' });
  const C = t => claimOf(t);
  check('claims caught', !!C('Opening The Anchored first.') && !!C('Sure, I’ll open The Anchored and pass that along once it’s up.') && !!C('I’ve sent that to The Anchored.') && !!C('Okay. I’m sending it now.') && !!C('I’ll pass that on.') && !!C('Let me reopen that session for you.'),
    ['Opening The Anchored first.', 'Sure, I’ll open The Anchored and pass that along once it’s up.', 'I’ve sent that to The Anchored.', 'Okay. I’m sending it now.', 'I’ll pass that on.', 'Let me reopen that session for you.'].map(C));
  check('ordinary sentences left alone', !C('Opening a bank account takes about a week, and it is worth doing early.') && !C('I’ll tell you what Yarrow Panel reported: the tests are about halfway.') && !C('I’ll start with the machine: it’s running cool and nothing needs you.') && !C('The Anchored is asking whether to push the four commits.'),
    ['Opening a bank account takes about a week, and it is worth doing early.', 'I’ll tell you what Yarrow Panel reported: the tests are about halfway.', 'I’ll start with the machine: it’s running cool and nothing needs you.', 'The Anchored is asking whether to push the four commits.'].map(C));
  await runActions([], 'send that to the anchored', true, 'Sure, I’ll open The Anchored and pass that along once it’s up.', turnInfo); await nap(400);
  check('a longer claim with nothing behind it is taken back', /^LUKE: I spoke too soon: nothing has been opened\.$/.test(last()[0]), last());
  projects.length = 0; saveProjects.forEach(p => projects.push(p));
  }
  } catch (e) { out.push('FAIL threw: ' + (e && e.stack || e)); }
  window.watchPickup = realPickup; S.askSend = saveAsk; saveSettings(); applySettingsUI(); T.fake = null; T.channels = null; board = saveBoard; await reset();
  try { localStorage.setItem('luke.askOffer', '1'); } catch (e) {}
  return out;
}, PART);
  return res.join(String.fromCharCode(10));
}
