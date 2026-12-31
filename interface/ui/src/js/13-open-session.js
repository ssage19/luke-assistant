// ---------- opening a project's session himself ----------
// When you ask him to tell, answer or open a project that has no session linked to him, he opens one at once: no
// button, no question. His server chooses what is opened (luke_sessions.py): the conversation the board row shows,
// reopened by its own id with everything it knew; a new conversation only when you asked for one or there is none.
// He says one short line as it happens, waits for the link, and only then hands over the message. If the window
// fails or never links he says so and keeps the message.
// He asks first, in one line answerable by voice, in these cases only: the conversation is open in a window he
// cannot reach, so what he would open is a COPY beside it (two sessions in one folder, and the old window never
// hears what he sends); the model asked for the project and you did not name it this turn; a second, separate
// session beside a working one; a folder that was not an exact match.
const WAIT_SAY_MS=9000, LINK_SLOW_MS=75000, LINK_MAX_MS=300000;
function saveOpening(){ try{ const st=opening;
  if(st&&!st.done&&st.tag) sessionStorage.setItem('luke.opening',JSON.stringify({tag:st.tag, name:st.name, folder:st.folder, mode:st.mode, t:st.t, msg:st.confirmed?st.msg:'', confirmed:!!st.confirmed, straight:!!st.straight, more:st.more||[], askAfter:!!st.askAfter, saidWait:!!st.saidWait}));
  else sessionStorage.removeItem('luke.opening'); }catch(e){} }
// After a reload of the page: the window that was coming up is still watched, and a message you had confirmed still goes.
function restoreOpening(){ try{ const o=JSON.parse(sessionStorage.getItem('luke.opening')||'null'); if(opening) return;
  if(o&&o.tag&&o.tag!=='stub'&&Date.now()-o.t<LINK_MAX_MS){ opening=Object.assign({done:false, failed:false, slow:false, more:[]}, o); watchOpening(opening); }
  else sessionStorage.removeItem('luke.opening'); }catch(e){} }
setTimeout(restoreOpening,2500);
// Another request for a window that is already on its way up: never a second window, and never a message lost.
// One you had confirmed stays in the queue and goes first; one still waiting for your yes is replaced by the new one.
function attachTo(cur, o){
  if(!o.msg){ localReply(o.userText||'',`${cur.name} is still opening.`); return true; }
  if(pendingSend&&pendingSend.opening===cur) pendingSend=null;
  if(cur.msg&&cur.confirmed) cur.more.push(cur.msg);
  cur.msg=o.msg; cur.confirmed=!o.ask; cur.straight=!o.ask; cur.saidAt=Date.now(); saveOpening();
  const n=cur.more.length;
  if(o.ask){ const b=localReply(o.userText||'',`${cur.name} is still opening. To ${cur.name}: “${o.msg}” Send it?`+(n?' The earlier one goes first either way.':'')); pendingSend={opening:cur, name:cur.name, text:o.msg, at:Date.now()}; tagAsk(o.msg); sendRow(b); }
  else localReply(o.userText||'',n?`${cur.name} is still opening. Both go as soon as it’s ready, the earlier one first.`:`${cur.name} is still opening. It goes as soon as it’s ready.`);
  return true; }
// The conversation is open in a window he cannot reach. Opening a copy puts a second session in that folder, and the
// old window never hears the message: that is yours to decide, so he says what is so and asks once.
function askCopy(o, d){ const row=rowFor(d.folder), working=!!(row&&row.state==='running'), beside=working?'a linked copy beside it':'a linked copy of it';
  const head=o.needsContext?`The ${d.name} session that asked is open in a window I can’t reach, so it needs your answer there.`:`${d.name} is open in a window I can’t reach.`;      // ux8: "busy" was said of an idle window
  const q=o.msg?(o.needsContext?` Or shall I send “${o.msg}” to ${beside}?`:` Send “${o.msg}” to ${beside}?`):` Open ${beside}?`;
  const b=localReply(o.userText||'',head+q);
  pendingStart={folder:d.folder, name:d.name, session:d.session||o.session||'', forkOk:true, msg:o.msg||'', needsContext:!!o.needsContext, nothing:o.msg?'Understood. Nothing was sent.':''};
  startRow(b, d.folder, o.msg?'Send to a Copy':'Open a Copy'); return true; }
async function openFor(o){ closeRows();
  const cur=opening&&!opening.done&&sameFolder(opening.folder,o.folder)&&!(o.fresh&&opening.mode!=='new')?opening:null;
  if(cur) return attachTo(cur,o);                                // already on its way up: never a second window
  let d=null; try{ d=await postJSON('/session_start',{folder:o.folder, session:o.session||'', fresh:!!o.fresh, resume:!o.fresh, context:!!o.needsContext, fork_ok:!!o.forkOk}); }catch(e){}
  if(!(d&&d.ok)){ const why=d&&d.message?d.message:'my server did not answer';
    localReply(o.userText||'',(/no earlier conversation/.test(why)?`${o.name} has no earlier conversation I can reopen, so there is nowhere to take that answer.`:`${o.name} wouldn’t open: ${why}.`)+(o.msg?' Nothing was sent.':'')); return true; }
  const sid=String(d.session||'').toLowerCase(), want=String(o.session||'').toLowerCase();
  if(o.needsContext && want && !(sid && (sid===want || sid.startsWith(want)))){     // an answer only ever goes to the conversation that asked
    localReply(o.userText||'',`I can’t find the conversation that asked in ${d.name}, so there is nowhere to take that answer. Nothing was sent.`); return true; }
  if(d.needs_ok) return askCopy(o,d);
  if(d.mode==='linked'){ try{ channels=(await (await fetch('/channels')).json()).channels||channels; }catch(e){}
    const ch=channels.find(c=>sameFolder(c.cwd,d.folder) && ((d.linked_pid && String(c.pid)===String(d.linked_pid)) || (!!c.session && c.session===sid)));   // that very conversation, not any session in the folder
    if(ch&&o.msg){ offerSend(o.userText||'',ch,o.msg,'',false,!o.ask); return true; }
    localReply(o.userText||'',`${d.name} is already open and linked.`+(o.msg?' I couldn’t pass that on just now. Nothing was sent.':' What should I pass on?')); return true; }
  const st={tag:d.tag, name:d.name, folder:d.folder, mode:d.mode, t:Date.now(), msg:'', confirmed:false, straight:false, more:[], done:false, failed:false, slow:false, askAfter:!!o.askAfter, voice:!!(o.voice||(turnInfo.voice&&Date.now()-turnInfo.t<30000))};
  opening=st; saveOpening();
  if(d.already){ watchOpening(st); return attachTo(st,o); }      // a window he opened earlier for this is still coming up (the page had lost track of it)
  st.msg=o.msg||''; st.confirmed=!o.ask; st.straight=!o.ask; st.saidAt=Date.now(); saveOpening();
  if(st.msg) dropKept(d.name, st.msg);
  const line=d.mode==='fork'?`Opening a linked copy of ${d.name}. Its old window is still open.`
    :d.mode==='resume'?pick([`Reopening ${d.name}.`,`Bringing ${d.name} back up.`])
    :o.fresh?`Opening a new session in ${d.name}.`:`${d.name} has no earlier conversation, so I’m opening a new one.`;
  if(st.msg && o.ask){ const b=localReply(o.userText||'',`${line} To ${d.name}: “${st.msg}” Send it?`,false,sendSpoken(line+' ',d.name,st.msg)); pendingSend={opening:st, name:d.name, text:st.msg, at:Date.now()}; tagAsk(st.msg); sendRow(b); }
  else if(o.quiet && d.mode!=='fork' && !st.msg){ showUser(o.userText); showToast(line,'good'); }      // he has just said a few words of his own
  else localReply(o.userText||'',line);
  boardSoon(5000); watchOpening(st); return true; }
async function watchOpening(st){
  const fail=async line=>{ st.done=true; st.failed=true; const had=!!(st.msg||st.more.length);
    if(pendingSend&&pendingSend.opening===st){ pendingSend=null; closeRows(); }
    if(had) holdTell(st);
    saveOpening(); logFact(`${st.name}’s window did not link (${line})${had?'; the message for it was NOT sent':''}.`);
    await whenQuiet(); localReply('',line+(had?' I’ve kept your message.':''),true); };
  const asking=()=>!!(pendingSend||pendingPick||pendingStart||pendingAccess||pendingAnswer||pendingDo);
  for(;;){ await nap(1000); if(st.done) return;
    if(st.msg && !st.confirmed && !(pendingSend&&pendingSend.opening===st)){ st.msg=''; saveOpening(); }      // you said no, or moved on: that one does not wait for the link
    let d=null; try{ d=await (await fetch('/session_started?tag='+encodeURIComponent(st.tag))).json(); }catch(e){}
    const age=Date.now()-st.t; st.waiting=!!(d&&d.waiting&&!d.linked);
    st.auto=!!(d&&d.auto_enter); st.entered=!!(d&&d.entered); st.screen=(d&&d.screen)||'';      // ux8: he presses Enter at the channel warning himself
    if(asking()) st.askedAt=Date.now();
    if(d&&d.linked){ st.done=true; st.chan=d.linked; saveOpening();
      try{ channels=(await (await fetch('/channels')).json()).channels||channels; renderBoard(); }catch(e){} boardSoon(1500);
      logFact(`${st.name} linked: ${OPENED_AS[st.mode]||'its window is open'}.`);
      for(const m of st.more.splice(0)){ await whenQuiet(); await deliver({id:d.linked.id, name:st.name, text:m, unasked:true}, '', true); }   // the ones you had confirmed, in the order you said them
      if(!st.msg){
        if(st.askAfter){ await whenQuiet(); localReply('',`${st.name} is linked. What should I pass on?`,true); }      // you asked him to pass something on, and no message came with the open
        else if(st.voice && !asking()){ await whenQuiet(); localReply('',`${st.name} is linked.`,true); }
        else showToast(`${st.name} is linked.`,'good');
        return; }
      if(!st.confirmed){ const now=Date.now();                     // "Send it?" is still open: your yes sends it, and its two minutes start now
        if(pendingSend&&pendingSend.opening===st){ pendingSend.id=d.linked.id; pendingSend.qt=now; } return; }
      await whenQuiet(); await deliver({id:d.linked.id, name:st.name, text:st.msg, unasked:true}, '', st.straight); return; }
    if(d&&d.exited){ const ex=d.exited;
      await fail(ex.closed?`${st.name}’s window was closed before it linked.`:(+ex.secs>15?`${st.name} closed again before it linked.`:`${st.name} didn’t open: Claude Code closed again as soon as it started.`)); return; }
    if(d&&d.known===false){ await fail(`I lost track of ${st.name}’s window, so I can’t tell whether it linked.`); return; }
    // Claude Code puts a prompt of its own in front of a session that loads his channel, every time it starts. Only
    // you can answer it; he never does. He says so once, with what it needs, and never while a question of his is
    // open or has just been asked (your yes would land on top of his voice). If you say yes after the prompt has
    // come up, the reply to your yes carries it instead (deliver).
    if(st.waiting && !st.saidWait && age>WAIT_SAY_MS && (!st.auto || st.entered || st.screen==='other' || age>30000) && !asking() && Date.now()-(st.askedAt||0)>8000 && Date.now()-(st.saidAt||0)>5000){
      await whenQuiet(); if(st.done||asking()||st.saidWait) continue; st.saidWait=true; saveOpening();
      const goes=(st.msg&&st.confirmed)||st.more.length;
      localReply('', st.auto?`${st.name}’s window has a Claude Code prompt open that needs you there.`+(goes?' Your message goes once it is answered.':'')
        :`${st.name}’s window is waiting at Claude Code’s start-up prompt. It needs Enter there`+(goes?', then your message goes.':'.'),true); }
    if(!st.slow && !st.saidWait && age>LINK_SLOW_MS && !asking()){ st.slow=true; await whenQuiet(); if(st.done) continue;
      localReply('',`${st.name} is taking a while to link.`+((st.msg&&st.confirmed)||st.more.length?' Your message goes when it does.':''),true); }
    if(age>LINK_MAX_MS){ await fail(`${st.name} never linked.`); return; } } }
// A project he knows, with no session linked to him (or none that is the conversation meant): he opens it and passes
// the message on. asIs: an answer for the conversation that asked. It only ever goes to that conversation (reopened,
// or, with your yes, a copy of it), never to a new one that would not know the question.
// opt.session: the conversation that asked. opt.fresh: you asked for a new session. opt.confirm: the model named the
// project and you did not, so he asks before a window is opened.
async function tellUnlinked(text, q, name, msg, asIs, where, straight, opt){ opt=opt||{}; let d=null; try{ d=await (await fetch('/session_target?q='+encodeURIComponent(q))).json(); }catch(e){}
  if(!(d&&d.folder)){ localReply(text,`I can’t reach ${name}. It has no session linked to me, and I couldn’t find its folder.`); return true; }
  const row=rowFor(d.folder), session=opt.fresh?'':(opt.session||(row&&row.sid)||'');
  if(opt.fresh && (d.running||d.linked)){      // one is already working there: a second, separate conversation is worth a yes
    const b=localReply(text,`${d.name} already has a session working. Start a second, separate one there and send “${msg}”?`);
    pendingStart={folder:d.folder, name:d.name, fresh:true, msg, nothing:'Understood. Nothing was started, and nothing was sent.'}; startRow(b, d.folder, 'Start & Send'); return true; }
  if(opt.confirm){
    const b=localReply(text,`${d.name} isn’t linked to me. ${opt.fresh?'Open a new session there':'Open it'} and send “${msg}”?`);
    pendingStart={folder:d.folder, name:d.name, session, fresh:!!opt.fresh, msg, needsContext:!!asIs, nothing:'Understood. Nothing was opened, and nothing was sent.'}; startRow(b, d.folder, 'Open & Send'); return true; }
  return await openFor({folder:d.folder, name:d.name, session, fresh:!!opt.fresh, msg, userText:text, ask:!straight, needsContext:!!asIs}); }
// The message for one named project: to its linked session, or by opening it.
async function tellTo(text, hit, asIs, straight, opt){ opt=opt||{}; const cap=t=>t.charAt(0).toUpperCase()+t.slice(1), count=n=>n===2?'Two':String(n);
  let cands=opt.fresh?[]:channels.filter(c=>squash(c.name)===squash(hit.name));
  if(cands.length){
    if(cands.length>1 && tellHint && Date.now()-tellHint.t<180000 && squash(tellHint.name)===squash(hit.name)){      // you pressed TELL… on one of them
      const h=cands.filter(c=>tellHint.chanId?c.id===tellHint.chanId:sameFolder(c.cwd,tellHint.folder)); if(h.length===1) cands=h; }
    const ch=cands[0];
    if(!hit.text){ startCompose(ch.name, ch.cwd||'', text, `What would you like me to tell ${ch.name}?`); return true; }      // ux8: what follows is taken down
    const msg=cap(hit.text);
    if(cands.length>1){ pickRow(text,cands,msg,`${count(cands.length)} linked sessions are called ${ch.name}.`); return true; }
    offerSend(text,ch,msg,'',false,straight); return true; }
  if(hit.text) return await tellUnlinked(text, hit.name, hit.name, cap(hit.text), asIs, null, straight, opt);
  if(!asIs && !opt.fresh){ startCompose(hit.name, folderOfName(hit.name), text, `What would you like me to tell ${hit.name}?`); return true; }
  return false; }
// Returns true when the text was a "tell <session> …" request (handled here), false otherwise.
// asIs: an answer, passed on word for word. where: {folder, running, sid} of the board row it answers; the message
// can then only go to the conversation that asked (sid), never to another session that happens to be linked in the
// same folder. said: your own words this turn, when the model worded the request: with "Ask before sending" off it
// still asks unless you named the project yourself and every word of the message is one you said.
// inf: how the words of that turn reached him (send() hands its own copy to the actions that follow a reply).
async function tellCommand(text, toName, message, asIs, where, said, inf, opt){ answerFor=where&&where.ask?{where, msg:capFirst(String(message).trim()), t:Date.now()}:null;
  const m=toName===undefined?text.match(TELL_RE):[0,toName+' '+message]; if(!m) return false;
  const info=inf||turnInfo;                                      // taken before anything is awaited
  try{ channels=(await (await fetch('/channels')).json()).channels||[]; }catch(e){}
  const cap=t=>t.charAt(0).toUpperCase()+t.slice(1), count=n=>n===2?'Two':String(n);
  const straight=!!(opt&&opt.yes) || (mayGoStraight(info) && (toName===undefined || !!asIs || (namesIt(said||'',toName) && closeWords(said,message))));   // opt.yes: his yes to a grouped question (53-multi-part.js)
  if(where&&where.folder){ const msg=cap(String(message).trim()), cands=channels.filter(c=>sameFolder(c.cwd,where.folder));
    if(!msg) return false;
    const asker=String(where.sid||'').toLowerCase(), is=c=>!!asker && !!c.session && (c.session===asker || c.session.startsWith(asker));
    const mine=cands.filter(is), unsure=cands.filter(c=>!asker||!c.session);      // unsure: he cannot tell which conversation that window holds
    if(mine.length===1){ offerSend(text,mine[0],msg,'',false,straight); return true; }      // the very conversation that asked
    if(unsure.length===1){ offerSend(text,unsure[0],msg,`I can’t tell whether the ${toName} session linked to me is the one that asked. `); return true; }   // always with the question
    if(unsure.length>1){ pickRow(text,unsure,msg,`${count(unsure.length)} sessions in ${toName} are linked to me, and I can’t tell which of them asked.`); return true; }
    // nothing linked there, or only other conversations: the one that asked is reopened (or, with your yes, copied)
    return await tellUnlinked(text, where.folder, toName, msg, asIs, where, straight, {session:asker}); }
  const names=knownNames();
  if(toName!==undefined){                                        // worded by the model: that project exactly, and its message exactly as written
    const name=names.find(n=>squash(n)===squash(toName)) || (l=>l.length===1?l[0]:null)(names.filter(n=>looseName(toName,n))); if(!name) return false;
    return await tellTo(text, {name, text:String(message).trim()}, asIs, straight, opt); }
  const hits=splitTargets(m[1], names); if(!hits.length) return false;
  if(hits.length>1){ pickName(text, hits, h=>{ tellTo('', h, false, false).then(ok=>{ if(!ok) localReply('',`What would you like me to tell ${h.name}?`); }); }); return true; }
  return await tellTo(text, hits[0], asIs, straight, opt); }

// An answer names the question it is for (ask: the board's ask_id). "Send it?" can stand for a while, so the board is
// read again just before the words go: when that question has changed or gone, nothing is sent (askStill, 06).
var answerFor=null;                           // {where, msg, t}: the answer being offered right now
function tagAsk(msg){ const a=answerFor; if(a && pendingSend && pendingSend.text===msg && a.msg===msg && Date.now()-a.t<600000) pendingSend.ask=a.where; }
{ const base=offerSend; offerSend=function(userText, ch, msg){ base.apply(this, arguments); tagAsk(msg); }; }
{ const base=deliver; deliver=async function(ps, yesText){
    if(ps && ps.ask && !waitsForLink(ps) && !(await askStill(ps.ask, !!ps.opening))){ closeRows(); localReply(yesText, `${ASK_STALE} Nothing was sent.`); refreshBoard(); return false; }
    return base.apply(this, arguments); }; }

// ---------- starting a Claude session in a folder, linked to Luke ----------
// "Luke, open Yarrow Panel." The server finds the real folder (it never guesses one) and a terminal opens there
// running Claude Code with Luke's channel, on the project's own conversation. A new, empty conversation is opened
// only when you ask for a new one (NEW_RE) or the project has none. He asks first when the folder was not an exact
// match, when you asked for a second, separate session beside one that is working, when what he would open is a
// copy of a conversation that is open elsewhere (askCopy), and when the model asked and you did not name the project.
const START_RE=/^(?:please\s+)?(?:start|open|launch|begin|spin up|fire up|create|bring up)\s+(?:up\s+)?(?:a\s+|an\s+|another\s+|the\s+)?(?:new\s+|fresh\s+|linked\s+)?(?:claude(?:\s+code)?\s+)?session\s+(?:in|inside|for|on|at|under)\s+(.+?)[\s.!?]*$/i;
const RESUME_RE=/^(?:please\s+)?(?:continue|resume|reopen|re-open|pick up)\s+(?:the\s+|my\s+)?(?:claude(?:\s+code)?\s+)?(?:session\s+(?:in|for|on)\s+(.+?)|(.+?)\s+session)[\s.!?]*$/i;
const START_YES=/^(?:yes|yeah|yep|yup|start(?: it)?|open(?: it)?|send(?: it)?|go ahead|do it|ok(?:ay)?|sure|please do)\b[\s\w,.!’']{0,30}$/i;
const NEW_RE=/\b(?:new|fresh|another|second|separate|clean|empty|blank|from scratch)\b/i;
// "…and tell it to run the tests": the message that goes with an open, split off the folder's name.
const START_TAIL=/^(.+?)[\s,]+(?:and\s+)?(?:then\s+)?(?:tell|ask|have|get|let)\s+(?:it|them|that session|the session)\s+(?:to\s+|know\s+(?:that\s+)?|that\s+)?(.+)$/i;
let pendingStart=null, queuedTell=null;      // queuedTell: a message kept because its window did not open or link
function startRow(bodyEl, folder, label){ const where=document.createElement('div'); where.className='sendtext'; where.textContent=folder; addKept(bodyEl,where);
  const row=document.createElement('div'); row.className='askrow'; row.innerHTML=`<span class="askbtn yes">${esc(label||'Start')}</span><span class="askbtn">Cancel</span>`;
  const [y,n]=row.children; addKept(bodyEl,row);
  const mine=pendingStart;                                        // this row's own question, never a newer one
  y.onclick=()=>{ const ps=pendingStart; row.classList.add('done'); if(!ps||ps!==mine) return; pendingStart=null; openSession(ps,ps.msg?'Go ahead.':'Start it.'); };
  n.onclick=()=>{ const ps=pendingStart; row.classList.add('done'); if(!ps||ps!==mine) return; pendingStart=null; localReply('Cancel.',ps.nothing||'Understood. Nothing was started.'); }; }
// Your yes to one of his questions about opening. A message that was read out in that question is confirmed by the
// same yes (askMsg: it was not read out, so "Send it?" still follows).
async function openSession(ps, yesText, quiet){ return await openFor({folder:ps.folder, name:ps.name, session:ps.session||'', fresh:!!ps.fresh, forkOk:!!ps.forkOk, msg:ps.msg||'', ask:!!(ps.msg&&ps.askMsg), needsContext:!!ps.needsContext, askAfter:!!ps.askAfter, userText:yesText, quiet}); }
// named: asked for through the model or a board row, in any wording. reopen: its own conversation (false: a new one).
// row: {sid} of the board row that was pressed, so exactly that conversation is the one reopened.
// opt.confirm: the model named the project and you did not: he asks before he opens. opt.askAfter: you asked him to
// pass something on and only an open arrived: once it links he asks what to pass on.
async function startCommand(text, named, reopen, quiet, row, opt){ opt=opt||{}; let m=null, fresh=!reopen, tail=''; const info=turnInfo;
  if(named===undefined){ m=text.match(START_RE); fresh=!!m&&NEW_RE.test(text); if(!m){ m=text.match(RESUME_RE); fresh=false; } if(!m) return false;
    const t=(m[1]||m[2]||'').match(START_TAIL); if(t){ m=[m[0],t[1]]; tail=t[2].replace(/[\s.!?]+$/,'').trim(); tail=tail.charAt(0).toUpperCase()+tail.slice(1); } }
  const isPath=named!==undefined && /^(?:[A-Za-z]:[\\/]|[\\/]{2}|\/[^\s\/])/.test(named);      // a full path (a board row; /… on Linux and macOS): taken exactly as it is
  const phrase=isPath?named.trim():(named!==undefined?named:(m[1]||m[2]||'')).replace(/^(?:the|my)\s+/i,'').replace(/\s+(?:folder|directory|project|repo)$/i,'').trim(); if(!phrase) return false;
  let d=null; try{ d=await (await fetch('/session_target?q='+encodeURIComponent(phrase))).json(); }catch(e){}
  if(!d){ localReply(text,'My server didn’t answer, so I couldn’t look for that folder.'); return true; }
  if(!d.folder){
    if(d.suggest&&d.suggest.length){ const name=baseName(d.suggest[0]);   // not an exact match: offer the real folder, never assume it
      const bodyEl=localReply(text,`I can’t find a folder called “${phrase}”. The closest I can see is ${name}. Shall I open it there?`);
      pendingStart={folder:d.suggest[0], fresh, name, msg:tail, askMsg:true}; startRow(bodyEl, d.suggest[0]); }
    else localReply(text,`I can’t find a folder called “${phrase}” `+((CFG&&CFG.platform&&CFG.platform!=='Windows')?'in your home folder.':'on C or D.'));
    return true; }
  if(d.linked && !fresh){
    if(tail){ if(await tellCommand(text, d.name, tail, false, null, text, info)) return true; }
    localReply(text,`${d.name} is already open and linked. What should I pass on?`); return true; }
  if(fresh && (d.running||d.linked)){   // one is already working there: a second, separate conversation is worth a yes
    const bodyEl=localReply(text,`${d.name} already has a session working. Start a second, separate one there`+(tail?` and send “${tail}”?`:'?'));
    pendingStart={folder:d.folder, fresh:true, name:d.name, msg:tail, nothing:tail?'Understood. Nothing was started, and nothing was sent.':''}; startRow(bodyEl, d.folder, tail?'Start & Send':''); return true; }
  const sid=fresh?'':((row&&row.sid)||((rowFor(d.folder)||{}).sid)||'');
  if(opt.confirm){ const bodyEl=localReply(text,(opt.lead||'')+(fresh?`Open a new session in ${d.name}?`:`Open ${d.name}?`));
    pendingStart={folder:d.folder, name:d.name, session:sid, fresh, askAfter:!!opt.askAfter, nothing:'Understood. Nothing was opened.'}; startRow(bodyEl, d.folder, 'Open'); return true; }
  await openFor({folder:d.folder, name:d.name, session:sid, fresh, userText:text, quiet, msg:tail, ask:!mayGoStraight(info), askAfter:!!opt.askAfter}); return true; }   // you asked, and there is exactly one such folder: open it


