// ---------- Settings › Connections › Connect a Service (1.3.1; server: luke_connect_mcp_remote.py, /connect/remote/*) ----------
// Hosted MCP servers that need no app registered first (Notion, Linear, Sentry…), one Connect button each, plus "Other"
// for a pasted https address. Connect asks the server to start the sign-in: it finds the service's sign-in page, opens
// it in the browser and waits for the answer on 127.0.0.1; the page only polls /connect/remote/job and shows how far it
// got. No token ever reaches the page. A hosted connection's row gets Disconnect (tokens revoked and forgotten) or,
// once signed out, Sign In Again. Its address can't be edited: only its name and what it's for.
const SVC={jobs:{}, timer:0};
SVC.busy=()=>Object.values(SVC.jobs).some(j=>j && /^(starting|waiting|finishing)$/.test(j.state||''));
const SVC_SAY={starting:'Finding its sign-in page…', waiting:'Sign in on the page that opened in your browser. Luke waits five minutes.',
  finishing:'Finishing the sign-in…', done:'Connected.', cancelled:'Stopped.'};
const SVC_NOTE='Hosted services that need only a sign-in. Luke reads them; nothing is sent or changed.';
const SVC_REST='Connect opens its sign-in page in your browser. Luke only reads it.', SVC_REST_DONE='Find it under Your connections, where you can switch it off.';
const svcHost=u=>{ try{ return new URL(u).host.replace(/^www\./,''); }catch(e){ return ''; } };

function svcBlock(){ let box=$('cnSvc'); if(box) return box;
  const add=document.querySelector('#secConnections .cnadd'); if(!add) return null;
  const lab=document.createElement('div'); lab.className='advlbl'; lab.id='cnSvcLbl'; lab.textContent='Connect a service'; lab.dataset.kw='notion linear sentry jira hosted mcp sign in';
  // its one-line description, as every list heading in Settings has (43-setup-help.js), hidden with it
  const note=document.createElement('small'); note.className='foot shelp advhelp'; note.id='cnSvcNote'; note.textContent=SVC_NOTE;
  box=document.createElement('div'); box.className='list'; box.id='cnSvc'; box.setAttribute('aria-labelledby','cnSvcLbl'); box.setAttribute('aria-describedby','cnSvcNote');
  add.before(lab, note, box); return box; }
function svcRender(st){ const box=svcBlock(); if(!box) return;
  const list=(st&&st.services)||[]; box.textContent='';
  const lab=$('cnSvcLbl'), note=$('cnSvcNote'); if(lab) lab.hidden=!list.length; if(note) note.hidden=!list.length; box.hidden=!list.length; if(!list.length) return;
  list.forEach(s=>box.append(svcRow(s)));
  box.append(svcOther());
  Object.keys(SVC.jobs).forEach(svcShow); }           // a sign-in under way keeps its line through a re-render
// A row's footnote is its status line during a sign-in; at rest it carries the row's description (`rest`), so every
// Settings row keeps a one-line note (the setup help suite's rule).
function svcStatus(key, rest){ const st=document.createElement('small'); st.className='foot cnsvcst'; st.id='cnSvcSt-'+key; st.setAttribute('aria-live','polite');
  if(rest){ st.dataset.rest=rest; st.textContent=rest; }
  const ctl=document.createElement('div'); ctl.className='cnsvcctl'; ctl.id='cnSvcCtl-'+key; return [st, ctl]; }
function svcRow(s){ const r=document.createElement('div'); r.className='set cnsvc'; r.dataset.svc=s.id;
  const head=document.createElement('div'); head.className='cnsvchead';
  const nm=document.createElement('div'); nm.className='cnnm';
  const b=document.createElement('span'); b.className='cnname'; b.textContent=s.name;
  const k=document.createElement('span'); k.className='cnkind'; k.textContent=s.reads||''; nm.append(b,k); head.append(nm);
  if(s.conn){ const d=document.createElement('span'); d.className='cnsvcdone'; d.textContent='Connected'; head.append(d); }
  else { const go=connBtn('Connect', ()=>svcConnect(s.id, {url:s.url, name:s.name, about:s.about||''}), 'cnsvcgo');
    go.setAttribute('aria-label','Connect '+s.name); head.append(go); }
  r.append(head, ...svcStatus(s.id, s.conn?SVC_REST_DONE:SVC_REST)); return r; }
function svcOther(){ const r=document.createElement('div'); r.className='set cnsvc cnsvcother'; r.dataset.svc='other';
  const f=document.createElement('div'); f.className='cnsvcurl';
  const i=document.createElement('input'); i.id='cnSvcUrl'; i.type='url'; i.spellcheck=false; i.autocomplete='off'; i.maxLength=800;
  i.placeholder='https://mcp.example.com/mcp'; i.setAttribute('aria-label','Other: a hosted MCP server’s address'); i.setAttribute('aria-describedby','cnSvcUrlNote');
  if(SVC.otherUrl) i.value=SVC.otherUrl;
  i.addEventListener('input',()=>{ SVC.otherUrl=i.value; });
  i.onkeydown=e=>{ if(e.key==='Enter'){ e.preventDefault(); e.stopPropagation(); svcOtherGo(); } };
  const lab=document.createElement('span'); lab.className='cnname'; lab.textContent='Other';
  const go=connBtn('Connect', svcOtherGo, 'cnsvcgo'); go.setAttribute('aria-label','Connect the server at this address');
  f.append(i, go);
  const n=document.createElement('small'); n.className='foot'; n.id='cnSvcUrlNote'; n.textContent='Paste a hosted MCP server’s address. Luke signs you in through your browser.';
  r.append(lab, f, n, ...svcStatus('other')); return r; }
function svcOtherGo(){ const i=$('cnSvcUrl'); const v=(i&&i.value||'').trim();
  if(!/^https:\/\/[^\s/?#]+[^\s]*$/i.test(v)){ svcSay('other', v?'The address must start with https://.':'Paste the server’s address first.', 'bad');
    if(i){ i.setAttribute('aria-invalid','true'); try{ i.focus(); }catch(e){} } return; }
  if(i) i.setAttribute('aria-invalid','false');
  svcConnect('other', {url:v, name:'', about:''}); }
function svcSay(key, text, cls){ const st=$('cnSvcSt-'+key); if(!st) return; st.textContent=text||st.dataset.rest||''; st.className='foot cnsvcst'+(text&&cls?' '+cls:''); }

// One sign-in per key ('notion', 'other', or 'c:<connection id>' for Sign In Again), polled until it ends.
async function svcConnect(key, body){ if(SVC.jobs[key] && /^(starting|waiting|finishing)$/.test(SVC.jobs[key].state)) return;
  SVC.jobs[key]={state:'starting'}; svcShow(key);
  const r=await connApi('/connect/remote/start', body);
  if(!r || !r.ok || !r.job){ SVC.jobs[key]={state:'failed', error:(r&&r.error)||'That didn’t start.'}; svcShow(key); return; }
  SVC.jobs[key]={state:'starting', job:r.job}; svcPoll(key, Date.now()); }
async function svcPoll(key, t0){ const j=SVC.jobs[key]; if(!j || !j.job) return;
  const r=await connApi('/connect/remote/job', {job:j.job});
  if(SVC.jobs[key]!==j) return;
  if(r && r.ok && r.state){ Object.assign(j, {state:r.state, error:r.error||'', auth_url:r.auth_url||'', test:r.test||'', conn:r.conn||null}); }
  else if(r && r.error && !r._down){ Object.assign(j, {state:'failed', error:r.error}); }
  svcShow(key);
  if(j.state==='done'){ const nm=(j.conn&&j.conn.name)||'The service'; showToast(`${nm}: ${j.test||'connected'}`,'good');
    delete SVC.jobs[key]; connLoad(); return; }
  if(/^(starting|waiting|finishing)$/.test(j.state) && Date.now()-t0<6.5*60000) setTimeout(()=>svcPoll(key, t0), 1000);
  else if(/^(starting|waiting|finishing)$/.test(j.state)){ j.state='failed'; j.error='No answer from the sign-in. Try again.'; svcShow(key); } }
function svcShow(key){ const j=SVC.jobs[key]; const ctl=$('cnSvcCtl-'+key); if(ctl) ctl.textContent='';
  const row=document.querySelector(`.cnsvc[data-svc="${key}"], .cnconn[data-id="${key.slice(2)}"]`);
  const go=row&&row.querySelector('.cnsvcgo, .cnsignin'); const run=!!(j && /^(starting|waiting|finishing)$/.test(j.state));
  if(go) go.disabled=run;
  if(row) row.setAttribute('aria-busy', run?'true':'false');
  if(!j){ svcSay(key,''); return; }
  svcSay(key, j.state==='failed'?(j.error||'That didn’t work.'):(SVC_SAY[j.state]||''), j.state==='failed'?'bad':j.state==='done'?'ok':'');
  if(!ctl) return;
  if(j.state==='waiting' && /^https:\/\//i.test(j.auth_url||'')){ ctl.append(connBtn('Open the Sign-In Page', ()=>connOpenLink(j.auth_url), 'cnsvcopen')); }
  if(run && j.job){ ctl.append(connBtn('Cancel', async()=>{ await connApi('/connect/remote/cancel', {job:j.job}); j.state='cancelled'; svcShow(key); }, 'cnsvccancel')); } }

// ---- a hosted connection in "Your connections" ----
{ const base=connRow; connRow=function(c){ const r=base.apply(this, arguments); if(!c || !c.remote) return r;
    const k=r.querySelector('.cnkind'); if(k) k.textContent='Hosted service · '+svcHost((c.cfg||{}).url||'');
    const btns=r.querySelector('.cnbtns'); const key='c:'+c.id;
    if(c.auth && c.signed_in===false){ const last=r.querySelector('.cnlast'); if(last){ last.className='foot cnlast bad'; last.textContent='Signed out. Sign in again to use it.'; }
      const si=connBtn('Sign In Again', ()=>svcConnect(key, {id:c.id}), 'cnsignin'); if(btns) btns.prepend(si); }
    else if(c.auth){ const dc=connBtn('Disconnect', e=>svcDisconnect(c, e.currentTarget), 'cndisc'); const rm=btns&&btns.querySelector('.cnrm'); if(rm) rm.before(dc); else if(btns) btns.append(dc); }
    const [st, ctl]=svcStatus(key); const after=btns||r.lastChild; after.after(st, ctl);
    setTimeout(()=>svcShow(key), 0); return r; }; }
async function svcDisconnect(c, b){
  if(!b.dataset.sure){ b.dataset.sure='1'; b.textContent='Disconnect? Press Again'; b.classList.add('danger');
    setTimeout(()=>{ if(b.isConnected){ delete b.dataset.sure; b.textContent='Disconnect'; b.classList.remove('danger'); } },5000); return; }
  b.disabled=true; const r=await connApi('/connect/remote/disconnect', {id:c.id});
  if(!setupOk(r)){ b.disabled=false; showToast((r&&r.error)||'I couldn’t sign it out just now.','warn'); return; }
  showToast(`Signed out of ${c.name}.`+(r.revoked?' The service has forgotten Luke’s sign-in.':' Luke has forgotten its sign-in.'),'good');
  connLoad(); }
// Editing one: its address is shown, never editable; only the name and what it's for are saved.
{ const base=connForm; connForm=function(){ const r=base.apply(this, arguments); const e=CONN.edit;
    if(CONN.kind==='mcp' && e && e.remote){ const cmd=$('cn-cmd'); const w=cmd&&cmd.closest('.cnfield');
      if(w){ const a=document.createElement('div'); a.className='cnfield cnsvcaddr'; const l=document.createElement('span'); l.className='cnsellab'; l.textContent='Address';
        const code=document.createElement('code'); code.textContent=(e.cfg||{}).url||''; a.append(l, code); w.replaceWith(a); } }
    return r; }; }
{ const base=connBody; connBody=function(){ const b=base.apply(this, arguments); const e=CONN.edit;
    if(b.kind==='mcp' && e && e.remote){ b.cfg={about:b.cfg.about||''}; delete b.secret; } return b; }; }
{ const base=connRender; connRender=function(){ const r=base.apply(this, arguments); try{ svcRender(CONN.st); }catch(e){ console.warn('LUKE services:', e); } return r; }; }
