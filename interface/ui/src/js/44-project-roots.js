// ---------- Settings › Phones › Where new projects go (1.2.0, 2026-12-20) ----------
// Places under which the phone may browse folders, make a new project folder (git init) and start a task there
// (server: luke_newproj.py; /phonelink/roots). Hidden until the server answers the route (an older server has none).
const ROOTS={list:[], on:false};
function rootNote(text, kind){ const n=$('rootNote'), i=$('rootIn'); if(i) i.classList.toggle('bad', kind==='bad');
  if(n){ n.textContent=text||''; n.className='fieldnote'+(kind?' '+kind:''); } }
function rootCheck(v){ return !v?'':/^(?:[a-z]:[\\/]|\\\\|\/|~)/i.test(v)?'':'Write the whole folder path, starting with its drive, such as D:\\Projects.'; }
function rootsRender(){ const h=$('rootList'); if(!h) return; h.textContent='';
  if(!ROOTS.list.length){ const e=document.createElement('div'); e.className='listempty';
    e.textContent='None yet. Your phone can start tasks only in projects that already exist.'; h.append(e); return; }
  ROOTS.list.forEach(p=>{ const r=document.createElement('div'); r.className='listrow';
    const s=document.createElement('span'); s.textContent=p;
    const b=document.createElement('b'); b.textContent='✕'; b.title='Stop offering this place to your phone';
    b.setAttribute('role','button'); b.tabIndex=0; b.setAttribute('aria-label','Remove '+p);
    b.onclick=()=>rootsSet({remove:p}); b.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); b.click(); } };
    r.append(s,b); h.append(r); }); }
async function rootsLoad(){ const d=await phoneApi('/phonelink/roots');
  if(d&&Array.isArray(d.roots)){ ROOTS.list=d.roots; ROOTS.on=true; }
  const w=$('rootsWrap'); if(w) w.hidden=!ROOTS.on; rootsRender(); }
async function rootsSet(body){ const d=await phoneApi('/phonelink/roots', body);
  if(!d){ rootNote('The LUKE server did not answer.','bad'); return null; }
  if(Array.isArray(d.roots)) ROOTS.list=d.roots; rootsRender(); return d; }
function rootsInit(){ const add=$('rootAdd'), inp=$('rootIn'); if(!add||!inp) return;
  add.onclick=async()=>{ const v=inp.value.trim(); if(!v) return; const why=rootCheck(v); if(why){ rootNote(why,'bad'); return; }
    const d=await rootsSet({add:v}); if(!d) return;
    if(d.ok){ inp.value=''; rootNote('Added. Your phone can make new projects there now.','ok'); }
    else rootNote('That folder can’t be used: '+(d.message||'no reason given')+'.','bad'); };
  inp.addEventListener('keydown',e=>{ if(e.key==='Enter') add.click(); });
  inp.addEventListener('blur',()=>{ const w=rootCheck(inp.value.trim()); rootNote(w, w?'bad':''); });
  inp.addEventListener('input',()=>{ if(inp.classList.contains('bad')){ const w=rootCheck(inp.value.trim()); rootNote(w, w?'bad':''); } });
  try{ inp.setAttribute('placeholder', onWindows()?'D:\\Projects':'~/projects'); }catch(e){}
  try{ floatField(inp); }catch(e){}
  rootsLoad(); }
rootsInit();
