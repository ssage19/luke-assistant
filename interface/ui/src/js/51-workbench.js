// ---------------------------------------------------------------- Workbench jobs (1.3 item 14)
// "Make a budget from my three bank CSVs in Downloads": the server copies the files into a job folder of its own and a new
// Claude Code session works on the copies (luke_workbench.py). When it settles, a result card (kind 'result') and a row
// in Today's Results say what it made. Nothing goes back by itself: Copy back… shows every write the server would make
// (POST /brain/workbench/plan) and the one filled button carries out exactly that plan (its hash); anything that changed
// in between is refused by the server ("The files changed; look again.").
const WB={jobs:[], tseq:null, loaded:false, dismissed:new Set(), sheet:null, opener:null};
const WB_NOTE='Copies went to the session; Claude Code sends what it reads to Anthropic.';
try{ (JSON.parse(localStorage.getItem('luke.wbDismissed')||'[]')||[]).forEach(x=>WB.dismissed.add(String(x))); }catch(e){}
function wbSaveDismissed(){ try{ localStorage.setItem('luke.wbDismissed', JSON.stringify([...WB.dismissed].slice(-60))); }catch(e){} }

// ---------- reading the jobs (on load, and whenever /stats today.seq moves: a result bumps it) ----------
async function wbLoad(){ let d=null; try{ d=await termApi('/brain/workbench'); }catch(e){} if(!d||!Array.isArray(d.jobs)) return;
  WB.jobs=d.jobs; WB.loaded=true; try{ cardsRender(); }catch(e){} }
function wbSeen(t){ if(!t||typeof t.seq!=='number'||t.seq===WB.tseq) return; WB.tseq=t.seq; wbLoad(); }
{ const _ts=todaySeen; todaySeen=function(t,tk){ _ts(t,tk); try{ wbSeen(t); }catch(e){} }; }
function wbJob(id){ return WB.jobs.find(j=>j.id===id)||null; }
function wbCount(j){ const r=(j&&j.result)||{}; return (r.new||[]).length+(r.changed||[]).length; }

// ---------- the card (38-cards.js draws it; kind 'result', after questions and reminders) ----------
function wbCards(){ const out=[];
  for(const j of WB.jobs){ if(j.state!=='done' || WB.dismissed.has(j.id)) continue;
    out.push({key:'w:'+j.id, kind:'result', word:'Result', name:j.name, title:`${j.name} is done`, text:j.summary||'', note:WB_NOTE, job:j}); }
  return out; }
function wbCardButtons(c, el, row, btn){ const j=c.job;
  if(wbCount(j)){ const b=btn('Copy Back…','go',()=>wbSheet(j, b),'See every file it would write, then copy them back'); b.setAttribute('aria-haspopup','dialog'); }
  btn('Open','',()=>wbOpen(j),'Show its session');
  btn('Dismiss','',()=>{ WB.dismissed.add(j.id); wbSaveDismissed(); try{ cardsRender(); }catch(e){} },'Hide this card; it stays in Today until you copy back or forget it'); }

// ---------- Today's Results row (47-today.js calls it for kind 'workbench') ----------
function wbTodayRow(x){ const r=tdRow(x.name||'A job', x.line||'', 'Workbench'); const acts=tdEl('div','tdacts'); r.append(acts);
  const j=wbJob(x.id)||{id:x.id, name:x.name||'A job'};
  const mk=(label,cls,go,tip)=>{ const b=tdEl('button','cbtn'+(cls?' '+cls:''),label); b.type='button'; if(tip) b.title=tip; b.onclick=()=>go(b); acts.append(b); return b; };
  if((x.actions||[]).includes('copy_back')){ const b=mk('Copy Back…','go',bb=>wbSheet(j, bb),'See every file it would write, then copy them back'); b.setAttribute('aria-haspopup','dialog'); }
  mk('Open','',()=>wbOpen(j),'Show its session');
  mk('Forget','',b=>wbForget(j,b),'Forget this job (its folder stays)');
  return r; }
async function wbForget(j, b){ if(!b._armed){ b._armed=true; b.textContent='Forget? Press again'; clearTimeout(b._t); b._t=setTimeout(()=>{ b._armed=false; b.textContent='Forget'; },4000); return; }
  b.disabled=true; let r=null; try{ r=await termApi('/brain/workbench/forget',{id:j.id}); }catch(e){}
  if(!(r&&r.ok)){ b.disabled=false; showToast((r&&r.text)||'I couldn’t forget that just now.','warn'); return; }
  addQuiet(r.text, Date.now()); wbLoad(); try{ todayLoad(false, true); }catch(e){} }

// ---------- Open: the job's session in a tab (reopened by its conversation when it has ended) ----------
async function wbOpen(j){ let r=null; try{ r=await termApi('/brain/workbench/open',{id:j.id}); }catch(e){}
  if(!(r&&r.ok&&r.term)){ showToast((r&&r.text)||'I couldn’t open that job’s session just now.','warn'); return; }
  try{ await termRefresh(); }catch(e){}
  try{ termFold(false); termActivate(r.term,{focus:true}); if(innerWidth<900) showView('sessions'); }catch(e){} }

// ---------- Copy back…: every write first, then one button ----------
const WB_ACT={new:'New', overwrite:'Replace', skip:'Skipped'};
function wbSize(n){ n=+n||0; return n>=1048576?(n/1048576).toFixed(1)+' MB':n>=1024?Math.round(n/1024)+' KB':n+' bytes'; }
async function wbSheet(j, opener){ let d=null; try{ d=await termApi('/brain/workbench/plan',{id:j.id}); }catch(e){}
  if(!(d&&d.ok&&Array.isArray(d.plan))){ showToast((d&&d.text)||'I couldn’t look at that job just now.','warn'); return; }
  wbSheetClose(true); WB.opener=opener||document.activeElement;
  const n=d.plan.filter(p=>p.action!=='skip').length;
  const back=document.createElement('div'); back.className='wbback'; back.id='wbBack';
  const dlg=document.createElement('div'); dlg.className='wbsheet'; dlg.id='wbSheet'; dlg.setAttribute('role','dialog'); dlg.setAttribute('aria-modal','true');
  dlg.setAttribute('aria-labelledby','wbTitle'); dlg.setAttribute('aria-describedby','wbLead'); dlg.dataset.job=j.id;
  const h=document.createElement('h2'); h.id='wbTitle'; h.textContent=`Copy back from “${j.name||'the job'}”`;
  const lead=document.createElement('p'); lead.id='wbLead'; lead.className='wblead';
  lead.textContent=d.plan.length ? 'Nothing is written until you press the button. Every file it replaces is copied into the job’s backup folder first.' : 'The job made no new or changed files.';
  const ul=document.createElement('ul'); ul.className='wblist'; ul.setAttribute('aria-label','What would be written');
  for(const p of d.plan){ const li=document.createElement('li'); li.className='wbitem a-'+p.action;
    const a=document.createElement('span'); a.className='wbact'; a.textContent=WB_ACT[p.action]||p.action;
    const m=document.createElement('div'); m.className='wbmain';
    const to=document.createElement('div'); to.className='wbto'; to.textContent=p.to||p.from;
    const sub=document.createElement('div'); sub.className='wbsub'; sub.textContent=(p.action==='skip'&&p.why?p.why.charAt(0).toUpperCase()+p.why.slice(1)+' · ':'')+'from '+p.from;
    m.append(to,sub); const sz=document.createElement('span'); sz.className='wbsize'; sz.textContent=wbSize(p.size);
    li.append(a,m,sz); li.setAttribute('aria-label',`${WB_ACT[p.action]||p.action}: ${p.to||p.from}, ${wbSize(p.size)}${p.action==='skip'&&p.why?', '+p.why:''}`); ul.append(li); }
  const foot=document.createElement('div'); foot.className='wbfoot';
  const cancel=document.createElement('button'); cancel.type='button'; cancel.className='cbtn wbcancel'; cancel.textContent='Cancel'; cancel.onclick=()=>wbSheetClose();
  const go=document.createElement('button'); go.type='button'; go.className='cbtn go wbgo'; go.id='wbGo';
  go.textContent=n?`Copy ${n} file${n===1?'':'s'} back`:'Nothing to copy back'; go.disabled=!n;
  go.onclick=async()=>{ if(go.disabled) return; go.disabled=true; cancel.disabled=true;
    let r=null; try{ r=await termApi('/brain/workbench/copyback',{id:j.id, hash:d.hash}); }catch(e){}
    wbSheetClose();
    if(!(r&&r.ok)){ showToast((r&&r.text)||'Nothing was copied back: my server didn’t answer.','warn'); if(r&&r.text) addQuiet(r.text, Date.now()); }
    else { showToast(r.text,'good'); addQuiet(r.text, Date.now()); }
    wbLoad(); try{ todayLoad(false, true); }catch(e){} };
  foot.append(cancel, go); dlg.append(h, lead, ul, foot); back.append(dlg); document.body.append(back);
  back.addEventListener('mousedown',e=>{ if(e.target===back) wbSheetClose(); });
  dlg.addEventListener('keydown',e=>{ e.stopPropagation();
    if(e.key==='Escape'){ e.preventDefault(); wbSheetClose(); return; }
    if(e.key!=='Tab') return; const f=[...dlg.querySelectorAll('button:not([disabled]),[tabindex="0"]')]; if(!f.length) return;
    const first=f[0], last=f[f.length-1];
    if(e.shiftKey && document.activeElement===first){ e.preventDefault(); last.focus(); }
    else if(!e.shiftKey && document.activeElement===last){ e.preventDefault(); first.focus(); }
    else if(!dlg.contains(document.activeElement)){ e.preventDefault(); first.focus(); } });
  WB.sheet=back; (n?go:cancel).focus(); }
function wbSheetClose(quietly){ const b=WB.sheet||$('wbBack'); if(!b) return; b.remove(); WB.sheet=null;
  const o=WB.opener; WB.opener=null; if(!quietly && o && o.isConnected) try{ o.focus(); }catch(e){} }

// ---------- a job asked for by voice ----------
// The model's [[do: job | name | instruction | file …]] runs only when your own words named every file (its stem, or a
// word of it of four letters or more) and the instruction is mostly yours: luke_brain._job_ask is the same rule.
function jobYours(x, said){ x=x||[]; const low=String(said||'').toLowerCase();
  for(const f of x.slice(2)){
    if(String(f).includes('*')){ const ws=(String(f).toLowerCase().match(/[a-z0-9]+/g)||[]).filter(w=>w.length>=3);   // "*.csv in Downloads" (2026-12-21)
      if(ws.length && ws.every(w=>low.includes(w))) continue; return false; }
    const base=String(f).split(/[\\/]/).pop(), stem=base.replace(/\.[^.]*$/,'').toLowerCase();
    if(stem && low.includes(stem)) continue;
    if((stem.match(/[a-z0-9]+/g)||[]).some(w=>w.length>=4 && low.includes(w))) continue;
    return false; }
  return closeWords(said, x[1]||''); }
function jobAskText(a){ const names=(a||[]).slice(2).map(f=>String(f).split(/[\\/]/).pop());
  return 'Start a workbench job'+(names.length?' with '+(names.length>1?names.slice(0,-1).join(', ')+' and '+names[names.length-1]:names[0]):'')+'?'; }
DO_ASK.job=a=>jobAskText(a);
