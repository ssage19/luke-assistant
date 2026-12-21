// Check 2b follow-up (2026-12-21): a notice the page says (a fired reminder, "X is asking", a usage line: history
// entries with note:1) is not copied to the phone as a Luke line; the server already puts each in the feed as its own
// event. Runs the built page's own phoneLines() in Node with a fake history and a recording phoneApi.
//   node t_notice_phone.js
const fs = require('fs');
const path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', '..', '..', 'interface', 'ui', 'index.html'), 'utf8').replace(/\r\n/g, '\n');
const src = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]).sort((a, b) => b.length - a.length)[0];
const m = src.match(/function phoneLines\(\)\{[\s\S]*?phoneApi\('\/phonelink\/lines',\{items:out\.slice\(-20\)\}\); \}\n/);
if (!m) { console.log('FAIL phoneLines not found in the built page'); process.exit(1); }
const posted = [];
const PH = { paired: 1, postedT: 0 };
const phoneApi = (route, body) => posted.push(body);
const history = [
  { role: 'user', content: 'what time is it?', t: 1000 },
  { role: 'assistant', content: 'Ten past one.', t: 1001 },
  { role: 'assistant', content: 'Reminder: check the oven.', t: 1002, note: 1 },
  { role: 'assistant', content: 'Heron Yard is asking you something.', t: 1003, note: 1 },
  { role: 'assistant', content: 'from the phone', t: 1004, ph: 1 },
];
eval(m[0]);
phoneLines();
let ok = 0, bad = 0;
function check(c, what) { if (c) ok++; else bad++; console.log((c ? 'ok   ' : 'FAIL ') + what); }
const texts = posted.length ? posted[0].items.map(i => i.text) : [];
check(texts.includes('what time is it?') && texts.includes('Ten past one.'), 'the conversation still goes to the phone');
check(!texts.some(t => /Reminder|asking/.test(t)), 'notices (note:1) are not copied as Luke lines');
check(!texts.includes('from the phone'), 'lines from the phone are not sent back');
console.log(`${ok} passed, ${bad} failed`);
process.exit(bad ? 1 : 0);
