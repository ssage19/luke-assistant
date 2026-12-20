// ---------------------------------------------------------------- Luke learns from what you say (2026-12-19)
// After a conversation pauses, the server (luke_learn.py) has Claude Haiku pick out lasting facts from your own words
// and saves them at once: no question, no card, nothing said aloud. /stats.learn.seq moves; each new memory becomes one
// quiet line "Noted: …" with Undo (forgets that memory), which never folds into "n updates". Memories learned before
// this window opened are not announced (they are in Settings > Memory). Settings > "Learn automatically" (luke_prefs
// `learn`) switches it off; "[[do: set | learn | off]]" does the same by voice.
const LEARN={seq:null};
function learnSeen(s){ const q=s&&s.learn&&s.learn.seq; if(typeof q!=='number' || q===LEARN.seq) return;
  const first=LEARN.seq===null, since=LEARN.seq||0; LEARN.seq=q; if(first) return; learnLook(since); }
async function learnLook(since){ let d=null; try{ d=await termApi('/brain/learned?since='+since); }catch(e){} if(!d) return;
  for(const it of d.items||[]) if(it&&it.id&&it.line) addQuiet(it.line, Date.now(), it.id);
  try{ loadNotes(); }catch(e){} }
// Undo on a "Noted:" line: forget that memory by its id, then the line says so (also after a reload).
function memUndoBtn(mem, textEl){ const b=document.createElement('button'); b.type='button'; b.className='qundo'; b.textContent='Undo';
  b.setAttribute('aria-label','Undo: forget this'); b.title='Forget this';
  b.onclick=async e=>{ e.stopPropagation(); b.disabled=true; const d=await postNote({forget:mem});
    if(!d){ b.disabled=false; showToast('I couldn’t reach my notes: my server didn’t answer.','warn'); return; }
    setLong(textEl,'Forgotten.',{max:120}); b.remove();
    try{ const a=quietLoad(); a.forEach(x=>{ if(x.mem===mem) x.gone=1; }); localStorage.setItem(QUIET_KEY,JSON.stringify(a)); }catch(e2){} };
  b.onkeydown=e=>e.stopPropagation(); return b; }
// The switch in Settings > Memory (a server-side pref, so the phone's turns follow it too).
function learnInit(){ const t=$('t-learn'); if(!t || t._on) return; t._on=1;
  t.onclick=async()=>{ if(!PREFS) await prefsLoad(); const now=!(PREFS&&PREFS.prefs&&PREFS.prefs.learn===false);
    const ok=await setApply(regOf('learn'), !now); if(!ok) showToast('I couldn’t change that just now.','warn');
    else showToast(!now?'I’ll learn from what you say and show each new memory.':'I’ll only remember what you ask me to.','good'); };
  t.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); t.click(); } };
  prefsLoad().then(setRowsSync); }
window.addEventListener('load', ()=>{ try{ learnInit(); }catch(e){ console.warn('LUKE learning switch:',e); } });
