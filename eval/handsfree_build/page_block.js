let channels=[], pendingSend=null, tellHint=null;      // tellHint: the board row whose TELL… you pressed
let pendingPick=null;                                  // "which one?": answered by a button, or by saying which
let opening=null;                                      // the window he is opening right now: {tag, name, folder, mode, t, msg, confirmed, straight, done}
// HOW YOUR WORDS REACHED HIM THIS TURN. Decides whether a message may go to a session without "Send it?" when you
// have switched that question off: never when the recogniser's text was mended or corrected, never for words said
// over his own voice, and by voice only when you said his name with it (or held the talk key).
let turnInfo={voice:false, fixed:false, barge:false, named:true, t:0}, overHim=false, heardNamed=false, keyTurnAt=0;
const closeRows=()=>document.querySelectorAll('.askrow').forEach(r=>r.classList.add('done'));
const nap=ms=>new Promise(r=>setTimeout(r,ms));
const quote=m=>{ m=String(m); return m.length>220?m.slice(0,200).replace(/\s+\S*$/,'')+'…':m; };
const postJSON=async(url,body)=>(await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})).json();
const mayGoStraight=()=>{ const t=turnInfo; return S.askSend===false && !!t && Date.now()-t.t<120000 && !t.fixed && !t.barge && (!t.voice||t.named); };
const rowFor=folder=>((board&&board.projects)||[]).find(p=>p.folder&&sameFolder(p.folder,folder))||null;
function showUser(text){ if(!text) return; addMsg('user',text); history.push({role:'user',content:text,t:Date.now()}); saveHistory(); }
// He waits for a gap before he speaks up about something that has just happened, so he never cuts himself or you off.
async function whenQuiet(ms){ const t0=Date.now(); while((busy||speaking||ttsBusy||hearingYou()) && Date.now()-t0<(ms||20000)) await nap(300); }
// Does `rest` begin with the name of a session? Returns {name, text} with the words that follow, or null.
function splitTarget(rest, names){ const words=rest.trim().split(/\s+/);
  for(const name of names.slice().sort((a,b)=>b.length-a.length)){ const want=squash(name); if(want.length<3) continue;
    for(let k=1;k<=Math.min(words.length,6);k++){ const got=squash(words.slice(0,k).join(''));
      if(got===want) return {name, text:words.slice(k).join(' ').replace(/^[\s:,;—–-]+/,'').replace(/^(?:to|that)\s+/i,'').trim()};
      if(!want.startsWith(got)) break; } }
  return null; }
function sendRow(bodyEl){ const row=document.createElement('div'); row.className='askrow'; row.innerHTML='<span class="askbtn yes">SEND</span><span class="askbtn">CANCEL</span>';
  const [y,n]=row.children; bodyEl.appendChild(row);
  y.onclick=()=>{ const ps=pendingSend; if(!ps) return; pendingSend=null; row.classList.add('done'); deliver(ps,'Send it.'); };
  n.onclick=()=>{ const ps=pendingSend; if(!ps) return; pendingSend=null; if(ps.opening) ps.opening.msg=''; row.classList.add('done'); localReply('Cancel.','Understood. Nothing was sent.'); }; }
// straight: it went without "Send it?", so he says back what he sent and to whom, and a mishearing is caught at once.
async function deliver(ps, yesText, straight){ closeRows();
  if(ps.opening && !ps.id){ const st=ps.opening;       // its window is still coming up: your yes is kept, and the message goes when the link is there
    if(st.failed){ holdTell(st); localReply(yesText,`${st.name} didn’t open, so nothing was sent. I’ve kept your message.`); return false; }
    st.confirmed=true; localReply(yesText,`It goes the moment ${st.name} links.`); return true; }
  let d=null; try{ d=await postJSON('/session_send',{to:ps.id,text:ps.text}); }catch(e){}
  const ok=!!(d&&d.ok);
  localReply(yesText, ok?(straight?`Sent to ${d.name}: “${quote(ps.text)}”`:`Sent to ${d.name}.`):`It didn’t go through: ${d&&d.message?d.message:'my server did not answer'}. Nothing was sent.`, !!ps.unasked);
  if(ok){ watchPickup(d.name); boardSoon(4000); } return ok; }
// A session can be linked and still not be listening (its window may be sitting at one of Claude Code's own prompts).
// So after sending, look for signs of life in that session; stay quiet if there are, speak up once if there are not.
async function watchPickup(name){ const t0=Date.now();
  for(const pause of [8000,12000,25000]){ await new Promise(r=>setTimeout(r,pause));
    try{ const a=await (await fetch('/project_activity?name='+encodeURIComponent(name))).json();
      if(a.age_s!=null && a.age_s*1000 < Date.now()-t0+1500) return; }catch(e){} }
  const msg=`${name} hasn’t reacted to that message. Its window may be waiting on one of Claude Code’s prompts.`;
  if(busy||speaking||ttsBusy||standby) notify(msg,'warn','pickup:'+name); else localReply('',msg,true); }
// A message whose window failed to open, or never linked, is kept for ten minutes: if a session links in that folder
// after all, it is offered for sending (always with the question: time has passed since you said it).
function holdTell(st){ if(st&&st.msg) queuedTell={name:st.name, folder:st.folder, text:st.msg, t:Date.now()}; }
function checkQueuedTell(){ const q=queuedTell; if(!q) return; if(Date.now()-q.t>600000){ queuedTell=null; return; }
  const ch=channels.find(c=>(q.folder?sameFolder(c.cwd,q.folder):squash(c.name)===squash(q.name)) && c.connected_s*1000<=Date.now()-q.t+15000);   // the one that linked after you asked
  if(!ch||pendingSend||pendingStart||pendingPick||pendingAccess||pendingAnswer||busy||speaking||ttsBusy) return;
  queuedTell=null; offerSend('',ch,q.text,`${ch.name} is linked. `,true); }
// The folder is shown beside the name whenever another linked session has the same name.
const chanLabel=c=>c.name+(channels.some(x=>x.id!==c.id&&squash(x.name)===squash(c.name))?` (${c.cwd})`:'');
function offerSend(userText, ch, msg, lead, unasked, straight){
  if(straight && !unasked){ showUser(userText); deliver({id:ch.id, name:ch.name, text:msg}, '', true); return; }
  const bodyEl=localReply(userText,`${lead||''}To ${chanLabel(ch)}: “${msg}” Send it?`,unasked);
  pendingSend={id:ch.id, name:ch.name, text:msg}; sendRow(bodyEl); }
// More than one session it could mean: he never chooses. Each is named by its folder, in words as well as on a
// button, so you can say which ("the first", "the second", a part of the folder only one of them has) or press it.
const PICK_ORD=[/\b(?:first|1st|number one|former)\b|^\W*one\W*$/i, /\b(?:second|2nd|number two|latter)\b|^\W*two\W*$/i, /\b(?:third|3rd|number three)\b|^\W*three\W*$/i, /\b(?:fourth|4th|number four)\b|^\W*four\W*$/i];
function pickIndex(text, cands){ const t=String(text||''); if(!cands||!cands.length) return -1;
  const hits=cands.map((c,i)=>i).filter(i=>PICK_ORD[i]&&PICK_ORD[i].test(t)); if(hits.length===1) return hits[0]; if(hits.length>1) return -1;
  if(/\blast\b/i.test(t)) return cands.length-1;
  const parts=c=>String(c.cwd||'').split(/[\\/]/).map(x=>x.trim()).filter(x=>squash(x).length>=4);
  const by=cands.map((c,i)=>parts(c).some(p=>!cands.some((x,j)=>j!==i&&parts(x).some(q=>squash(q)===squash(p))) && mentions(t,p))?i:-1).filter(i=>i>=0);
  if(by.length===1) return by[0]; if(by.length>1) return -1;
  const age=cands.map(c=>+c.connected_s||0), lo=Math.min(...age), hi=Math.max(...age);
  if(lo!==hi && /\b(?:newest|newer|latest|most recent|just linked)\b/i.test(t)) return age.indexOf(lo);
  if(lo!==hi && /\b(?:oldest|older|earlier|earliest)\b/i.test(t)) return age.indexOf(hi);
  return -1; }
function pickRow(userText, cands, msg, lead){ cands=cands.slice(0,4); const ORD=['first','second','third','fourth'];
  const dup=c=>cands.some(x=>x!==c&&sameFolder(x.cwd,c.cwd));
  const said=cands.map((c,i)=>`the ${ORD[i]} ${dup(c)?'linked '+ago(c.connected_s):'is in '+(c.cwd||c.name)}`).join(', ');
  const bodyEl=localReply(userText,`${lead} ${said.charAt(0).toUpperCase()+said.slice(1)}. Which one?`), row=document.createElement('div'); row.className='askrow';
  const choose=i=>{ const c=cands[i], live=channels.find(x=>x.id===c.id); if(live) offerSend('',live,msg); else localReply('',`${c.name} is no longer linked. Nothing was sent.`); };
  const add=(label,fn,title)=>{ const b=document.createElement('span'); b.className='askbtn'; b.textContent=label; if(title) b.title=title;
    b.onclick=()=>{ if(row.classList.contains('done')) return; row.classList.add('done'); pendingPick=null; fn(); }; row.appendChild(b); };
  cands.forEach((c,i)=>add((c.cwd||c.name)+(dup(c)?' · linked '+ago(c.connected_s):''), ()=>choose(i), 'The session linked '+ago(c.connected_s)+' in '+c.cwd));
  add('CANCEL', ()=>localReply('Cancel.','Understood. Nothing was sent.')); bodyEl.appendChild(row);
  pendingPick={cands, choose, row}; }

// ---------- opening a project's session himself ----------
// When you ask him to tell, answer or open a project that has no session linked to him, he opens one at once: no
// button, no question. His server chooses what is opened (luke_sessions.py): the conversation the board row shows,
// reopened by its own id with everything it knew; a linked COPY of it when it is open in a window he cannot reach
// (two windows on one conversation lose messages); a new conversation only when you asked for one or there is none.
// He says one short line as it happens, waits for the link, and only then hands over the message. If the window
// fails or never links he says so and keeps the message.
const WAIT_SAY_MS=9000, LINK_SLOW_MS=75000, LINK_MAX_MS=300000;
async function openFor(o){ closeRows();
  const cur=opening&&!opening.done&&sameFolder(opening.folder,o.folder)?opening:null;
  if(cur){                                                       // already on its way up: never a second window
    if(!o.msg){ localReply(o.userText||'',`${cur.name} is still opening.`); return true; }
    if(pendingSend&&pendingSend.opening===cur) pendingSend=null;
    cur.msg=o.msg; cur.confirmed=!o.ask; cur.straight=!o.ask;
    if(o.ask){ const b=localReply(o.userText||'',`${cur.name} is still opening. To ${cur.name}: “${o.msg}” Send it?`); pendingSend={opening:cur, name:cur.name, text:o.msg}; sendRow(b); }
    else localReply(o.userText||'',`${cur.name} is still opening. It goes the moment it links.`);
    return true; }
  let d=null; try{ d=await postJSON('/session_start',{folder:o.folder, session:o.session||'', fresh:!!o.fresh, resume:!o.fresh, context:!!o.needsContext}); }catch(e){}
  if(!(d&&d.ok)){ const why=d&&d.message?d.message:'my server did not answer';
    localReply(o.userText||'',(/no earlier conversation/.test(why)?`${o.name} has no earlier conversation I can reopen, so there is nowhere to take that answer.`:`${o.name} wouldn’t open: ${why}.`)+(o.msg?' Nothing was sent.':'')); return true; }
  if(d.mode==='linked'){ try{ channels=(await (await fetch('/channels')).json()).channels||channels; }catch(e){}
    const ch=channels.find(c=>sameFolder(c.cwd,d.folder));
    if(ch&&o.msg){ offerSend(o.userText||'',ch,o.msg,'',false,!o.ask); return true; }
    localReply(o.userText||'',`${d.name} is already open and linked.`+(o.msg?' I couldn’t pass that on just now.':' What should I pass on?')); return true; }
  const st={tag:d.tag, name:d.name, folder:d.folder, mode:d.mode, t:Date.now(), msg:o.msg||'', confirmed:!o.ask, straight:!o.ask, done:false, failed:false, slow:false};
  opening=st;
  const line=d.mode==='fork'?`${d.name} is open in a window I can’t reach, so I’m opening a linked copy of it.`
    :d.mode==='resume'?pick([`Reopening ${d.name}.`,`Bringing ${d.name} back up.`])
    :o.fresh?`Opening a new session in ${d.name}.`:`${d.name} has no earlier conversation, so I’m opening a new one.`;
  if(st.msg && o.ask){ const b=localReply(o.userText||'',`${line} To ${d.name}: “${st.msg}” Send it?`); pendingSend={opening:st, name:d.name, text:st.msg}; sendRow(b); }
  else if(o.quiet && d.mode!=='fork' && !st.msg){ showUser(o.userText); showToast(line,'good'); }      // he has just said a few words of his own
  else localReply(o.userText||'',line);
  boardSoon(5000); watchOpening(st); return true; }
async function watchOpening(st){
  const fail=async line=>{ st.done=true; st.failed=true; const had=!!st.msg;
    if(pendingSend&&pendingSend.opening===st){ pendingSend=null; closeRows(); }
    if(had) holdTell(st);
    await whenQuiet(); localReply('',line+(had?' I’ve kept your message.':''),true); };
  for(;;){ await nap(1000); if(st.done) return;
    if(st.msg && !st.confirmed && !(pendingSend&&pendingSend.opening===st)) st.msg='';      // you said no, or moved on: nothing waits for the link
    let d=null; try{ d=await (await fetch('/session_started?tag='+encodeURIComponent(st.tag))).json(); }catch(e){}
    const age=Date.now()-st.t;
    if(d&&d.linked){ st.done=true; st.chan=d.linked;
      try{ channels=(await (await fetch('/channels')).json()).channels||channels; renderBoard(); }catch(e){} boardSoon(1500);
      if(!st.msg){ showToast(`${st.name} is linked.`,'good'); return; }
      if(!st.confirmed){ if(pendingSend&&pendingSend.opening===st) pendingSend.id=d.linked.id; return; }   // "Send it?" is still open: your yes sends it
      await whenQuiet(); await deliver({id:d.linked.id, name:st.name, text:st.msg, unasked:true}, '', st.straight); return; }
    if(d&&d.exited){ await fail(`${st.name} didn’t open: Claude Code closed again as soon as it started.`); return; }
    if(d&&d.known===false){ await fail(`I lost track of ${st.name}’s window, so I can’t tell whether it linked.`); return; }
    // Claude Code puts a prompt of its own in front of a session that loads his channel, every time it starts. Only
    // you can answer it; he never does. He says so once, and carries on waiting.
    if(d&&d.waiting && !st.slow && age>WAIT_SAY_MS){ st.slow=true; await whenQuiet(); if(st.done) continue;
      localReply('',`${st.name}’s window is waiting for you: Claude Code has a start-up prompt open.`+(st.msg&&st.confirmed?' Your message goes once it links.':''),true); }
    if(!st.slow && age>LINK_SLOW_MS){ st.slow=true; await whenQuiet(); if(st.done) continue;
      localReply('',`${st.name} is taking a while to link.`+(st.msg&&st.confirmed?' Your message goes when it does.':''),true); }
    if(age>LINK_MAX_MS){ await fail(`${st.name} never linked.`); return; } } }
// A project he knows, with no session linked to him: he opens it and passes the message on.
// asIs: an answer for the conversation that asked. It only ever goes to that conversation (reopened, or a copy of
// it), never to a new one that would not know the question.
async function tellUnlinked(text, q, name, msg, asIs, where, straight){ let d=null; try{ d=await (await fetch('/session_target?q='+encodeURIComponent(q))).json(); }catch(e){}
  if(!(d&&d.folder)){ localReply(text,`I can’t reach ${name}. It has no session linked to me, and I couldn’t find its folder.`); return true; }
  const row=rowFor(d.folder);
  return await openFor({folder:d.folder, name:d.name, session:(row&&row.sid)||'', msg, userText:text, ask:!straight, needsContext:!!asIs}); }
// Returns true when the text was a "tell <session> …" request (handled here), false otherwise.
// asIs: an answer, passed on word for word. where: {folder, running} of the board row it answers; the message can
// then only go to a session linked in that very folder. said: your own words this turn, when the model worded the
// request: with "Ask before sending" off it still asks unless you named the project yourself.
async function tellCommand(text, toName, message, asIs, where, said){ const m=toName===undefined?text.match(TELL_RE):[0,toName+' '+message]; if(!m) return false;
  try{ channels=(await (await fetch('/channels')).json()).channels||[]; }catch(e){}
  const cap=t=>t.charAt(0).toUpperCase()+t.slice(1), count=n=>n===2?'Two':String(n);
  const straight=mayGoStraight() && (toName===undefined || !!asIs || mentions(said||'',toName));
  if(where&&where.folder){ const msg=cap(String(message).trim()), cands=channels.filter(c=>sameFolder(c.cwd,where.folder));
    if(!msg) return false;
    if(cands.length===1){ offerSend(text,cands[0],msg,'',false,straight); return true; }
    if(cands.length>1){ pickRow(text,cands,msg,`${count(cands.length)} sessions in ${toName} are linked to me, and I can’t tell which of them asked.`); return true; }
    return await tellUnlinked(text, where.folder, toName, msg, asIs, where, straight); }
  const hit=splitTarget(m[1], channels.map(c=>c.name)); if(hit&&asIs) hit.text=String(message).trim();
  if(hit){ let cands=channels.filter(c=>squash(c.name)===squash(hit.name));
    if(cands.length>1 && tellHint && Date.now()-tellHint.t<180000 && squash(tellHint.name)===squash(hit.name)){      // you pressed TELL… on one of them
      const h=cands.filter(c=>tellHint.chanId?c.id===tellHint.chanId:sameFolder(c.cwd,tellHint.folder)); if(h.length===1) cands=h; }
    const ch=cands[0];
    if(!hit.text){ localReply(text,`What would you like me to tell ${ch.name}?`); return true; }
    const msg=cap(hit.text);
    if(cands.length>1){ pickRow(text,cands,msg,`${count(cands.length)} linked sessions are called ${ch.name}.`); return true; }
    offerSend(text,ch,msg,'',false,straight); return true; }
  const known=[...new Set([...((window.__sessions&&window.__sessions.sessions)||[]).map(x=>baseName(x.project)), ...projects.map(p=>p.name), ...((board&&board.projects)||[]).map(p=>p.name)])];
  const miss=splitTarget(m[1], known); if(miss&&asIs) miss.text=String(message).trim();
  if(miss && miss.text) return await tellUnlinked(text, miss.name, miss.name, cap(miss.text), asIs, null, straight);
  return false; }

// ---------- starting a Claude session in a folder, linked to Luke ----------
// "Luke, open Yarrow Panel." The server finds the real folder (it never guesses one) and a terminal opens there
// running Claude Code with Luke's channel, on the project's own conversation. A new, empty conversation is opened
// only when you ask for a new one (NEW_RE) or the project has none. He asks first in two cases only: the folder
// was not an exact match, or you asked for a second, separate session beside one that is working.
const START_RE=/^(?:please\s+)?(?:start|open|launch|begin|spin up|fire up|create|bring up)\s+(?:up\s+)?(?:a\s+|an\s+|another\s+|the\s+)?(?:new\s+|fresh\s+|linked\s+)?(?:claude(?:\s+code)?\s+)?session\s+(?:in|inside|for|on|at|under)\s+(.+?)[\s.!?]*$/i;
const RESUME_RE=/^(?:please\s+)?(?:continue|resume|reopen|re-open|pick up)\s+(?:the\s+|my\s+)?(?:claude(?:\s+code)?\s+)?(?:session\s+(?:in|for|on)\s+(.+?)|(.+?)\s+session)[\s.!?]*$/i;
const START_YES=/^(?:yes|yeah|yep|yup|start(?: it)?|open(?: it)?|go ahead|do it|ok(?:ay)?|sure|please do)\b[\s\w,.!’']{0,30}$/i;
const NEW_RE=/\b(?:new|fresh|another|second|separate|clean|empty|blank|from scratch)\b/i;
let pendingStart=null, queuedTell=null;      // queuedTell: a message kept because its window did not open or link
function startRow(bodyEl, folder){ bodyEl.insertAdjacentHTML('beforeend',`<div class="sendtext">${esc(folder)}</div>`);
  const row=document.createElement('div'); row.className='askrow'; row.innerHTML='<span class="askbtn yes">START</span><span class="askbtn">CANCEL</span>';
  const [y,n]=row.children; bodyEl.appendChild(row);
  y.onclick=()=>{ const ps=pendingStart; if(!ps) return; pendingStart=null; row.classList.add('done'); openSession(ps,'Start it.'); };
  n.onclick=()=>{ if(!pendingStart) return; pendingStart=null; row.classList.add('done'); localReply('Cancel.','Understood. Nothing was started.'); }; }
async function openSession(ps, yesText, quiet){ return await openFor({folder:ps.folder, name:ps.name, session:ps.session||'', fresh:!!ps.fresh, userText:yesText, quiet}); }
// named: asked for through the model or a board row, in any wording. reopen: its own conversation (false: a new one).
// row: {sid} of the board row that was pressed, so exactly that conversation is the one reopened.
async function startCommand(text, named, reopen, quiet, row){ let m=null, fresh=!reopen;
  if(named===undefined){ m=text.match(START_RE); fresh=!!m&&NEW_RE.test(text); if(!m){ m=text.match(RESUME_RE); fresh=false; } if(!m) return false; }
  const isPath=named!==undefined && /^(?:[A-Za-z]:[\\/]|[\\/]{2})/.test(named);      // a full path (a board row): taken exactly as it is
  const phrase=isPath?named.trim():(named!==undefined?named:(m[1]||m[2]||'')).replace(/^(?:the|my)\s+/i,'').replace(/\s+(?:folder|directory|project|repo)$/i,'').trim(); if(!phrase) return false;
  let d=null; try{ d=await (await fetch('/session_target?q='+encodeURIComponent(phrase))).json(); }catch(e){}
  if(!d){ localReply(text,'My server didn’t answer, so I couldn’t look for that folder.'); return true; }
  if(!d.folder){
    if(d.suggest&&d.suggest.length){ const name=baseName(d.suggest[0]);   // not an exact match: offer the real folder, never assume it
      const bodyEl=localReply(text,`I can’t find a folder called “${phrase}”. The closest I can see is ${name}. Shall I open it there?`);
      pendingStart={folder:d.suggest[0], fresh, name}; startRow(bodyEl, d.suggest[0]); }
    else localReply(text,`I can’t find a folder called “${phrase}” on C or D.`);
    return true; }
  if(d.linked && !fresh){ localReply(text,`${d.name} is already open and linked. What should I pass on?`); return true; }
  if(fresh && (d.running||d.linked)){   // one is already working there: a second, separate conversation is worth a yes
    const bodyEl=localReply(text,`${d.name} already has a session working. Start a second, separate one there?`);
    pendingStart={folder:d.folder, fresh:true, name:d.name}; startRow(bodyEl, d.folder); return true; }
  const sid=(row&&row.sid)||((rowFor(d.folder)||{}).sid)||'';
  await openFor({folder:d.folder, name:d.name, session:sid, fresh, userText:text, quiet}); return true; }   // you asked, and there is exactly one such folder: open it
