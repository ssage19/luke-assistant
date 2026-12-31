// ================================================================================================================
// SESSIONS INSIDE LUKE (2026-12-15). Claude Code sessions run in his own window: a pane beside the conversation with
// one tab per session. The terminals belong to his session host (luke_host.py), so a server restart or a reload
// never ends one; a tab simply reconnects. The board row, the tab and the project in focus are one thing.
// A prompt on a session's screen (permission, trust, plan, question) becomes a card. A card is answered only by
// your click or by your spoken yes after he has read it back; he never presses anything on his own.
// ================================================================================================================
const TERM={key:'', seq:-1, rows:[], up:false, tabs:new Map(), active:'', fold:false, wide:0, look:{}, perm:null, copy:null,
  toasted:null, alertsFirst:true, count:0, since:null, sayNext:'', busy:false, restartSeen:0, iconHref:'', closing:null, opened:{}};
// The terminal keeps a terminal's colours, in a light and a dark set that follow the system (like a Mac terminal's
// Basic and Pro profiles); the background matches --term-bg around it.
const TERM_THEMES={
  light:{background:'#ffffff', foreground:'#1d1d1f', cursor:'#0062ce', cursorAccent:'#ffffff', selectionBackground:'rgba(0,122,255,.22)', selectionInactiveBackground:'rgba(0,122,255,.12)',
    black:'#1d1d1f', red:'#c4170c', green:'#1f7a35', yellow:'#8a5a00', blue:'#0062ce', magenta:'#8a2fb6', cyan:'#00718a', white:'#6e6e73',
    brightBlack:'#6e6e73', brightRed:'#d70015', brightGreen:'#248a3d', brightYellow:'#a15c00', brightBlue:'#0071ec', brightMagenta:'#a040c8', brightCyan:'#007f99', brightWhite:'#1d1d1f',
    scrollbarSliderBackground:'rgba(120,120,128,.28)', scrollbarSliderHoverBackground:'rgba(120,120,128,.45)', scrollbarSliderActiveBackground:'rgba(0,122,255,.45)'},
  dark:{background:'#141416', foreground:'#e5e5ea', cursor:'#3f9eff', cursorAccent:'#141416', selectionBackground:'rgba(10,132,255,.35)', selectionInactiveBackground:'rgba(10,132,255,.18)',
    black:'#1c1c1e', red:'#ff6961', green:'#30d158', yellow:'#ffd60a', blue:'#3f9eff', magenta:'#da8fff', cyan:'#64d2ff', white:'#d1d1d6',
    brightBlack:'#8e8e93', brightRed:'#ff8a80', brightGreen:'#5ee07f', brightYellow:'#ffe36e', brightBlue:'#70b5ff', brightMagenta:'#e5b0ff', brightCyan:'#8fe0ff', brightWhite:'#ffffff',
    scrollbarSliderBackground:'rgba(120,120,128,.36)', scrollbarSliderHoverBackground:'rgba(120,120,128,.55)', scrollbarSliderActiveBackground:'rgba(10,132,255,.5)'}};
const termTheme=()=>TERM_THEMES[isDark()?'dark':'light'];
const TERM_THEME=TERM_THEMES.dark;      // kept for anything that names it
const TERM_KIND={permission:'Permission', trust:'Trust this folder?', plan:'Plan', resume:'Resume', question:'Question'};
try{ TERM.look=JSON.parse(localStorage.getItem('luke.termLook')||'{}')||{}; }catch(_){ TERM.look={}; }
try{ TERM.fold=localStorage.getItem('luke.termFold')==='1'; TERM.wide=+localStorage.getItem('luke.termConvW')||0; }catch(_){}
const termOn=()=>!!(CFG&&CFG.sessionsHosted);
const termRow=id=>TERM.rows.find(r=>r.id===id)||null;
const termLive=r=>!!(r&&r.alive);
function termSaveLook(){ try{ localStorage.setItem('luke.termLook',JSON.stringify(TERM.look)); }catch(_){} }

// --- the key and the routes. A page on another site can read neither: the server sends no CORS headers.
async function termKeyLoad(){ try{ const d=await (await fetch('/term/key',{cache:'no-store'})).json(); TERM.key=d&&d.key||''; }catch(_){ TERM.key=''; } return TERM.key; }
async function termApi(path, body){
  for(let i=0;i<2;i++){ if(!TERM.key && !(await termKeyLoad())) throw new Error('no key');
    const o=body===undefined?{headers:{'X-Luke-Key':TERM.key}, cache:'no-store'}:{method:'POST', headers:{'Content-Type':'application/json','X-Luke-Key':TERM.key}, body:JSON.stringify(body)};
    const r=await fetch(path,o); if(r.status===403){ TERM.key=''; continue; } return await r.json(); }
  throw new Error('refused'); }

// --- /stats carries the host's sequence number: the list is read again only when it moved
function termSeen(t){ if(!termOn()||!t) return; if(t.seq!==TERM.seq || (t.live && !TERM.rows.length)) termRefresh(); }
async function termRefresh(){ if(TERM.busy) return; TERM.busy=true;
  try{ const d=await termApi('/term/state'); if(d&&Array.isArray(d.sessions)){ TERM.seq=d.seq; TERM.up=!!d.up; TERM.rows=d.sessions; termSync(d); } }
  catch(e){ console.warn('LUKE sessions:',e); }
  TERM.busy=false; }
function termSync(d){
  const app=$('app'), seen=new Set();
  for(const r of TERM.rows){ seen.add(r.id); if(!TERM.tabs.has(r.id)) termNewTab(r); }
  for(const [id,tab] of [...TERM.tabs]){ if(!seen.has(id)) termDropTab(id); }
  // a session he has just opened for you (a message, "open X") comes to the front; others wait in their tabs
  for(const r of TERM.rows){ if(TERM.opened[r.id]) continue; TERM.opened[r.id]=1;
    const mine=(typeof opening!=='undefined'&&opening&&!opening.done&&sameFolder(opening.folder,r.folder))||(TERM.want&&sameFolder(TERM.want.folder,r.folder));
    if(r.alive && (mine || !TERM.active || !termLive(termRow(TERM.active)))) termActivate(r.id, {quiet:true, focus:!!(TERM.want&&TERM.want.focus)}); }
  if(TERM.active && !TERM.tabs.has(TERM.active)) TERM.active='';
  if(!TERM.active && TERM.tabs.size) termActivate([...TERM.tabs.keys()].pop(), {quiet:true});
  app.classList.toggle('withterm', TERM.tabs.size>0||DIFF.open); app.classList.toggle('tfold', TERM.fold && (TERM.tabs.size>0||DIFF.open));
  termTabs(); termCards(); termFoot(); termAlerts(); try{ usageCheck(); }catch(e){} try{ cardsRender(); }catch(e){}      // the live cards above the composer (38-cards.js)
  // the host itself was restarted: say so once, and each session it had open is offered again by its id
  if(d&&d.restarted&&d.restarted.t&&d.restarted.t!==TERM.restartSeen){ TERM.restartSeen=d.restarted.t;
    const lost=TERM.rows.filter(r=>r.lost); if(lost.length){ const line=`My session host restarted, so ${lost.length===1?lost[0].name+'’s session':lost.length+' sessions'} ended. ${lost.length===1?'It':'Each'} can be reopened from its tab with its earlier conversation.`;
      noticeSay(line); addQuiet(line); } }       // a notice: said, and one quiet line in the conversation
  if(TERM.active) termConnect(TERM.tabs.get(TERM.active)); }

// --- tabs
function termNewTab(r){ const view=document.createElement('div'); view.className='tview'; view.dataset.id=r.id; $('termBody').appendChild(view);
  const tab={id:r.id, name:r.name, folder:r.folder, view, xt:null, fit:null, ws:null, retry:0, popped:null, connecting:false};
  TERM.tabs.set(r.id, tab); try{ popRestore(tab); }catch(_){} return tab; }
function termDropTab(id){ const t=TERM.tabs.get(id); if(!t) return; try{ t.ws&&t.ws.close(); }catch(_){} try{ t.xt&&t.xt.dispose(); }catch(_){} t.view.remove(); TERM.tabs.delete(id); if(TERM.active===id) TERM.active=''; }
function termMark(r){ if(!r) return 'end'; if(!r.alive) return r.lost||(r.exit&&r.exit.code)?'fail':'end'; if(r.state==='prompt') return 'need'; if(r.state==='working') return 'run'; return 'idle'; }
const TERM_MARK_LAB={need:'needs you', run:'working', idle:'waiting for you', end:'ended', fail:'failed'};
function termTabs(){ const host=$('termTabs'), rail=$('termRail'); const k=TERM.rows.map(r=>r.id+termMark(r)+r.name+(r.usage?r.usage.kind:'')).join('|')+diffKey()+'#'+TERM.active;
  if(host._k===k) return; host._k=k; host.textContent=''; rail.textContent='';
  for(const r of TERM.rows){ const m=termMark(r), b=document.createElement('div'); b.className='ttab'+(r.id===TERM.active&&!DIFF.show?' on':'')+' '+m+(r.alive&&r.usage?' limit':''); b.setAttribute('role','tab'); b.tabIndex=0;
    b.title=`${r.name} — ${TERM_MARK_LAB[m]}\n${r.folder}`; b.setAttribute('aria-selected', r.id===TERM.active&&!DIFF.show?'true':'false'); if(r.alive&&r.usage) b.title+='\nClaude Code says: '+r.usage.line; if(TERM.tabs.get(r.id)&&TERM.tabs.get(r.id).popped) b.title+='\nIn its own window';
    const i=document.createElement('i'); i.className='tmk'; const n=document.createElement('span'); n.className='tnm'; n.textContent=r.name;
    const x=document.createElement('span'); x.className='tx'; x.textContent='✕'; x.title=r.alive?'End this session (its conversation is kept)':'Close this tab'; x.setAttribute('aria-label',x.title);
    x.onclick=e=>{ e.stopPropagation(); termAskClose(r.id); };
    // a tab is its name and one status dot (2026-12-19); the state, and a usage limit, are in its accessible name and tooltip
    b.setAttribute('aria-label', `${r.name}, ${r.alive&&r.usage?(r.usage.kind==='hit'?'at its usage limit':'near its usage limit')+', ':''}${TERM_MARK_LAB[m]}`);
    b.append(i,n,x); b.onclick=()=>termActivate(r.id,{focus:true}); b.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); termActivate(r.id,{focus:true}); } };
    host.appendChild(b);
    const d=document.createElement('div'); d.className='rtab '+m+(r.id===TERM.active&&!DIFF.show?' on':''); d.title=b.title; d.textContent=r.name.slice(0,2).toUpperCase();
    d.onclick=()=>{ termFold(false); termActivate(r.id,{focus:true}); }; rail.appendChild(d); } diffTab(host); termTabSeen(); }
// The tab of what is on screen is in view in its bar: after every build, and when the bar gets another width.
function termTabSeen(){ const on=$('termTabs').querySelector('.on'); if(on) on.scrollIntoView({block:'nearest', inline:'nearest'}); }
new ResizeObserver(termTabSeen).observe($('termTabs'));
function termActivate(id, opt){ opt=opt||{}; const tab=TERM.tabs.get(id); if(!tab) return;
  if(DIFF.show&&(opt.focus||opt.voice)) diffShow(false,true);
  const prev=TERM.active; if(prev && prev!==id){ TERM.look[prev]=Date.now(); termSaveLook(); const pt=TERM.tabs.get(prev); if(pt) termDisconnect(pt); }
  TERM.active=id; TERM.tabs.forEach((t,k)=>t.view.classList.toggle('on',k===id));
  $('app').classList.add('withterm'); termTabs(); termCards(); termFoot(); try{ usageStrip(); }catch(e){}
  const r=termRow(id); if(r && !opt.quiet){ try{ recentAdd(r.name, r.folder); }catch(_){} }      // the palette's Recent group
  if(r && typeof setFocus==='function' && !opt.noFocusSync){ TERM.syncing=true; try{ setFocus(r.name, r.folder); }finally{ TERM.syncing=false; } }
  termEnsureXterm(tab); termConnect(tab);
  if(opt.focus && tab.xt && !TERM.fold) setTimeout(()=>{ try{ tab.xt.focus(); }catch(_){} },30);
  if(prev!==id && !opt.noSince) termSince(id, opt); }
function termFold(on){ TERM.fold=!!on; try{ localStorage.setItem('luke.termFold',TERM.fold?'1':'0'); }catch(_){}
  $('app').classList.toggle('tfold',TERM.fold); $('termFold').title=TERM.fold?'Show the session pane':'Collapse the session pane'; $('termFold').setAttribute('aria-label',$('termFold').title);
  if(!TERM.fold){ const t=TERM.tabs.get(TERM.active); if(t) setTimeout(()=>termFit(t),60); } }

// --- the terminal itself
function termEnsureXterm(tab){ if(tab.xt||typeof Terminal==='undefined') return;
  const xt=new Terminal({fontFamily:'ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace', fontSize:13, lineHeight:1.12, scrollback:4000, cursorBlink:false,
    allowProposedApi:false, theme:termTheme(), windowsPty:{backend:'conpty', buildNumber:26200}, smoothScrollDuration:0, macOptionIsMeta:true, drawBoldTextInBrightColors:false});
  const fit=new FitAddon.FitAddon(); xt.loadAddon(fit); xt.open(tab.view); tab.xt=xt; tab.fit=fit;
  xt.attachCustomKeyEventHandler(e=>{ if(e.type==='keydown' && e.ctrlKey && !e.shiftKey && (e.key==='c'||e.key==='C') && xt.hasSelection()){ navigator.clipboard.writeText(xt.getSelection()).catch(()=>{}); xt.clearSelection(); return false; } return true; });
  xt.onData(d=>{ if(tab.ws&&tab.ws.readyState===1) tab.ws.send(JSON.stringify({t:'i',d})); });
  xt.onResize(s=>{ if(tab.ws&&tab.ws.readyState===1) tab.ws.send(JSON.stringify({t:'r',c:s.cols,r:s.rows})); });
  termFit(tab); }
function termFit(tab){ if(!tab||!tab.fit||TERM.fold||!tab.view.classList.contains('on')) return; try{ tab.fit.fit(); }catch(_){} }
async function termConnect(tab){ if(!tab||tab.ws||tab.connecting||tab.popped) return; const r=termRow(tab.id); if(!r||!r.alive) return;
  termEnsureXterm(tab); if(!tab.xt) return; tab.connecting=true;
  if(!TERM.key) await termKeyLoad();
  let ws; try{ ws=new WebSocket(`ws://${location.host}/term/ws`); }catch(e){ tab.connecting=false; return; }
  tab.ws=ws; tab.connecting=false;
  ws.onopen=()=>{ const d=(tab.fit&&tab.fit.proposeDimensions())||{cols:tab.xt.cols, rows:tab.xt.rows}; ws.send(JSON.stringify({k:TERM.key, id:tab.id, cols:d.cols||tab.xt.cols, rows:d.rows||tab.xt.rows})); };
  ws.onmessage=e=>{ let m; try{ m=JSON.parse(e.data); }catch(_){ return; }
    if(m.t==='o') tab.xt.write(m.d);
    else if(m.t==='snap'){ tab.retry=0; tab.xt.reset(); if(m.cols&&m.rows&&(m.cols!==tab.xt.cols||m.rows!==tab.xt.rows)) tab.xt.resize(m.cols,m.rows); tab.xt.write(m.d||'', ()=>termFit(tab)); }
    else if(m.t==='x'){ termRefresh(); }
    else if(m.t==='err'){ if(m.error==='key') TERM.key=''; } };
  ws.onclose=()=>{ if(tab.ws===ws) tab.ws=null; const r=termRow(tab.id);
    if(TERM.active===tab.id && r && r.alive && !tab.popped && TERM.tabs.has(tab.id)){ tab.retry=Math.min(tab.retry+1,6); clearTimeout(tab.rt); tab.rt=setTimeout(()=>termConnect(tab), 400*Math.pow(2,tab.retry-1)); } }; }
function termDisconnect(tab){ clearTimeout(tab.rt); if(tab.ws){ const w=tab.ws; tab.ws=null; try{ w.close(); }catch(_){} } }

// --- prompt cards
function termOptClass(o){ const t=o.text.toLowerCase(); return /^no/.test(t)?' deny':(o.n===1&&/^yes\b/.test(t))?' yes':''; }
function termCards(){ const host=$('termCards');
  if(TERM.copy && (Date.now()-(TERM.copy.t||0)>120000 || TERM.rows.some(r=>r.alive&&sameFolder(r.folder,TERM.copy.folder)))) TERM.copy=null;
  const live=TERM.rows.filter(r=>r.alive&&r.state==='prompt'&&r.prompt);
  live.sort((a,b)=>(b.id===TERM.active)-(a.id===TERM.active));
  const asks=TERM.copy?[TERM.copy]:[], closing=TERM.closing?[TERM.closing]:[];
  const k=live.map(r=>r.id+r.prompt.sig+(r.prompt.sure?1:0)).join('|')+'#'+TERM.active+'#'+(TERM.copy?TERM.copy.folder:'')+'#'+(TERM.closing?TERM.closing.id:'');
  if(host._k===k) return; host._k=k; host.textContent='';
  for(const c of closing){ const r=termRow(c.id); if(!r) continue; const el=termCardShell(r.name,'End session','end');
    termP(el,'tq',`End ${r.name}’s session? Claude Code stops there; its conversation is kept and can be reopened.`);
    const row=termRowEl(el); termBtn(row,'End Session',' deny',async()=>{ TERM.closing=null; try{ await termApi('/term/close',{id:r.id}); }catch(_){} termRefresh(); });
    termBtn(row,'Keep It','',()=>{ TERM.closing=null; host._k=''; termCards(); }); host.appendChild(el); }
  for(const c of asks){ const el=termCardShell(c.name,'Open a copy?','copy');
    termP(el,'tq',`${c.name}’s conversation is open in another window. Open a copy of it here, with the same earlier context?`);
    const row=termRowEl(el); termBtn(row,'Open a Copy',' yes',()=>{ TERM.copy=null; termOpen(c, {fork_ok:true, focus:true}); });
    termBtn(row,'No','',()=>{ TERM.copy=null; host._k=''; termCards(); }); host.appendChild(el); }
  for(const r of live){ const p=r.prompt, el=termCardShell(r.name, TERM_KIND[p.kind]||'Prompt', p.kind);
    if(!p.sure){ termP(el,'tq','There’s a prompt on its screen I can’t read with certainty. Open the tab to answer it there.');
      const row=termRowEl(el); termBtn(row,'Open the Tab','',()=>{ termFold(false); termActivate(r.id,{focus:true}); }); host.appendChild(el); continue; }
    if(p.title) termP(el,'tt',p.title);
    if(p.command){ const pre=document.createElement('pre'); pre.className='tcmd'; pre.textContent=p.command; el.appendChild(pre); }
    (p.detail||[]).slice(0,3).forEach(d=>termP(el,'td',d));
    if(p.question) termP(el,'tq',p.question);
    const row=termRowEl(el);
    for(const o of p.options){ termBtn(row, o.n+'. '+o.text, termOptClass(o), ()=>{ el.classList.add('sent'); termPress(r.id, p.sig, o.n, null); }, `Press ${o.n} in ${r.name}`); }   // "Answered" at once; the card corrects itself if the press fails
    if(r.id!==TERM.active){ const go=document.createElement('span'); go.className='tgo'; go.textContent='Go to Tab'; go.onclick=()=>termActivate(r.id,{focus:true}); el.querySelector('.th').appendChild(go); }
    host.appendChild(el); }
  host.hidden=!host.firstChild; }
function termCardShell(name, kind, cls){ const el=document.createElement('div'); el.className='tcard k-'+cls;
  const h=document.createElement('div'); h.className='th'; const a=document.createElement('span'); a.className='tn'; a.textContent=name; const b=document.createElement('span'); b.className='tk'; b.textContent=kind; h.append(a,b); el.appendChild(h); return el; }
function termP(el,cls,text){ const d=document.createElement('div'); d.className=cls; d.textContent=text; el.appendChild(d); return d; }
function termRowEl(el){ const d=document.createElement('div'); d.className='trow'; el.appendChild(d); return d; }
function termBtn(row,label,cls,go,tip){ const b=document.createElement('span'); b.className='askbtn tbtnopt'+(cls||''); b.textContent=label; b.tabIndex=0; if(tip) b.title=tip;
  b.onclick=()=>{ if(b.classList.contains('spent')) return; b.classList.add('spent'); go(); }; b.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); b.click(); } }; row.appendChild(b); return b; }
async function termPress(id, sig, n, userText){ const r=termRow(id), name=r?r.name:'that session';
  let d; try{ d=await termApi('/term/answer',{id, sig, n}); }catch(e){ d={ok:false, error:'my server did not answer'}; }
  const opt=d&&d.option, said=opt?`“${opt.text}”`:'';
  if(d&&d.ok){ logFact(`${name}: you answered its prompt with ${said} (pressed ${n}).`);
    try{ const row=[...boardRows.values()].find(x=>x._p&&r&&((x._p.folder&&sameFolder(x._p.folder,r.folder))||x._p.name===r.name)); if(row) pulse(row); }catch(_){}   // the row that took the answer confirms it once
    if(userText!==null) localReply(userText, /^no/i.test(opt?opt.text:'')?`Denied. ${name} has your no.`:`Done. I pressed ${said} for ${name}.`);
    if(!d.cleared) showToast(`${name}: pressed ${n}, but the prompt is still on its screen.`,'warn'); }
  else { const why=d&&d.changed?'its prompt changed before I pressed anything':(d&&d.gone)?'the prompt had already gone':((d&&d.error)||'it did not take the key');
    if(userText!==null) localReply(userText, `Nothing was pressed: ${why}.`); else showToast(`${name}: nothing was pressed — ${why}.`,'warn'); }
  $('termCards')._k=''; termRefresh(); }

// --- the line under the tabs
async function termSince(id, opt){ const tab=TERM.tabs.get(id), r=termRow(id), strip=$('termSince'); if(!tab||!r) return;
  const last=TERM.look[id]; TERM.look[id]=Date.now(); termSaveLook();
  if(!last || Date.now()-last<20000){ strip.hidden=true; if(opt.voice && !opt.quiet) localReply(opt.text||'', `${r.name}.`); return; }
  let d; try{ d=await termApi('/term/since?id='+encodeURIComponent(id)+'&t='+(last/1000)); }catch(_){ d=null; }
  if(!d||!d.ok||TERM.active!==id){ strip.hidden=true; return; }
  const at=new Date(last).toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'});
  const bits=[d.did, d.wait, d.git].filter(Boolean);
  strip.textContent=''; const l=document.createElement('span'); l.className='tsl'; l.textContent='Since '+at; const t=document.createElement('span'); t.className='tst'; t.textContent=bits.join(' · ')||'nothing new';
  const x=document.createElement('span'); x.className='tsx'; x.textContent='✕'; x.title='Hide'; x.onclick=()=>{ strip.hidden=true; }; strip.append(l,t,x); strip.hidden=false;
  if(opt.voice && !opt.quiet){ const said=[d.did&&d.did!=='nothing new'?`since ${at} it ${d.did}`:`nothing new since ${at}`, d.wait?(d.wait.startsWith('waiting')?'it’s '+d.wait:'it’s '+d.wait):''].filter(Boolean).join(', and ');
    localReply(opt.text||'', `${r.name}: ${said}.`); } }

// --- the line at the foot of the pane
function termFoot(){ try{ termSummary(); }catch(e){} const f=$('termFoot'), r=termRow(TERM.active); if(!r){ f.textContent=''; return; }
  const k=[r.id,r.state,r.conv,r.alive,r.lost,r.usage?r.usage.kind+r.usage.line:''].join('|'); if(f._k===k) return; f._k=k; f.textContent='';
  const a=document.createElement('span'); a.className='tff'; a.textContent=r.folder; a.title=r.folder;
  const b=document.createElement('span'); b.className='tfc'; b.textContent=r.conv?'conversation '+r.conv.slice(0,8):'new conversation'; b.title=r.conv||'';
  const c=document.createElement('span'); c.className='tfs '+termMark(r); c.textContent=r.alive?({prompt:'Needs you', working:'Working', input:'Waiting for you'}[r.state]||'Starting'):(r.lost?'Ended when my session host restarted':'Ended');
  f.append(c,a,b); if(r.alive&&r.usage){ const u=document.createElement('span'); u.className='tfu'; u.textContent=r.usage.kind==='hit'?'Usage limit':'Near the limit'; u.title='Claude Code says: '+r.usage.line; f.insertBefore(u,a); }
  if(!r.alive){ const tab=TERM.tabs.get(r.id); if(tab){ let o=tab.view.querySelector('.tend'); if(!o){ o=document.createElement('div'); o.className='tend'; tab.view.appendChild(o); }
      o.textContent=''; termP(o,'tq', r.lost?`${r.name}’s session ended when my session host restarted.`:`${r.name}’s session has ended${r.exit&&r.exit.code?` (exit ${r.exit.code})`:''}.`);
      const row=termRowEl(o);
      if(r.conv) termBtn(row,'Reopen '+r.conv.slice(0,8),' yes',()=>termOpen({name:r.name, folder:r.folder, sid:r.conv, replace:r.id},{focus:true}),'Reopen that conversation by its id, with everything it knew');
      termBtn(row,'New Conversation','',()=>termOpen({name:r.name, folder:r.folder, fresh:true, replace:r.id},{focus:true}));
      termBtn(row,'Close Tab','',async()=>{ try{ await termApi('/term/forget',{id:r.id}); }catch(_){} termRefresh(); }); } } }
function termAskClose(id){ const r=termRow(id); if(!r) return;
  if(!r.alive){ termApi('/term/forget',{id}).then(termRefresh).catch(()=>{}); return; }
  TERM.closing={id}; $('termCards')._k=''; termCards(); }

// --- opening: a row click, "go to X", a voice "open", or REOPEN on an ended tab
async function termOpen(t, opt){ opt=opt||{}; if(!termOn()||!t||!t.folder) return false;
  const have=TERM.rows.find(r=>r.alive&&sameFolder(r.folder,t.folder)&&(!t.sid||!r.conv||r.conv.startsWith(String(t.sid).toLowerCase())));
  if(have && !t.fresh){ termActivate(have.id,{focus:opt.focus, voice:opt.voice, text:opt.text}); return true; }
  TERM.want={folder:t.folder, focus:!!opt.focus, t:Date.now()};
  const d0=(()=>{ const v=$('termBody').getBoundingClientRect(); return {cols:Math.max(80,Math.floor((v.width||900)/7.9)), rows:Math.max(20,Math.floor((v.height||600)/16.5))}; })();
  let d; try{ d=await termApi('/term/open',{folder:t.folder, session:t.sid||'', fresh:!!t.fresh, fork_ok:!!opt.fork_ok, cols:d0.cols, rows:d0.rows}); }catch(e){ d={ok:false, message:'my server did not answer'}; }
  if(d&&d.needs_ok){ TERM.copy={name:d.name||t.name, folder:t.folder, sid:d.session||t.sid, t:Date.now()}; $('termCards')._k=''; $('app').classList.add('withterm'); termCards();
    if(opt.voice) localReply(opt.text||'', `${TERM.copy.name}’s conversation is open in another window. Open a copy of it here?`);
    return false; }
  if(!d||!d.ok){ const why=(d&&d.message)||'it would not start'; if(opt.voice) localReply(opt.text||'', `I couldn’t open ${t.name||'that'} here: ${why}.`); else showToast(`${t.name||'That session'} didn’t open: ${why}.`,'warn'); return false; }
  if(t.replace){ try{ await termApi('/term/forget',{id:t.replace}); }catch(_){} }
  logFact(`${d.name}: opened in your window${d.mode==='resume'?' (its own earlier conversation, reopened by its id)':d.mode==='fork'?' (a copy of its conversation)':' (a new conversation)'}.`);
  await termRefresh(); termActivate(d.id,{focus:opt.focus, voice:opt.voice, text:opt.text, quiet:!opt.voice});
  if(opt.voice && !d.already) localReply(opt.text||'', d.mode==='resume'?`${d.name} is open here, on its earlier conversation.`:d.mode==='fork'?`A copy of ${d.name}’s conversation is open here.`:`${d.name} is open here, on a new conversation.`+(d.preset?` Its preset: ${d.preset.replace(/ · /g,', ')}.`:''));
  return true; }
// A click on a board row opens that project's session here (or shows the tab it already has).
function termRowClick(p){ if(!termOn()||!p) return; const folder=p.folder||'';
  if(!folder) return; termOpen({name:p.name, folder, sid:p.sid||''},{focus:true}); }
// The project in focus and the tab in front are one thing.
function termFocus(name, folder){ if(!termOn()||TERM.syncing) return;
  const r=TERM.rows.find(x=>x.alive&&(folder&&x.folder?sameFolder(x.folder,folder):squash(x.name)===squash(name)));
  if(r && r.id!==TERM.active) termActivate(r.id,{quiet:true, noFocusSync:true, noSince:true}); }

// --- what he hears: "go to X", "allow X's command", "deny it", and the yes or no that follows
const TERM_GO_RE=/^(?:please\s+)?(?:go(?: over)? to|switch(?: over)? to|take me to|jump to|bring up|pull up|show me|let(?:’|')?s (?:go to|look at|see))\s+(?:the\s+)?(.+?)(?:[’']s)?(?:\s+(?:session|tab|terminal|project|window))?[\s.!?]*$/i;
const GIVE_RE=/\b(?:give|grant)\b[^.?!]*\bpermission\b|\bwhatever (?:it|he|she|they)(?:[’']s| is| are|[’']re)? asking\b|\b(?:tell|let)\b[^.?!]{0,40}\b(?:proceed|go ahead|carry on|continue|go on)\b|^(?:please\s+)?(?:yes[\s,]+)?(?:proceed|go ahead|carry on)\b[\s\w,]{0,30}[.!]?$/i;
const TERM_PERM_RE=/^(?:please\s+|ok(?:ay)?[\s,]+)?(allow|approve|permit|accept|deny|refuse|reject|decline|block)\s+(?:the\s+)?(.*?)[\s.!?]*$/i;
function termPromptTarget(words){ const w=String(words||'').replace(/[’']s\b/g,'').replace(/\b(?:command|request|prompt|permission|edit|change|tool|action|one|it|that|this|please|now)\b/gi,' ').trim();
  const asking=TERM.rows.filter(r=>r.alive&&r.state==='prompt'&&r.prompt);
  if(w){ const hit=asking.filter(r=>mentions(w,r.name)); if(hit.length===1) return {r:hit[0]};
    const any=TERM.rows.find(r=>r.alive&&mentions(w,r.name)); if(any) return {none:any};
    const row=((board&&board.projects)||[]).find(p=>mentions(w,p.name)); if(row) return {away:row}; return null; }
  const act=asking.find(r=>r.id===TERM.active); if(act) return {r:act}; if(asking.length===1) return {r:asking[0]}; if(asking.length>1) return {many:asking}; return {nothing:true}; }
async function termVoice(text, tidy){ if(!termOn()) return false; let m;
  if(TERM.perm){ const pp=TERM.perm;
    if(Date.now()-pp.t>120000) TERM.perm=null;
    else if(CANCEL_RE.test(text)){ TERM.perm=null; tidy(); localReply(text,'Understood. I haven’t pressed anything.'); return true; }
    else if(says(YES_RE,text)||SEND_YES.test(text)){
      if(turnInfo&&turnInfo.barge){ tidy(); localReply(text,'I was still talking. Say yes again and I’ll press it.'); return true; }      // a yes over his voice confirms nothing
      TERM.perm=null; tidy(); const r=termRow(pp.id); if(!r||r.state!=='prompt'||!r.prompt||r.prompt.sig!==pp.sig){ localReply(text,'Nothing was pressed: that prompt is no longer on its screen.'); return true; }
      await termPress(pp.id, pp.sig, pp.n, text); return true; }
    else TERM.perm=null; }
  if(TERM.copy && TERM.copy.voice){ const c=TERM.copy;
    if(CANCEL_RE.test(text)){ TERM.copy=null; $('termCards')._k=''; termCards(); tidy(); localReply(text,'Understood. Nothing was opened.'); return true; }
    if(says(YES_RE,text)&&!(turnInfo&&turnInfo.barge)){ TERM.copy=null; tidy(); await termOpen(c,{fork_ok:true, focus:true, voice:true, text}); return true; } }
  if(S.brain===false && GIVE_RE.test(text) && !/\?\s*$/.test(text) && !CANCEL_RE.test(text)){
    const asking=TERM.rows.filter(r=>r.alive&&r.state==='prompt'&&r.prompt&&r.prompt.sure);
    const named=asking.filter(r=>namesIt(text,r.name)), other=namedProject(text), fx=liveFocus();
    let r=named.length===1?named[0]:null;
    if(!r && !named.length && !(other&&!other.many&&!asking.some(x=>squash(x.name)===squash(other.name)))){
      r=(fx&&asking.find(x=>squash(x.name)===squash(fx.name))) || (asking.length===1?asking[0]:null); }
    const p=r&&r.prompt, opt=p&&(p.options.find(o=>/^yes\b/i.test(o.text)&&o.n===1)||p.options.find(o=>/^yes\b/i.test(o.text)));
    if(r&&opt&&!(pendingSend&&squash(pendingSend.name||'')!==squash(r.name))){ tidy();
      if(pendingSend){ pendingSend=null; closeRows(); }        // its "Send it?" was for the same project: the prompt is the answer
      if(turnInfo&&turnInfo.barge){ TERM.perm={id:r.id, sig:p.sig, n:opt.n, t:Date.now()}; localReply(text,`${r.name} is asking. Allow it?`); return true; }
      await termPress(r.id, p.sig, opt.n, text); return true; } }
  if(S.brain===false && (m=text.match(TERM_PERM_RE))){ const allow=/^(?:allow|approve|permit|accept)$/i.test(m[1]), tg=termPromptTarget(m[2]);
    if(!tg) return false; tidy();
    if(tg.nothing){ localReply(text,'None of the sessions here is asking for anything right now.'); return true; }
    if(tg.none){ localReply(text,`${tg.none.name} isn’t asking for anything right now.`); return true; }
    if(tg.away){ localReply(text,`${tg.away.name}’s prompt is in a window of its own that I can’t answer. It needs answering there.`); return true; }
    if(tg.many){ localReply(text,`${tg.many.map(r=>r.name).join(' and ')} are both asking. Which one?`); return true; }
    const r=tg.r, p=r.prompt;
    if(!p.sure){ localReply(text,`I can’t read ${r.name}’s prompt with certainty. Open its tab to answer it there.`); termActivate(r.id,{quiet:true}); return true; }
    const opt=allow?(p.options.find(o=>/^yes\b/i.test(o.text)&&o.n===1)||p.options.find(o=>/^yes\b/i.test(o.text))):p.options.slice().reverse().find(o=>/^no/i.test(o.text));
    if(!opt){ localReply(text,`${r.name}’s prompt has choices I’d rather you pick: they’re on its card.`); termActivate(r.id,{quiet:true}); return true; }
    const what=p.command?`run “${p.command}”`:(p.detail&&p.detail[0])?`“${p.detail[0]}”`:`“${p.title||p.question}”`;
    TERM.perm={id:r.id, sig:p.sig, n:opt.n, t:Date.now()};
    localReply(text, allow?`${r.name} wants to ${what}. Allow it?`:`Deny ${r.name}’s request to ${what.replace(/^run /,'run ')}?`, false,
      allow?`${r.name} wants to ${p.command?'run '+quote(p.command):quote(p.title||p.question)}. Allow it?`:undefined);
    return true; }
  if(S.brain===false && (m=text.match(TERM_GO_RE))){ const want=m[1].trim(), n=namedProject(want);
    if(!n||n.many||squash(want).length>squash(n.name).length+3) return false;
    tidy(); const have=TERM.rows.find(r=>r.alive&&(n.folder?sameFolder(r.folder,n.folder):squash(r.name)===squash(n.name)));
    if(have){ termFold(false); if(TERM.active===have.id) termSince(have.id,{voice:true, text}); else termActivate(have.id,{focus:true, voice:true, text}); return true; }
    const folder=n.folder||folderOfName(n.name); if(!folder){ localReply(text,`I don’t know which folder ${n.name} is in.`); return true; }
    const row=((board&&board.projects)||[]).find(p=>sameFolder(p.folder,folder));
    await termOpen({name:n.name, folder, sid:row&&row.sid||''},{focus:true, voice:true, text}); if(TERM.copy) TERM.copy.voice=true; return true; }
  return false; }

// --- talking straight into the tab in front (the talk key held while a session tab is showing)
async function termDictate(text){ if(!termOn()||TERM.fold||!TERM.active||!$('app').classList.contains('withterm')) return false;
  if(startsWithWake(text)) return false;                       // "Luke, …" is for him, as always
  const r=termRow(TERM.active); if(!r||!r.alive) return false;
  if(r.state==='prompt'){ localReply(text, `${r.name} is showing a prompt. Answer that first: it’s on its card.`); return true; }
  try{ channels=(await (await fetch('/channels')).json()).channels||[]; }catch(_){}
  const ch=channels.find(c=>c.id==='host:'+r.id); if(!ch){ localReply(text, `${r.name} isn’t ready for a message yet.`); return true; }
  const L=heardInfo(text), info={voice:true, fixed:!L||!!((L.fixed&&L.fixed.length)||L.raw||L.repaired), barge:false, named:true, t:Date.now()};
  offerSend(text, ch, capFirst(text.trim()), '', false, mayGoStraight(info)); return true; }

// --- needs you while his window is not in front: one quiet notification per event, a count in his title and icon
function termNeeds(){ const out=new Map();
  for(const p of ((board&&board.projects)||[])) if(p.state==='needs_you') out.set(normPath(p.folder||p.name), {key:'b:'+(p.folder||p.name)+':'+(p.ask_id||p.wait||''), name:p.name, what:p.wait==='permission'?(p.wants?`wants permission: ${p.wants}`:'wants your permission'):(qsOf(p)[0]?`asks: ${qsOf(p)[0]}`:'needs you')});
  for(const r of TERM.rows) if(r.alive&&r.state==='prompt'&&r.prompt) out.set(normPath(r.folder), {key:'t:'+r.id+':'+r.prompt.sig, name:r.name, what:r.prompt.command?`wants to run: ${r.prompt.command}`:(r.prompt.question||'has a prompt open')});
  return out; }
function termAlerts(){ if(!CFG) return; const need=termNeeds(), n=need.size;
  if(TERM.toasted===null){ try{ TERM.toasted=new Set(JSON.parse(localStorage.getItem('luke.toasted')||'[]')); }catch(_){ TERM.toasted=new Set(); } }
  for(const v of need.values()){ if(TERM.toasted.has(v.key)) continue; TERM.toasted.add(v.key);
    if(!TERM.alertsFirst && !document.hasFocus() && !asleepPage && !standby) termApi('/term/notify',{key:v.key, title:'LUKE — '+v.name, body:`${v.name} ${v.what}`}).catch(()=>{}); }
  if(TERM.alertsFirst && board) TERM.alertsFirst=false;
  try{ localStorage.setItem('luke.toasted',JSON.stringify([...TERM.toasted].slice(-200))); }catch(_){}
  if(n!==TERM.count){ TERM.count=n; window.__termCount=n; try{ plate(...(plateWant||['ONLINE','on'])); }catch(_){} termIcon(n); try{ n?navigator.setAppBadge&&navigator.setAppBadge(n):navigator.clearAppBadge&&navigator.clearAppBadge(); }catch(_){} } }
function termIcon(n){ const links=[...document.querySelectorAll('link[rel="icon"]')]; if(!links.length) return;
  if(!TERM.iconHref) TERM.iconHref=links.map(l=>l.getAttribute('href'));
  if(!n){ links.forEach((l,i)=>l.setAttribute('href',TERM.iconHref[i])); return; }
  const draw=img=>{ const c=document.createElement('canvas'); c.width=c.height=64; const g=c.getContext('2d');
    if(img) g.drawImage(img,0,0,64,64); else { g.fillStyle='#0071ec'; g.beginPath(); g.roundRect?g.roundRect(0,0,64,64,14):g.rect(0,0,64,64); g.fill(); }   // the logo's own tile
    g.fillStyle='#d70015'; g.beginPath(); g.arc(46,18,17,0,Math.PI*2); g.fill(); g.fillStyle='#ffffff'; g.font='700 24px -apple-system, "Segoe UI", system-ui, sans-serif'; g.textAlign='center'; g.textBaseline='middle'; g.fillText(n>9?'9+':String(n),46,19);
    const url=c.toDataURL('image/png'); links.forEach(l=>l.setAttribute('href',url)); };
  if(TERM.iconImg && TERM.iconImg.complete && TERM.iconImg.naturalWidth) return draw(TERM.iconImg);
  const im=new Image(); im.onload=()=>{ TERM.iconImg=im; if(TERM.count===n) draw(im); }; im.onerror=()=>draw(null); im.src='/favicon.png'; }


// --- pop out, widen, collapse
function termSplitInit(){ const s=$('termSplit'), app=$('app'); if(TERM.wide) app.style.setProperty('--conv-w', TERM.wide+'px');
  s.onpointerdown=e=>{ e.preventDefault(); s.setPointerCapture(e.pointerId); s.classList.add('drag');
    const move=ev=>{ const x=Math.round(ev.clientX), max=innerWidth-(parseInt(getComputedStyle(app).getPropertyValue('--desk-w'))||384)-420; TERM.wide=Math.max(300,Math.min(x,max)); app.style.setProperty('--conv-w',TERM.wide+'px'); };
    const up=()=>{ s.classList.remove('drag'); s.removeEventListener('pointermove',move); s.removeEventListener('pointerup',up); try{ localStorage.setItem('luke.termConvW',String(TERM.wide)); }catch(_){} const t=TERM.tabs.get(TERM.active); if(t) termFit(t); };
    s.addEventListener('pointermove',move); s.addEventListener('pointerup',up); };
  s.ondblclick=()=>{ TERM.wide=0; app.style.removeProperty('--conv-w'); try{ localStorage.removeItem('luke.termConvW'); }catch(_){} const t=TERM.tabs.get(TERM.active); if(t) setTimeout(()=>termFit(t),30); }; }
function termInit(){ if(!$('termPane')) return;
  $('termFold').onclick=()=>termFold(!TERM.fold); $('termUnfold').onclick=()=>termFold(false); $('termPop').onclick=()=>termPop(); termFold(TERM.fold); termSplitInit();
  // keys typed in a terminal are the terminal's: Esc or "/" there never stops him or moves to his input line
  $('termPane').addEventListener('keydown',e=>{ if(e.target.closest('.tview')) e.stopPropagation(); });
  let rt=null; new ResizeObserver(()=>{ clearTimeout(rt); rt=setTimeout(()=>{ const t=TERM.tabs.get(TERM.active); if(t) termFit(t); },80); }).observe($('termBody'));
  const keep=()=>{ if(TERM.active){ TERM.look[TERM.active]=Date.now(); termSaveLook(); } };
  addEventListener('blur',keep); document.addEventListener('visibilitychange',()=>{ if(document.hidden) keep(); else termRefresh(); });
  addEventListener('focus',()=>{ termAlerts(); });
  if(termOn()) termRefresh(); }

