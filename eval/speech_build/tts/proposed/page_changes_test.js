// node proposed\page_changes_test.js   — the two pure functions from page_changes.js, on sample text.
const fs = require('fs'), path = require('path');
const src = fs.readFileSync(path.join(__dirname, 'page_changes.js'), 'utf8');
const pick = name => { const i = src.indexOf('function ' + name + '('); let d = 0, j = src.indexOf('{', i);
  for (let k = j; k < src.length; k++) { if (src[k] === '{') d++; else if (src[k] === '}') { d--; if (!d) return src.slice(i, k + 1); } } };
const { speakPieces, forSpeech } = new Function(pick('speakPieces') + '\n' + pick('forSpeech') + '\nreturn {speakPieces, forSpeech};')();
let bad = 0;
const eq = (name, got, want) => { const ok = JSON.stringify(got) === JSON.stringify(want); if (!ok) bad++; console.log((ok ? 'ok   ' : 'FAIL ') + name + (ok ? '' : '\n   got  ' + JSON.stringify(got) + '\n   want ' + JSON.stringify(want))); };
eq('a reply the page worded is split at sentence ends',
  speakPieces('Nothing needs you right now, Mister Hale. Yarrow Panel is about halfway through its test run. Memory is two thirds full.'),
  ['Nothing needs you right now, Mister Hale.', 'Yarrow Panel is about halfway through its test run.', 'Memory is two thirds full.']);
eq('short sentences travel together', speakPieces('Understood. Nothing was sent.'), ['Understood. Nothing was sent.']);
eq('a short tail joins the piece before', speakPieces('Opening Stone Under Harbor now. On it.'), ['Opening Stone Under Harbor now. On it.']);
eq('numbers with points are not split', speakPieces('VRAM is at 2.4 of 15.9 GB right now. The GPU is at 46 degrees.'), ['VRAM is at 2.4 of 15.9 GB right now.', 'The GPU is at 46 degrees.']);
eq('a quoted question keeps its quote', speakPieces('To Yarrow Panel: “go ahead with the rebuild.” Send it?'), ['To Yarrow Panel: “go ahead with the rebuild.” Send it?']);
eq('one word', speakPieces('Here.'), ['Here.']);
eq('forSpeech keeps symbols for the server', forSpeech('It needs 5 > 3 -> done, in luke_server.py.'), 'It needs 5 > 3 -> done, in luke_server.py.');
eq('forSpeech ends list lines', forSpeech('Three things:\n1. Close the browser\n2. Restart the build\n- then tell me'), 'Three things: Close the browser. Restart the build. then tell me');
eq('forSpeech titles and code', forSpeech('Mr. Hale, see `README` and [the page](http://x).\n```py\nx=1\n```'), 'Mister Hale, see `README` and the page. code block omitted.');
console.log(bad ? bad + ' FAILED' : 'all pass'); process.exit(bad ? 1 : 0);
