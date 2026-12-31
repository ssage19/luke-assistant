// ---------------------------------------------------------------- First-run setup and Settings > Model (2026-12-18)
// docs/setup-contract.md is the contract with the server. GET /setup/state says whether setup is done; while it is not,
// a full-window wizard asks five things in turn: Hello (name and greeting: the onboarding of 36-onboarding.js as a form,
// still answerable by voice), Model (who does his thinking), Microphone (a level check and one test phrase), Phone
// (pairing) and Done. Every step but Hello can be skipped; POST /setup/done ends it for good (Settings > Model >
// "Run Setup Again" posts /setup/reset and opens it again). The same frame opens as a sheet with one choice's panel
// from Settings > Model ("Download Another…", "Add Key", "Sign In").
// When the server has no /setup routes (an older server), none of this shows and the page behaves as before: the
// chat-style first-run questions, the Claude rows, the temperature and ceiling rows only for the local models.
// Secrets: a key typed here is posted once and the field cleared; the server answers only key_set (never the key).
// Beyond the contract's routes the page assumes (written down in CLAUDE.md, 2026-12-18): /setup/state.providers for
// the "More providers" ids, POST /setup/key {provider, key?, base_url?} -> {ok, error?, models?}, POST
// /setup/key/forget {provider}, POST /setup/cli/install|login {provider}, POST /setup/claude/logout, /setup/state
// .local.local_model / .local.folders. Each is optional: a missing route is said in words, never a failure.
const WIZ={avail:null, st:null, open:false, sheet:'', step:'hello', choice:'', prov:'', localPick:null, svcOk:{}, svcModels:{}, url:'',
  name:'', applied:null, micOk:false, mic:false, rec:null, peak:0, heardOnce:false, phone:'', phoneTimer:null, polls:{}, lineRaf:0, busy:false};
const WZ_STEPS=['hello','model','mic','phone','done'], WZ_NAMES={hello:'Hello', model:'Model', mic:'Microphone', phone:'Phone', done:'Done'};

// ---- talking to the server's /setup routes (keyed like /term; a 404 means "this server has no such route")
async function setupApi(path, body){
  for(let i=0;i<2;i++){
    if(!TERM.key && !(await termKeyLoad())) return {ok:false, _down:true, error:'my server did not answer'};
    const o=body===undefined?{headers:{'X-Luke-Key':TERM.key}, cache:'no-store'}:{method:'POST', headers:{'Content-Type':'application/json','X-Luke-Key':TERM.key}, body:JSON.stringify(body)};
    let r; try{ r=await fetch(path,o); }catch(e){ return {ok:false, _down:true, error:'my server did not answer'}; }
    if(r.status===403){ TERM.key=''; continue; }
    let d=null; try{ d=await r.json(); }catch(e){}
    if(r.status===404||r.status===405) return Object.assign({ok:false, error:'this server can’t do that yet'}, d||{}, {_missing:true});
    if(!r.ok) return Object.assign({ok:false, error:'the server answered '+r.status}, d||{});
    return d||{ok:false, error:'an empty answer'}; }
  return {ok:false, error:'my server refused the page’s key'}; }
const setupOk=d=>!!(d&&d.ok!==false&&!d._missing&&!d._down);
const whyOf=d=>String((d&&d.error)||'no answer').trim().replace(/\.$/,'');      // some of the server's reasons are whole sentences: the page adds the one full stop
async function setupState(){ const st=await setupApi('/setup/state'); if(st && typeof st.done==='boolean'){ WIZ.st=st; return st; } return null; }

// ---- the providers: what each is called, what it costs, how it connects
const PROV={
  claude_code:      {label:'Your Claude account', how:'signin', cost:'Uses your Claude plan’s limits; nothing is billed per use.', said:'Done. I’m answering through your Claude account.'},
  anthropic_api:    {label:'Claude with an API key', how:'key', cost:'Billed per use to your Anthropic account.', said:'Done. I’m using your Anthropic API key; it’s billed per use.',
                     url:'https://console.anthropic.com/settings/keys', where:'Make a key in the Anthropic Console.', hint:'sk-ant-…', check:v=>/^sk-ant-/.test(v)?'':'An Anthropic key starts with “sk-ant-”.'},
  openai_api:       {label:'ChatGPT with an API key', how:'key', cost:'Billed per use to your OpenAI account.', said:'Done. I’m using your OpenAI key; it’s billed per use.',
                     url:'https://platform.openai.com/api-keys', where:'Make a key on OpenAI’s platform site.', hint:'sk-…', check:v=>/^sk-/.test(v)?'':'An OpenAI key starts with “sk-”.'},
  openai_codex:     {label:'Your ChatGPT plan', how:'signin', tool:'Codex', cost:'Uses your ChatGPT plan’s limits.', said:'Done. I’m answering through your ChatGPT plan.'},
  gemini_api:       {label:'Gemini with an API key', how:'key', cost:'Billed per use to your Google AI Studio project.', said:'Done. I’m using your Gemini key.',
                     url:'https://aistudio.google.com/apikey', where:'Make a key in Google AI Studio.', hint:'Your Gemini key', check:v=>v.length>=30?'':'That key looks too short; copy the whole key.'},
  gemini_cli:       {label:'Your Google account', how:'signin', tool:'Gemini CLI', cost:'Uses your Google account’s Gemini allowance.', said:'Done. I’m answering through your Google account.'},
  openai_compatible:{label:'OpenRouter, Ollama or another server', how:'key', cost:'OpenRouter bills per use; Ollama and LM Studio run free on this PC.', said:'Done. I’m using that server.'},
  local:            {label:'A model on this PC', how:'local', cost:'Free; it runs on this PC’s graphics card and memory.', said:'Done. Switching to the model on this PC; it takes a moment to load.'},
};
const PROV_ORDER=['claude_code','anthropic_api','openai_codex','openai_api','gemini_cli','gemini_api','openai_compatible','local'];
// The cards: recommended first, then other services, then what runs on this PC. A card covers one or more providers
// (ChatGPT: the plan's sign-in, where the server offers it, or a key).
const WZ_CHOICES=[
  {id:'claude_code', group:'rec', title:'Your Claude account', badge:'Recommended', desc:'Pro or Max, through Claude Code’s own sign-in.', provs:['claude_code']},
  {id:'anthropic',   group:'svc', title:'Claude, with an API key', desc:'A key from the Anthropic Console.', provs:['anthropic_api']},
  {id:'openai',      group:'svc', title:'ChatGPT', desc:'OpenAI’s models.', provs:['openai_codex','openai_api'], ways:{openai_codex:'Sign in with ChatGPT', openai_api:'Use an API key'}},
  {id:'gemini',      group:'svc', title:'Gemini', desc:'Google’s models.', provs:['gemini_cli','gemini_api'], ways:{gemini_cli:'Sign in with Google', gemini_api:'Use an API key'}},
  {id:'openrouter',  group:'svc', title:'OpenRouter', desc:'Many makers’ models behind one key.', provs:['openai_compatible'], preset:'openrouter'},
  {id:'local',       group:'pc',  title:'A model on this PC', desc:'Download one, or use a folder you already have.', provs:['local']},
  {id:'localserver', group:'pc',  title:'Ollama or LM Studio', desc:'A model server already running here.', provs:['openai_compatible'], preset:'local'},
];
const WZ_GROUPS=[['rec','Recommended'],['svc','Other AI services'],['pc','On this PC']];
const PRESET_DEF={openrouter:{base_url:'https://openrouter.ai/api/v1', key_url:'https://openrouter.ai/settings/keys', needs_key:true},
  ollama:{base_url:'http://127.0.0.1:11434/v1', needs_key:false}, lmstudio:{base_url:'http://127.0.0.1:1234/v1', needs_key:false}};
const provInfo=p=>{ const st=WIZ.st||{}; if(p==='claude_code') return st.claude_code||{}; if(p==='anthropic_api') return Object.assign({}, (st.providers||{}).anthropic_api||{}, st.anthropic_api||{});
  return ((st.providers||{})[p])||{}; };
function offered(p){ const st=WIZ.st||{}; if(p==='claude_code'||p==='anthropic_api'||p==='local') return true;
  const x=(st.providers||{})[p]; return !!(x && x.offered!==false); }
function presets(){ const x=provInfo('openai_compatible'), out={};
  (Array.isArray(x.presets)?x.presets:[]).forEach(q=>{ if(q&&q.id) out[q.id]=Object.assign({}, PRESET_DEF[q.id]||{}, q); });
  if(!Object.keys(out).length) Object.assign(out, JSON.parse(JSON.stringify(PRESET_DEF)));
  return out; }
function choiceOffered(c){ const ps=c.provs.filter(offered); if(!ps.length) return false;
  if(c.preset==='openrouter') return !!presets().openrouter;
  return true; }
function choiceCost(c){ const ps=c.provs.filter(offered);
  if(c.id==='claude_code') return PROV.claude_code.cost;
  if(c.id==='openrouter') return 'Billed per use by OpenRouter.';
  if(c.id==='localserver') return 'Free when it runs on this PC.';
  if(c.id==='local'){ const g=((WIZ.st||{}).hardware||{}).gpu; return g?`Free; uses this PC’s ${g.vram_gb} GB of graphics memory.`:'Free, but slow without a graphics card.'; }
  if(ps.length>1) return c.id==='openai'?'Your ChatGPT plan’s limits, or billed per use with a key.':'Your Google account’s allowance, or billed per use with a key.';
  return PROV[ps[0]].cost; }
function provChoice(p){ if(p==='openai_api'||p==='openai_codex') return 'openai'; if(p==='gemini_api'||p==='gemini_cli') return 'gemini';
  if(p==='anthropic_api') return 'anthropic';
  if(p==='openai_compatible'){ return isRouterUrl(provInfo(p).base_url)?'openrouter':'localserver'; }
  return p; }
// An address decides which server answers: OpenRouter, one on this PC, or one somewhere else (luke_providers.leaves_pc).
const isRouterUrl=u=>/(?:^|[/.])openrouter\.ai(?:[:/]|$)/i.test(String(u||''));
function onThisPC(u){ try{ const h=new URL(String(u||'')).hostname.replace(/^\[|\]$/g,'').toLowerCase(); return h==='localhost'||h==='::1'||/^127(?:\.\d{1,3}){3}$/.test(h); }catch(e){ return false; } }
const urlHost=u=>{ try{ return new URL(String(u||'')).host; }catch(e){ return String(u||''); } };
const sameUrl=(a,b)=>String(a||'').trim().replace(/\/+$/,'').toLowerCase()===String(b||'').trim().replace(/\/+$/,'').toLowerCase();
function provLeaves(p){ return p==='local'?false:p==='openai_compatible'?!onThisPC(provInfo(p).base_url):true; }
// The company or server the words go to, by name.
function provWhere(p){ if(p==='claude_code'||p==='anthropic_api') return 'Anthropic'; if(p==='openai_api'||p==='openai_codex') return 'OpenAI';
  if(p==='gemini_api'||p==='gemini_cli') return 'Google'; if(p==='local') return 'this PC';
  const u=provInfo(p).base_url; return isRouterUrl(u)?'OpenRouter':onThisPC(u)?'this PC':urlHost(u)||'that server'; }
const planName=p=>p?String(p).charAt(0).toUpperCase()+String(p).slice(1):'';
// Is this provider ready to answer (signed in, key saved, a model downloaded and the server there)?
function provReady(p){ const x=provInfo(p);
  if(p==='claude_code') return !!(x.installed&&x.signed_in);
  if(p==='local'){ const l=(WIZ.st||{}).local||{}; return !!((l.models||[]).some(m=>m.ready) && l.server && l.server.installed); }
  if(PROV[p] && PROV[p].how==='signin') return !!(x.installed!==false && x.signed_in);
  if(p==='openai_compatible') return compatReady(x.base_url);
  return !!(x.key_set || x.connected || WIZ.svcOk[p]); }
// OpenRouter is ready with its key, any other server once it has answered at this very address: what is saved for one
// address says nothing about another (choosing Ollama used to pass on OpenRouter's key, and the other way round).
function compatReady(u){ const x=provInfo('openai_compatible'), mine=!!u && sameUrl(x.base_url,u);
  if(WIZ.svcOk.compat && sameUrl(WIZ.svcOk.compat,u)) return true;
  if(isRouterUrl(u)) return !!(presets().openrouter||{}).key_set || (mine && !!x.key_set);      // the server's own word on that very key, whichever server answers now
  return mine && !!x.connected; }
// The same for the card chosen in the wizard, whose address may not be the saved one.
function wizReady(p){ return p==='openai_compatible' ? compatReady(wizSvcUrl()) : provReady(p); }
const fmtGB=b=>(b/1073741824).toFixed(b>=10*1073741824?0:1);

// ---- boot: shown only when the server has the routes and says setup is not done
async function wizBoot(){
  const st=await Promise.race([setupState(), new Promise(r=>setTimeout(()=>r(null),4000))]);
  WIZ.avail=!!st; setupRows();
  if(st && !st.done){ const why=provWhyNobody(true); wizOpen(why?{step:'model'}:{}); if(why) wzNote('wzModelNote', why, 'bad'); }
  return !!(st && !st.done); }

// Nobody is chosen to answer because the settings could not be read (provider "" and the server's sentence about it), else
// ''. here: for the wizard's own Model step, where "Choose in Settings, Model" is not where he is.
function provWhyNobody(here){ const st=WIZ.st||{}, t=WIZ.avail&&st.provider===''?String(st.provider_error||'').trim():'';
  return here&&t ? t.replace(/\s*Choose[^.]*\bin Settings, Model\.$/,'')+' Choose here.' : t; }

// ---- opening and closing
function wizOpen(opt){ opt=opt||{}; const w=$('wizard'); if(!w) return;
  WIZ.open=true; WIZ.sheet=opt.only||''; w.hidden=false; w.classList.toggle('sheet',!!WIZ.sheet);
  app.inert=true; $('drawer').inert=true;
  $('wzDots').hidden=!!WIZ.sheet; $('wzClose').hidden=!WIZ.sheet; $('wzTitle').textContent=WIZ.sheet?'Settings › Model':'Set up Luke';
  if(WIZ.sheet){ wizShow('model',0); wizChoose(provChoice(WIZ.sheet), WIZ.sheet); }
  else { if(!quiet()){ w.classList.add('enter'); setTimeout(()=>w.classList.remove('enter'),500); } wizShow(opt.step||'hello',0);
    if(S.voiceOn && !opt.step){ try{ speak('Hello, I’m '+(CFG&&CFG.name||'Luke')+'. A few quick choices and we’re ready. What should I call you?'); }catch(e){} } } }
function wizClose(){ const w=$('wizard'); wizMicStop(); clearInterval(WIZ.phoneTimer); WIZ.phoneTimer=null; lineStop();
  if(ONB.step && WIZ.open && !WIZ.sheet) ONB.step='';
  WIZ.open=false; WIZ.sheet=''; w.hidden=true; app.inert=false; $('drawer').inert=false; }
// Settings > Model opens one choice as a sheet; its primary button applies that provider.
function wizSheet(p){ if(!WIZ.avail) return; const was=$('drawer').classList.contains('open'); wizOpen({only:p}); WIZ.fromDrawer=was; }
$('wzClose').onclick=()=>{ const back=WIZ.fromDrawer; wizClose(); setupRefresh(); if(back) setTimeout(()=>{ try{ $('s-provider').focus(); }catch(e){} },30); };
document.addEventListener('keydown',e=>{ if(e.key==='Escape' && WIZ.open && WIZ.sheet){ e.stopPropagation(); e.preventDefault(); $('wzClose').click(); } }, true);
$('wizard').addEventListener('keydown',e=>{
  if(e.key==='Enter' && e.target && e.target.id==='wz-name'){ e.preventDefault(); $('wzNext').click(); }
  else if(e.key==='Enter' && e.target && (e.target.id==='wz-key'||e.target.id==='wz-url')){ e.preventDefault(); $('wzSvcSave').click(); }
  else if(e.key==='Enter' && e.target && e.target.id==='wz-hf'){ e.preventDefault(); $('wzHfSave').click(); }
  else if(e.key==='Enter' && e.target && e.target.id==='wz-path'){ e.preventDefault(); $('wzScan').click(); } });

// ---- moving between steps
function wizShow(step, dir){ const w=$('wizard'), prev=WIZ.step; WIZ.step=step;
  if(prev==='mic' && step!=='mic') wizMicStop();
  if(prev==='phone' && step!=='phone'){ clearInterval(WIZ.phoneTimer); WIZ.phoneTimer=null; }
  ONB.step = (!WIZ.sheet && step==='hello') ? (ONB.step==='greet'?'greet':'name') : (ONB.step&&WIZ.open?'':ONB.step);
  w.querySelectorAll('.wzstep').forEach(s=>s.classList.toggle('on', s.dataset.step===step));
  const i=WZ_STEPS.indexOf(step);
  $('wzDots').innerHTML=WZ_STEPS.map((s,k)=>`<li class="${k<i?'done':''}"${k===i?' aria-current="step"':''}><span class="visually-hidden">Step ${k+1} of ${WZ_STEPS.length}: ${WZ_NAMES[s]}${k<i?', done':''}</span></li>`).join('');
  $('wzBack').hidden=!!WIZ.sheet || i===0; $('wzSkip').hidden=!!WIZ.sheet || step==='hello' || step==='done';
  $('wzNext').textContent=WIZ.sheet ? wizSheetLabel() : step==='done' ? 'Start Using Luke' : 'Continue';
  if(dir && !quiet()){ w.classList.add('moving'); w.classList.toggle('back', dir<0); clearTimeout(WIZ.moveT); WIZ.moveT=setTimeout(()=>w.classList.remove('moving','back'),350); }
  if(step!=='model') wzNote('wzModelNote','');
  if(step==='hello') wizHelloFill(); if(step==='model') wizModelFill(); if(step==='mic') wizMicFill(); if(step==='phone') wizPhoneFill(); if(step==='done') wizDoneFill();
  (step==='hello'||step==='done') ? lineStart(step==='hello'?'wzLine':'wzLine2') : lineStop();
  setTimeout(()=>{ const a=document.activeElement; if(a && a.closest('#wizard .wzpanel')) return;      // Continue was pressed at once and has put the focus on what is missing
    const h=w.querySelector('.wzstep.on .wzh'); if(h && !WIZ.sheet) h.focus({preventScroll:true}); else if(WIZ.sheet){ const c=[...w.querySelectorAll('.wzpanel:not([hidden]) input:not([type=radio]), .wzpanel:not([hidden]) button, .wzpanel:not([hidden]) summary')].find(x=>x.getClientRects().length); (c||$('wzClose')).focus({preventScroll:true}); } },40); }
function wizSheetLabel(){ const p=WIZ.prov||WIZ.sheet; return p==='local'?'Use This Model':p==='claude_code'?'Use My Claude Account':PROV[p]&&PROV[p].how==='signin'?'Use This Account':p==='openai_compatible'&&WIZ.choice==='localserver'?'Use This Server':'Use This Key'; }
$('wzBack').onclick=()=>{ const i=WZ_STEPS.indexOf(WIZ.step); if(i>0) wizShow(WZ_STEPS[i-1],-1); };
$('wzSkip').onclick=()=>{ const i=WZ_STEPS.indexOf(WIZ.step); if(i<WZ_STEPS.length-1) wizShow(WZ_STEPS[i+1],1); };
$('wzNext').onclick=async()=>{ if(WIZ.busy) return; WIZ.busy=true; const b=$('wzNext'); b.disabled=true;
  try{ if(await wizLeave()){ if(WIZ.sheet){ wizClose(); setupRefresh(); if(WIZ.fromDrawer) openDrawer(true); }
      else if(WIZ.step==='done') await wizFinish(); else wizShow(WZ_STEPS[WZ_STEPS.indexOf(WIZ.step)+1],1); } }
  finally{ WIZ.busy=false; b.disabled=false; } };
// What Continue does on each step before it moves on. False: stay (and say why, under the field).
async function wizLeave(){
  if(WIZ.step==='hello') return await wizHelloSave();
  if(WIZ.step==='model') return await wizModelApply();
  return true; }

// ---- step 1: Hello
function wizHelloFill(){ const inp=$('wz-name'); if(!inp.value && CFG && CFG.profile && CFG.profile.address) inp.value=CFG.profile.address;
  const g=S.greeting||'rundown'; document.querySelectorAll('input[name="wz-greet"]').forEach(r=>{ r.checked=r.value===g; }); greetFoot(); }
const GREET_FOOT={rundown:'A hello with a quick rundown of your projects.', hello:'Just a hello, nothing more.', none:'He opens quietly and waits for you.'};
function greetFoot(){ const r=document.querySelector('input[name="wz-greet"]:checked'); $('wz-greetFoot').textContent=GREET_FOOT[r?r.value:'rundown']; }
document.querySelectorAll('input[name="wz-greet"]').forEach(r=>r.onchange=()=>{ S.greeting=r.value; saveSettings(); try{ onbRowsSync(); }catch(e){} greetFoot(); });
function wzNote(id, text, kind){ const n=$(id); if(!n) return; n.textContent=text||''; n.className='fieldnote'+(kind?' '+kind:''); }
const nameCheck=v=>!v?'':nameFrom(v)?'':'That doesn’t look like a name. Try just your first name, or leave it empty.';
$('wz-name').addEventListener('blur',()=>{ const m=nameCheck($('wz-name').value.trim()); $('wz-name').classList.toggle('bad',!!m); wzNote('wz-nameNote', m||'Optional. Saved in your profile on this PC.', m?'bad':''); });
$('wz-name').addEventListener('input',()=>{ if($('wz-name').classList.contains('bad')) $('wz-name').dispatchEvent(new Event('blur')); });
async function wizHelloSave(){ const v=$('wz-name').value.trim(), m=nameCheck(v);
  if(m){ $('wz-name').classList.add('bad'); wzNote('wz-nameNote', m, 'bad'); $('wz-name').focus(); return false; }
  const n=v?nameFrom(v):'', cur=(CFG&&CFG.profile&&CFG.profile.address)||'';
  if(n && n!==cur){ const ok=await saveName(n); if(!ok) wzNote('wz-nameNote','I couldn’t save that to your profile; you can set it later in Settings.','bad'); }
  WIZ.name=n||cur; const r=document.querySelector('input[name="wz-greet"]:checked'); S.greeting=r?r.value:'rundown'; saveSettings();
  try{ onbRowsSync(); }catch(e){} try{ localStorage.setItem('luke.onboarded','1'); }catch(e){}
  ONB.step=''; return true; }
// Voice on the Hello step (hold the talk key): the same answers the chat-style onboarding takes, put into the form.
function wizVoice(text){ if(!WIZ.open || WIZ.sheet || WIZ.step!=='hello') return false;
  const say=t=>{ $('wzSaid').textContent=t; if(S.voiceOn){ try{ speak(t); }catch(e){} } };
  const g=greetFrom(text);
  if(ONB.step==='greet' || (g && !nameFrom(text))){
    if(!g){ say('Just a hello, a hello with a quick rundown, or nothing at all?'); return true; }
    document.querySelectorAll('input[name="wz-greet"]').forEach(r=>{ r.checked=r.value===g; }); S.greeting=g; saveSettings(); greetFoot();
    ONB.step='name'; say(`${GREET_WORDS[g].charAt(0).toUpperCase()+GREET_WORDS[g].slice(1)} it is. Press Continue when you’re ready.`); return true; }
  const n=nameFrom(text);
  if(!n){ say('I didn’t catch a name. What should I call you?'); return true; }
  $('wz-name').value=n; $('wz-name').classList.remove('bad'); wzNote('wz-nameNote','Optional. Saved in your profile on this PC.');
  saveName(n).then(ok=>{ if(ok) WIZ.name=n; });
  ONB.step='greet'; say(`Nice to meet you, ${n}. When you open me, should I say just a hello, a hello with a quick rundown of your projects, or nothing?`); return true; }

// ---- step 2: Model
function wizModelFill(){ const st=WIZ.st||{};
  const box=$('wzGroups'); box.hidden=!!WIZ.sheet; $('wzBrainNote').hidden=!!WIZ.sheet; $('wzModelLead').hidden=!!WIZ.sheet;
  $('wzModelH').textContent=WIZ.sheet?(PROV[WIZ.sheet]?PROV[WIZ.sheet].label:'Model'):'Who should do Luke’s thinking?';
  if(!WIZ.sheet){
    box.innerHTML=WZ_GROUPS.map(([g,title])=>{ const cs=WZ_CHOICES.filter(c=>c.group===g && choiceOffered(c)); if(!cs.length) return '';
      return `<div class="wzgroup ${g}"><h3 class="wzgh" id="wzg-${g}">${esc(title)}</h3><div class="wzcards" role="radiogroup" aria-labelledby="wzg-${g}">${cs.map(c=>
        `<button type="button" class="wzcard" role="radio" aria-checked="false" tabindex="-1" data-choice="${c.id}"><span class="wzct">${esc(c.title)}${c.badge?` <em class="wzrec">${esc(c.badge)}</em>`:''}</span><span class="wzcd">${esc(c.desc)}</span><span class="wzcost">${esc(choiceCost(c))}</span></button>`).join('')}</div></div>`; }).join('');
    const cards=[...box.querySelectorAll('.wzcard')];
    cards.forEach((c,k)=>{ c.onclick=()=>wizChoose(c.dataset.choice);
      c.onkeydown=e=>{ const d={ArrowRight:1,ArrowDown:1,ArrowLeft:-1,ArrowUp:-1}[e.key]; if(!d) return; e.preventDefault(); const n=cards[(k+d+cards.length)%cards.length]; n.focus(); wizChoose(n.dataset.choice); }; });
    const want=WIZ.choice || (st.provider?provChoice(st.provider):'claude_code');
    wizChoose(want, WIZ.prov || st.provider, true); try{ wizCardsFirstIn(); }catch(e){} }
  wzNote('wzModelNote',''); }
function wizChoose(choice, prov, quietly){ const c=WZ_CHOICES.find(x=>x.id===choice)||WZ_CHOICES[0];
  WIZ.choice=c.id; const ps=c.provs.filter(offered); WIZ.prov=(prov&&ps.includes(prov))?prov:ps[0];
  document.querySelectorAll('#wzGroups .wzcard').forEach(b=>{ const on=b.dataset.choice===c.id; b.setAttribute('aria-checked',String(on)); b.tabIndex=on?0:-1; });
  const panel=c.id==='claude_code'?'claude_code':c.id==='local'?'local':'svc';
  document.querySelectorAll('#wizard .wzpanel').forEach(p=>{ const show=p.dataset.panel===panel; if(show && p.hidden && !quietly && !quiet()){ p.classList.remove('reveal'); void p.offsetWidth; p.classList.add('reveal'); } p.hidden=!show; });
  if(panel==='claude_code') wizClaudeFill(); else if(panel==='local') wizLocalFill(); else wizSvcFill();
  if(WIZ.sheet) $('wzNext').textContent=wizSheetLabel();
  wzNote('wzModelNote',''); }
// Continue stays on the Model step: why is said beside the button, and the panel that puts it right comes into view with
// the focus on its first control.
function wizStay(why){ wzNote('wzModelNote', why, 'bad');
  const p=document.querySelector('#wizard .wzpanel:not([hidden])'); if(!p) return false;
  try{ p.scrollIntoView({block:p.offsetHeight>$('wzBody').clientHeight?'start':'center', behavior:quiet()?'auto':'smooth'}); }catch(e){}
  const c=[...p.querySelectorAll('input:not([type=radio]), select, button:not(.howbtn), summary')].find(x=>x.getClientRects().length && !x.disabled);
  if(c) c.focus({preventScroll:true});
  return false; }
// Continue on the Model step: the chosen provider, if it is ready, becomes the one Luke uses.
async function wizModelApply(){ const p=WIZ.prov;
  if(!p) return wizStay('Pick one, or skip this for now.');
  if(p==='local') return await wizLocalApply();
  if(!wizReady(p)) return wizStay((PROV[p].how==='signin'?(provInfo(p).installed===false?`Install ${p==='claude_code'?'Claude Code':PROV[p].tool||'it'} first`:'Sign in first'):WIZ.choice==='localserver'?'Connect to the server first':'Check and save a key first')+(WIZ.sheet?'.':', or skip this for now.'));
  const body={provider:p}; const m=$('wz-svcmodel'); if(PROV[p].how!=='signin'&&p!=='anthropic_api'&&!$('wzSvcModelF').hidden&&m.value) body.model=m.value;
  if(p==='openai_compatible') body.base_url=wizSvcUrl();
  return await wizApply(body); }
async function wizApply(body){ const d=await setupApi('/setup/provider', body);
  if(!setupOk(d)) return wizStay('That didn’t take: '+whyOf(d)+'.');
  WIZ.applied=Object.assign({}, body); await refreshProvider(); return true; }

// Claude account: install Claude Code if missing, then sign in (the browser opens); the page watches /setup/state.
function wizClaudeFill(){ const c=provInfo('claude_code'), s=$('wzClaudeState');
  $('wzClaudeInstall').hidden=!!c.installed; $('wzClaudeLogin').hidden=!c.installed || !!c.signed_in;
  if(!c.installed) s.textContent='Claude Code isn’t installed on this PC yet. Luke installs it with Anthropic’s own installer.';
  else if(!c.signed_in) s.textContent='Claude Code is installed. Sign in with your Claude account; your browser opens for it.';
  else s.innerHTML=`<span class="ok">Signed in</span>${c.plan?', '+esc(planName(c.plan))+' plan':''}.`; }
$('wzClaudeInstall').onclick=async()=>{ const b=$('wzClaudeInstall'); b.disabled=true; wzNote('wzClaudeNote','');
  const d=await setupApi('/setup/claude/install',{});
  if(!setupOk(d)){ wzNote('wzClaudeNote','It didn’t install: '+whyOf(d)+'.','bad'); b.disabled=false; return; }
  const r=await wizJob(d.job, $('wzClaudeProg'), 'Installing Claude Code');
  b.disabled=false; if(!r.ok){ wzNote('wzClaudeNote','It didn’t install: '+whyOf(r)+'. Try again, or install Claude Code yourself and press Sign In.','bad'); return; }
  await setupState(); wizClaudeFill(); pulse($('wzClaudeState')); };
$('wzClaudeLogin').onclick=()=>wizLogin('claude_code', '/setup/claude/login', {}, $('wzClaudeState'), 'wzClaudeNote', wizClaudeFill);
async function wizLogin(p, route, body, stateEl, noteId, fill){ wzNote(noteId,'');
  const d=await setupApi(route, body);
  if(!setupOk(d)){ wzNote(noteId,'Sign-in didn’t start: '+whyOf(d)+'.','bad'); return; }
  stateEl.textContent='Finish signing in in your browser. I’ll notice when you’re done.';
  clearInterval(WIZ.polls[p]); const t0=Date.now();
  WIZ.polls[p]=setInterval(async()=>{ if(Date.now()-t0>300000){ clearInterval(WIZ.polls[p]); wzNote(noteId,'I didn’t see a sign-in within five minutes. Press Sign In to try again.','bad'); fill(); return; }
    await setupState(); if(provInfo(p).signed_in){ clearInterval(WIZ.polls[p]); fill(); pulse(stateEl); setupRows(); } }, 2000); }

// One panel for every key or sign-in service.
// OpenRouter's address is fixed; the field is only for a server of his own, and keeps what he typed.
function wizSvcUrl(){ return WIZ.choice==='openrouter' ? (presets().openrouter||PRESET_DEF.openrouter).base_url : $('wz-url').value.trim(); }
const localSrvWhere=u=>onThisPC(u)?'Free; nothing leaves this PC.':`What you say goes to ${urlHost(u)||'that server'}.`;
function wizSvcFill(){ const c=WZ_CHOICES.find(x=>x.id===WIZ.choice), p=WIZ.prov, P=PROV[p]||{}, x=provInfo(p);
  const ps=c.provs.filter(offered), ways=$('wzSvcWays');
  ways.hidden=ps.length<2 || !!WIZ.sheet;
  if(ps.length>1){ ways.innerHTML=ps.map(q=>`<label><input type="radio" name="wz-way" value="${q}"${q===p?' checked':''}><span>${esc(c.ways[q])}</span></label>`).join('');
    ways.querySelectorAll('input').forEach(r=>r.onchange=()=>{ WIZ.prov=r.value; wizSvcFill(); }); }
  const isLocalSrv=c.id==='localserver', isRouter=c.id==='openrouter', signin=P.how==='signin';
  const pre=presets(), local=pre.ollama&&pre.ollama.running?pre.ollama:pre.lmstudio&&pre.lmstudio.running?pre.lmstudio:(pre.ollama||PRESET_DEF.ollama);
  $('wzSvcSign').hidden=!signin; $('wzSvcKey').hidden=signin||isLocalSrv; $('wzSvcUrlF').hidden=!isLocalSrv; $('wzSvcSave').hidden=signin;
  $('wzSvcSave').textContent=isLocalSrv?'Connect':'Check & Save';
  if(isLocalSrv && (!$('wz-url').value.trim() || isRouterUrl($('wz-url').value))) $('wz-url').value=(x.base_url&&!isRouterUrl(x.base_url))?x.base_url:local.base_url;
  const url=isRouter?pre.openrouter.key_url:(P.url||'');
  $('wzKeyWhere').textContent=isRouter?'Make a key on OpenRouter.':(P.where||'Make a key.'); $('wzKeyOpen').dataset.url=url; $('wzKeyOpen').hidden=!url;
  $('wz-key').placeholder=isRouter?'sk-or-…':(P.hint||'Your key'); $('wz-key').value=''; $('wz-key').classList.remove('bad');
  wzNote('wz-keyNote','Stored in this PC’s credential store; Luke never shows it again.'); wzNote('wzSvcNote','');
  const s=$('wzSvcState');
  if(signin){ $('wzSvcInstall').hidden=x.installed!==false; $('wzSvcInstall').textContent='Install '+(P.tool||'it'); $('wzSvcLogin').hidden=x.installed===false||!!x.signed_in;
    s.innerHTML=x.signed_in?`<span class="ok">Signed in</span>${x.plan?', '+esc(planName(x.plan))+' plan':''}. ${esc(P.cost)}`:esc(`Signs in through ${P.tool||'the maker’s own program'}; your browser opens for it. ${P.cost}`); }
  else if(isLocalSrv) wizLocalSrvState();
  else s.innerHTML=(wizReady(p)?'<span class="ok">A key is saved.</span> Paste a new one to replace it. ':'')+esc(isRouter?'Billed per use by OpenRouter.':P.cost);
  wizSvcModels(p); }
function wizLocalSrvState(){ const pre=presets(), u=wizSvcUrl(), run=[['ollama','Ollama'],['lmstudio','LM Studio']].find(([id])=>pre[id]&&pre[id].running&&onThisPC(u));
  $('wzSvcState').textContent=(run?run[1]+' is running on this PC. ':onThisPC(u)?'Start Ollama or LM Studio, then connect. ':'')+localSrvWhere(u); }
$('wz-url').addEventListener('input',()=>{ if(WIZ.choice==='localserver'){ wizLocalSrvState(); wizSvcModels(WIZ.prov); } });
// The models a key or a server gave. For an OpenAI-compatible server, only those of the address on the card.
function wizSvcModels(p){ const f=$('wzSvcModelF'), sel=$('wz-svcmodel'), x=provInfo(p), compat=p==='openai_compatible', u=compat?wizSvcUrl():'';
  const list=compat ? (WIZ.svcModels.compat&&sameUrl(WIZ.svcOk.compat,u)?WIZ.svcModels.compat:sameUrl(x.base_url,u)&&Array.isArray(x.models)?x.models:[])
    : WIZ.svcModels[p]||(Array.isArray(x.models)?x.models:[]);
  if(p==='anthropic_api'||!list.length){ f.hidden=true; return; }
  f.hidden=false; sel.innerHTML=''; list.forEach(m=>{ const id=typeof m==='string'?m:m.id; sel.add(new Option(typeof m==='string'?m:(m.name||m.id), id)); });
  if(x.model && list.some(m=>(m.id||m)===x.model)) sel.value=x.model;
  $('wz-svcmodelFoot').textContent=list.length+' available.'; }
$('wzKeyOpen').onclick=()=>{ const u=$('wzKeyOpen').dataset.url; if(u) window.open(u,'_blank','noopener'); };
const keyCheck=(p,v)=>{ if(!v) return 'Paste the key first.'; if(/\s/.test(v)) return 'A key has no spaces; copy it again.'; if(v.length<20) return 'That key looks too short; copy the whole key.';
  return WIZ.choice==='openrouter'?(/^sk-or-/.test(v)?'':'An OpenRouter key starts with “sk-or-”.'):(PROV[p].check?PROV[p].check(v):''); };
$('wz-key').addEventListener('blur',()=>{ const v=$('wz-key').value.trim(); if(!v) return; const m=keyCheck(WIZ.prov,v); $('wz-key').classList.toggle('bad',!!m); wzNote('wz-keyNote', m||'Looks right. Check & Save tests it with the service.', m?'bad':''); });
const urlCheck=v=>!v?'Write the server’s address.':/^https?:\/\/[^\s/]+/i.test(v)?'':'Write it as http://host:port/v1.';
$('wz-url').addEventListener('blur',()=>{ const m=urlCheck(wizSvcUrl()); $('wz-url').classList.toggle('bad',!!m); wzNote('wz-urlNote',m,m?'bad':''); });
$('wzSvcSave').onclick=async()=>{ const p=WIZ.prov, b=$('wzSvcSave'), url=wizSvcUrl(), key=$('wz-key').value.trim(), local=WIZ.choice==='localserver';
  if(local){ const m=urlCheck(wizSvcUrl()); if(m){ $('wz-url').classList.add('bad'); wzNote('wz-urlNote',m,'bad'); return; } }
  else { if(!key && wizReady(p)){ wzNote('wz-keyNote', `A key is already saved. Press ${$('wzNext').textContent}, or paste a new one to replace it.`,'ok'); return; }
    const m=keyCheck(p,key); if(m){ $('wz-key').classList.add('bad'); wzNote('wz-keyNote',m,'bad'); $('wz-key').focus(); return; } }
  b.disabled=true; wzNote('wzSvcNote', local?'Connecting…':'Checking the key…');
  const body=p==='anthropic_api'?{key}:Object.assign({provider:p}, local?{}:{key}, p==='openai_compatible'?{base_url:url}:{});
  const d=await setupApi(p==='anthropic_api'?'/setup/anthropic/key':'/setup/key', body); b.disabled=false;
  if(!setupOk(d)){ wzNote('wzSvcNote',(local?'I couldn’t reach it: ':'The key was refused: ')+whyOf(d)+'.','bad'); return; }
  $('wz-key').value=''; wzNote('wzModelNote',''); if(p==='openai_compatible'){ WIZ.svcOk.compat=url; WIZ.svcModels.compat=Array.isArray(d.models)?d.models:null; }
  else { WIZ.svcOk[p]=true; if(Array.isArray(d.models)) WIZ.svcModels[p]=d.models; }
  await setupState(); wizSvcFill(); wzNote('wzSvcNote', local?'Connected.':'Key checked and saved.','ok'); pulse($('wzSvcState')); };
$('wzSvcInstall').onclick=async()=>{ const p=WIZ.prov, b=$('wzSvcInstall'); b.disabled=true;
  const d=await setupApi('/setup/cli/install',{provider:p}); if(!setupOk(d)){ b.disabled=false; wzNote('wzSvcNote','It didn’t install: '+whyOf(d)+'.','bad'); return; }
  const r=await wizJob(d.job, $('wzSvcProg'), 'Installing'); b.disabled=false;
  if(!r.ok){ wzNote('wzSvcNote','It didn’t install: '+whyOf(r)+'.','bad'); return; } await setupState(); wizSvcFill(); };
$('wzSvcLogin').onclick=()=>wizLogin(WIZ.prov, '/setup/cli/login', {provider:WIZ.prov}, $('wzSvcState'), 'wzSvcNote', wizSvcFill);

// A model on this PC: hardware, recommended downloads (marked when too big), any Hugging Face file, a folder of models.
function wizLocalFill(){ const st=WIZ.st||{}, h=st.hardware||{}, g=h.gpu, l=st.local||{};
  $('wzHw').textContent=`This PC: ${h.os?h.os+' · ':''}${h.ram_gb?h.ram_gb+' GB memory · ':''}${g?g.name+', '+g.vram_gb+' GB graphics memory':'no graphics card Luke can use, so local models will be slow'}.`;
  const vram=g?g.vram_gb:0, have=(l.models||[]), rows=[];
  have.forEach(m=>rows.push({id:m.id, repo:m.repo, file:m.file, size_gb:m.size_gb, ready:!!m.ready, downloading:!!m.downloading, note:''}));
  (l.recommended||[]).forEach(r=>{ if(!rows.some(x=>x.id===r.id||(x.repo===r.repo&&x.file===r.file))) rows.push(Object.assign({ready:false}, r)); });
  const box=$('wzModels');
  box.innerHTML=rows.map(r=>{ const big=!r.ready && r.min_vram_gb!=null && r.min_vram_gb>vram;
    const fit=r.ready?'<span class="fit have">Downloaded</span>':r.downloading?'<span class="fit have">Downloading…</span>':big?`<span class="fit big">Too big for this graphics card (needs ${r.min_vram_gb} GB)</span>`:'<span class="fit">Fits this PC</span>';
    return `<button type="button" class="wzm" role="radio" aria-checked="false" tabindex="-1" data-id="${esc(r.id)}"><span class="rd" aria-hidden="true"></span><span><b>${esc(r.id)}</b><small>${r.size_gb?esc(r.size_gb)+' GB':''}${r.note?' · '+esc(r.note):''}</small></span>${fit}</button>`; }).join('');
  WIZ.localRows=rows;
  const pick=WIZ.localPick&&!WIZ.localPick.path?rows.find(r=>r.id===WIZ.localPick.id):null;
  const first=pick||rows.find(r=>r.ready)||rows.find(r=>!(r.min_vram_gb>vram))||rows[0];
  radioList(box, id=>{ const r=WIZ.localRows.find(x=>x.id===id); WIZ.localPick=r; clearFound(); localCost(); }, first&&first.id);
  if(WIZ.localPick && WIZ.localPick.path && $('wzFound').querySelector('.wzm[aria-checked="true"]')) clearRecommended();
  else WIZ.localPick=first||null;
  const sug=Array.isArray(l.folders)&&l.folders.length?l.folders:(/win/i.test(h.os||(CFG&&CFG.platform)||'win')?['~\\.ollama\\models','~\\.lmstudio\\models','~\\Downloads']:['~/.ollama/models','~/.lmstudio/models','~/Downloads']);
  $('wzSugg').innerHTML=sug.map(s=>`<button type="button" class="askbtn" data-p="${esc(s)}">${esc(s)}</button>`).join('');
  $('wzSugg').querySelectorAll('button').forEach(b=>b.onclick=()=>{ $('wz-path').value=b.dataset.p; $('wzScan').click(); });
  $('wz-paths').innerHTML=sug.map(s=>`<option value="${esc(s)}">`).join('');
  const t=(st.huggingface||{}); wzNote('wz-hfNote', t.token_set?`Signed in to Hugging Face${t.user?' as '+t.user:''}.`:'', t.token_set?'ok':'');
  localCost(); }
// A radio list of rows (.wzm): click or arrow keys choose; the chosen one is the Tab stop.
function radioList(box, onPick, initial){ const rows=[...box.querySelectorAll('.wzm')];
  const set=id=>{ rows.forEach(r=>{ const on=r.dataset.id===id; r.setAttribute('aria-checked',String(on)); r.tabIndex=on?0:-1; }); onPick(id); };
  rows.forEach((r,k)=>{ r.onclick=()=>set(r.dataset.id); r.onkeydown=e=>{ const d={ArrowDown:1,ArrowRight:1,ArrowUp:-1,ArrowLeft:-1}[e.key]; if(!d) return; e.preventDefault(); const n=rows[(k+d+rows.length)%rows.length]; n.focus(); set(n.dataset.id); }; });
  if(initial!=null && rows.some(r=>r.dataset.id===initial)){ rows.forEach(r=>{ const on=r.dataset.id===initial; r.setAttribute('aria-checked',String(on)); r.tabIndex=on?0:-1; }); }
  else if(rows[0]) rows[0].tabIndex=0; }
function clearFound(){ $('wzFound').querySelectorAll('.wzm').forEach(r=>{ r.setAttribute('aria-checked','false'); }); }
function clearRecommended(){ $('wzModels').querySelectorAll('.wzm').forEach(r=>{ r.setAttribute('aria-checked','false'); }); }
function localCost(){ const p=WIZ.localPick, l=((WIZ.st||{}).local)||{}, srv=!(l.server&&l.server.installed), custom=$('wz-repo').value.trim()||$('wz-file').value.trim();
  const dl=$('wzDownload'); dl.hidden=!custom && !!(p&&(p.ready||p.path));
  dl.textContent=custom?'Download':p&&p.size_gb?`Download (${p.size_gb} GB)`:'Download';
  $('wzDlCost').textContent=(srv?'Also downloads the model server (about 30 MB). ':'')+(p&&p.ready&&!custom?'Ready to use.':p&&p.path&&!custom?'Used where it is; nothing to download.':''); }
const repoCheck=v=>!v?'':/^[\w.-]+\/[\w.-]+$/.test(v)?'':'Write it as owner/name, as on the model’s page.';
const fileCheck=v=>!v?'':/\.gguf$/i.test(v)?'':'Luke runs GGUF files: the name ends in .gguf.';
[['wz-repo',repoCheck,'wz-repoNote'],['wz-file',fileCheck,'wz-fileNote']].forEach(([id,fn,note])=>{ const i=$(id);
  i.addEventListener('blur',()=>{ const m=fn(i.value.trim()); i.classList.toggle('bad',!!m); wzNote(note,m,m?'bad':''); });
  i.addEventListener('input',()=>{ if(i.value.trim()){ clearRecommended(); clearFound(); } localCost(); if(i.classList.contains('bad')) i.dispatchEvent(new Event('blur')); }); });
$('wzHfSave').onclick=async()=>{ const v=$('wz-hf').value.trim();
  if(!v||v.length<10||/\s/.test(v)){ $('wz-hf').classList.add('bad'); wzNote('wz-hfNote','Paste the whole token (it starts with hf_).','bad'); return; }
  $('wzHfSave').disabled=true; const d=await setupApi('/setup/hf/token',{token:v}); $('wzHfSave').disabled=false;
  if(!setupOk(d)){ wzNote('wz-hfNote','The token was refused: '+whyOf(d)+'.','bad'); return; }
  $('wz-hf').value=''; $('wz-hf').classList.remove('bad'); wzNote('wz-hfNote','Signed in to Hugging Face'+(d.user?' as '+d.user:'')+'.','ok'); await setupState(); };
const pathCheck=v=>!v?'Write a folder, or pick one below.':/^(?:[a-z]:[\\/]|\\\\|\/|~)/i.test(v)?'':'Write the whole folder path, starting with its drive, such as D:\\Models.';
$('wzScan').onclick=async()=>{ const v=$('wz-path').value.trim(), m=pathCheck(v);
  if(m){ $('wz-path').classList.add('bad'); wzNote('wz-pathNote',m,'bad'); return; } $('wz-path').classList.remove('bad');
  $('wzScan').disabled=true; wzNote('wz-pathNote','Looking for models…'); const d=await setupApi('/setup/local/scan',{path:v}); $('wzScan').disabled=false;
  if(!setupOk(d)){ wzNote('wz-pathNote','I couldn’t look there: '+whyOf(d)+'.','bad'); return; }
  const ms=Array.isArray(d.models)?d.models:[]; WIZ.found=ms;
  wzNote('wz-pathNote', ms.length?`${ms.length} model${ms.length>1?'s':''} found. Used where they are; nothing is copied.`:'No GGUF models in that folder.', ms.length?'ok':'bad');
  $('wzFound').innerHTML=ms.map(x=>{ const meta=[x.size_gb!=null?x.size_gb+' GB':'', x.quant||'', x.params||'', x.format&&x.format!=='gguf'?x.format:''].filter(Boolean).join(' · ');
    return `<button type="button" class="wzm" role="radio" aria-checked="false" tabindex="-1" data-id="${esc(x.path)}"><span class="rd" aria-hidden="true"></span><span><b>${esc(x.name||x.path)}</b><small>${esc(meta)}</small></span>${x.fits===false?'<span class="fit big">Too big for this PC</span>':'<span class="fit">Fits this PC</span>'}</button>`; }).join('');
  radioList($('wzFound'), id=>{ const x=WIZ.found.find(f=>f.path===id); WIZ.localPick={path:x.path, id:x.name||x.path, ready:true, size_gb:x.size_gb}; clearRecommended(); localCost(); }); };
$('wz-path').addEventListener('blur',()=>{ const v=$('wz-path').value.trim(); if(!v) return; const m=pathCheck(v); $('wz-path').classList.toggle('bad',!!m); wzNote('wz-pathNote',m||'Used where it is; nothing is copied.',m?'bad':''); });
// Download: the model server first when it is missing, then the model; each with its own bar.
async function wizEnsureServer(){ const l=((WIZ.st||{}).local)||{}; if(l.server&&l.server.installed) return true;
  const d=await setupApi('/setup/local/server',{}); if(!setupOk(d)){ wzNote('wzDlNote','The model server didn’t download: '+whyOf(d)+'.','bad'); return false; }
  const r=await wizJob(d.job, $('wzSrvProg'), 'Model server'); if(!r.ok){ wzNote('wzDlNote','The model server didn’t download: '+whyOf(r)+'. Try again.','bad'); return false; }
  await setupState(); return true; }
$('wzDownload').onclick=async()=>{ const b=$('wzDownload'); let pick=WIZ.localPick; const repo=$('wz-repo').value.trim(), file=$('wz-file').value.trim();
  if(repo||file){ const m=repoCheck(repo)||fileCheck(file)||(!repo?'Write the repository too.':!file?'Write the file’s name too.':'');
    if(m){ wzNote('wzDlNote',m,'bad'); return; } pick={repo, file, id:file.replace(/\.gguf$/i,'')}; }
  if(!pick||!pick.repo){ wzNote('wzDlNote','Pick a model, or name one from Hugging Face.','bad'); return; }
  b.disabled=true; wzNote('wzDlNote','');
  try{ if(!(await wizEnsureServer())) return;
    const d=await setupApi('/setup/local/download',{repo:pick.repo, file:pick.file});
    if(!setupOk(d)){ wzNote('wzDlNote','The download didn’t start: '+whyOf(d)+'.','bad'); return; }
    const r=await wizJob(d.job, $('wzDlProg'), pick.id);
    if(!r.ok){ wzNote('wzDlNote','The download stopped: '+whyOf(r)+'. Press Download to try again.','bad'); return; }
    await setupState(); const have=(((WIZ.st||{}).local||{}).models||[]).find(m=>(m.repo===pick.repo&&m.file===pick.file)||m.id===pick.id);
    WIZ.localPick=have?Object.assign({},have,{ready:true}):Object.assign({},pick,{ready:true}); $('wz-repo').value=''; $('wz-file').value='';
    wizLocalFill(); wzNote('wzDlNote', WIZ.sheet?'Downloaded. Press Use This Model to switch to it.':'Downloaded. Luke will use it when you continue.','ok'); }
  finally{ b.disabled=false; } };
async function wizLocalApply(){ const p=WIZ.localPick;
  if(!p || !p.ready) return wizStay((p?'Download it first':'Pick a model')+(WIZ.sheet?'.':', or skip this for now.'));
  if(!(await wizEnsureServer())) return wizStay('The model server is needed first.');
  return await wizApply(p.path?{provider:'local', local_path:p.path}:{provider:'local', local_model:p.id}); }
// Polls /setup/job and drives a progress bar. Resolves {ok, error}.
function wizJob(id, el, label){ return new Promise(res=>{ const bar=el.querySelector('.bar'), fill=bar.querySelector('i'), foot=el.querySelector('.foot');
  el.hidden=false; el.className='wzprog unknown'; fill.style.width=''; foot.textContent=label+': starting…'; bar.removeAttribute('aria-valuenow');
  if(!id){ el.className='wzprog failed'; foot.textContent=label+': the server gave no job to follow.'; res({ok:false, error:'no job'}); return; }
  let misses=0;
  const tick=async()=>{ const d=await setupApi('/setup/job?id='+encodeURIComponent(id));
    if(d._missing||d._down){ if(++misses>5){ el.className='wzprog failed'; foot.textContent=label+': lost track of it.'; res({ok:false, error:'the server lost track of it'}); return; } return setTimeout(tick,1000); }
    misses=0; const done=+d.done_bytes||0, tot=+d.total_bytes||0;
    if(d.state==='error'){ el.className='wzprog failed'; foot.textContent=label+': stopped.'; res({ok:false, error:d.error||'it failed'}); return; }
    if(d.state==='done'){ el.className='wzprog done'; fill.style.width='100%'; bar.setAttribute('aria-valuenow','100'); foot.textContent=label+': done.'; res({ok:true}); return; }
    if(tot>0){ const pc=Math.min(100,Math.round(done/tot*100)); el.className='wzprog'; fill.style.width=pc+'%'; bar.setAttribute('aria-valuemin','0'); bar.setAttribute('aria-valuemax','100'); bar.setAttribute('aria-valuenow',String(pc));
      foot.textContent=`${label}: ${fmtGB(done)} of ${fmtGB(tot)} GB (${pc}%)`; }
    else { el.className='wzprog unknown'; foot.textContent=label+(done?`: ${fmtGB(done)} GB so far`:': working…'); }
    setTimeout(tick,600); };
  tick(); }); }

// ---- step 3: the microphone
function wizMicFill(){ if(!WIZ.mic){ $('wzMicSay').hidden=true; $('wzPhrase').hidden=true; $('wzMeter').hidden=true; }
  if(!navigator.mediaDevices||!window.AudioWorkletNode){ $('wzMicStart').hidden=true; $('wzMicState').textContent='This browser can’t reach a microphone. Luke still works by typing; Edge or Chrome can listen.'; } }
$('wzMicStart').onclick=async()=>{ $('wzMicState').textContent='Opening the microphone…'; WIZ.mic=true; WIZ.peak=0; WIZ.heardOnce=false;
  try{ await openCapture(); }
  catch(e){ WIZ.mic=false; $('wzMicState').textContent=(e&&(e.name==='NotAllowedError'||e.name==='SecurityError'))?'The microphone is blocked. Allow it with the icon in the address bar, then press Start the Check again.':'The microphone didn’t open'+(e&&e.message?': '+e.message:'')+'.'; return; }
  if(!WIZ.mic||WIZ.step!=='mic'){ wizMicStop(); return; }
  $('wzMeter').hidden=false; $('wzPhrase').hidden=false; $('wzMicSay').hidden=false; $('wzMicStart').textContent='Check Again';
  $('wzMicState').textContent='Say something; the bar should move.'; };
// Every block from the microphone comes here while the check has it (capFeed in 21-hold-talk-vocab.js).
function wizMicFeed(b){ let s=0; for(let i=0;i<b.length;i++) s+=b[i]*b[i]; const rms=Math.sqrt(s/b.length), lv=Math.min(1, rms*14);
  const el=$('wzLevel'); if(el) el.style.transform=`scaleX(${lv.toFixed(3)})`; const m=$('wzMeter'); if(m) m.setAttribute('aria-valuenow', String(Math.round(lv*100)));
  WIZ.peak=Math.max(WIZ.peak, rms);
  if(!WIZ.heardOnce && rms>0.01 && !WIZ.rec){ WIZ.heardOnce=true; $('wzMicState').textContent='I can hear you. Now press Say the Test Phrase.'; }
  if(WIZ.rec){ WIZ.rec.push(b); if(WIZ.rec.length>=Math.round(4/0.032)) wizMicDone(); } }
$('wzMicSay').onclick=()=>{ if(WIZ.rec) return; WIZ.rec=[]; $('wzMicSay').disabled=true; $('wzMicState').textContent='Listening… say the phrase now.'; };
async function wizMicDone(){ const blocks=WIZ.rec; WIZ.rec=null; $('wzMicState').textContent='Working out what you said…';
  let text=''; try{ const r=await fetch('/transcribe',{method:'POST', headers:{'Content-Type':'audio/wav'}, body:wavFrom(blocks)}); if(!r.ok) throw new Error(String(r.status)); text=((await r.json()).text||'').trim(); }
  catch(e){ $('wzMicSay').disabled=false; $('wzMicState').textContent=WIZ.peak>0.01?'The level is fine, but private voice input isn’t answering here, so I couldn’t check the words.':'I couldn’t check that: '+(e.message||'no answer')+'.'; WIZ.micOk=WIZ.peak>0.01; return; }
  $('wzMicSay').disabled=false;
  const want=['luke','what','on','my','plate','today'], got=text.toLowerCase().replace(/[^a-z\s']/g,' ').replace(/'s\b/g,'').split(/\s+/);
  const hits=want.filter(w=>got.includes(w)).length;
  if(!text){ $('wzMicState').textContent='I didn’t hear any words. Check it is the microphone you use, then try again.'; return; }
  WIZ.micOk=hits>=3; $('wzMicState').innerHTML=`I heard “${esc(text)}”. `+(WIZ.micOk?'<span class="ok">That came through clearly.</span>':'If that’s off, try again a little closer, or run “Tune to my voice” in Settings later.');
  if(WIZ.micOk) pulse($('wzMicSay')); }
function wizMicStop(){ if(!WIZ.mic && !WIZ.rec) return; WIZ.mic=false; WIZ.rec=null; $('wzMicSay').disabled=false;
  try{ if(!micActive) localStop(); }catch(e){} }

// ---- step 4: the phone
async function wizPhoneFill(){ const st=await phoneApi('/phonelink/state'), s=$('wzPhoneState');
  if(!st||!Array.isArray(st.devices)){ $('wzPair').hidden=true; s.textContent='Phone pairing isn’t available on this server. Skip this step.'; return; }
  if(!st.up){ $('wzPair').hidden=true; s.textContent='Phone access is off here'+(st.error?': '+whyOf(st):'')+'. Skip this step; Settings › Phones has it later.'; return; }
  $('wzPair').hidden=false;
  if(st.devices.length){ WIZ.phone=WIZ.phone||st.devices[0].name; s.innerHTML=`<span class="ok">Paired:</span> ${esc(st.devices.map(d=>d.name).join(', '))}.`; } }
$('wzPair').onclick=async()=>{ const r=await phoneApi('/phonelink/code',{}); if(!r||!r.code){ $('wzPhoneState').textContent='I couldn’t make a code. Try again.'; return; }
  const start=Date.now(), end=start+(r.expires_in||300)*1000, box=$('wzCode'); box.hidden=false; let qrFor='web';
  const draw=()=>{ const left=Math.max(0,Math.round((end-Date.now())/1000)), key=qrFor+r.code;
    if(box.dataset.k!==key){ box.dataset.k=key; box.innerHTML=pairBlock(r.code, r.links, qrFor); pairBlockWire(box,()=>{ qrFor=qrFor==='app'?'web':'app'; draw(); }); }
    const t=box.querySelector('.pairleft'); if(t) t.textContent=`${Math.floor(left/60)}:${String(left%60).padStart(2,'0')} left · one use`;
    return left; };
  draw(); $('wzPhoneState').textContent='Waiting for the phone…'; clearInterval(WIZ.phoneTimer);
  WIZ.phoneTimer=setInterval(async()=>{ if(!draw()){ clearInterval(WIZ.phoneTimer); box.hidden=true; $('wzPhoneState').textContent='The code ran out. Press Pair a Phone for a new one.'; return; }
    const st=await phoneApi('/phonelink/state'), last=st&&st.pair&&st.pair.last;
    if(last && last.t*1000>=start-2000){ clearInterval(WIZ.phoneTimer); box.hidden=true; WIZ.phone=last.name; $('wzPhoneState').innerHTML=`<span class="ok">Paired:</span> ${esc(last.name)}.`; pulse($('wzPair')); } }, 2000); };

// ---- step 5: Done
function wizDoneFill(){ const st=WIZ.st||{}, p=(WIZ.applied&&WIZ.applied.provider)||st.provider||'', parts=[];
  parts.push(WIZ.name?`I’ll call you ${WIZ.name}`:'No name yet');
  if(!p) parts.push('no model chosen yet (Settings › Model)');
  else if(p==='claude_code'){ const c=provInfo(p); parts.push('your Claude account'+(c.plan?' ('+planName(c.plan)+' plan)':'')); }
  else if(p==='local') parts.push(((WIZ.applied&&(WIZ.applied.local_model||String(WIZ.applied.local_path||'').split(/[\\/]/).pop()))||'a model')+' on this PC');
  else parts.push(PROV[p]?PROV[p].label.charAt(0).toLowerCase()+PROV[p].label.slice(1):p);
  parts.push(WIZ.micOk?'microphone checked':'microphone not checked'); parts.push(WIZ.phone?'paired with '+WIZ.phone:'no phone paired');
  $('wzSummary').textContent=parts.join(' · ')+'.'; }
async function wizFinish(){ const d=await setupApi('/setup/done',{});
  if(!setupOk(d)) showToast('I couldn’t record that setup is finished, so it may show again next time.','warn');
  if(WIZ.st) WIZ.st.done=true; try{ localStorage.setItem('luke.onboarded','1'); }catch(e){}
  wizClose(); await refreshProvider(); if(modelUp) welcome(); }

// ---- the voice line on Hello and Done: a breathing trace in the core's cyan over a ruler (still under reduced motion)
function lineStart(id){ lineStop(); const c=$(id); if(!c) return; let last=0;
  const frame=t=>{ WIZ.lineRaf=0; if(!WIZ.open||c.offsetParent===null) return;
    if(t-last>=66){ last=t; lineDraw(c, quiet()?0:t/1000); }
    if(!quiet() && !document.hidden) WIZ.lineRaf=requestAnimationFrame(frame); };
  lineDraw(c,0); if(!quiet()) WIZ.lineRaf=requestAnimationFrame(frame); }
function lineStop(){ if(WIZ.lineRaf) cancelAnimationFrame(WIZ.lineRaf); WIZ.lineRaf=0; }
function lineDraw(c, t){ const dpr=devicePixelRatio||1, w=c.clientWidth, h=c.clientHeight; if(!w||!h) return;
  if(c.width!==Math.round(w*dpr)){ c.width=Math.round(w*dpr); c.height=Math.round(h*dpr); }
  const x=c.getContext('2d'), col=themeColors(); x.setTransform(dpr,0,0,dpr,0,0); x.clearRect(0,0,w,h);
  x.fillStyle=withAlpha(col.separator,1); for(let i=0;i<=w;i+=12){ const tall=i%60===0; x.fillRect(i,h-(tall?7:4),1,tall?7:4); }
  const mid=h/2-3, amp=t?(4+3*Math.sin(t*1.3)):3;
  x.beginPath(); for(let i=0;i<=w;i+=3){ const k=i/w, env=Math.sin(Math.PI*k); const y=mid+env*amp*Math.sin(k*14-t*2.2)*Math.sin(k*5+t*.7); i?x.lineTo(i,y):x.moveTo(i,y); }
  x.strokeStyle=col.core; x.lineWidth=2; x.lineCap='round'; if(col.coreGlow){ x.shadowColor=withAlpha(col.core,.7); x.shadowBlur=10; } x.stroke(); x.shadowBlur=0; }

// ================================================================ Settings > Model
async function refreshProvider(){ try{ const c=await (await fetch('/config',{cache:'no-store'})).json();
    if(c&&CFG) ['claude','mode','modes','claudeOnly','model','ctx'].forEach(k=>{ if(k in c) CFG[k]=c[k]; }); }catch(e){}
  await setupState(); try{ initModeSwitch(); }catch(e){} try{ applySettingsUI(); }catch(e){} setupRows(); }
async function setupRefresh(){ if(!WIZ.avail) return; await setupState(); setupRows(); }
function provNow(){ return WIZ.avail&&WIZ.st ? (WIZ.st.provider||'') : null; }
function setupRows(){ const st=WIZ.st, on=!!(WIZ.avail&&st);
  $('providerSet').hidden=!on; $('setupAgainWrap').hidden=!on;
  if(!on){ $('localModelRow').hidden=true; $('localServerRow').hidden=true; $('svcModelRow').hidden=true; try{ localOnlyRows(); }catch(e){} return; }
  const p=st.provider||'', sel=$('s-provider');
  const want=PROV_ORDER.filter(offered); if([...sel.options].map(o=>o.value).join()!==want.join()){ sel.innerHTML=''; want.forEach(k=>sel.add(new Option(PROV[k].label,k))); }
  if(p) sel.value=p; else sel.selectedIndex=-1;
  const srv=p==='openai_compatible'&&provInfo(p).base_url||'', other=p&&p!=='claude_code'&&p!=='anthropic_api'&&provLeaves(p);
  $('providerFoot').textContent=!p?'Not chosen yet. Pick one, or press Run Setup Again.'
    :(srv?(isRouterUrl(srv)?'Billed per use by OpenRouter.':localSrvWhere(srv)):PROV[p].cost)+(other?' Your profile stays on this PC.':'');
  provStatus(p);
  const claudeish=p==='claude_code'||p==='anthropic_api';
  $('claudeSet').style.display=(claudeish&&CFG&&CFG.claude)?'':'none';
  $('claudeFoot').textContent=p==='anthropic_api'?'Through your API key; billed per use. Larger models cost more.':'Through this PC’s Claude Code sign-in; larger models use more of your plan.';
  const x=provInfo(p), svc=!!p&&!claudeish&&p!=='local', list=Array.isArray(x.models)?x.models:[];
  $('svcModelRow').hidden=!svc||!list.length;
  if(svc&&list.length){ const sm=$('s-svcmodel'); sm.innerHTML=''; list.forEach(m=>sm.add(new Option(m.name||m.id||m, m.id||m))); if(x.model) sm.value=x.model; }
  const l=st.local||{}, ready=(l.models||[]).filter(m=>m.ready);
  $('localModelRow').hidden=p!=='local'; $('localServerRow').hidden=p!=='local';
  if(p==='local'){ const lm=$('s-localmodel'); lm.innerHTML=''; ready.forEach(m=>lm.add(new Option(`${m.id}${m.size_gb?' · '+m.size_gb+' GB':''}`, m.id)));
    if(l.local_path){ const nm=String(l.local_path).split(/[\\/]/).pop(); lm.add(new Option(nm+' (from a folder)', 'path:'+l.local_path)); }
    const cur=l.local_path?'path:'+l.local_path:(l.local_model||st.local_model||(ready[0]&&ready[0].id)||''); if(cur) lm.value=cur;
    $('localModelFoot').textContent=ready.length||l.local_path?'Runs on this PC; nothing you say leaves it.':'No model downloaded yet. Download Another… gets one.';
    $('localServerText').textContent=l.server&&l.server.installed?'Installed'+(l.server.build?' (build '+l.server.build+')':'')+'.':'Not downloaded yet; a local model needs it.';
    $('localServerBtn').hidden=!!(l.server&&l.server.installed); }
  try{ localOnlyRows(); }catch(e){} }
function provStatus(p){ const x=provInfo(p), dot=$('provDot'), txt=$('provText'), btns=$('provBtns'); btns.innerHTML=''; wzNote('provNote','');
  const mk=(label, fn, cls)=>{ const b=document.createElement('button'); b.type='button'; b.className='prev'+(cls?' '+cls:''); b.textContent=label; b.onclick=()=>fn(b); btns.append(b); return b; };
  const set=(k,t)=>{ dot.className='provdot '+k; txt.textContent=t; };
  if(!p){ set('warn','No model chosen yet.'); return; }
  const P=PROV[p];
  if(p==='claude_code'){
    if(!x.installed){ set('bad','Claude Code isn’t installed.'); mk('Install…',()=>wizSheet(p)); }
    else if(!x.signed_in){ set('warn','Not signed in.'); mk('Sign In',()=>wizSheet(p)); }
    else { set('ok','Signed in'+(x.plan?' · '+planName(x.plan)+' plan':'')+'.'); mk('Sign Out', async()=>{ const d=await setupApi('/setup/claude/logout',{});
      if(d._missing) wzNote('provNote','Sign out with “claude auth logout” in a terminal; Luke notices on his next look.'); else if(!setupOk(d)) wzNote('provNote','That didn’t work: '+whyOf(d)+'.','bad'); else setupRefresh(); }); }
    return; }
  if(p==='local'){ const l=(WIZ.st||{}).local||{}; const n=(l.models||[]).filter(m=>m.ready).length;
    if(!n && !l.local_path){ set('warn','No model on this PC yet.'); mk('Download a Model',()=>wizSheet('local')); } else set(l.server&&l.server.installed?'ok':'warn', l.server&&l.server.installed?'Ready on this PC.':'The model server is missing.'); return; }
  if(P.how==='signin'){ if(x.installed===false){ set('bad',(P.tool||'Its program')+' isn’t installed.'); mk('Install…',()=>wizSheet(p)); }
    else if(!x.signed_in){ set('warn','Not signed in.'); mk('Sign In',()=>wizSheet(p)); }
    else set('ok','Signed in'+(x.plan?' · '+planName(x.plan)+' plan':'')+'.'); return; }
  const url=p==='openai_compatible'&&x.base_url?' · '+x.base_url:'';
  const keyed=p!=='openai_compatible'||isRouterUrl(x.base_url);           // a server of his own is connected, whatever key is saved for another
  if(provReady(p)){ set('ok',(keyed?'A key is saved.':'Connected.')+url);
    mk(keyed?'Replace Key':'Change Server',()=>wizSheet(p));
    if(x.key_set) mk('Forget Key', async b=>{ if(!b.dataset.sure){ b.dataset.sure='1'; b.textContent='Forget the Key? Press Again'; setTimeout(()=>{ if(b.isConnected){ delete b.dataset.sure; b.textContent='Forget Key'; } },5000); return; }
      const d=await setupApi(p==='anthropic_api'?'/setup/anthropic/forget':'/setup/key/forget', p==='anthropic_api'?{}:{provider:p});
      if(!setupOk(d)){ wzNote('provNote','It wasn’t forgotten: '+whyOf(d)+'.','bad'); return; } delete WIZ.svcOk[p]; if(p==='openai_compatible') delete WIZ.svcOk.compat; await setupRefresh(); showToast('Key forgotten.','good'); }, 'danger'); }
  else { set('warn', p==='openai_compatible'?'Not connected.':'No key saved.'); mk(p==='openai_compatible'?'Connect…':'Add Key',()=>wizSheet(p)); } }
// Choosing a provider (the picker, or "switch to the local model" by voice). Not set up yet: its setup opens instead.
async function providerSet(v, fromUi){ if(!WIZ.avail) return {ok:false, say:'This server can’t switch models yet.'};
  if(!PROV[v]||!offered(v)) return {ok:false, say:'I don’t know that kind of model.'};
  if(!provReady(v)){ setupRows(); wizSheet(v); return {ok:false, sheet:true, say:`${PROV[v].label} isn’t set up yet, so I’ve opened its setup.`}; }
  const body={provider:v};
  if(v==='local'){ const l=WIZ.st.local||{}; if(l.local_path && !l.local_model) body.local_path=l.local_path; else body.local_model=l.local_model||(((l.models||[]).find(m=>m.ready))||{}).id; }
  const d=await setupApi('/setup/provider', body);
  if(!setupOk(d)){ setupRows(); return {ok:false, say:'That didn’t take: '+whyOf(d)+'.'}; }
  await refreshProvider(); pulse($('s-provider')); return {ok:true, say:PROV[v].said}; }
$('s-provider').onchange=async e=>{ const res=await providerSet(e.target.value, true);
  if(res.ok) showToast(res.say,'good'); else if(!res.sheet) wzNote('provNote', res.say, 'bad'); };
$('s-svcmodel').onchange=async e=>{ const p=provNow(); const d=await setupApi('/setup/provider',{provider:p, model:e.target.value});
  if(!setupOk(d)){ wzNote('provNote','That model didn’t take: '+whyOf(d)+'.','bad'); setupRows(); } else { await setupRefresh(); showToast('Model: '+e.target.selectedOptions[0].textContent+'.','good'); } };
$('s-localmodel').onchange=async e=>{ const v=e.target.value; const body=v.startsWith('path:')?{provider:'local', local_path:v.slice(5)}:{provider:'local', local_model:v};
  const d=await setupApi('/setup/provider', body);
  if(!setupOk(d)){ wzNote('provNote','That model didn’t take: '+whyOf(d)+'.','bad'); setupRows(); } else { await refreshProvider(); showToast('Loading '+e.target.selectedOptions[0].textContent+'…','good'); } };
$('localMore').onclick=()=>wizSheet('local');
$('localServerBtn').onclick=async()=>{ const b=$('localServerBtn'); b.disabled=true; $('localServerText').textContent='Downloading…';
  const d=await setupApi('/setup/local/server',{}); if(!setupOk(d)){ b.disabled=false; $('localServerText').textContent='It didn’t download: '+whyOf(d)+'.'; return; }
  const box=document.createElement('div'); box.className='wzprog'; box.innerHTML='<div class="bar" role="progressbar" aria-label="Downloading the model server"><i></i></div><small class="foot"></small>'; $('localServerRow').append(box);
  const r=await wizJob(d.job, box, 'Model server'); b.disabled=false; if(r.ok) box.remove(); setupRefresh(); };
$('setupAgain').onclick=async()=>{ const d=await setupApi('/setup/reset',{});
  if(!setupOk(d)){ showToast('Setup can’t be run again: '+whyOf(d)+'.','warn'); return; }
  if(WIZ.st) WIZ.st.done=false; openDrawer(false); WIZ.choice=''; WIZ.prov=''; wizOpen(); };
// The settings sheet reads the state again each time it opens.
{ const base=openDrawer; openDrawer=function(o){ base(o); if(o && WIZ.avail && !WIZ.open) setupRefresh(); }; }
