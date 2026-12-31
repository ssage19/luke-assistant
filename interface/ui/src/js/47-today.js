// ---------------------------------------------------------------- Today (1.3): one view of the day, and the brief
// The server builds the whole day (luke_today.py): the next event, today's calendar with overlaps, mail that is for you
// (senders and subjects only), the list, projects that need you or worked overnight, results. Every time and count is
// the server's; the page only draws it and counts down to the next event. In the side panel it is a tab beside
// "Work in progress" (#deskSeg, remembered in luke.deskView); under 900 px it is a view of its own (the "Today" tab).
// The brief: GET /brain/today?brief=1 gives the facts in order and a plain brief written by the server. When the model
// may word it (brief.use_model), its reply streams silently, is checked by the server (POST /brain/today/check) and
// only then shown and said; anything that fails the check is replaced by the plain brief.
const TODAY={doc:null, seq:null, tseq:null, timer:0, tick:0, loading:false, again:false, view:'work', dueSeen:0, briefing:false};

// ---------- the segmented control in the side panel ----------
function deskView(v, focus){ v=(v==='today'||v==='record')?v:'work'; TODAY.view=v;
  try{ localStorage.setItem('luke.deskView', v); }catch(e){}
  const seg=$('deskSeg'); if(!seg) return;
  if(focus!==false) deskRoom();                      // asked for: it is brought into sight (not at the start, which only restores the choice)
  seg.querySelectorAll('[role=tab]').forEach(b=>{ const on=b.dataset.desk===v; b.setAttribute('aria-selected',String(on)); b.tabIndex=on?0:-1; if(on&&focus) b.focus(); });
  const tc=$('todayCard'), wc=$('workCard'), rc=$('recordCard'); if(tc) tc.hidden=v!=='today'; if(wc) wc.hidden=v!=='work'; if(rc) rc.hidden=v!=='record';
  if(seg.scrollWidth>seg.clientWidth+1){ const r=seg.querySelector('[aria-selected=true]').getBoundingClientRect(), s=seg.getBoundingClientRect();      // zoomed in the three scroll: the chosen one whole
    seg.scrollLeft+=((r.left+r.right)-(s.left+s.right))/2/(ZOOM.v||1); }
  app.classList.toggle('desktoday', v==='today'); app.classList.toggle('deskrecord', v==='record');
  todayShownChanged(); if(typeof recordShownChanged==='function') recordShownChanged(); }
function todayShown(){ if(document.hidden || asleepPage) return false;
  if(innerWidth<900) return app.dataset.view==='today';
  return TODAY.view==='today' && !app.classList.contains('deskfold'); }
function todayShownChanged(){ clearInterval(TODAY.timer); TODAY.timer=0; clearInterval(TODAY.tick); TODAY.tick=0;
  if(!todayShown()) return;
  todayLoad(!TODAY.doc);
  TODAY.timer=setInterval(()=>{ if(todayShown()) todayLoad(false); else todayShownChanged(); }, 60000);
  TODAY.tick=setInterval(todayCountdown, 30000); }
function deskSegInit(){ const seg=$('deskSeg'); if(!seg || seg._on) return; seg._on=1;
  const tabs=[...seg.querySelectorAll('[role=tab]')];
  tabs.forEach((b,i)=>{ b.onclick=()=>deskView(b.dataset.desk, true);
    b.onkeydown=e=>{ let j=-1; if(e.key==='ArrowRight'||e.key==='ArrowDown') j=(i+1)%tabs.length; else if(e.key==='ArrowLeft'||e.key==='ArrowUp') j=(i+tabs.length-1)%tabs.length;
      else if(e.key==='Home') j=0; else if(e.key==='End') j=tabs.length-1;
      if(j>=0){ e.preventDefault(); deskView(tabs[j].dataset.desk, true); } }; });
  let v='work'; try{ v=localStorage.getItem('luke.deskView')||'work'; }catch(e){}
  deskView(v, false);
  document.addEventListener('visibilitychange', todayShownChanged);
  { const _sv=showView; showView=function(v){ _sv(v); todayShownChanged(); }; }
  const tb=document.querySelector('#tabBar .tab[data-view="today"]'); if(tb) tb.onclick=()=>showView('today');
  { const _df=deskFold; deskFold=function(on){ _df(on); todayShownChanged(); }; } }

// ---------- reading it ----------
function todaySeen(t, tk){ if(t){
    if(typeof t.seq==='number' && t.seq!==TODAY.seq){ const first=TODAY.seq===null; TODAY.seq=t.seq; if(!first && todayShown()) todayLoad(false); }
    if(t.brief_due && t.brief_due!==TODAY.dueSeen && !asleepPage && !standby && !TODAY.briefing && !sayBusy()){ TODAY.dueSeen=t.brief_due;
      quietNow('brief').then(q=>{ if(q.speak && !sayBusy()) briefing(false); }); } }
  if(tk && typeof tk.seq==='number' && tk.seq!==TODAY.tseq){ const first=TODAY.tseq===null; TODAY.tseq=tk.seq; if(!first && todayShown()) todayLoad(false); } }
async function todayLoad(skel, fresh){
  if(TODAY.loading){ TODAY.again=true; return; } TODAY.loading=true;
  const body=$('todayBody'); if(skel && body && !TODAY.doc){ body.setAttribute('aria-busy','true'); todaySkeleton(body); }
  try{ let d=null; try{ d=await termApi('/brain/today'+(fresh?'?fresh=1':'')); }catch(e){}
    if(d && d.v){ TODAY.doc=d; todayRender(d); }
    else if(body && !TODAY.doc) tdFailed(body); }
  finally{ TODAY.loading=false; if(body) body.setAttribute('aria-busy','false'); if(TODAY.again){ TODAY.again=false; todayLoad(false); } } }
// Not read: say so in his words, with Try Again (polish 1.3.1); the footer's sources belonged to an older read.
function tdFailed(body){ body.textContent=''; const f=$('todayFoot'); if(f) f.textContent='';
  const w=tdEl('div','tdfail'); w.setAttribute('role','status'); w.append(tdEl('span','','I couldn’t read today just now.'));
  const b=tdEl('button','cbtn','Try Again'); b.type='button'; b.id='tdRetry';
  b.onclick=()=>{ b.disabled=true; body.setAttribute('aria-busy','true'); todaySkeleton(body); todayLoad(false, true); };
  w.append(b); body.append(w); }
function todaySkeleton(body){ body.textContent='';
  for(let i=0;i<3;i++){ const s=document.createElement('div'); s.className='skel'; s.setAttribute('aria-label','Loading'); s.innerHTML='<i></i><i></i><i></i>'; body.append(s); } }

// ---------- drawing it (every word through textContent) ----------
function tdEl(tag, cls, text){ const e=document.createElement(tag); if(cls) e.className=cls; if(text!==undefined&&text!==null) e.textContent=String(text); return e; }
function tdEmpty(text){ return tdEl('div','tdempty',text); }
function tdSection(id, title){ const s=tdEl('section','tdsec'); s.id='td-'+id; s.setAttribute('aria-labelledby','tdh-'+id);
  const h=tdEl('h3','tdh',title); h.id='tdh-'+id; s.append(h); const l=tdEl('div','tdlist'); s.append(l); return [s,l]; }
function tdRow(main, sub, src, cls){ const r=tdEl('div','tdrow'+(cls?' '+cls:'')); const m=tdEl('div','tdmain');
  if(Array.isArray(main)) m.append(...main); else m.textContent=main; r.append(m);
  if(sub) r.append(tdEl('div','tdsub',sub)); if(src) r.append(tdEl('div','tdsrc',src)); return r; }
function tdIn(sec){ const m=Math.round(sec/60); if(m<1) return 'in under a minute'; if(m<60) return `in ${m} min`;
  const h=Math.floor(m/60), r=m%60; return `in ${h} h`+(r?` ${r} min`:''); }
function tdNextText(n){ const now=Date.now()/1000; if(!n) return '';
  if(n.start<=now && now<n.end) return 'Now'; if(n.end<=now) return 'Ended'; return tdIn(n.start-now); }
function todayCountdown(){ const n=TODAY.doc&&TODAY.doc.next, e=$('tdNextIn'); if(n&&e) e.textContent=tdNextText(n); }
function todayRender(d){ const body=$('todayBody'), foot=$('todayFoot'); if(!body) return;
  $('todayDay').textContent=d.day_label||'';
  const keep=body.scrollTop, oldIn=$('tdAddIn'), typed=oldIn?oldIn.value:'', hadFocus=!!oldIn&&document.activeElement===oldIn;
  body.textContent='';
  // Since you left (1.3.1): what happened between his last word before an overnight gap and his return (luke_since)
  { const sb=d.since, si=(sb&&sb.items)||[];
    if(si.length){ const [s,l]=tdSection('since', sb.label||'Since you left');
      si.forEach(x=>{ const word=TD_SINCE_WORD[x.kind]||'';
        const main=[tdEl('span','tdtitle',x.name||'Luke')]; if(word) main.push(tdEl('span','tdrunst '+(x.kind==='stalled'?'stopped':x.kind),word));
        const r=tdRow(main, x.line||'', x.asked?`You’d asked: “${x.asked}”`:'', x.kind==='stalled'?'needs':'');
        if(x.project_id){ r.classList.add('link'); r.tabIndex=0; r.setAttribute('role','button'); r.setAttribute('aria-label',`${x.name}: ${x.line}. Open it.`);
          r.onclick=()=>todayOpenRow(x.project_id); r.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); todayOpenRow(x.project_id); } }; }
        l.append(r); });
      body.append(s); } }
  // Next
  if(d.next){ const n=d.next, [s,l]=tdSection('next','Next');
    const main=[tdEl('span','tdtitle',n.title||'An event'), tdEl('span','tdwhen',n.start_hm||'')];
    const r=tdRow(main, n.where||'', n.conn||''); const c=tdEl('div','tdcount',tdNextText(n)); c.id='tdNextIn'; c.setAttribute('aria-live','off');
    r.insertBefore(c, r.children[1]||null); if(n.now) r.classList.add('now'); l.append(r); body.append(s); }
  // Calendar
  const cal=d.calendar||{}, items=cal.items||[];
  if(items.length || (cal.errors||[]).length){ const [s,l]=tdSection('cal','Calendar'); const by={}; items.forEach(i=>by[i.id]=i);
    items.forEach(i=>{ const when=i.all_day?'All day':(i.start_hm+'–'+i.end_hm);
      const r=tdRow([tdEl('span','tdwhen',when), tdEl('span','tdtitle',i.title||'An event')], i.where||'', i.conn||'', (i.past?'past':'')+(i.now?' now':''));
      const ov=(i.overlaps||[]).map(x=>by[x]).filter(Boolean);
      if(ov.length && !i.past){ r.insertBefore(tdEl('div','tdwarn','Overlaps '+ov.map(x=>x.title).join(', ')), r.querySelector('.tdsrc')); }
      l.append(r); });
    (cal.errors||[]).forEach(n=>l.append(tdEl('div','tderr',`${n} couldn’t be read`)));
    body.append(s); }
  // Mail
  const m=d.mail||{}, mi=m.items||[], ct=m.counts||{};
  if(mi.length || ct.cc || ct.fyi || (m.errors||[]).length){ const [s,l]=tdSection('mail','Mail');
    mi.forEach(x=>{ const r=tdRow([tdEl('span','tdtitle',x.from_name||x.from_addr||'Someone'), tdEl('span','tdwhen',x.date_hm||'')], x.subject||'(no subject)', x.conn||'', x.unread?'unread':'');
      if(x.why) r.title=x.why.charAt(0).toUpperCase()+x.why.slice(1)+'.'; l.append(r); });
    const more=[]; if(ct.cc) more.push(`${ct.cc} more in CC`); if(ct.fyi) more.push(`${ct.fyi} newsletter${ct.fyi===1?'':'s'}`);
    if(more.length) l.append(tdEl('div','tdmore',more.join(' · ')));
    (m.errors||[]).forEach(n=>l.append(tdEl('div','tderr',`${n} couldn’t be read`)));
    body.append(s); }
  // Tasks (always: it holds the Add field)
  { const tk=d.tasks||{}, [s,l]=tdSection('tasks','Tasks');
    (tk.overdue||[]).forEach(t=>l.append(tdTask(t,true)));
    (tk.today||[]).forEach(t=>l.append(tdTask(t,false)));
    if(!(tk.overdue||[]).length && !(tk.today||[]).length) l.append(tdEmpty('Nothing due today.'));
    const bits=[]; if(tk.later) bits.push(`${tk.later} more on your list`); if(tk.done_today) bits.push(`${tk.done_today} done today`);
    if(bits.length) l.append(tdEl('div','tdmore',bits.join(' · ')));
    s.append(tdAdd()); body.append(s); }
  // Projects
  const pr=d.projects||{};
  if((pr.needs_you||[]).length || (pr.overnight||[]).length){ const [s,l]=tdSection('proj','Projects');
    (pr.needs_you||[]).forEach(p=>{ const q=(p.questions||[])[0]||(p.wait==='permission'?'Waiting for your permission.':'Needs you.');
      const r=tdRow([tdEl('span','tdtitle',p.name), tdEl('span','tdneed','Needs you')], q, '', 'link'); r.tabIndex=0; r.setAttribute('role','button');
      r.setAttribute('aria-label', `${p.name} needs you: ${q} Open it.`);
      r.onclick=()=>todayOpenRow(p.id); r.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); todayOpenRow(p.id); } }; l.append(r); });
    (pr.overnight||[]).forEach(p=>l.append(tdRow(p.name, p.did+(p.standing?' · '+p.standing:''), '')));
    body.append(s); }
  // Results (workbench and scheduled runs)
  if((d.results||[]).length){ const [s,l]=tdSection('res','Results');
    d.results.forEach(x=>l.append(x.kind==='workbench'&&typeof wbTodayRow==='function' ? wbTodayRow(x) : x.kind==='schedule' ? tdRunRow(x) : tdRow(x.name||'A job', x.line||'', 'Workbench')));
    body.append(s); }
  if(!body.querySelector('.tdsec:not(#td-tasks)') && !body.querySelector('#td-tasks .tdrow')) body.insertBefore(tdEmpty('Nothing on your calendar today and nothing waiting on you.'), body.firstChild);
  body.scrollTop=keep;
  { const ni=$('tdAddIn'); if(ni && typed){ ni.value=typed; } if(ni && hadFocus) try{ ni.focus({preventScroll:true}); }catch(e){} }   // a re-read never loses what you were typing
  // Footer: where the words go, the sources, the record
  if(foot){ foot.textContent=''; foot.append(tdEl('div','tdpriv',d.privacy||''));
    const src=(d.sources||[]).map(x=>x.name+(x.ok===false?' (not read)':'')); if(src.length) foot.append(tdEl('div','tdsrcs','From '+src.join(', ')));
    if(typeof recordOpen==='function'){ const a=tdEl('button','tdrec','Record: what Luke did and what left this PC'); a.type='button'; a.onclick=()=>recordOpen(); foot.append(a); } } }
// A scheduled run (1.3 item 15): its state word, its line, and Open Session while its tab is still alive.
const TD_SINCE_WORD={stalled:'Stopped', finished:'Finished', worked:'Worked', did:'Done for you'};
function tdRunRow(x){ const st=x.state||'', word=x.state_word||st;
  const r=tdRow([tdEl('span','tdtitle',x.name||'A project'), tdEl('span','tdrunst '+st,word)], x.line||'', 'Scheduled', st==='needs_you'?'needs':'');
  if((x.actions||[]).includes('open') && x.term){ const acts=tdEl('div','tdacts'); const b=tdEl('button','cbtn','Open Session'); b.type='button';
    b.setAttribute('aria-label',`Open ${x.name||'the'} scheduled session`); b.onclick=()=>tdRunOpen(x.term); acts.append(b); r.append(acts); }
  return r; }
async function tdRunOpen(term){ try{ await termRefresh(); }catch(e){}
  if(!(TERM.tabs&&TERM.tabs.get(term))){ showToast('That session has closed.','warn'); return; }
  try{ termFold(false); termActivate(term,{focus:true}); if(innerWidth<900) showView('sessions'); }catch(e){} }
function tdTask(t, over){ const r=tdRow([tdEl('span','tdtitle',t.text), tdEl('span','tdwhen',over?(t.due_label||t.due_hm||''):(t.due_hm||''))], '', '', over?'overdue':'');
  const b=tdEl('button','tdcheck'); b.type='button'; b.setAttribute('aria-label',`Mark “${t.text}” done`); b.title='Done';
  b.innerHTML='<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="m8.5 12 2.5 2.5 4.5-5"/></svg>';
  b.onclick=async()=>{ b.disabled=true; r.classList.add('doneing'); try{ pulse(b); }catch(e){}
    let x=null; try{ x=await termApi('/brain/task',{op:'done', id:t.id, confirmed:true}); }catch(e){}
    if(!(x&&x.ok)){ b.disabled=false; r.classList.remove('doneing'); showToast((x&&x.text)||'I couldn’t change that just now.','warn'); return; }
    if(x.change) addQuiet(x.text, Date.now(), 'task:'+x.change);
    try{ tasksLook(false); }catch(e){} todayLoad(false, true); };
  r.prepend(b); return r; }
function tdAdd(){ const f=tdEl('form','tdadd'); f.setAttribute('aria-label','Add a task or reminder');
  const i=document.createElement('input'); i.type='text'; i.id='tdAddIn'; i.maxLength=300; i.autocomplete='off'; i.placeholder='Add a task or reminder';
  i.setAttribute('aria-label','Add a task or reminder, with the time in the same words'); i.onkeydown=e=>e.stopPropagation();
  const go=tdEl('button','tdaddgo','Add'); go.type='submit';
  f.onsubmit=async e=>{ e.preventDefault(); const v=i.value.trim(); if(!v) return; go.disabled=true;
    let x=null; try{ x=await termApi('/brain/task',{op:'add', text:v, when:v, said:v, confirmed:true}); }catch(err){}
    go.disabled=false;
    if(!(x&&x.ok)){ showToast((x&&x.text)||'I couldn’t add that just now.','warn'); return; }
    i.value=''; if(x.change) addQuiet(x.text, Date.now(), 'task:'+x.change);
    try{ tasksLook(false); }catch(err){} todayLoad(false, true); };
  f.append(i, go); return f; }
function todayOpenRow(id){ if(innerWidth<900) showView('projects'); else { if(DESK.fold) deskFold(false); deskView('work'); }
  setTimeout(()=>{ const el=document.querySelector(`#sessList .prow[data-id="${CSS.escape(id)}"]`); if(!el) return;
    if(!el.classList.contains('open')) toggleRow(id); try{ el.scrollIntoView({block:'nearest', behavior:quiet()?'auto':'smooth'}); el.focus({preventScroll:true}); }catch(e){} }, 60); }

// ---------- the brief (briefing() in 16-briefing-ack.js calls this when the server has /brain/today) ----------
function briefCard(d){ const card=tdEl('div','brief tdbrief'); const h=tdEl('div','bh'); h.append(tdEl('span','', 'Briefing'), tdEl('span','', d.day_label||''));
  card.append(h);
  const row=(pill, cls, name, line)=>{ const r=tdEl('div','brow'); r.append(tdEl('span','bpill '+cls,pill), tdEl('span','bn',name), tdEl('span','bg',line||'')); card.append(r); return r; };
  const n=d.next; if(n) row(n.now?'Now':'Next','running',n.title,(n.now?'until '+n.end_hm:n.start_hm+' · '+tdNextText(n))+(n.where?' · '+n.where:''));
  const mi=(d.mail&&d.mail.items)||[]; if(mi.length) row('Mail','',`${mi.length} for you`, mi.slice(0,2).map(x=>x.from_name).join(', '));
  if(d.since && !d.since.acked && (d.brief||{}).since_key) (d.since.items||[]).slice(0,4).forEach(x=>{     // 1.3.1: since you left
    const r=row(TD_SINCE_WORD[x.kind]||'Since', x.kind==='stalled'?'stopped':x.kind==='did'?'':'finished', x.name||'Luke', x.line||'');
    if(x.project_id){ r.onclick=()=>todayOpenRow(x.project_id); r.title='Open '+x.name; } });
  const tk=d.tasks||{}; (tk.overdue||[]).slice(0,3).forEach(t=>row('Overdue','stopped',t.text,t.due_label||''));
  (tk.today||[]).slice(0,3).forEach(t=>row('Today','',t.text,t.due_hm||''));
  ((d.projects&&d.projects.needs_you)||[]).forEach(p=>{ const r=row('Needs you','waiting',p.name,(p.questions||[])[0]||''); r.onclick=()=>todayOpenRow(p.id); r.title='Open '+p.name; });
  return card; }
async function briefToday(d, auto){ const b=d.brief||{};
  if(auto && !(b.facts||[]).length && !(b.withheld||[]).length && /^Nothing on your calendar today/.test(b.plain||'')) return false;
  try{ localStorage.setItem('luke.lastBrief', String(Date.now())); }catch(e){}
  TODAY.briefing=true;
  try{ const card=briefCard(d); $('log').appendChild(card); $('log').scrollTop=1e9;
    const my=++runId; busy=true; greeting=!!auto; app.classList.add('thinking'); setState('THINKING','on'); updateStop();
    const bodyEl=addMsg('assistant',''), msgEl=bodyEl.parentElement; bodyEl.classList.add('cursor');
    let text=b.plain||'Nothing on your calendar today and nothing waiting on you.', byModel=false;
    if(b.use_model && (b.facts||[]).length){
      const ask=`[Give the user a spoken briefing of the facts below, in order. Invent nothing; use only these facts; under 60 words; plain spoken words; no lists or ids.${auto?` Open with a natural greeting along the lines of "${timeOfDay()}"`:''}]\n\n`+b.facts.map(f=>`${f.id}. ${f.text}`).join('\n');
      const r=await streamReply(bodyEl,[{role:'system',content:persona()},{role:'user',content:ask}],300,false,{silent:true, purpose:'brief'});
      if(my!==runId){ bodyEl.classList.remove('cursor'); msgEl.remove(); return true; }
      currentAbort=null;
      if(r.acc && !r.stopped && !r.failed){ let c=null; try{ c=await termApi('/brain/today/check',{reply:r.acc, id:b.id||''}); }catch(e){}
        text=(c&&typeof c.text==='string'&&c.text)?c.text:text; byModel=!!(c&&c.ok); } }
    else if(auto) text=timeOfDay()+' '+text;
    // what the model may see again on the next turn: never a fact from a connection set to never leave this PC
    let kept=text; if(!byModel && b.safe_plain && b.safe_plain!==b.plain) kept=(auto&&!b.use_model?timeOfDay()+' ':'')+b.safe_plain;
    if(my!==runId){ bodyEl.classList.remove('cursor'); msgEl.remove(); return true; }
    greeting=false; bodyEl.classList.remove('cursor'); bodyEl.textContent=text; msgEl.dataset.raw=text;
    history.push({role:'assistant',content:kept,t:Date.now()}); saveHistory();
    busy=false; app.classList.remove('thinking'); replied=true; if(S.voiceOn) speak(text); else ttsDone(); updateStop();
    termApi('/brain/today/briefed',{id:b.id||''}).catch(()=>{});     // also acks its "since you left" block: said once
    if(d.v){ TODAY.doc=d; if(todayShown()) todayRender(d); }
    return true; }
  finally{ TODAY.briefing=false; } }

// ---------- Settings › Reminders: the brief at a set time (server prefs brief_morning, brief_evening; "" = off) ----------
function todayPrefsSync(){ const p=PREFS&&PREFS.prefs; if(!p) return;
  for(const [id,k] of [['s-briefMorning','brief_morning'],['s-briefEvening','brief_evening']]){ const e=$(id); if(e && document.activeElement!==e && typeof p[k]==='string') e.value=p[k]; } }
function todaySettingsInit(){
  for(const [id,k] of [['s-briefMorning','brief_morning'],['s-briefEvening','brief_evening']]){ const e=$(id); if(!e || e._on) continue; e._on=1;
    e.onchange=async()=>{ const v=e.value.trim(), note=$('briefNote');
      if(v && !HM_OK.test(v)){ e.setAttribute('aria-invalid','true'); if(note) note.textContent='A time like 07:30, or leave it empty.'; return; }
      e.removeAttribute('aria-invalid'); const d=await tasksPref(k,v);
      if(note) note.textContent=(d&&d.ok)?'':((d&&d.error)||'I couldn’t save that just now.'); };
    e.onkeydown=ev=>ev.stopPropagation(); }
  prefsLoad().then(todayPrefsSync).catch(()=>{}); }
{ const _srs=setRowsSync; setRowsSync=function(){ _srs(); try{ todayPrefsSync(); }catch(e){} }; }
window.addEventListener('load', ()=>{ try{ deskSegInit(); todaySettingsInit(); }catch(e){ console.warn('LUKE today:',e); } });
