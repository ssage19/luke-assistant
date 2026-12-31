// ---------- the project board ----------
// One panel per project that has moved in the last day, the ones waiting on you first. The server reads the sessions
// and (in Claude mode) has each one summed up in a sentence or two; the page only shows what it is handed.
// Everything in a panel comes from a session's transcript, so it is always put on the page as plain text.
let board=null, boardAt=0, boardOpen='', boardBusy=false, boardTimer=null, chanKey='';
const boardRows=new Map(), pageT0=Date.now();
const BOARD_LAB={needs_you:'Needs you', running:'Running', done:'Done', stalled:'Stalled', idle:'Idle'};
const ACT_LAB={yes:'Yes', no:'No', reply:'Reply…', answer:'Answer', ask:'Ask', look:'Look', tell:'Tell…', open:'Open & Link', fresh:'New Session'};
const ROW_SHOWN=3;      // Hick's law: at most one prominent and two plain actions on a row; the rest are under More
const ACT_TIP={yes:'Answer its question “Yes”, to the conversation that asked', no:'Answer its question “No”, to the conversation that asked', reply:'Give it your own answer', answer:'Give it your answer. I show you the words before anything is sent', ask:'Where it stands, from what was said in its session', look:'Its recent commits and changed files, read-only',
  tell:'Pass it a message', open:'Reopen this conversation with everything it knows, linked to me. If its window is still open I link a copy of it', fresh:'Start a new, empty conversation there, linked to me'};
// Linked means a session with my channel is open in this project's own folder. Sharing a folder name is not enough.
const isLinked=p=>!!p.linked||(p.folder?channels.some(c=>sameFolder(c.cwd,p.folder)):channels.some(c=>c.name===p.name));
function boardList(){ const ps=((board&&board.projects)||[]).map(p=>({...p, linked:isLinked(p)}));
  const idle=channels.filter(c=>!ps.some(p=>p.folder?sameFolder(p.folder,c.cwd):p.name===c.name))      // linked, with nothing said in it yet
    .map(c=>({id:'ch:'+c.id, name:c.name, folder:c.cwd||'', chanId:c.id, state:'idle', age_s:null, purpose:(channels.some(x=>x.id!==c.id&&squash(x.name)===squash(c.name))||ps.some(p=>squash(p.name)===squash(c.name)))?(c.cwd||''):'', standing:'Linked, and waiting for your word.', question:'', linked:true, running:false, chan:true}));
  const shown=ps.filter(p=>!rowHidden(p));                                  // DONE rows the user closed (32-board-close.js)
  return [...shown.filter(p=>p.state==='needs_you'), ...shown.filter(p=>p.state!=='needs_you'), ...idle]; }
// For the model: one question as it always was, several as a numbered run.
const asksCtx=p=>{ const qs=qsOf(p); return !qs.length?'':qs.length===1?` What it is asking the user — "${qs[0]}"`:` What it is asking the user (${qs.length} questions) — `+qs.map((q,i)=>`${i+1}. "${q}"`).join(' '); };
const rowPressed=p=>{ try{ return CARDS.pressed.get(cardKey(p.folder,p.name))||null; }catch(e){ return null; } };     // answered from a card or the row a moment ago
function rowActions(p){ if(p.chan) return ['tell'];
  const a=[], qs=rowPressed(p)?[]:qsOf(p);
  if(rowPressed(p) && p.state==='needs_you'){ a.push('ask','look'); if(p.linked) a.push('tell'); else a.push('open','fresh'); return a; }      // no stale Yes / No / Answer
  if(p.state==='needs_you' && !p.wait && qs.length===1 && isYesNo(qs[0])) a.push('yes','no','reply');      // answer on the row: Yes / No / Reply… (38-cards.js)
  else if(p.state==='needs_you' && !p.wait && qs.length) a.push('answer'); a.push('ask','look');      // nothing put to you: nothing to answer      // a permission prompt is answered in its own window, never by me
  if(p.linked) a.push('tell'); else a.push('open','fresh');
  return a; }
function toggleRow(id){ const was=boardOpen, grow=[boardRows.get(id), boardRows.get(was)].filter(Boolean);
  growRows(grow, ()=>{ boardOpen=(boardOpen===id)?'':id; boardRows.forEach((el,k)=>el.classList.toggle('open',k===boardOpen)); rowMenu(null); try{ rowExt(id); }catch(e){ console.warn('LUKE row panel:',e); } }); }   // the row grows in place into its detail (35-design.js)
function makeRow(id){ const el=document.createElement('div'); el.className='prow'; el.dataset.id=id; el.tabIndex=0;
  el.innerHTML='<div class="pmeta"><span class="ptag"></span><span class="pright"><span class="plive" title="Reported by the session itself" hidden>Live</span><span class="plink" title="Linked: I can pass it a message">Linked</span><span class="pago"></span><span class="pclose" role="button" tabindex="0" aria-label="Close this finished project" hidden>✕</span></span></div><div class="pname"></div><div class="ppurp"></div><div class="pstand"></div><div class="pq"></div><div class="pwant"></div><div class="pcost"></div><div class="pacts"></div>';
  el.onclick=e=>{ if(e.target.closest('.pext')) return; if(e.target.closest('.pclose')){ e.stopPropagation(); if(el._p) closeRow(el._p); return; }
    const mi=e.target.closest('.pmenu button'); if(mi){ rowMenu(null); rowAct(id,mi.dataset.act); return; }
    if(e.target.closest('.pmenu')) return;
    const b=e.target.closest('.pbtn'); if(b){ if(b.dataset.act==='more') rowMenu(el,b); else rowAct(id,b.dataset.act); return; } toggleRow(id); try{ termRowClick(el._p); }catch(err){ console.warn('LUKE sessions:',err); } };
  el.onkeydown=e=>{ if((e.key==='Enter'||e.key===' ') && e.target.classList.contains('pclose')){ e.preventDefault(); e.stopPropagation(); if(el._p) closeRow(el._p); return; }
    if((e.key==='Enter'||e.key===' ') && e.target===el){ e.preventDefault(); toggleRow(id); } };
  return el; }
const setText=(el,t)=>{ if(el.textContent!==t) el.textContent=t; };
// Fills a panel in place and touches only what differs, so hovering, an open panel and a half-read line survive every poll.
// Everything a project is asking, in the order asked. An entry from before there could be several has only `question`.
// A wait (permission, a form in its window) carries its one line as it is; anything else must read as a question put to
// you (isQuestion, 38-cards.js): "Nothing is waiting on you." is never one (seen 2026-12-18).
const qsOf=p=>{ if(!p||p.state!=='needs_you') return []; const a=(Array.isArray(p.questions)?p.questions:[]).map(q=>String(q||'').trim()).filter(Boolean);
  const all=(a.length?a:[String(p.question||'').trim()].filter(Boolean)).slice(0,6);
  return p.wait?all:all.filter(isQuestion); };
// One question is the plain line it always was; several are a short numbered list. Plain text only, touched only when it differs.
function fillQ(el,qs){ const k=qs.join('\n'); if(el._k===k) return; const fresh=el._k!==undefined && !!k; el._k=k;
  if(fresh){ el.classList.remove('new'); void el.offsetWidth; el.classList.add('new'); }      // a new question wipes in (an occasional moment)
  if(qs.length<2){ el.classList.remove('multi'); el._lt=''; setLong(el,qs[0]||'',{max:140}); return; }      // long things shorten (38-cards.js)
  el._lt=''; el.classList.remove('lt','open');
  el.classList.add('multi'); el.textContent='';
  qs.forEach((q,i)=>{ const d=document.createElement('div'), n=document.createElement('span'), t=document.createElement('span');
    d.className='pqi'; n.className='pqn'; n.textContent=String(i+1); t.className='pqt'; setLong(t,q,{max:140}); d.append(n,t); el.appendChild(d); }); }
function fillRow(el,p){ const qs=qsOf(p), q=qs[0]||'';
  const perm=p.state==='needs_you' && p.wait==='permission';
  const small=compactRow(p), cls='prow '+p.state+(perm?' perm':'')+(q?' hasq':'')+(p.id===boardOpen?' open':'')+(small?' compact':'')+(isFocusRow(p)?' focus':''); if(el.className!==cls) el.className=cls;
  el._p=p; { const tt=small?String(p.standing||p.purpose||''):''; if(el.title!==tt) el.title=tt; }
  setText(el.querySelector('.ptag'), perm?'Permission':(p.state==='needs_you'&&rowPressed(p))?'Answered':(BOARD_LAB[p.state]||stateWord(String(p.state||'').toUpperCase())));
  const lv=el.querySelector('.plive'); if(lv && lv.hidden!==!p.live) lv.hidden=!p.live;
  const xc=el.querySelector('.pclose'); if(xc){ const can=p.state==='done'&&!p.chan; if(xc.hidden!==!can) xc.hidden=!can; if(can){ const tt=closeTip(p); if(xc.title!==tt) xc.title=tt; } }
  const pw=el.querySelector('.pwant'); if(pw) setLong(pw, perm?String(p.wants||''):'', {max:70});
  setText(el.querySelector('.pname'), p.name||'');
  const lk=el.querySelector('.plink'), un=!p.linked&&!!p.open, lt=un?'Not linked':'Linked'; if(lk.hidden!==!(p.linked||un)) lk.hidden=!(p.linked||un);
  if(lk.textContent!==lt){ lk.textContent=lt; lk.classList.toggle('off',un); lk.title=un?'Open in a window I can’t reach. I can only pass it a message through a linked copy':'Linked: I can pass it a message'; }
  setText(el.querySelector('.pago'), p.age_s==null?'':ago(Math.max(0,Math.round(p.age_s+(Date.now()-boardAt)/1000))));
  setText(el.querySelector('.ppurp'), p.purpose||'');
  setText(el.querySelector('.pstand'), p.standing||'');
  fillQ(el.querySelector('.pq'), qs);
  setText(el.querySelector('.pcost'), rowCost(p));
  const acts=rowActions(p), key=acts.join(','), host=el.querySelector('.pacts');
  if(host.dataset.k!==key){ host.dataset.k=key; host.innerHTML='';
    const lim=acts[0]==='yes'?ROW_SHOWN+1:ROW_SHOWN;                // Yes / No / Reply… sit together, the rest under More
    const shown=acts.length>lim?acts.slice(0,lim-1):acts, rest=acts.slice(shown.length);
    shown.forEach(a=>{ const b=document.createElement('span'); b.className='pbtn'+(a==='answer'||a==='yes'?' go':''); b.dataset.act=a; b.textContent=ACT_LAB[a]; b.title=ACT_TIP[a]; host.appendChild(b); });
    if(rest.length){ const m=document.createElement('span'); m.className='pbtn more'; m.dataset.act='more'; m.dataset.more=rest.join(','); m.title='More: '+rest.map(a=>ACT_LAB[a]).join(', ');
      m.setAttribute('aria-haspopup','menu'); m.setAttribute('aria-label','More actions');
      m.innerHTML='<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/><circle cx="5" cy="12" r="1"/></svg>More'; host.appendChild(m); } } }
// Say the cost upfront: what a message to this project would do, before anything is sent.
function rowCost(p){ if(!p||p.chan) return p&&p.chan?'A message goes straight in.':'';
  if(p.wait==='permission') return 'It is waiting at a permission prompt: answer it in its session.';
  if(p.linked) return p.state==='running'?'A message waits until it is free, then goes in.':'A message goes straight in.';
  if(p.open) return 'Open in a window I can’t reach: a message opens a linked copy beside it (the conversation is kept).';
  return 'A message reopens its conversation first, then goes in.'; }
// The overflow menu of a row ("More"), and closing it.
function rowMenu(el,btn){ document.querySelectorAll('.pmenu').forEach(m=>m.remove()); if(!el||!btn) return;
  const m=document.createElement('div'); m.className='pmenu'; m.setAttribute('role','menu');
  for(const a of (btn.dataset.more||'').split(',').filter(Boolean)){ const b=document.createElement('button'); b.type='button'; b.dataset.act=a; b.setAttribute('role','menuitem');
    b.innerHTML=esc(ACT_LAB[a])+'<small>'+esc(ACT_TIP[a]||'')+'</small>'; m.appendChild(b); }
  m.style.left=(btn.offsetLeft)+'px'; m.style.top=(btn.offsetTop+btn.offsetHeight+4)+'px'; btn.parentNode.style.position='relative'; btn.parentNode.appendChild(m);
  m.addEventListener('keydown',e=>{ const its=[...m.querySelectorAll('button')], i=its.indexOf(document.activeElement);
    if(e.key==='Escape'){ e.preventDefault(); e.stopPropagation(); rowMenu(null); btn.focus(); }
    else if(e.key==='ArrowDown'||e.key==='ArrowUp'){ e.preventDefault(); its[(i+(e.key==='ArrowDown'?1:-1)+its.length)%its.length].focus(); } });
  const first=m.querySelector('button'); if(first) setTimeout(()=>first.focus(),0); }
document.addEventListener('pointerdown',e=>{ if(!e.target.closest('.pmenu')&&!e.target.closest('.pbtn.more')) rowMenu(null); });
function renderBoard(){ const host=$('sessList'), cnt=$('sessCount');
  if(!board){ if(!host.firstChild) host.innerHTML='<div class="sempty visually-hidden" data-k="wait">Reading your projects…</div><div class="skel" aria-hidden="true"><i></i><i></i><i></i></div><div class="skel" aria-hidden="true"><i></i><i></i><i></i></div><div class="skel" aria-hidden="true"><i></i><i></i><i></i></div>'; return; }
  host.querySelectorAll('.skel').forEach(s=>s.remove());
  const list=boardList(), need=list.filter(p=>p.state==='needs_you').length, run=list.filter(p=>p.state==='running').length;
  const label=[need?need+(need===1?' needs you':' need you'):'', run?run+' running':''].filter(Boolean).join(' · ')||(list.length?'All quiet':'None');
  setText(cnt,label); const pc='pill'+(need?' needs':''); if(cnt.className!==pc) cnt.className=pc;
  try{ const tb=$('tabNeed'); if(tb){ const t=need?String(need):''; if(tb.textContent!==t) tb.textContent=t; tb.hidden=!need; if(typeof badgePop==='function') badgePop(tb); } }catch(e){}
  try{ clearDoneBtn(list.filter(p=>p.state==='done'&&!p.chan).length); }catch(e){}
  const empty=host.querySelector('.sempty');
  if(!list.length){ if(!empty||empty.dataset.k!=='none'){ host.innerHTML='<div class="sempty" data-k="none">None of your projects has moved in the last day.</div>'; boardRows.clear(); boardOpen=''; } return; }
  if(empty) empty.remove();
  const snap=typeof flipSnap==='function'?flipSnap([...boardRows.values()]):null, first=!boardRows.size;      // (2026-12-19) rows glide to new places; the first rows come in one after another
  boardDense=list.length>=5;                                       // ux8: five or more, and the quiet ones take one line each
  const ids=new Set(list.map(p=>p.id));
  for(const [id,el] of [...boardRows]){ if(!ids.has(id)){ el.remove(); boardRows.delete(id); if(boardOpen===id) boardOpen=''; } }
  list.forEach(p=>{ let el=boardRows.get(p.id); if(!el){ el=makeRow(p.id); boardRows.set(p.id,el); } fillRow(el,p); });
  let at=host.firstElementChild;                                  // put them in order, moving only the ones that are out of place
  list.forEach(p=>{ const el=boardRows.get(p.id); if(el===at) at=at.nextElementSibling; else host.insertBefore(el,at); });
  try{ if(first) boardFirstIn(list.map(p=>boardRows.get(p.id))); else flipPlay(snap); }catch(e){} }
async function refreshBoard(){ if(boardBusy||asleepPage||standby) return; boardBusy=true;      // nobody is looking: ask for nothing
  try{ const d=await (await fetch('/board?hours=24')).json(); if(d&&Array.isArray(d.projects)){ board=d; boardAt=Date.now(); } }catch(e){}
  boardBusy=false; try{ renderBoard(); checkNeedsYou(); checkReplied(); checkFinished(); }catch(e){ console.error('board',e); } try{ termAlerts(); }catch(e){} try{ fillRowPreset(); usageCheck(); }catch(e){}
  try{ cardsRender(); termSummary(); }catch(e){ console.warn('LUKE cards:',e); } }
// SESSION EVENTS. Claude Code sessions tell his server what they are doing (a permission prompt, a turn over, a window
// closed). The server counts those reports in /stats; when the count moves the board is read again at once.
let evSeq=null, evTimer=null;
// Installed, but no session has reported since his server started: the rows are still read from the transcripts.
// One quiet line says so, and goes with the first report.
function evNote(e){ try{ const host=$('sessList'); if(!host) return; let n=$('sessNote');
    const show=!!(e&&e.hooks&&e.received===0&&board&&Array.isArray(board.projects)&&board.projects.length&&!asleepPage&&!standby);
    if(!show){ if(n) n.remove(); return; }
    if(!n){ n=document.createElement('div'); n.id='sessNote'; n.className='snote'; n.textContent='No live reports yet. Sessions opened before the link was added report once reopened.'; host.parentNode.insertBefore(n,host.nextSibling); } }catch(_){} }
function evSeen(e){ evNote(e); if(!e||typeof e.seq!=='number') return;
  if(evSeq===null||e.seq<evSeq){ evSeq=e.seq; return; }           // the first reading, or his server restarted
  if(e.seq===evSeq) return; evSeq=e.seq;
  if(asleepPage||standby) return;
  clearTimeout(evTimer); const go=()=>{ if(boardBusy){ evTimer=setTimeout(go,700); return; } refreshBoard(); }; evTimer=setTimeout(go,150); }
function pollBoard(){ clearTimeout(boardTimer); refreshBoard().finally(()=>{ boardTimer=setTimeout(pollBoard, document.hidden?60000:20000); }); }
function boardSoon(ms){ setTimeout(refreshBoard, ms||1500); }
function rowAct(id,act){ const el=boardRows.get(id), p=el&&el._p; if(!p||standby||asleepPage) return;
  if(act==='ask'){ if(!modelUp){ showToast('The model isn’t ready yet — one moment.','crit'); return; } askSession({id:p.id, project:p.name}); }
  else if(act==='look') lookProject(p);
  else if(act==='tell'){ tellHint={name:p.name, folder:p.folder||'', chanId:p.chanId||'', t:Date.now()}; const ta=$('in'); ta.value='Tell '+p.name+' '; autoGrow(); ta.focus(); try{ ta.setSelectionRange(ta.value.length,ta.value.length); }catch(e){} }
  else if(act==='open') startCommand('', p.folder||p.name, true, false, {sid:p.sid||''});      // this row's conversation, by its id
  else if(act==='fresh') startCommand('', p.folder||p.name, false);
  else if(act==='answer'||act==='reply') answerPrompt(p);
  else if(act==='yes'||act==='no'){ const b=el.querySelector(`.pbtn[data-act="${act}"]`); pulse(el);
    cardAnswer({key:cardKey(p.folder,p.name), name:p.name, folder:p.folder||'', row:p}, b||el, act==='yes'?'Yes.':'No.').then(()=>{ el.querySelector('.pacts').dataset.k=''; fillRow(el,p); }); fillRow(el,p); } }

// ---------- a project is asking you something ----------
// When a project newly needs you he says so once, in one line, with the question the board was given, or with how
// many it has and the first of them; the rest are on the board (the model is
// not asked). He spoke up unasked, so he does not start listening without his name, and only something that reads as
// a reply (said to him, or typed) is offered as your answer; anything else is an ordinary request. Press ANSWER and
// what you say next is the answer. Either way it goes down the ordinary "tell" path: he shows the words and sends
// only after "send it". Say "later", or nothing for twenty seconds, and it simply stays on the board.
let pendingAnswer=null, paTimer=null, nyFirst=true, nyRetry=null, nySeen=loadSeen(), nyAsked=loadAsked(), nyV2=false;
try{ nyV2=localStorage.getItem('luke.needsV')==='2'; }catch(e){}
const LATER_RE=/^(?:no[\s,.]+)?(?:later|not now|not yet|not right now|leave it|never ?mind|cancel|skip(?: it| that)?|ignore (?:it|that)|maybe later|in a (?:bit|minute|moment|while)|i(?:'|’)?ll (?:do|answer|get to|look at|deal with) (?:it|that) later)\b[\s\w,.!’']{0,30}$/i;
const NUM_WORD=['No','One','Two','Three','Four','Five','Six','Seven','Eight','Nine'];
const numWord=n=>(NUM_WORD[n]||String(n)).toLowerCase();
function loadSeen(){ try{ const o=JSON.parse(localStorage.getItem('luke.needsSeen')||'{}'); return (o&&typeof o==='object'&&!Array.isArray(o))?o:{}; }catch(e){ return {}; } }
function saveSeen(){ const o={}; Object.keys(nySeen).sort((a,b)=>nySeen[b]-nySeen[a]).slice(0,60).forEach(k=>o[k]=nySeen[k]); nySeen=o;
  try{ localStorage.setItem('luke.needsSeen',JSON.stringify(o)); }catch(e){} }
// What he has told you of (or kept quiet about), by project: which report was asking, and its questions as worded then.
function loadAsked(){ try{ const o=JSON.parse(localStorage.getItem('luke.needsAsked')||'{}'), out={}; if(o&&typeof o==='object'&&!Array.isArray(o)) Object.keys(o).forEach(k=>{ const a=o[k];
    if(a&&typeof a==='object') out[k]={r:String(a.r||''), turn:String(a.turn||''), qs:(Array.isArray(a.qs)?a.qs:[]).map(String).slice(0,12), t:+a.t||0}; }); return out; }catch(e){ return {}; } }
function saveAsked(){ const o={}; Object.keys(nyAsked).sort((a,b)=>nyAsked[b].t-nyAsked[a].t).slice(0,40).forEach(k=>o[k]=nyAsked[k]); nyAsked=o;
  try{ localStorage.setItem('luke.needsAsked',JSON.stringify(o)); }catch(e){} }
// Once per report. The server names the report that is asking (ask_id), so the same report never speaks twice, however
// its questions are worded by the summary and however many of them the summary finds. Without that name: the question.
const nyKey=p=>p.id+'|'+(p.ask_id?'r:'+p.ask_id:squash(qsOf(p)[0]||'').slice(0,160));
// A wait only its own window can end (a permission prompt, a tool's form). One short line, once; nothing to send, so no ANSWER.
// A permission prompt is said only when Claude Code itself has confirmed that nobody has answered it (wait_sure: its own
// notice, about six seconds in). Never on age alone: the session reports the request, not your answer, so a command you
// allowed at once and that then runs for a minute would otherwise be announced as waiting.
const PERM_QUIET_MS=120000, BOARD_FRESH_MS=3000;                  // one such line per project in two minutes; said only from a board this fresh
const permSaid={}; let nyFreshAt=0, finFreshAt=0;
const permQuiet=p=>Date.now()-(permSaid[p.id]||0)<PERM_QUIET_MS;
// Before a line about a wait or a finish is said after a delay, the board is read again: what it says may be over.
// True when a fresh read has been asked for (the caller returns; refreshBoard runs the check again).
function staleBoard(which){ if(Date.now()-boardAt<=BOARD_FRESH_MS) return false;
  const last=which==='fin'?finFreshAt:nyFreshAt; if(Date.now()-last>5000){ if(which==='fin') finFreshAt=Date.now(); else nyFreshAt=Date.now(); setTimeout(refreshBoard,0); }
  return true; }
// Where the wait is: a session in Luke's own pane has a tab here, not a window of its own (seen in the demo, 2026-12-17).
const inMyPane=p=>typeof TERM!=='undefined' && Array.isArray(TERM.rows) && TERM.rows.some(r=>r.alive && p.folder && r.folder && sameFolder(r.folder,p.folder));
function waitLine(ps){ const perm=ps.every(p=>p.wait==='permission'), what=perm?'for your permission':'on you';
  if(ps.length>1) return `${NUM_WORD[ps.length]||ps.length} projects are waiting ${what}` + (ps.every(inMyPane)?' here in their tabs.':ps.some(inMyPane)?'.':' in their windows.');
  return `${ps[0].name} is waiting ${what}` + (inMyPane(ps[0])?' in its tab here.':' in its window.'); }
// You are in the middle of saying something (an utterance is open, a sentence is being written out, the talk key is
// held), or the voice check has the microphone: nothing is said unasked until that is over.
const hearingYou=()=>{ try{ return !!((vad&&vad.utt)||sttPending>0||hold.on||hold.opening||tune.on||tune.open||tune.starting); }catch(e){ return false; } };
const sayBusy=()=>!!(busy||speaking||ttsBusy||pendingSend||pendingStart||pendingPick||pendingAccess||pendingAnswer||pendingDo||compose||pendingFor||queuedTell||(opening&&!opening.done&&opening.msg)||$('in').value.trim()||Date.now()-pageT0<5000||(!welcomed&&Date.now()-pageT0<15000)||hearingYou());
const nyOldKey=p=>p.id+'|'+squash(p.question||'').slice(0,160);      // the key as it was before reports had a name
const Q_SMALL=new Set('the and for you your its with that this should shall would could does did are can will may want like have has'.split(' '));
const qWords=q=>new Set(String(q||'').toLowerCase().replace(/[^a-z0-9 ]+/g,' ').split(/\s+/).filter(w=>w.length>2&&!Q_SMALL.has(w)));
// The same question again: every telling word of the shorter one is in the other (one changed word is a new question).
function sameQ(a,b){ const A=qWords(a), B=qWords(b); if(!A.size||!B.size) return squash(a)===squash(b); let n=0; A.forEach(w=>{ if(B.has(w)) n++; }); return n===Math.min(A.size,B.size); }
// A new report that only asks again what he has already told you of, with no word from you in the session since.
function askedBefore(p){ if(p.wait) return false; const a=nyAsked[p.id], qs=qsOf(p); return !!(a && a.qs.length && qs.length && p.ask_id && a.r!==p.ask_id && a.turn===String(p.turn||'') && qs.every(q=>a.qs.some(x=>sameQ(q,x)))); }
const askVerb=q=>(/\?\s*[”"’']?$/.test(q)||/^(?:should|shall|do|does|did|is|are|can|could|would|will|which|what|how|where|when|who|whether)/i.test(q))?'is asking':'is waiting on you';      // only call it a question when it is one
function askLine(p){ const qs=qsOf(p), q=qs[0]||''; try{ setFocus(p.name, p.folder); }catch(e){}
  if(qs.length>1) return `${p.name} has ${numWord(qs.length)} questions for you. The first: “${q}”`;
  return q?`${p.name} ${askVerb(q)}: “${q}”`:`${p.name} is waiting on you.`; }
function checkNeedsYou(){ clearTimeout(nyRetry); if(!board||standby||asleepPage) return;
  const first=nyFirst, upgraded=nyV2; nyFirst=false; let dirty=false;
  if(!nyV2){ nyV2=true; try{ localStorage.setItem('luke.needsV','2'); }catch(e){} }
  // Keep what was said in step with the board: a report still asking keeps every wording its questions have had; a
  // project that has moved on (you answered, it went back to work) starts afresh, so its next question is a new one.
  board.projects.forEach(p=>{ const a=nyAsked[p.id]; if(!a) return;
    if(p.state!=='needs_you'){ if(a.qs.length){ a.qs=[]; dirty=true; } }
    else if(a.r && a.r===p.ask_id && a.qs.length){ qsOf(p).forEach(q=>{ q=q.slice(0,200); if(!a.qs.includes(q) && a.qs.length<12){ a.qs.push(q); dirty=true; } }); } });
  if(dirty) saveAsked();
  const fresh=board.projects.filter(p=>p.state==='needs_you' && (p.wait || qsOf(p).length) && !(nyKey(p) in nySeen));      // a "question" that is not one is never said
  if(!fresh.length) return;
  const mark=ps=>{ ps.forEach(p=>{ nySeen[nyKey(p)]=Date.now(); if(p.wait) return; nyAsked[p.id]={r:String(p.ask_id||''), turn:String(p.turn||''), qs:qsOf(p).map(q=>q.slice(0,200)), t:Date.now()}; }); saveSeen(); saveAsked(); };
  if(!S.watch){ mark(fresh); return; }                             // the setting is off: note them, say nothing, now or later
  // already waiting a good while when this window opened: it is on the board, and that is enough
  const old=first?fresh.filter(p=>(p.wait?(p.wait_s||0):p.age_s)>900):[];
  // said before this page knew reports by name (looked at once, the first time this version runs)
  const was=upgraded?[]:fresh.filter(p=>!old.includes(p) && p.question && (nyOldKey(p) in nySeen));
  // a new report asking the same again
  const again=fresh.filter(p=>!old.includes(p) && !was.includes(p) && askedBefore(p));
  const quiet=[...old, ...was, ...again]; if(quiet.length) mark(quiet);
  const tell=fresh.filter(p=>!quiet.includes(p)); if(!tell.length) return;
  const waits=tell.filter(p=>p.wait);
  if(waits.length){ const rest=tell.filter(p=>!p.wait);
    // you are working through that project's prompts: it was said a moment ago, the row shows the rest
    const hush=waits.filter(p=>p.wait==='permission'&&p.wait_sure&&permQuiet(p)); if(hush.length) mark(hush);
    const live=waits.filter(p=>!hush.includes(p)), due=live.filter(p=>p.wait!=='permission'||p.wait_sure);
    if(due.length){
      if(sayBusy()){ nyRetry=setTimeout(checkNeedsYou,4000); return; }
      if(staleBoard('ny')){ nyRetry=setTimeout(checkNeedsYou,5000); return; }      // waited to speak: make sure it is still true
      mark(due); due.forEach(p=>{ if(p.wait==='permission') permSaid[p.id]=Date.now(); }); noticeSay(waitLine(due));      // said; shown as its card, not a message
      if(rest.length||due.length<live.length) nyRetry=setTimeout(checkNeedsYou,8000);
      return; }
    // not confirmed yet: his server says so when it is (events.seq), or drops the wait when it was answered
    if(!rest.length) return;
    tell.splice(0,tell.length,...rest); }
  if(tell.some(p=>!p.summarised && p.age_s<(p.pending?90:45))){ nyRetry=setTimeout(refreshBoard,6000); return; }   // its question is being put into a sentence: wait for that
  // one thing at a time: never over a reply, another question of his, something you are typing or saying, or the voice check
  if(sayBusy()){ nyRetry=setTimeout(checkNeedsYou,4000); return; }
  mark(tell);
  const o=tell.slice().sort((a,b)=>b.age_s-a.age_s)[0], qs=qsOf(o), q=qs[0]||'';
  const line=tell.length>1 ? `${NUM_WORD[tell.length]||tell.length} projects are waiting on you. The oldest is ${o.name}${qs.length>1?`, with ${numWord(qs.length)} questions. The first: “${q}”`:q?(askVerb(q)==='is asking'?', asking: “':': “')+q+'”':'.'}` : askLine(o);
  noticeSay(line); holdAnswer(o, 20000, null, false); }        // the question is on its card (Yes / No / Reply…), never a message with buttons that go stale
// A LONG PIECE OF WORK HAS ENDED (the session said so itself). One short line, once, only with "watch" on, only when
// it ran for some minutes, never for something that ended before this window was looking, never for a helper.
const FIN_MIN_S=180, FIN_LATE_S=300;
let finSeen={}, finFirst=true, finRetry=null;
try{ const o=JSON.parse(localStorage.getItem('luke.finSeen')||'{}'); if(o&&typeof o==='object'&&!Array.isArray(o)) finSeen=o; }catch(e){}
function saveFin(){ const o={}; Object.keys(finSeen).sort((a,b)=>finSeen[b]-finSeen[a]).slice(0,60).forEach(k=>o[k]=finSeen[k]); finSeen=o;
  try{ localStorage.setItem('luke.finSeen',JSON.stringify(o)); }catch(e){} }
function checkFinished(){ clearTimeout(finRetry); if(!board||standby||asleepPage) return;
  const first=finFirst; finFirst=false;
  const done=board.projects.filter(p=>p.state==='done' && p.finished && p.finished.id && !(p.finished.id in finSeen));
  if(!done.length) return;
  const age=p=>(p.finished.age_s||0)+(Date.now()-boardAt)/1000, markF=ps=>{ ps.forEach(p=>{ finSeen[p.finished.id]=Date.now(); }); saveFin(); };
  const quiet=done.filter(p=>first||!S.watch||!((p.finished.ran_s||0)>=FIN_MIN_S)||age(p)>FIN_LATE_S); if(quiet.length) markF(quiet);
  const tell=done.filter(p=>!quiet.includes(p)); if(!tell.length) return;
  if(tell.some(p=>age(p)<4)){ finRetry=setTimeout(refreshBoard,4000); return; }       // its last words may hold a question: let the board settle
  // You may be sitting at that window and have watched it end. It is said when the session's own idle notice has come
  // (a minute there with no word from you), for a run nobody sits at, or when this window is the one in front.
  let here=false; try{ here=document.hasFocus(); }catch(e){}
  const say=tell.filter(p=>p.finished.away||here);
  if(!say.length){ finRetry=setTimeout(checkFinished,15000); return; }
  if(sayBusy()){ finRetry=setTimeout(checkFinished,4000); return; }
  if(staleBoard('fin')){ finRetry=setTimeout(checkFinished,5000); return; }            // waited to speak: make sure it is still true
  markF(say);
  noticeSay(say.length>1?`${NUM_WORD[say.length]||say.length} projects have finished.`:`${say[0].name} has finished.`); cardDone(say);
  if(say.length<tell.length) finRetry=setTimeout(checkFinished,15000); }
function answerRow(bodyEl,p){ const row=document.createElement('div'); row.className='askrow'; row.innerHTML='<span class="askbtn yes">Answer</span><span class="askbtn">Later</span>';
  const [y,n]=row.children; bodyEl.appendChild(row);
  y.onclick=()=>{ row.classList.add('done'); answerPrompt(p); };
  n.onclick=()=>{ row.classList.add('done'); if(pendingAnswer&&pendingAnswer.id===p.id) dropAnswer(true); };
  return row; }
// While this is set an answer to that project is expected. chosen: you pressed ANSWER, so the next thing you say
// or type is the answer, and you may say it without his name. Not chosen: he raised it himself (see localCommand).
function holdAnswer(p, ms, row, chosen){ clearInterval(paTimer); pendingAnswer={id:p.id, sid:p.sid||p.id||'', name:p.name, folder:p.folder||'', ask:String(p.ask_id||''), running:!!p.running, row:row||null, ms, until:0, chosen:!!chosen};
  paTimer=setInterval(()=>{ const pa=pendingAnswer; if(!pa){ clearInterval(paTimer); return; }
    if(speaking||ttsBusy||busy){ pa.until=0; return; }             // the clock starts when he has finished saying it
    if(!pa.until){ pa.until=Date.now()+pa.ms; if(pa.chosen&&S.barge&&S.micOn){ followUntil=pa.until; setTimeout(updateMic,pa.ms+100); updateMic(); } return; }
    if(Date.now()>pa.until && !(pa.chosen&&$('in').value.trim())) dropAnswer(false); }, 400); }
function dropAnswer(done){ const pa=pendingAnswer; pendingAnswer=null; clearInterval(paTimer); if(!pa) return;
  if(done && pa.row) pa.row.classList.add('done'); if(followUntil && followUntil===pa.until) followUntil=0; updateMic(); }
// Is the question an answer was given to still the one standing? (its ask_id, F1.) The board is read afresh; a project
// that no longer asks, asks something else or is at a prompt now gets nothing. lax: its conversation was reopened for
// this answer, so only a different question counts against it.
const ASK_STALE='That question has changed. Look at it again before you answer.';
async function askStill(w, lax){ if(!w||!w.ask) return true;
  try{ const d=await (await fetch('/board?hours=24')).json(); if(d&&Array.isArray(d.projects)){ board=d; boardAt=Date.now(); } }catch(e){}
  const ps=(board&&board.projects)||[], p=ps.find(p=>w.id&&p.id===w.id)||ps.find(p=>w.folder&&p.folder&&sameFolder(p.folder,w.folder)), now=p&&p.state==='needs_you'&&!p.wait?String(p.ask_id||''):'';
  return now===w.ask || (!!lax && !now); }
function answerPrompt(p){ if(standby||asleepPage) return;
  if(p&&p.wait){ localReply('',`${p.name} has to be answered in its own window.`); return; }
  if(pendingSend||pendingStart||pendingPick||pendingAccess){ showToast('One thing at a time: the question above is still waiting.','info'); return; }
  const n=qsOf(p).length;                                         // several questions: one answer, to that project
  localReply('',n>1?`What would you like me to tell ${p.name} about its ${numWord(n)} questions?`:`What would you like me to tell ${p.name}?`); holdAnswer(p, 60000, null, true); $('in').focus(); }
// Your words, as you said them, offered to the session in that project's own folder through the ordinary tell path
// (which waits for "send it"). An answer is never handed to a new, empty session: it would not know the question.
async function answerProject(pa, text){
  if(TELL_RE.test(text) && await tellCommand(text)) return true;   // you named a session outright
  const words=text.replace(/^(?:please\s+)?(?:tell|answer|reply to|say to|message)\s+(?:it|them|that|the session|the project)\b[\s,:]*(?:to\s+|that\s+)?/i,'').trim()||text;
  const where=pa.folder?{folder:pa.folder, running:pa.running, sid:pa.sid||pa.id||'', id:pa.id, ask:pa.ask||''}:null;
  if(!(await askStill(where))){ localReply(text, `${ASK_STALE} Nothing was sent.`); refreshBoard(); return true; }
  if(!(await tellCommand(text, pa.name, words, true, where))) localReply(text,`I can’t reach ${pa.name} from here. Nothing was sent.`);
  return true; }

