// ---------- Settings › Connections: email from just the address, a calendar from one pasted link (1.3.1) ----------
// Roadmap items 31 and 32. Server: POST /connect/discover {address} (luke_mail_discover.py: the provider table, Mozilla's
// ISPDB, the domain's own autoconfig, MX and SRV; only the domain leaves the PC) and POST /connect/callink {url}
// (luke_connect_cal.check_link: the provider, where to find the right link, one read now; nothing is saved).
// What is found only fills the form's fields: nothing is saved and no password is sent until Save & Test, and a field
// the user has typed in himself is never overwritten. Provider pages open in a new tab (noopener), https only.
const MAILSET={addr:'', auto:{}, seq:0};
const CAL_WHERE=[['Google','https://calendar.google.com/calendar/r/settings'],
  ['Outlook','https://support.microsoft.com/en-us/office/share-your-calendar-in-outlook-com-7ecef8ae-139c-40d9-bae2-a23977ee58d5'],
  ['iCloud','https://support.apple.com/guide/icloud/share-a-calendar-mm6b1a9479/icloud']];
const ADDR_RE=/^[^\s@<>"]+@[^\s@<>"]+\.[^\s@<>".]{2,}$/;
const TLS_WORD={ssl:'SSL/TLS', starttls:'STARTTLS', none:'no encryption'};
function connOpenLink(url){ if(/^https:\/\/[^\s]+$/i.test(url||'')) window.open(url,'_blank','noopener'); }
const connLong=(p,b)=>Promise.race([setupApi(p,b), new Promise(r=>setTimeout(()=>r({ok:false, error:'No answer after half a minute. Fill in the server yourself.'}),30000))]);
function mcsLine(cls, text){ const s=document.createElement('small'); s.className='foot '+cls; s.textContent=text; return s; }

// ---- email: the address field and what it finds ----
function connAddrField(f){ MAILSET.addr=''; MAILSET.auto={};
  const i=connField(f,'cn-addr','Email address',{type:'email', ac:'email', ph:'you@example.com', mode:'email',
    help:'Type it and Luke finds the server for you. Only the part after the @ is looked up.'});
  const box=document.createElement('div'); box.className='cnfound'; box.id='cnFound'; box.hidden=true; box.setAttribute('aria-live','polite');
  i.closest('.cnfield').after(box);
  i.addEventListener('change',()=>connDiscover());
  i.addEventListener('blur',()=>connDiscover());
  i.addEventListener('keydown',ev=>{ if(ev.key==='Enter'){ ev.preventDefault(); ev.stopPropagation(); connDiscover(); } }); }
// A field is filled only while it is empty or still holds what Luke put there last time.
function mcsFill(id, v){ const i=$(id); if(!i || v==null) return; const cur=i.value.trim(), was=MAILSET.auto[id];
  if(cur && cur!==was && !(id==='cn-port' && /^(993|143)$/.test(cur))) return;
  i.value=String(v); MAILSET.auto[id]=String(v);
  try{ i.dispatchEvent(new Event('input',{bubbles:true})); }catch(e){}
  if(i._check) connCheckOne(i); }
async function connDiscover(){ const i=$('cn-addr'), box=$('cnFound'); if(!i||!box) return;
  const v=i.value.trim(); if(!v || v===MAILSET.addr) return;
  if(!ADDR_RE.test(v)){ box.hidden=false; box.textContent=''; box.append(mcsLine('cnfoundst bad','That doesn’t look like an email address.')); return; }
  MAILSET.addr=v; const my=++MAILSET.seq;
  box.hidden=false; box.textContent=''; box.setAttribute('aria-busy','true'); box.append(mcsLine('cnfoundst','Looking up your mail server…'));
  const r=await connLong('/connect/discover',{address:v});
  if(my!==MAILSET.seq || !box.isConnected) return;
  box.removeAttribute('aria-busy'); box.textContent='';
  if(!r || !r.ok){ box.append(mcsLine('cnfoundst bad',(r&&r.error)||'I couldn’t look that up just now. Fill in the server below.')); MAILSET.addr=''; return; }
  mcsFill('cn-host', r.host); mcsFill('cn-port', r.port); mcsFill('cn-user', r.user);
  const s=$('cn-tls'); if(s && r.tls && (!MAILSET.auto['cn-tls'] || s.value===MAILSET.auto['cn-tls'] || s.value==='ssl')){ s.value=r.tls; MAILSET.auto['cn-tls']=r.tls; }
  const nm=$('cn-name'); if(nm && !nm.value.trim() && r.name){ nm.value=r.name; MAILSET.auto['cn-name']=r.name; try{ nm.dispatchEvent(new Event('input',{bubbles:true})); }catch(e){} }
  box.dataset.provider=r.provider||''; box.dataset.source=r.source||'';
  const head=(r.name?r.name+': ':'')+`${r.host}, port ${r.port}, ${TLS_WORD[r.tls]||r.tls}.`;
  box.append(mcsLine('cnfoundst '+(r.password_ok===false?'warn':'ok'), head+(r.note?' '+r.note:'')));
  (r.help||[]).slice(0,2).forEach(t=>box.append(mcsLine('cnfoundhelp', t)));
  if(r.app_password_url && r.password_ok!==false){ const b=connBtn(r.provider==='proton'?'Get Proton Mail Bridge':'Open the App Password Page', ()=>connOpenLink(r.app_password_url), 'cnapppw');
    b.dataset.url=r.app_password_url; box.append(b); } }

// ---- calendar: where to find the link, and the pasted link checked at once ----
function connCalHook(box){ const i=$('cn-url'); if(!i) return;
  const where=document.createElement('div'); where.className='cnwhere'; where.id='cnCalWhere';
  const lab=document.createElement('span'); lab.textContent='Where to find it:'; where.append(lab);
  CAL_WHERE.forEach(([n,u])=>{ const b=connBtn(n, ()=>connOpenLink(u), 'cnwherebtn'); b.dataset.url=u; b.setAttribute('aria-label',`Where to find the ${n} calendar link (opens a new tab)`); where.append(b); });
  i.closest('.cnfield').before(where);
  const res=document.createElement('div'); res.className='cnfound'; res.id='cnCalFound'; res.hidden=true; res.setAttribute('aria-live','polite');
  i.closest('.cnfield').after(res);
  CONN.calLast='';
  i.addEventListener('paste',()=>setTimeout(()=>connCalCheck(),0));
  i.addEventListener('change',()=>connCalCheck()); }
async function connCalCheck(){ const i=$('cn-url'), res=$('cnCalFound'); if(!i||!res) return;
  const v=i.value.trim(); if(!v || v===CONN.calLast) return;
  if(!connCheckOne(i)) { res.hidden=true; return; }
  CONN.calLast=v; const my=++MAILSET.seq;
  res.hidden=false; res.textContent=''; res.setAttribute('aria-busy','true'); res.append(mcsLine('cnfoundst','Reading the calendar now…'));
  const r=await connLong('/connect/callink',{url:v});
  if(my!==MAILSET.seq || !res.isConnected) return;
  res.removeAttribute('aria-busy'); res.textContent=''; res.dataset.provider=(r&&r.provider)||'';
  if(!r){ res.append(mcsLine('cnfoundst bad','I couldn’t check it just now. Save & Test tries again.')); CONN.calLast=''; return; }
  const who=(r.name||'Calendar link')+(r.secret?' (secret address)':'');
  if(!r.ok){ res.append(mcsLine('cnfoundst bad', who+': '+(r.error||'that didn’t work.'))); CONN.calLast='';
    if(r.where) res.append(mcsLine('cnfoundhelp','Where to find it: '+r.where));
    if(r.help_url){ const b=connBtn('Show Me Where', ()=>connOpenLink(r.help_url), 'cnapppw'); b.dataset.url=r.help_url; res.append(b); }
    return; }
  res.append(mcsLine('cnfoundst ok', who+': '+(r.test||'it reads.')));
  if(r.note) res.append(mcsLine('cnfoundhelp', r.note));
  const nm=$('cn-name'); if(nm && !nm.value.trim() && r.name && r.provider!=='ics'){ nm.value=r.name; try{ nm.dispatchEvent(new Event('input',{bubbles:true})); }catch(e){} } }

// Today's "Getting set up" card (56-setup-check.js) opens the Add panel at one kind, ready to type.
function connAddKind(kind){ try{ openDrawer(true); }catch(e){}
  const go=()=>{ if(!CONN.on){ showToast('Connections need a newer Luke server.','warn'); return; }
    const nav=$('navConnections'); if(nav) nav.click();
    CONN.edit=null; CONN.kind=kind;
    if($('cnPanel').hidden) connPanel(true); else connPanelFill();
    setTimeout(()=>{ const f=$(kind==='mail'?'cn-addr':'cn-url'); if(f) try{ f.focus({preventScroll:true}); f.scrollIntoView({block:'center'}); }catch(e){} },120); };
  if(CONN.on) setTimeout(go,60); else connLoad().then(()=>setTimeout(go,60)); }
