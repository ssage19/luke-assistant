// ---------- "Connect my phone": Tailscale set up for you (1.3.1, roadmap 30 and the phone part of 33) ----------
// One guided flow, in the wizard's Phone step (#wzTs) and in Settings › Phones (#phoneTs): Tailscale on this PC,
// signed in, HTTPS on, Luke shared on the tailnet, then the phone itself, ending in the pairing QR code. Each step is
// read back from /setup/tailscale/state (luke_tailscale.py) every 3 s while the flow is in view and ticks itself off;
// nothing is polled while it is hidden. Install and Share run only on his press (the press is the yes; the server
// also wants {yes:true}). "Luke, connect my phone" opens it: the model writes [[do: guide | phone]] (19-commands.js).
const TS={st:null, timer:0, hosts:new Map(), guided:0, said:'', dnsOpened:0, err:{}, open:false};
const TS_ORDER=['install','signin','https','serve','phone'];
const TS_TITLE={install:'Tailscale on this PC', signin:'Signed in to Tailscale', https:'Secure addresses switched on',
  serve:'Shared with your phones', phone:'Your phone'};
// What Luke says when a step ticks itself off while he is guiding by voice.
const TS_NEXT={signin:'Tailscale is installed. Next, sign in to it.', https:'You’re signed in. Next, switch on secure addresses.',
  serve:'Secure addresses are on. Next, share me with your phones.',
  phone:'I’m shared with your phones. Now install Tailscale on your phone, sign in with the same account, and pair it.'};
async function tsGet(){ const d=await setupApi('/setup/tailscale/state'); if(d && d.step){ TS.st=d; return d; } return null; }
function tsHttps(u){ return /^https:\/\/[^\s"'<>]+$/.test(String(u||'')) ? String(u) : ''; }
function tsLink(u, text){ u=tsHttps(u); return u?`<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(text)}</a>`:''; }
function tsJob(kind){ const j=TS.st&&TS.st.jobs&&TS.st.jobs[kind]; return j||null; }
// One step's words and buttons. The step in progress gets its actions; done ones a tick; later ones only their title.
function tsStepHtml(step, st, where){ const i=TS_ORDER.indexOf(step), now=TS_ORDER.indexOf(st.step), state=i<now?'done':i===now?'now':'later';
  let sub='', acts='';
  const run=j=>j&&j.state==='running', fail=j=>j&&j.state==='error'?`<p class="tserr" role="alert">${esc(j.error)}</p>`:'';
  if(step==='install'){
    if(state==='done') sub='Installed.';
    else if(state==='now'){ const j=tsJob('install'), ins=st.install||{};
      if(run(j)){ sub='Installing… Your PC may ask for permission; allow it.'; }
      else if(ins.how==='manual' && (ins.commands||[]).length){ sub='Run these in a terminal, then come back here:'; acts=`<div class="tscmds">${ins.commands.map(c=>`<code>${esc(c)}</code>`).join('')}</div>`; }
      else if(ins.how==='manual'){ sub='Download Tailscale from its site and install it, then come back here.'; acts='<button type="button" class="askbtn" data-ts="download">Open the Download Page</button>'; }
      else { sub='Tailscale is a free private network between your own devices. Your PC will ask for permission to install it.'; acts='<button type="button" class="askbtn" data-ts="install">Install Tailscale</button>'; }
      sub+=fail(j); } }
  else if(step==='signin'){
    if(state==='done') sub=st.account?`Signed in as ${esc(st.account)}.`:'Signed in.';
    else if(state==='now'){ const j=tsJob('login');
      if(st.problem==='stopped'||st.problem==='in_use'){ sub=esc(st.problem_text); acts='<button type="button" class="prev" data-ts="recheck">Check Again</button>'; }
      else if(st.problem==='approve'){ sub=esc(st.problem_text); acts='<button type="button" class="askbtn" data-ts="machines">Open the Admin Page</button>'; }
      else if(run(j)){ sub='Finish signing in in your browser. I’ll notice when you’re done.'+(j.url?' '+tsLink(j.url,'Open the sign-in page'):''); }
      else { sub='Sign in to Tailscale in your browser. Use an account you can also sign in with on your phone.'; acts='<button type="button" class="askbtn" data-ts="signin">Sign In</button>'; }
      if(st.needs_operator && st.operator_cmd){ sub+=`<p class="tsnote">Once, in a terminal, so Luke can use Tailscale without asking for a password:</p><div class="tscmds"><code>${esc(st.operator_cmd)}</code></div>`; }
      sub+=fail(j); } }
  else if(step==='https'){
    if(state==='done') sub='On.';
    else if(state==='now'){ sub=(st.magicdns?'':'Switch on MagicDNS, then ')+(st.magicdns?'P':'p')+'ress Enable HTTPS on Tailscale’s DNS page. I’ll notice when it’s on.'+
        '<p class="tsnote">This lists this PC’s Tailscale name in a public log of secure certificates.</p>';
      acts=`<button type="button" class="askbtn" data-ts="dns">${TS.dnsOpened?'Open the DNS Page Again':'Open the DNS Page'}</button>`;
      if(TS.dnsOpened) sub='<span class="tswait">Waiting for HTTPS to be on…</span> '+sub; } }
  else if(step==='serve'){
    if(state==='done') sub=`Your phones reach Luke at <span class="tsaddr">${esc(st.address||'')}</span>.`;
    else if(state==='now'){ const j=tsJob('serve');
      if(st.port_taken){ sub='Tailscale on this PC already shares something else at its secure address. Luke won’t replace it.'; }
      else if(run(j)){ sub='Sharing…'+(j.url?' Switch HTTPS on: '+tsLink(j.url,'open the page'):''); }
      else { sub='Luke’s phone address is shared on your own Tailscale network only, never the internet.'; acts='<button type="button" class="askbtn" data-ts="serve">Share With My Phones</button>'; }
      sub+=fail(j); } }
  else if(step==='phone'){
    if(state==='now'){ const s=st.store||{};
      sub=`Install Tailscale on your phone (${tsLink(s.ios,'App Store')} · ${tsLink(s.android,'Google Play')}) and sign in with the same account`+
        (st.account?` (${esc(st.account)})`:'')+'. Then show the pairing code and scan it with the phone’s camera.';
      acts='<button type="button" class="askbtn" data-ts="pair">Show the Pairing Code</button>'; } }
  const mark=state==='done'?'<span class="tsmark done" aria-hidden="true">✓</span>':`<span class="tsmark" aria-hidden="true">${i+1}</span>`;
  const said=state==='done'?', done':state==='now'?', to do now':'';
  return `<li class="tsstep ${state}" data-step="${step}"${state==='now'?' aria-current="step"':''}>${mark}<div class="tsbody"><div class="tstitle">${esc(TS_TITLE[step])}<span class="visually-hidden">${said}</span></div>`+
    (sub?`<div class="tssub">${sub}</div>`:'')+(acts?`<div class="tsacts">${acts}</div>`:'')+'</div></li>'; }
function tsRender(){ const st=TS.st; for(const [el, h] of TS.hosts){ if(!el.isConnected) { TS.hosts.delete(el); continue; }
    if(!st){ el.innerHTML='<p class="foot">Checking Tailscale…</p>'; continue; }
    const key=JSON.stringify([st.step, st.problem, st.needs_operator, st.account, st.address, st.port_taken, st.magicdns, TS.dnsOpened, st.jobs, st.install&&st.install.how]);
    if(el.dataset.k===key) continue; el.dataset.k=key;
    const focused=el.contains(document.activeElement)?document.activeElement.dataset.ts:'';
    el.innerHTML=`<ol class="tssteps" aria-label="Connect your phone, step by step">${TS_ORDER.map(s=>tsStepHtml(s, st, h.where)).join('')}</ol>`;
    el.querySelectorAll('[data-ts]').forEach(b=>b.onclick=()=>tsDo(b.dataset.ts, h));
    const back=focused&&el.querySelector(`[data-ts="${focused}"]`)||(focused&&el.querySelector('.tsstep.now [data-ts]')); if(back) try{ back.focus({preventScroll:true}); }catch(e){} }
  tsSummary(); }
async function tsDo(what, h){
  if(what==='install'){ const r=await setupApi('/setup/tailscale/install',{yes:true}); if(r&&r.manual&&TS.st){ TS.st.install={how:'manual', download:r.download, commands:r.commands||[]}; } else if(r&&!r.ok&&r.error) showToast(r.error,'warn'); }
  else if(what==='signin'){ const r=await setupApi('/setup/tailscale/login',{}); if(r&&!r.ok&&r.error) showToast(r.error,'warn'); }
  else if(what==='dns'){ const r=await setupApi('/setup/tailscale/open',{what:'admin_dns'}); TS.dnsOpened=Date.now(); if(r&&!r.ok) showToast('Open login.tailscale.com/admin/dns in your browser.','warn'); }
  else if(what==='machines'||what==='download'){ await setupApi('/setup/tailscale/open',{what}); }
  else if(what==='serve'){ const r=await setupApi('/setup/tailscale/serve',{yes:true}); if(r&&!r.ok&&r.error) showToast(r.error,'warn'); }
  else if(what==='pair'){ try{ h.pair(); }catch(e){ console.warn('LUKE connect phone:',e); } return; }
  await tsPoll(true); }
// A host is the flow's box in the wizard or in Settings; it is watched only while it can be seen.
function tsSeen(el){ if(!el||!el.isConnected||document.hidden||el.hidden) return false; if(el.closest('#drawer') && !$('drawer').classList.contains('open')) return false; return el.getClientRects().length>0; }
function tsMount(el, where, pair){ if(!el) return; el.hidden=false; TS.hosts.set(el,{where, pair}); tsRender(); tsPoll(true); }
async function tsPoll(now){ clearTimeout(TS.timer); const any=[...TS.hosts.keys()].some(tsSeen);
  if(!any && !now) return;
  const was=TS.st&&TS.st.step, st=await tsGet(); if(!st){ tsRender(); return; }
  if(was && st.step!==was) tsStepped(was, st.step);
  tsRender();
  if([...TS.hosts.keys()].some(tsSeen)) TS.timer=setTimeout(()=>tsPoll(false), 3000); }
// A step ticked itself off. While he is being guided by voice (opened by "connect my phone" in the last 30 minutes),
// Luke says what comes next, once per step.
async function tsStepped(from, to){ if(TS_ORDER.indexOf(to)<=TS_ORDER.indexOf(from)) return;
  for(const el of TS.hosts.keys()){ const li=el.querySelector(`.tsstep[data-step="${from}"]`); if(li) try{ pulse(li); }catch(e){} }
  if(to!=='https') TS.dnsOpened=0;
  if(!TS.guided || Date.now()-TS.guided>30*60000 || TS.said===to || !TS_NEXT[to]) return;
  TS.said=to; await whenQuiet(8000); localReply('', TS_NEXT[to], true); }
// Settings › Phones: one line saying where things stand, and Connect My Phone opening the steps.
function tsSummary(){ const s=$('tsSum'), b=$('tsOpen'), st=TS.st; if(!s||!b) return;
  b.textContent=TS.open?'Hide Steps':st&&st.step==='phone'?'Show Steps':'Connect My Phone'; b.setAttribute('aria-expanded', TS.open?'true':'false');
  if(!st){ s.textContent='Phones reach Luke through Tailscale, a free private network.'; return; }
  s.textContent=st.problem_text && st.step==='signin' ? st.problem_text :
    ({install:'Tailscale isn’t on this PC yet.', signin:'Tailscale is installed but not signed in.', https:'Tailscale needs secure addresses switched on.',
      serve:'Luke isn’t shared with your phones yet.', phone:'Ready: phones reach Luke at '+(st.address||'')+'.'})[st.step]||''; }
function tsSettingsOpen(on){ const box=$('phoneTs'); if(!box) return; TS.open=on!==undefined?!!on:!TS.open; box.hidden=!TS.open;
  if(TS.open) tsMount(box,'settings',()=>{ try{ phonePair(); const c=$('phoneCode'); if(c) setTimeout(()=>c.scrollIntoView({block:'nearest'}),60); }catch(e){} });
  tsSummary(); }
// The flow opened where he can see it: the wizard's Phone step while the wizard is open, else Settings › Phones with
// the steps shown. Used by the voice (guideOpen) and by Today's Getting set up card (56-setup-check.js).
function phoneConnectStart(){
  if(typeof WIZ!=='undefined' && WIZ.open && !WIZ.sheet){ try{ wizShow('phone',1); }catch(e){} return 'wizard'; }
  try{ if(innerWidth<900) showView('luke'); }catch(e){}
  openDrawer(true); tsSettingsOpen(true);
  setTimeout(()=>{ const b=document.querySelector('#setNav button[data-sec="secPhones"]'); if(b) try{ b.click(); }catch(e){}
    const r=$('tsSet'); if(r) try{ r.scrollIntoView({block:'start', behavior:quiet()?'auto':'smooth'}); }catch(e){} },80);
  return 'settings'; }
// [[do: guide | phone]]: the flow opens where he can see it; Luke then talks him through each step as it ticks off.
async function guideOpen(what){ if(String(what||'').toLowerCase()!=='phone') return false;
  TS.guided=Date.now(); TS.said='';
  if(phoneConnectStart()==='wizard') return true;
  const st=await tsGet(); if(st){ TS.said=st.step; tsRender(); } return true; }
function tsInit(){ const b=$('tsOpen'); if(b) b.onclick=()=>tsSettingsOpen();
  // the wizard's Phone step shows the flow above its Pair a Phone button
  if(typeof wizPhoneFill==='function'){ const fill=wizPhoneFill;
    wizPhoneFill=async function(){ const r=await fill.apply(this, arguments); tsMount($('wzTs'),'wizard',()=>{ const p=$('wzPair'); if(p && !p.hidden) p.click(); }); return r; }; }
  // the summary line is read when Settings opens (one read, no polling while the steps are closed)
  const dc=drawerChanged; drawerChanged=function(open, was){ dc(open, was); if(open && !was && $('tsSet')) tsGet().then(()=>{ tsSummary(); if(TS.open) tsPoll(true); }); };
  document.addEventListener('visibilitychange',()=>{ if(!document.hidden && [...TS.hosts.keys()].some(tsSeen)) tsPoll(true); }); }
try{ tsInit(); }catch(e){ console.warn('LUKE connect phone:',e); }
