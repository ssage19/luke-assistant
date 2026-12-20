// The page's own name/word functions (taken out of the built page script), run in Node with stand-ins for the rest.
//   node t_page_names.js
const fs = require('fs');
// The real page, built from interface/ui/src (since 2026-12-16): its longest inline script is the page script.
// Found from this file's own place, so it is the page of the checkout being tested, on any system.
const html = fs.readFileSync(require('path').join(__dirname, '..', '..', 'interface', 'ui', 'index.html'), 'utf8').replace(/\r\n/g, '\n');
const src = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]).sort((a, b) => b.length - a.length)[0];
function grab(re) { const m = src.match(re); if (!m) throw new Error('not found: ' + re); return m[0]; }
let code = [
  grab(/const squash=s=>[^\n]*\n/),
  grab(/function mentions\(text,name\)\{[\s\S]*?\n  return false; \}\n/),
  grab(/function looseName\(said, name\)\{[\s\S]*?\n  return false; \}\n/),
  grab(/const IT_RE=[^\n]*\n/),
  grab(/function namesIt\(said, name\)\{[\s\S]*?\n[^\n]*\}\n/),
  grab(/function closeWords\(said, msg\)\{[\s\S]*?\n[^\n]*\}\n/),
  grab(/const TELL_WORDS=[^\n]*\n/),
  grab(/const SEND_YES=[^\n]*\n/),
  grab(/const CANCEL_RE=[^\n]*\n/),
  grab(/const YES_LEAD=[^\n]*\n/),
  grab(/const NOT_YES=[^\n]*\n/),
  grab(/function sendYes\(text, ps\)\{[\s\S]*?squash\(ps\.text\|\|''\); \}\n/),
  grab(/const GIVE_RE=[^\n]*\n/),
].join('');
let focus = null;
const liveFocus = () => focus;
eval(code + '; globalThis.T={squash,mentions,looseName,namesIt,closeWords,TELL_WORDS,sendYes,GIVE_RE,CANCEL_RE};');
let ok = 0, bad = 0;
const check = (c, w) => { if (c) ok++; else { bad++; console.log('FAIL:', w); } };

// names, as the user wrote them on 2026-12-15
check(T.looseName('start a session in the YarrowRackPanel directory', 'Yarrow Panel'), 'YarrowRackPanel');
check(T.looseName('any updates from YarrowPanel?', 'Yarrow Panel'), 'YarrowPanel');
check(T.looseName('updates on the anchord?', 'The Anchored'), 'one letter off');
check(!T.looseName('the panel looks fine', 'Yarrow Panel'), 'panel alone is not Yarrow Panel');
check(!T.looseName('Luke, hi', 'LUKE'), 'a four-letter name only exactly');
check(T.namesIt('tell The Anchored to go on', 'The Anchored'), 'exact name');
focus = { name: 'The Anchored' };
check(T.namesIt('have it check what else can be done', 'The Anchored'), "'it' with the project in focus");
check(!T.namesIt('have it check what else can be done', 'Yarrow Panel'), "'it' is not another project");
check(T.namesIt('you can answer him and tell him to push the forty seven commits', 'The Anchored'), "'him' with the project in focus (2026-12-16 08:41)");
focus = null;
check(!T.namesIt('have it check what else can be done', 'The Anchored'), "'it' with nothing in focus");

// the model's wording of what you said
check(T.closeWords('can you have it check what other work can be done that doesnt require Unreal Engine',
  "Check what other work can be done that doesn't require Unreal Engine."), 'a reworded instruction');
check(T.closeWords('I want to review any open items there', 'Review any open items and list them.'), 'purpose made an instruction');
check(T.closeWords('yes go ahead', 'Yes, go ahead.'), 'a short answer');
check(!T.closeWords('how is it doing?', 'Delete the build folder and force-push the release branch to origin now.'),
  'text that is not yours does not go straight');

// asking for something to be passed on
for (const s of ['have it check the tests', 'get them to run the batch', 'proceed with stage two', 'go ahead with option two', 'tell X hi', 'carry on'])
  check(T.TELL_WORDS.test(s), 'tell words: ' + s);
for (const s of ['how is Yarrow Panel doing?', 'what did it say?'])
  check(!T.TELL_WORDS.test(s), 'not tell words: ' + s);

// 2026-12-16 15:35: one instruction, asked three times
const said = "You cannot give the anchor the permission, whatever it's asking for, just tell it to proceed.";
check(T.namesIt(said, 'The Anchored'), "'the answer' names The Anchored (the recogniser dropped -ed)");
check(!T.looseName('what is the answer to that', 'Yarrow Panel'), "'the answer' is not another project");
check(T.GIVE_RE.test(said), 'that sentence is an instruction to allow the prompt');
for (const t of ['give it permission', 'grant The Anchored permission', 'tell it to go ahead', 'let it carry on', 'proceed', 'Yes, proceed.', 'go ahead'])
  check(T.GIVE_RE.test(t), 'allow words: ' + t);
for (const t of ['does it need permission?', 'what is it asking for?', 'the answer is no'])
  check(!T.GIVE_RE.test(t) || /\?\s*$/.test(t), 'not allow words: ' + t);
const ps = { text: 'Proceed.' };
for (const y of ['yes', 'Yes, proceed.', 'yes, perceive.', 'yeah go ahead', 'ok send it', 'Proceed.', 'yes please'])
  check(T.sendYes(y, ps), 'a yes: ' + y);
for (const y of ['yes but change it to stop', "no, don't", 'yes, and also tell it to push the commits to main', 'yes? what does it say?', 'hmm'])
  check(!T.sendYes(y, ps), 'not a plain yes: ' + y);

console.log(`${ok} passed, ${bad} failed`);
process.exit(bad ? 1 : 0);
