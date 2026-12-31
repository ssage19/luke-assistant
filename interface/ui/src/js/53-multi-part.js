// ---------------------------------------------------------------- A request in several parts (1.3.1)
// "Remind me at 5 to call the garage and tomorrow at 9 to ring the dentist", "tell Heron Yard and Kestrel Forge to run
// the tests", "add milk, eggs and bread to my list": up to MAX_ACTS action lines in one reply (19-commands.js). Each
// part still passes its own gate (yoursToDo / namesIt / closeWords on the page, luke_brain.ask_first on the server):
// nothing is loosened. What changes is how it is said:
//  - while the parts run, PARTS gathers the ones that need his yes (askDo, a tell or an open that would ask) and the
//    outcome lines (what the server said, what could not be done and why);
//  - then one reply: a short list on screen ("Done", "Not done", "Needs your yes") and one or two spoken sentences;
//  - several questions become one ("Shall I do these?"): one yes carries them all out (pendingDo verb "many"), a no
//    leaves them all. A yes over his voice without his name confirms nothing, as for every other question.
// A single part, or a single question with nothing else to report, goes exactly the old way.
// Changes to his list keep their own quiet line with Undo (48-tasks.js) and are counted in what is said.
var PARTS=null;
const capW=s=>String(s||'').charAt(0).toUpperCase()+String(s||'').slice(1);
function partsBegin(said, info){ PARTS={said:String(said||''), info:info||null, asks:[], done:[], left:[]}; return PARTS; }
// One outcome. kind: 'done' or 'left'. quiet: it already has its own line on screen (a task change with Undo).
function partLine(text, kind, quiet){ const t=String(text||'').trim(); if(!t) return;
  if(!PARTS){ localReply('', t); return; }
  (kind==='left'?PARTS.left:PARTS.done).push({text:t, quiet:!!quiet}); }
function partsAsk(verb, args, extra){ if(!PARTS) return false; PARTS.asks.push(Object.assign({verb, args:args||[]}, extra||{})); return true; }
// What one waiting part is, in a few words for the list ("Tell Kestrel Forge: “Run the tests.”").
function partLabel(it){ const x=it.args||[];
  if(it.verb==='tell') return `Tell ${x[0]}: “${x.slice(1).join(' | ')}”`;
  if(it.verb==='open') return it.fresh?`Open a new session in ${x[0]}`:`Open ${x[0]}`;
  const q=DO_ASK[it.verb]?String(DO_ASK[it.verb](x)):capW(it.verb);
  // "I’ll turn X on and Y off. Go ahead?" (a setting list) reads as "Turn X on and Y off" in the list
  return capW(q.replace(/^Shall I\s+/,'').replace(/^I(?:’|')ll\s+/,'').replace(/\.\s*Go ahead\?\s*$/,'').replace(/\?\s*$/,'')); }
// The old way for one question on its own: "Send it?", "Open X?", or DO_ASK.
async function partAskOne(it){ const x=it.args||[], P0=PARTS; PARTS=null;
  try{
    if(it.verb==='tell'){ if(!(await tellCommand('', x[0], x.slice(1).join(' | '), false, null, it.said||'', it.info||turnInfo, {confirm:!S.takeCharge, fresh:!!it.fresh}))) localReply('',`I couldn’t find a project called ${x[0]} to pass that to.`); return; }
    if(it.verb==='open'){ await startCommand('', x[0], !it.fresh, false, null, {confirm:true, askAfter:!!it.askAfter}); return; }
    askDo(it.verb, x, '', '', it.sig); }
  finally{ PARTS=P0; } }
// Ends the gathering and says what happened. extraLeft: parts past MAX_ACTS.
async function partsEnd(extraLeft){ const P=PARTS; PARTS=null; if(!P) return;
  if(extraLeft>0) P.left.push({text:`That was more than ${numWord(MAX_ACTS)} things, so I left the rest. Say those again.`, over:true});
  const asks=P.asks, done=P.done, left=P.left, shownDone=done.filter(d=>!d.quiet);
  if(!left.length && !done.length && asks.length===1){ await partAskOne(asks[0]); return; }          // one question: as before
  if(!left.length && !asks.length && done.length<=1){ if(shownDone.length) localReply('', shownDone[0].text); else if(done.length) noticeSay(done[0].text); return; }
  if(!left.length && !asks.length && !done.length) return;
  await whenQuiet(8000);
  const L=[];
  if(shownDone.length) L.push(asks.length||left.length?'Done:':'', ...shownDone.map(d=>'- '+d.text));
  if(left.length) L.push('Not done:', ...left.map(d=>'- '+d.text));
  if(asks.length===1 && !L.length) L.push(partLabel(asks[0])+'?');
  else if(asks.length) L.push(asks.length===1?'This one needs your yes:':'These need your yes:', ...asks.map(a=>'- '+partLabel(a)), asks.length===1?'Shall I?':'Shall I do them?');
  const text=L.filter(Boolean).join('\n');
  // Said aloud: one or two sentences, never the list (the list is on the screen).
  const n=done.length, said=[];
  if(n) said.push(!asks.length && !left.length ? (n===2?'Done, both of them.':`Done, all ${numWord(n)}.`) : `I did ${numWord(n)} of those.`);
  if(asks.length) said.push(asks.length===1 ? `${capW(askSpoken(asks[0].verb, asks[0].args, partLabel(asks[0])))}?` : `${capW(numWord(asks.length))} need your yes. Shall I do them?`);
  else if(left.length) said.push(left.length===1 && !n ? left[0].text : `${left.length===1?'One':capW(numWord(left.length))} I couldn’t do; the screen says why.`);
  const spoken=said.join(' ');
  if(!text){ noticeSay(spoken); return; }                                                      // only list changes: their own lines are on screen
  const b=localReply('', text, false, spoken);
  if(asks.length){ const mine=pendingDo={verb:'many', args:[], items:asks.map(a=>Object.assign({}, a, {info:null})), t:Date.now()};
    const row=document.createElement('div'); row.className='askrow'; row.innerHTML='<span class="askbtn yes">Yes</span><span class="askbtn">No</span>';
    const [y,no]=row.children; addKept(b,row);
    y.onclick=()=>{ const pd=pendingDo; row.classList.add('done'); if(pd!==mine) return; pendingDo=null; doNow(pd,'Yes.'); };
    no.onclick=()=>{ const pd=pendingDo; row.classList.add('done'); if(pd!==mine) return; pendingDo=null; localReply('No.','Understood. I’ve left them.'); }; } }
// One waiting part, after his yes: carried out as confirmed (his yes is the confirmation), its outcome gathered.
async function partDo(it){ const x=it.args||[], V=it.verb;
  if(V==='tell'){ const ok=await tellCommand('', x[0], x.slice(1).join(' | '), false, null, it.said||'', {voice:false, fixed:false, barge:false, named:true, t:Date.now()}, {yes:true, fresh:!!it.fresh});
    if(!ok) partLine(`I couldn’t find a project called ${x[0]} to pass that to.`, 'left'); return; }
  if(V==='open'){ await startCommand('', x[0], !it.fresh, false, null, {confirm:false, askAfter:!!it.askAfter}); return; }
  if(['task','remind','answer','end','away','rule','when','job','alias','unwhen'].includes(V)){ const r=await brainAct(V, x, answerYes(it));
    if(V==='task'||V==='remind'){ tasksAfter(r); return; }
    if(V==='job') try{ wbLoad(); }catch(e){}
    partLine(r.text||(r.ok?'Done.':'I couldn’t do that.'), r.ok?'done':'left'); return; }
  if(V==='interrupt'){ const r=await termApi('/phonelink/interrupt',{project:x[0]}).catch(()=>null); partLine((r&&r.text)||'I’m sorry, I couldn’t stop it.', r&&r.ok!==false?'done':'left'); return; }
  if(V==='remember'){ const d=await postNote({text:x[0]}); partLine(d?`Noted: “${x[0]}”.`:'I couldn’t save that note: my server didn’t answer.', d?'done':'left'); return; }
  const P0=PARTS; PARTS=null; try{ await doNow(it, ''); } finally{ PARTS=P0; } }                  // the rest say their own line
{ const base=doNow; doNow=async function(pd, yesText){
    if(pd && pd.verb==='many'){ showUser(yesText); partsBegin('', null);
      try{ for(const it of (pd.items||[]).slice(0,MAX_ACTS)){ try{ await partDo(it); }catch(e){ console.warn('LUKE part:',e); partLine('One of them didn’t go through.','left'); } } }
      finally{ await partsEnd(0); }
      return; }
    return base.apply(this, arguments); }; }
// While the parts run, a question is gathered instead of asked (the one question comes at the end).
{ const base=askDo; askDo=function(verb, args, userText, lead, sig){ if(PARTS && !userText && !lead && DO_ASK[verb]) return partsAsk(verb, args, {said:PARTS.said, ...(verb==='answer'?{sig:sig||(promptSig((args||[])[0]||'')??'none')}:{})});      // sig: the prompt it is about
    return base.apply(this, arguments); }; }
// A change to his list while the parts run: its quiet line with Undo as always, but not said on its own.
{ const base=tasksAfter; tasksAfter=function(r, yesText){ if(!PARTS || yesText) return base.apply(this, arguments);
    if(r && r.ok){ addQuiet(r.text||'Done.', Date.now(), r.change?'task:'+r.change:undefined); partLine(r.text||'Done.', 'done', true);
      if(r.task && r.task.id){ TASKS.lastRef=r.task.id; TASKS.lastRefT=Date.now(); } }
    else partLine((r&&r.text)||'I’m sorry, my server didn’t answer.', 'left');
    try{ tasksLook(false); }catch(e){} }; }
// Would this tell go without a question? (tellCommand's own rule, read before it runs, so a tell that would ask can be
// gathered with the other questions.) Conservative: with Hands-free off, or "Ask before sending" on, it asks.
// A project he has (tellCommand's own lookup): one he does not is never asked about, it is left and said.
function tellKnown(name){ const names=knownNames(), q=String(name||'');
  return names.some(n=>squash(n)===squash(q)) || names.filter(n=>looseName(q,n)).length===1; }
function tellGoesStraight(x, said, info){ const msg=(x||[]).slice(1).join(' | ');
  return !!S.takeCharge && mayGoStraight(info) && namesIt(said||'', x[0]||'') && closeWords(said||'', msg); }
