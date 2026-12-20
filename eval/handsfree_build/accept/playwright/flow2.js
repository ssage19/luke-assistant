async (page) => {
  const res = await page.evaluate(async () => {
  const T = window.__t, F = 'D:\\LUKE\\eval\\handsfree_build\\scratch\\Pelican Works', out = [], nap = ms => new Promise(r => setTimeout(r, ms));
  const check = (name, cond, got) => out.push((cond ? 'ok   ' : 'FAIL ') + name + (cond ? '' : '   got: ' + JSON.stringify(got)));
  const last = n => [...document.querySelectorAll('#log .msg')].slice(-(n || 1)).map(m => m.innerText.replace(/\s+/g, ' ').replace(/^(LUKE|YOU) \d\d:\d\d [AP]M (COPY )?/, '$1: '));
  const starts = () => T.calls.filter(c => c.path === '/session_start'), sends = () => T.calls.filter(c => c.path === '/session_send');
  const reset = async () => { pendingSend = null; pendingStart = null; pendingPick = null; pendingAnswer = null; queuedTell = null; if (opening) opening.done = true; opening = null; pendingAskOff = null; lastSent = null; closeRows(); T.calls.length = 0; await nap(50); };
  const fakeOpen = (mode, linkAfterMs) => { T.fake = { start: { ok: true, mode: mode || 'resume', tag: 'stub', name: 'Pelican Works', folder: F, session: '6e073de0-c822-47d0-91a4-8bf15f0fff23', pid: 0 }, started: { known: true, linked: null, exited: null, waiting: false, age_s: 1 } };
    if (linkAfterMs != null) setTimeout(() => { if (T.fake) T.fake.started.linked = { id: 'fake-chan', name: 'Pelican Works', cwd: F }; }, linkAfterMs); };
  const heard = (text, extra) => { lastHeard = Object.assign({ text, raw: '', fixed: [], repaired: false, t: Date.now() }, extra || {}); };
  const linkedChan = { id: 'fake-chan', name: 'Pelican Works', cwd: F, connected_s: 120 };
  const saveAsk = S.askSend, realPickup = window.watchPickup; window.watchPickup = async () => {};

  // ---- 1. the board buttons
  T.channels = []; await reset(); fakeOpen('resume');
  const row = { name: 'Pelican Works', folder: F, id: '6e073de0', sid: '6e073de0-c822-47d0-91a4-8bf15f0fff23', linked: false, running: false, state: 'done' };
  check('an unlinked row offers OPEN & LINK and NEW SESSION, no RESUME', JSON.stringify(rowActions(row)) === '["ask","look","open","fresh"]', rowActions(row));
  check('a linked row offers TELL', rowActions({ ...row, linked: true }).includes('tell') && !rowActions({ ...row, linked: true }).includes('open'));
  boardRows.set('t-row', { _p: row, classList: { toggle() {} } }); rowAct('t-row', 'open'); await nap(1200);
  let b = (starts()[0] || {}).body || {};
  check('OPEN & LINK: no question, the row’s own conversation by id, not a new one', starts().length === 1 && b.session === row.sid && b.fresh === false && !pendingStart, b);
  check('… and one line that says what is happening', /^LUKE: (Reopening Pelican Works\.|Bringing Pelican Works back up\.)$/.test(last()[0]), last());
  rowAct('t-row', 'open'); await nap(1200);
  check('pressed again while it is opening: no second window', starts().length === 1 && /still opening/.test(last()[0]), [starts().length, last()]);
  await reset(); fakeOpen('new'); rowAct('t-row', 'fresh'); await nap(1200); b = (starts()[0] || {}).body || {};
  check('NEW SESSION: a new conversation', starts().length === 1 && b.fresh === true && /^LUKE: Opening a new session in Pelican Works\.$/.test(last()[0]), [b, last()]);
  boardRows.delete('t-row');

  // ---- 2. told to a project with nothing linked: opens at once, asks "Send it?" (the default), answered by voice
  await reset(); S.askSend = true; fakeOpen('resume', 2500);
  await send('tell Pelican Works yes, fix the clip');
  await nap(600);
  check('no START button, no approval: the window is asked for at once', starts().length === 1 && !pendingStart && !document.querySelector('.askrow:not(.done) .askbtn.yes[data-x]'), starts().length);
  check('one line: reopening, and the message read back', /^LUKE: (Reopening|Bringing) Pelican Works.* To Pelican Works: “Yes, fix the clip” Send it\?/.test(last()[0]), last());
  check('nothing sent before the yes', sends().length === 0);
  heard('Luke, yes go ahead'); handleHeard('Luke, yes go ahead', false); await nap(500);
  check('a spoken yes before it has linked is kept', opening && opening.confirmed && /It goes the moment Pelican Works links\./.test(last()[0]) && sends().length === 0, last());
  await nap(4500);
  check('once it links the message goes, to the channel that linked', sends().length === 1 && sends()[0].body.to === 'fake-chan' && sends()[0].body.text === 'Yes, fix the clip' && /^LUKE: Sent to /.test(last()[0]), [sends(), last()]);

  // ---- 3. a "no" while it opens: nothing is sent when it links
  await reset(); fakeOpen('resume', 1500); await send('tell Pelican Works delete everything'); await nap(400);
  heard('no, cancel that'); handleHeard('Luke, no, cancel that', false); await nap(3500);
  check('cancelled by voice: nothing sent after the link', sends().length === 0 && /Nothing was sent/.test(last(2).join(' ')), [sends().length, last(2)]);

  // ---- 4. the window is open elsewhere: he asks before a copy is opened (review fix)
  await reset(); T.fake = { start: b => b.fork_ok ? { ok: true, mode: 'fork', tag: 'stub', name: 'Pelican Works', folder: F, session: '6e073de0-c822-47d0-91a4-8bf15f0fff23', pid: 0 } : { ok: true, mode: 'fork', needs_ok: true, tag: '', name: 'Pelican Works', folder: F, session: '6e073de0-c822-47d0-91a4-8bf15f0fff23', pid: 0 }, started: { known: true, linked: null, exited: null, waiting: false, age_s: 1 } };
  await send('tell Pelican Works carry on'); await nap(500);
  check('a copy: he says what is so and asks once', /^LUKE: Pelican Works is open in a window I can’t reach\. Send “Carry on” to a linked copy of it\?/.test(last()[0]) && !!pendingStart && !opening, last());

  // ---- 5. an answer for a project with nothing to reopen is not handed to an empty conversation
  await reset(); T.fake = { start: { ok: false, folder: null, message: 'it has no earlier conversation to reopen' } };
  await tellCommand('yes do that', 'Pelican Works', 'yes do that', true, { folder: F }); await nap(400);
  check('an answer asks for the conversation that asked (context: true)', (starts()[0] || {}).body && starts()[0].body.context === true, starts());
  check('… and says so when there is none', /has no earlier conversation I can reopen.*Nothing was sent\./.test(last()[0]), last());

  // ---- 6. it fails, or never links: he says so and keeps the message
  await reset(); fakeOpen('resume'); await send('tell Pelican Works run the tests'); await nap(300);
  heard('Luke, send it'); handleHeard('Luke, send it', false); await nap(300);
  T.fake.started.exited = { code: 1, secs: 2.1 }; await nap(2500);
  check('the window closed again: one honest line, nothing sent, the message kept', /^LUKE: Pelican Works didn’t open: Claude Code closed again as soon as it started\. I’ve kept your message\.$/.test(last()[0]) && sends().length === 0 && queuedTell && queuedTell.text === 'Run the tests', [last(), queuedTell]);
  T.channels = [{ ...linkedChan, connected_s: 1 }]; T.fake = null; channels = T.channels; checkQueuedTell(); await nap(300);
  check('it links after all: the kept message is offered, with the question', /^LUKE: Pelican Works is linked\. To Pelican Works: “Run the tests” Send it\?/.test(last()[0]) && pendingSend && sends().length === 0, last());
  await reset(); T.channels = []; T.fake = { start: { ok: false, folder: null, message: 'the terminal would not open (OSError)' } };
  await send('tell Pelican Works run the tests'); await nap(400);
  check('the terminal would not open: said, nothing sent', /^LUKE: Pelican Works wouldn’t open: the terminal would not open \(OSError\)\. Nothing was sent\.$/.test(last()[0]), last());

  // ---- 7. "Ask before sending" off
  S.askSend = false; T.channels = [linkedChan];
  const straight = async (name, fn, want) => { await reset(); await fn(); await nap(700); const asked = !!pendingSend, sent = sends().length;
    check(name, want === 'straight' ? (!asked && sent === 1 && /^LUKE: Sent to .*: “/.test(last()[0])) : (asked && sent === 0 && /Send it\?/.test(last()[0])), { asked, sent, last: last() }); };
  await straight('typed in one go: sent, and said back', () => send('tell Pelican Works yes, fix the clip'), 'straight');
  check('… what he says back names the words', /“Yes, fix the clip”$/.test(last()[0]), last());
  await straight('said with his name, heard cleanly: sent', () => { heard('Luke, tell Pelican Works yes fix the clip'); handleHeard('Luke, tell Pelican Works yes fix the clip', false); }, 'straight');
  await straight('the recogniser mended its text: he asks', () => { heard('Luke, tell Pelican Works yes fix the clip', { repaired: true }); handleHeard('Luke, tell Pelican Works yes fix the clip', false); }, 'ask');
  await straight('a learned correction was applied: he asks', () => { heard('Luke, tell Pelican Works yes fix the clip', { raw: 'Luke, tell pelican works yes fix the clap', fixed: [{ heard: 'clap', meant: 'clip' }] }); handleHeard('Luke, tell Pelican Works yes fix the clip', false); }, 'ask');
  await straight('said without his name (the few seconds after he speaks): he asks', () => { heard('tell Pelican Works yes fix the clip'); handleHeard('tell Pelican Works yes fix the clip', true); }, 'ask');
  await straight('said over his own voice: he asks', () => { heard('Luke, tell Pelican Works yes fix the clip'); overHim = true; try { handleHeard('Luke, tell Pelican Works yes fix the clip', true, true); } finally { overHim = false; } }, 'ask');
  await straight('words he cannot match to what was heard (joined halves): he asks', () => { heard('something else entirely'); handleHeard('Luke, tell Pelican Works yes fix the clip', false); }, 'ask');
  await straight('worded by the model, the project not named by you: he asks', async () => { turnInfo = { voice: false, fixed: false, barge: false, named: true, t: Date.now() }; await runActions([{ verb: 'tell', args: ['Pelican Works', 'go ahead with it'] }], 'tell it to go ahead', false, ''); }, 'ask');
  await straight('worded by the model in other words than yours, the project named by you: he asks', async () => { turnInfo = { voice: false, fixed: false, barge: false, named: true, t: Date.now() }; await runActions([{ verb: 'tell', args: ['Pelican Works', 'go ahead with it'] }], 'let pelican works know it can go ahead', false, '', turnInfo); }, 'ask');
  await straight('worded by the model in your own words, the project named by you: sent', async () => { turnInfo = { voice: false, fixed: false, barge: false, named: true, t: Date.now() }; await runActions([{ verb: 'tell', args: ['Pelican Works', 'go ahead with it'] }], 'let pelican works know it can go ahead with it', false, '', turnInfo); }, 'straight');
  await reset(); T.channels = []; fakeOpen('resume', 1200); await send('tell Pelican Works yes, fix the clip'); await nap(400);
  const l1 = last()[0]; await nap(3200);
  check('off, nothing linked: opens, waits for the link, sends, says back', /^LUKE: (Reopening|Bringing) Pelican Works[^“]*$/.test(l1) && sends().length === 1 && /^LUKE: Sent to .*: “Yes, fix the clip”$/.test(last()[0]), [l1, last()]);
  S.askSend = true;

  // ---- 8. "which one?" can be answered by voice
  const A = { id: 'chan-a', name: 'Pelican Works', cwd: 'D:\\LUKE\\eval\\handsfree_build\\scratch\\Alpha\\Pelican Works', connected_s: 300 }, B = { id: 'chan-b', name: 'Pelican Works', cwd: 'D:\\LUKE\\eval\\handsfree_build\\scratch\\Bravo\\Pelican Works', connected_s: 20 };
  T.channels = [A, B]; await reset(); await send('tell Pelican Works ship it'); await nap(500);
  check('two candidates: each is named in words, and he asks', /^LUKE: Two linked sessions are called Pelican Works\. The first is in .*Alpha.*, the second is in .*Bravo.*\. Which one\?/.test(last()[0]) && !!pendingPick && sends().length === 0, last());
  heard('Luke, the second one'); handleHeard('Luke, the second one', false); await nap(500);
  check('"the second one": that session, and still "Send it?"', pendingSend && pendingSend.id === 'chan-b' && !pendingPick && sends().length === 0, pendingSend && pendingSend.id);
  await reset(); await send('tell Pelican Works ship it'); await nap(400); await send('the one in Alpha'); await nap(400);
  check('"the one in Alpha": by the part of the folder only it has', pendingSend && pendingSend.id === 'chan-a', pendingSend && pendingSend.id);
  await reset(); await send('tell Pelican Works ship it'); await nap(400); await send('no, leave it'); await nap(400);
  check('"no": nothing sent, nothing pending', !pendingPick && !pendingSend && sends().length === 0 && /Nothing was sent/.test(last()[0]), last());
  check('pickIndex: ordinals, newest, and no guess', pickIndex('first', [A, B]) === 0 && pickIndex('number two please', [A, B]) === 1 && pickIndex('the newest', [A, B]) === 1 && pickIndex('the older one', [A, B]) === 0 && pickIndex('whichever', [A, B]) === -1 && pickIndex('the first or the second', [A, B]) === -1);
  check('a choice said over his voice without his name is held like a yes', (() => { pendingPick = { cands: [A, B], choose() {}, row: null }; const r = orderOverHim(null, 'the second one'); pendingPick = null; return r === false; })());

  // ---- 9. actions the model asks for
  T.channels = []; await reset(); fakeOpen('resume');
  await runActions([{ verb: 'resume_session', args: ['Pelican Works'] }, { verb: 'tell', args: ['Pelican Works', 'yes, fix the clip'] }], 'answer pelican works yes fix the clip', false, ''); await nap(500);
  check('open + tell from the model: one window, with the message', starts().length === 1 && /To Pelican Works: “Yes, fix the clip” Send it\?/.test(last()[0]), [starts().length, last()]);
  await reset(); fakeOpen('resume');
  await runActions([{ verb: 'resume_session', args: ['Pelican Works'] }], 'what is the weather like', true, 'Reopening Pelican Works first.'); await nap(300);
  check('an open your words did not ask for: nothing opens, and he takes his words back', starts().length === 0 && /^LUKE: I spoke too soon: Pelican Works isn’t open\.$/.test(last()[0]), [starts().length, last()]);
  await reset(); await runActions([], 'are you able to send that', true, 'Opening The Anchored first.'); await nap(300);
  check('"Opening …" with no action behind it: taken back', starts().length === 0 && /^LUKE: I spoke too soon: nothing has been opened\.$/.test(last()[0]), last());
  await reset(); const n0 = document.querySelectorAll('#log .msg').length; await runActions([], 'what is two plus two', true, 'Opening a bank account takes about a week, and it is worth doing early.'); await nap(300);
  check('an ordinary sentence that starts with "Opening": left alone', document.querySelectorAll('#log .msg').length === n0);
  await reset(); fakeOpen('resume'); await runActions([{ verb: 'start_session', args: ['Pelican Works'] }], 'open pelican works', true, ''); await nap(500);
  check('"open X" through start_session: its own conversation, not a new one', starts().length === 1 && starts()[0].body.fresh === false, starts()[0] && starts()[0].body);
  check('the old gate would have dropped an open asked for by "answer …"', !/\b(resume|continue|reopen|re-open|pick|back|session|carry on)\b/i.test('answer the anchored yes fix the shield bash clip') && DO_GATE.resume_session.test('answer the anchored yes fix the shield bash clip'));

  // ---- 10. the setting
  window.watchPickup = realPickup; S.askSend = saveAsk; saveSettings(); applySettingsUI(); T.fake = null; T.channels = null; await reset();
  check('the setting is in Settings, on by default for a new profile', document.getElementById('t-asksend').parentElement.textContent.trim() === 'Ask before sending to a session' && DEF.askSend === true);
  return out;
});
  return res.join(String.fromCharCode(10));
}
