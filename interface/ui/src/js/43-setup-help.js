// ---------------------------------------------------------------- Plain descriptions in setup and Settings (2026-12-19)
// The user: "Add other elements to LUKE that make the setup even easier, with small descriptions inside the
// setup/config startup." Wording, hints and navigation only: nothing here changes what a setting or a step does.
//   wizard   a "why we ask" line under each step's heading, a "Recommended for you" marker on the model that suits
//            this PC (and chosen first when nothing is chosen yet), where each choice sends your words, a "How?" that
//            glides open with two to four numbered steps where something outside Luke is needed, a "Skip for now"
//            line naming the exact Settings section, step names on the progress dots and "Step 2 of 5 · about
//            2 minutes left" in the footer, a short description under every field, realistic examples as placeholders
//   settings a one-line description under every row that had none (SET_HELP), and a search field at the top of the
//            sidebar (above the sections when the sidebar is hidden) that narrows rows by label and description
// Everything is added by this file to the markup 37-setup-wizard.js and page.html already have; the wizard's own
// functions are wrapped (wizShow, wizModelFill, wizLocalFill, wizSvcFill), the same way 37 wraps openDrawer.
const HELP={rec:null, q:''};

// ================================================================ the wizard
const WZ_WHY={hello:'So Luke can greet you properly. Saved only on this PC.',
  model:'The brain is the AI model that understands you and writes Luke’s replies.',
  mic:'So Luke can hear you clearly when you talk to him.',
  phone:'So you can answer your sessions when you’re away from the desk.'};
const WZ_SKIP={model:['secModel','Settings › Model'], mic:['secListen','Settings › Listening'], phone:['secPhones','Settings › Phones']};
const WZ_MINUTES={hello:0.5, model:1, mic:0.5, phone:0.5, done:0};      // a rough guess per step, for "about n minutes left"
const WZ_WHERE={claude_code:'Your words go to Anthropic, as in Claude Code.', anthropic:'Your words go to Anthropic.',
  openai:'Your words go to OpenAI.', gemini:'Your words go to Google.', openrouter:'Your words go to OpenRouter and the model’s maker.',
  local:'Stays on this PC.', localserver:'Stays on this PC when the server is here.'};
// The numbered steps behind each "How?" (never more than four).
const HOW={
  claude:['Press Install Claude Code if it shows; it takes about a minute.','Press Sign In. Your browser opens claude.ai.',
    'Sign in with the account that has your Pro or Max plan, then allow access.','Come back here. Luke notices when you’re done.'],
  anthropic:['Press Open the Key Page and sign in to the Anthropic Console.','Press Create Key and name it, for example Luke.',
    'Copy the key (it starts with sk-ant-) and paste it here.','Add credit under Billing if the account has none.'],
  openai:['Press Open the Key Page and sign in to OpenAI.','Press Create new secret key.','Copy the key (it starts with sk-) and paste it here.',
    'Add credit under Billing if the account has none.'],
  gemini:['Press Open the Key Page and sign in with your Google account.','Press Create API key.','Copy the key and paste it here.'],
  openrouter:['Press Open the Key Page and sign in to OpenRouter.','Press Create Key.','Copy the key (it starts with sk-or-) and paste it here.',
    'Add credits if you want paid models.'],
  localserver:['Install Ollama (ollama.com) or LM Studio (lmstudio.ai).','Get a model in it, for example: ollama pull qwen3:8b',
    'Ollama runs by itself. In LM Studio, start the server on its Developer tab.','Press Connect.'],
  signin:['Press Install if it shows.','Press Sign In. Your browser opens.','Sign in, then come back here. Luke notices when you’re done.'],
  hf:['Sign in at huggingface.co and open Settings › Access Tokens.','Press Create new token and choose Read.',
    'On the model’s page, accept its terms if it asks.','Paste the token here and press Check & Save.'],
  phone:['Install Tailscale on this PC and on your phone; sign in with the same account on both.',
    'In Tailscale’s admin console, turn on MagicDNS and HTTPS.','Once, in a terminal on this PC: tailscale serve --bg --https=443 http://127.0.0.1:8755',
    'Press Pair a Phone and scan the code with your phone’s camera.']};
const WZ_FIELD_HELP={
  'wz-url':'Ollama listens on port 11434, LM Studio on 1234; both end in /v1.',
  'wz-repo':'The model’s page on Hugging Face, written as owner/name.',
  'wz-file':'One .gguf file from that page; Q4_K_M is a good balance of size and quality.',
  'wz-hf':'Only for gated models. Read access is enough; kept in this PC’s credential store.',
  'wz-svcmodel':'Larger models answer better but cost more for each reply.'};
const WZ_EXAMPLES={'wz-name':'e.g. Robin', 'wz-repo':'Qwen/Qwen3-8B-GGUF', 'wz-file':'Qwen3-8B-Q4_K_M.gguf', 'wz-hf':'hf_…'};
const onWindows=()=>/win/i.test((CFG&&CFG.platform)||navigator.platform||'win');

// a "How?" button and its list, closed; glides open and shut (42-motion.js glideToggle)
function howBlock(key, steps){ const d=document.createElement('div'); d.className='how'; d.dataset.how=key;
  const b=document.createElement('button'); b.type='button'; b.className='howbtn'; b.textContent='How?'; b.id='howBtn-'+key;
  b.setAttribute('aria-expanded','false'); b.setAttribute('aria-controls','how-'+key);
  const ol=document.createElement('ol'); ol.className='howlist'; ol.id='how-'+key; ol.hidden=true; ol.setAttribute('aria-labelledby', b.id);
  d.append(b, ol); howSteps(d, steps);
  b.onclick=()=>howToggle(d); return d; }
// A command to type ("…: tailscale serve …") is set in the code face so it reads as something to copy.
function howSteps(d, steps){ const ol=d.querySelector('.howlist'); ol.innerHTML=''; (steps||[]).slice(0,4).forEach(s=>{ const li=document.createElement('li');
    const m=/^(.*?: )((?:tailscale|ollama) .+)$/.exec(s); if(m){ const c=document.createElement('code'); c.textContent=m[2]; li.append(m[1], c); } else li.textContent=s; ol.append(li); }); }
function howToggle(d, show){ const b=d.querySelector('.howbtn'), ol=d.querySelector('.howlist'); if(show===undefined) show=ol.hidden;
  b.setAttribute('aria-expanded',String(show)); b.textContent=show?'Hide Steps':'How?';
  glideToggle(ol, show, on=>{ ol.hidden=!on; }); }
function howClose(d){ if(d && !d.querySelector('.howlist').hidden){ const b=d.querySelector('.howbtn'), ol=d.querySelector('.howlist'); ol.hidden=true; b.setAttribute('aria-expanded','false'); b.textContent='How?'; } }
function helpNote(after, id, text, cls){ if(!after || $(id)) return null; const s=document.createElement('small'); s.className='foot shelp'+(cls?' '+cls:''); s.id=id; s.textContent=text; after.after(s); return s; }
function describedBy(el, id){ if(!el) return; const ids=(el.getAttribute('aria-describedby')||'').split(/\s+/).filter(Boolean); if(!ids.includes(id)){ ids.unshift(id); el.setAttribute('aria-describedby', ids.join(' ')); } }

function wizHelpInit(){ const w=$('wizard'); if(!w || w._help) return; w._help=1;
  // why lines and skip lines
  w.querySelectorAll('.wzstep').forEach(sec=>{ const st=sec.dataset.step, h=sec.querySelector('.wzh');
    if(WZ_WHY[st] && h){ const p=document.createElement('p'); p.className='wzwhy'; p.id='wzWhy-'+st; p.textContent=WZ_WHY[st]; h.after(p); sec.setAttribute('aria-describedby', p.id); }
    if(WZ_SKIP[st]){ const p=document.createElement('p'); p.className='wzskipline'; p.id='wzSkip-'+st; p.dataset.setsec=WZ_SKIP[st][0];
      p.append('Skip for now — you can set this up later in ', Object.assign(document.createElement('b'),{textContent:WZ_SKIP[st][1]}), '.'); sec.append(p); } });
  // How? blocks: Claude Code sign-in, the key / server / sign-in services, the Hugging Face token, Tailscale for phones
  const cRow=$('wzClaudeLogin')&&$('wzClaudeLogin').closest('.wzrow'); if(cRow) cRow.after(howBlock('claude', HOW.claude));
  const sSt=$('wzSvcState'); if(sSt) sSt.after(howBlock('svc', HOW.anthropic));
  const hfP=$('wzHfTok')&&$('wzHfTok').querySelector('p.foot'); if(hfP) hfP.after(howBlock('hf', HOW.hf));
  const phLead=w.querySelector('.wzstep[data-step="phone"] .wzlead'); if(phLead) phLead.after(howBlock('phone', HOW.phone));
  // field descriptions (kept apart from the field's own note, which the checks write into and clear)
  Object.entries(WZ_FIELD_HELP).forEach(([id,text])=>{ const i=$(id); if(!i) return; const at=i.closest('.wzrow')||i.closest('.fl')||i;
    if(helpNote(at, id+'Help', text)) describedBy(i, id+'Help'); });
  Object.entries(WZ_EXAMPLES).forEach(([id,ex])=>{ const i=$(id); if(i) i.setAttribute('placeholder', ex); });
  if(!onWindows() && $('wz-path')) $('wz-path').setAttribute('placeholder','~/models');
  try{ PROV.gemini_api.hint='AIza…'; }catch(e){}
  // the progress words in the footer
  const back=$('wzBack'); if(back && !$('wzProgTxt')){ const s=document.createElement('span'); s.className='wzprogtxt'; s.id='wzProgTxt'; s.setAttribute('aria-live','polite'); back.after(s); }
  // the card words: a dynamic "Recommended for you" replaces the fixed badge; plainer descriptions
  WZ_CHOICES.forEach(c=>{ if(c.id==='claude_code') delete c.badge; if(c.id==='openai') c.desc='OpenAI’s GPT models.'; if(c.id==='gemini') c.desc='Google’s Gemini models.'; });
  WZ_GROUPS.forEach(g=>{ if(g[0]==='rec') g[1]='Claude subscription'; }); }

// Which choice suits this PC, from what /setup/state reports, and one line saying why.
function wizRecommend(st){ st=st||WIZ.st||{}; const c=st.claude_code||{}, g=(st.hardware||{}).gpu, vram=g?(+g.vram_gb||0):0;
  if(c.installed && c.signed_in) return {choice:'claude_code', why:c.plan?`You’re signed in to Claude Code with a ${planName(c.plan)} plan.`:'You’re signed in to Claude Code on this PC.'};
  const best=bestLocal(st);
  if(g && best) return {choice:'local', model:best.id, why:`This PC’s ${vram} GB graphics card runs ${best.id} well, for free.`};
  if(c.installed) return {choice:'claude_code', why:'Claude Code is installed here; sign in to use your Claude plan.'};
  return {choice:'anthropic', why:'No Claude sign-in or suitable graphics card found; a key works on any PC.'}; }
// The largest recommended model that runs on this PC's graphics card (the server's `best`, else by size).
function bestLocal(st){ const l=(st||{}).local||{}, g=((st||{}).hardware||{}).gpu, vram=g?(+g.vram_gb||0):0; if(!g) return null;
  const ok=(l.recommended||[]).filter(r=>r && (r.fit==='gpu' || (r.min_vram_gb>0 && r.min_vram_gb<=vram)) && r.fit!=='too_big' && r.fits!==false);
  if(!ok.length) return null; return ok.find(r=>r.best) || ok.slice().sort((a,b)=>(+b.size_gb||0)-(+a.size_gb||0))[0]; }

{ // wrap the wizard's own steps (37-setup-wizard.js); every caller looks the names up when it runs
  const baseShow=wizShow, baseModel=wizModelFill, baseLocal=wizLocalFill, baseSvc=wizSvcFill;
  wizShow=function(step, dir){ const r=baseShow.apply(this, arguments); try{ wizHelpStep(step); }catch(e){ console.warn('LUKE setup help:',e); } return r; };
  wizModelFill=function(){ const st=WIZ.st||{};
    if(!WIZ.sheet){ HELP.rec=wizRecommend(st); if(!WIZ.choice && !st.provider) WIZ.choice=HELP.rec.choice; }
    const r=baseModel.apply(this, arguments); try{ wizCardsHelp(); }catch(e){ console.warn('LUKE setup help:',e); } return r; };
  wizLocalFill=function(){ const st=WIZ.st||{}, l=st.local||{};
    if(!WIZ.localPick && !(l.models||[]).some(m=>m.ready)){ const b=bestLocal(st); if(b) WIZ.localPick=Object.assign({ready:false}, b); }
    const r=baseLocal.apply(this, arguments);
    try{ const b=bestLocal(st); if(b){ const row=$('wzModels').querySelector(`.wzm[data-id="${CSS.escape(b.id)}"] small`); if(row && !row.querySelector('.wzbest')){ const t=document.createElement('span'); t.className='wzbest'; t.textContent='Best fit for this PC'; row.prepend(t, row.textContent?' · ':''); } } }catch(e){}
    return r; };
  wizSvcFill=function(){ const r=baseSvc.apply(this, arguments); try{ wizSvcHelp(); }catch(e){ console.warn('LUKE setup help:',e); } return r; }; }

// After every step change: progress words, dot names, the why and skip lines (not in the sheet).
function wizHelpStep(step){ const i=WZ_STEPS.indexOf(step), n=WZ_STEPS.length, sheet=!!WIZ.sheet;
  document.querySelectorAll('#wzDots li').forEach((li,k)=>{ li.dataset.name=WZ_NAMES[WZ_STEPS[k]]; li.tabIndex=0; li.title=''; });
  const left=WZ_STEPS.slice(i).reduce((a,s)=>a+(WZ_MINUTES[s]||0),0), m=Math.round(left);
  const t=$('wzProgTxt'); if(t){ t.hidden=sheet; t.textContent=sheet?'':`Step ${i+1} of ${n} · `+(step==='done'?'that’s everything':left<1?'under a minute left':m===1?'about 1 minute left':`about ${m} minutes left`); }
  document.querySelectorAll('#wizard .wzwhy, #wizard .wzskipline').forEach(p=>{ p.hidden=sheet; });
  document.querySelectorAll('#wizard .how').forEach(d=>{ if(!d.closest('.wzstep.on')) howClose(d); }); }

// The model cards: where the words go, and the marker on the one that suits this PC.
function wizCardsHelp(){ if(WIZ.sheet) return; const rec=HELP.rec||wizRecommend();
  document.querySelectorAll('#wzGroups .wzcard').forEach(card=>{ const id=card.dataset.choice;
    if(!card.querySelector('.wzwhere') && WZ_WHERE[id]){ const s=document.createElement('span'); s.className='wzwhere'; s.textContent=WZ_WHERE[id]; card.append(s); }
    card.querySelectorAll('.wzrec,.wzwhy2').forEach(x=>x.remove()); card.classList.toggle('recd', id===rec.choice);
    if(id===rec.choice){ const t=card.querySelector('.wzct'); if(t){ const em=document.createElement('em'); em.className='wzrec'; em.textContent='Recommended for you'; t.append(' ', em); }
      const why=document.createElement('span'); why.className='wzwhy2'; why.textContent=rec.why; const cd=card.querySelector('.wzcd'); (cd||card.lastChild).after(why); } }); }

// The services panel: its How? follows the choice (a key, a server, or a sign-in).
function wizSvcHelp(){ const d=document.querySelector('#wizard .how[data-how="svc"]'); if(!d) return;
  const c=WIZ.choice, P=PROV[WIZ.prov]||{}, key=c==='localserver'?'localserver':P.how==='signin'?'signin':c==='openrouter'?'openrouter':c==='openai'?'openai':c==='gemini'?'gemini':'anthropic';
  if(d.dataset.k!==key){ d.dataset.k=key; howClose(d); howSteps(d, HOW[key]); } }

// ================================================================ Settings: one line under every row
// Rows that had no footnote get one here (a selector for the row's control or the row itself). `kw` are extra words
// the search finds the row by. Rows whose footnote other code writes (cost, status) keep theirs.
const SET_HELP=[
  ['#t-takecharge', 'On: what you ask to pass on, open or allow happens at once. Off: he asks first.', 'hands free confirm'],
  ['#t-ruleoffers', 'After you allow a command three times, he offers once to stop it asking.', 'permission always allow'],
  ['#t-chanenter', 'Presses Enter on Claude Code’s channel warning in windows he opens.', 'windows'],
  ['#s-rate', 'How fast he talks; you hear it on his next reply.', 'speed rate fast slow'],
  ['#keysSet', 'Shortcuts that work anywhere in Luke’s window.', 'keyboard shortcuts hotkeys'],
  ['#provStatus', 'Whether the choice above can answer right now.', 'status signed in key'],
  ['#setupAgainWrap', 'Walks through the first-run steps again. Your settings stay as they are.', 'wizard setup first run'],
  ['#brainSet', 'Names he learned for your projects, and always-allow rules. ✕ removes one.', 'aliases rules learned'],
  ['adv:What Luke remembers', 'Facts he uses in every reply; they go to Claude with it. ✕ forgets one.', 'memory notes facts'],
  ['adv:Active configuration', 'What he runs on right now. Read only.', 'config model server'],
  ['adv:System message', 'The instructions he follows in every reply. Saved changes apply at once.', 'prompt instructions'],
  ['adv:Folders Luke may read', 'He can read files in these folders, never change them. Stays on this PC.', 'access files folders'],
  ['adv:Names he should always get right', 'The speech recogniser favours these words when it hears you.', 'vocabulary words names'],
  ['adv:Corrections he has learned', 'Words he now hears your way, after you fixed them twice.', 'corrections vocabulary'],
  ['adv:Agentic integrations', 'What he can reach beyond this window.', 'integrations github mcp'],
  ['int:GitHub connection', 'Not available yet.'],
  ['int:MCP servers', 'Add them in Settings › Connections; the model reads through them.'],
  ['int:Read files in folders you allow', 'Only the folders listed above, and only to read.'],
  ['int:Agentic tools', 'Not available yet.'],
  ['int:Local Whisper', 'Private voice input on this PC; shows whether it is installed.', 'speech recognition'],
  ['adv:Already connected', 'What Luke can already reach. Read only; a fix shows when one is not set up.', 'github phone push'],
  ['adv:Your connections', 'Email, calendars, notes and MCP servers the model may read. Switch one off any time.', 'email calendar notes mcp'],
  ['adv:How models use them', 'Whether Luke looks things up for the model, or the model asks with read-only tools.', 'tools fetch mode'],
  ['btn:exportBtn', 'Downloads this conversation as a Markdown file.', 'export save download'],
  ['btn:fixBtn', 'Looks for things Luke can put right on this PC. Each fix waits for your press.', 'doctor fix repair problems hooks health check pc'],
  ['btn:diagBtn', 'Copies versions, checks and counts for a bug report. No names, folders or addresses.', 'diagnostics bug report support'],
  ['btn:resetBtn', 'Keeps your keys, connections, folders and phones.', 'reset defaults'],
];
// More words to find a row by (its label and footnote are always searched).
const SET_KW={'s-appearance':'theme dark light mode colour color', 't-mic':'microphone listening wake word', 't-voice':'speak speech talk aloud tts',
  's-voice':'tts speaker accent', 's-stt':'speech recognition transcription whisper parakeet privacy', 's-holdkey':'push to talk keyboard ctrl',
  't-away':'safety risky commands', 's-provider':'model brain ai claude openai gemini api key local', 's-claude':'sonnet opus haiku',
  't-share':'privacy profile', 's-length':'short long answer', 't-learn':'memory remember', 'phoneSet':'mobile android iphone pair tailscale',
  't-barge':'interrupt talk over', 's-endwait':'pause silence wait', 't-wake':'sleep wake up', 's-temp':'creativity random', 's-max':'tokens length limit',
  secConnections:'email mail inbox imap gmail icloud calendar ical caldav notes obsidian mcp integrations connections', cnPrivacy:'email mail inbox calendar notes obsidian mcp integrations connections privacy'};
const SET_EXAMPLES={'s-address':'e.g. Robin', memIn:'e.g. I like short answers in the morning', vocIn:'e.g. Yarrow Panel'};

function setRowOf(el){ return el && (el.closest('.sw,.set,.btnlist') || el); }
function setHelpFill(){ const body=$('setBody'); if(!body) return;
  for(const [sel, text, kw] of SET_HELP){ let row=null, after=null, el=null;
    if(sel.startsWith('adv:')){ row=[...body.querySelectorAll('.advlbl')].find(x=>x.textContent.trim().startsWith(sel.slice(4))); after=row; }
    else if(sel.startsWith('int:')){ row=[...body.querySelectorAll('.sw.int')].find(x=>x.textContent.trim().startsWith(sel.slice(4))); }
    else if(sel.startsWith('btn:')){ el=$(sel.slice(4)); row=el&&el.closest('.btnlist'); after=el; }
    else { el=body.querySelector(sel); row=setRowOf(el); }
    if(!row) continue;
    const key='shelp-'+sel.replace(/[^a-z0-9]+/gi,'-');
    if(kw) (after||row).dataset.kw=kw;
    if($(key)) continue;
    if(after){ helpNote(after, key, text, row.classList.contains('advlbl')?'advhelp':after.tagName==='BUTTON'?'btnhelp':''); continue; }
    if([...row.children].some(c=>c.matches('small.foot') && c.textContent.trim())) continue;
    const s=document.createElement('small'); s.className='foot shelp'; s.id=key; s.textContent=text; row.append(s);
    const ctl=row.querySelector('select,input,.toggle'); if(ctl && ctl.id) describedBy(ctl, key); }
  Object.entries(SET_KW).forEach(([id,kw])=>{ const el=$(id); const row=el&&(el.id==='phoneSet'?el:setRowOf(el)); if(row) row.dataset.kw=kw; });
  Object.entries(SET_EXAMPLES).forEach(([id,ex])=>{ const i=$(id); if(i && (i.getAttribute('placeholder')||'').trim()!==ex) i.setAttribute('placeholder', ex); });
  if($('accIn')) $('accIn').setAttribute('placeholder', onWindows()?'D:\\Projects':'~/projects'); }

// ================================================================ Settings search
// Forgiving: every word you type must start, sit inside, or be one letter off a word of the row's label, footnote or
// extra words; words run together ("handsfree") also match. A section's name shows the whole section.
function helpWords(s){ return String(s||'').toLowerCase().replace(/[’']/g,'').replace(/[^a-z0-9]+/g,' ').trim().split(' ').filter(Boolean); }
function oneOff(a,b){ if(Math.abs(a.length-b.length)>1) return false; let i=0,j=0,e=0;
  while(i<a.length && j<b.length){ if(a[i]===b[j]){ i++; j++; continue; } if(++e>1) return false;
    if(a.length>b.length) i++; else if(b.length>a.length) j++; else { i++; j++; } }
  return e+(a.length-i)+(b.length-j)<=1; }
function helpMatch(q, text){ const qs=helpWords(q); if(!qs.length) return true; const ws=helpWords(text), squash=ws.join('');
  const near=(w,t)=>(w.length>=6 && (t.length>=w.length || w.length>=7) && oneOff(w,t)) || (w.length>=6 && t.length>w.length && oneOff(w,t.slice(0,w.length)));
  return qs.every(w=>ws.some(t=>t.startsWith(w) || (w.length>=3 && t.includes(w)) || near(w,t)) || (w.length>=5 && squash.includes(w))); }
// An element's words with a space between every piece (textContent runs a label into its options: AppearanceDark).
function wordsOf(el){ const w=document.createTreeWalker(el, NodeFilter.SHOW_TEXT), out=[]; let n; while((n=w.nextNode())) out.push(n.nodeValue); return out.join(' '); }
// The searchable pieces of the sheet: rows of the lists, the Advanced labels with what follows them, the buttons.
function setItems(sec){ const out=[];
  sec.querySelectorAll('.list > .sw, .list > .set').forEach(r=>out.push({els:[r], text:wordsOf(r)+' '+(r.dataset.kw||'')}));
  sec.querySelectorAll('.advlbl').forEach(l=>{ const els=[l]; let n=l.nextElementSibling;
    while(n && !n.classList.contains('advlbl') && !n.classList.contains('btnlist') && !(n.classList.contains('list') && n.querySelector(':scope > .sw, :scope > .set'))){ els.push(n); n=n.nextElementSibling; }
    out.push({els, text:wordsOf(l)+' '+(l.dataset.kw||'')+' '+els.filter(e=>e.classList.contains('shelp')).map(e=>e.textContent).join(' ')}); });
  sec.querySelectorAll('.btnlist > button').forEach(b=>{ const els=[b], h=b.nextElementSibling; if(h && h.classList.contains('shelp')) els.push(h);
    out.push({els, text:wordsOf(b)+' '+(b.title||'')+' '+(b.dataset.kw||'')+' '+(h&&h.classList.contains('shelp')?h.textContent:'')}); });
  return out; }
// hidden by the page itself (a row for another provider, a feature this server lacks); a closed Advanced still counts
function appHidden(e){ for(let n=e; n && n.id!=='setBody'; n=n.parentElement) if(n.hidden || (n.style && n.style.display==='none')) return true; return false; }
function setSearch(q){ HELP.q=q=String(q||'').trim(); const body=$('setBody'), d=$('drawer'), nav=$('setNav'); if(!body) return 0;
  body.querySelectorAll('.shide').forEach(e=>e.classList.remove('shide'));
  d.classList.toggle('searching', !!q); let total=0, needAdv=false;
  // A query that is a section's name ("phones") shows that section alone, not rows elsewhere that mention the word.
  const named=q?[...body.querySelectorAll(':scope > .group')].filter(s=>!appHidden(s) && helpMatch(q, (s.querySelector('.ghead')||{}).textContent||'')):[];
  body.querySelectorAll(':scope > .group').forEach(sec=>{ const navb=nav&&nav.querySelector(`button[data-sec="${sec.id}"]`);
    if(!q){ if(navb) navb.classList.remove('shide'); return; }
    const head=((sec.querySelector('.ghead')||{}).textContent||'')+' '+(sec.dataset.kw||'');
    if(appHidden(sec)){ if(navb) navb.classList.add('shide'); return; }
    if(named.length && !named.includes(sec)){ sec.classList.add('shide'); if(navb) navb.classList.add('shide'); return; }
    if(helpMatch(q, head)){ const n=setItems(sec).filter(it=>!appHidden(it.els[0])).length; total+=n||1; if(sec.querySelector('.adv:not(.open)')) needAdv=true; if(navb) navb.classList.remove('shide'); return; }
    let hits=0;
    setItems(sec).forEach(it=>{ const vis=!appHidden(it.els[0]); const hit=vis && helpMatch(q, it.text);
      if(hit){ hits++; if(it.els[0].closest('.adv:not(.open)')) needAdv=true; } else it.els.forEach(e=>e.classList.add('shide')); });
    sec.querySelectorAll('.list').forEach(l=>{ const kids=[...l.children].filter(c=>c.matches('.sw,.set')); if(kids.length && kids.every(c=>c.classList.contains('shide')||appHidden(c))) l.classList.add('shide'); });
    const btns=sec.querySelector('.btnlist'); if(btns && [...btns.querySelectorAll(':scope > button')].every(b=>b.classList.contains('shide'))) btns.classList.add('shide');
    const adv=sec.querySelector('.advtoggle'); if(adv) adv.classList.add('shide');
    if(!hits){ sec.classList.add('shide'); if(navb) navb.classList.add('shide'); } else if(navb) navb.classList.remove('shide');
    total+=hits; });
  if(needAdv && !$('advBody').classList.contains('open')){ try{ $('advToggle').click(); }catch(e){} }
  const none=$('setNoMatch'); if(none){ none.hidden=!q || total>0; none.textContent=q&&!total?`No settings match “${q}”.`:''; }
  if(q) body.scrollTop=0;
  try{ navSweep(false); }catch(e){}
  return total; }
function setSearchInit(){ const nav=$('setNav'), body=$('setBody'); if(!nav || !body || $('setSearch')) return;
  const box=document.createElement('div'); box.className='setsearch'; box.setAttribute('role','search');
  box.innerHTML='<input type="search" id="setSearch" autocomplete="off" spellcheck="false" placeholder="Search settings" aria-label="Search settings" aria-describedby="setNoMatch">';
  const none=document.createElement('p'); none.className='setnomatch'; none.id='setNoMatch'; none.setAttribute('role','status'); none.hidden=true;
  body.prepend(none);
  const inp=box.querySelector('input'); let t=0;
  inp.addEventListener('input',()=>{ clearTimeout(t); t=setTimeout(()=>setSearch(inp.value), 80); });
  inp.addEventListener('keydown',e=>{ if(e.key==='Escape' && inp.value){ e.preventDefault(); e.stopPropagation(); inp.value=''; setSearch(''); }
    else if(e.key==='Enter'){ e.preventDefault(); const first=[...body.querySelectorAll('.group:not(.shide) .sw:not(.shide), .group:not(.shide) .set:not(.shide)')].find(r=>!appHidden(r));
      const c=first&&first.querySelector('select,input,.toggle,button'); if(c){ c.scrollIntoView({block:'nearest'}); try{ c.focus(); }catch(_){} } } });
  // in the sidebar when it shows; above the sections when it is hidden (narrow windows)
  const mq=matchMedia('(max-width:899px)');
  const place=()=>{ if(mq.matches){ if(box.parentNode!==body) body.insertBefore(box, none); } else if(box.parentNode!==nav) nav.insertBefore(box, nav.querySelector('button')); try{ navSweep(false); }catch(e){} };
  place(); try{ mq.addEventListener('change', place); }catch(e){ mq.addListener(place); } }

// ================================================================ start
try{ wizHelpInit(); }catch(e){ console.warn('LUKE setup help (wizard):',e); }
try{ setSearchInit(); }catch(e){ console.warn('LUKE settings search:',e); }
window.addEventListener('load', ()=>setTimeout(()=>{ try{ setHelpFill(); }catch(e){ console.warn('LUKE settings help:',e); } }, 300));
{ const base=openDrawer; openDrawer=function(o){ const r=base.apply(this, arguments);
    try{ if(o) setHelpFill(); else if(HELP.q){ const i=$('setSearch'); if(i) i.value=''; setSearch(''); } }catch(e){} return r; }; }
