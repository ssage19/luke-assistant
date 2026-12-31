// ================================================================================================================
// THE APPLE-STYLE PAGE (2026-12-18): what the new design needs from the script. Colours come from the stylesheet's
// tokens (so the canvases follow light and dark), the narrow layout's tab bar, the settings sheet's sidebar, staging
// the focus, the small confirmations (pulse, grow, wipe), the palette's Recent group and autocomplete, and fields
// that check themselves. Logic elsewhere is unchanged; see docs/design.md for the rules these follow.
// ================================================================================================================

// ---------- colours from the tokens ----------
var _themeC=null, _themeK='';
function isDark(){ const t=document.documentElement.getAttribute('data-theme'); return t?t==='dark':matchMedia('(prefers-color-scheme: dark)').matches; }
function themeColors(){ const k=(isDark()?'d':'l')+(matchMedia('(prefers-contrast: more)').matches?'+':'');
  if(_themeC && _themeK===k) return _themeC;
  const cs=getComputedStyle(document.documentElement), v=n=>(cs.getPropertyValue(n)||'').trim();
  _themeK=k; _themeC={core:v('--core')||'#0a8fa3', listen:v('--listen')||'#b86e00', coreGlow:v('--core-glow')==='1', accent:v('--accent')||'#007aff', purple:v('--purple')||'#af52de', red:v('--red')||'#ff3b30', orange:v('--orange')||'#ff9500',
    label:v('--label')||'#000', label2:v('--label-2')||'rgba(60,60,67,.73)', separator:v('--separator')||'rgba(60,60,67,.29)'}; return _themeC; }
// A colour from the stylesheet ("#0a84ff" or "rgba(…)") with its alpha multiplied by a.
function withAlpha(c, a){ c=String(c||'').trim(); let r=0,g=0,b=0,al=1, m;
  if((m=c.match(/^#([0-9a-f]{3}|[0-9a-f]{6})$/i))){ let h=m[1]; if(h.length===3) h=h.split('').map(x=>x+x).join(''); r=parseInt(h.slice(0,2),16); g=parseInt(h.slice(2,4),16); b=parseInt(h.slice(4,6),16); }
  else if((m=c.match(/rgba?\(([^)]+)\)/i))){ const p=m[1].split(/[\s,\/]+/).filter(Boolean).map(Number); [r,g,b]=p; if(p.length>3) al=p[3]; }
  return `rgba(${r},${g},${b},${+(al*a).toFixed(3)})`; }
function schemeChanged(){ _themeC=null; try{ draw._k=''; vizKick(); }catch(e){} try{ drawSpark(); }catch(e){}
  try{ for(const t of TERM.tabs.values()) if(t.xt) t.xt.options.theme=termTheme(); }catch(e){} }
// Appearance (Settings > General, "Luke, switch to light mode"): dark by default, light, or the system's.
function applyAppearance(){ const a=(S&&S.appearance)||'dark', r=document.documentElement, want=a==='system'?null:(a==='light'?'light':'dark');
  if(r.getAttribute('data-theme')===want) return; if(want) r.setAttribute('data-theme', want); else r.removeAttribute('data-theme'); schemeChanged(); }
try{ matchMedia('(prefers-color-scheme: dark)').addEventListener('change', schemeChanged); matchMedia('(prefers-contrast: more)').addEventListener('change', schemeChanged); }catch(e){}

// ---------- small confirmations ----------
const quiet=()=>matchMedia('(prefers-reduced-motion: reduce)').matches;
// Pulse to confirm: the element that took an action pulses once (occasional moments only: a prompt answered, a switch
// flipped, the talk button taking a recording). Never on every-few-seconds events.
function pulse(el){ if(!el||quiet()) return; el.classList.remove('pulse'); void el.offsetWidth; el.classList.add('pulse');
  el.addEventListener('animationend',()=>el.classList.remove('pulse'),{once:true}); }
// Expand the same element: rows grow in place to their new height (0.3 s) instead of jumping.
// (2026-12-19) A second click while it is still moving turns it round from where it is on screen; a max-height clamp
// (a folded reply) is lifted for the glide so it shrinks smoothly too; it always ends at its natural (auto) height.
function growRows(els, change){ els=(els||[]).filter(e=>e&&e.isConnected); if(quiet()||!els.length||!Element.prototype.animate){ change(); return; }
  const h0=els.map(e=>e.getBoundingClientRect().height);
  els.forEach(e=>{ if(e._grow){ const g=e._grow; e._grow=null; try{ g.cancel(); }catch(x){} e.style.overflow=''; e.style.maxHeight=''; } });
  change();
  els.forEach((e,i)=>{ const h1=e.getBoundingClientRect().height; if(Math.abs(h1-h0[i])<2) return;
    e.style.overflow='hidden'; e.style.maxHeight='none'; const a=e.animate([{height:h0[i]+'px'},{height:h1+'px'}],{duration:300, easing:'cubic-bezier(.32,.72,0,1)'});
    e._grow=a; a.onfinish=a.oncancel=()=>{ if(e._grow!==a) return; e._grow=null; e.style.overflow=''; e.style.maxHeight=''; }; }); }
document.addEventListener('click',e=>{ const t=e.target.closest&&e.target.closest('.toggle'); if(t) setTimeout(()=>pulse(t),0); });

// ---------- stage the focus ----------
// While a permission card waits in the session pane, or his own question waits for your yes, the rest dims under a
// scrim and that one thing stays lit. Nothing is blocked; it lifts the moment it is answered. (Called from statusTick.)
function stageTick(){ let term=false, ask=false;
  try{ term=innerWidth>=900 && app.classList.contains('withterm') && !TERM.fold && !$('termCards').hidden && TERM.rows.some(r=>r.alive&&r.state==='prompt'&&r.prompt&&r.prompt.sure); }catch(e){}
  try{ ask=!term && !!plateOver() && (innerWidth>=900 || (app.dataset.view||'luke')==='luke'); }catch(e){}
  if(app.classList.contains('stage-term')!==term) app.classList.toggle('stage-term',term);
  if(app.classList.contains('stage-ask')!==ask) app.classList.toggle('stage-ask',ask); }

// ---------- the narrow layout: a bottom tab bar ----------
function showView(v){ if(v==='settings'){ closeAlerts(); openDrawer(true); return; }
  if($('drawer').classList.contains('open') && innerWidth<900) openDrawer(false);
  app.dataset.view=v; tabMark(v);
  if(v==='sessions'){ setTimeout(()=>{ try{ termFit(TERM.tabs.get(TERM.active)); }catch(e){} },40); }
  if(v==='luke'){ setTimeout(()=>{ try{ $('log').scrollTop=1e9; }catch(e){} },0); } }
function tabMark(v){ document.querySelectorAll('#tabBar .tab').forEach(t=>{ if(t.dataset.view===v) t.setAttribute('aria-current','page'); else t.removeAttribute('aria-current'); }); }
document.querySelectorAll('#tabBar .tab').forEach(t=>t.onclick=()=>showView(t.dataset.view));

// ---------- the settings sheet ----------
let drawerFrom=null;
function drawerChanged(open, was){ if(open===was) return;
  tabMark(open?'settings':(app.dataset.view||'luke'));
  if(open){ drawerFrom=document.activeElement; setTimeout(()=>{ try{ $('closeBtn').focus({preventScroll:true}); }catch(e){} },30); }
  else if(drawerFrom && drawerFrom.isConnected && drawerFrom!==document.body){ try{ drawerFrom.focus({preventScroll:true}); }catch(e){} drawerFrom=null; } }
(()=>{ const body=$('setBody'), nav=$('setNav'); if(!body||!nav) return;
  // pressed: that section stays marked until he scrolls himself (the last ones can't reach the top); at the very end, the last
  let pressed=false; ['wheel','pointerdown','touchmove','keydown'].forEach(k=>$('drawer').addEventListener(k,()=>{ pressed=false; },{passive:true}));
  nav.querySelectorAll('button').forEach(b=>b.onclick=()=>{ const s=$(b.dataset.sec); if(s){ pressed=true; body.scrollTo({top:s.offsetTop-body.offsetTop-8, behavior:quiet()?'auto':'smooth'}); nav.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b)); } });
  body.addEventListener('scroll',()=>{ if(pressed) return; const y=body.scrollTop+body.offsetTop+40, end=body.scrollHeight-body.scrollTop-body.clientHeight<2; let cur=null;
    nav.querySelectorAll('button').forEach(b=>{ const s=$(b.dataset.sec); if(s && s.offsetParent!==null && (end||s.offsetTop<=y)) cur=b; });
    if(cur) nav.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===cur)); },{passive:true}); })();

// ---------- fields check themselves as each is finished ----------
function fieldNote(id, text, kind){ const n=$(({accIn:'accNote', vocIn:'vocNote', memIn:'memNote'})[id]); const inp=$(id);
  if(inp) inp.classList.toggle('bad', kind==='bad'); if(!n) return; n.textContent=text||''; n.className='fieldnote'+(kind?' '+kind:''); }
const FIELD_CHECK={
  accIn:v=>!v?'':/^(?:[a-z]:[\\/]|\\\\|\/)/i.test(v)?'':'Write the whole folder path, starting with its drive, such as D:\\Projects.',
  vocIn:v=>!v?'':v.length<2?'A name needs at least two letters.':/[a-z]/i.test(v)?'':'A name needs letters.',
  memIn:v=>!v?'':v.length<3?'That is too short to be worth remembering.':v.length>280?(300-v.length)+' characters left.':''};
// Returns true when the field is not right yet (and says why under it).
function checkField(id){ const inp=$(id); if(!inp) return false; const msg=FIELD_CHECK[id](inp.value.trim()); fieldNote(id, msg, msg&&!/characters left/.test(msg)?'bad':''); return !!msg&&!/characters left/.test(msg); }
['accIn','vocIn','memIn'].forEach(id=>{ const inp=$(id); if(!inp) return;
  inp.addEventListener('blur',()=>checkField(id)); inp.addEventListener('input',()=>{ if(inp.classList.contains('bad')||id==='memIn') checkField(id); }); });
(()=>{ const add=$('memAdd'); if(!add) return; const go=add.onclick; add.onclick=async()=>{ if(checkField('memIn')) return; await go(); }; })();

// ---------- the palette: Recent, autocomplete ----------
const PAL_GROUPS={RECENT:'Recent', SESSIONS:'Sessions', PROJECTS:'Projects', LUKE:'Luke'};
function recentList(){ try{ const a=JSON.parse(localStorage.getItem('luke.recent')||'[]'); return Array.isArray(a)?a:[]; }catch(e){ return []; } }
function recentAdd(name, folder){ if(!name) return; const a=recentList().filter(x=>!(folder?sameFolder(x.folder,folder):x.name===name));
  a.unshift({name, folder:folder||'', t:Date.now()}); try{ localStorage.setItem('luke.recent', JSON.stringify(a.slice(0,8))); }catch(e){} }
// The last projects and sessions opened, as their first command ("Go to X" for an open tab, else "Open X"), at the top.
function palRecent(items){ const out=[];
  for(const r of recentList()){ if(out.length>=4) break;
    const it=items.find(i=>i.pn && (r.folder?(i.pf&&sameFolder(i.pf,r.folder)):i.pn===r.name) && /^(?:Go to|Open) /.test(i.label));
    if(it && !out.some(o=>o.label===it.label)) out.push(Object.assign({}, it, {g:'RECENT', key:'RECENT|'+it.label, deep:false})); }
  return out; }
// Typing part of a project's name completes it (Tab or → accepts): "her" → "Heron Yard", "open kes" → "open Kestrel Forge".
function palGhost(q){ const g=$('palGhost'); if(!g) return; PAL.ghost=''; g.textContent='';
  if(!q || /\s$/.test(q)) return; let names=[];
  try{ names=palProjects().map(p=>p.name).filter(Boolean); }catch(e){}
  const words=q.split(/(\s+)/); let done='';
  for(let i=0;i<words.length;i++){ const tail=words.slice(i).join(''); if(/^\s/.test(tail)){ done+=words[i]; continue; }
    if(tail.length>=2){ const hit=names.find(n=>n.toLowerCase().startsWith(tail.toLowerCase()) && n.length>tail.length); if(hit){ PAL.ghost=done+hit; break; } }
    done+=words[i]; }
  if(!PAL.ghost) return;
  const t=document.createElement('span'); t.className='typed'; t.textContent=q; g.append(t, document.createTextNode(PAL.ghost.slice(q.length))); }
