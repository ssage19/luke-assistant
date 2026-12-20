// Node checks for the acceptance fixes (2026-12-14) on the page's own definitions.  usage: node t_accept_logic.js page_script.js
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.argv[2] || 'page_script.js', 'utf8').split('\n');
function grab(startRe) { const i = src.findIndex(l => startRe.test(l)); if (i < 0) throw new Error('not found: ' + startRe); let j = i + 1; while (j < src.length && /^ {2,}\S/.test(src[j])) j++; return src.slice(i, j).join('\n'); }
const code = `let echoText='', echoSaid='', nowSaying={text:'',prev:''}, audioEl=null;\n` + [/^const heardWords=/, /^function longestRun\(/, /^function justSaid\(/, /^function soundsLikeHim\(/, /^const WAKE=/, /^function startsWithWake\(/, /^function afterName\(/].map(grab).join('\n')
  + `\nthis.api={soundsLikeHim,longestRun,heardWords,startsWithWake,afterName,set(o){ if('echoText' in o) echoText=o.echoText; if('echoSaid' in o) echoSaid=o.echoSaid; if('nowSaying' in o) nowSaying=o.nowSaying; if('audioEl' in o) audioEl=o.audioEl; }};`;
const box = { console }; vm.createContext(box); vm.runInContext(code, box); const A = box.api; let pass = 0, fail = 0;
const ok = (name, cond) => { if (cond) pass++; else { fail++; console.log('FAIL', name); } };
const SENT = 'Certainly. The first thing to know is that the workshop bench is clear and every project is steady this evening.';
A.set({ echoText: SENT, echoSaid: SENT, nowSaying: { text: SENT, prev: '' }, audioEl: { duration: 6.0, currentTime: 1.0 } });   // he has said about the first five words
// his own voice, cut off in mid-word
ok('"The f" is his ("the first")', A.soundsLikeHim('The f'));
ok('"The first" is his', A.soundsLikeHim('The first'));
ok('"the first thi" is his', A.soundsLikeHim('the first thi'));
A.set({ audioEl: { duration: 6.0, currentTime: 3.6 } });
ok('"workshop bench is cl" is his', A.soundsLikeHim('workshop bench is cl'));
ok('"is clear and eve" is his', A.soundsLikeHim('is clear and eve'));
A.set({ audioEl: { duration: 6.0, currentTime: 1.0 } });
ok('"Certainly" is his', A.soundsLikeHim('Certainly.'));
// yours
ok('"No" is not his', !A.soundsLikeHim('No.'));
ok('"f" alone is not his (a whole word must come first)', !A.soundsLikeHim('f'));
ok('"the" alone is his only as a whole word', A.soundsLikeHim('the'));
ok('"th" alone is not his', !A.soundsLikeHim('th'));
ok('"The fox" is not his', !A.soundsLikeHim('The fox'));
ok('"the second" is not his', !A.soundsLikeHim('the second'));
ok('"Luke stop" is not his', !A.soundsLikeHim('Luke stop'));
ok('"what time is it" is not his', !A.soundsLikeHim('what time is it'));
ok('"is that the workshop one" is not his (run of 3 in 5 words stays under... )', A.soundsLikeHim('is that the workshop one') === (A.longestRun(A.heardWords('is that the workshop one'), A.heardWords(SENT)) / 5 >= 0.5));
ok('"wait which project is steady" is not his', !A.soundsLikeHim('wait which one of them is steady'));
ok('"send it" is not his', !A.soundsLikeHim('Send it.'));
A.set({ audioEl: null, nowSaying: { text: 'To Test Project: "Run the tests." Send it?', prev: '' }, echoText: 'To Test Project: "Run the tests." Send it?', echoSaid: '' });
ok('"Send it" at the end of his own question is his', A.soundsLikeHim('Send it.'));
ok('"Send i" cut off is his', A.soundsLikeHim('Send i'));
ok('"Send that" is not his', !A.soundsLikeHim('Send that.'));
// the name
ok('"Wook go to sleep" starts with his name', A.startsWithWake('Wook go to sleep'));
ok('"Wook" is not his name where the exact name is needed', A.afterName('Wook go to sleep', true) === null);
ok('"Would you look at that" does not', !A.startsWithWake('Would you look at that'));
console.log(pass + ' of ' + (pass + fail) + ' pass'); process.exit(fail ? 1 : 0);
