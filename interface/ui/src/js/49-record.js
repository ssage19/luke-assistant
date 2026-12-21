// ---------------------------------------------------------------- Record (1.3): what Luke did, and what left this PC
// The server keeps both (luke_record.py): the action ledger (every tell, answer, rule, memory, reminder, switch… with
// who asked and in what words, and Undo where it can be undone) and one line for every request whose words went to a
// model service (counts, names and ids only: never what was said). In the side panel it is the third tab of #deskSeg;
// under 900 px it is a view of its own (data-view="record", with Back), reached from Today's footer and from
// Settings › Connections ("See what left this PC"). Every time is the server's (t_hm, t_label).
const REC={tab:'actions', days:1, d:null, loading:false, again:false, timer:0, pending:new Set()};
const REC_PURPOSE={reply:'Reply', phone_reply:'Reply on the phone', brief:'Briefing', tools:'Look-up', board_summary:'Board summary',
  learn:'Learning', condition:'Condition check', gist:'Summary', summary:'Summary', schedule_summary:'Scheduled run summary'};
const REC_WHO={pc:'', phone:'From the phone', settings:'In Settings', trigger:'When you asked', schedule:'On schedule', system:'By Luke'};
const REC_RESULT={failed:'Didn’t work', asked:'Waited for your yes', refused:'Refused'};

function recordOpen(tab){ if(tab==='actions'||tab==='sent') recTab(tab, false);
  if(innerWidth<900){ try{ if($('drawer').classList.contains('open')) openDrawer(false); }catch(e){} showView('record'); }
  else { try{ if(app.classList.contains('deskfold')) deskFold(false); }catch(e){} deskView('record', true); }
  recordShownChanged(); }
function recordShown(){ if(document.hidden || asleepPage) return false;
  if(innerWidth<900) return app.dataset.view==='record';
  return TODAY.view==='record' && !app.classList.contains('deskfold'); }
function recordShownChanged(){ clearInterval(REC.timer); REC.timer=0;
  if(!recordShown()) return;
  recLoad(!REC.d);
  REC.timer=setInterval(()=>{ if(recordShown()) recLoad(false); else recordShownChanged(); }, 30000); }

// ---------- the two tabs and the days ----------
function recTab(tab, load){ REC.tab=tab==='sent'?'sent':'actions';
  document.querySelectorAll('#recTabs [role=tab]').forEach(b=>{ const on=b.dataset.rtab===REC.tab; b.setAttribute('aria-selected',String(on)); b.tabIndex=on?0:-1; });
  const l=$('recList'); if(l) l.setAttribute('aria-labelledby', REC.tab==='sent'?'recTabSent':'recTabActions');
  if(load!==false){ REC.d=null; recLoad(true); } }
function recDays(n, load){ REC.days=[1,7,30].includes(+n)?+n:1;
  document.querySelectorAll('#recDays [role=radio]').forEach(b=>{ const on=+b.dataset.days===REC.days; b.setAttribute('aria-checked',String(on)); b.tabIndex=on?0:-1; });
  if(load!==false){ REC.d=null; recLoad(true); } }
function recInit(){ const tabs=[...document.querySelectorAll('#recTabs [role=tab]')], days=[...document.querySelectorAll('#recDays [role=radio]')];
  if(!tabs.length || $('recTabs')._on) return; $('recTabs')._on=1;
  const arrows=(list, pick)=>list.forEach((b,i)=>{ b.onkeydown=e=>{ let j=-1;
      if(e.key==='ArrowRight'||e.key==='ArrowDown') j=(i+1)%list.length; else if(e.key==='ArrowLeft'||e.key==='ArrowUp') j=(i+list.length-1)%list.length;
      else if(e.key==='Home') j=0; else if(e.key==='End') j=list.length-1;
      if(j>=0){ e.preventDefault(); pick(list[j]); list[j].focus(); } }; });
  tabs.forEach(b=>b.onclick=()=>recTab(b.dataset.rtab)); arrows(tabs, b=>recTab(b.dataset.rtab));
  days.forEach(b=>b.onclick=()=>recDays(b.dataset.days)); arrows(days, b=>recDays(b.dataset.days));
  const back=$('recBack'); if(back) back.onclick=()=>{ if(innerWidth<900) showView('today'); else deskView('today', true); };
  document.addEventListener('visibilitychange', recordShownChanged);
  { const _sv=showView; showView=function(v){ _sv(v); recordShownChanged(); }; }
  { const _df=deskFold; deskFold=function(on){ _df(on); recordShownChanged(); }; }
  try{ connRecordLink(); }catch(e){} }

// ---------- reading it ----------
async function recLoad(skel){
  if(REC.loading){ REC.again=true; return; } REC.loading=true;
  const l=$('recList'); if(skel && l && !REC.d){ l.setAttribute('aria-busy','true'); recSkeleton(l); }
  try{ let d=null; try{ d=await termApi(`/brain/record?tab=${REC.tab}&days=${REC.days}&limit=300`); }catch(e){}
    if(d && Array.isArray(d.items)){ REC.d=d; recRender(d); }
    else if(l && !REC.d){ l.textContent=''; l.append(recEl('div','recempty','The record could not be read just now.')); } }
  finally{ REC.loading=false; if(l) l.setAttribute('aria-busy','false'); if(REC.again){ REC.again=false; recLoad(false); } } }
function recSkeleton(l){ l.textContent='';
  for(let i=0;i<3;i++){ const s=document.createElement('div'); s.className='skel'; s.setAttribute('aria-label','Loading'); s.innerHTML='<i></i><i></i><i></i>'; l.append(s); } }

// ---------- drawing it (every word through textContent) ----------
function recEl(tag, cls, text){ const e=document.createElement(tag); if(cls) e.className=cls; if(text!==undefined&&text!==null) e.textContent=String(text); return e; }
function recSummary(t){ t=t||{};
  if(!t.sent) return 'Nothing left this PC today.';
  return `${t.sent} request${t.sent===1?'':'s'} left this PC today`+(t.since_hm?`, the first at ${t.since_hm}.`:'.'); }
function recRender(d){ const l=$('recList'), sum=$('recSum'); if(!l) return;
  if(sum) sum.textContent=recSummary(d.today);
  if(d.tab!==REC.tab) return;
  const keep=l.scrollTop; l.textContent='';
  const items=d.items||[];
  if(!items.length){ l.append(recEl('div','recempty', REC.tab==='sent'
      ? (REC.days===1?'Nothing left this PC today.':`Nothing left this PC in the last ${REC.days} days.`)
      : (REC.days===1?'Luke hasn’t done anything for you today.':`Nothing in the last ${REC.days} days.`))); return; }
  const when=x=>REC.days===1?(x.t_hm||''):(x.t_label||x.t_hm||'');
  items.forEach(x=>l.append(REC.tab==='sent'?recSentRow(x, when(x)):recActRow(x, when(x))));
  l.scrollTop=keep; }
function recActRow(x, when){ const r=recEl('div','recrow'+(x.undone?' undone':'')+(x.result&&x.result!=='ok'?' r-'+x.result:'')); r.dataset.id=x.id;
  const top=recEl('div','recmain'); top.append(recEl('span','recwhen',when), recEl('span','recline',x.line||''));
  r.append(top);
  const meta=[]; if(REC_WHO[x.who]) meta.push(REC_WHO[x.who]); if(x.name && !(x.line||'').includes(x.name)) meta.push(x.name);
  if(REC_RESULT[x.result]) meta.push(REC_RESULT[x.result]);
  if(meta.length) r.append(recEl('div','recmeta',meta.join(' · ')));
  if(x.said){ const s=recEl('div','recsaid'); s.textContent=`your words: “${x.said}”`; r.append(s); }
  if(x.undone) r.append(recEl('div','recstate','Undone'));
  else if(x.can_undo) r.append(recUndoBtn(x.id, null, '', r, x.line));
  return r; }
function recSentRow(x, when){ const r=recEl('div','recrow sent'); r.dataset.id=x.id;
  const top=recEl('div','recmain'); top.append(recEl('span','recwhen',when), recEl('span','recline',REC_PURPOSE[x.purpose]||'Request'));
  if(x.profile) top.append(recEl('span','recchip','Profile shared'));
  r.append(top);
  const meta=[]; meta.push((x.provider||'')+(x.model?' · '+x.model:'')); if(x.chars) meta.push(`${Number(x.chars).toLocaleString()} characters`);
  r.append(recEl('div','recmeta',meta.filter(Boolean).join(' · ')));
  const src=(x.sources||[]).filter(Boolean), items=x.items||[];
  if(src.length || items.length){ const line=recEl('div','recsrc');
    line.append(recEl('span','',(src.length?'From '+src.join(', '):'')+(src.length&&items.length?' · ':'')));
    if(items.length){ const b=recEl('button','recitems',`${items.length} item${items.length===1?'':'s'}`); b.type='button';
      const box=recEl('ul','recids'); box.hidden=true; box.id='recIds-'+x.id; items.forEach(i=>box.append(recEl('li','',i)));
      b.setAttribute('aria-expanded','false'); b.setAttribute('aria-controls', box.id);
      b.onclick=()=>{ const show=box.hidden; b.setAttribute('aria-expanded',String(show)); try{ glideToggle(box, show, on=>{ box.hidden=!on; }); }catch(e){ box.hidden=!show; } };
      line.append(b); r.append(line, box); }
    else r.append(line); }
  if((x.withheld||[]).length) r.append(recEl('div','recheld','Not read: '+x.withheld.join(', ')+' (never leaves this PC)'));
  return r; }

// ---------- Undo: optimistic, put right when the server says no ----------
function recUndoBtn(id, textEl, mem, row, line){ const b=document.createElement('button'); b.type='button'; b.className=row?'recundo':'qundo'; b.textContent='Undo';
  b.setAttribute('aria-label','Undo: '+(line||(textEl&&textEl.textContent)||'this')); b.title='Undo';
  b.onclick=async e=>{ e.stopPropagation(); if(REC.pending.has(id)) return; REC.pending.add(id); b.disabled=true;
    const st=row?recEl('div','recstate','Undone'):null; if(row){ row.classList.add('undone'); b.replaceWith(st); } else b.textContent='Undone';
    let r=null; try{ r=await termApi('/brain/record/undo',{id}); }catch(e2){}
    REC.pending.delete(id);
    if(!(r&&r.ok)){ if(row){ row.classList.remove('undone'); st.replaceWith(b); } b.textContent='Undo'; b.disabled=false;
      showToast((r&&r.text)||'I couldn’t undo that just now.','warn'); return; }
    if(textEl){ setLong(textEl, r.text||'Undone.', {max:120}); b.remove();
      try{ const a=quietLoad(); a.forEach(q=>{ if(q.mem===mem){ q.gone=1; q.text=String(r.text||'Undone.').slice(0,300); } }); localStorage.setItem(QUIET_KEY,JSON.stringify(a)); }catch(e2){} }
    try{ loadNotes(); }catch(e2){} try{ tasksLook(false); }catch(e2){}
    if(recordShown()) setTimeout(()=>recLoad(false), 400); };
  b.onkeydown=e=>e.stopPropagation(); return b; }

window.addEventListener('load', ()=>{ try{ recInit(); recTab('actions', false); recDays(1, false); recordShownChanged(); }catch(e){ console.warn('LUKE record:',e); } });
