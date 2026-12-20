let channels=[], pendingSend=null, tellHint=null;      // tellHint: the board row whose TELL… you pressed
let pendingPick=null;                                  // "which one?": answered by a button, or by saying which
let opening=null;                                      // the window he is opening right now: {tag, name, folder, mode, t, msg, confirmed, straight, more, done}
let pendingAskOff=null, lastSent=null;                 // his one offer to stop asking "Send it?"; the last message that went without that question
// HOW YOUR WORDS REACHED HIM THIS TURN. Decides whether a message may go to a session without "Send it?" when you
// have switched that question off: never when the recogniser's text was mended or corrected, never for words said
// over his own voice, and by voice only when you said his name with it (or held the talk key). send() keeps its own
// copy for the actions that follow the model's reply, so a later turn can never lend its record to an earlier one.
let turnInfo={voice:false, fixed:false, barge:false, named:true, t:0}, overHim=false, heardNamed=false, keyTurn=false;
const closeRows=()=>document.querySelectorAll('.askrow').forEach(r=>r.classList.add('done'));
const nap=ms=>new Promise(r=>setTimeout(r,ms));
const quote=m=>{ m=String(m); return m.length>220?m.slice(0,200).replace(/\s+\S*$/,'')+'…':m; };
const postJSON=async(url,body)=>(await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})).json();
const cleanTurn=t=>!!t && Date.now()-t.t<120000 && !t.fixed && !t.barge && (!t.voice||t.named);
const mayGoStraight=inf=>S.askSend===false && cleanTurn(inf||turnInfo);
const rowFor=folder=>((board&&board.projects)||[]).find(p=>p.folder&&sameFolder(p.folder,folder))||null;
const knownNames=()=>[...new Set([...channels.map(c=>c.name), ...((window.__sessions&&window.__sessions.sessions)||[]).map(x=>baseName(x.project)), ...projects.map(p=>p.name), ...((board&&board.projects)||[]).map(p=>p.name)])].filter(Boolean);
// Is every word of the message one you said this turn? (A message the model worded for you goes without "Send it?"
// only then: what arrives must be your words, not its summary of something it was shown.)
function saidWords(said, msg){ const W=s=>(String(s||'').toLowerCase().match(/[a-z0-9’']+/g)||[]).map(squash).filter(Boolean);
  const have=new Set(W(said)), want=W(msg); return want.length>0 && want.every(w=>have.has(w)); }
function showUser(text){ if(!text) return; addMsg('user',text); history.push({role:'user',content:text,t:Date.now()}); saveHistory(); }
// WHAT HE HAS OPENED AND SENT in the last hour, as plain facts for the model (liveContext), so that "did it get
// that?" and "does it have the context from before?" are answered from what happened and not guessed.
let sessLog=[];
function logFact(line){ sessLog.push({t:Date.now(), line}); sessLog=sessLog.filter(e=>Date.now()-e.t<3600000).slice(-12); }
function factsText(){ const L=sessLog.filter(e=>Date.now()-e.t<3600000); if(!L.length) return '';
  return 'WHAT YOU OPENED AND SENT in the last hour, oldest first. These are facts about what you did; state them plainly when asked whether a session got a message or has its earlier context.\n'
    +L.map(e=>`- ${new Date(e.t).toLocaleTimeString([], {hour:'numeric', minute:'2-digit'})}: ${e.line}`).join('\n')+'\n'; }
const OPENED_AS={resume:'you reopened its own earlier conversation by its id, so it has that conversation’s whole history', fork:'you opened a linked copy of its conversation; the copy has the whole history up to that moment, and the old window is still open separately and did not get what you send', new:'you opened a new, empty conversation there; it knows nothing of earlier ones'};
// He waits for a gap before he speaks up about something that has just happened, so he never cuts himself or you off.
async function whenQuiet(ms){ const t0=Date.now(); while((busy||speaking||ttsBusy||hearingYou()) && Date.now()-t0<(ms||20000)) await nap(300); }
// Does `rest` begin with the name of a session? Every name that fits, longest first, each {name, text} with the
// words that follow it. More than one means the words can be read two ways ("The Anchored" + "Web to deploy", or
// "The Anchored Web" + "deploy"): he then asks which, and never chooses.
function splitTargets(rest, names){ const words=rest.trim().split(/\s+/), out=[], seen=new Set();
  for(const name of names.slice().sort((a,b)=>b.length-a.length)){ const want=squash(name); if(want.length<3||seen.has(want)) continue;
    for(let k=1;k<=Math.min(words.length,6);k++){ const got=squash(words.slice(0,k).join(''));
      if(got===want){ seen.add(want); out.push({name, text:words.slice(k).join(' ').replace(/^[\s:,;—–-]+/,'').replace(/^(?:to|that)\s+/i,'').trim()}); break; }
      if(!want.startsWith(got)) break; } }
  return out; }
function splitTarget(rest, names){ return splitTargets(rest,names)[0]||null; }
function sendRow(bodyEl){ const row=document.createElement('div'); row.className='askrow'; row.innerHTML='<span class="askbtn yes">SEND</span><span class="askbtn">CANCEL</span>';
  const [y,n]=row.children; bodyEl.appendChild(row);
  y.onclick=()=>{ const ps=pendingSend; if(!ps) return; pendingSend=null; row.classList.add('done'); deliver(ps,'Send it.'); };
  n.onclick=()=>{ const ps=pendingSend; if(!ps) return; pendingSend=null; if(ps.opening){ ps.opening.msg=''; saveOpening(); } row.classList.add('done'); localReply('Cancel.','Understood. Nothing was sent.'); }; }
// straight: it went without "Send it?", so he says back what he sent and to whom, and a mishearing is caught at once.
async function deliver(ps, yesText, straight){ closeRows();
  if(ps.opening && !ps.id){ const st=ps.opening;       // its window is still coming up: your yes is kept, and the message goes when the link is there
    if(st.failed){ holdTell(st); localReply(yesText,`${st.name} didn’t open, so nothing was sent. I’ve kept your message.`); return false; }
    st.confirmed=true; st.saidAt=Date.now(); if(st.waiting) st.saidWait=true; saveOpening();
    if(st.waiting){ localReply(yesText,`It goes once Enter is pressed in ${st.name}’s window.`); }      // one line, not three
    else localReply(yesText,`It goes the moment ${st.name} links.`);
    return true; }
  let d=null; try{ d=await postJSON('/session_send',{to:ps.id,text:ps.text}); }catch(e){}
  const ok=!!(d&&d.ok); let line=ok?`Sent to ${d.name}.`:`It didn’t go through: ${d&&d.message?d.message:'my server did not answer'}. Nothing was sent.`;
  if(ok && straight) line=`Sent to ${d.name}: “${quote(ps.text)}”`+(String(ps.text).length>220?' That’s how it began; all of it went.':'');
  if(ok && !straight && !ps.unasked && S.askSend!==false){      // after a few confirmed sends he offers, once ever, to stop asking
    let n=0, off=false; try{ n=(+localStorage.getItem('luke.sendYes')||0)+1; localStorage.setItem('luke.sendYes',String(n)); off=!!localStorage.getItem('luke.askOffer'); }catch(e){ off=true; }
    if(n>=3 && !off){ try{ localStorage.setItem('luke.askOffer','1'); }catch(e){} line+=' Shall I stop asking first, and just say back what I sent?'; pendingAskOff={until:Date.now()+60000}; } }
  localReply(yesText, line, !!ps.unasked);
  if(ok){ logFact(`${d.name} took your message “${quote(ps.text)}” (its session acknowledged receiving it).`); if(straight) lastSent={name:d.name, t:Date.now()}; watchPickup(d.name); boardSoon(4000); }
  else logFact(`A message for ${ps.name||'a session'} did NOT go through; nothing was sent.`);
  return ok; }
function setAskSend(on, userText){ S.askSend=!!on; saveSettings(); applySettingsUI();
  localReply(userText||'', on?'Understood. I’ll ask before I send anything to a session.':'Understood. I’ll send what you dictate and say back what I sent.'); }
// A session can be linked and still not be listening (its window may be sitting at one of Claude Code's own prompts).
// So after sending, look for signs of life in that session; stay quiet if there are, speak up once if there are not.
async function watchPickup(name){ const t0=Date.now();
  for(const pause of [8000,12000,25000]){ await new Promise(r=>setTimeout(r,pause));
    try{ const a=await (await fetch('/project_activity?name='+encodeURIComponent(name))).json();
      if(a.age_s!=null && a.age_s*1000 < Date.now()-t0+1500){ logFact(`${name} has been working since it took that message.`); return; } }catch(e){} }
  const msg=`${name} hasn’t reacted to that message. Its window may be waiting on one of Claude Code’s prompts.`;
  logFact(`${name} has not reacted to the message since; its window may be waiting on one of Claude Code’s prompts.`);
  if(busy||speaking||ttsBusy||standby) notify(msg,'warn','pickup:'+name); else localReply('',msg,true); }
// A message whose window failed to open, or never linked, is kept for ten minutes: if a session links in that folder
// after all, it is offered for sending (always with the question: time has passed since you said it). When the ten
// minutes are up he says that he has let it go.
function holdTell(st){ const text=st?[...(st.more||[]), st.msg].filter(Boolean).join(' '):''; if(text) queuedTell={name:st.name, folder:st.folder, text, t:Date.now()}; }
function checkQueuedTell(){ const q=queuedTell; if(!q) return;
  if(Date.now()-q.t>600000){ queuedTell=null; const line=`I’ve let go of the message I was keeping for ${q.name}. It was never sent.`;
    logFact(`The message “${quote(q.text)}” for ${q.name} was NOT sent: its window never linked, and you let the message go.`);
    if(busy||speaking||ttsBusy||standby) notify(line,'warn','kept:'+q.name); else localReply('',line,true); return; }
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
  if(cands[0].byName){ const m=cands.map((c,i)=>mentions(t,c.name)?i:-1).filter(i=>i>=0);      // two project names: the longest one you said
    return m.length?m.sort((a,b)=>squash(cands[b].name).length-squash(cands[a].name).length)[0]:-1; }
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
// Your words begin with two project names at once: he names both and asks. Answered by voice or by a button, and
// what follows always waits for "Send it?", whatever the setting.
function pickName(userText, hits, go){ hits=hits.slice(0,4);
  const bodyEl=localReply(userText, hits.map(h=>h.name).join(', or ')+'?'), row=document.createElement('div'); row.className='askrow';
  const add=(label,fn)=>{ const b=document.createElement('span'); b.className='askbtn'; b.textContent=label;
    b.onclick=()=>{ if(row.classList.contains('done')) return; row.classList.add('done'); pendingPick=null; fn(); }; row.appendChild(b); };
  hits.forEach(h=>add(h.name, ()=>go(h))); add('CANCEL', ()=>localReply('Cancel.','Understood. Nothing was sent.')); bodyEl.appendChild(row);
  pendingPick={cands:hits.map(h=>({name:h.name, cwd:'', byName:true})), choose:i=>go(hits[i]), row}; }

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
  if(o.ask){ const b=localReply(o.userText||'',`${cur.name} is still opening. To ${cur.name}: “${o.msg}” Send it?`+(n?' The earlier one goes first either way.':'')); pendingSend={opening:cur, name:cur.name, text:o.msg}; sendRow(b); }
  else localReply(o.userText||'',n?`${cur.name} is still opening. Both go the moment it links, the earlier one first.`:`${cur.name} is still opening. It goes the moment it links.`);
  return true; }
// The conversation is open in a window he cannot reach. Opening a copy puts a second session in that folder, and the
// old window never hears the message: that is yours to decide, so he says what is so and asks once.
function askCopy(o, d){ const row=rowFor(d.folder), working=!!(row&&row.state==='running'), beside=working?'a linked copy beside it':'a linked copy of it';
  const head=o.needsContext?`The ${d.name} session that asked is open in a window I can’t reach, so it needs your answer there.`:working?`${d.name} is busy in a window I can’t reach.`:`${d.name} is open in a window I can’t reach.`;
  const q=o.msg?(o.needsContext?` Or shall I send “${o.msg}” to ${beside}?`:` Send “${o.msg}” to ${beside}?`):` Open ${beside}?`;
  const b=localReply(o.userText||'',head+q);
  pendingStart={folder:d.folder, name:d.name, session:d.session||o.session||'', forkOk:true, msg:o.msg||'', needsContext:!!o.needsContext, nothing:o.msg?'Understood. Nothing was sent.':''};
  startRow(b, d.folder, o.msg?'SEND TO A COPY':'OPEN A COPY'); return true; }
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
  const line=d.mode==='fork'?`Opening a linked copy of ${d.name}. Its old window is still open.`
    :d.mode==='resume'?pick([`Reopening ${d.name}.`,`Bringing ${d.name} back up.`])
    :o.fresh?`Opening a new session in ${d.name}.`:`${d.name} has no earlier conversation, so I’m opening a new one.`;
  if(st.msg && o.ask){ const b=localReply(o.userText||'',`${line} To ${d.name}: “${st.msg}” Send it?`); pendingSend={opening:st, name:d.name, text:st.msg}; sendRow(b); }
  else if(o.quiet && d.mode!=='fork' && !st.msg){ showUser(o.userText); showToast(line,'good'); }      // he has just said a few words of his own
  else localReply(o.userText||'',line);
  boardSoon(5000); watchOpening(st); return true; }
async function watchOpening(st){
  const fail=async line=>{ st.done=true; st.failed=true; const had=!!(st.msg||st.more.length);
    if(pendingSend&&pendingSend.opening===st){ pendingSend=null; closeRows(); }
    if(had) holdTell(st);
    saveOpening(); logFact(`${st.name}’s window did not link (${line})${had?'; the message for it was NOT sent':''}.`);
    await whenQuiet(); localReply('',line+(had?' I’ve kept your message.':''),true); };
  const asking=()=>!!(pendingSend||pendingPick||pendingStart||pendingAccess||pendingAnswer);
  for(;;){ await nap(1000); if(st.done) return;
    if(st.msg && !st.confirmed && !(pendingSend&&pendingSend.opening===st)){ st.msg=''; saveOpening(); }      // you said no, or moved on: that one does not wait for the link
    let d=null; try{ d=await (await fetch('/session_started?tag='+encodeURIComponent(st.tag))).json(); }catch(e){}
    const age=Date.now()-st.t; st.waiting=!!(d&&d.waiting&&!d.linked);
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
      if(!st.confirmed){ if(pendingSend&&pendingSend.opening===st) pendingSend.id=d.linked.id; return; }   // "Send it?" is still open: your yes sends it
      await whenQuiet(); await deliver({id:d.linked.id, name:st.name, text:st.msg, unasked:true}, '', st.straight); return; }
    if(d&&d.exited){ const ex=d.exited;
      await fail(ex.closed?`${st.name}’s window was closed before it linked.`:(+ex.secs>15?`${st.name} closed again before it linked.`:`${st.name} didn’t open: Claude Code closed again as soon as it started.`)); return; }
    if(d&&d.known===false){ await fail(`I lost track of ${st.name}’s window, so I can’t tell whether it linked.`); return; }
    // Claude Code puts a prompt of its own in front of a session that loads his channel, every time it starts. Only
    // you can answer it; he never does. He says so once, with what it needs, and never while a question of his is
    // open or has just been asked (your yes would land on top of his voice). If you say yes after the prompt has
    // come up, the reply to your yes carries it instead (deliver).
    if(st.waiting && !st.saidWait && age>WAIT_SAY_MS && !asking() && Date.now()-(st.askedAt||0)>8000 && Date.now()-(st.saidAt||0)>5000){
      await whenQuiet(); if(st.done||asking()||st.saidWait) continue; st.saidWait=true; saveOpening();
      localReply('',`${st.name}’s window is waiting at Claude Code’s start-up prompt. It needs Enter there`+((st.msg&&st.confirmed)||st.more.length?', then your message goes.':'.'),true); }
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
    pendingStart={folder:d.folder, name:d.name, fresh:true, msg, nothing:'Understood. Nothing was started, and nothing was sent.'}; startRow(b, d.folder, 'START & SEND'); return true; }
  if(opt.confirm){
    const b=localReply(text,`${d.name} isn’t linked to me. ${opt.fresh?'Open a new session there':'Open it'} and send “${msg}”?`);
    pendingStart={folder:d.folder, name:d.name, session, fresh:!!opt.fresh, msg, needsContext:!!asIs, nothing:'Understood. Nothing was opened, and nothing was sent.'}; startRow(b, d.folder, 'OPEN & SEND'); return true; }
  return await openFor({folder:d.folder, name:d.name, session, fresh:!!opt.fresh, msg, userText:text, ask:!straight, needsContext:!!asIs}); }
// The message for one named project: to its linked session, or by opening it.
async function tellTo(text, hit, asIs, straight, opt){ opt=opt||{}; const cap=t=>t.charAt(0).toUpperCase()+t.slice(1), count=n=>n===2?'Two':String(n);
  let cands=opt.fresh?[]:channels.filter(c=>squash(c.name)===squash(hit.name));
  if(cands.length){
    if(cands.length>1 && tellHint && Date.now()-tellHint.t<180000 && squash(tellHint.name)===squash(hit.name)){      // you pressed TELL… on one of them
      const h=cands.filter(c=>tellHint.chanId?c.id===tellHint.chanId:sameFolder(c.cwd,tellHint.folder)); if(h.length===1) cands=h; }
    const ch=cands[0];
    if(!hit.text){ localReply(text,`What would you like me to tell ${ch.name}?`); return true; }
    const msg=cap(hit.text);
    if(cands.length>1){ pickRow(text,cands,msg,`${count(cands.length)} linked sessions are called ${ch.name}.`); return true; }
    offerSend(text,ch,msg,'',false,straight); return true; }
  if(hit.text) return await tellUnlinked(text, hit.name, hit.name, cap(hit.text), asIs, null, straight, opt);
  return false; }
// Returns true when the text was a "tell <session> …" request (handled here), false otherwise.
// asIs: an answer, passed on word for word. where: {folder, running, sid} of the board row it answers; the message
// can then only go to the conversation that asked (sid), never to another session that happens to be linked in the
// same folder. said: your own words this turn, when the model worded the request: with "Ask before sending" off it
// still asks unless you named the project yourself and every word of the message is one you said.
// inf: how the words of that turn reached him (send() hands its own copy to the actions that follow a reply).
async function tellCommand(text, toName, message, asIs, where, said, inf, opt){ const m=toName===undefined?text.match(TELL_RE):[0,toName+' '+message]; if(!m) return false;
  const info=inf||turnInfo;                                      // taken before anything is awaited
  try{ channels=(await (await fetch('/channels')).json()).channels||[]; }catch(e){}
  const cap=t=>t.charAt(0).toUpperCase()+t.slice(1), count=n=>n===2?'Two':String(n);
  const straight=mayGoStraight(info) && (toName===undefined || !!asIs || (mentions(said||'',toName) && saidWords(said,message)));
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
    const name=names.find(n=>squash(n)===squash(toName)); if(!name) return false;
    return await tellTo(text, {name, text:String(message).trim()}, asIs, straight, opt); }
  const hits=splitTargets(m[1], names); if(!hits.length) return false;
  if(hits.length>1){ pickName(text, hits, h=>{ tellTo('', h, false, false).then(ok=>{ if(!ok) localReply('',`What would you like me to tell ${h.name}?`); }); }); return true; }
  return await tellTo(text, hits[0], asIs, straight, opt); }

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
function startRow(bodyEl, folder, label){ bodyEl.insertAdjacentHTML('beforeend',`<div class="sendtext">${esc(folder)}</div>`);
  const row=document.createElement('div'); row.className='askrow'; row.innerHTML=`<span class="askbtn yes">${esc(label||'START')}</span><span class="askbtn">CANCEL</span>`;
  const [y,n]=row.children; bodyEl.appendChild(row);
  y.onclick=()=>{ const ps=pendingStart; if(!ps) return; pendingStart=null; row.classList.add('done'); openSession(ps,ps.msg?'Go ahead.':'Start it.'); };
  n.onclick=()=>{ const ps=pendingStart; if(!ps) return; pendingStart=null; row.classList.add('done'); localReply('Cancel.',ps.nothing||'Understood. Nothing was started.'); }; }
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
  const isPath=named!==undefined && /^(?:[A-Za-z]:[\\/]|[\\/]{2})/.test(named);      // a full path (a board row): taken exactly as it is
  const phrase=isPath?named.trim():(named!==undefined?named:(m[1]||m[2]||'')).replace(/^(?:the|my)\s+/i,'').replace(/\s+(?:folder|directory|project|repo)$/i,'').trim(); if(!phrase) return false;
  let d=null; try{ d=await (await fetch('/session_target?q='+encodeURIComponent(phrase))).json(); }catch(e){}
  if(!d){ localReply(text,'My server didn’t answer, so I couldn’t look for that folder.'); return true; }
  if(!d.folder){
    if(d.suggest&&d.suggest.length){ const name=baseName(d.suggest[0]);   // not an exact match: offer the real folder, never assume it
      const bodyEl=localReply(text,`I can’t find a folder called “${phrase}”. The closest I can see is ${name}. Shall I open it there?`);
      pendingStart={folder:d.suggest[0], fresh, name, msg:tail, askMsg:true}; startRow(bodyEl, d.suggest[0]); }
    else localReply(text,`I can’t find a folder called “${phrase}” on C or D.`);
    return true; }
  if(d.linked && !fresh){
    if(tail){ if(await tellCommand(text, d.name, tail, false, null, text, info)) return true; }
    localReply(text,`${d.name} is already open and linked. What should I pass on?`); return true; }
  if(fresh && (d.running||d.linked)){   // one is already working there: a second, separate conversation is worth a yes
    const bodyEl=localReply(text,`${d.name} already has a session working. Start a second, separate one there`+(tail?` and send “${tail}”?`:'?'));
    pendingStart={folder:d.folder, fresh:true, name:d.name, msg:tail, nothing:tail?'Understood. Nothing was started, and nothing was sent.':''}; startRow(bodyEl, d.folder, tail?'START & SEND':''); return true; }
  const sid=fresh?'':((row&&row.sid)||((rowFor(d.folder)||{}).sid)||'');
  if(opt.confirm){ const bodyEl=localReply(text,fresh?`Open a new session in ${d.name}?`:`Open ${d.name}?`);
    pendingStart={folder:d.folder, name:d.name, session:sid, fresh, askAfter:!!opt.askAfter, nothing:'Understood. Nothing was opened.'}; startRow(bodyEl, d.folder, 'OPEN'); return true; }
  await openFor({folder:d.folder, name:d.name, session:sid, fresh, userText:text, quiet, msg:tail, ask:!mayGoStraight(info), askAfter:!!opt.askAfter}); return true; }   // you asked, and there is exactly one such folder: open it
