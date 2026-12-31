// ---------- Settings › Connections (1.2.2, 2026-12-20; server: luke_connect.py, /connect/*) ----------
// Email (IMAP), calendars, notes folders and MCP servers the model may read from, plus the read-only status of what
// Luke is already connected to. Everything goes through setupApi (37-setup-wizard.js: the page key); a 404, no key or
// no answer in 4 s means an older server, and the section and its sidebar entry stay hidden (as Updates does).
// A stored password is never put back into a field: secret_set says one exists ("Password saved").
// The chat stream marks a reply built on a connection ({"luke":{"sources":[…]}}): see 19-commands.js (streamReply,
// send) and connActions() below, which puts every action of such a reply to you as a question first.
const CONN={st:null, on:false, kind:'', edit:null, busy:false, open:{}, timer:0};
const CONN_KIND={mail:'Email', calendar:'Calendar', notes:'Notes folder', mcp:'MCP server'};
const CONN_ICON={
  mail:'<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><rect width="20" height="16" x="2" y="4" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/></svg>',
  calendar:'<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 2v4"/><path d="M16 2v4"/><rect width="18" height="18" x="3" y="4" rx="2"/><path d="M3 10h18"/></svg>',
  notes:'<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M2 6h4"/><path d="M2 10h4"/><path d="M2 14h4"/><path d="M2 18h4"/><rect width="16" height="20" x="4" y="2" rx="2"/><path d="M16 2v20"/></svg>',
  mcp:'<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 22v-5"/><path d="M9 8V2"/><path d="M15 8V2"/><path d="M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z"/></svg>'};
const CONN_MODE_FOOT={auto:'Tools for Claude, OpenAI, Gemini, OpenRouter; for a model on this PC, Luke fetches.',
  fetch:'Luke reads what a request needs and hands it to the model. Works with any model.',
  tools:'The model decides what to look up, with read-only tools. Small models may struggle.'};
// "How?" steps for each kind (the 43-setup-help.js disclosure). A command to type is set in the code face.
const CONN_HOW={
  mail:['Type your email address first: Luke finds the server, port and security for you.',
        'Gmail: turn on 2-Step Verification, make an app password at myaccount.google.com/apppasswords, then use server imap.gmail.com, port 993.',
        'iCloud: make an app-specific password at appleid.apple.com (Sign-In and Security), then use imap.mail.me.com, port 993.',
        'Proton Mail: run Proton Mail Bridge on this PC and use the server, port and password it shows. Outlook.com no longer takes a password over IMAP.',
        'The password is kept in this PC’s credential store, never in Luke’s files.'],
  calendar:['Google Calendar: Settings › your calendar › Integrate calendar › “Secret address in iCal format”. Copy it here.',
        'Outlook: Settings › Calendar › Shared calendars › Publish a calendar, then copy the ICS link.',
        'iCloud: share the calendar as a Public Calendar and copy its webcal:// link.',
        'Fastmail, Nextcloud and other CalDAV servers: choose CalDAV, paste the server address, your user name and an app password.'],
  notes:['Type the whole path of the folder that holds your notes, such as D:\\Notes.',
        'An Obsidian vault works: use the vault’s folder.',
        'Luke reads text and Markdown files there. He never changes them.'],
  mcp:['Type the command that starts the server, as its instructions give it: npx -y @modelcontextprotocol/server-filesystem D:\\Notes',
        'Say in a few words what it is for. Luke offers it only when a request fits.',
        'After the test Luke lists its tools. Tools that say they only read are offered; tick the others only if you know they only read.']};

const connApi=(p,b)=>Promise.race([setupApi(p,b), new Promise(r=>setTimeout(()=>r({ok:false, _down:true, error:'my server did not answer'}),4000))]);
const connBtn=(label,fn,cls)=>{ const b=document.createElement('button'); b.type='button'; b.className='prev'+(cls?' '+cls:''); b.textContent=label; b.onclick=fn; return b; };
function connWhen(t){ if(!t) return ''; const d=new Date(t*1000), now=new Date();
  return d.toDateString()===now.toDateString()?hm(d):d.toLocaleDateString(undefined,{day:'numeric',month:'short'}); }

// ---- load / show ----
async function connLoad(){ const st=await connApi('/connect/state');
  if(!st || st._missing || st._down || !Array.isArray(st.connections)){ if(!CONN.on) connHide(); return null; }
  CONN.st=st; CONN.on=true; connRender(); return st; }
function connHide(){ const s=$('secConnections'), n=$('navConnections'); if(s) s.hidden=true; if(n) n.hidden=true; }
function connRender(){ const st=CONN.st; if(!st) return;
  $('secConnections').hidden=false; const nav=$('navConnections'); if(nav) nav.hidden=false;
  connPrivacy(st); connRecordLink(); connBuiltins(st); connList(st); connMode(st); }
function connPrivacy(st){ const p=$('cnPrivacy'); if(!p) return;
  p.textContent=st.leaves_pc
    ? 'Your model is in the cloud: the items Luke reads for a request go to it with that request. Choose a model on this PC (Settings › Model) to keep them here.'
    : 'Your model runs on this PC: what Luke reads from these stays here.';
  p.classList.toggle('cloud', !!st.leaves_pc); }
function connBuiltins(st){ const h=$('cnBuiltins'); if(!h) return; h.textContent='';
  (st.builtins||[]).forEach(b=>{ const r=document.createElement('div'); r.className='set cnb'; r.dataset.id=b.id||'';
    const line=document.createElement('div'); line.className='cnline';
    const dot=document.createElement('span'); dot.className='provdot'+(b.ok===true?' ok':b.ok===false?' warn':''); dot.setAttribute('aria-hidden','true');
    const nm=document.createElement('span'); nm.className='cnname'; nm.textContent=b.name||'';
    const sr=document.createElement('span'); sr.className='cnsr'; sr.textContent=b.ok===true?', connected':b.ok===false?', not set up':', unknown';
    line.append(dot,nm,sr); r.append(line);
    if(b.detail){ const d=document.createElement('small'); d.className='foot'; d.textContent=b.detail; r.append(d); }
    if(b.ok!==true && b.fix){ const f=document.createElement('small'); f.className='foot cnfix'; f.textContent=b.fix; r.append(f); }
    h.append(r); }); }
function connList(st){ const h=$('cnList'); if(!h) return;
  h.querySelectorAll('.cnconn,.cnempty').forEach(e=>e.remove());
  const list=st.connections||[];
  if(!list.length){ const e=document.createElement('div'); e.className='set cnempty';
    const s=document.createElement('small'); s.className='foot'; s.textContent='None yet. Add your email, a calendar, a notes folder or an MCP server.'; e.append(s); h.append(e); return; }
  list.forEach(c=>h.append(connRow(c))); }
function connRow(c){ const r=document.createElement('div'); r.className='set cnconn'; r.dataset.id=c.id; r.dataset.kind=c.kind;
  const head=document.createElement('div'); head.className='cnhead';
  const ic=document.createElement('span'); ic.className='cnicon'; ic.innerHTML=CONN_ICON[c.kind]||CONN_ICON.mcp;
  const nm=document.createElement('div'); nm.className='cnnm';
  const b=document.createElement('span'); b.className='cnname'; b.textContent=c.name||CONN_KIND[c.kind]||'';
  const k=document.createElement('span'); k.className='cnkind'; k.textContent=CONN_KIND[c.kind]||c.kind;
  nm.append(b,k);
  const t=document.createElement('div'); t.className='toggle'+(c.on!==false?' on':''); t.setAttribute('role','switch'); t.tabIndex=0;
  t.setAttribute('aria-checked', c.on!==false?'true':'false'); t.setAttribute('aria-label', 'Use '+(c.name||CONN_KIND[c.kind]));
  t.onclick=()=>connToggle(c, t); t.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); t.click(); } };
  head.append(ic,nm,t); r.append(head);
  const L=c.last||{}; const last=document.createElement('small'); last.className='foot cnlast'+(L.t?(L.ok?' ok':' bad'):'');
  last.textContent=L.t?(L.ok?'Checked ':'Failed ')+connWhen(L.t)+': '+(L.msg||''):'Not checked yet.'; last.setAttribute('aria-live','polite'); r.append(last);
  if(c.kind==='mail'||c.kind==='calendar') r.append(connFlags(c));
  r.append(connPolicy(c));
  const btns=document.createElement('div'); btns.className='cnbtns';
  const rb=connBtn('Test Read', ()=>connReadToggle(c, rb, rd), 'cnrb'); const rd=connReadBox(c); rb.setAttribute('aria-expanded','false'); rb.setAttribute('aria-controls', rd.id);
  btns.append(connBtn('Test', e=>connTest(c, e.currentTarget, last)), rb, connBtn('Edit', ()=>connEdit(c)));
  const rm=connBtn('Remove', e=>connRemove(c, e.currentTarget), 'cnrm'); btns.append(rm);
  if(c.kind==='mcp'){ const tools=c.tools||[], n=tools.filter(x=>x.offered).length;
    const tb=connBtn(`Tools · ${n} of ${tools.length} offered`, ()=>connTools(c, tb, box), 'cntb'); tb.setAttribute('aria-expanded', CONN.open[c.id]?'true':'false');
    const box=document.createElement('div'); box.className='cntools'; box.id='cnTools-'+c.id; box.hidden=!CONN.open[c.id]; tb.setAttribute('aria-controls', box.id);
    btns.append(tb); r.append(btns, rd, box); connToolList(c, box); }
  else r.append(btns, rd);
  return r; }

// ---- Test read (1.3): exactly what the model would be handed from this one connection, read now ----
const CONN_SAMPLE={mail:'any new emails?', calendar:'what’s on this week?', notes:'Leave empty for your newest notes'};
function connReadBox(c){ const box=document.createElement('div'); box.className='cnread'; box.id='cnRead-'+c.id; box.hidden=true;
  if(c.kind!=='mcp'){ const f=document.createElement('div'); f.className='cnreadq';
    const i=document.createElement('input'); i.id='cnReadQ-'+c.id; i.type='text'; i.maxLength=300; i.spellcheck=false; i.autocomplete='off';
    i.placeholder=CONN_SAMPLE[c.kind]||''; i.setAttribute('aria-label','Sample question for '+(c.name||CONN_KIND[c.kind]));
    i.onkeydown=e=>{ if(e.key==='Enter'){ e.preventDefault(); connRead(c, box); } };
    const go=connBtn('Read', ()=>connRead(c, box), 'cnreadgo'); f.append(i, go); box.append(f); }
  const st=document.createElement('small'); st.className='foot cnreadst'; st.setAttribute('aria-live','polite');
  const pre=document.createElement('pre'); pre.className='cnblock'; pre.hidden=true; pre.tabIndex=0; pre.setAttribute('aria-label','What the model would read');
  const note=document.createElement('small'); note.className='foot cnreadnote';
  box.append(st, pre, note); return box; }
function connReadToggle(c, b, box){ const show=box.hidden; b.setAttribute('aria-expanded', String(show));
  glideToggle(box, show, on=>{ box.hidden=!on; });
  if(show){ if(c.kind==='mcp') connRead(c, box); else setTimeout(()=>{ const i=box.querySelector('input'); if(i) try{ i.focus({preventScroll:true}); }catch(e){} },60); } }
async function connRead(c, box){ const i=box.querySelector('input'), go=box.querySelector('.cnreadgo'), st=box.querySelector('.cnreadst'),
    pre=box.querySelector('.cnblock'), note=box.querySelector('.cnreadnote');
  if(go){ go.disabled=true; go.textContent='Reading…'; } st.textContent='Reading it now…';
  const body={id:c.id}; const t=i?i.value.trim():''; if(t) body.text=t.slice(0,300);
  const r=await Promise.race([setupApi('/connect/preview', body), new Promise(res=>setTimeout(()=>res({ok:false, error:'No answer after a minute.'}),60000))]);
  if(go){ go.disabled=false; go.textContent='Read'; }
  if(r && r.block){ pre.textContent=r.block; pre.hidden=false;
    st.textContent=`${r.chars||r.block.length} characters · ${r.items||0} item${r.items===1?'':'s'}`+(r.sample?` · for “${r.sample}”`:''); }
  else { pre.textContent=''; pre.hidden=true; st.textContent=(r&&r.error)||(r&&r.note&&!r.block?'':'Nothing came back.'); }
  note.textContent=(r&&r.note)||''; note.classList.toggle('cloud', !!(r&&r.leaves_pc)); }
function connToolList(c, box){ box.textContent='';
  const tools=c.tools||[];
  if(!tools.length){ const e=document.createElement('small'); e.className='foot'; e.textContent='No tools seen yet. Press Test to ask the server for them.'; box.append(e); return; }
  tools.forEach(x=>{ const r=document.createElement('div'); r.className='cntool'; r.dataset.tool=x.name;
    const top=document.createElement('div'); top.className='cntooltop';
    const code=document.createElement('code'); code.textContent=x.name; top.append(code);
    if(x.read_only){ const bd=document.createElement('span'); bd.className='cnbadge'; bd.textContent='Reads only'; top.append(bd); }
    r.append(top);
    if(x.description){ const d=document.createElement('small'); d.className='foot'; d.textContent=x.description; r.append(d); }
    if(!x.read_only){ const lab=document.createElement('label'); lab.className='cnallow';
      const cb=document.createElement('input'); cb.type='checkbox'; cb.checked=!!x.offered;
      cb.onchange=()=>connAllow(c, x, cb);
      const s=document.createElement('span'); s.textContent='I know this only reads';
      lab.append(cb,s); r.append(lab); }
    box.append(r); }); }
function connTools(c, tb, box){ const show=box.hidden; CONN.open[c.id]=show; tb.setAttribute('aria-expanded', String(show));
  glideToggle(box, show, on=>{ box.hidden=!on; }); }

// ---- Today (1.3): whether a mail account or calendar shows in Today, and whether it may be in the spoken brief ----
const CONN_FLAGS=[['in_today','Show in Today','Its events or mail appear on the Today page.'],
  ['in_brief','Include in the spoken brief','Off: Today still shows it, but the brief leaves it out.']];
function connFlags(c){ const box=document.createElement('div'); box.className='cnflags'; box.setAttribute('role','group'); box.setAttribute('aria-label','Today for '+(c.name||CONN_KIND[c.kind]));
  for(const [k,lab,foot] of CONN_FLAGS){ const on=c[k]!==false, row=document.createElement('div'); row.className='cnflag'; row.dataset.flag=k;
    const s=document.createElement('span'); s.textContent=lab;
    const t=document.createElement('div'); t.className='toggle'+(on?' on':''); t.setAttribute('role','switch'); t.tabIndex=0;
    t.setAttribute('aria-checked',String(on)); t.setAttribute('aria-label',lab+': '+(c.name||CONN_KIND[c.kind]));
    t.onclick=()=>connFlag(c,k,t); t.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); t.click(); } };
    const f=document.createElement('small'); f.className='foot'; f.textContent=foot;
    row.append(s,t,f); box.append(row); }
  return box; }
async function connFlag(c, k, t){ const on=!t.classList.contains('on'); t.classList.toggle('on',on); t.setAttribute('aria-checked',String(on));
  try{ pulse(t); }catch(e){}
  const r=await connApi('/connect/flags',{id:c.id, [k]:on});
  if(!setupOk(r)){ t.classList.toggle('on',!on); t.setAttribute('aria-checked',String(!on)); showToast('I couldn’t change that just now.','warn'); return; }
  c[k]=on; try{ if(TODAY.doc) todayLoad(false, true); }catch(e){} }
// ---- the record (1.3): a connection that never leaves this PC is read only when the model runs here ----
function connPolicy(c){ const on=c.policy==='never', row=document.createElement('div'); row.className='cnflag cnpolicy'; row.dataset.flag='policy';
  const s=document.createElement('span'); s.textContent='Never leaves this PC';
  const t=document.createElement('div'); t.className='toggle'+(on?' on':''); t.setAttribute('role','switch'); t.tabIndex=0;
  t.setAttribute('aria-checked',String(on)); t.setAttribute('aria-label','Never leaves this PC: '+(c.name||CONN_KIND[c.kind]));
  t.onclick=()=>connPolicySet(c,t); t.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); t.click(); } };
  const f=document.createElement('small'); f.className='foot'; f.textContent='Read only when the model runs on this PC.';
  row.append(s,t,f); return row; }
async function connPolicySet(c, t){ const on=!t.classList.contains('on'); t.classList.toggle('on',on); t.setAttribute('aria-checked',String(on));
  try{ pulse(t); }catch(e){}
  const r=await connApi('/connect/flags',{id:c.id, policy:on?'never':'allowed'});
  if(!setupOk(r)){ t.classList.toggle('on',!on); t.setAttribute('aria-checked',String(!on)); showToast('I couldn’t change that just now.','warn'); return; }
  c.policy=on?'never':'allowed'; }
function connRecordLink(){ const p=$('cnPrivacy'); if(!p || $('cnRecord') || typeof recordOpen!=='function') return;
  const b=document.createElement('button'); b.type='button'; b.id='cnRecord'; b.className='cnreclink'; b.textContent='See what left this PC';
  b.onclick=()=>{ try{ openDrawer(false); }catch(e){} recordOpen('sent'); };
  p.insertAdjacentElement('afterend', b); }

// ---- actions on a row ----
async function connToggle(c, t){ const on=!t.classList.contains('on'); t.classList.toggle('on',on); t.setAttribute('aria-checked',String(on));
  try{ pulse(t); }catch(e){}
  const r=await connApi('/connect/toggle',{id:c.id, on});
  if(!setupOk(r)){ t.classList.toggle('on',!on); t.setAttribute('aria-checked',String(!on)); showToast('I couldn’t change that just now.','warn'); return; }
  c.on=on; showToast(on?`Luke may read ${c.name} again.`:`Luke won’t read ${c.name} until you turn it back on.`,'good'); }
async function connTest(c, b, last){ b.disabled=true; const was=b.textContent; b.textContent='Testing…';
  const r=await connApi('/connect/test',{id:c.id}); b.disabled=false; b.textContent=was;
  if(r && r.ok){ last.className='foot cnlast ok'; last.textContent='Checked '+hm(new Date())+': '+(r.test||'it works.'); }
  else { last.className='foot cnlast bad'; last.textContent='Failed '+hm(new Date())+': '+((r&&r.error)||'no answer.'); }
  connLoad(); }
async function connRemove(c, b){
  if(!b.dataset.sure){ b.dataset.sure='1'; b.textContent='Remove It? Press Again'; b.classList.add('danger');
    setTimeout(()=>{ if(b.isConnected){ delete b.dataset.sure; b.textContent='Remove'; b.classList.remove('danger'); } },5000); return; }
  b.disabled=true; const r=await connApi('/connect/remove',{id:c.id});
  if(!setupOk(r)){ b.disabled=false; showToast((r&&r.error)||'I couldn’t remove it just now.','warn'); return; }
  showToast(`Removed ${c.name}. Its password is gone from this PC too.`,'good');
  if(CONN.edit && CONN.edit.id===c.id) connPanel(false);
  connLoad(); }
async function connAllow(c, x, cb){ const allow=cb.checked; cb.disabled=true;
  const r=await connApi('/connect/allow',{id:c.id, tool:x.name, allow}); cb.disabled=false;
  if(!setupOk(r)){ cb.checked=!allow; showToast('I couldn’t change that just now.','warn'); return; }
  x.offered=allow; const tb=document.querySelector(`.cnconn[data-id="${c.id}"] .cntb`);
  if(tb){ const tools=c.tools||[]; tb.textContent=`Tools · ${tools.filter(t=>t.offered).length} of ${tools.length} offered`; } }

// ---- the add / edit panel ----
function connPanel(show){ const p=$('cnPanel'), b=$('cnAddBtn'); if(!p) return;
  if(show===undefined) show=p.hidden;
  if(!show){ CONN.edit=null; }
  b.setAttribute('aria-expanded', String(!!show));
  glideToggle(p, show, on=>{ p.hidden=!on; });
  if(show){ connPanelFill(); setTimeout(()=>{ const f=p.querySelector(CONN.edit?'#cn-name':'.cnkinds input:checked')||p.querySelector('.cnkinds input'); if(f) try{ f.focus({preventScroll:true}); }catch(e){} },60); } }
function connEdit(c){ CONN.edit=c; CONN.kind=c.kind; const p=$('cnPanel');
  if(p.hidden) connPanel(true); else connPanelFill();
  p.scrollIntoView({block:'nearest'}); }
function connPanelFill(){ const e=CONN.edit; if(!CONN.kind) CONN.kind='mail';
  $('cnPanelH').textContent=e?'Edit '+(e.name||CONN_KIND[e.kind]):'Add a Connection';
  const kinds=$('cnKinds'); kinds.hidden=!!e;
  kinds.querySelectorAll('input').forEach(i=>{ i.checked=i.value===CONN.kind; });
  connForm(); }
// One field: an input in a .fl floating label (42-motion.js), a description, and a note the checks write.
function connField(host, id, label, opt){ opt=opt||{}; const w=document.createElement('div'); w.className='cnfield';
  const i=document.createElement('input'); i.id=id; i.type=opt.type||'text'; i.autocomplete=opt.ac||'off'; i.spellcheck=false;
  if(opt.value!=null) i.value=opt.value; if(opt.ph) i.placeholder=opt.ph; if(opt.mode) i.inputMode=opt.mode;
  const lab=document.createElement('label'); lab.htmlFor=id; lab.textContent=label;
  w.append(lab, i); host.append(w);
  const n=document.createElement('small'); n.className='fieldnote'; n.id=id+'Note'; if(opt.help) n.textContent=opt.help; n.dataset.help=opt.help||'';
  w.append(n); i.setAttribute('aria-describedby', n.id);
  try{ floatField(i); }catch(e){}
  if(opt.check){ i._check=opt.check; const run=()=>connCheckOne(i); i.addEventListener('blur', run); i.addEventListener('input',()=>{ if(i.classList.contains('bad')) run(); }); }
  return i; }
function connCheckOne(i){ const why=i._check?i._check(i.value.trim()):'', n=$(i.id+'Note');
  i.classList.toggle('bad', !!why); i.setAttribute('aria-invalid', why?'true':'false');
  if(n){ n.textContent=why||n.dataset.help||''; n.className='fieldnote'+(why?' bad':''); }
  return !why; }
function connSeg(host, name, label, opts, value, onchange){ const fs=document.createElement('div'); fs.className='cnfield';
  const g=document.createElement('div'); g.className='segc'; g.setAttribute('role','radiogroup'); g.setAttribute('aria-label',label);
  opts.forEach(([v,t])=>{ const l=document.createElement('label'); const r=document.createElement('input'); r.type='radio'; r.name=name; r.value=v; r.checked=v===value;
    r.onchange=()=>{ if(r.checked && onchange) onchange(v); }; const s=document.createElement('span'); s.textContent=t; l.append(r,s); g.append(l); });
  fs.append(g); host.append(fs); return g; }
const CHK={
  host:v=>v?'':'Enter the mail server, such as imap.gmail.com.',
  port:v=>!v||(/^\d+$/.test(v)&&+v>=1&&+v<=65535)?'':'A port is a number from 1 to 65535.',
  user:v=>v?'':'Enter the account’s user name, usually the email address.',
  url:v=>!v?'Paste the calendar’s address.':/^(?:https|webcal):\/\/\S+$/i.test(v)?'':'The address must start with https:// or webcal://.',
  path:v=>!v?'Type the folder’s whole path.':/^(?:[a-z]:[\\/]|\\\\|\/|~)/i.test(v)?'':'Write the whole folder path, starting with its drive, such as D:\\Notes.',
  cmd:v=>v?'':'Enter the command that starts the MCP server.',
  folders:v=>connSplit(v,',').some(x=>x.length>100)?'A folder name is at most 100 characters.':'',
  age:v=>!v||(/^\d+$/.test(v)&&+v>=1&&+v<=3650)?'':'A number of days from 1 to 3650, or empty for any age.'};
const connSplit=(v,sep)=>[...new Set(String(v||'').split(sep).map(x=>x.trim()).filter(Boolean))];
// A list field: a textarea under a plain label (one item per line), with its description.
function connArea(host, id, label, value, help, ph){ const w=document.createElement('div'); w.className='cnfield';
  const lab=document.createElement('label'); lab.htmlFor=id; lab.className='cnsellab'; lab.textContent=label;
  const t=document.createElement('textarea'); t.id=id; t.rows=3; t.spellcheck=false; t.value=value||''; if(ph) t.placeholder='e.g. '+ph.replace(/^e\.g\. /,'');
  const n=document.createElement('small'); n.className='fieldnote'; n.id=id+'Note'; n.textContent=help||''; n.dataset.help=help||'';
  t.setAttribute('aria-describedby', n.id); w.append(lab, t, n); host.append(w); return t; }
function connForm(){ const f=$('cnForm'); f.textContent=''; const e=CONN.edit, k=CONN.kind, cfg=(e&&e.cfg)||{};
  connField(f,'cn-name','Name',{value:e?e.name:'', ph:{mail:'e.g. Gmail', calendar:'e.g. Work calendar', notes:'e.g. Obsidian vault', mcp:'e.g. Files'}[k], help:'What Luke calls it.'});
  const secret=()=>{ const saved=!!(e&&e.secret_set);
    connField(f,'cn-pass', saved?'Replace password':'Password', {type:'password', ac:'new-password',
      help: saved?'Password saved. Leave this empty to keep it.':(k==='mail'?'An app password for Gmail or iCloud.':'An app password, if the server asks for one.'),
      check: k==='mail'&&!saved?(v=>v?'':'Enter the password (an app password for Gmail or iCloud).'):null}); };
  if(k==='mail'){
    if(!e) connAddrField(f);                     // 1.3.1: the address alone fills the rest (46-mail-calendar-setup.js)
    connField(f,'cn-host','Mail server',{value:cfg.host||'', ph:'imap.gmail.com', check:CHK.host});
    connField(f,'cn-user','User name',{value:cfg.user||'', ph:'you@example.com', ac:'username', check:CHK.user});
    secret();
    connField(f,'cn-port','Port',{value:cfg.port||'993', mode:'numeric', check:CHK.port});
    const fl=Array.isArray(cfg.folders)&&cfg.folders.length?cfg.folders:[cfg.folder||'INBOX'];
    connField(f,'cn-folders','Folders',{value:fl.join(', '), help:'Separate with commas. INBOX unless you want others too.', check:CHK.folders});
    connField(f,'cn-sent','Sent folder (optional)',{value:cfg.sent||'', ph:'e.g. Sent', help:'Only headers: who you wrote to, so Today knows the people who matter.'});
    connArea(f,'cn-block','Never show mail from',(cfg.block||[]).join('\n'),'One per line: an address, @domain or a word. Never read.','e.g. @newsletters.example');
    connField(f,'cn-age','Only mail from the last N days',{value:cfg.max_age_days?String(cfg.max_age_days):'', mode:'numeric', ph:'Any age', help:'Leave empty for any age.', check:CHK.age});
    const w=document.createElement('div'); w.className='cnfield';
    const l=document.createElement('label'); l.htmlFor='cn-tls'; l.className='cnsellab'; l.textContent='Security';
    const s=document.createElement('select'); s.id='cn-tls';
    [['ssl','SSL/TLS (port 993)'],['starttls','STARTTLS (port 143)'],['none','None (only a mail bridge on this PC)']].forEach(([v,t])=>{ const o=document.createElement('option'); o.value=v; o.textContent=t; s.append(o); });
    s.value=cfg.tls||'ssl'; s.onchange=()=>{ const p=$('cn-port'); if(p && /^(993|143|)$/.test(p.value.trim())) p.value=s.value==='starttls'?'143':s.value==='ssl'?'993':p.value; };
    w.append(l,s); f.append(w); }
  else if(k==='calendar'){ const how=cfg.how||'ics';
    connSeg(f,'cn-how','How to connect',[['ics','A calendar link (iCal)'],['caldav','CalDAV']], how, v=>{ CONN.calHow=v; connCalFields(); });
    CONN.calHow=how;
    const box=document.createElement('div'); box.id='cnCalBox'; f.append(box); connCalFields(); }
  else if(k==='notes'){ connField(f,'cn-path','Folder',{value:cfg.path||'', ph:onWindows()?'D:\\Notes':'~/notes', check:CHK.path, help:'The folder that holds your notes; an Obsidian vault works.'});
    connArea(f,'cn-include','Only these',(cfg.include||[]).join('\n'),'One pattern per line, e.g. Journal/** or *.md. Empty: all.','Journal/**');
    connArea(f,'cn-exclude','Never these',(cfg.exclude||[]).join('\n'),'One per line. Never read, even when listed above.','Private/**'); }
  else if(k==='mcp'){
    connField(f,'cn-cmd','Command',{value:cfg.command||'', ph:'npx -y @modelcontextprotocol/server-filesystem D:\\Notes', check:CHK.cmd, help:'The command that starts the server, as its instructions give it.'});
    connField(f,'cn-about','What it’s for',{value:cfg.about||'', ph:'e.g. the files in my notes folder', help:'Luke offers it only when a request fits these words.'}); }
  const hw=$('cnHow'); hw.textContent=''; const d=howBlock('conn-'+k, []); const ol=d.querySelector('.howlist');
  (CONN_HOW[k]||[]).forEach(s=>{ const li=document.createElement('li'); const m=/^(.*?: )((?:npx|uvx|node|python|docker) .+)$/.exec(s);
    if(m){ const c=document.createElement('code'); c.textContent=m[2]; li.append(m[1], c); } else li.textContent=s; ol.append(li); });
  hw.append(d);
  connNote(''); $('cnSave').disabled=false; $('cnSave').textContent='Save & Test'; }
function connCalFields(){ const box=$('cnCalBox'); if(!box) return; box.textContent=''; const e=CONN.edit, cfg=(e&&e.cfg)||{}, dav=CONN.calHow==='caldav';
  const kept=!dav && !!(e&&e.link_set);          // 1.3.1: the link is kept in the credential store and never sent back here
  connField(box,'cn-url', dav?'Server address':kept?'Replace calendar address':'Calendar address',{value:dav?(cfg.url||''):'', ph:dav?'https://caldav.fastmail.com/':'https://calendar.google.com/…/basic.ics',
    check:kept?(v=>v?CHK.url(v):''):CHK.url,
    help: dav?'Your CalDAV server, starting with https://.':kept?'Link saved. Leave this empty to keep it.':'The secret iCal or webcal:// link of the calendar.'});
  if(!dav) connCalHook(box);                     // 1.3.1: a pasted link is recognised and read at once
  if(dav){ connField(box,'cn-user','User name',{value:cfg.user||'', ac:'username'});
    const saved=!!(e&&e.secret_set);
    connField(box,'cn-pass', saved?'Replace password':'Password', {type:'password', ac:'new-password', help:saved?'Password saved. Leave this empty to keep it.':'An app password, if the server asks for one.'}); } }
function connNote(text, kind){ const n=$('cnNote'); n.textContent=text||''; n.className='fieldnote'+(kind?' '+kind:''); }
function connBody(){ const k=CONN.kind, v=id=>{ const i=$(id); return i?i.value.trim():''; }, e=CONN.edit;
  const lines=id=>connSplit($(id)?$(id).value:'', /\r?\n/);
  let cfg={}; if(k==='mail'){ const fl=connSplit(v('cn-folders'), ','); cfg={host:v('cn-host'), port:v('cn-port')||'993', user:v('cn-user'), tls:v('cn-tls')||'ssl',
    folders:fl.length?fl:['INBOX'], sent:v('cn-sent'), block:lines('cn-block'), max_age_days:v('cn-age')?+v('cn-age'):0}; }
  else if(k==='calendar'){ cfg={how:CONN.calHow==='caldav'?'caldav':'ics', url:v('cn-url')}; if(cfg.how==='caldav') cfg.user=v('cn-user'); }
  else if(k==='notes') cfg={path:v('cn-path'), include:lines('cn-include'), exclude:lines('cn-exclude')};
  else if(k==='mcp') cfg={command:v('cn-cmd'), about:v('cn-about')};
  const body={kind:k, name:v('cn-name'), cfg}; if(e) body.id=e.id;
  const pw=$('cn-pass'); if(pw && pw.value) body.secret=pw.value;
  return body; }
async function connSave(){ if(CONN.busy) return;
  const bad=[...$('cnForm').querySelectorAll('input')].filter(i=>i._check && !connCheckOne(i));
  if(bad.length){ connNote('Fix the field marked above first.','bad'); try{ bad[0].focus(); }catch(e){} return; }
  const body=connBody(), b=$('cnSave'); CONN.busy=true; b.disabled=true; b.textContent='Testing…'; connNote('Trying it now. This can take a few seconds.');
  $('cnPanel').setAttribute('aria-busy','true');
  let r=null; try{ r=await Promise.race([setupApi('/connect/save', body), new Promise(res=>setTimeout(()=>res({ok:false, error:'No answer after a minute. Try Test later.'}),60000))]); }
  finally{ CONN.busy=false; b.disabled=false; b.textContent='Save & Test'; $('cnPanel').removeAttribute('aria-busy'); }
  if(!r || !r.ok){ connNote((r&&r.error)||'That didn’t work.','bad'); return; }
  const pw=$('cn-pass'); if(pw) pw.value='';
  const name=(r.conn&&r.conn.name)||body.name||CONN_KIND[body.kind];
  showToast(`${name}: ${r.test||'connected'}`,'good');
  connPanel(false); await connLoad();
  const row=r.conn&&document.querySelector(`.cnconn[data-id="${r.conn.id}"]`); if(row){ try{ pulse(row); }catch(e){} } }

// ---- How models use them ----
function connMode(st){ const m=st.mode||'auto';
  document.querySelectorAll('#cnModeSeg input').forEach(i=>{ i.checked=i.value===m; });
  const f=$('cnModeFoot'); if(f) f.textContent=CONN_MODE_FOOT[m]||''; const g=$('cnModeSeg'); if(g) g.dataset.uses=st.uses||'';
  const lr=$('cnLocalRow'); if(lr) lr.hidden=!(st.provider==='local'||st.provider==='openai_compatible');
  const t=$('t-cnlocal'); if(t){ t.classList.toggle('on',!!st.local_tools); t.setAttribute('aria-checked',st.local_tools?'true':'false'); } }
async function connSetMode(body){ const r=await connApi('/connect/mode', body);
  if(!setupOk(r)){ showToast('I couldn’t change that just now.','warn'); connLoad(); return; }
  if(CONN.st) Object.assign(CONN.st, body); connLoad(); }

// ---- a reply built on a connection: every action it asks for is put to you first ----
// What an email, event, note or tool result says can reach the model; it must never be able to do anything by itself.
// One question (the existing ask-once paths: "Send it?", "Open X?", DO_ASK); any further action is left.
DO_ASK.go=a=>`Show ${a[0]||'that session'}?`;
DO_ASK.alias=a=>`Take “${a[0]||''}” to mean ${a[1]||'that project'}?`;
DO_ASK.unwhen=a=>/^all$/i.test(a[0]||'')?'Drop every instruction I’m waiting to carry out?':`Drop what I’m waiting to do for ${a[0]||'that project'}?`;
DO_ASK.brief=()=>'Shall I give you the briefing?';
{ const base=doNow; doNow=async function(pd, yesText){ const x=pd.args||[];
    if(pd.verb==='go'){ showUser(yesText); if(!(await termGo(x[0]||'', ''))) localReply('',`I couldn’t find ${x[0]} to show it.`); return; }
    if(pd.verb==='alias'||pd.verb==='unwhen'){ const r=await brainAct(pd.verb, x, {yes:true}); localReply(yesText, r.text||(r.ok?'Done.':'I couldn’t do that.')); return; }
    if(pd.verb==='brief'){ showUser(yesText); briefing(false); return; }
    return base.apply(this, arguments); }; }
async function connActions(acts, said, shown, info){ const ask={...(info||{}), barge:true, sources:info.sources};
  for(let i=0;i<50 && (speaking||ttsBusy);i++) await new Promise(r=>setTimeout(r,200));
  const a=acts.find(x=>x.verb!=='confirm' && x.verb!=='cancel'), x=a?a.args||[]:[];
  if(!a){ if(acts.some(y=>y.verb==='confirm') && openQ()){ await whenQuiet(8000); localReply('','That came from what I read, so say yes yourself if you want it.'); } return; }
  await whenQuiet(8000);
  const lead='That came from what I read, so I’m checking first. ';
  if(a.verb==='tell' && x[0] && x[1]){ if(!(await tellCommand('', x[0], x.slice(1).join(' | '), false, null, '', ask, {confirm:true}))) localReply('',`I couldn’t find a project called ${x[0]} to pass that to.`); }
  else if((a.verb==='start_session'||a.verb==='resume_session') && x[0]) await startCommand('', x[0], !(a.verb==='start_session' && NEW_RE.test(said||'')), false, null, {confirm:true, lead});
  else if(a.verb==='set' && x[0]){ const it=setPairsOf(x)[0]; if(it && it.k) await settingVerb([it.k, it.v], true, '', lead); }   // one setting, never a list
  else if(DO_ASK[a.verb]) askDo(a.verb, x, '', lead);
  else return; }

// The quiet caption under such a reply: "Used: Gmail, Work calendar".
function srcLine(src){ const d=document.createElement('div'); d.className='srcline'; d.textContent='Used: '+(src||[]).join(', ');
  d.title='This reply drew on your connections. Anything it asks Luke to do is put to you first.'; return d; }

// ---- start ----
function connInit(tries){ tries=tries||0; if(typeof CFG==='undefined'||!CFG){ if(tries<60) setTimeout(()=>connInit(tries+1),500); return; }
  const add=$('cnAddBtn'); if(!add || add._on) return; add._on=1;
  add.onclick=()=>{ if(!CONN.edit && !$('cnPanel').hidden){ connPanel(false); return; } CONN.edit=null; if($('cnPanel').hidden) connPanel(true); else connPanelFill(); };
  $('cnCancel').onclick=()=>connPanel(false);
  $('cnSave').onclick=connSave;
  $('cnForm').addEventListener('keydown',e=>{ if(e.key==='Enter' && e.target.tagName==='INPUT'){ e.preventDefault(); connSave(); } });
  $('cnKinds').querySelectorAll('input').forEach(i=>i.onchange=()=>{ if(i.checked){ CONN.kind=i.value; connForm(); } });
  document.querySelectorAll('#cnModeSeg input').forEach(i=>i.onchange=()=>{ if(i.checked) connSetMode({mode:i.value}); });
  const t=$('t-cnlocal'); t.onclick=()=>{ const on=!t.classList.contains('on'); t.classList.toggle('on',on); t.setAttribute('aria-checked',String(on)); try{ pulse(t); }catch(e){} connSetMode({local_tools:on}); };
  t.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); t.click(); } };
  connLoad();
  clearInterval(CONN.timer); CONN.timer=setInterval(()=>{ if(CONN.on && !document.hidden && $('drawer').classList.contains('open') && $('cnPanel').hidden) connLoad(); }, 30000); }
{ const base=openDrawer; openDrawer=function(o){ const r=base.apply(this, arguments); try{ if(o && CONN.on) connLoad(); }catch(e){} return r; }; }
window.addEventListener('load', ()=>setTimeout(()=>{ try{ connInit(); }catch(e){ console.warn('LUKE connections:',e); } }, 900));
