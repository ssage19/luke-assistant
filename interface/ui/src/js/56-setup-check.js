// ---------------------------------------------------------------- Today: the "Getting set up" card (1.3.1, roadmap item 34)
// Phone · Calendar · Email · Phone notifications, each done or not (GET /connect/checklist, luke_checklist.py) and each
// with one button that starts its flow: the phone in Settings › Phones with the Connect My Phone steps open
// (phoneConnectStart, 52-phone-connect.js), the calendar and the email in Settings › Connections' Add panel (connAddKind, 46-mail-calendar-
// setup.js), notifications on the phone itself. The card sits at the top of Today until everything is done or the
// user hides it (localStorage luke.setupHidden: this browser only; Settings still has every one of these).
const SETUPCK={st:null, t:0, busy:false, missing:false};
const SETUP_ITEMS={
  phone:{title:'Phone', sub:'Talk to Luke and answer sessions from your phone.', done:'Paired.', btn:'Connect Your Phone'},
  calendar:{title:'Calendar', sub:'Your events in Today and in the brief.', done:'Connected.', btn:'Add Your Calendar'},
  email:{title:'Email', sub:'Mail that’s for you, read only.', done:'Connected.', btn:'Add Your Email'},
  push:{title:'Phone notifications', sub:'Hear about a question while you’re away from the PC.', done:'On.', btn:'Turn On Notifications',
        wait:'Connect your phone first.'}};
function setupHidden(){ try{ return localStorage.getItem('luke.setupHidden')==='1'; }catch(e){ return false; } }
async function setupCheckLoad(force){
  if(SETUPCK.busy || SETUPCK.missing || setupHidden()) return;
  if(!force && SETUPCK.st && Date.now()-SETUPCK.t<30000) return;
  SETUPCK.busy=true;
  try{ const r=await Promise.race([setupApi('/connect/checklist'), new Promise(res=>setTimeout(()=>res(null),4000))]);
    if(r && Array.isArray(r.items)){ SETUPCK.st=r; SETUPCK.t=Date.now(); }
    else if(r && r._missing) SETUPCK.missing=true; }
  catch(e){}
  finally{ SETUPCK.busy=false; }
  setupCheckDraw(); }
function setupCheckDraw(){ const body=$('todayBody'); if(!body) return;
  const old=$('td-setup'), st=SETUPCK.st;
  if(!st || st.all_done || setupHidden()){ if(old) old.remove(); return; }
  const done={}; st.items.forEach(x=>done[x.id]=!!x.done);
  const s=tdEl('section','tdsec tdsetup'); s.id='td-setup'; s.setAttribute('aria-labelledby','tdh-setup');
  const head=tdEl('div','tdsethead'); const h=tdEl('h3','tdh','Getting set up'); h.id='tdh-setup';
  const n=tdEl('span','tdsetn',`${st.done} of ${st.total} done`);
  const hide=tdEl('button','tdsethide','Hide'); hide.type='button'; hide.setAttribute('aria-label','Hide Getting set up'); hide.onclick=setupCheckHide;
  head.append(h,n,hide); s.append(head);
  const l=tdEl('div','tdlist');
  st.items.forEach(x=>{ const it=SETUP_ITEMS[x.id]; if(!it) return;
    const blocked=x.id==='push' && !done.phone && !x.done;
    const r=tdEl('div','tdrow tdsetrow'+(x.done?' done':'')); r.dataset.item=x.id;
    const mark=tdEl('span','tdsetmark'); mark.setAttribute('aria-hidden','true');
    mark.innerHTML=x.done?'<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="m8.5 12 2.5 2.5 4.5-5"/></svg>'
      :'<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/></svg>';
    const m=tdEl('div','tdmain'); m.append(tdEl('span','tdtitle',it.title));
    const sr=tdEl('span','visually-hidden',x.done?', done':', not done yet'); m.append(sr);
    r.append(mark, m, tdEl('div','tdsub', x.done?it.done:(blocked?it.wait:it.sub)));
    if(!x.done){ const b=tdEl('button','cbtn go tdsetgo',it.btn); b.type='button'; if(blocked){ b.disabled=true; b.classList.remove('go'); }
      b.onclick=()=>setupGo(x.id); r.append(b); }
    l.append(r); });
  s.append(l);
  if(old) old.replaceWith(s); else body.insertBefore(s, body.firstChild); }
function setupSettingsAt(sec){ try{ openDrawer(true); }catch(e){}
  setTimeout(()=>{ const b=document.querySelector(`#setNav button[data-sec="${sec}"]`); if(b) b.click(); },80); }
function setupGo(id){
  if(id==='phone'){ if(typeof phoneConnectStart==='function'){ try{ phoneConnectStart(); return; }catch(e){} }
    setupSettingsAt('secPhones'); setTimeout(()=>{ const p=$('phonePair'); if(p) try{ p.focus({preventScroll:true}); }catch(e){} },300); return; }
  if(id==='calendar'){ connAddKind('calendar'); return; }
  if(id==='email'){ connAddKind('mail'); return; }
  if(id==='push'){ setupSettingsAt('secPhones');
    showToast('On your phone, open Luke, then Settings, and turn on notifications.','info'); } }
function setupCheckHide(){ try{ localStorage.setItem('luke.setupHidden','1'); }catch(e){}
  const s=$('td-setup'); if(s) s.remove();
  showToast('Hidden. Settings › Connections and Phones still have each of these.','good'); }
{ const _tr=todayRender; todayRender=function(){ const out=_tr.apply(this, arguments); try{ setupCheckDraw(); setupCheckLoad(false); }catch(e){} return out; }; }
{ const _od=openDrawer; openDrawer=function(o){ const was=$('drawer')&&$('drawer').classList.contains('open'); const out=_od.apply(this, arguments);
    try{ if(!o && was && TODAY.doc) setupCheckLoad(true); }catch(e){} return out; }; }
