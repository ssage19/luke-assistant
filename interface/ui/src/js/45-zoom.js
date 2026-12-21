// ---------- Zoom: Ctrl + scroll wheel, Ctrl + = / - / 0, and Settings › General › Zoom (1.2.1, 2026-12-20) ----------
// The browser's own zoom does not work over the sessions pane (the terminal takes the wheel), so Luke zooms the page
// himself with CSS zoom on <html>, everywhere in his window, and remembers it in this browser (luke.zoom).
const ZOOM_STEPS=[0.67,0.75,0.8,0.9,1,1.1,1.25,1.5,1.75,2];
const ZOOM={v:1, wheel:0, t:0};
function zoomLoad(){ try{ const v=parseFloat(localStorage.getItem('luke.zoom')); if(ZOOM_STEPS.includes(v)) return v; }catch(e){} return 1; }
function zoomSave(v){ try{ if(v===1) localStorage.removeItem('luke.zoom'); else localStorage.setItem('luke.zoom', String(v)); }catch(e){} }
function zoomLabel(v){ return Math.round(v*100)+'%'; }
function zoomApply(v, say){
  v=ZOOM_STEPS.includes(v)?v:1; const was=ZOOM.v; ZOOM.v=v;
  document.documentElement.style.zoom=v===1?'':String(v);
  const lab=$('zoomVal'); if(lab) lab.textContent=zoomLabel(v);
  const dn=$('zoomOut'), up=$('zoomIn'); if(dn) dn.disabled=v<=ZOOM_STEPS[0]; if(up) up.disabled=v>=ZOOM_STEPS[ZOOM_STEPS.length-1];
  const rs=$('zoomReset'); if(rs) rs.disabled=v===1;
  if(v!==was){ zoomSave(v);
    requestAnimationFrame(()=>{ try{ window.dispatchEvent(new Event('resize')); }catch(e){}
      try{ sizeCanvas(); }catch(e){} try{ (TERM.tabs||[]).forEach(termFit); }catch(e){} });
    if(say) showToast('Zoom '+zoomLabel(v)+(v===1?'':' · Ctrl + 0 resets it')); } }
function zoomStep(dir){ const i=ZOOM_STEPS.indexOf(ZOOM.v); const j=Math.max(0, Math.min(ZOOM_STEPS.length-1, (i<0?4:i)+dir)); zoomApply(ZOOM_STEPS[j], true); }
// capture phase on window, so it is seen before the terminal (or anything else) takes the wheel or the key
window.addEventListener('wheel', e=>{ if(!e.ctrlKey || e.metaKey) return; e.preventDefault(); e.stopPropagation();
  // a touchpad pinch arrives as many small ctrl+wheel events: add them up, one step per notch's worth
  ZOOM.wheel+=e.deltaY; const now=performance.now(); if(now-ZOOM.t>400) ZOOM.wheel=e.deltaY;
  if(Math.abs(ZOOM.wheel)>=50 || (now-ZOOM.t>120 && Math.abs(e.deltaY)>=4)){ zoomStep(ZOOM.wheel<0?1:-1); ZOOM.wheel=0; ZOOM.t=now; } },
  {capture:true, passive:false});
window.addEventListener('keydown', e=>{ if(!(e.ctrlKey||e.metaKey) || e.altKey) return;
  const k=e.key; let d=null;
  if(k==='='||k==='+'||e.code==='NumpadAdd') d=1; else if(k==='-'||k==='_'||e.code==='NumpadSubtract') d=-1; else if(k==='0'||e.code==='Numpad0') d=0;
  if(d===null) return; e.preventDefault(); e.stopPropagation();
  if(d===0) zoomApply(1, true); else zoomStep(d); }, {capture:true});
function zoomInit(){ zoomApply(zoomLoad(), false);
  const dn=$('zoomOut'), up=$('zoomIn'), rs=$('zoomReset');
  if(dn) dn.onclick=()=>zoomStep(-1); if(up) up.onclick=()=>zoomStep(1); if(rs) rs.onclick=()=>zoomApply(1, true); }
zoomInit();
