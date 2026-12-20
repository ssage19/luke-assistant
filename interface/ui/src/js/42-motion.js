// ================================================================================================================
// MOTION ON THE PC PAGE (2026-12-19, the user's approved list). Small, functional, 0.15–0.35 s, never looping at rest,
// and all of it off under reduced motion (the state then changes at once). Helpers used by the rest of the page:
//   sweep       one indicator under the session tabs and behind the Settings sidebar's selection, moved by transform
//   badgePop    a count that goes UP springs in once (Alerts, the folded side rail, the narrow tab bar)
//   glideToggle a fold opens / closes by height and ends at auto ("n updates", Show earlier, Show More)
//   flipSnap / flipPlay   rows and cards glide to their new places when the list reorders or loses one (FLIP)
//   floatField  a text field's label sits in the field and floats up on focus or once it holds a value
//   stagger     first appearance only: rows, settings sections, the wizard's model cards, ~30 ms apart, at most 8
// growRows (35-design.js) is the row/height helper these extend. CSS: 13-motion.css.
// ================================================================================================================
const MOTION={ease:'cubic-bezier(.32,.72,0,1)', spring:'cubic-bezier(.34,1.36,.64,1)', boardIn:false, setIn:false, wzIn:false};
const canAnimate=()=>!quiet() && !!Element.prototype.animate;

// ---------- 1. the sweeping indicator ----------
// The indicator is one element inside the strip; only its transform moves (a 100 px bar scaled to the tab's width).
function sweepPlace(ind, to, animate){ const from=ind._to; if(from===to) return; ind._to=to;
  if(ind._a){ try{ ind._a.cancel(); }catch(e){} ind._a=null; }
  ind.style.transform=to;
  if(!animate || !from || from===to || !canAnimate()) return;
  ind._a=ind.animate([{transform:from},{transform:to}],{duration:260, easing:MOTION.ease});
  ind._a.onfinish=ind._a.oncancel=()=>{ ind._a=null; }; }
function tabSweep(animate){ const host=$('termTabs'); if(!host) return; let ind=host._ind;
  if(!ind){ ind=document.createElement('i'); ind.className='tind'; ind.setAttribute('aria-hidden','true'); host._ind=ind; host.classList.add('swept'); }
  if(ind.parentNode!==host) host.appendChild(ind);              // termTabs() rebuilds the strip; the indicator goes back in
  const on=host.querySelector('.ttab.on');
  if(!on || !on.offsetWidth){ if(ind.classList.contains('show')) ind.classList.remove('show'); ind._to=''; return; }
  const to=`translateX(${on.offsetLeft}px) scaleX(${(on.offsetWidth/100).toFixed(4)})`;
  const was=ind.classList.contains('show'); if(!was) ind.classList.add('show'); sweepPlace(ind, to, animate!==false && was); }
function navSweep(animate){ const nav=$('setNav'); if(!nav) return; let ind=nav._ind;
  if(!ind){ ind=document.createElement('i'); ind.className='navind'; ind.setAttribute('aria-hidden','true'); nav.prepend(ind); nav._ind=ind; nav.classList.add('swept'); }
  const on=nav.querySelector('button.on');
  if(!on || !on.offsetHeight){ if(ind.classList.contains('show')) ind.classList.remove('show'); ind._to=''; return; }
  if(ind.style.height!==on.offsetHeight+'px') ind.style.height=on.offsetHeight+'px';
  if(ind.style.width!==on.offsetWidth+'px') ind.style.width=on.offsetWidth+'px';
  const to=`translate(${on.offsetLeft}px,${on.offsetTop}px)`;
  const was=ind.classList.contains('show'); if(!was) ind.classList.add('show'); sweepPlace(ind, to, animate!==false && was); }
(function sweepInit(){ try{
  // only when the strip was really rebuilt (termTabs is called on every poll and returns early otherwise; reading the
  // tab's place then would cost a layout for nothing)
  const tt=termTabs; termTabs=function(){ const h=$('termTabs'), k=h&&h._k; const r=tt.apply(this, arguments); if(h && h._k!==k) try{ tabSweep(); }catch(e){} return r; };
  // the sidebar's buttons change class as you choose or scroll; the indicator's own class changes are not a reason
  // (classList.add queues a record even when nothing changes, so only the buttons are listened to)
  const nav=$('setNav'); if(nav){ new MutationObserver(ms=>{ if(ms.some(m=>m.target.tagName==='BUTTON')) navSweep(); }).observe(nav,{subtree:true, attributes:true, attributeFilter:['class']}); }
  // a new size: put both where they belong without a glide
  let rt=null; addEventListener('resize',()=>{ clearTimeout(rt); rt=setTimeout(()=>{ tabSweep(false); navSweep(false); },120); });
}catch(e){ console.warn('LUKE motion (sweep):',e); } })();

// ---------- 2. a count that goes up pops ----------
function badgeNum(el){ const t=String(el.textContent||'').trim(); return t==='9+'?10:(parseInt(t,10)||0); }
function badgePop(el){ if(!el) return; const n=badgeNum(el), was=el._bn; el._bn=n;
  const shown=!el.hidden && (!el.classList.contains('badge') || el.classList.contains('show'));
  if(was===undefined || n<=was || !shown || quiet()) return;      // first reading, the same, or down: no pop
  el.classList.remove('bpop'); void el.offsetWidth; el.classList.add('bpop');
  el.addEventListener('animationend',()=>el.classList.remove('bpop'),{once:true}); }

// ---------- 3. folds glide open and closed ----------
// show: open or close; apply(on) makes the change (the hidden attribute or a class). The element animates its height
// from where it is now (so a second click mid-way turns it round) and ends at auto. While closing, it stays on screen
// (its display held inline) until the height reaches 0; the hidden attribute / class are already right meanwhile.
function glideToggle(el, show, apply){ if(!el){ apply(show); return; }
  if(!canAnimate() || !el.isConnected){ apply(show); return; }
  const r0=el.getBoundingClientRect().height, wasShown=getComputedStyle(el).display!=='none', disp=getComputedStyle(el).display;
  if(el._glide){ const g=el._glide; el._glide=null; try{ g.cancel(); }catch(e){} el.style.overflow=''; el.classList.remove('gliding'); el.style.removeProperty('display'); }
  apply(show);
  let h1;
  if(show){ el.style.removeProperty('display'); h1=el.getBoundingClientRect().height; if(h1<1) return; }
  else { if(!wasShown || r0<1) return; el.style.setProperty('display', disp, 'important'); h1=0; }
  const h0=wasShown?r0:0; if(Math.abs(h1-h0)<1){ if(!show) el.style.removeProperty('display'); return; }
  el.classList.add('gliding'); el.style.overflow='hidden';
  const a=el.animate([{height:h0+'px', opacity:show&&!wasShown?0:1},{height:h1+'px', opacity:show?1:0}],{duration:show?280:220, easing:MOTION.ease});
  el._glide=a;
  a.onfinish=a.oncancel=()=>{ if(el._glide!==a) return; el._glide=null; el.style.overflow=''; el.classList.remove('gliding'); if(!show) el.style.removeProperty('display'); }; }

// ---------- 4. FLIP: things glide to their new places ----------
function flipSnap(els){ const m=new Map(); if(!canAnimate()) return m;
  for(const e of els||[]) if(e && e.isConnected && e.getClientRects().length) m.set(e, e.getBoundingClientRect());
  return m; }
// Returns how many moved. Running glides are stopped first so the new start is where each one is on screen now.
function flipPlay(snap, opt){ opt=opt||{}; if(!snap || !snap.size || !canAnimate()) return 0;
  for(const e of snap.keys()) if(e._flip){ const f=e._flip; e._flip=null; try{ f.cancel(); }catch(x){} e.classList.remove('flipping'); }
  let n=0;
  for(const [e,r0] of snap){ if(!e.isConnected || !e.getClientRects().length) continue;
    const r1=e.getBoundingClientRect(), dx=r0.left-r1.left, dy=r0.top-r1.top;
    if(Math.abs(dx)<1 && Math.abs(dy)<1) continue;
    e.classList.add('flipping');
    const a=e.animate([{transform:`translate(${dx}px,${dy}px)`},{transform:'none'}],{duration:opt.ms||280, easing:MOTION.ease});
    e._flip=a; a.onfinish=a.oncancel=()=>{ if(e._flip===a){ e._flip=null; e.classList.remove('flipping'); } }; n++; }
  return n; }
// The palette rebuilds its list on every key: its matches are found again by their words.
function palSnap(){ const m=new Map(); if(!canAnimate()) return m; const list=$('palList'); if(!list) return m;
  list.querySelectorAll('.palit').forEach(d=>{ const k=(d.querySelector('.pall')||d).textContent; if(!m.has(k)) m.set(k, d.getBoundingClientRect()); }); return m; }
function palFlip(before){ if(!before || !before.size || !canAnimate()) return; const list=$('palList'); if(!list) return;
  list.querySelectorAll('.palit').forEach(d=>{ const k=(d.querySelector('.pall')||d).textContent, r0=before.get(k);
    if(!r0){ d.animate([{opacity:0},{opacity:1}],{duration:150, easing:'ease-out'}); return; }
    const r1=d.getBoundingClientRect(), dy=r0.top-r1.top; if(Math.abs(dy)<1) return;
    d.classList.add('flipping'); const a=d.animate([{transform:`translateY(${dy}px)`},{transform:'none'}],{duration:200, easing:MOTION.ease});
    a.onfinish=a.oncancel=()=>d.classList.remove('flipping'); }); }

// ---------- 5. the pairing code: six boxes, one after another, and Copy ----------
let PAIR_SEEN='';
function pairDigits(code){ code=String(code||''); const enter=PAIR_SEEN!==code && !quiet(); PAIR_SEEN=code;
  const box=s=>`<span class="dgs">${s.split('').map(d=>`<span class="dg">${esc(d)}</span>`).join('')}</span>`;
  return `<div class="phdigits${enter?' enter':''}" data-code="${esc(code)}" aria-label="Pairing code ${esc(code.split('').join(' '))}">${box(code.slice(0,3))} ${box(code.slice(3))}</div>`+
    `<button type="button" class="tunedef paircopy" aria-label="Copy the pairing code">Copy</button>`; }
function pairCopyWire(box){ const b=box&&box.querySelector('.paircopy'), d=box&&box.querySelector('.phdigits'); if(!b||!d) return;
  b.onclick=async()=>{ const code=d.dataset.code||''; let ok=false;
    try{ await navigator.clipboard.writeText(code); ok=true; }catch(e){ ok=false; }
    if(ok){ b.textContent='Copied'; clearTimeout(b._t); b._t=setTimeout(()=>{ b.textContent='Copy'; },1600); }
    else showToast('I couldn’t copy it: select the digits instead.','warn'); }; }

// ---------- 7. floating labels ----------
// The field's label sits inside it like a placeholder and floats up on focus or once there is a value (CSS does the
// floating: :focus and :placeholder-shown, so a value set by the page floats it too). The example the placeholder held
// ("owner/model-GGUF") shows only while the field is focused and empty. Not the composer.
const FLOAT_IDS=['wz-name','wz-url','wz-key','wz-repo','wz-file','wz-path','wz-hf','s-address','accIn','vocIn','memIn'];
function floatField(inp){ if(!inp || inp._fl || inp.id==='in') return; let lab=inp.id?document.querySelector(`label[for="${inp.id}"]`):null;
  const text=lab?lab.textContent.trim():(inp.getAttribute('aria-label')||'').trim(); if(!text) return;
  const had=document.activeElement===inp; inp._fl=1;
  const w=document.createElement('span'); w.className='fl'; inp.parentNode.insertBefore(w, inp); w.appendChild(inp); inp.classList.add('fli');
  if(lab) w.appendChild(lab);
  else { lab=document.createElement('label'); lab.htmlFor=inp.id; lab.textContent=text; lab.setAttribute('aria-hidden','true'); w.appendChild(lab); }
  lab.classList.add('flab');
  const ph=(inp.getAttribute('placeholder')||'').trim(); if(!ph || ph.toLowerCase()===text.toLowerCase()) inp.setAttribute('placeholder',' ');
  if(had) try{ inp.focus({preventScroll:true}); }catch(e){} }
function floatFields(){ FLOAT_IDS.forEach(id=>{ try{ floatField($(id)); }catch(e){ console.warn('LUKE floating label:',e); } }); }

// ---------- 8. first appearance: a short stagger ----------
// Played with the Web Animations API (rows rewrite their own class names on every fill, which would cut a CSS one
// short). MOTION.staggered lists what came in this way (the test reads it).
MOTION.staggered=[];
function stagger(els, step, what){ els=(els||[]).filter(e=>e&&e.isConnected); if(!els.length || !canAnimate()) return; step=step||30;
  els.forEach((e,i)=>{ e.animate([{opacity:0, transform:'translateY(6px)'},{opacity:1, transform:'none'}],{duration:280, delay:Math.min(i,8)*step, easing:MOTION.ease, fill:'backwards'});
    MOTION.staggered.push((what||'')+':'+(e.dataset.id||e.id||e.dataset.choice||i)); }); }
function boardFirstIn(els){ if(MOTION.boardIn || !els.length) return; MOTION.boardIn=true; stagger(els, 30, 'prow'); }
function settingsFirstIn(){ if(MOTION.setIn) return; MOTION.setIn=true; stagger([...document.querySelectorAll('#setBody > .group')], 30, 'group'); }
function wizCardsFirstIn(){ if(MOTION.wzIn) return; const c=[...document.querySelectorAll('#wzGroups .wzcard')]; if(!c.length) return; MOTION.wzIn=true; stagger(c, 30, 'wzcard'); }

(function motionInit(){ try{
  floatFields();
  const d=$('drawer'); if(d) new MutationObserver(()=>{ if(d.classList.contains('open')){ settingsFirstIn(); requestAnimationFrame(()=>navSweep(false)); } }).observe(d,{attributes:true, attributeFilter:['class']});
  requestAnimationFrame(()=>{ navSweep(false); tabSweep(false); });
}catch(e){ console.warn('LUKE motion:',e); } })();
