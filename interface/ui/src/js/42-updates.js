// ---------- Settings > Updates, the "Updated to …" line, Copy Diagnostics (2026-12-19; server: luke_update.py) ----------
// Everything goes through setupApi (37-setup-wizard.js: the page key, a 404 = an older server). Without /update the
// section stays hidden and the diagnostics button says so.
const UPD={st:null, busy:false, timer:0};
const updApi=(p,b)=>setupApi(p,b);
function updWhen(t){ if(!t) return 'never'; const d=new Date(t*1000), now=new Date();
  return d.toDateString()===now.toDateString()?'today at '+hm(d):d.toLocaleDateString(undefined,{day:'numeric',month:'short'})+' at '+hm(d); }
function updText(st){
  if(st.applying && Date.now()/1000-(st.applying.t||0)<900) return st.applying.action==='rollback'?'Going back to the earlier version; I’ll be back in a moment.':'Installing the update; I’ll be back in a moment.';
  const L=st.last;
  if(L && !L.ok && st.available && st.failed===((st.latest||{}).version)) return `The update to ${L.version} didn’t install, and nothing was changed: ${L.error||'see the diagnostics'}`;
  if(st.error && !st.available) return st.error;
  if(st.available){ const v=st.latest.version;
    if(st.blocked) return `Luke ${v} is out. ${st.blocked[0].toUpperCase()+st.blocked.slice(1)}.`;
    if(!st.staged || st.staged.version!==v){                    // nothing of this version is here (an older one, that did not install, may be)
      if(st.error) return `Luke ${v} is out. ${st.error}`;
      return `Luke ${v} is out.`+(st.auto&&v!==st.failed&&v!==st.skip?' It downloads in the background.':''); }
    return st.auto?`Luke ${v} is downloaded and checked; it installs the next time you leave me alone for five minutes.`:`Luke ${v} is downloaded and checked.`; }
  return 'Up to date. Last checked '+updWhen(st.last_check)+'.'; }
function updRender(){ const st=UPD.st; if(!st) return;
  $('secUpdates').hidden=false; const nav=$('navUpdates'); if(nav) nav.hidden=false;
  $('updVer').textContent=st.version+(st.install==='git'?' · git checkout':'');
  $('updState').textContent=updText(st);
  const t=$('t-autoupd'); t.classList.toggle('on',!!st.auto); t.setAttribute('aria-checked',st.auto?'true':'false');
  const host=$('updBtns'); host.textContent='';
  const btn=(label,fn,cls)=>{ const b=document.createElement('button'); b.type='button'; b.className='prev'+(cls?' '+cls:''); b.textContent=label; b.onclick=fn; host.appendChild(b); return b; };
  const busy=st.applying && Date.now()/1000-(st.applying.t||0)<900;
  if(st.available && !st.blocked && !busy) btn('Install '+st.latest.version+' Now', updInstall, 'primary');
  if(st.latest && st.latest.notes && st.available) btn('What’s New', ()=>updNotes(st.latest.version, st.latest.notes));
  if(st.previous && st.previous.version && !busy) btn('Roll Back to '+st.previous.version, updRollback);
  if(st.last && !st.last.ok) btn('Copy Diagnostics', copyDiagnostics); }
function updNotes(v, notes){ const n=$('updNotes'); const open=n.hidden||n.dataset.v!==v; n.hidden=!open; n.dataset.v=v; n.textContent='';
  if(!open) return; const h=document.createElement('b'); h.textContent='Luke '+v; const p=document.createElement('div'); p.className='updtext'; p.textContent=String(notes||'').replace(/\*\*/g,'').trim(); n.append(h,p); }
async function updLoad(){ const st=await updApi('/update/state'); if(st && st.version){ UPD.st=st; updRender(); updJust(); return st; } return null; }
async function updCheck(){ if(UPD.busy) return; UPD.busy=true; $('updState').textContent='Checking GitHub…';
  try{ const st=await updApi('/update/check',{}); if(st && st.version){ UPD.st=st; updRender(); } else showToast((st&&st.error)||'I couldn’t check just now.','warn'); } finally{ UPD.busy=false; } }
async function updInstall(){ const st=UPD.st; if(!st||!st.available) return;
  if(!confirm(`Install Luke ${st.latest.version} now? I’ll restart, which takes about half a minute. Sessions in my window keep running.`)) return;
  $('updState').textContent='Downloading and checking '+st.latest.version+'…';
  const r=await updApi('/update/apply',{}); if(r && r.version){ UPD.st=r; updRender(); }
  if(!r||r.ok===false) showToast((r&&r.error)||'The update didn’t start.','warn'); else showToast('Installing the update; I’ll be back in a moment.','good'); }
async function updRollback(){ const st=UPD.st; if(!st||!st.previous) return;
  if(!confirm(`Go back to Luke ${st.previous.version}? I’ll restart. Automatic updates will skip ${st.version}.`)) return;
  const r=await updApi('/update/rollback',{}); if(!r||r.ok===false) showToast((r&&r.error)||'That didn’t work.','warn'); else { showToast('Going back to '+st.previous.version+'; I’ll be back in a moment.','good'); updLoad(); } }
async function updAuto(){ const st=UPD.st; if(!st) return; const on=!st.auto; const r=await updApi('/update/auto',{on});
  if(r && r.version){ UPD.st=r; updRender(); showToast(on?'I’ll keep myself up to date.':'I’ll only update when you say so.','good'); } else showToast('I couldn’t change that just now.','warn'); }
// After an update: one quiet line in the conversation, the release notes behind a click (shown once).
function updJust(){ const j=UPD.st&&UPD.st.just_updated; if(!j||j.seen||UPD.saidJust) return; UPD.saidJust=true;
  const log=$('log'); if(!log) return; const d=document.createElement('div'); d.className='qline updline'; d.dataset.t=String(Date.now());
  const s=document.createElement('span'); s.className='qtx'; s.textContent='Updated to '+j.to+'.'; d.appendChild(s);
  if(j.notes){ const b=document.createElement('button'); b.type='button'; b.className='qundo'; b.textContent='What’s New'; b.setAttribute('aria-expanded','false');
    const box=document.createElement('div'); box.className='updnotes'; box.hidden=true; box.textContent=String(j.notes).replace(/\*\*/g,'').trim();
    b.onclick=()=>{ box.hidden=!box.hidden; b.setAttribute('aria-expanded',String(!box.hidden)); }; d.append(b); log.appendChild(d); log.appendChild(box); }
  else log.appendChild(d);
  log.scrollTop=1e9; updApi('/update/seen',{}); }
// Copy Diagnostics: doctor.py --report from the server, with personal details already taken out there.
async function copyDiagnostics(){ showToast('Gathering diagnostics…','info');
  const r=await updApi('/update/diagnostics'); if(!r||!r.text){ showToast((r&&r.error)||'Diagnostics need a newer Luke server.','warn'); return; }
  try{ await navigator.clipboard.writeText(r.text); showToast('Diagnostics copied: only versions, counts and Luke’s own messages. Paste them into your bug report, and please don’t attach the log.','good'); }
  catch(e){ const w=window.open('','_blank'); if(w){ w.document.title='LUKE diagnostics'; const pre=w.document.createElement('pre'); pre.textContent=r.text; w.document.body.appendChild(pre); } else showToast('I couldn’t copy them; the browser refused.','warn'); } }
// Only a server that says so in /config (CFG.updates) is asked: an older one would answer 404, which the console logs.
function updInit(tries){ tries=tries||0; if(typeof CFG==='undefined'||!CFG){ if(tries<60) setTimeout(()=>updInit(tries+1),500); return; }
  const dg=$('diagBtn'); if(!CFG.updates){ if(dg) dg.onclick=()=>showToast('Diagnostics need a newer Luke server: run interface/doctor.py --report instead.','warn'); return; }
  const t=$('t-autoupd'); if(!t||t._on) return; t._on=1;
  t.onclick=updAuto; t.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); updAuto(); } };
  $('updCheck').onclick=updCheck; if(dg) dg.onclick=copyDiagnostics;
  updLoad(); clearInterval(UPD.timer); UPD.timer=setInterval(()=>{ if(!document.hidden && $('drawer').classList.contains('open')) updLoad(); }, 20000); }
window.addEventListener('load', ()=>setTimeout(()=>{ try{ updInit(); }catch(e){ console.warn('LUKE updates:',e); } }, 1200));
