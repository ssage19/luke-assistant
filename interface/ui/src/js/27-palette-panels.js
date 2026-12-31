// ================================================================================================================
// ITEMS 7-12 (2026-12-15). The command palette (Ctrl+K), session presets per project, each project's activity, its
// changed files and their diffs (read-only), what Claude Code says about the usage limit, pop-out windows that are
// remembered, and keyboard focus on every control. Inserted before boot(); hooks into the code above are marked "i712".
// ================================================================================================================
const PRESET_LAB={model:{'':'As Claude Code chooses', haiku:'Haiku', sonnet:'Sonnet', opus:'Opus', fable:'Fable'},
  effort:{'':'Claude Code’s default', low:'Low', medium:'Medium', high:'High', xhigh:'Extra high', max:'Max'},
  mode:{'':'As Claude Code is set', default:'Ask each time', auto:'Auto mode', plan:'Plan first', acceptEdits:'Accept edits'}};
const PRESETS={map:new Map(), loaded:false};
const ROWX={tab:'act', more:{}};
const DIFF={open:false, show:false, folder:'', name:'', files:[], commits:[], sel:null, busy:false, need:'', at:0};
const USAGE={warned:null, queue:[]};
const POPS={bc:null, seen:{}, list:null};

// ---------- presets ----------
async function presetsLoad(){ let good=false;
  try{ const d=await termApi('/term/presets'); if(d&&d.ok){ PRESETS.map.clear(); (d.presets||[]).forEach(p=>PRESETS.map.set(normPath(p.folder),p)); PRESETS.loaded=true; good=true; PRESETS.wait=0; } }catch(_){}
  // a failed or non-ok answer waits before the next try (2 s, doubling to a minute): it used to be asked again at once,
  // thousands of times a second (validation 2026-12-21)
  if(!good){ PRESETS.failT=Date.now(); PRESETS.wait=Math.min(Math.max(2000,(PRESETS.wait||0)*2),60000); } }
const presetOf=folder=>folder?PRESETS.map.get(normPath(folder))||null:null;
function presetWords(p){ if(!p) return ''; return [PRESET_LAB.model[p.model]&&p.model?PRESET_LAB.model[p.model]:'', p.effort?PRESET_LAB.effort[p.effort].toLowerCase()+' effort':'', p.mode?PRESET_LAB.mode[p.mode]:'', p.prompt?'starting prompt':''].filter(Boolean).join(' · '); }
function presetForm(host, folder, name, done){ host.textContent=''; const p=presetOf(folder)||{};
  const f=document.createElement('div'); f.className='pset';
  const sel=(key,lab)=>{ const l=document.createElement('label'); l.textContent=lab; const s=document.createElement('select'); s.setAttribute('aria-label',lab+' for '+name);
    for(const [v,t] of Object.entries(PRESET_LAB[key])) s.add(new Option(t,v)); s.value=p[key]||''; l.htmlFor=s.id='ps-'+key+'-'+Math.random().toString(36).slice(2,7); f.append(l,s); return s; };
  const m=sel('model','Model'), e=sel('effort','Effort'), md=sel('mode','Permissions');
  const pl=document.createElement('label'); pl.textContent='Starting prompt'; pl.className='psfull';
  const ta=document.createElement('textarea'); ta.className='psfull'; ta.maxLength=1500; ta.value=p.prompt||''; ta.placeholder='Optional. Typed into each new conversation here.'; ta.setAttribute('aria-label','Starting prompt for '+name);
  const note=document.createElement('div'); note.className='psnote'; note.textContent='Used whenever I start or reopen a session here. The starting prompt goes only into new conversations.';
  const row=document.createElement('div'); row.className='pxrow psfull'; const msg=document.createElement('span'); msg.className='psmsg';
  const save=document.createElement('span'); save.className='askbtn yes'; save.textContent='Save';
  const clr=document.createElement('span'); clr.className='askbtn'; clr.textContent='Clear';
  const put=async(data)=>{ msg.className='psmsg'; msg.textContent='Saving…'; let d; try{ d=await termApi('/term/preset',Object.assign({folder},data)); }catch(_){ d={ok:false,error:'my server did not answer'}; }
    if(d&&d.ok){ await presetsLoad(); const w=presetWords(presetOf(folder)); msg.textContent=w?'Saved: '+w+'.':'Cleared.'; logFact(`${name}: session preset ${w?'set to '+w:'cleared'}.`); try{ fillRowPreset(); }catch(_){} if(done) done(true); }
    else { msg.className='psmsg bad'; msg.textContent='Not saved: '+((d&&d.error)||'it was refused')+'.'; } };
  save.onclick=()=>put({model:m.value, effort:e.value, mode:md.value, prompt:ta.value});
  clr.onclick=()=>{ m.value=e.value=md.value=''; ta.value=''; put({}); };
  row.append(save,clr,msg); f.append(pl,ta,note,row); host.appendChild(f); a11yPass(f); return f; }
// a line under the row's name when it has a preset
function fillRowPreset(){ if(!PRESETS.loaded){ if(!PRESETS.loading&&termOn()&&Date.now()-(PRESETS.failT||0)>=(PRESETS.wait||0)){ PRESETS.loading=true; presetsLoad().then(()=>{ PRESETS.loading=false; fillRowPreset(); }); } return; }
  boardRows.forEach(el=>{ const p=el._p; if(!p) return; let d=el.querySelector('.ppre'); const w=presetWords(presetOf(p.folder));
  if(!w){ if(d) d.remove(); return; } if(!d){ d=document.createElement('div'); d.className='ppre'; el.querySelector('.pname').after(d); } const t='Preset · '+w; if(d.textContent!==t) d.textContent=t; }); }

// ---------- a project's panel: activity, changes, preset ----------
function rowExt(id){ const el=boardRows.get(id); if(!el||boardOpen!==id) return; const p=el._p; if(!p) return;
  let x=el.querySelector('.pext'); if(!x){ x=document.createElement('div'); x.className='pext'; el.appendChild(x); }
  x.textContent=''; const tabs=document.createElement('div'); tabs.className='pxtabs'; tabs.setAttribute('role','tablist'); tabs.setAttribute('aria-label',p.name+' details');
  const body=document.createElement('div'); body.className='pxb'; body.setAttribute('role','tabpanel');
  for(const [k,lab] of [['act','Activity'],['chg','Changes'],['pre','Preset']]){ const t=document.createElement('span'); t.className='pxt'+(ROWX.tab===k?' on':''); t.textContent=lab; t.setAttribute('role','tab'); t.tabIndex=0; t.setAttribute('aria-selected',ROWX.tab===k?'true':'false');
    t.onclick=ev=>{ ev.stopPropagation(); ROWX.tab=k; rowExt(id); }; t.onkeydown=ev=>{ if(ev.key==='Enter'||ev.key===' '){ ev.preventDefault(); ev.stopPropagation(); t.click(); } }; tabs.appendChild(t); }
  x.append(tabs,body);
  if(!p.folder){ body.textContent='I don’t know which folder this project is in.'; return; }
  if(ROWX.tab==='act') rowActivity(body,p); else if(ROWX.tab==='chg') rowChanges(body,p); else presetForm(body,p.folder,p.name); }
const KIND_LAB={start:'opened',end:'ended',turn:'finished a turn',sent:'message',perm:'answered',commit:'commit',limit:'usage limit',near:'near the limit',fail:'error'};
function tlList(items, n){ const ul=document.createElement('ul'); ul.className='tl';
  items.slice().reverse().slice(0,n).forEach(e=>{ const li=document.createElement('li'); li.className='k-'+e.kind; const d=new Date(e.t*1000), today=d.toDateString()===new Date().toDateString();
    const t=document.createElement('span'); t.className='tlt'; t.textContent=today?hm(d):d.toLocaleDateString([], {weekday:'short'}); t.title=d.toLocaleString();
    const k=document.createElement('i'); k.className='tlk'; k.title=KIND_LAB[e.kind]||e.kind; const l=document.createElement('span'); l.className='tll'; l.textContent=e.kind==='commit'?'Commit '+e.line:e.line;
    li.append(t,k,l); ul.appendChild(li); }); return ul; }
async function rowActivity(body,p){ body.innerHTML='<div class="pxnote">Reading…</div>'; let d; try{ d=await termApi('/term/timeline?hours=24&folder='+encodeURIComponent(p.folder)); }catch(_){ d=null; }
  if(!body.isConnected) return; body.textContent='';
  if(!d||!d.ok){ body.innerHTML='<div class="pxnote">I couldn’t read its activity just now.</div>'; return; }
  const items=d.items||[], n=ROWX.more[p.folder]?40:10;
  if(!items.length) termP(body,'pxnote','Nothing in the last day.'); else body.appendChild(tlList(items,n));
  if(items.length>n){ const m=document.createElement('span'); m.className='tlmore'; m.textContent='Show '+Math.min(40,items.length)+' of '+items.length; m.tabIndex=0; m.setAttribute('role','button');
    m.onclick=ev=>{ ev.stopPropagation(); ROWX.more[p.folder]=1; rowActivity(body,p); }; body.appendChild(m); }
  accessNote(body,d,p,'Commits aren’t shown: I haven’t been allowed to read this folder.',()=>rowActivity(body,p)); }
// Not allowed to read there: the same choice as for a project look, made by his click and nothing else.
function accessNote(body,d,p,line,again){ if(d.off_limits){ termP(body,'pxnote','That folder is off limits to me.'); return true; }
  if(!d.need_access) return false; termP(body,'pxnote warn',line); const row=document.createElement('div'); row.className='pxrow';
  termBtn(row,'ALLOW READING',' yes',async()=>{ const r=await setAccess(d.need_access,true); if(r&&r.ok){ showToast('Luke may now read files in '+d.need_access+' (read-only).','good'); again(); } else showToast('That folder can’t be allowed: '+((r&&r.message)||'refused')+'.','crit'); },'Read-only, in '+d.need_access);
  body.appendChild(row); return true; }
const codeCls=c=>c==='??'||c==='A'?' n':c==='D'?' d':'';
async function rowChanges(body,p){ body.innerHTML='<div class="pxnote">Reading…</div>'; let d; try{ d=await termApi('/term/changes?folder='+encodeURIComponent(p.folder)); }catch(_){ d=null; }
  if(!body.isConnected) return; body.textContent='';
  if(!d){ termP(body,'pxnote','I couldn’t read its changes just now.'); return; }
  if(accessNote(body,d,p,'I haven’t been allowed to read this folder, so I can’t list its changes.',()=>rowChanges(body,p))) return;
  if(!d.ok){ termP(body,'pxnote',(d.message||'It could not be read')+'.'); return; }
  if(!d.git){ termP(body,'pxnote','Not a git repository, so there are no changes to list.'); return; }
  termP(body,'pxnote',(d.branch?'On '+d.branch+'. ':'')+(d.status_known?(d.total?d.total+(d.total===1?' file changed':' files changed')+', not committed.':'Nothing uncommitted.'):'Its uncommitted changes could not be read just now.'));
  if(d.files.length){ const ul=document.createElement('ul'); ul.className='cfl';
    d.files.slice(0,8).forEach(f=>{ const li=document.createElement('li'); li.tabIndex=0; li.setAttribute('role','button'); li.title='Show the diff of '+f.path;
      const c=document.createElement('span'); c.className='cfc'+codeCls(f.code); c.textContent=f.code; const t=document.createElement('span'); t.className='cfp'; t.textContent=f.path;
      li.append(c,t); li.onclick=ev=>{ ev.stopPropagation(); diffOpen(p.folder,p.name,{path:f.path}); }; ul.appendChild(li); }); body.appendChild(ul);
    if(d.files.length>8) termP(body,'pxnote','and '+(d.total-8)+' more.'); }
  else if(d.commits.length) termP(body,'pxnote','Last commit '+d.commits[0].when+': '+d.commits[0].subject);
  const row=document.createElement('div'); row.className='pxrow'; termBtn(row,'OPEN DIFFS','',()=>diffOpen(p.folder,p.name,{}),'Read-only, in the session pane'); body.appendChild(row); }

// ---------- the diff viewer (a pseudo-tab in the session pane) ----------
function diffEl(){ let el=$('termDiff'); if(el) return el; el=document.createElement('div'); el.id='termDiff'; el.className='tdiff'; el.setAttribute('role','region'); el.setAttribute('aria-label','Changed files, read-only');
  el.innerHTML='<div class="tdl" id="tdList"></div><div class="tdr"><div class="tdh"><span class="tdt" id="tdTitle"></span><span class="tdro">Read-only</span><button type="button" class="tbtn" id="tdRefresh" title="Read again">Refresh</button><button type="button" class="tbtn" id="tdClose" title="Close the changes view" aria-label="Close the changes view">✕</button></div><div class="tdb" id="tdBody"></div></div>';
  $('termBody').appendChild(el); $('tdRefresh').onclick=()=>diffOpen(DIFF.folder,DIFF.name,{path:DIFF.sel&&DIFF.sel.path, commit:DIFF.sel&&DIFF.sel.commit}); $('tdClose').onclick=()=>diffClose();
  el.addEventListener('keydown',e=>{ if(e.key==='Escape'){ e.preventDefault(); e.stopPropagation(); diffClose(); } });
  a11yPass(el); return el; }
const diffKey=()=>DIFF.open?(DIFF.show?'D1':'D0')+DIFF.name:'';
async function diffOpen(folder, name, opt){ opt=opt||{}; if(!folder) return false;
  Object.assign(DIFF,{open:true, show:true, folder, name:name||baseName(folder), busy:true}); diffEl(); diffShow(true);
  $('tdTitle').textContent='Reading '+DIFF.name+'…'; $('tdList').textContent=''; $('tdBody').textContent='';
  let d; try{ d=await termApi('/term/changes?folder='+encodeURIComponent(folder)); }catch(_){ d=null; } DIFF.busy=false; DIFF.at=Date.now();
  const body=$('tdBody'), list=$('tdList');
  if(!d){ $('tdTitle').textContent=DIFF.name; body.innerHTML='<div class="tdnote">I couldn’t read its changes just now.</div>'; return false; }
  if(d.need_access||d.off_limits||!d.ok||!d.git){ $('tdTitle').textContent=DIFF.name; body.textContent='';
    if(!accessNote(body,d,{folder,name},'I haven’t been allowed to read '+DIFF.name+'’s folder, so I can’t show its changes.',()=>diffOpen(folder,name,opt))){
      termP(body,'tdnote',!d.ok?(d.message||'It could not be read')+'.':'Not a git repository, so there are no changes to show.'); }
    [...body.children].forEach(c=>{ if(c.classList.contains('pxnote')) c.classList.add('tdnote'); }); return false; }
  DIFF.files=d.files||[]; DIFF.commits=d.commits||[]; list.textContent='';
  const g=t=>{ const h=document.createElement('div'); h.className='dg'; h.textContent=t; list.appendChild(h); };
  g(d.total?'Uncommitted · '+d.total:'Uncommitted · none');
  if(DIFF.files.length>1){ const a=document.createElement('div'); a.className='dfile'; a.dataset.k='all'; a.innerHTML='<span class="cfc">∗</span><span class="dfp" style="direction:ltr">All uncommitted changes</span>'; a.onclick=()=>diffLoad({}); list.appendChild(a); }
  DIFF.files.forEach(f=>{ const a=document.createElement('div'); a.className='dfile'; a.dataset.k='f:'+f.path; a.title=f.path+' — '+f.label;
    const c=document.createElement('span'); c.className='cfc'+codeCls(f.code); c.textContent=f.code; const t=document.createElement('span'); t.className='dfp'; t.textContent='‎'+f.path;
    a.append(c,t); a.onclick=()=>diffLoad({path:f.path}); list.appendChild(a); });
  if(DIFF.commits.length){ g('Commits'); DIFF.commits.forEach(c=>{ const a=document.createElement('div'); a.className='dcommit'; a.dataset.k='c:'+c.sha; a.title=c.subject;
    const s=document.createElement('span'); s.className='dcs'; s.textContent=c.subject; const m=document.createElement('span'); m.className='dcm'; m.textContent=c.short+' · '+c.when;
    a.append(s,m); a.onclick=()=>diffLoad({commit:c.sha, title:c.subject}); list.appendChild(a); }); }
  list.querySelectorAll('.dfile,.dcommit').forEach(a=>{ a.tabIndex=0; a.setAttribute('role','button'); a.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); a.click(); } }; });
  const want=opt.commit?{commit:opt.commit}:opt.path?{path:opt.path}:DIFF.files.length?(DIFF.files.length>1?{}:{path:DIFF.files[0].path}):DIFF.commits.length?{commit:DIFF.commits[0].sha}:null;
  if(want) diffLoad(want); else { $('tdTitle').textContent=DIFF.name+' · nothing changed'; body.innerHTML='<div class="tdnote">Nothing uncommitted, and no commits yet.</div>'; }
  return true; }
async function diffLoad(sel){ DIFF.sel=sel; const k=sel.commit?'c:'+sel.commit:sel.path?'f:'+sel.path:'all';
  $('tdList').querySelectorAll('[data-k]').forEach(a=>a.classList.toggle('on',a.dataset.k===k));
  $('tdTitle').textContent=DIFF.name+' · reading…'; const body=$('tdBody'); body.textContent='';
  let d; try{ d=await termApi('/term/diff?folder='+encodeURIComponent(DIFF.folder)+(sel.path?'&path='+encodeURIComponent(sel.path):'')+(sel.commit?'&commit='+encodeURIComponent(sel.commit):'')); }catch(_){ d=null; }
  if(DIFF.sel!==sel) return;
  if(!d||!d.ok){ $('tdTitle').textContent=DIFF.name; body.innerHTML='<div class="tdnote">'+esc((d&&d.message)||'It could not be read just now')+'.</div>'; return; }
  $('tdTitle').textContent=DIFF.name+' · '+(d.title||'changes'); $('tdTitle').title=$('tdTitle').textContent;
  diffRender(body, d.text||'');
  if(d.dropped) termP(body,'tdnote',d.dropped===1?'One file that looks like it holds a key or password is not shown.':d.dropped+' files that look like they hold keys or passwords are not shown.');
  if(d.truncated) termP(body,'tdnote','That’s as much as I show at once: the rest is cut off.'); }
function diffRender(body, text){ body.textContent=''; if(!text.trim()){ body.innerHTML='<div class="tdnote">No differences.</div>'; return; }
  const frag=document.createDocumentFragment(); let o=0, n=0, count=0;
  for(const ln of text.split('\n')){ if(++count>12000) break; if(ln==='') continue; let cls='', a='', b='';
    if(ln.startsWith('diff --git ')){ cls='file'; const m=ln.match(/^diff --git a\/(.*) b\/(.*)$/); line(frag,'file','','',m?m[2]:ln); continue; }
    if(/^(index |--- |\+\+\+ |new file|deleted file|similarity|old mode|new mode|Binary files|\(not shown)/.test(ln)){ if(/^(--- |\+\+\+ |index )/.test(ln)) continue; line(frag,'meta','','',ln); continue; }
    const h=ln.match(/^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@(.*)$/); if(h){ o=+h[1]; n=+h[2]; line(frag,'hunk','','',ln); continue; }
    if(ln.startsWith('+')){ cls='add'; b=n++; } else if(ln.startsWith('-')){ cls='del'; a=o++; } else if(ln.startsWith('\\')){ cls='meta'; } else { a=o++; b=n++; }
    line(frag,cls,a,b,ln); }
  body.appendChild(frag); body.scrollTop=0; }
function line(frag,cls,a,b,t){ const d=document.createElement('div'); d.className='dl'+(cls?' '+cls:''); const i1=document.createElement('i'), i2=document.createElement('i'), s=document.createElement('span');
  i1.textContent=a===''?'':String(a); i2.textContent=b===''?'':String(b); s.textContent=t; d.append(i1,i2,s); frag.appendChild(d); }
function diffShow(on, quiet){ DIFF.show=!!on&&DIFF.open; const el=$('termDiff'); if(el) el.classList.toggle('on',DIFF.show);
  if(DIFF.show){ $('app').classList.add('withterm'); if(TERM.fold) termFold(false); }
  $('termTabs')._k=''; termTabs(); if(!quiet&&!DIFF.show){ const t=TERM.tabs.get(TERM.active); if(t) setTimeout(()=>termFit(t),40); } }
function diffClose(){ DIFF.open=false; DIFF.show=false; const el=$('termDiff'); if(el) el.classList.remove('on');
  $('app').classList.toggle('withterm', TERM.tabs.size>0); $('termTabs')._k=''; termTabs(); const t=TERM.tabs.get(TERM.active); if(t) setTimeout(()=>termFit(t),40); }
function diffTab(host){ if(!DIFF.open) return; const b=document.createElement('div'); b.className='ttab dtab'+(DIFF.show?' on':''); b.setAttribute('role','tab'); b.tabIndex=0; b.setAttribute('aria-selected',DIFF.show?'true':'false');
  b.title=`Changed files in ${DIFF.name} — read-only\n${DIFF.folder}`; const i=document.createElement('i'); i.className='tmk'; const n=document.createElement('span'); n.className='tnm'; n.textContent='Changes · '+DIFF.name;
  const x=document.createElement('span'); x.className='tx'; x.textContent='✕'; x.title='Close the changes view'; x.onclick=e=>{ e.stopPropagation(); diffClose(); };
  b.append(i,n,x); b.onclick=()=>diffShow(true); b.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); diffShow(true); } }; host.appendChild(b); }

// ---------- usage: only what Claude Code itself says ----------
function usageWarned(){ if(USAGE.warned===null){ try{ USAGE.warned=new Set(JSON.parse(localStorage.getItem('luke.usageWarned')||'[]')); }catch(_){ USAGE.warned=new Set(); } } return USAGE.warned; }
function usageCheck(){ const w=usageWarned(), add=(k,name,line,kind)=>{ if(w.has(k)||USAGE.queue.some(q=>q.k===k)) return; USAGE.queue.push({k,name,line,kind,t:Date.now()}); };
  // the limit is the account's, not a session's: the same words from two sessions are one warning (2026-12-18)
  for(const r of TERM.rows) if(r.alive&&r.usage&&r.usage.line) add('u:'+r.usage.kind+':'+squash(r.usage.line).slice(0,80), r.name, r.usage.line, r.usage.kind);
  // a project already stopped at the limit when the board is first read is in his greeting and on its row: not said again
  const first=!USAGE.boardSeen&&!!board; if(first) USAGE.boardSeen=true;
  for(const p of ((board&&board.projects)||[])) if(p.stopped_by==='rate_limit'){ const k='b:'+normPath(p.folder||p.name)+':'+(p.turn||''); if(first) w.add(k); else add(k, p.name, '', 'hit'); }
  usageSay(); usageStrip(); }
function usageSay(){ if(!USAGE.queue.length) return; if(busy||speaking||ttsBusy||greeting||hold.on||compose||asleepPage||standby||tune.on||Date.now()-pageT0<15000){ clearTimeout(USAGE.tm); USAGE.tm=setTimeout(usageSay,3000); return; }
  const w=usageWarned(); const q=USAGE.queue.splice(0); const fresh=q.filter(x=>!w.has(x.k)); q.forEach(x=>w.add(x.k));
  try{ localStorage.setItem('luke.usageWarned',JSON.stringify([...w].slice(-200))); }catch(_){}
  if(!fresh.length) return;
  // Once for the account: a kind already said in the last three hours is not said again for another session or a new
  // percentage. No session is named: it is one Claude account. The words are on the usage card (38-cards.js).
  let at={}; try{ at=JSON.parse(localStorage.getItem('luke.usageSaidAt')||'{}')||{}; }catch(_){ at={}; }
  const recent=k=>Date.now()-(+at[k]||0)<3*3600000;
  const hit=fresh.some(x=>x.kind==='hit')&&!recent('hit'), near=!hit&&fresh.some(x=>x.kind!=='hit')&&!recent('near')&&!recent('hit');
  if(!hit&&!near){ try{ cardsRender(); }catch(_){} return; }
  at[hit?'hit':'near']=Date.now(); try{ localStorage.setItem('luke.usageSaidAt',JSON.stringify(at)); }catch(_){}
  const said=hit?'Your Claude account has hit its usage limit.':'Your Claude account is near its usage limit.';
  noticeSay(said); logFact(said+((fresh.find(x=>x.line)||{}).line?' Claude Code says: “'+fresh.find(x=>x.line).line+'”':'')); }
function usageStrip(){ let s=$('termUsage'); if(!s){ s=document.createElement('div'); s.id='termUsage'; s.className='tusage'; s.hidden=true; s.setAttribute('role','status'); $('termSince').before(s); }
  const r=termRow(TERM.active); const u=r&&r.alive&&r.usage; if(!u){ s.hidden=true; return; }
  const k=r.id+u.kind+u.line; if(s._k===k&&!s.hidden) return; s._k=k; s.textContent='';
  const l=document.createElement('span'); l.className='tul'; l.textContent=u.kind==='hit'?'Usage limit':'Near the limit'; const t=document.createElement('span'); t.className='tut'; t.textContent='Claude Code says: '+u.line; t.title=u.line;
  s.append(l,t); s.hidden=false; }

// ---------- pop out: remembered across reloads, docked back cleanly ----------
function popList(){ if(POPS.list===null){ try{ POPS.list=JSON.parse(localStorage.getItem('luke.termPopped')||'[]')||[]; }catch(_){ POPS.list=[]; } } return POPS.list; }
function popSave(){ try{ localStorage.setItem('luke.termPopped',JSON.stringify(POPS.list.slice(-20))); }catch(_){} }
function popGeo(tab){ try{ const g=JSON.parse(localStorage.getItem('luke.popGeo')||'{}')||{}; return (g.byId||{})[tab.id]||(g.byFolder||{})[normPath(tab.folder)]||null; }catch(_){ return null; } }
function popInit(){ try{ POPS.bc=new BroadcastChannel('luke-term-pop'); }catch(_){ POPS.bc=null; } if(!POPS.bc) return;
  POPS.bc.onmessage=e=>{ const m=e.data||{}; const id=String(m.id||''); if(!/^[0-9a-f]{12}$/.test(id)) return;
    if(m.t==='here'){ POPS.seen[id]=Date.now(); const tab=TERM.tabs.get(id); if(tab&&!tab.popped){ termPopMark(tab,{remote:true}); } }
    else if(m.t==='gone'||m.t==='dock-me'){ delete POPS.seen[id]; const tab=TERM.tabs.get(id); if(tab&&tab.popped) termUnpop(tab); } };
  POPS.bc.postMessage({t:'who'}); }
// a tab that was popped out before a reload: its window says it is still there, or it comes back here
function popRestore(tab){ if(!popList().includes(tab.id)||tab.popped) return; termPopMark(tab,{remote:true, waiting:true});
  setTimeout(()=>{ if(tab.popped&&tab.popped.waiting&&!(POPS.seen[tab.id]&&Date.now()-POPS.seen[tab.id]<6000)) termUnpop(tab); },4000); }
function termPopMark(tab, how){ tab.popped=how; tab.view.classList.add('popped'); termDisconnect(tab);
  if(!popList().includes(tab.id)){ POPS.list.push(tab.id); popSave(); }
  let o=tab.view.querySelector('.tpop'); if(!o){ o=document.createElement('div'); o.className='tpop'; tab.view.appendChild(o); }
  o.textContent=''; termP(o,'tq',`${tab.name} is in its own window.`); const g=popGeo(tab); if(g) termP(o,'tpg',`at ${g.x}, ${g.y} · ${g.w} × ${g.h}`);
  const row=termRowEl(o); termBtn(row,'BRING IT BACK','',()=>termDock(tab),'Dock it back into this pane');
  clearInterval(tab.popWatch); tab.popWatch=setInterval(()=>{ const p=tab.popped; if(!p){ clearInterval(tab.popWatch); return; }
    if(p.win){ if(p.win.closed) termUnpop(tab); return; }
    const seen=POPS.seen[tab.id]||0; if(p.waiting&&seen) p.waiting=false; if(!p.waiting&&Date.now()-seen>7000) termUnpop(tab); },1500);
  termTabs(); }
function termPop(id){ const tab=TERM.tabs.get(id||TERM.active); if(!tab) return false; const r=termRow(tab.id); if(!r||!r.alive){ showToast('Only a running session can have its own window.','warn'); return false; }
  if(tab.popped){ try{ tab.popped.win&&tab.popped.win.focus(); }catch(_){} if(POPS.bc) POPS.bc.postMessage({t:'raise', id:tab.id}); return true; }
  const g=popGeo(tab), f=g?`popup=yes,left=${g.x},top=${g.y},width=${g.w},height=${g.h}`:'popup=yes,width=1100,height=760';
  const w=window.open('/term.html?id='+encodeURIComponent(tab.id), 'luke-term-'+tab.id, f);
  if(!w){ showToast('The window was blocked. POP OUT opens it.','warn'); return false; }
  termPopMark(tab,{win:w}); POPS.seen[tab.id]=Date.now(); logFact(`${tab.name}: popped out into its own window.`); return true; }
function termDock(tab){ if(!tab) return false; if(POPS.bc) POPS.bc.postMessage({t:'dock', id:tab.id}); try{ tab.popped&&tab.popped.win&&tab.popped.win.close(); }catch(_){} termUnpop(tab); return true; }
function termUnpop(tab){ clearInterval(tab.popWatch); tab.popped=null; tab.view.classList.remove('popped'); const o=tab.view.querySelector('.tpop'); if(o) o.remove();
  POPS.list=popList().filter(x=>x!==tab.id); popSave(); termTabs();
  if(TERM.active===tab.id){ termConnect(tab); setTimeout(()=>termFit(tab),80); } }

// ---------- the command palette ----------
const PAL={open:false, sel:0, items:[], shown:[], confirm:'', form:null, prev:null};
function palEl(){ let el=$('pal'); if(el) return el; el=document.createElement('div'); el.id='pal'; el.className='pal'; el.setAttribute('role','dialog'); el.setAttribute('aria-modal','true'); el.setAttribute('aria-label','Everything Luke can do');
  el.innerHTML='<div class="palbox"><div class="palin"><b aria-hidden="true"><svg class="i" viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg></b><span class="palwrap"><span class="palghost" id="palGhost" aria-hidden="true"></span><input id="palIn" type="text" autocomplete="off" spellcheck="false" placeholder="A project, a session, or something for Luke to do" role="combobox" aria-expanded="true" aria-controls="palList" aria-autocomplete="both" aria-label="Search everything Luke can do"></span><kbd>Esc</kbd></div><div class="pallist" id="palList" role="listbox" aria-label="Commands"></div><div class="palfoot"><span><kbd>↑</kbd> <kbd>↓</kbd> move</span><span><kbd>Tab</kbd> complete</span><span><kbd>Enter</kbd> do it</span><span style="margin-left:auto" id="palCount"></span></div></div>';
  document.body.appendChild(el);
  el.addEventListener('mousedown',e=>{ if(e.target===el){ e.preventDefault(); palClose(); } });
  const inp=$('palIn'); inp.addEventListener('input',()=>{ PAL.confirm=''; PAL.sel=0; palRender(); });
  inp.addEventListener('keydown',palKey); el.addEventListener('keydown',e=>{ if(e.key==='Escape'){ e.preventDefault(); e.stopPropagation(); PAL.form?palList():palClose(); } else e.stopPropagation(); });
  return el; }
function palKey(e){ const n=PAL.shown.length;
  if(e.key==='ArrowDown'){ e.preventDefault(); if(n){ PAL.sel=(PAL.sel+1)%n; PAL.confirm=''; palMark(); } }
  else if(e.key==='ArrowUp'){ e.preventDefault(); if(n){ PAL.sel=(PAL.sel-1+n)%n; PAL.confirm=''; palMark(); } }
  else if(e.key==='PageDown'||e.key==='PageUp'){ e.preventDefault(); if(n){ PAL.sel=Math.max(0,Math.min(n-1,PAL.sel+(e.key==='PageDown'?8:-8))); palMark(); } }
  else if(e.key==='Enter'){ e.preventDefault(); const it=PAL.shown[PAL.sel]; if(it) palRun(it); }
  else if((e.key==='Tab'&&!e.shiftKey)||(e.key==='ArrowRight'&&e.target.selectionStart===e.target.value.length)){ if(PAL.ghost){ e.preventDefault(); e.target.value=PAL.ghost; PAL.ghost=''; PAL.sel=0; palRender(); } else if(e.key==='Tab') e.preventDefault(); }
  else if(e.key==='Escape'){ e.preventDefault(); e.stopPropagation(); palClose(); }
  e.stopPropagation(); }
function palOpen(q){ if(standby) return; const el=palEl(); PAL.prev=document.activeElement; PAL.open=true; PAL.sel=0; PAL.confirm=''; PAL.form=null; PAL.fresh=true; el.classList.add('open');
  if(!PRESETS.loaded) presetsLoad().then(()=>{ if(PAL.open&&!PAL.form) palRender(); });
  const inp=$('palIn'); inp.parentNode.hidden=false; inp.value=q||''; palRender(); setTimeout(()=>inp.focus(),0); }
function palClose(){ const el=$('pal'); if(!el||!PAL.open) return; PAL.open=false; PAL.form=null; el.classList.remove('open');
  const p=PAL.prev; PAL.prev=null; try{ if(p&&p.isConnected&&p!==document.body) p.focus(); }catch(_){} }
function palList(){ PAL.form=null; const inp=$('palIn'); inp.parentNode.hidden=false; $('palList').classList.remove('palform'); palRender(); inp.focus(); }
// Every project he could mean: the open tabs, the board, linked sessions and the projects with conversations.
function palProjects(){ const seen=new Map(), add=(name,folder,extra)=>{ if(!name&&!folder) return; name=name||baseName(folder); const k=folder?normPath(folder):'n:'+squash(name);
    const cur=seen.get(k)||{name, folder:folder||'', sid:'', row:null, tab:null, order:seen.size}; Object.assign(cur, Object.fromEntries(Object.entries(extra||{}).filter(([,v])=>v))); if(!cur.folder&&folder) cur.folder=folder; seen.set(k,cur); };
  for(const r of TERM.rows) add(r.name, r.folder, {tab:r.alive?r:null});
  for(const p of ((board&&board.projects)||[])) add(p.name, p.folder, {row:p, sid:p.sid||''});
  for(const c of (channels||[])) add(c.name, c.cwd, {});
  (projects||[]).slice(0,30).forEach((p,i)=>add(p.name, p.cwd, i<5?{near:true}:{}));
  return [...seen.values()].filter(p=>p.folder); }
function palCommands(){ const out=[], P=palProjects();
  const push=(g,label,run,o)=>out.push(Object.assign({g,label,run,hint:'',key:g+'|'+label},o||{}));
  for(const p of P){ const t=p.tab, tab=t&&TERM.tabs.get(t.id), pre=presetWords(presetOf(p.folder)), m=t?termMark(t):'';
    if(t) push('SESSIONS',`Go to ${p.name}`,()=>{ termFold(false); diffShow(false,true); termActivate(t.id,{focus:true}); },{hint:TERM_MARK_LAB[m]||'', hot:m==='need', top:2});
    else push('PROJECTS',`Open ${p.name}`,()=>termOpen({name:p.name, folder:p.folder, sid:p.sid},{focus:true}),{hint:'its latest conversation, or a new one', top:p.row?1:0, deep:!p.row&&!p.near});
    push('PROJECTS',`New session in ${p.name}`,()=>termOpen({name:p.name, folder:p.folder, fresh:true},{focus:true}),{hint:pre?'preset: '+pre:'', deep:true});
    if(p.sid&&t) push('PROJECTS',`Reopen ${p.name}’s last conversation`,()=>termOpen({name:p.name, folder:p.folder, sid:p.sid},{focus:true}),{hint:p.sid.slice(0,8), deep:true});
    push('PROJECTS',`Focus on ${p.name}`,()=>setFocus(p.name,p.folder),{hint:focusP&&sameFolder(focusP.folder,p.folder)?'in focus now':'', cur:!!(focusP&&sameFolder(focusP.folder,p.folder)), deep:true});
    push('PROJECTS',`${p.name}: what happened today`,()=>palActivity(p),{deep:true});
    push('PROJECTS',`${p.name}: changed files`,()=>diffOpen(p.folder,p.name,{}),{hint:'read-only', deep:true});
    push('PROJECTS',`${p.name}: session preset`,()=>palPreset(p),{hint:pre||'none yet', keep:true, deep:true});
    if(tab&&!tab.popped) push('SESSIONS',`Pop out ${p.name}`,()=>termPop(t.id),{hint:'its own window', deep:true});
    if(tab&&tab.popped) push('SESSIONS',`Bring ${p.name} back`,()=>termDock(tab),{hint:'into this pane', top:1});
    if(t) push('SESSIONS',`End ${p.name}’s session`,()=>termAskClose(t.id),{hint:'asks first', deep:true});
    if(t&&termLive(termRow(t.id))) push('SESSIONS',`Take ${p.name} with me`,()=>hoTake(termRow(t.id)),{hint:hoPaired()?'to your phone':'pair a phone first', deep:true}); }
  if(DIFF.open) push('SESSIONS','Close the changes view',diffClose,{top:1});
  const cl=CFG&&CFG.claude, cur=modeState&&modeState.mode;
  for(const m of ((CFG&&CFG.modes)||[])) push('LUKE',`${m.label} mode`,()=>setMode(m.key),{hint:cur===m.key?'on now':m.name||'', cur:cur===m.key});
  if(cl){ for(const k of cl.models) push('LUKE',`Claude model: ${CLAUDE_NAMES[k]||k}`,()=>{ S.claudeModel=k; saveSettings(); applySettingsUI(); fillAdvanced(); showToast('Claude model: '+(CLAUDE_NAMES[k]||k)+'.','good'); },{hint:S.claudeModel===k?'in use':'', cur:S.claudeModel===k, deep:true});
    for(const k of ['',...cl.efforts]) push('LUKE',`Claude reasoning: ${EFFORT_NAMES[k]||k}`,()=>{ S.claudeEffort=k; saveSettings(); applySettingsUI(); fillAdvanced(); showToast('Claude reasoning: '+(EFFORT_NAMES[k]||k)+'.','good'); },{hint:(S.claudeEffort||'')===k?'in use':'', cur:(S.claudeEffort||'')===k, deep:true}); }
  push('LUKE',S.voiceOn?'Spoken replies off':'Spoken replies on',()=>setVoiceOn(!S.voiceOn),{hint:S.voiceOn?'on now':'off now'});
  push('LUKE',S.micOn?'Hands-free mic off':'Hands-free mic on',()=>setMicOn(!S.micOn),{hint:S.micOn?'on now':'off now'});
  push('LUKE','Stop talking',()=>stop(),{deep:!(busy||speaking||ttsBusy)});
  if(asleepPage) push('LUKE','Wake him',()=>wakePage(),{top:3}); else push('LUKE','Go to sleep',()=>goToSleep(''));
  push('LUKE','Clear the conversation',()=>clearConversation(),{confirm:'Press Enter again to clear the conversation'});
  push('LUKE','Open settings',()=>{ closeAlerts(); openDrawer(true); });
  if($('tuneSet')&&$('tuneSet').style.display!=='none') push('LUKE','Tune to my voice',()=>{ openDrawer(false); $('tuneBtn').click(); },{hint:'two minutes · stays on this PC'});
  if(TERM.tabs.size) push('LUKE',TERM.fold?'Show the session pane':'Fold the session pane',()=>termFold(!TERM.fold),{deep:true});
  for(const it of out){ const p=P.find(x=>it.label.includes(x.name)); if(p){ it.pn=p.name; it.pf=p.folder; } }
  return out; }
function palScore(q, s){ s=s.toLowerCase(); let score=0;
  for(const tok of q.toLowerCase().split(/\s+/).filter(Boolean)){ const i=s.indexOf(tok);
    if(i>=0){ score+=10+tok.length*2+((i===0||/[^a-z0-9]/.test(s[i-1]))?8:0); continue; }
    let j=0, last=-1, gaps=0; for(const ch of tok){ const k=s.indexOf(ch,j); if(k<0) return -1; if(last>=0) gaps+=k-last-1; last=k; j=k+1; }
    if(gaps>tok.length*3) return -1; score+=Math.max(1, tok.length*2-gaps*.6); }
  return score; }
function palRender(){ if(!PAL.open||PAL.form) return; const q=$('palIn').value.trim(), list=$('palList'), was=typeof palSnap==='function'?palSnap():null;
  let items=palCommands();
  // Forgiving search: a project name a letter or two off, or run together ("heron yrd", "kestrelforge"), still finds it; only the six best matches are shown (Hick's law).
  if(q){ items=items.map(it=>{ let s=palScore(q, it.label+' '+(it.hint||''))+palScore(q,it.label); if(it.pn&&looseName(q,it.pn)) s=Math.max(s,0)+12+(it.top||0); return {it, s}; }).filter(x=>x.s>0).sort((a,b)=>b.s-a.s||(b.it.top||0)-(a.it.top||0)).slice(0,6).map(x=>x.it); }
  else { const order={RECENT:-1, SESSIONS:0, PROJECTS:1, LUKE:2}; items=palRecent(items).concat(items.filter(it=>!it.deep).sort((a,b)=>order[a.g]-order[b.g]||(b.top||0)-(a.top||0))); }
  palGhost(q);
  if(!q && PAL.fresh){ PAL.fresh=false; const f=typeof focusP!=='undefined'&&focusP; const k=f?items.findIndex(it=>it.g!=='RECENT'&&it.pf&&sameFolder(it.pf,f.folder)):-1; if(k>=0) PAL.sel=k; }   // smart default: the project in focus
  PAL.shown=items; if(PAL.sel>=items.length) PAL.sel=0; list.textContent=''; let g='';
  if(!items.length){ const e=document.createElement('div'); e.className='palempty'; e.textContent='Nothing matches that.'; list.appendChild(e); }
  items.forEach((it,i)=>{ if(!q&&it.g!==g){ g=it.g; const h=document.createElement('div'); h.className='palg'; h.textContent=PAL_GROUPS[g]||g; h.setAttribute('role','presentation'); list.appendChild(h); }
    const d=document.createElement('div'); d.className='palit'+(it.hot?' hot':'')+(it.cur?' cur':''); d.id='palo'+i; d.setAttribute('role','option'); d.dataset.i=i;
    const l=document.createElement('span'); l.className='pall'; l.textContent=PAL.confirm===it.key?it.confirm:it.label; const h=document.createElement('span'); h.className='palh'; h.textContent=it.hint||'';
    d.append(l,h); d.onmousemove=()=>{ if(PAL.sel!==i){ PAL.sel=i; palMark(true); } }; d.onclick=()=>{ PAL.sel=i; palRun(it); }; list.appendChild(d); });
  $('palCount').textContent=items.length?items.length+(items.length===1?' thing':' things'):''; palMark(); try{ palFlip(was); }catch(e){} }
function palMark(noScroll){ const list=$('palList'); list.querySelectorAll('.palit').forEach(d=>{ const on=+d.dataset.i===PAL.sel; d.classList.toggle('on',on); d.setAttribute('aria-selected',on?'true':'false'); if(on&&!noScroll) d.scrollIntoView({block:'nearest'}); });
  $('palIn').setAttribute('aria-activedescendant','palo'+PAL.sel); }
function palRun(it){ if(it.confirm&&PAL.confirm!==it.key){ PAL.confirm=it.key; palRender(); return; }
  if(it.pn) recentAdd(it.pn, it.pf);
  if(!it.keep) palClose(); PAL.confirm=''; try{ const r=it.run(); if(r&&r.catch) r.catch(e=>console.warn('LUKE palette:',e)); }catch(e){ console.warn('LUKE palette:',e); } }
function palPreset(p){ PAL.form=p; const list=$('palList'); list.textContent=''; $('palIn').parentNode.hidden=true;
  const h=document.createElement('div'); h.className='palg'; h.textContent='Session preset · '+p.name; list.appendChild(h);
  const box=document.createElement('div'); box.className='palform'; list.appendChild(box);
  presetForm(box,p.folder,p.name,()=>setTimeout(()=>{ if(PAL.form===p) palList(); },900));
  $('palCount').textContent='Esc goes back'; setTimeout(()=>{ const s=box.querySelector('select'); if(s) s.focus(); },0); }
async function palActivity(p){ let d; try{ d=await termApi('/term/timeline?today=1&folder='+encodeURIComponent(p.folder)); }catch(_){ d=null; }
  const row=(board&&board.projects||[]).find(r=>sameFolder(r.folder,p.folder));
  if(row){ boardOpen=row.id; ROWX.tab='act'; boardRows.forEach((el,k)=>el.classList.toggle('open',k===boardOpen)); rowExt(row.id); const el=boardRows.get(row.id); if(el) el.scrollIntoView({block:'nearest'}); }
  localReply('', d&&d.ok?d.said:`I couldn’t read what happened in ${p.name}.`, true); }

// ---------- what he hears: "what happened today in X", "pop X out", "bring X back" ----------
const TODAY_RE=/^(?:so\s+|and\s+|ok(?:ay)?[\s,]+)?(?:what(?:’|')?s|what has|what)\s+(?:been\s+)?(?:happen(?:ed|ing)|going on|gone on)\s+(?:today\s+|so far today\s+)?(?:in|with|on|at|over in)\s+(?:the\s+)?(.+?)(?:\s+today|\s+so far(?: today)?)?[\s.!?]*$/i;
const TODAY2_RE=/^(?:so\s+|and\s+)?what (?:did|has) (?:the\s+)?(.+?) (?:do|done|been up to)(?: today| so far(?: today)?)?[\s.!?]*$/i;
const POP_RE=/^(?:please\s+)?pop\s+(?:out\s+)?(?:the\s+)?(.+?)(?:[’']s)?(?:\s+(?:session|tab|terminal))?(?:\s+out)?(?:\s+(?:into|in|onto|to)\s+(?:its own|a separate|another|the other|my other)\s+(?:window|screen|monitor))?[\s.!?]*$/i;
const DOCK_RE=/^(?:please\s+)?(?:dock|bring back|put back)\s+(?:the\s+)?(.+?)(?:[’']s)?(?:\s+(?:session|tab|terminal|window))?(?:\s+(?:here|in here))?[\s.!?]*$/i;
const DOCK2_RE=/^(?:please\s+)?(?:bring|put)\s+(?:the\s+)?(.+?)(?:[’']s)?(?:\s+(?:session|tab|terminal|window))?\s+back(?:\s+(?:in|here|in here))?[\s.!?]*$/i;
function itemsProject(words){ const n=namedProject(words); if(!n||n.many||squash(words).length>squash(n.name).length+3) return null; return Object.assign({}, n, {folder:n.folder||folderOfName(n.name)}); }
function itemsTab(words){ const w=String(words||''); const hits=TERM.rows.filter(r=>r.alive&&mentions(w,r.name)); return hits.length===1?TERM.tabs.get(hits[0].id):null; }
async function itemsVoice(text, tidy){ let m;
  if((m=text.match(TODAY_RE)||text.match(TODAY2_RE))){ const n=itemsProject(m[1]); if(!n) return false; tidy();
    if(!n.folder){ localReply(text,`I don’t know which folder ${n.name} is in.`); return true; }
    let d; try{ d=await termApi('/term/timeline?today=1&folder='+encodeURIComponent(n.folder)); }catch(_){ d=null; }
    localReply(text, d&&d.ok?d.said:`I couldn’t read what happened in ${n.name} just now.`); setFocus(n.name,n.folder); return true; }
  if(termOn()&&(m=text.match(POP_RE))){ const tab=itemsTab(m[1]); if(!tab) return false; tidy();
    if(tab.popped){ localReply(text,`${tab.name} is already in its own window.`); return true; }
    localReply(text, termPop(tab.id)?`${tab.name} is in its own window.`:`I couldn’t open a window for ${tab.name} from here.`); return true; }
  if(termOn()&&(m=text.match(DOCK2_RE)||text.match(DOCK_RE))){ const tab=itemsTab(m[1]); if(!tab) return false; tidy();
    if(!tab.popped){ localReply(text,`${tab.name} is already here.`); return true; }
    termDock(tab); termActivate(tab.id,{quiet:true, noSince:true}); localReply(text,`${tab.name} is back here.`); return true; }
  return false; }

// ---------- keyboard: every control can be reached and pressed ----------
const A11Y_SEL='.tbtn,.iconbtn,.seg > div,.askbtn,.pbtn,.prev,.close,.advtoggle,.tunex,.tunedef,.scrollbtn,.more,.tunfold,.rtab,.tsx,.tgo,.ttab .tx,#adclear,.listrow b,.chip';
function a11yLabel(el){ const t=(el.getAttribute('title')||'').split('\n')[0]; const x=(el.textContent||'').replace(/\s+/g,' ').trim();
  if(el.id==='closeBtn'||el.id==='tuneX') return 'Close'; if(x==='✕') return t||'Close'; if(x==='⟩'||x==='⟨') return t||x; return x&&x.length>2?'':t||x; }
function a11yPass(root){ (root||document).querySelectorAll(A11Y_SEL).forEach(el=>{ if(/^(BUTTON|A|INPUT|SELECT|TEXTAREA)$/.test(el.tagName)){ if(el.id==='micBtn'){ const on=el.classList.contains('on'); if(el.getAttribute('aria-pressed')!==String(on)) el.setAttribute('aria-pressed',String(on)); } return; }
    if(!el.hasAttribute('role')) el.setAttribute('role','button'); if(!el.hasAttribute('tabindex')) el.tabIndex=0;
    // a name its own code gave it ("Remove D:\Projects") is kept; only a name this pass made follows the title/text
    const lab=a11yLabel(el), own=el.hasAttribute('aria-label')&&!el._a11yLab;
    if(lab&&!own&&el.getAttribute('aria-label')!==lab){ el.setAttribute('aria-label',lab); el._a11yLab=1; }
    if(el.parentNode&&el.parentNode.id==='modeSeg'){ const on=el.classList.contains('on'); if(el.getAttribute('aria-pressed')!==String(on)) el.setAttribute('aria-pressed',String(on)); }
    if(el.id==='voiceBtn'||el.id==='micBtn'){ const on=el.classList.contains('active')||el.classList.contains('on')||el.classList.contains('live'); if(el.getAttribute('aria-pressed')!==String(on)) el.setAttribute('aria-pressed',String(on)); } });
  (root||document).querySelectorAll('.toggle').forEach(el=>{ if(!el.hasAttribute('role')){ el.setAttribute('role','switch'); el.tabIndex=0; const s=el.parentNode&&el.parentNode.querySelector('span'); if(s) el.setAttribute('aria-label',s.textContent.trim()); }
    const on=el.classList.contains('on'); if(el.getAttribute('aria-checked')!==String(on)) el.setAttribute('aria-checked',String(on)); }); }
function a11yInit(){ a11yPass(document);
  // new controls (rows, cards, tabs) get the same, a moment after they appear; the on/off of the fixed ones follows their class
  let q=null; new MutationObserver(()=>{ if(q) return; q=setTimeout(()=>{ q=null; a11yPass(document); },300); }).observe(document.body,{subtree:true, childList:true});
  const st=new MutationObserver(()=>a11yPass(document)); document.querySelectorAll('.toggle,#modeSeg > div,#voiceBtn,#micBtn').forEach(el=>st.observe(el,{attributes:true, attributeFilter:['class']}));
  document.addEventListener('keydown',e=>{ if(e.defaultPrevented||(e.key!=='Enter'&&e.key!==' ')||e.ctrlKey||e.altKey||e.metaKey) return; const el=e.target;
    if(!el||!el.getAttribute) return; const role=el.getAttribute('role'); if(!/^(button|switch)$/.test(role||'')||/^(BUTTON|A|INPUT|SELECT|TEXTAREA)$/.test(el.tagName)) return;
    e.preventDefault(); el.click(); }); }

