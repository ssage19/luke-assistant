// Node test of the page's pure speech logic, run on definitions pulled out of the page script as it is on disk.
// usage: node t_page_logic.js page_script.js
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.argv[2] || 'page_script.js', 'utf8').split('\n');
function grab(startRe) {
  const i = src.findIndex(l => startRe.test(l)); if (i < 0) throw new Error('not found: ' + startRe);
  let j = i + 1; while (j < src.length && /^ {2,}\S/.test(src[j])) j++;
  return src.slice(i, j).join('\n');
}
const names = [/^const squash=/, /^function listMark\(/, /^function forSpeech\(/, /^const ENDS_ASKING=/, /^const askedNow=/, /^let SENT_SPLIT=/, /^function speakPieces\(/, /^const heardWords=/, /^function longestRun\(/,
  /^function justSaid\(/, /^function soundsLikeHim\(/, /^const NOISE_RE=/, /^const QUIET_RE=/, /^function orderOverHim\(/, /^const SLEEP_RE=/, /^const BRIEF_RE=/,
  /^const MODE_RE=/, /^const START_RE=/, /^const RESUME_RE=/, /^const START_YES=/, /^const SEND_YES=/, /^const CANCEL_RE=/, /^const NEG_RE=/, /^const says=/, /^const YES_RE=/,
  /^const LATER_RE=/, /^const REPLY_RE=/, /^const STOP_RE=/, /^function afterName\(/, /^const WAKE=/];
const code = `let SPEECH={}, echoText='', echoSaid='', nowSaying={text:'',prev:''}, audioEl=null, CFG={modes:{}}, pendingSend=null, pendingStart=null, pendingAccess=null, pendingAnswer=null;\n`
  + names.map(grab).join('\n')
  + `\nthis.api={forSpeech,speakPieces,soundsLikeHim,orderOverHim,NOISE_RE,afterName,STOP_RE,justSaid,
     set(o){ if('SPEECH' in o) SPEECH=o.SPEECH; if('echoText' in o) echoText=o.echoText; if('echoSaid' in o) echoSaid=o.echoSaid; if('nowSaying' in o) nowSaying=o.nowSaying; if('audioEl' in o) audioEl=o.audioEl;
       if('pendingSend' in o) pendingSend=o.pendingSend; if('pendingStart' in o) pendingStart=o.pendingStart; if('pendingAccess' in o) pendingAccess=o.pendingAccess; if('pendingAnswer' in o) pendingAnswer=o.pendingAnswer; }};`;
const box = { console }; vm.createContext(box); vm.runInContext(code, box);
const A = box.api; let pass = 0, fail = 0;
const ok = (name, cond, extra) => { if (cond) pass++; else { fail++; console.log('FAIL', name, extra === undefined ? '' : JSON.stringify(extra)); } };
const eq = (name, got, want) => ok(name, JSON.stringify(got) === JSON.stringify(want), { got, want });

// ---- forSpeech with the server's normaliser: symbols are left for it
A.set({ SPEECH: { normaliser: true } });
eq('underscore kept', A.forSpeech('The fix is in luke_server.py.'), 'The fix is in luke_server.py.');
eq('comparison kept', A.forSpeech('5 > 3 and a -> b'), '5 > 3 and a -> b');
eq('list', A.forSpeech('Steps:\n1. First item\n2. Second item\n- a bullet'), 'Steps: First item. Second item. a bullet');
eq('title', A.forSpeech('Good evening, Mr. Hale.'), 'Good evening, Mister Hale.');
eq('code block', A.forSpeech('Run this:\n```\nls -la\n```\nThen stop.'), 'Run this: code block omitted. Then stop.');
eq('link', A.forSpeech('See [the docs](http://x.y/z) now.'), 'See the docs now.');
eq('rule dropped', A.forSpeech('Above\n---\nBelow'), 'Above. Below');
eq('table rule dropped', A.forSpeech('| a | b |\n|---|---|\n| 1 | 2 |'), '| a | b |. | 1 | 2 |');
eq('trailing comma kept', A.forSpeech('Nothing needs you right now, '), 'Nothing needs you right now,');
eq('bold left for the server', A.forSpeech('**Done.** It is ready'), '**Done.** It is ready');
// ---- without it: exactly the earlier cleaning
A.set({ SPEECH: {} });
eq('old: underscore stripped', A.forSpeech('The fix is in luke_server.py.'), 'The fix is in luke server.py.');
eq('old: symbols stripped', A.forSpeech('**Done.** 5 > 3 - ok'), 'Done. 5 3 ok');
eq('old: line end is a space', A.forSpeech('one\ntwo'), 'one two');

// ---- speakPieces
eq('one short line', A.speakPieces('Going to sleep.'), ['Going to sleep.']);
eq('two sentences', A.speakPieces('Understood. Nothing was sent.'), ['Understood. Nothing was sent.']);
eq('three sentences', A.speakPieces('Stone Under Harbor has two questions for you. The first: “Should I keep the old save format?” Tell me when you are ready.'),
  ['Stone Under Harbor has two questions for you.', 'The first: “Should I keep the old save format?”', 'Tell me when you are ready.']);
eq('decimal not split', A.speakPieces('Memory is at 2.4 of 15.9 gigabytes right now. That is fine for today.'), ['Memory is at 2.4 of 15.9 gigabytes right now.', 'That is fine for today.']);
eq('short tail joins', A.speakPieces('To Yarrow Panel: “run the board checks again” Send it?'), ['To Yarrow Panel: “run the board checks again” Send it?']);
eq('short tail after a long piece', A.speakPieces('To Yarrow Panel: “run the board checks again, please.” Send it?'), ['To Yarrow Panel: “run the board checks again, please.” Send it?']);
eq('nothing lost', A.speakPieces('A b c. D e f. G h i. J k l. M n o. P q r. S t u. V w x.').join(' '), 'A b c. D e f. G h i. J k l. M n o. P q r. S t u. V w x.');
eq('empty', A.speakPieces(''), []);

// ---- soundsLikeHim
const reply = 'The graphics card is at 46°C and the build finished at 19:34. Stone Under Harbor is waiting on you. Send it?';
const said = 'The graphics card is at forty six degrees and the build finished at seven thirty four in the evening. Stone Under Harbor is waiting on you. Send it?';
A.set({ echoText: reply, echoSaid: '', nowSaying: { text: '', prev: '' } });
ok('screen words match', A.soundsLikeHim('the graphics card is at'));
ok('worded number does not match the screen text alone', !A.soundsLikeHim('forty six degrees and the'));
A.set({ echoSaid: said });
ok('worded number matches what was said', A.soundsLikeHim('forty six degrees and the'));
ok('your own sentence is not his', !A.soundsLikeHim('Luke, go to sleep'));
ok('your question is not his', !A.soundsLikeHim('what time is it'));
ok('nothing heard counts as his', A.soundsLikeHim('...'));
ok('two words, nothing being said', !A.soundsLikeHim('send it'));
// he is in the middle of the first sentence: "send it" has not been said yet
A.set({ nowSaying: { text: 'The graphics card is at forty six degrees and the build finished at seven thirty four in the evening.', prev: '' }, audioEl: { duration: 6, currentTime: 2 } });
ok('send it before he reaches it is yours', !A.soundsLikeHim('send it'));
ok('two words he just said are his', A.soundsLikeHim('graphics card'));
ok('one word he just said is his', A.soundsLikeHim('card'));
ok('a word he has not reached yet is yours', !A.soundsLikeHim('evening'));
// he has just said "Send it?"
A.set({ nowSaying: { text: 'Stone Under Harbor is waiting on you. Send it?', prev: 'x' }, audioEl: { duration: 3, currentTime: 2.9 } });
ok('send it right after his own Send it? is his', A.soundsLikeHim('Send it.'));
ok('yes is still yours', !A.soundsLikeHim('yes'));
A.set({ nowSaying: { text: 'I’m here and listening, tell me.', prev: '' }, audioEl: { duration: 2, currentTime: 2 }, echoText: 'I’m here and listening, tell me.', echoSaid: '' });
ok('curly apostrophe matches a straight one', A.soundsLikeHim("I'm here and listening"));

// ---- orderOverHim: (said after his name | null, body)
const ord = t => { const s = A.afterName(t, true); return A.orderOverHim(s, (s !== null ? s : t).trim()); };
A.set({ pendingSend: null, pendingStart: null, pendingAccess: null, pendingAnswer: null });
ok('Luke, go to sleep', ord('Luke, go to sleep.'));
ok('Luke, brief me', ord('Luke, brief me.'));
ok('Luke, what time is it', ord('Luke, what time is it?'));
ok('go to sleep without the name is not carried out over him', !ord('Go to sleep.'));
ok('brief me without the name is not carried out over him', !ord('Brief me.'));
ok('a lone Luke is not an order', !ord('Luke.'));
ok('send it with nothing open', !ord('Send it.'));
ok('yes with nothing open', !ord('Yes.'));
ok('wait with nothing open', !ord('Wait.'));
ok('hmm', !ord('Hmm.'));
ok('a few words without the name', !ord('what time is it'));
A.set({ pendingSend: { id: 1 } });
ok('send it with a message open needs his name over him', !ord('Send it.'));
ok('Luke, send it with a message open', ord('Luke, send it.'));
ok('yes with a message open needs his name over him', !ord('Yes.'));
ok('Luke, yes with a message open', ord('Luke, yes.'));
ok('no with a message open', ord('No.'));
ok('cancel with a message open', ord('Cancel.'));
ok('wait with a message open still means be quiet', !ord('Wait.'));
ok('hold on with a message open still means be quiet', !ord('Hold on.'));
ok('hmm with a message open', !ord('Hmm.'));
ok('other words with a message open', !ord('What about it'));
A.set({ pendingSend: null, pendingAnswer: { id: 1 } });
ok('later with a question open', ord('Later.'));
ok('yes with a question open', ord('Yes.'));
ok('not now with a question open', ord('Not now.'));
A.set({ pendingAnswer: null, pendingStart: { id: 1 } });
ok('go ahead with a start open needs his name over him', !ord('Go ahead.'));
ok('ok never mind with a start open is a no', ord('Ok, never mind.'));
A.set({ pendingStart: null, pendingAccess: { path: 'x' } });
ok('yes with a folder question open needs his name over him', !ord('Yes.'));
ok('no with a folder question open', ord('No.'));
A.set({ pendingAccess: null });

// ---- noises carry on; real words do not count as noise
for (const n of ['Hmm.', 'Uh', 'Um', 'Ooh.', 'Mm-hmm.', 'Oh.', 'Ah.', 'The', 'Uh, um.']) ok('noise: ' + n, A.NOISE_RE.test(n));
for (const n of ['Wait.', 'Stop.', 'No.', 'Yes.', 'Send it.', 'Hang on.', 'Luke.', 'France.', 'Go to sleep.', 'What?', 'Okay.', 'Sorry?', "I'm sorry."]) ok('not noise: ' + n, !A.NOISE_RE.test(n));

console.log(`${pass} passed, ${fail} failed`); process.exit(fail ? 1 : 0);
