// The built page's scripts parse (a missing bracket in one src\js file would otherwise only show in a browser).
//   node tests/page_syntax.js
const fs = require('fs'), path = require('path');
const page = path.join(__dirname, '..', 'interface', 'ui', 'index.html');
const html = fs.readFileSync(page, 'utf8');
const scripts = [...html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)].map(m => m[1]);
let ok = 0, bad = 0;
scripts.forEach((s, i) => {
  try { new Function(s); ok++; }
  catch (e) { bad++; console.log(`FAIL script ${i + 1}: ${e.message}`); }
});
if (!scripts.length) { bad++; console.log('FAIL no inline script found'); }
console.log(`${ok} passed, ${bad} failed`);
process.exit(bad ? 1 : 0);
