// ---------- small helpers ----------
const squash=s=>(s||'').toLowerCase().replace(/[^a-z0-9]/g,'');
const baseName=p=>(p||'').split(/[\\/]/).pop()||p||'';
// Is a project's name said in the text as whole words ("yarrow panel" for Yarrow-Panel)? Never as letters inside other words.
function mentions(text,name){ const want=squash(name); if(want.length<4) return false;
  const w=String(text||'').toLowerCase().split(/[^a-z0-9]+/).filter(Boolean);
  for(let i=0;i<w.length;i++){ let got=''; for(let k=i;k<w.length&&k<i+6;k++){ got+=w[k]; if(got===want) return true; if(!want.startsWith(got)) break; } }
  return false; }
const normPath=f=>String(f||'').toLowerCase().replace(/\//g,'\\').replace(/\\+$/,'');
const sameFolder=(a,b)=>!!a&&!!b&&normPath(a)===normPath(b);
function pick(a){return a[Math.floor(Math.random()*a.length)];}
function hm(d){ return d.toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'}); }
function ago(s){ if(s<60)return s+'s ago'; if(s<3600)return Math.floor(s/60)+'m ago'; if(s<86400)return Math.floor(s/3600)+'h ago'; return Math.floor(s/86400)+'d ago'; }
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}

// ---------- conversation memory (survives a refresh) ----------
const HIST_KEY='luke.history', HIST_KEEP=80, CTX_MSGS=30;   // keep 80 on disk, send the last 30 to the model
// A message can carry the text of a file he read for it. Only the three most recent keep that text on disk.
function saveHistory(){ try{ const h=history.slice(-HIST_KEEP).map(m=>m); let n=0;
  for(let i=h.length-1;i>=0;i--) if(h[i].file && ++n>3){ h[i]={...h[i]}; delete h[i].file; }
  localStorage.setItem(HIST_KEY,JSON.stringify(h)); }catch(e){} try{ phoneLines(); }catch(e){} }
function loadHistory(){ try{ const h=JSON.parse(localStorage.getItem(HIST_KEY)||'[]');
  return Array.isArray(h)?h.filter(m=>m&&(m.role==='user'||m.role==='assistant')&&typeof m.content==='string'):[]; }catch(e){ return []; } }

// ---------- system alerts ----------
// The bell holds only real problems that are happening NOW: one row per kind, updated in place and
// removed when the problem clears. Confirmations ("saved", "connected") are a brief toast, nothing more.
let alerts=new Map(), unseen=new Set(), toastTimer=null;
function timeStr(d){ return d.toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'}); }
function notify(text, level='info', key){
  if(level==='warn'||level==='crit'){ const k=key||text, prev=alerts.get(k);
    alerts.set(k,{text,level,time:new Date(),count:prev?prev.count+1:1});
    if(!$('alertDrop').classList.contains('open')) unseen.add(k);
    updateBell(); renderAlerts();
    if(prev) return; }                       // you were already told; the row just updates quietly
  showToast(text, level);
}
function resolveAlert(key){ if(alerts.delete(key)){ unseen.delete(key); updateBell(); renderAlerts(); } }
function showToast(text,level,act){ const el=$('toast'); el.className='toast show '+level; el.textContent=text;
  if(act&&act.text&&typeof act.go==='function'){ const a=document.createElement('button'); a.type='button'; a.className='tact'; a.textContent=act.text;   // a button: Tab and Enter reach it (2026-12-21)      // one way back, for a few seconds
    a.onclick=()=>{ clearTimeout(toastTimer); el.className='toast'; try{ act.go(); }catch(e){ console.warn('LUKE toast:',e); } }; el.appendChild(a); }
  clearTimeout(toastTimer); toastTimer=setTimeout(()=>{el.className='toast';},act?10000:4500); }
// The inbox lives in the Alerts popover (2026-12-19): its count is part of the badge for as long as anything waits.
function inboxCount(){ try{ return IB.items.length; }catch(e){ return 0; } }
function updateBell(){ const b=$('bellBadge'), ib=inboxCount(), n=unseen.size+ib; b.textContent=n>9?'9+':n; b.classList.toggle('show',n>0); $('bellBtn').classList.toggle('has',alerts.size>0||ib>0);
  $('bellBtn').setAttribute('aria-label', n?`Alerts, ${n} waiting`:'Alerts'); if(typeof badgePop==='function') badgePop(b); }
function renderAlerts(){ const host=$('adList'); if(!alerts.size){ host.innerHTML=inboxCount()?'':'<div class="adempty">Nothing needs your attention.</div>'; return; }
  host.innerHTML=[...alerts.values()].sort((a,b)=>b.time-a.time).map(a=>`<div class="aitem ${a.level}"><span class="ic"></span><span class="tx">${esc(a.text)}${a.count>1?` <b>×${a.count}</b>`:''}</span><span class="tm">${timeStr(a.time)}</span></div>`).join(''); }
function closeAlerts(){ $('alertDrop').classList.remove('open'); }

