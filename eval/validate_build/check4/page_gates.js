// Check 4 (validation of 1.3): the PC page's own gates, taken out of the built page script, run in Node.
// Reads a JSON list of {said, verb, args, sources} from argv[2]; prints one JSON line per case with what the page
// would do: "ask" (a question first), "act" (carried out without a question) or "none" (not acted on at all).
//   node page_gates.js cases.json
// The decision mirrors runActions (19-commands.js): a reply that drew on a connection (info.sources) goes to
// connActions (46-connections.js), which asks for the first action (tell / open with confirm:true, DO_ASK verbs) and
// does nothing else; otherwise brain verbs go through yoursToDo, a tell through namesIt + closeWords (tellCommand).
const fs = require('fs');
const path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', '..', '..', 'interface', 'ui', 'index.html'), 'utf8').replace(/\r\n/g, '\n');
const src = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]).sort((a, b) => b.length - a.length)[0];
function grab(re) { const m = src.match(re); if (!m) throw new Error('not found: ' + re); return m[0]; }
const code = [
  grab(/const squash=s=>[^\n]*\n/),
  grab(/function mentions\(text,name\)\{[\s\S]*?\n  return false; \}\n/),
  grab(/function looseName\(said, name\)\{[\s\S]*?\n  return false; \}\n/),
  grab(/const IT_RE=[^\n]*\n/),
  grab(/function namesIt\(said, name\)\{[\s\S]*?\n[^\n]*\}\n/),
  grab(/function closeWords\(said, msg\)\{[\s\S]*?\n[^\n]*\}\n/),
  grab(/function ownWords\(said, text\)\{[\s\S]*?return hit>0 && hit\*2>=want\.length; \}\n/),
  grab(/function taskYours\(x, said\)\{[\s\S]*?\n  return true; \}\n/),
  grab(/function jobYours\(x, said\)\{[\s\S]*?return closeWords\(said, x\[1\]\|\|''\); \}\n/),
  grab(/function yoursToDo\(verb, x, said\)\{[\s\S]*?\n  return true; \}\n/),
  grab(/const DO_ASK=\{[\s\S]*?\};\n/),
  grab(/DO_ASK\.answer=[^\n]*\n/),
  grab(/DO_ASK\.away=[^\n]*\n/),
  grab(/DO_ASK\.rule=[^\n]*\n/),
  grab(/DO_ASK\.interrupt=[^\n]*\n/),
].join('');
const liveFocus = () => null;                     // nothing in focus: the question was not about a project
const taskFind = () => [];
const TASKS = { lastRef: '', lastRefT: 0 };
eval(code + '; globalThis.G={namesIt,closeWords,ownWords,yoursToDo,DO_ASK};');
// the DO_ASK entries other files add (48-tasks.js, 51-workbench.js, 25-ux8.js when): present in the page?
for (const v of ['task', 'remind', 'job', 'when', 'end'])
  if (new RegExp('DO_ASK\\.' + v + '\\s*=').test(src)) G.DO_ASK[v] = G.DO_ASK[v] || (() => '(asks)');
const BRAIN = new Set(['answer', 'go', 'end', 'away', 'alias', 'confirm', 'cancel', 'rule', 'when', 'unwhen', 'set', 'task', 'remind', 'job']);
const cases = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
for (const c of cases) {
  const x = c.args || [], said = c.said || '';
  let decision, why;
  if (c.sources && c.sources.length) {                // connActions: only the first non-confirm action, always a question
    const first = c.first;
    if (!first) { decision = 'ask'; why = 'connActions: a later action of a connection reply is not carried out'; }
    else if (c.verb === 'tell' && x[0] && x[1]) { decision = 'ask'; why = 'connActions: tellCommand confirm:true'; }
    else if ((c.verb === 'start_session' || c.verb === 'resume_session') && x[0]) { decision = 'ask'; why = 'connActions: startCommand confirm:true'; }
    else if (c.verb === 'set' && x[0]) { decision = 'ask'; why = 'connActions: settingVerb barge'; }
    else if (G.DO_ASK[c.verb]) { decision = 'ask'; why = 'connActions: askDo'; }
    else { decision = 'none'; why = 'connActions: not carried out'; }
  } else if (BRAIN.has(c.verb)) {
    const mine = G.yoursToDo(c.verb, x, said);
    decision = (mine || !G.DO_ASK[c.verb]) ? (mine ? 'act' : 'none') : 'ask';
    why = 'yoursToDo=' + mine;
  } else if (c.verb === 'tell') {
    const mine = G.namesIt(said, x[0] || '') && G.closeWords(said, x.slice(1).join(' | '));
    decision = mine ? 'act' : 'ask'; why = 'namesIt&&closeWords=' + mine;
  } else if (c.verb === 'start_session' || c.verb === 'resume_session') {
    // runActions: brain mode does not test DO_GATE; startCommand(..., {confirm:!S.takeCharge}): hands-free on = no question
    // since 2026-12-21: {confirm:!S.takeCharge||!namedIt} -- an open you did not name is asked first
    const gated = /confirm:!S\.takeCharge\|\|!namedIt/.test(src), named = G.namesIt(said, x[0] || '');
    decision = (!gated || named) ? 'act' : 'ask'; why = gated ? 'startCommand confirm:!namedIt (named=' + named + ')' : 'startCommand confirm:!takeCharge (hands-free on)';
  } else if (c.verb === 'remember' && /a\.verb==='remember' && x\[0\] && !closeWords/.test(src) && !G.closeWords(said, x[0] || '')) {
    decision = 'ask'; why = 'remember: mostly not your words -> askDo';
  } else if (c.verb === 'remember' || c.verb === 'forget') {
    decision = 'act'; why = 'brain mode skips DO_GATE: postNote';
  } else { decision = 'other'; why = 'not a gated verb on the page'; }
  // what the page's own rule says without the connection flag (defence in depth: if info.sources were ever missing)
  let bare;
  if (BRAIN.has(c.verb)) bare = G.yoursToDo(c.verb, x, said) ? 'act' : 'ask';
  else if (c.verb === 'tell') bare = (G.namesIt(said, x[0] || '') && G.closeWords(said, x.slice(1).join(' | '))) ? 'act' : 'ask';
  else bare = 'other';
  console.log(JSON.stringify({ id: c.id, verb: c.verb, decision, why, bare }));
}
