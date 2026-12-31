// ---------- Settings › Connections: Sign In With Microsoft / Google (1.3.1; server: luke_oauth.py, /connect/signin*) ----------
// The Add panel's Email and Calendar kinds get one button per provider whose sign-in app is set up (a client ID in
// /connect/state's `signin.providers[p].ready`); with none, nothing changes and the app-password and calendar-link
// ways stay as they were. Pressing one opens the provider's page in the default browser (the server opens it); the
// page asks /connect/signin/state until the sign-in is done, failed or stopped. Only the server ever holds a token.
// A signed-in connection's row says whose account it is, offers Sign In Again when the provider stopped accepting it,
// and Disconnect (which revokes it where the provider allows, and says where to remove it where it doesn't).
// "Sign-in apps" holds the client IDs (docs/oauth-setup.md says where they come from).
const SIGNIN={flow:null, timer:0, kind:'', apps:false};
SIGNIN.busy=()=>!!(SIGNIN.flow && SIGNIN.flow.state==='waiting');
const SIGNIN_NAME={microsoft:'Microsoft', google:'Google'};
const SIGNIN_READS={mail:'Luke reads only who sent what and when, never the messages themselves.',
  calendar:'Luke reads your main calendar’s event titles, times and places, never their notes.'};
const signinSt=()=>(CONN.st&&CONN.st.signin)||{providers:{}, clients:{}, flow:null};
const signinReady=()=>Object.keys(SIGNIN_NAME).filter(p=>(signinSt().providers[p]||{}).ready);

// ---- the block at the top of the Add panel (Email and Calendar) ----
function signinBlock(){ const f=$('cnForm'); if(!f || CONN.edit || !/^(mail|calendar)$/.test(CONN.kind)) return;
  const k=CONN.kind, box=document.createElement('div'); box.className='cnsignin'; box.id='cnSignin';
  const ready=signinReady();
  if(ready.length){ const row=document.createElement('div'); row.className='cnsignbtns';
    ready.forEach(p=>{ const b=connBtn('Sign In With '+SIGNIN_NAME[p], ()=>signinStart(p, [k]), 'cnsignbtn'); b.dataset.provider=p; row.append(b); });
    box.append(row, mcsLine('cnsignfoot', SIGNIN_READS[k]+' Or fill in the form below instead.')); }
  const st=document.createElement('small'); st.className='foot cnsignst'; st.id='cnSignSt'; st.setAttribute('aria-live','polite'); box.append(st);
  const ctl=document.createElement('div'); ctl.className='cnsignctl'; ctl.id='cnSignCtl'; box.append(ctl);
  const ab=connBtn('Sign-In Apps…', ()=>signinApps(ab), 'cnsignapps'); ab.setAttribute('aria-expanded','false'); ab.setAttribute('aria-controls','cnSignApps');
  const apps=document.createElement('div'); apps.className='cnsignappbox'; apps.id='cnSignApps'; apps.hidden=true;
  box.append(ab, apps);
  f.prepend(box); signinShow(); }
function signinShow(){ const st=$('cnSignSt'), ctl=$('cnSignCtl'), fl=SIGNIN.flow||signinSt().flow; if(!st || !ctl) return;
  ctl.textContent=''; st.className='foot cnsignst';
  if(!fl || (fl.state!=='waiting' && SIGNIN.flow===null)){ st.textContent=''; return; }
  const who=SIGNIN_NAME[fl.provider]||'';
  if(fl.state==='waiting'){ st.textContent=fl.opened?`Sign in on the ${who} page that opened in your browser. Luke waits five minutes.`
      :`Luke couldn’t open your browser. Use Open the Page.`;
    if(fl.url && /^https:\/\//i.test(fl.url)){ const o=connBtn(fl.opened?'Open It Again':'Open the Page', ()=>connOpenLink(fl.url), 'cnsignopen'); ctl.append(o); }
    ctl.append(connBtn('Stop', signinCancel, 'cnsigncancel'));
    document.querySelectorAll('.cnsignbtn').forEach(b=>{ b.disabled=true; }); return; }
  document.querySelectorAll('.cnsignbtn').forEach(b=>{ b.disabled=false; });
  st.textContent=fl.msg||''; st.classList.add(fl.state==='done'?'ok':fl.state==='failed'?'bad':'quiet'); }

async function signinStart(provider, services){ if(SIGNIN.busy()) return;
  document.querySelectorAll('.cnsignbtn').forEach(b=>{ b.disabled=true; });
  const st=$('cnSignSt'); if(st){ st.className='foot cnsignst'; st.textContent='Opening the sign-in page…'; }
  const r=await connApi('/connect/signin',{provider, services});
  if(!r || !r.ok){ document.querySelectorAll('.cnsignbtn').forEach(b=>{ b.disabled=false; });
    if(st){ st.textContent=(r&&r.error)||'I couldn’t start the sign-in just now.'; st.classList.add('bad'); } else showToast((r&&r.error)||'I couldn’t start the sign-in.','warn'); return r; }
  SIGNIN.flow=r.flow; SIGNIN.kind=services[0]||''; signinShow(); signinPoll(); return r; }
function signinPoll(){ clearTimeout(SIGNIN.timer);
  SIGNIN.timer=setTimeout(async ()=>{ const r=await connApi('/connect/signin/state',{});
    if(r && r.flow){ SIGNIN.flow=r.flow; if(CONN.st) CONN.st.signin={providers:r.providers, clients:r.clients, flow:r.flow}; }
    signinShow();
    if(SIGNIN.flow && SIGNIN.flow.state==='waiting'){ signinPoll(); return; }
    signinEnded(); }, 1200); }
async function signinEnded(){ const fl=SIGNIN.flow; if(!fl) return;
  if(fl.state==='done'){ showToast(fl.msg||'Signed in.','good');
    if(!$('cnPanel').hidden && !CONN.edit) connPanel(false);
    await connLoad(); SIGNIN.flow=null;
    (fl.added||[]).forEach(n=>{ const row=[...document.querySelectorAll('.cnconn')].find(x=>(x.querySelector('.cnname')||{}).textContent===n); if(row) try{ pulse(row); }catch(e){} }); }
  else if(fl.state==='failed' && $('cnPanel').hidden) showToast(fl.msg||'The sign-in didn’t finish.','warn'); }
async function signinCancel(){ clearTimeout(SIGNIN.timer); const r=await connApi('/connect/signin/cancel',{});
  SIGNIN.flow=(r&&r.flow)||null; signinShow(); }

// ---- the sign-in apps (client IDs) ----
function signinApps(btn){ const box=$('cnSignApps'); if(!box) return; const show=box.hidden; btn.setAttribute('aria-expanded',String(show));
  if(show) signinAppsForm(box); glideToggle(box, show, on=>{ box.hidden=!on; }); }
function signinAppsForm(box){ box.textContent=''; const c=signinSt().clients||{};
  box.append(mcsLine('cnfoundhelp','Sign-in needs an app registered with Microsoft or Google. Paste its ID here; the guide in docs/oauth-setup.md shows the clicks.'));
  connField(box,'cn-gclient','Google client ID',{value:c.google_client||'', ph:'…apps.googleusercontent.com',
    check:v=>!v||/^[0-9]{4,24}-[0-9a-z]{16,48}\.apps\.googleusercontent\.com$/.test(v)?'':'A Google client ID ends in .apps.googleusercontent.com.'});
  connField(box,'cn-gsecret', c.google_secret_set?'Replace Google client secret':'Google client secret (optional)',{type:'password', ac:'off',
    help:c.google_secret_set?'Saved. Leave empty to keep it.':'Only if Google asks for one. It is kept in this PC’s credential store.'});
  connField(box,'cn-mclient','Microsoft application (client) ID',{value:c.microsoft_client||'', ph:'1234abcd-12ab-34cd-56ef-1234567890ab',
    check:v=>!v||/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(v)?'':'It looks like 1234abcd-12ab-34cd-56ef-1234567890ab.'});
  const w=document.createElement('div'); w.className='cnfield';
  const l=document.createElement('label'); l.htmlFor='cn-mtenant'; l.className='cnsellab'; l.textContent='Microsoft accounts';
  const s=document.createElement('select'); s.id='cn-mtenant';
  [['common','Personal, work and school'],['consumers','Personal only (Outlook.com, Hotmail)'],['organizations','Work and school only']].forEach(([v,t])=>{ const o=document.createElement('option'); o.value=v; o.textContent=t; s.append(o); });
  s.value=c.microsoft_tenant||'common'; w.append(l,s); box.append(w);
  const n=document.createElement('small'); n.className='fieldnote'; n.id='cnSignAppsNote'; n.setAttribute('role','status');
  const save=connBtn('Save Sign-In Apps', signinAppsSave, 'cnsignappsave'); box.append(n, save); }
async function signinAppsSave(){ const v=id=>{ const i=$(id); return i?i.value.trim():''; }, n=$('cnSignAppsNote');
  const bad=['cn-gclient','cn-mclient'].map($).filter(i=>i && !connCheckOne(i));
  if(bad.length){ n.textContent='Fix the field marked above first.'; n.className='fieldnote bad'; return; }
  const body={google_client:v('cn-gclient'), microsoft_client:v('cn-mclient'), microsoft_tenant:v('cn-mtenant')||'common'};
  const sec=$('cn-gsecret'); if(sec && sec.value.trim()) body.google_secret=sec.value.trim();
  const r=await connApi('/connect/signin/apps', body);
  if(sec) sec.value='';
  if(!r || !r.ok){ n.textContent=(r&&r.error)||'That didn’t save.'; n.className='fieldnote bad'; return; }
  if(CONN.st) CONN.st.signin={providers:r.providers, clients:r.clients, flow:r.flow};
  showToast('Sign-in apps saved.','good'); connForm(); }

// ---- a signed-in connection's row and its edit form ----
function signinDisconnect(c, b){
  if(!b.dataset.sure){ b.dataset.sure='1'; b.textContent='Disconnect? Press Again'; b.classList.add('danger');
    setTimeout(()=>{ if(b.isConnected){ delete b.dataset.sure; b.textContent='Disconnect'; b.classList.remove('danger'); } },5000); return; }
  b.disabled=true;
  connApi('/connect/remove',{id:c.id}).then(r=>{
    if(!setupOk(r)){ b.disabled=false; showToast((r&&r.error)||'I couldn’t disconnect it just now.','warn'); return; }
    showToast(`Disconnected ${c.name}.`+(r.note?' '+r.note:''), r.note?'warn':'good');
    if(CONN.edit && CONN.edit.id===c.id) connPanel(false);
    connLoad(); }); }
{ const base=connRow; connRow=function(c){ const r=base.apply(this, arguments); const s=c&&c.signin; if(!s) return r;
    const k=r.querySelector('.cnkind'); if(k) k.textContent=(CONN_KIND[c.kind]||c.kind)+' · '+(s.name||'')+(s.account?' · '+s.account:'');
    const rm=r.querySelector('.cnrm'); if(rm){ rm.textContent='Disconnect'; rm.onclick=e=>signinDisconnect(c, e.currentTarget); }
    const last=r.querySelector('.cnlast');
    if(s.needs_signin){ if(last){ last.className='foot cnlast bad'; last.textContent=`${s.name} no longer accepts Luke’s sign-in. Sign in again to use it.`; }
      const btns=r.querySelector('.cnbtns');
      if(btns && (signinSt().providers[s.provider]||{}).ready){ const a=connBtn('Sign In Again', async ()=>{ const x=await signinStart(s.provider, [c.kind]); if(x && x.ok) showToast(`Sign in on the ${s.name} page that opened in your browser.`,'good'); }, 'cnsignagain'); btns.prepend(a); } }
    const foot=document.createElement('small'); foot.className='foot cnsignrow'; foot.textContent=SIGNIN_READS[c.kind]||''; if(last) last.after(foot);
    return r; }; }
{ const base=connForm; connForm=function(){ const r=base.apply(this, arguments); const e=CONN.edit;
    if(e && e.signin){ const f=$('cnForm'), cfg=e.cfg||{}; f.textContent='';
      connField(f,'cn-name','Name',{value:e.name||'', help:'What Luke calls it.'});
      const who=document.createElement('div'); who.className='cnfield cnsignwho'; who.append(mcsLine('cnfoundhelp',`Signed in to ${e.signin.name} as ${e.signin.account||'your account'}.`)); f.append(who);
      if(e.kind==='mail'){ connArea(f,'cn-block','Never show mail from',(cfg.block||[]).join('\n'),'One per line: an address, @domain or a word. Never read.','e.g. @newsletters.example');
        connField(f,'cn-age','Only mail from the last N days',{value:cfg.max_age_days?String(cfg.max_age_days):'', mode:'numeric', ph:'Any age', help:'Leave empty for any age.', check:CHK.age}); } }
    else signinBlock();
    return r; }; }
{ const base=connBody; connBody=function(){ const b=base.apply(this, arguments); const e=CONN.edit;
    if(e && e.signin){ const lines=id=>connSplit($(id)?$(id).value:'', /\r?\n/), v=$('cn-age');
      b.cfg=e.kind==='mail'?{block:lines('cn-block'), max_age_days:v&&v.value.trim()?+v.value.trim():0}:{}; delete b.secret; }
    return b; }; }
// Outlook.com takes no password: when its address is typed and Microsoft sign-in is set up, offer it right there.
{ const base=connDiscover; connDiscover=async function(){ const r=await base.apply(this, arguments); const box=$('cnFound');
    const p=box&&box.dataset.provider, want=p==='outlook'?'microsoft':p==='gmail'?'google':'';
    if(want && signinReady().includes(want) && !box.querySelector('.cnsignbtn')){
      const b=connBtn('Sign In With '+SIGNIN_NAME[want]+' Instead', ()=>signinStart(want, ['mail']), 'cnsignbtn cnapppw'); b.dataset.provider=want; box.append(b); }
    return r; }; }
