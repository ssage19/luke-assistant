// ---------------------------------------------------------------- Tasks and reminders (1.3)
// The server keeps the list and works out every time (luke_tasks.py, luke_when.py); /stats.tasks.seq moves when
// anything on it changes or a reminder comes due. A reminder that has come due is a card (Done, Snooze 10 min,
// Later…) until it is done; it is said aloud once he is quiet unless the server says not to (quiet hours, a calendar
// event, spoken reminders off: the card says why) and goes to a Windows notification when his window is not in front.
// What came due while Luke was off is said once ("While I was off: …"). A change made by voice leaves one quiet line
// with Undo. With a local model (or the old pattern path) "remind me …" and "add … to my list" are understood here.
const TASKS={seq:null, tasks:[], firedSeq:null, why:{}, queue:[], timer:0, lastRef:'', lastRefT:0, saidMissed:new Set(), looking:false, again:false};
function tasksSeen(t){ if(!t||typeof t.seq!=='number'||t.seq===TASKS.seq) return; const first=TASKS.seq===null; TASKS.seq=t.seq; tasksLook(first); }
async function tasksLook(first){
  if(TASKS.looking){ TASKS.again=true; return; } TASKS.looking=true;
  try{ let d=null; try{ d=await termApi('/brain/tasks?since='+(TASKS.firedSeq||0)); }catch(e){} if(!d) return;
    TASKS.tasks=Array.isArray(d.tasks)?d.tasks:[];
    if(d.last_ref && d.last_ref!==TASKS.lastRef){ TASKS.lastRef=d.last_ref; TASKS.lastRefT=Date.now(); }
    const fr=Array.isArray(d.fired)?d.fired:[], top=Math.max(TASKS.firedSeq||0, ...fr.map(f=>f.seq||0));
    const news=(first||TASKS.firedSeq===null)?[]:fr.filter(f=>f.seq>TASKS.firedSeq && !f.missed);
    TASKS.firedSeq=top;
    for(const f of fr) if(f.id) TASKS.why[f.id]=f.speak?'':(f.why_quiet||'');
    for(const f of news){ if(f.id){ TASKS.lastRef=f.id; TASKS.lastRefT=Date.now(); }
      if(f.speak) TASKS.queue.push(f);
      else if(!document.hasFocus() && !asleepPage) termApi('/term/notify',{key:'rem:'+f.seq, title:'Reminder', body:f.text||f.line}).catch(()=>{}); }
    for(const f of (d.unsaid||[])){ if(TASKS.saidMissed.has(f.seq)) continue; TASKS.saidMissed.add(f.seq);
      addQuiet(f.line, (f.t||0)*1000||Date.now());
      if(f.speak) TASKS.queue.push(f); else tasksAck(f.seq); }
    try{ cardsRender(); }catch(e){}
    tasksPump(); }
  finally{ TASKS.looking=false; if(TASKS.again){ TASKS.again=false; tasksLook(false); } } }
function tasksAck(seq){ termApi('/brain/task',{op:'ack', seq}).catch(()=>{}); }
// Said once he is quiet (never over you or over a question of his), within ten minutes; after that only the card stays.
// Whether he may speak is asked again at the moment he would (a meeting may have begun while he waited): /brain/quiet.
async function quietNow(kind){ let q=null; try{ q=await termApi('/brain/quiet?kind='+encodeURIComponent(kind||'reminder')); }catch(e){}
  return (q && typeof q.speak==='boolean')?q:{speak:true, why:''}; }
async function tasksPump(){ clearTimeout(TASKS.timer); if(!TASKS.queue.length) return;
  const f=TASKS.queue[0], fresh=Date.now()-(f.t||0)*1000<600000;
  if(fresh && sayBusy()){ TASKS.timer=setTimeout(tasksPump, 3000); return; }
  TASKS.queue.shift();
  let aloud=fresh && !asleepPage;
  if(aloud){ const q=await quietNow('reminder'); if(!q.speak){ aloud=false; if(f.id) TASKS.why[f.id]=q.why||'';
    try{ cardsRender(); }catch(e){}
    if(!document.hasFocus() && !f.missed) termApi('/term/notify',{key:'rem:'+f.seq, title:'Reminder', body:f.text||f.line}).catch(()=>{}); } }
  if(aloud) noticeSay(f.line);
  else if(!document.hasFocus() && !asleepPage && !f.missed) termApi('/term/notify',{key:'rem:'+f.seq, title:'Reminder', body:f.text||f.line}).catch(()=>{});
  if(f.missed) tasksAck(f.seq);
  if(TASKS.queue.length) TASKS.timer=setTimeout(tasksPump, 1500); }

// ---------- the cards (38-cards.js draws them; kind 'reminder', after permission and questions) ----------
function tasksCards(){ const out=[];
  for(const t of TASKS.tasks){ if(t.state!=='open' || !t.fired_t) continue; const why=TASKS.why[t.id]||'';
    out.push({key:'r:'+t.id, kind:'reminder', word:'Reminder', name:t.text, title:t.text, task:t, resolves:true, goneWhat:'cleared',
      text:t.every?(t.every.label?t.every.label.charAt(0).toUpperCase()+t.every.label.slice(1):''):(t.due_label||''),
      note:why?'Not spoken: '+why:''}); }
  return out; }
function taskCardButtons(c, el, row, btn){ const pr=CARDS.pressed.get(c.key);
  btn('Done','go',()=>taskPress(c,'done',{}),`Mark “${c.title}” done`);
  btn('Snooze 10 min','',()=>taskPress(c,'snooze',{minutes:10}),'Remind me again in ten minutes');
  const later=btn('Later…','',()=>taskLater(c,el,row,later),'Choose a later time'); later.setAttribute('aria-haspopup','true'); later.setAttribute('aria-expanded','false');
  if(pr) row.querySelectorAll('button').forEach(b=>b.disabled=true); }
const TASK_LATER=[['In 1 hour','in 1 hour'],['This evening','this evening'],['Tomorrow morning','tomorrow morning']];
function taskLater(c, el, row, opener){ const old=el.querySelector('.lcmenu'); if(old){ old.remove(); opener.setAttribute('aria-expanded','false'); return; }
  const m=document.createElement('div'); m.className='lcmenu'; m.setAttribute('role','group'); m.setAttribute('aria-label','Remind me later');
  for(const [lab,when] of TASK_LATER){ const b=document.createElement('button'); b.type='button'; b.className='cbtn'; b.textContent=lab;
    b.onclick=()=>{ m.remove(); taskPress(c,'snooze',{when}); }; b.onkeydown=e=>{ if(e.key==='Escape'){ m.remove(); opener.focus(); } }; m.appendChild(b); }
  el.insertBefore(m, row.nextSibling); opener.setAttribute('aria-expanded','true'); m.firstChild.focus(); }
// Optimistic: "· Done" at once, buttons off; back as it was (and a toast) if the server says no.
async function taskPress(c, op, extra){ const t=c.task; if(!t) return;
  CARDS.pressed.set(c.key,{what:op==='done'?'done':'snoozed', label:op==='done'?'Done':'Snoozed', noLine:op==='snooze', t:Date.now()});
  const el=CARDS.els.get(c.key); if(el){ el._sig=''; cardFill(el,c); try{ pulse(el); }catch(e){} }
  let r=null; try{ r=await termApi('/brain/task',Object.assign({op, id:t.id, confirmed:true}, extra||{})); }catch(e){}
  if(!(r&&r.ok)){ CARDS.pressed.delete(c.key); if(el){ el._sig=''; cardFill(el,c); } showToast((r&&r.text)||'I couldn’t change that just now.','warn'); return; }
  if(op==='snooze' && r.change) addQuiet(r.text, Date.now(), 'task:'+r.change);
  TASKS.lastRef=t.id; TASKS.lastRefT=Date.now();
  await tasksLook(false); }

// ---------- after a change by voice (brainVerb / doNow / the local shortcut) ----------
function tasksAfter(r, yesText){ if(yesText) showUser(yesText);
  if(r && r.ok && r.change){ addQuiet(r.text, Date.now(), 'task:'+r.change); noticeSay(r.text); }
  else if(r && r.ok){ noticeSay(r.text||'Done.'); addQuiet(r.text||'Done.'); }
  else localReply('', (r&&r.text)||'I’m sorry, my server didn’t answer.');
  if(r && r.task && r.task.id){ TASKS.lastRef=r.task.id; TASKS.lastRefT=Date.now(); }
  tasksLook(false); }
// Undo on a quiet line "Reminder set: … — …" (quietEl in 38-cards.js, mem "task:<change id>").
function taskUndoBtn(change, textEl, mem){ const b=document.createElement('button'); b.type='button'; b.className='qundo'; b.textContent='Undo';
  b.setAttribute('aria-label','Undo this change to your list'); b.title='Undo';
  b.onclick=async e=>{ e.stopPropagation(); b.disabled=true; let r=null; try{ r=await termApi('/brain/task',{op:'undo', id:change}); }catch(e2){}
    if(!(r&&r.ok)){ b.disabled=false; showToast((r&&r.text)||'I couldn’t undo that just now.','warn'); return; }
    setLong(textEl, r.text||'Undone.', {max:120}); b.remove();
    try{ const a=quietLoad(); a.forEach(x=>{ if(x.mem===mem){ x.gone=1; x.text=String(r.text||'Undone.').slice(0,300); } }); localStorage.setItem(QUIET_KEY,JSON.stringify(a)); }catch(e2){}
    tasksLook(false); };
  b.onkeydown=e=>e.stopPropagation(); return b; }

// ---------- whose idea: done / drop / snooze name one task by your words, or "it/that" the one just touched ----------
function taskFind(ref){ ref=String(ref||'').trim(); const open=TASKS.tasks.filter(t=>t.state==='open');
  if(/^t[0-9a-f]{8}$/.test(ref)) return open.filter(t=>t.id===ref);
  const W=s=>(String(s||'').toLowerCase().match(/[a-z0-9]+/g)||[]).filter(w=>w.length>=3&&!/^(the|and|for|about|that|this|list|task|reminder|remind|please|done|off|tick|mark|with)$/.test(w));
  const want=W(ref); if(!want.length) return [];
  const hits=open.map(t=>{ const have=W(t.text); return {t, n:want.filter(w=>have.includes(w)||(w.length>=5&&have.some(h=>h.length>=5&&h.slice(0,5)===w.slice(0,5)))).length}; }).filter(x=>x.n&&x.n*2>=want.length);
  const best=Math.max(0,...hits.map(x=>x.n)); return hits.filter(x=>x.n===best).map(x=>x.t); }
function taskYours(x, said){ x=x||[]; said=String(said||''); const op=String(x[0]||'').toLowerCase();
  if(op==='undo') return true;
  if(op==='add') return ownWords(said, x[1]||'') && (!x[2] || closeWords(said, x.slice(2).join(' | ')));
  if(op==='done'||op==='drop'||op==='snooze'){ const h=taskFind(x[1]||''); if(h.length!==1) return true;
    const have=(said.toLowerCase().match(/[a-z0-9]+/g)||[]); if((h[0].text.toLowerCase().match(/[a-z0-9]+/g)||[]).some(w=>w.length>=4&&have.includes(w))) return true;
    return /\b(?:it|that|this|them)\b/i.test(said) && TASKS.lastRef===h[0].id && Date.now()-TASKS.lastRefT<600000; }
  return true; }
DO_ASK.task=a=>{ const op=String(a[0]||'').toLowerCase(), h=taskFind(a[1]||''), nm=h.length===1?h[0].text:(a[1]||'that');
  if(op==='add') return a[2]?`Remind you “${a[1]||''}” ${a[2]}?`:`Add “${a[1]||''}” to your list?`;
  if(op==='done') return `Mark “${nm}” done?`; if(op==='drop') return `Drop “${nm}” from your list?`; if(op==='snooze') return `Snooze “${nm}”?`;
  return 'Change your list?'; };
DO_ASK.remind=a=>`Remind you “${a.slice(1).join(' | ')}” ${a[0]||''}?`;

// ---------- the local shortcut (a local model, or the old pattern path): your own sentence, so no question ----------
const TASK_REMIND_RE=/^(?:please\s+)?remind me (?:to |about |that )?(.+)$/i, TASK_ADD_RE=/^add (.+) to my (?:list|tasks?|to-?do(?: list)?)$/i;
function tasksLocalOn(){ return (CFG&&CFG.provider==='local') || S.brain===false; }
{ const _lc=localCommand;
  localCommand=async function(text){ const t=String(text||'').trim().replace(/[.!]+$/,''); let m;
    if(tasksLocalOn() && !pendingSend && !pendingStart && !pendingDo && !pendingPick && !pendingAccess && !compose && !(typeof ONB!=='undefined'&&ONB.step) && ((m=t.match(TASK_REMIND_RE))||(m=t.match(TASK_ADD_RE)))){
      const remind=TASK_REMIND_RE.test(t), what=m[1].trim();
      const ta=$('in'); ta.value=''; autoGrow(); $('heard').textContent=''; showUser(text);
      let r=null; try{ r=await termApi('/brain/task',{op:'add', text:what, when:remind?what:'', said:text, confirmed:true}); }catch(e){}
      tasksAfter(r); return true; }
    return _lc(text); }; }

// ---------- Settings › Reminders: spoken reminders and quiet hours (server prefs) ----------
const HM_OK=/^(?:[01]\d|2[0-3]):[0-5]\d$/;
function tasksRowsSync(){ const p=PREFS&&PREFS.prefs; if(!p) return;
  const sw=(id,on)=>{ const e=$(id); if(e){ e.classList.toggle('on',!!on); e.setAttribute('aria-checked',String(!!on)); } };
  sw('t-remspeak', p.speak_reminders!==false); sw('t-quiet', p.quiet_on!==false); sw('t-wakesched', !!p.wake_for_schedule);
  for(const [id,k] of [['s-quietFrom','quiet_from'],['s-quietTo','quiet_to']]){ const e=$(id); if(e && document.activeElement!==e && typeof p[k]==='string') e.value=p[k]; }
  const qr=$('quietTimes'); if(qr) qr.classList.toggle('off', p.quiet_on===false); }
async function tasksPref(key, value){ const d=await termApi('/brain/prefs',{key, value}).catch(()=>null);
  if(d&&d.prefs) PREFS=d; tasksRowsSync(); return d; }
function tasksSettingsInit(){ const sp=$('t-remspeak'), qo=$('t-quiet'); if(!sp || sp._on) return; sp._on=1;
  const flip=(el,key)=>{ const go=async()=>{ if(!PREFS) await prefsLoad(); const now=!(PREFS&&PREFS.prefs&&PREFS.prefs[key]===false);
      const d=await tasksPref(key,!now); if(!(d&&d.ok)) showToast('I couldn’t change that just now.','warn'); try{ pulse(el); }catch(e){} };
    el.onclick=go; el.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); go(); } }; };
  flip(sp,'speak_reminders'); if(qo) flip(qo,'quiet_on');
  const wk=$('t-wakesched'); if(wk){ const go=async()=>{ if(!PREFS) await prefsLoad(); const now=!!(PREFS&&PREFS.prefs&&PREFS.prefs.wake_for_schedule);
      const d=await tasksPref('wake_for_schedule',!now); if(!(d&&d.ok)) showToast('I couldn’t change that just now.','warn'); try{ pulse(wk); }catch(e){} };
    wk.onclick=go; wk.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); go(); } }; }
  schedLoad();
  for(const [id,k] of [['s-quietFrom','quiet_from'],['s-quietTo','quiet_to']]){ const e=$(id); if(!e) continue;
    e.onchange=async()=>{ const v=e.value.trim(), note=$('quietNote');
      if(!HM_OK.test(v)){ e.setAttribute('aria-invalid','true'); if(note) note.textContent='A time like 22:00.'; return; }
      e.removeAttribute('aria-invalid'); const d=await tasksPref(k,v);
      if(note) note.textContent=(d&&d.ok)?'':((d&&d.error)||'I couldn’t save that just now.'); };
    e.onkeydown=ev=>ev.stopPropagation(); }
  prefsLoad().then(tasksRowsSync).catch(()=>{}); }
{ const _srs=setRowsSync; setRowsSync=function(){ _srs(); try{ tasksRowsSync(); }catch(e){} }; }

// ---------- Settings › Reminders › Scheduled (1.3 item 15): timed instructions, the next time each comes due, ✕ ----------
// The list comes from /brain/triggers (luke_triggers.page_get "timed"); ✕ is /brain/act unwhen with the instruction's id.
async function schedLoad(){ const el=$('schedList'); if(!el) return; let d=null; try{ d=await termApi('/brain/triggers?since=0'); }catch(e){}
  if(!d){ el.textContent=''; el.append(tdEl('div','listempty','Not available right now.')); return; }
  schedRender(d.timed||[]); }
function schedRender(list){ const el=$('schedList'); if(!el) return; el.textContent='';
  if(!list.length){ el.append(tdEl('div','listempty','Nothing scheduled.')); return; }
  for(const w of list){ const r=tdEl('div','listrow schedrow'); r.setAttribute('role','listitem'); r.dataset.id=w.id;
    const tx=tdEl('span','',w.line||''); const nx=tdEl('i','schednext',w.next_label?'Next: '+w.next_label:'');
    const x=document.createElement('button'); x.type='button'; x.className='schedx'; x.textContent='✕';
    x.setAttribute('aria-label','Cancel: '+(w.line||'this instruction')); x.title='Cancel this';
    x.onclick=async()=>{ x.disabled=true; let a=null; try{ a=await termApi('/brain/act',{verb:'unwhen', args:[w.id], said:'', confirmed:true}); }catch(e){}
      if(!(a&&a.ok)){ x.disabled=false; showToast((a&&a.text)||'I couldn’t cancel that just now.','warn'); return; }
      showToast(a.text||'Done.','good'); schedLoad(); };
    r.append(tx, nx, x); el.append(r); } }
{ const _tl=trigLook; trigLook=async function(first){ const r=await _tl(first); try{ if($('schedList')) schedLoad(); }catch(e){} return r; }; }
{ const _od=openDrawer; openDrawer=function(...a){ const r=_od.apply(this,a); try{ if(a[0]) schedLoad(); }catch(e){} return r; }; }
window.addEventListener('load', ()=>{ try{ tasksSettingsInit(); }catch(e){ console.warn('LUKE reminders settings:',e); } });
