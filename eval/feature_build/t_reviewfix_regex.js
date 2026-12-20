// Checks the page's own confirmation and matching rules, taken from the extracted page script (page_script.js).
//   node D:\LUKE\eval\feature_build\t_reviewfix_regex.js
const fs = require('fs'), path = require('path');
const src = fs.readFileSync(path.join(__dirname, 'page_script.js'), 'utf8').split('\n');
const line = p => { const l = src.find(x => x.startsWith(p)); if (!l) throw new Error('not found: ' + p); return l; };
const a = src.findIndex(x => x.startsWith('function mentions(')), b = src.findIndex(x => x.startsWith('const normPath'));
const code = [line('const squash='), src.slice(a, b).join('\n'), line('const SEND_YES='), line('const CANCEL_RE='), line('const NEG_RE='), line('const says='),
  line('const REPLY_RE='), line('const YES_RE='), line('const START_YES='), line('const LATER_RE='), line('const LOOK_FILES='), line('const LOOK_STAND='), line('const STRONG_FILE='),
  'return {squash, mentions, SEND_YES, CANCEL_RE, NEG_RE, says, REPLY_RE, YES_RE, START_YES, LATER_RE, LOOK_FILES, LOOK_STAND, STRONG_FILE};'].join('\n');
const P = new Function(code)();
let bad = 0, n = 0;
const check = (name, ok, ev) => { n++; if (!ok) bad++; console.log((ok ? 'PASS  ' : 'FAIL  ') + name + (ev !== undefined ? '  -- ' + JSON.stringify(ev) : '')); };

// what counts as "send it"
for (const t of ['yes', 'Yes.', 'send it', 'Send it.', 'Yes, send it.', 'ok', 'Okay, send it', 'go ahead', 'yeah', 'sure', 'do it', 'send it please', 'Yes please', 'confirmed', 'Luke, send it'.replace(/^Luke, /, '')])
  check('send: "' + t + '" confirms', P.SEND_YES.test(t) && !P.CANCEL_RE.test(t));
for (const t of ['ok never mind', 'Okay, cancel that', 'yeah no', 'ok wait', 'OK what did it say', 'yes but change the last word', 'sure, after lunch', 'please', 'thanks', 'send it to the other one instead', 'ok so the thing is', 'yeah I was talking to someone else'])
  check('send: "' + t + '" does not confirm', !P.SEND_YES.test(t));
for (const t of ['no', 'No.', 'nope', 'cancel', 'never mind', 'ok never mind', 'Okay, cancel that', 'yeah no', 'ok wait', 'hang on', 'don’t', "don't send that", 'not yet', 'actually, no'])
  check('cancel: "' + t + '"', P.CANCEL_RE.test(t));
// start / allow: a yes with a "no" or a question inside it is not a yes
for (const t of ['yes', 'yes, go ahead', 'sure, why not', 'ok', 'start it', 'please do'])
  check('start: "' + t + '" confirms', P.says(P.START_YES, t));
for (const t of ['ok never mind', 'okay cancel that', 'yeah no', 'ok wait', 'ok what does it do', 'yes?'])
  check('start/allow: "' + t + '" does not confirm', !P.says(P.START_YES, t) && !P.says(P.YES_RE, t));
check('allow: "yes, you may read it" confirms', P.says(P.YES_RE, 'yes, you may read it'));
// after an unprompted notice: what reads as a reply
for (const t of ['Yes, go ahead and remove them', 'no, keep them', 'option two', 'the second one', 'the white one', 'go with the cache', 'use the database', 'both', 'tell it to wait for me', 'ok do that'])
  check('reply: "' + t + '"', P.REPLY_RE.test(t));
for (const t of ['how is the GPU doing', 'Read the README in ORRIN', 'what time is it', 'is the model loaded?', 'brief me', 'open the pod bay doors', 'I was thinking about lunch', 'hang on'])
  check('not a reply: "' + t + '"', !P.REPLY_RE.test(t));
// project names as whole words
const names = ['ORRIN', 'ARIA', 'atlas', 'Yarrow Panel', 'OspreyBayModels', 'Stone-Under-Harbor'];
const hit = t => names.filter(x => P.mentions(t, x));
check('"the important changes" names no project', hit('What are the important changes in the last commit?').length === 0, hit('What are the important changes in the last commit?'));
check('"variable naming" names no project', hit('What changed in the variable naming rules?').length === 0);
check('"what changed in ORRIN lately" names ORRIN', JSON.stringify(hit('what changed in ORRIN lately?')) === '["ORRIN"]');
check('"yarrow panel" and "Yarrow-Panel\'s" name Yarrow Panel', hit('how is yarrow panel doing').includes('Yarrow Panel') && hit("what's new in Yarrow-Panel's repo").includes('Yarrow Panel'));
check('"osprey bay models" names OspreyBayModels', hit('where does osprey bay models stand').includes('OspreyBayModels'));
check('"stone under harbor" names Stone-Under-Harbor', hit('any commits in stone under harbor?').includes('Stone-Under-Harbor'));
check('a three-letter name is never matched', !P.mentions('look at the app folder', 'app'));
console.log(`\n${n - bad} of ${n} passed`);
process.exit(bad ? 1 : 0);
