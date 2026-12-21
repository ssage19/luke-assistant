// ---------------------------------------------------------------- Hand-off between phone and desk (1.3)
// "Continue on the PC" from the phone: /stats.phone.handoff carries the seq of a hand-off waiting for this window. It
// is fetched (/phonelink/handoff) and held, and applied only while this window is in front and awake (never asleep, in
// standby or during the voice check): that session's tab opens, its project is in focus, and an unsent draft goes into
// the message box when the box is empty (a toast offers it otherwise). Nothing is ever sent. Then it is taken (once).
// "Take this with me": a button on the session's summary line and a palette command post /phonelink/handoff
// {to:"phone"}; the phone gets one line and a push.
const HO={seen:0, pending:null, busy:false, took:new Set()};

function hoSeen(p){ const n=(p&&p.handoff)|0;
  if(!n){ HO.seen=0; HO.pending=null; return; }
  if(n!==HO.seen){ HO.seen=n; hoFetch(); return; }
  hoTry(); }                                                        // checked again on every pollStats
async function hoFetch(){ let d=null; try{ d=await termApi('/phonelink/handoff'); }catch(e){}
  const h=d&&d.handoff; HO.pending=h&&h.to==='pc'&&!HO.took.has(h.seq)?h:null; hoTry(); }
function hoMayApply(){ return !!HO.pending && !HO.busy && !asleepPage && !standby && !tune.on && !tune.open && !tune.starting
  && document.visibilityState==='visible' && document.hasFocus(); }
async function hoTry(){ if(!hoMayApply()) return; const h=HO.pending; HO.pending=null; HO.busy=true;
  try{ await hoApply(h); }catch(e){ console.warn('LUKE hand-off:',e); } finally{ HO.busy=false; } }
function hoFind(h){ const id=String(h.session_id||'').replace(/^host:/,'');
  let r=id?termRow(id):null; if(r&&!r.alive) r=null;
  if(!r && h.folder) r=TERM.rows.find(x=>x.alive&&sameFolder(x.folder,h.folder))||null;
  return r; }
async function hoApply(h){ HO.took.add(h.seq);
  let r=hoFind(h); if(!r && (h.session_id||h.folder)){ try{ await termRefresh(); }catch(e){} r=hoFind(h); }
  const narrow=innerWidth<900, draft=String(h.draft||'').trim();
  if(r){ if(!narrow){ try{ termFold(false); }catch(e){} } termActivate(r.id,{focus:!draft}); }
  if(narrow) showView(r?'sessions':'luke');
  if(h.name) setFocus(r?r.name:h.name, (r&&r.folder)||h.folder||'');
  if(draft){ const box=$('in');
    if(box && !box.value.trim()){ hoUseDraft(draft, !narrow||!r); }
    else hoDraftToast(draft); }
  try{ await termApi('/phonelink/handoff/take',{seq:h.seq}); }catch(e){}
  addQuiet('Continued from your phone: '+(h.name||(r&&r.name)||'your session')); }
function hoUseDraft(draft, focus){ const box=$('in'); if(!box) return;
  box.value=draft; try{ box.dispatchEvent(new Event('input',{bubbles:true})); }catch(e){}
  if(focus) setTimeout(()=>{ try{ box.focus({preventScroll:true}); box.setSelectionRange(box.value.length, box.value.length); }catch(e){} },40); }
function hoDraftToast(draft){ const short=draft.length>80?draft.slice(0,78).trimEnd()+'…':draft;
  showToast('Your draft from the phone: '+short,'good',{text:'Use', go:()=>{ const box=$('in'); if(!box) return;
    if(box.value.trim()) box.value=box.value.trimEnd()+'\n'; hoUseDraft((box.value||'')+draft, true); }});
  const el=$('toast'); if(!el) return; const x=document.createElement('button'); x.type='button'; x.className='tact'; x.textContent='Dismiss';
  x.onclick=()=>{ el.className='toast'; }; el.appendChild(x); }

// ---------- "Take this with me" ----------
function hoPaired(){ try{ return !!PH.paired; }catch(e){ return false; } }
async function hoTake(r){ if(!r) return;
  if(!hoPaired()){ showToast('No phone is paired. Pair one in Settings › Phones.','warn'); return; }
  let d=null; try{ d=await termApi('/phonelink/handoff',{to:'phone', session_id:'host:'+r.id}); }catch(e){}
  if(d&&d.ok) showToast('Sent to your phone.','good');
  else showToast((d&&d.text)||'That didn’t reach your phone.','warn'); }
// The button sits on the session's summary line, beside Compact (38-cards.js calls these).
function hoSumButton(s, before){ if($('termTake')) return;
  const b=document.createElement('button'); b.type='button'; b.className='tsbtn'; b.id='termTake'; b.textContent='Take This With Me';
  const n=document.createElement('span'); n.id='termTakeNote'; n.className='sr'; n.textContent='Pair a phone in Settings › Phones first.';
  b.onclick=()=>hoTake(termRow(TERM.active)); s.insertBefore(b, before); s.appendChild(n); }
function hoSumSync(r){ const b=$('termTake'); if(!b) return; const paired=hoPaired(), live=!!(r&&r.alive);
  b.hidden=!live; b.disabled=!paired;
  b.title=paired?'Open this session on your phone':'Pair a phone in Settings › Phones first';
  if(paired) b.removeAttribute('aria-describedby'); else b.setAttribute('aria-describedby','termTakeNote'); }

addEventListener('focus', ()=>hoTry());
document.addEventListener('visibilitychange', ()=>{ if(document.visibilityState==='visible') hoTry(); });
