// Node checks for the review fixes (2026-12-14), run on definitions pulled out of the page script as it is on disk.
// usage: node t_review_logic.js page_script.js
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.argv[2] || 'page_script.js', 'utf8').split('\n');
function grab(startRe) {
  const i = src.findIndex(l => startRe.test(l)); if (i < 0) throw new Error('not found: ' + startRe);
  let j = i + 1; while (j < src.length && /^ {2,}\S/.test(src[j])) j++;
  return src.slice(i, j).join('\n');
}
const names = [/^const squash=/, /^function listMark\(/, /^function forSpeech\(/, /^const heardWords=/, /^function longestRun\(/, /^function justSaid\(/, /^function soundsLikeHim\(/,
  /^const NOISE_RE=/, /^const ENDS_ASKING=/, /^const askedNow=/, /^const QUIET_RE=/, /^function orderOverHim\(/, /^function dropHisLead\(/, /^const DANGLING_RE=/, /^function unfinished\(/,
  /^const TO_SLEEP_RE=/, /^const SLEEP_RE=/, /^const BRIEF_RE=/, /^const MODE_RE=/, /^const START_RE=/, /^const RESUME_RE=/, /^const START_YES=/, /^const SEND_YES=/, /^const CANCEL_RE=/,
  /^const NEG_RE=/, /^const says=/, /^const YES_RE=/, /^const LATER_RE=/, /^const REPLY_RE=/, /^const STOP_RE=/, /^function afterName\(/, /^const WAKE=/, /^const REMEMBER_RE=/,
  /^const STANDS_ALONE_RE=/, /^const JOINS_RE=/, /^function voiceLabel\(/];
const code = `let SPEECH={normaliser:true}, echoText='', echoSaid='', nowSaying={text:'',prev:''}, audioEl=null, CFG={modes:[{key:'fast'},{key:'deep'},{key:'claude'}]}, pendingSend=null, pendingStart=null, pendingAccess=null, pendingAnswer=null;\n`
  + names.map(grab).join('\n')
  + `\nthis.api={forSpeech,soundsLikeHim,orderOverHim,dropHisLead,unfinished,voiceLabel,NOISE_RE,QUIET_RE,afterName,STOP_RE,SEND_YES,START_YES,YES_RE,CANCEL_RE,MODE_RE,SLEEP_RE,TO_SLEEP_RE,STANDS_ALONE_RE,JOINS_RE,DANGLING_RE,says,heardWords,askedNow,
     set(o){ if('echoText' in o) echoText=o.echoText; if('echoSaid' in o) echoSaid=o.echoSaid; if('nowSaying' in o) nowSaying=o.nowSaying; if('audioEl' in o) audioEl=o.audioEl;
       if('pendingSend' in o) pendingSend=o.pendingSend; if('pendingStart' in o) pendingStart=o.pendingStart; if('pendingAccess' in o) pendingAccess=o.pendingAccess; if('pendingAnswer' in o) pendingAnswer=o.pendingAnswer; },
     get(){ return {pendingSend,pendingStart,pendingAccess,CFG}; }};`;
const box = { console }; vm.createContext(box); vm.runInContext(code, box);
const A = box.api; let pass = 0, fail = 0;
const ok = (name, cond, extra) => { if (cond) pass++; else { fail++; console.log('FAIL', name, extra === undefined ? '' : JSON.stringify(extra)); } };
const eq = (name, got, want) => ok(name, JSON.stringify(got) === JSON.stringify(want), { got, want });

// The decision the barge branch of transcribeUtterance makes, restated from its lines (kept in step by hand; the
// browser run exercises the real branch). -> 'release' | 'hold-yes' | 'quiet' | 'turn'
function decide(text, v, spoke, audible = true) {
  if (audible) text = A.dropHisLead(text);
  if (v < 22 && audible && !A.STOP_RE.test(text.trim()) && A.soundsLikeHim(text)) return 'release';
  const said = A.afterName(text, true), body = (said !== null ? said : text).trim().replace(/’/g, "'");
  const order = A.orderOverHim(said, body), P = A.get();
  if (v < 8 && said === null && !order) return 'release';
  const yes = said === null && !A.CANCEL_RE.test(body) && !!((P.pendingSend && A.SEND_YES.test(body)) || (P.pendingStart && A.says(A.START_YES, body)) || (P.pendingAccess && A.says(A.YES_RE, body)));
  const guarded = yes || (said === null && A.MODE_RE.test(body));
  const W = A.heardWords(body).length;
  const sentence = !guarded && !A.QUIET_RE.test(body) && !A.NOISE_RE.test(body) && !(audible && A.soundsLikeHim(body))
    && ((W >= 3 && spoke >= 16) || (W === 2 && spoke >= 19 && /^(?:what|which|who|where|when|why|how|and|no|not|but)\b/i.test(body)));
  if (guarded || (v < 25 && !A.STOP_RE.test(body) && !order && !sentence)) {
    if (!guarded && said === null && A.NOISE_RE.test(body)) return 'release';
    return yes ? 'hold-yes' : 'quiet';
  }
  return 'turn';
}

// ---- 1. a yes heard while he is still asking confirms nothing -------------------------------------------------
const Q = 'To Yarrow Panel: “run the board checks again” Send it?';
A.set({ pendingSend: { id: 1 }, echoText: Q, echoSaid: Q, nowSaying: { text: Q, prev: '' }, audioEl: { duration: 4, currentTime: 2.2 } });
for (const t of ['Yeah.', 'Okay.', 'Yes', 'Sure.', 'Go ahead.', 'Do it', 'Send it.', 'Send that.', 'Yeah, send it.', 'Sure thing.', "That's right."])
  for (const [v, spoke] of [[9, 9], [20, 22], [40, 45]]) eq(`send open, mid-question, "${t}" (${v} loud blocks) is held`, decide(t, v, spoke), 'hold-yes');
A.set({ audioEl: { duration: 4, currentTime: 3.95 } });           // he has just said "Send it?"
eq('his own "Send it." heard back: he carries on', decide('Send it.', 12, 12), 'release');
eq('a near miss of his own question is held, not sent', decide('Send that.', 12, 12), 'hold-yes');
eq('"Yeah, send it." is held, not sent', decide('Yeah, send it.', 26, 30), 'hold-yes');
eq('no is taken at once', decide('No.', 9, 9), 'turn');
eq('cancel is taken at once', decide("No, don't send it.", 20, 24), 'turn');
eq('Luke, yes is taken', decide('Luke, yes.', 14, 16), 'turn');
eq('Luke, send it is taken', decide('Luke, send it.', 9, 12), 'turn');
A.set({ pendingSend: null, pendingStart: { id: 1 }, nowSaying: { text: 'Shall I open a session in Yarrow Panel?', prev: '' }, echoText: 'Shall I open a session in Yarrow Panel?', audioEl: { duration: 3, currentTime: 1 } });
for (const t of ['Yes', 'Open it', 'Start', 'Go ahead.', 'Yes please do']) eq(`start open, "${t}" is held`, decide(t, 12, 14), 'hold-yes');
eq('start open, no', decide('No.', 9, 9), 'turn');
A.set({ pendingStart: null, pendingAccess: { path: 'x' } });
for (const t of ['Yes', 'Sure', 'Go ahead', 'Allow it', 'Yes, you may read it']) eq(`folder question open, "${t}" is held`, decide(t, 30, 40), 'hold-yes');
eq('folder question open, Luke, yes', decide('Luke, yes', 12, 14), 'turn');
A.set({ pendingAccess: null });

// ---- 3. sleep, briefing, modes need his name over him --------------------------------------------------------------
A.set({ nowSaying: { text: 'The build finished a moment ago and nothing is waiting on you.', prev: '' }, echoText: 'The build finished a moment ago and nothing is waiting on you.', echoSaid: '', audioEl: { duration: 4, currentTime: 1 } });
for (const t of ['Good night.', 'Goodnight', 'Sleep now', 'Deep mode.', 'Fast mode', 'Brief me']) eq(`unnamed "${t}" over him only quietens him`, decide(t, 18, 20), 'quiet');
for (const t of ['Switch to deep mode.', 'Please use the fast model.', 'Change to the deep mode']) eq(`unnamed long "${t}" over him is never carried out`, decide(t, 40, 45), 'quiet');
for (const t of ['Luke, good night.', 'Luke, deep mode.', 'Luke, brief me', 'Luke, go to sleep']) eq(`"${t}" is taken`, decide(t, 16, 18), 'turn');

// ---- 9. a short question or correction over him is kept --------------------------------------------------------------
for (const t of ['what time is it', 'no, I meant the other one', 'and what about tomorrow?', 'which one?', 'and tomorrow?']) eq(`"${t}" over him is a turn`, decide(t, 14, 24), 'turn');
eq('one word only quietens him', decide('France.', 12, 14), 'quiet');
eq('two plain words only quieten him', decide('yeah fine', 12, 20), 'quiet');
eq('wait a second please still means be quiet', decide('wait a second please', 20, 26), 'quiet');
eq('a hum lets him carry on', decide('Hmm.', 10, 10), 'release');
eq('"Sorry?" stops him now', decide('Sorry?', 10, 12), 'quiet');
eq('his own sentence heard back is not a turn', decide('the build finished a moment ago', 18, 30), 'release');
eq('his own words, 22+ loud blocks, still not a turn', decide('finished a moment ago and nothing', 23, 30), 'quiet');
eq('three words in a tenth of a second are not believed', decide('what is it', 9, 6), 'quiet');

// ---- 13. yes to a question the model worded ------------------------------------------------------------------------------
A.set({ nowSaying: { text: 'Want me to open the newer one?', prev: '' }, echoText: 'There are two. Want me to open the newer one?', audioEl: { duration: 2, currentTime: 1.0 } });
eq('yes to his question is a turn', decide('Yes.', 6, 7), 'turn');
eq('no to his question is a turn', decide('No.', 6, 7), 'turn');
eq('the second one', decide('The second one.', 12, 16), 'turn');
A.set({ nowSaying: { text: 'It is seven forty two.', prev: '' }, echoText: 'It is 7:42.' });
eq('yes when nothing was asked: he carries on (too short) ', decide('Yes.', 6, 7), 'release');
eq('yes when nothing was asked: quiet', decide('Yes.', 10, 11), 'quiet');

// ---- 15. his name alone, and the first word of an interruption ----------------------------------------------------------
eq('"Luke" from 5 loud blocks stops him', decide('Luke.', 5, 8), 'quiet');
eq('"Luke, go to sleep" from 7 loud blocks', decide('Luke, go to sleep', 7, 20), 'turn');
eq('5 loud blocks of anything else: he carries on', decide('France.', 6, 8), 'release');
A.set({ nowSaying: { text: 'The board checks passed and the panel is ready.', prev: '' }, audioEl: { duration: 3, currentTime: 3 } });
eq('his last words are taken off the front', A.dropHisLead('is ready Luke, go to sleep'), 'Luke, go to sleep');
eq('nothing of his in front: untouched', A.dropHisLead('Luke, go to sleep'), 'Luke, go to sleep');
eq('never the whole transcript', A.dropHisLead('ready'), 'ready');

// ---- 2. forSpeech: a leading number ----------------------------------------------------------------------------------------
eq('42. is said', A.forSpeech('42. That is the answer, Mr. Hale.'), '42. That is the answer, Mister Hale.');
eq('a list', A.forSpeech('Steps:\n1. First item\n2. Second item\n3. Third'), 'Steps: First item. Second item. Third');
eq('a piece of a list, with the reply so far', A.forSpeech('2. Second item', 'Steps:\n1. First item\n2. Second item'), 'Second item');
eq('a piece that is not a list', A.forSpeech(' 42. Nothing else.', 'The total is here. 42. Nothing else.'), '42. Nothing else.');
eq('7) kept', A.forSpeech('7) is the one I would pick.'), '7) is the one I would pick.');
eq('bullets go', A.forSpeech('- one\n- two'), 'one. two');

// ---- 12. a request that stops mid-sentence ------------------------------------------------------------------------------------
for (const t of ["Luke, what's the temperature of the", 'Luke, remember that the dentist', 'Luke, open the notes for.', 'Luke, tell me about the']) ok('unfinished: ' + t, A.unfinished(t));
for (const t of ['Luke, what time is it?', 'Luke, go to sleep.', 'Luke, brief me', "Luke, what's that for?", 'Luke.']) ok('finished: ' + t, !A.unfinished(t));

// ---- 16. "go to sleep" that lost its name; 19. what is joined ------------------------------------------------------------------
for (const t of ['goes to sleep', 'Go to sleep.', 'sleep now']) ok('unnamed sleep is carried out when idle: ' + t, A.TO_SLEEP_RE.test(t));
for (const t of ['Good night.', 'time to sleep already?', 'I want to go to sleep early']) ok('not taken for sleep: ' + t, !A.TO_SLEEP_RE.test(t));
const joins = (prev, rest) => A.DANGLING_RE.test(prev) || A.JOINS_RE.test(rest) || !A.STANDS_ALONE_RE.test(rest);
ok('a new question is sent alone', !joins("what's the weather tomorrow", 'what time is my first meeting?'));
ok('a correction is joined', joins("what's the weather tomorrow", 'no, I meant the other one'));
ok('the rest of a sentence is joined', joins("what's the temperature of the", 'graphics card'));
ok('a dangling first half joins anything', joins('tell me the name of the', 'what do you call it'));
ok('in Paris is joined', joins("what's the weather tomorrow", 'in Paris'));

// ---- 17. names in Settings; yes lists ----------------------------------------------------------------------------------------------
eq('blend label', A.voiceLabel('kokoro-george+daniel (British blend)'), 'George and Daniel (British)');
eq('stock label unchanged', A.voiceLabel('kokoro-george (British)'), 'kokoro · george (British)');
eq('piper label unchanged', A.voiceLabel('en_GB-alan-medium'), 'alan · medium');
for (const t of ['sure thing', "yep, that's right", 'correct', 'yes please', 'send it']) ok('send yes: ' + t, A.SEND_YES.test(t));
for (const t of ['is that right', 'what', 'correct it first', 'right']) ok('not a send yes: ' + t, !A.SEND_YES.test(t));

console.log(`${pass} passed, ${fail} failed`); process.exit(fail ? 1 : 0);
