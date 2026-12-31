// ---------- the side panel folds; "This PC" is a skinny bar along the bottom (2026-12-19, the user's request) ----------
// Folding gives the session windows the room: the panel shrinks to a 48 px rail with an open button and a count of
// what needs you; remembered per browser (luke.deskFold). The bar shows icons and values only; a click opens the full
// card (chart and the smaller readings) above it. Wide windows only (10-desk-fold.css).
const DESK={fold:false};
// Something in the side panel was asked for. Zoomed in, an open session can have taken its place (zoomFit, 45-zoom.js):
// the session folds to its own rail then. It stays as it is when both fit.
function deskRoom(){ if(document.documentElement.classList.contains('zpane')) termFold(true); }
function deskFold(on){ if(!on) deskRoom(); DESK.fold=!!on; $('app').classList.toggle('deskfold',DESK.fold);
  try{ localStorage.setItem('luke.deskFold',DESK.fold?'1':''); }catch(e){}
  const b=$('deskFold'); if(b) b.setAttribute('aria-expanded',String(!DESK.fold));
  deskNeedSync(); window.dispatchEvent(new Event('resize'));
  try{ const t=TERM.tabs.get(TERM.active); if(t) setTimeout(()=>termFit(t),60); }catch(e){} }
function deskNeedSync(){ const el=$('deskNeed'); if(!el) return; const n=+window.__termCount||0, t=n>9?'9+':String(n);
  if(el.hidden!==!n) el.hidden=!n; if(el.textContent!==t) el.textContent=t; if(typeof badgePop==='function') badgePop(el);
  const r=$('deskOpen'); if(r) r.setAttribute('aria-label', n?`Show the side panel: ${n} need${n===1?'s':''} you`:'Show the side panel'); }
function pcLevel(v,e,c){ return v==null?'':v>=c?'crit':v>=e?'warn':''; }
function pcPut(id,txt,lvl){ const el=$(id); if(!el) return; if(el.textContent!==txt) el.textContent=txt; const c=lvl||''; if(el.className!==c) el.className=c; }
function pcBarSet(s){ const T=CFG.thresholds||{};
  if(s.cpu!=null) pcPut('pb-cpu', s.cpu.toFixed(0)+'%');
  if(s.ram&&s.ram.pct!=null) pcPut('pb-ram', `${Math.round(s.ram.used_gb)}/${Math.round(s.ram.total_gb)} GB`, pcLevel(s.ram.pct,T.ram_elevated,T.ram_critical));
  if(s.gpu){ if(s.gpu.util!=null) pcPut('pb-gpu', s.gpu.util.toFixed(0)+'%');
    if(s.gpu.vram_pct!=null) pcPut('pb-vram', `${(s.gpu.vram_used/1024).toFixed(1)}/${Math.round(s.gpu.vram_total/1024)} GB`, pcLevel(s.gpu.vram_pct,T.vram_elevated,T.vram_critical));
    if(s.gpu.temp!=null) pcPut('pb-temp', s.gpu.temp.toFixed(0)+'°C'+(s.gpu.power!=null?` · ${s.gpu.power.toFixed(0)}W`:''), pcLevel(s.gpu.temp,T.gputemp_elevated,T.gputemp_critical)); }
  const st=String(s.state||'nominal'), w=LOAD_WORDS[st]||'Normal', d=$('pb-dot');
  if(d && d.className!=='pdot '+st) d.className='pdot '+st; pcPut('pb-state', w);
  const b=$('pcBar'); if(b){ const lab=`This PC: ${w}. Click for details.`; if(b.title!==lab) b.title=lab; } }
function pcOpen(on){ const app=$('app'), b=$('pcBar'); on=on==null?!app.classList.contains('pcopen'):!!on;
  app.classList.toggle('pcopen',on); if(b) b.setAttribute('aria-expanded',String(on)); if(on) try{ drawSpark(); }catch(e){} }
(function deskInit(){ try{
  const f=$('deskFold'), o=$('deskOpen'), b=$('pcBar'); if(!f||!o||!b) return;
  f.onclick=()=>deskFold(true); o.onclick=()=>deskFold(false); b.onclick=e=>{ e.stopPropagation(); pcOpen(); };
  document.addEventListener('click',e=>{ if($('app').classList.contains('pcopen') && !e.target.closest('#machineCard,#pcBar')) pcOpen(false); });
  document.addEventListener('keydown',e=>{ if(e.key==='Escape' && $('app').classList.contains('pcopen')) pcOpen(false); });
  let was=false; try{ was=localStorage.getItem('luke.deskFold')==='1'; }catch(e){}
  if(was) deskFold(true);
  setInterval(deskNeedSync,2000);
}catch(e){ console.warn('LUKE desk:',e); } })();
