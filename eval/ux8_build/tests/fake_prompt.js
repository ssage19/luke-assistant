// TEST ONLY. Stands in for Claude Code at a prompt: prints a saved screen, then records every key it receives to a
// file, for 40 seconds. Runs in a console window the test opened in its own scratch folder.
//   node fake_prompt.js <screen file> <keys log>
const fs = require('fs');
const [screenFile, keysLog] = process.argv.slice(2);
process.stdout.write('\x1b[2J\x1b[H' + fs.readFileSync(screenFile, 'utf8'));
fs.writeFileSync(keysLog, '');
if (process.stdin.isTTY) process.stdin.setRawMode(true);
process.stdin.on('data', d => { fs.appendFileSync(keysLog, JSON.stringify(d.toString('utf8')) + '\n'); });
setTimeout(() => process.exit(0), 40000);
