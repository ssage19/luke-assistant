import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
# Applies the project board, needs-you queue and project look to interface\ui\index.html.
# Every replacement must match exactly once, or nothing is written.
import io, sys
from pathlib import Path

P = Path(r"D:\LUKE\interface\ui\index.html")
src = P.read_text(encoding="utf-8")
out = src
done = []


def rep(old, new, label):
    global out
    n = out.count(old)
    if n != 1:
        print(f"FAIL {label}: found {n} times")
        sys.exit(1)
    out = out.replace(old, new)
    done.append(label)


def between(start, end, new, label):
    """Replace from `start` (inclusive) up to `end` (exclusive)."""
    global out
    if out.count(start) != 1 or out.count(end) != 1:
        print(f"FAIL {label}: markers {out.count(start)} / {out.count(end)}")
        sys.exit(1)
    a, b = out.index(start), out.index(end)
    if b <= a:
        print(f"FAIL {label}: order")
        sys.exit(1)
    out = out[:a] + new + out[b:]
    done.append(label)


# ---------------------------------------------------------------- CSS
CSS = r'''
  /* the project board: one panel per project, the ones that need you first */
  .pill.needs{color:var(--warn)}
  .prow{padding:11px 0; border-top:1px solid var(--line); cursor:pointer; transition:background .15s; outline:none}
  .prow:hover,.prow:focus-visible{background:linear-gradient(90deg,var(--glow-dim),transparent)}
  .prow:hover .pname{color:var(--glow)}
  .pmeta{display:flex; justify-content:space-between; align-items:baseline; gap:10px}
  .ptag{font:600 9px var(--display); letter-spacing:.2em; color:var(--steel); white-space:nowrap}
  .ptag::before{content:""; display:inline-block; width:6px; height:6px; border-radius:50%; background:currentColor; margin-right:8px; vertical-align:1px}
  .prow.needs_you .ptag{color:var(--warn)} .prow.needs_you .ptag::before{box-shadow:0 0 8px currentColor; animation:blink 2s infinite}
  .prow.running .ptag{color:var(--good)} .prow.running .ptag::before{box-shadow:0 0 8px currentColor}
  .prow.stalled .ptag{color:var(--crit); opacity:.85}
  .pright{display:flex; align-items:baseline; gap:10px; white-space:nowrap}
  .plink{font:600 8.5px var(--display); letter-spacing:.2em; color:var(--glow)} .plink[hidden]{display:none}
  .pago{font:400 10px var(--mono); color:var(--steel)}
  .pname{font:600 16px/1.2 var(--body); letter-spacing:.02em; color:var(--ink); margin-top:5px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; transition:color .15s}
  .ppurp,.pstand,.pq{display:-webkit-box; -webkit-box-orient:vertical; overflow:hidden; overflow-wrap:anywhere}
  .ppurp{font:400 12.5px/1.4 var(--body); color:var(--steel); margin-top:4px; -webkit-line-clamp:1}
  .pstand{font:400 13.5px/1.42 var(--body); color:var(--silver); margin-top:3px; -webkit-line-clamp:2}
  .pq{font:500 13.5px/1.42 var(--body); color:var(--ink); margin-top:5px; padding-left:9px; border-left:2px solid var(--warn); -webkit-line-clamp:3}
  .prow.hasq:not(.open) .pstand{display:none}
  .prow.open .ppurp,.prow.open .pstand,.prow.open .pq{display:block; -webkit-line-clamp:unset}
  .prow.open .pname{white-space:normal}
  .prow .ppurp:empty,.prow .pstand:empty,.prow .pq:empty{display:none}
  .pacts{display:none; flex-wrap:wrap; gap:7px; margin-top:11px}
  .prow.open .pacts{display:flex}
  .pbtn{font:600 9.5px var(--display); letter-spacing:.16em; padding:7px 11px; border:1px solid var(--line2); background:var(--panel); clip-path:var(--chamfer); color:var(--silver); cursor:pointer; user-select:none; white-space:nowrap; transition:.15s}
  .pbtn:hover{border-color:var(--glow); color:var(--glow)}
  .pbtn.go{color:#1a0d00; background:var(--warn); border-color:var(--warn)}
  .pbtn.go:hover{filter:brightness(1.1); color:#1a0d00}
'''
anchor = "  .sempty{font:400 14px var(--body); color:var(--steel); padding:12px 0; border-top:1px solid var(--line)}\n"
rep(anchor, anchor + CSS.lstrip("\n"), "css")

# ---------------------------------------------------------------- wording in the markup
rep("click a session to ask about it", "click a project for what you can do with it", "hint")
rep("<span>Tell me when a session goes quiet</span>", "<span>Tell me when a project needs me</span>", "watch label")
rep("['Session watch',S.watch?'speaks up when a session goes quiet':'off']", "['Project watch',S.watch?'speaks up, once, when a project asks you something':'off']", "advanced row")

# ---------------------------------------------------------------- sessions poll + the board
BOARD = r'''async function pollSessions(){
  try{ const d=await (await fetch('/sessions')).json(); window.__sessions=d;
    try{ channels=(await (await fetch('/channels')).json()).channels||[]; checkQueuedTell(); }catch(e){}
    const nowActive=new Map(d.sessions.filter(s=>!s.subagent).map(s=>[s.id,baseName(s.project)]));
    // The board's "needs you" notice has taken this one's place; it is kept only for a server that has no board.
    if(prevActive && S.watch && !board){ for(const [id,name] of prevActive){ if(!nowActive.has(id) && Date.now()-(lastAnnounce[id]||0)>600000){ lastAnnounce[id]=Date.now(); sessionQuiet(name); } } }
    const moved=!!prevActive && (nowActive.size!==prevActive.size || [...nowActive.keys()].some(k=>!prevActive.has(k)));
    prevActive=nowActive;
    const ck=channels.map(c=>c.id).join(',');
    if(moved || ck!==chanKey){ chanKey=ck; refreshBoard(); }      // a session started, stopped or linked: the board has changed
  }catch(e){}
  setTimeout(pollSessions, CFG?.sessionsIntervalMs||5000);
}

// ---------- the project board ----------
// One panel per project that has moved in the last day, the ones waiting on you first. The server reads the sessions
// and (in Claude mode) has each one summed up in a sentence or two; the page only shows what it is handed.
// Everything in a panel comes from a session's transcript, so it is always put on the page as plain text.
let board=null, boardAt=0, boardOpen='', boardBusy=false, boardTimer=null, chanKey='';
const boardRows=new Map(), pageT0=Date.now();
const BOARD_LAB={needs_you:'NEEDS YOU', running:'RUNNING', done:'DONE', stalled:'STALLED', idle:'IDLE'};
const ACT_LAB={answer:'ANSWER', ask:'ASK', look:'LOOK', tell:'TELL…', open:'OPEN & LINK', resume:'RESUME'};
const ACT_TIP={answer:'Give it your answer. I show you the words before anything is sent', ask:'Where it stands, from what was said in its session', look:'Its recent commits and changed files, read-only',
  tell:'Pass it a message', open:'Open a new session there, linked to me, so I can pass it your messages', resume:'Reopen its latest conversation, linked to me'};
const isLinked=p=>!!p.linked||channels.some(c=>squash(c.name)===squash(p.name));
function boardList(){ const ps=((board&&board.projects)||[]).map(p=>({...p, linked:isLinked(p)}));
  const idle=channels.filter(c=>!ps.some(p=>squash(p.name)===squash(c.name)))      // linked, with nothing said in it yet
    .map(c=>({id:'ch:'+c.id, name:c.name, folder:'', state:'idle', age_s:null, purpose:'', standing:'Linked, and waiting for your word.', question:'', linked:true, running:false, chan:true}));
  return [...ps.filter(p=>p.state==='needs_you'), ...ps.filter(p=>p.state!=='needs_you'), ...idle]; }
function rowActions(p){ if(p.chan) return ['tell'];
  const a=[]; if(p.state==='needs_you') a.push('answer'); a.push('ask','look');
  if(p.linked) a.push('tell'); else { a.push('open'); if(!p.running) a.push('resume'); }
  return a; }
function toggleRow(id){ boardOpen=(boardOpen===id)?'':id; boardRows.forEach((el,k)=>el.classList.toggle('open',k===boardOpen)); }
function makeRow(id){ const el=document.createElement('div'); el.className='prow'; el.dataset.id=id; el.tabIndex=0;
  el.innerHTML='<div class="pmeta"><span class="ptag"></span><span class="pright"><span class="plink" title="Linked: I can pass it a message">LINKED</span><span class="pago"></span></span></div><div class="pname"></div><div class="ppurp"></div><div class="pstand"></div><div class="pq"></div><div class="pacts"></div>';
  el.onclick=e=>{ const b=e.target.closest('.pbtn'); if(b){ rowAct(id,b.dataset.act); return; } toggleRow(id); };
  el.onkeydown=e=>{ if((e.key==='Enter'||e.key===' ') && e.target===el){ e.preventDefault(); toggleRow(id); } };
  return el; }
const setText=(el,t)=>{ if(el.textContent!==t) el.textContent=t; };
// Fills a panel in place and touches only what differs, so hovering, an open panel and a half-read line survive every poll.
function fillRow(el,p){ const q=(p.state==='needs_you'&&p.question)||'';
  const cls='prow '+p.state+(q?' hasq':'')+(p.id===boardOpen?' open':''); if(el.className!==cls) el.className=cls;
  el._p=p;
  setText(el.querySelector('.ptag'), BOARD_LAB[p.state]||String(p.state||'').toUpperCase());
  setText(el.querySelector('.pname'), p.name||'');
  const lk=el.querySelector('.plink'); if(lk.hidden!==!p.linked) lk.hidden=!p.linked;
  setText(el.querySelector('.pago'), p.age_s==null?'':ago(Math.max(0,Math.round(p.age_s+(Date.now()-boardAt)/1000))));
  setText(el.querySelector('.ppurp'), p.purpose||'');
  setText(el.querySelector('.pstand'), p.standing||'');
  setText(el.querySelector('.pq'), q);
  const acts=rowActions(p), key=acts.join(','), host=el.querySelector('.pacts');
  if(host.dataset.k!==key){ host.dataset.k=key; host.innerHTML='';
    acts.forEach(a=>{ const b=document.createElement('span'); b.className='pbtn'+(a==='answer'?' go':''); b.dataset.act=a; b.textContent=ACT_LAB[a]; b.title=ACT_TIP[a]; host.appendChild(b); }); } }
function renderBoard(){ const host=$('sessList'), cnt=$('sessCount');
  if(!board){ if(!host.firstChild) host.innerHTML='<div class="sempty" data-k="wait">Reading your projects…</div>'; return; }
  const list=boardList(), need=list.filter(p=>p.state==='needs_you').length, run=list.filter(p=>p.state==='running').length;
  const label=[need?need+(need===1?' NEEDS YOU':' NEED YOU'):'', run?run+' RUNNING':''].filter(Boolean).join(' · ')||(list.length?'ALL QUIET':'NONE');
  setText(cnt,label); const pc='pill'+(need?' needs':''); if(cnt.className!==pc) cnt.className=pc;
  const empty=host.querySelector('.sempty');
  if(!list.length){ if(!empty||empty.dataset.k!=='none'){ host.innerHTML='<div class="sempty" data-k="none">None of your projects has moved in the last day.</div>'; boardRows.clear(); boardOpen=''; } return; }
  if(empty) empty.remove();
  const ids=new Set(list.map(p=>p.id));
  for(const [id,el] of [...boardRows]){ if(!ids.has(id)){ el.remove(); boardRows.delete(id); if(boardOpen===id) boardOpen=''; } }
  list.forEach(p=>{ let el=boardRows.get(p.id); if(!el){ el=makeRow(p.id); boardRows.set(p.id,el); } fillRow(el,p); });
  let at=host.firstElementChild;                                  // put them in order, moving only the ones that are out of place
  list.forEach(p=>{ const el=boardRows.get(p.id); if(el===at) at=at.nextElementSibling; else host.insertBefore(el,at); }); }
async function refreshBoard(){ if(boardBusy) return; boardBusy=true;
  try{ const d=await (await fetch('/board?hours=24')).json(); if(d&&Array.isArray(d.projects)){ board=d; boardAt=Date.now(); } }catch(e){}
  boardBusy=false; try{ renderBoard(); checkNeedsYou(); }catch(e){ console.error('board',e); } }
function pollBoard(){ clearTimeout(boardTimer); refreshBoard().finally(()=>{ boardTimer=setTimeout(pollBoard,20000); }); }
function boardSoon(ms){ setTimeout(refreshBoard, ms||1500); }
function rowAct(id,act){ const el=boardRows.get(id), p=el&&el._p; if(!p||standby||asleepPage) return;
  if(act==='ask'){ if(!modelUp){ showToast('The model isn’t ready yet — one moment.','crit'); return; } askSession({id:p.id, project:p.name}); }
  else if(act==='look') lookProject(p);
  else if(act==='tell'){ const ta=$('in'); ta.value='Tell '+p.name+' '; autoGrow(); ta.focus(); try{ ta.setSelectionRange(ta.value.length,ta.value.length); }catch(e){} }
  else if(act==='open') startCommand('', p.folder||p.name, false);
  else if(act==='resume') startCommand('', p.folder||p.name, true);
  else if(act==='answer') answerPrompt(p); }

// ---------- a project is asking you something ----------
// When a project newly needs you he says so once, in one line, with the question the board was given (the model is
// not asked). What you say next is your answer to it and goes down the ordinary "tell" path: he shows the words and
// sends only after "send it". Say "later", or nothing for twenty seconds, and it simply stays on the board.
let pendingAnswer=null, paTimer=null, nyFirst=true, nyRetry=null, nySeen=loadSeen();
const nyTold={};
const LATER_RE=/^(?:no[\s,.]+)?(?:later|not now|not yet|not right now|leave it|never ?mind|cancel|skip(?: it| that)?|ignore (?:it|that)|maybe later|in a (?:bit|minute|moment|while)|i(?:'|’)?ll (?:do|answer|get to|look at|deal with) (?:it|that) later)\b[\s\w,.!’']{0,30}$/i;
const NUM_WORD=['No','One','Two','Three','Four','Five','Six','Seven','Eight','Nine'];
function loadSeen(){ try{ const o=JSON.parse(localStorage.getItem('luke.needsSeen')||'{}'); return (o&&typeof o==='object'&&!Array.isArray(o))?o:{}; }catch(e){ return {}; } }
function saveSeen(){ const o={}; Object.keys(nySeen).sort((a,b)=>nySeen[b]-nySeen[a]).slice(0,60).forEach(k=>o[k]=nySeen[k]); nySeen=o;
  try{ localStorage.setItem('luke.needsSeen',JSON.stringify(o)); }catch(e){} }
const nyKey=p=>p.id+'|'+squash(p.question||'').slice(0,160);      // once per question: the project and what it asked
function askLine(p){ const q=(p.question||'').trim(); return q?`${p.name} is asking: “${q}”`:`${p.name} is waiting on you.`; }
function checkNeedsYou(){ clearTimeout(nyRetry); if(!board||standby||asleepPage) return;
  const fresh=board.projects.filter(p=>p.state==='needs_you' && !(nyKey(p) in nySeen)), first=nyFirst; nyFirst=false;
  if(!fresh.length) return;
  const mark=ps=>{ ps.forEach(p=>{ nySeen[nyKey(p)]=Date.now(); }); saveSeen(); };
  if(!S.watch){ mark(fresh); return; }                             // the setting is off: note them, say nothing, now or later
  // already waiting a good while when this window opened: it is on the board, and that is enough
  const old=first?fresh.filter(p=>p.age_s>900):[]; if(old.length) mark(old);
  // the same question, now put into a sentence by the summary: he has already said it
  const same=fresh.filter(p=>!old.includes(p) && nyTold[p.id] && nyTold[p.id].raw && p.summarised); if(same.length){ mark(same); same.forEach(p=>{ nyTold[p.id].raw=false; }); }
  const tell=fresh.filter(p=>!old.includes(p) && !same.includes(p)); if(!tell.length) return;
  if(tell.some(p=>p.pending && !p.summarised && p.age_s<90)){ nyRetry=setTimeout(refreshBoard,6000); return; }   // its question is being put into a sentence: wait for that
  // one thing at a time: never over a reply, another question of his, or something you are typing
  if(busy||speaking||ttsBusy||pendingSend||pendingStart||pendingAccess||pendingAnswer||$('in').value.trim()||Date.now()-pageT0<5000||(!welcomed&&Date.now()-pageT0<15000)){ nyRetry=setTimeout(checkNeedsYou,4000); return; }
  mark(tell); tell.forEach(p=>{ nyTold[p.id]={raw:!p.summarised}; });
  const o=tell.slice().sort((a,b)=>b.age_s-a.age_s)[0], q=(o.question||'').trim();
  const line=tell.length>1 ? `${NUM_WORD[tell.length]||tell.length} projects are waiting on you. The oldest is ${o.name}${q?', asking: “'+q+'”':'.'}` : askLine(o);
  const bodyEl=localReply('',line); holdAnswer(o, 20000, answerRow(bodyEl,o)); }
function answerRow(bodyEl,p){ const row=document.createElement('div'); row.className='askrow'; row.innerHTML='<span class="askbtn yes">ANSWER</span><span class="askbtn">LATER</span>';
  const [y,n]=row.children; bodyEl.appendChild(row);
  y.onclick=()=>{ row.classList.add('done'); answerPrompt(p); };
  n.onclick=()=>{ row.classList.add('done'); if(pendingAnswer&&pendingAnswer.id===p.id) dropAnswer(true); };
  return row; }
// While this is set, what you say or type next is taken as your answer to that project.
function holdAnswer(p, ms, row){ clearInterval(paTimer); pendingAnswer={id:p.id, name:p.name, running:!!p.running, row:row||null, ms, until:0};
  paTimer=setInterval(()=>{ const pa=pendingAnswer; if(!pa){ clearInterval(paTimer); return; }
    if(speaking||ttsBusy||busy){ pa.until=0; return; }             // the clock starts when he has finished saying it
    if(!pa.until){ pa.until=Date.now()+pa.ms; if(S.barge&&S.micOn){ followUntil=pa.until; setTimeout(updateMic,pa.ms+100); updateMic(); } return; }   // you can answer without his name
    if(Date.now()>pa.until && !$('in').value.trim()) dropAnswer(false); }, 400); }
function dropAnswer(done){ const pa=pendingAnswer; pendingAnswer=null; clearInterval(paTimer); if(!pa) return;
  if(done && pa.row) pa.row.classList.add('done'); if(followUntil && followUntil===pa.until) followUntil=0; updateMic(); }
function answerPrompt(p){ if(standby||asleepPage) return;
  localReply('',`What would you like me to tell ${p.name}?`); holdAnswer(p, 60000, null); $('in').focus(); }
// Your words, as you said them, offered to that project through the ordinary tell path (which waits for "send it").
async function answerProject(pa, text){
  if(TELL_RE.test(text) && await tellCommand(text)) return true;   // you named a session outright
  const words=text.replace(/^(?:please\s+)?(?:tell|answer|reply to|say to|message)\s+(?:it|them|that|the session|the project)\b[\s,:]*(?:to\s+|that\s+)?/i,'').trim()||text;
  if(!(await tellCommand(text, pa.name, words, true))){ localReply(text,`I can’t reach ${pa.name} from here. Nothing was sent.`); return true; }
  // its question lives in its latest conversation, so if a session has to be opened for this, that is the one to reopen
  if(pendingStart && !pa.running && squash(pendingStart.name||'')===squash(pa.name)) pendingStart.resume=true;
  return true; }

// ---------- a look at a project's folder ----------
// Recent commits and changed files, read by the server (read-only, allowed folders only) and laid in front of the
// model for that one turn. The page decides when to look, from your words or the LOOK button; the model cannot ask for it.
const LOOK_FILES=/\b(?:what(?:'s|’s| has| is| have| was| were| did| got)?\b.{0,40}\b(?:changed?|committed|commits?|new in|different)|(?:last|latest|recent|newest)\s+(?:commits?|changes?|work)|commits?|committed|uncommitted|git (?:status|log)|changed files|files? (?:that )?(?:have |has |were |was )?changed)\b/i;
const LOOK_STAND=/\b(?:where (?:does|do|is|are|did)\b.{0,50}\b(?:stand|stands|at|up to|get to|leave off)|how (?:is|are|'s|’s)\b.{0,50}\b(?:going|doing|coming along|looking|getting on)|(?:status|state) of|progress (?:on|in|of|with)|(?:take|have) a look (?:at|in|into)|look (?:at|into|in on|over))\b/i;
let lookDeclined=new Set(); try{ lookDeclined=new Set(JSON.parse(localStorage.getItem('luke.lookDeclined')||'[]')); }catch(e){}
function declineLook(path){ lookDeclined.add(String(path).toLowerCase()); try{ localStorage.setItem('luke.lookDeclined',JSON.stringify([...lookDeclined].slice(-40))); }catch(e){} }
const inAllowed=f=>{ const x=String(f||'').toLowerCase().replace(/[\\/]+$/,''); return !!x && allowed.some(a=>{ const y=a.toLowerCase().replace(/[\\/]+$/,''); return x===y||x.startsWith(y+'\\')||x.startsWith(y+'/'); }); };
// Does the request ask what a project has been doing, and name one? Returns {name, q, files} or null.
function lookTarget(text){ const files=LOOK_FILES.test(text); if(!files && !(LOOK_STAND.test(text) && !STRONG_FILE.test(text))) return null;
  const n=squash(text), all=[...((board&&board.projects)||[]).map(p=>({name:p.name, folder:p.folder})), ...projects.map(p=>({name:p.name, folder:p.cwd}))]
    .filter(p=>p.folder && squash(p.name).length>=4 && n.includes(squash(p.name))).sort((a,b)=>b.name.length-a.name.length);
  if(!all.length) return null;
  const top=all[0], folders=new Set(all.filter(c=>squash(c.name)===squash(top.name)).map(c=>c.folder.toLowerCase()));
  return {name:top.name, q:folders.size===1?top.folder:top.name, files}; }      // two folders under one name: the server offers them, it does not choose
async function projectLook(q){ try{ return await (await fetch('/project_look?name='+encodeURIComponent(q))).json(); }catch(e){ return null; } }
function lookProject(p){ if(!modelUp){ showToast('The model isn’t ready yet — one moment.','crit'); return; } if(busy&&!greeting) return;
  send(`What has changed in ${p.name} lately, and what was committed last?`, undefined, false, {look:{name:p.name, q:p.folder||p.name, explicit:true}}); }

'''
between("async function pollSessions(){", "// ---------- fast / deep: which model answers ----------", BOARD, "pollSessions + board")

# ---------------------------------------------------------------- liveContext
LC_OLD_START = "  if(d&&d.sessions&&d.sessions.length){ c+='Active Claude Code sessions right now:\\n';"
LC_OLD_END = "  if(modeState&&modeState.label) c+=`You are answering in"
LC_NEW = r'''  // The board says more than a session's raw last words: what each project is for, where it stands, what it is asking.
  const bp=(board&&board.projects&&board.projects.length)?board.projects:null, el=Math.round((Date.now()-boardAt)/1000);
  if(bp){ c+='The user’s projects, read from their Claude Code sessions just now, most recently active first. NEEDS YOU means it has asked the user something and is waiting for the answer; RUNNING means it is working right now; DONE means it finished what it was asked and is not waiting; STALLED means it stopped partway and has gone quiet.\n';
    bp.forEach(p=>{ c+=`- ${p.name} [${BOARD_LAB[p.state]||p.state}, last moved ${ago(Math.max(0,p.age_s+el))}${isLinked(p)?', linked to you':''}]`+(p.purpose?` What it is for — "${p.purpose}"`:'')+(p.standing?` Where it stands — "${p.standing}"`:'')+(p.state==='needs_you'&&p.question?` What it is asking the user — "${p.question}"`:'')+'\n'; }); }
  const rest=((d&&d.sessions)||[]).filter(x=>!(bp&&bp.some(p=>squash(p.name)===squash(baseName(x.project)))));
  if(rest.length){ c+=bp?'Also working right now:\n':'Active Claude Code sessions right now:\n';
    rest.forEach(x=>{ c+=`- ${baseName(x.project)}${x.subagent?' (subagent)':''}:`+asksLine(x)+(x.last?` Its latest report — "${x.last.text}"`:'')+'\n'; }); }
  else if(d&&!bp) c+='No Claude Code sessions are active right now.\n';
'''
between(LC_OLD_START, LC_OLD_END, LC_NEW, "liveContext")
rep("  const s=window.__stats, d=window.__sessions; if(!s&&!d) return '';", "  const s=window.__stats, d=window.__sessions; if(!s&&!d&&!board) return '';", "liveContext guard")
rep("You have read a file ONLY if its text appears in a FILE CONTENTS block in this conversation.",
    "You have read a file ONLY if its text appears in a FILE CONTENTS block in this conversation, and you have looked inside a project’s folder (its commits and changed files) ONLY if a PROJECT FILES block is in this message.", "liveContext look rule")

# ---------------------------------------------------------------- gatherContext
rep("async function gatherContext(text){ const out={extra:'', file:'', fileName:'', ask:null}, sess=await sessionMention(text), parts=[sess];\n",
    r'''async function gatherContext(text, opts){ const out={extra:'', file:'', fileName:'', ask:null, look:null, lookName:''}, sess=await sessionMention(text), parts=[sess];
  // A look at the project's folder: always when asked for outright (the LOOK button, or a yes to his question), when the
  // request is about commits or changes, and for "where does it stand" only if the folder is already allowed.
  const lk=(opts&&opts.look)||lookTarget(text);
  if(lk && (lk.explicit || lk.files || inAllowed(lk.q))){ const d=await projectLook(lk.q);
    if(d&&d.ok){ parts.push(d.text); out.lookName=d.name||lk.name; }
    else if(d&&d.need_access && (lk.explicit || !lookDeclined.has(String(d.need_access).toLowerCase()))){ out.ask=d.need_access; out.look={name:lk.name, q:d.need_access, explicit:true}; return out; }
    else if(d&&d.text) parts.push(d.text);
    else parts.push('[PROJECT FILES — not read: the LUKE server did not answer. Say plainly that you could not look just now.]'); }
''', "gatherContext")
rep("const lookFor=(opts&&opts.lookupText)||text, g=await gatherContext(lookFor);", "const lookFor=(opts&&opts.lookupText)||text, g=await gatherContext(lookFor, opts);", "send passes opts")
rep("      pendingAccess={path:g.ask, text:lookFor, voice:!!viaVoice};", "      pendingAccess={path:g.ask, text:lookFor, voice:!!viaVoice, look:g.look};", "pendingAccess look")
rep("  let readName='';\n", "  let readName='', lookName='';\n", "lookName decl")
rep("    extra=g.extra;\n", "    extra=g.extra; lookName=g.lookName||'';\n    if(lookName && !g.file) setState('LOOKING AT '+lookName.toUpperCase(),'on');\n", "lookName set")
rep("meta.textContent=(readName?'read '+readName+' · ':'')+", "meta.textContent=(readName?'read '+readName+' · ':'')+(lookName?'looked in '+lookName+' · ':'')+", "meta")
rep("  n.onclick=()=>{ if(!pendingAccess) return; pendingAccess=null; row.classList.add('done'); localReply('Not now.','Understood. I’ll leave that folder closed.'); }; }",
    "  n.onclick=()=>{ const pa=pendingAccess; if(!pa) return; pendingAccess=null; row.classList.add('done'); if(pa.look) declineLook(pa.path); localReply('Not now.','Understood. I’ll leave that folder closed.'); }; }", "askRow decline")
rep("  send(yesText, undefined, pa.voice, {lookupText:pa.text}); }", "  send(yesText, undefined, pa.voice, {lookupText:pa.text, look:pa.look||undefined}); }", "grantAndRead")
rep("    if(NO_RE.test(text)){ tidy(); localReply(text,'Understood. I’ll leave that folder closed.'); return true; } }",
    "    if(NO_RE.test(text)){ tidy(); if(pa.look) declineLook(pa.path); localReply(text,'Understood. I’ll leave that folder closed.'); return true; } }", "localCommand decline")

# ---------------------------------------------------------------- tell path
rep("async function tellCommand(text, toName, message){ const m=toName===undefined?text.match(TELL_RE):[0,toName+' '+message]; if(!m) return false;",
    "async function tellCommand(text, toName, message, asIs){ const m=toName===undefined?text.match(TELL_RE):[0,toName+' '+message]; if(!m) return false;      // asIs: an answer, passed on word for word", "tellCommand sig")
rep("  const hit=splitTarget(m[1], channels.map(c=>c.name));\n", "  const hit=splitTarget(m[1], channels.map(c=>c.name)); if(hit&&asIs) hit.text=String(message).trim();\n", "tellCommand hit")
rep("...projects.map(p=>p.name)])];\n  const miss=splitTarget(m[1], known);\n",
    "...projects.map(p=>p.name), ...((board&&board.projects)||[]).map(p=>p.name)])];\n  const miss=splitTarget(m[1], known); if(miss&&asIs) miss.text=String(message).trim();\n", "tellCommand miss")
rep("  if(d&&d.ok) watchPickup(d.name); }", "  if(d&&d.ok){ watchPickup(d.name); boardSoon(4000); } }", "deliver refresh")
rep("  if(quiet && d&&d.ok){ showToast(", "  if(d&&d.ok) boardSoon(5000);\n  if(quiet && d&&d.ok){ showToast(", "openSession refresh")

# ---------------------------------------------------------------- localCommand: the answer to a project
rep("  if(SLEEP_RE.test(text)){ tidy(); goToSleep(text); return true; }\n",
    r'''  if(SLEEP_RE.test(text)){ tidy(); goToSleep(text); return true; }
  if(pendingAnswer){ const pa=pendingAnswer;      // he has just said a project is asking: what you say next is your answer to it
    if(LATER_RE.test(text)){ tidy(); dropAnswer(true); return true; }       // it stays on the board, and he says no more
    const other=BRIEF_RE.test(text)||START_RE.test(text)||RESUME_RE.test(text)||REMEMBER_RE.test(text)||FORGET_RE.test(text)||(/^(?:what|why|how|which|who|where|when)\b/i.test(text)&&/\?\s*$/.test(text));
    dropAnswer(true);
    if(!other){ tidy(); if(await answerProject(pa,text)) return true; } }
''', "localCommand answer")

# ---------------------------------------------------------------- reload guard, boot
rep("&& !pendingAccess && !pendingSend && !pendingStart){ try{sessionStorage.setItem('luke.quiet','1')}catch(e){} location.reload(); return; }",
    "&& !pendingAccess && !pendingSend && !pendingStart && !pendingAnswer){ try{sessionStorage.setItem('luke.quiet','1')}catch(e){} location.reload(); return; }", "reload guard")
rep("  pollStats(); pollSessions(); loadProjects(); tick();", "  pollStats(); pollSessions(); pollBoard(); loadProjects(); tick();", "boot")

# ---------------------------------------------------------------- briefing
rep("  const items=(d&&d.items)||[];\n",
    r'''  const items=(d&&d.items)||[];
  if(!board) await refreshBoard();
  // The board's own lines for a project (what it is for, where it stands, what it asks), once they have been written.
  const onB=x=>{ const b=((board&&board.projects)||[]).find(p=>p.id===x.id||squash(p.name)===squash(x.name)); return (b&&b.summarised&&(b.purpose||b.standing))?b:null; };
  const cardLine=x=>{ const b=onB(x); return b?((x.state==='waiting'&&b.state==='needs_you'&&b.question)||b.standing||b.purpose):(x.goal||''); };
''', "briefing board")
rep('<span class="bg">${esc(x.goal||\'\')}</span></div>`).join(\'\');', '<span class="bg">${esc(cardLine(x))}</span></div>`).join(\'\');', "briefing card")
rep("g.map(x=>`- ${x.name} (last active ${ago(x.age_s)}).${asksLine(x)} Its latest report — \"${x.report||x.last||''}\"`).join('\\n')",
    "g.map(x=>{ const b=onB(x); return b ? `- ${x.name} (last active ${ago(x.age_s)}).`+(b.purpose?` What it is for — \"${b.purpose}\"`:'')+(b.standing?` Where it stands — \"${b.standing}\"`:'')+(st==='waiting'&&b.state==='needs_you'&&b.question?` What it is asking the user — \"${b.question}\"`:'')\n      : `- ${x.name} (last active ${ago(x.age_s)}).${asksLine(x)} Its latest report — \"${x.report||x.last||''}\"`; }).join('\\n')", "briefing group")

if "--check" in sys.argv:
    print("all", len(done), "replacements match")
    sys.exit(0)
P.write_text(out, encoding="utf-8", newline="")
print("applied", len(done), "replacements:", ", ".join(done))
