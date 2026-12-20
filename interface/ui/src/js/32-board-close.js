// ---------------------------------------------------------------- Closing DONE rows (2026-12-18, the user's request)
// A ✕ on every DONE row on WORK IN PROGRESS, and CLEAR DONE in the card's header when any are showing. Closing a row:
//   - ends its session when one is open in Luke's window and not working (as END SESSION does; the conversation is
//     kept and can be reopened from the board);
//   - hides the row until the project moves again (a new turn, a question, a run starting): a row whose last move is
//     newer than the moment it was closed, or that is no longer DONE, comes back by itself.
// A session in a window of its own is never closed from here (Luke cannot reach it); its row is only hidden.
// Remembered per browser in luke.boardHidden {project key: closed at}, entries dropped after a week.
const HIDE_KEY='luke.boardHidden', HIDE_KEEP_MS=7*86400000;
let boardHidden={}; try{ boardHidden=JSON.parse(localStorage.getItem(HIDE_KEY)||'{}')||{}; }catch(e){ boardHidden={}; }
const hideKeyOf=p=>(p.folder?'f:'+String(p.folder).toLowerCase().replace(/[\\/]+$/,''):'n:'+squash(p.name||''));
const lastMoved=p=>p.age_s==null?0:boardAt-p.age_s*1000;
function saveHidden(){ const now=Date.now(); for(const k in boardHidden) if(now-boardHidden[k]>HIDE_KEEP_MS) delete boardHidden[k];
  try{ localStorage.setItem(HIDE_KEY, JSON.stringify(boardHidden)); }catch(e){} }
// Is this row closed? A row that moved after it was closed, or is no longer DONE, is open again (and forgotten).
function rowHidden(p){ const k=hideKeyOf(p), t=boardHidden[k]; if(!t) return false;
  if(p.state!=='done' || lastMoved(p)>t+5000){ delete boardHidden[k]; saveHidden(); return false; }
  return true; }
// The session in Luke's window for a row, when one is open there.
const hostedFor=p=>(typeof TERM!=='undefined'&&TERM.rows||[]).find(r=>r.alive&&p.folder&&r.folder&&sameFolder(r.folder,p.folder))||null;
function closeTip(p){ const h=hostedFor(p);
  return h&&h.state!=='working' ? 'Close: end its session in my window (its conversation is kept) and take it off this list until it does something new'
    : 'Take it off this list until it does something new'; }
async function closeRow(p, quiet){ const h=hostedFor(p);
  boardHidden[hideKeyOf(p)]=Date.now(); saveHidden(); renderBoard();
  if(h && h.state!=='working'){ try{ await termApi('/term/close',{id:h.id}); }catch(e){} try{ termRefresh(); }catch(e){} }
  if(!quiet) showToast(h&&h.state!=='working'?`${p.name}'s session is closing; its conversation is kept.`:`${p.name} is off the list until it does something new.`, 'good', {text:'Undo', go:()=>unhide(p)});
  return !!(h&&h.state!=='working'); }
function unhide(p){ delete boardHidden[hideKeyOf(p)]; saveHidden(); renderBoard(); }
async function clearDone(){ const done=boardList().filter(p=>p.state==='done');
  if(!done.length) return; let ended=0; for(const p of done) ended+=await closeRow(p, true)?1:0;
  showToast(`Cleared ${done.length} finished ${done.length===1?'project':'projects'}`+(ended?`; ${ended} ${ended===1?'session':'sessions'} closed, conversations kept.`:'.'), 'good',
    {text:'Undo', go:()=>{ done.forEach(p=>delete boardHidden[hideKeyOf(p)]); saveHidden(); renderBoard(); }}); }
// CLEAR DONE in the card's header, shown only while a DONE row is on the list.
function clearDoneBtn(n){ const head=$('sessCount')&&$('sessCount').parentNode; if(!head) return; let b=$('clearDone');
  if(!b){ b=document.createElement('span'); b.id='clearDone'; b.className='pill clear'; b.tabIndex=0; b.setAttribute('role','button');
    b.title='Close every finished row: sessions in my window end (conversations kept); each comes back when it does something new';
    b.onclick=()=>clearDone(); b.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); clearDone(); } };
    head.insertBefore(b, $('sessCount')); }
  const t=`Clear Done (${n})`; if(b.textContent!==t) b.textContent=t; if(b.hidden!==!n) b.hidden=!n; }
