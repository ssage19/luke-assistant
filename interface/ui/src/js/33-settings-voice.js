// ---------------------------------------------------------------- Settings he can change for you (2026-12-18)
// "Make your answers longer", "talk faster", "stop asking before you send", "take charge": Claude writes
// [[do: set | key | value]] with a key from SET_REG (listed in the context by settingsCtx). The change goes through the
// setting's own control (its click / change handler), so every side effect is the same as a click in Settings.
// A change that loosens safety (SET_REG[].loosen) is read back and waits for a yes (the owner's choice, 2026-12-18);
// said over his voice, any change asks first. Server-side settings (luke_prefs.py) go through /brain/prefs.
// 1.3.1: every 1.3 setting too (Reminders, the workbench folder, Connections and each connection's switches, the care
// card, Getting set up, updates, phone notifications), and several at once: [[do: set | k1=v1; k2=v2]] (or several set
// lines in one reply, joined by setsAsOne) is ONE read-back list and one yes, or, when nothing in it loosens safety and
// his own words name every change, done at once with one summary line and one Undo.
// Entry fields: key (pref keys are luke_prefs' own names), ctl (its control), pref (/brain/prefs), kind time|folder,
// empty (a time may be off), choices, label (what Claude is shown), name (how a read-back says it), say(v) (a read-back
// phrase), loosen (a value, or fn(v, batch) -> bool), confirm (always read back), why (said beside a loosening item),
// words (more words that name it), when() (offered only then), get() / apply(v) (its own way), after() (once changed).
const SET_REG=[
  {key:'address',      ctl:'s-address',    label:'What I call you', confirm:true, name:'what I call you', why:'a new name'},
  {key:'greeting',     ctl:'s-greeting',   label:'How I greet you when you open me', name:'how I greet you'},
  {key:'voiceOn',      ctl:'t-voice',      label:'Spoken replies', words:['voice','speak','aloud','quiet','mute']},
  {key:'micOn',        ctl:'t-mic',        label:'Hands-free microphone (listening for his name)', name:'the hands-free microphone', words:['listen']},
  {key:'barge',        ctl:'t-barge',      label:'Free conversation (talk over him)', name:'free conversation', words:['interrupt']},
  {key:'watch',        ctl:'t-watch',      label:'Tell me when a project needs me', loosen:false, name:'telling you when a project needs you', why:'you won’t hear when a project needs you'},
  {key:'askSend',      ctl:'t-asksend',    label:'Ask before sending to a session', loosen:false, name:'asking before I send', why:'messages go at once', words:['asking','check']},
  {key:'takeCharge',   ctl:'t-takecharge', label:'Hands-free: send, open and answer prompts without asking', loosen:true, name:'hands-free', why:'I’ll act without asking', words:['charge','asking']},
  {key:'shareProfile', ctl:'t-share',      label:'Share my profile with Claude', loosen:true, name:'sharing your profile', why:'your profile goes to Claude with every reply',
                       when:()=>{ const p=provNow(); return p===null||p==='claude_code'||p==='anthropic_api'; }},      // offered only while Claude answers; nobody else gets it
  {key:'wake',         ctl:'t-wake',       label:'Wake by voice when the window is closed', name:'waking by voice'},
  {key:'length',       ctl:'s-length',     label:'Reply length', say:v=>`keep replies ${v}`, words:['short','long','brief','detail','answer','words']},
  {key:'appearance',   ctl:'s-appearance', label:'Appearance (dark, light, or follow the system)', name:'appearance',
                       say:v=>v==='system'?'follow the system’s light or dark':`use the ${v} theme`, words:['theme','dark','light','look','colour','color','mode']},
  {key:'rate',         ctl:'s-rate',       label:'Speaking speed', words:['fast','slow','quick','speed','talk','speak','pace']},
  {key:'voice',        ctl:'s-voice',      label:'Voice', name:'my voice', say:v=>`use the voice ${v}`},
  // who does his thinking (37-setup-wizard.js); switching to the local model loads a large model, so it is read back first
  {key:'provider',     ctl:'s-provider',   label:'Who answers (your Claude account, an API key, or a model on this PC)', ask:'local', name:'who answers',
                       why:'it loads a large model into this PC’s memory', when:()=>!!WIZ.avail, apply:v=>providerSet(v), words:['model','claude','local']},
  {key:'claudeModel',  ctl:'s-claude',     label:'Claude model', say:v=>`use ${v}`, words:['model','opus','sonnet','haiku','fable']},
  {key:'claudeEffort', ctl:'s-effort',     label:'Claude reasoning effort', name:'reasoning effort', words:['think','thinking','reasoning','effort']},
  {key:'endWait',      ctl:'s-endwait',    label:'How long he waits after you stop', name:'how long I wait after you stop', words:['wait','pause','patient']},
  {key:'holdKey',      ctl:'s-holdkey',    label:'Hold-to-talk key', name:'the hold-to-talk key'},
  {key:'learn',        pref:true,          label:'Learn about me automatically from what I say (off: only what I ask you to remember)', name:'learning automatically', words:['remember','memory','learn']},
  {key:'ruleOffers',   pref:true,          label:'Offer always-allow rules for commands I keep allowing', name:'always-allow offers', words:['rule','rules','allow']},
  {key:'channelEnter', pref:true,          label:'Press Enter on Claude Code’s channel warning for me (Windows)', loosen:true, name:'pressing Enter on the channel warning', why:'I’ll press a key in those windows'},
  {key:'away',         away:true,          label:'Away mode (risky commands wait for me)', loosen:false, name:'away mode', get why(){ return awayHeld()?'risky commands won’t wait for you':''; }},
  // 1.3 / 1.3.1: Settings › Reminders (48-tasks.js, 47-today.js; server prefs, luke_quiet / luke_tasks / luke_today)
  {key:'quiet_on',     pref:true,          label:'Quiet hours (no reminder said aloud between the set times)', loosen:false, name:'quiet hours',
                       why:'reminders may be said aloud at any hour', words:['quiet','night','silent','hours']},
  {key:'quiet_from',   pref:true, kind:'time', label:'Quiet hours start (HH:MM, 24-hour)', name:'quiet hours start', loosen:(v,b)=>quietNarrows(b),
                       say:v=>`keep quiet from ${v}`, why:'fewer quiet hours than now', words:['quiet','night','hours','evening']},
  {key:'quiet_to',     pref:true, kind:'time', label:'Quiet hours end (HH:MM, 24-hour)', name:'quiet hours end', loosen:(v,b)=>quietNarrows(b),
                       say:v=>`keep quiet until ${v}`, why:'fewer quiet hours than now', words:['quiet','morning','hours','until']},
  {key:'speak_reminders', pref:true,       label:'Say reminders aloud (off: a card and the phone only)', name:'saying reminders aloud', words:['reminder','reminders','remind']},
  {key:'brief_morning', pref:true, kind:'time', empty:true, label:'Morning brief time (HH:MM, or off)', name:'the morning brief',
                       say:v=>v?`give the morning brief at ${v}`:'stop the morning brief', words:['brief','briefing','morning','rundown']},
  {key:'brief_evening', pref:true, kind:'time', empty:true, label:'Evening brief time (HH:MM, or off)', name:'the evening brief',
                       say:v=>v?`give the evening brief at ${v}`:'stop the evening brief', words:['brief','briefing','evening','rundown']},
  {key:'wake_for_schedule', pref:true,     label:'Wake the PC for scheduled work (Windows)', loosen:true, name:'waking the PC for scheduled work',
                       why:'the PC wakes by itself before scheduled work', words:['wake','sleep','awake','schedule','scheduled']},
  // the workbench folder (luke_workbench): the server's own checks (VALIDATORS) before it is read back, always read back
  {key:'workbench_root', pref:true, kind:'folder', confirm:true, label:'Workbench folder (where workbench jobs are made: a whole folder path, or default)',
                       name:'the workbench folder', say:v=>v?`make workbench jobs in ${v}`:'put the workbench back in your home folder', why:'workbench jobs go there', words:['workbench','folder','jobs']},
  // Settings › Connections (46-connections.js); each connection's own switches come from connRegs()
  {key:'connect_mode', pref:true, choices:['auto','fetch','tools'], label:'Who reads your connections (auto, fetch = Luke fetches, tools = the model uses tools)',
                       name:'who reads your connections', when:()=>connOn(), after:()=>connAfter(), words:['connection','connections','fetch','tools','reading']},
  {key:'connect_local_tools', pref:true,   label:'A model on this PC calls connection tools itself', loosen:true, name:'letting this PC’s model call tools',
                       why:'a model on this PC calls tools itself', when:()=>connOn() && /^(?:local|openai_compatible)$/.test(String((CONN.st||{}).provider||'')), after:()=>connAfter(), words:['tools','local']},
  // General: the care card (52-wrapup.js) and Getting set up in Today (56-setup-check.js); rows made by setRowsMore
  {key:'careCard',     ctl:'t-carecard',   label:'The once-a-day “Look after” card (unpushed work, a disk filling up)', name:'the Look after card', words:['care','look','after','card']},
  {key:'setupCard',    ctl:'t-setupcard',  label:'The “Getting set up” part of Today', name:'Getting set up', words:['setup','getting','checklist']},
  // Settings › Updates (42-updates.js), Phones (29-phone.js)
  {key:'autoUpdate',   ctl:'t-autoupd',    label:'Update automatically', loosen:false, name:'updating automatically', why:'new versions wait until you install them',
                       when:()=>typeof UPD!=='undefined' && !!UPD.st, get:()=>!!(UPD.st&&UPD.st.auto), apply:v=>updAutoTo(v), words:['update','updates','upgrade']},
  {key:'phonePush',    ctl:'s-phonepush',  label:'What phone notifications show (full = the line, through Google; ping = no text)', loosen:'full', name:'what phone notifications show',
                       why:'the line passes through Google', when:()=>!!$('phoneList') && !!$('phoneList').children.length, words:['notification','notifications','push','phone']},
];
let PREFS=null;
// Is away mode's check really in Claude Code's settings? The server says (guard); without its word nothing is claimed.
const awayHeld=()=>!!(typeof IB!=='undefined' && IB.away && IB.away.guard===true);
async function prefsLoad(){ try{ PREFS=await termApi('/brain/prefs'); }catch(e){} return PREFS; }
// Each connection's switches (1.3): on, and for mail and calendars in_today / in_brief, by its name ("on:Work calendar").
const CONN_SET={on:['Use the connection','switch on',''], in_today:['shown in Today','show in Today',''], in_brief:['in the spoken brief','include in the brief','']};
function connOn(){ return typeof CONN!=='undefined' && !!CONN.on && !!CONN.st; }
function connAfter(){ try{ connLoad(); }catch(e){} }
function connRegs(){ if(!connOn() || !Array.isArray(CONN.st.connections)) return [];
  const out=[];
  for(const c of CONN.st.connections){ const nm=String(c.name||CONN_KIND[c.kind]||'').trim(); if(!nm) continue;
    const flags=(c.kind==='mail'||c.kind==='calendar')?['on','in_today','in_brief']:['on'];
    for(const f of flags) out.push({key:f+':'+nm, conn:c, flag:f, toggle:true,
      label:f==='on'?`Use the connection “${nm}” at all`:`“${nm}” ${CONN_SET[f][0]}`, name:f==='on'?`the connection ${nm}`:`${nm} ${CONN_SET[f][0]}`,
      loosen:f==='on'?true:undefined, why:'what it holds can be read for your requests again', words:['connection'],
      get:()=>c[f]!==false, apply:v=>connFlagTo(c, f, v)}); }
  return out; }
async function connFlagTo(c, f, v){ const r=await connApi('/connect/flags',{id:c.id, [f]:!!v});
  if(!setupOk(r)) return {ok:false};
  c[f]=!!v; try{ connRender(); }catch(e){} try{ if(TODAY.doc) todayLoad(false, true); }catch(e){} return {ok:true}; }
async function updAutoTo(v){ if(!UPD.st) return {ok:false}; if(!!UPD.st.auto!==!!v) await updAuto(); return {ok:!!(UPD.st&&UPD.st.auto)===!!v}; }
const allRegs=()=>SET_REG.concat(connRegs());
const regOf=k=>{ const s=String(k||'').trim().toLowerCase(), all=allRegs(); if(!s) return null;
  const hit=all.find(r=>r.key.toLowerCase()===s); if(hit) return hit;
  const m=s.match(/^(on|in_today|in_brief)\s*:\s*(.+)$/);                  // a connection named in part: "in_brief:work"
  if(m){ const cs=all.filter(r=>r.conn && r.flag===m[1] && String(r.conn.name||'').toLowerCase().includes(m[2])); return cs.length===1?cs[0]:null; }
  return all.find(r=>!r.conn && r.label.toLowerCase().includes(s)&&s.length>3) || null; };
const isToggle=r=>!r.kind && !r.choices && !!(r.toggle||r.pref||r.away||String(r.ctl||'').startsWith('t-'));
function setNow(r){ if(r.get) return r.get();
  if(r.pref) return PREFS&&PREFS.prefs?PREFS.prefs[r.key]:undefined;
  if(r.away) return !!(typeof IB!=='undefined' && IB.away && IB.away.on);       // the inbox's poll (30-inbox.js)
  const el=$(r.ctl); if(!el) return undefined;
  return isToggle(r) ? el.classList.contains('on') : el.value; }
function setChoices(r){ if(isToggle(r)) return ['on','off'];
  if(r.choices) return r.choices.slice();
  if(r.kind==='time') return [r.empty?'a time as HH:MM, or off':'a time as HH:MM'];
  if(r.kind==='folder') return ['a whole folder path','default'];
  const el=$(r.ctl); if(!el) return [];
  if(el.tagName==='SELECT') return [...el.options].map(o=>o.value);
  if(el.type==='range') return [`${el.min} to ${el.max}`];
  return []; }
const isRange=r=>{ const el=r.ctl&&$(r.ctl); return !!el && el.type==='range'; };
const sameVal=(r,a,b)=>isRange(r) ? Math.abs(parseFloat(a)-parseFloat(b))<0.001 : String(a)===String(b);      // the slider says 1.2 where he was told 1.20
const showVal=(r,v)=>isToggle(r)?(v?'on':'off'):(v===''?(r.empty?'off':r.kind==='folder'?'the default':'default'):isRange(r)?String(parseFloat(v)):String(v));
// "22:00", "10 pm", "7.30am", "noon" -> "HH:MM"; with r.empty "off" -> "". Anything else: undefined.
function setTime(raw, empty){ const s=String(raw==null?'':raw).trim().toLowerCase().replace(/\s+/g,' ');
  if(empty && /^(?:off|none|no|never|disable|disabled|stop|clear|empty|nothing)$/.test(s)) return '';
  if(s==='noon'||s==='midday') return '12:00'; if(s==='midnight') return '00:00';
  const m=s.match(/^(\d{1,2})(?:\s*[:.h]\s*(\d{2}))?\s*(a\.?\s?m\.?|p\.?\s?m\.?)?$/); if(!m) return undefined;
  let h=+m[1]; const mi=m[2]?+m[2]:0;
  if(m[3]){ if(h<1||h>12) return undefined; h=h%12+(m[3][0]==='p'?12:0); }
  if(h>23||mi>59) return undefined;
  return String(h).padStart(2,'0')+':'+String(mi).padStart(2,'0'); }
// Their words -> a value the control takes, or undefined.
function setParse(r, raw){ const s=String(raw==null?'':raw).trim().toLowerCase();
  if(isToggle(r)){ if(/^(on|yes|true|enable|enabled|start|show|1)$/.test(s)) return true; if(/^(off|no|false|disable|disabled|stop|hide|0)$/.test(s)) return false; return undefined; }
  if(r.kind==='time') return setTime(raw, !!r.empty);
  if(r.kind==='folder'){ const t=String(raw==null?'':raw).trim().replace(/^["“”']+|["“”']+$/g,'');
    if(/^(?:default|reset|the default|home)$/i.test(t)) return '';
    return t && t.length<=1000 && !/[\x00-\x1f]/.test(t) ? t : undefined; }
  if(r.choices){ const syn={automatic:'auto', 'luke fetches':'fetch', fetches:'fetch', 'model uses tools':'tools', 'uses tools':'tools'};
    const v=syn[s]||s; return r.choices.find(c=>c===v) || r.choices.find(c=>v.length>2 && v.includes(c)); }
  const el=$(r.ctl); if(!el) return undefined;
  if(el.type==='range'){ const cur=parseFloat(el.value), st=parseFloat(el.step||'0.1')||0.1;
    let v=/^(faster|quicker|up|more)$/.test(s)?cur+st*2:/^(slower|down|less)$/.test(s)?cur-st*2:parseFloat(s);
    if(!isFinite(v)) return undefined; return Math.min(parseFloat(el.max), Math.max(parseFloat(el.min), Math.round(v/st)*st)).toFixed(2); }        // compared as a number: sameVal
  if(el.tagName==='SELECT'){ const os=[...el.options];
    const hit=os.find(o=>o.value.toLowerCase()===s)||os.find(o=>o.textContent.trim().toLowerCase()===s)||
      (s==='default'?os.find(o=>o.value===''):null)||os.filter(o=>s.length>2&&(o.textContent.toLowerCase().includes(s)||o.value.toLowerCase().includes(s)))[0];
    return hit?hit.value:undefined; }
  if(el.tagName==='INPUT' && el.type==='text') return nameFrom(raw)||undefined;   // a name (36-onboarding.js)
  return undefined; }
// Quiet hours (luke_quiet): would any minute that is quiet now stop being quiet? `batch` = every change in this request.
function quietNarrows(batch){ const p=(PREFS&&PREFS.prefs)||{}; batch=batch||{};
  if(p.quiet_on===false && batch.quiet_on!==true) return false;                // off now: changing the times uncovers nothing
  if(batch.quiet_on===false) return true;
  const mins=x=>{ const t=String(x||'').split(':'); return (+t[0]||0)*60+(+t[1]||0); };
  const inWin=(m,f,t)=>f===t?false:f<t?(m>=f&&m<t):(m>=f||m<t);
  const of=mins(p.quiet_from||'22:00'), ot=mins(p.quiet_to||'07:00');
  const nf=mins(batch.quiet_from!==undefined?batch.quiet_from:(p.quiet_from||'22:00')), nt=mins(batch.quiet_to!==undefined?batch.quiet_to:(p.quiet_to||'07:00'));
  for(let m=0;m<1440;m+=5) if(inWin(m,of,ot) && !inWin(m,nf,nt)) return true;
  return false; }
// Does this change loosen safety? Then it is read back first (Settings > "Hands-free" and the like).
function loosens(r, v, batch){ if(r.confirm) return true;                    // confirm: read back always (a new name, a folder)
  if(typeof r.loosen==='function') return !!r.loosen(v, batch||{[r.key]:v});
  return (r.loosen!==undefined && v===r.loosen) || (r.ask!==undefined && v===r.ask); }
async function setApply(r, v){
  let res;
  if(r.apply) res=await r.apply(v);                                         // {ok, say}: a setting with its own way of being changed
  else if(r.pref){ const d=await termApi('/brain/prefs',{key:r.key, value:v}).catch(()=>null); if(d&&d.prefs) PREFS=d; setRowsSync(); res=!!(d&&d.ok); }
  else if(r.away){ const x=await brainAct('away',[v?'on':'off']); res={ok:!!x.ok, say:x.ok?String(x.text||''):''}; try{ await inboxPoll(); }catch(e){} }      // the server's own sentence: whether the check is there
  else { const el=$(r.ctl); if(!el) return false;
    if(isToggle(r)){ if(el.classList.contains('on')!==v) el.click(); res=true; }
    else { el.value=v; el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('change',{bubbles:true})); res=sameVal(r, el.value, v); } }
  if((res===true||(res&&res.ok)) && r.after) try{ r.after(); }catch(e){}
  return res; }
// The server's own checks for a time or a folder, before anything is read back (POST /brain/prefs {check:true}).
async function prefCheck(r, v){ if(!r.pref || !r.kind) return {ok:true};
  const d=await termApi('/brain/prefs',{key:r.key, value:v, check:true}).catch(()=>null);
  return d||{ok:false, error:'my server didn’t answer'}; }
const setLabel=r=>r.label.replace(/\s*\([^)]*\)\s*$/,'');       // "Quiet hours start (HH:MM, 24-hour)" -> "Quiet hours start"
const setName=r=>r.name||r.label.replace(/\s*\(.*$/,'').replace(/^./,c=>c.toLowerCase());
// How one change reads in a list: "keep replies brief", "turn quiet hours off" (+ why, when it loosens safety).
function setPhrase(r, v, batch){ const p=r.say?r.say(v):isToggle(r)?`turn ${setName(r)} ${v?'on':'off'}`:`set ${setName(r)} to ${showVal(r,v)}`;
  return loosens(r, v, batch) && r.why ? `${p} (${r.why})` : p; }
const andList=xs=>xs.length<2?(xs[0]||''):xs.slice(0,-1).join(', ')+' and '+xs[xs.length-1];
function setBatch(pairs){ const b={}; for(const [k,v] of pairs) b[k]=v; return b; }
function setListAsk(pairs){ const b=setBatch(pairs), ps=pairs.map(([k,v])=>{ const r=regOf(k); return r?setPhrase(r,v,b):''; }).filter(Boolean);
  return `I’ll ${andList(ps)}. Go ahead?`; }
function shareAsk(){ const p=provNow(), claude=p===null||p==='claude_code'||p==='anthropic_api';
  return claude ? 'Share your profile with Claude? It goes with every request from then on.'
    : `Share your profile with Claude? It goes only to Claude${p&&provLeaves(p)?`; ${provWhere(p)} answers now and never gets it`:', and only while Claude answers'}.`; }
DO_ASK.set=a=>{ if(a[0]==='*') return setListAsk(a[1]||[]);
  const r=regOf(a[0]); if(!r) return 'Change that setting?';
  if(r.key==='address') return `Call you ${a[1]}?`;
  if(r.key==='provider' && a[1]==='local'){ const l=(WIZ.st&&WIZ.st.local)||{}, m=(l.models||[]).find(x=>x.id===l.local_model)||(l.models||[]).find(x=>x.ready);
    return `Switch to the model on this PC? It loads ${m?m.id+(m.size_gb?', '+m.size_gb+' GB,':''):'a large model'} into this PC’s memory, and replies stay here.`; }
  if(r.conn && r.flag==='on' && a[1]===true) return `Switch the connection ${r.conn.name||''} back on? What it holds can be read for your requests again.`;
  if(r.key==='quiet_from'||r.key==='quiet_to'){ const p=(PREFS&&PREFS.prefs)||{}, f=r.key==='quiet_from'?a[1]:(p.quiet_from||'22:00'), t=r.key==='quiet_to'?a[1]:(p.quiet_to||'07:00');
    return quietNarrows({[r.key]:a[1]}) ? `Keep quiet only from ${f} to ${t}? That’s fewer quiet hours than now.` : `Keep quiet from ${f} to ${t}?`; }
  if(r.key==='workbench_root') return a[1] ? `Make workbench jobs in ${a[1]}?` : 'Put the workbench back in LUKE Workbench in your home folder?';
  return r.key==='takeCharge'&&a[1]===true ? 'Turn on hands-free? I’ll send messages, open sessions and press Yes on prompts without asking you first.'
    : r.key==='askSend'&&a[1]===false ? 'Stop asking before I send to a session? What you tell me to pass on will go at once.'
    : r.key==='shareProfile'&&a[1]===true ? shareAsk()
    : r.key==='channelEnter'&&a[1]===true ? 'Let me press Enter on Claude Code’s channel warning in windows I open?'
    : r.key==='away'&&a[1]===false ? 'Switch away mode off?'+(awayHeld()?' Risky commands will no longer wait for you.':'')
    : r.key==='quiet_on'&&a[1]===false ? 'Turn quiet hours off? Reminders may then be said aloud at any hour.'
    : r.key==='wake_for_schedule'&&a[1]===true ? 'Let me wake the PC for scheduled work? It will wake by itself shortly before each one.'
    : r.key==='connect_local_tools'&&a[1]===true ? 'Let a model on this PC call your connections’ tools itself?'
    : r.key==='autoUpdate'&&a[1]===false ? 'Stop updating automatically? New versions will wait until you install them in Settings.'
    : r.key==='phonePush'&&a[1]==='full' ? 'Show the line in phone notifications? It passes through Google on the way.'
    : `Set ${setLabel(r).toLowerCase()} to ${showVal(r,a[1])}?`; };
// [[do: set | key | value]], [[do: set | k1=v1; k2=v2]] or [[do: set | k1=v1 | k2=v2]] -> [{k, v}]
function setPairsOf(x){ x=(x||[]).map(s=>String(s==null?'':s)); if(!x.length) return [];
  if(!x[0].includes('=')) return [{k:x[0], v:x[1]}];
  const out=[]; for(const part of x) for(const seg of part.split(';')){ const i=seg.indexOf('='); if(i<1) continue; out.push({k:seg.slice(0,i).trim(), v:seg.slice(i+1).trim()}); }
  return out; }
// Several set lines in one reply are one action (one read-back, one place against MAX_ACTS), where the first was.
// Never used for a reply built on a connection: runActions sends that to connActions first (one setting only).
function setsAsOne(acts){ const sets=(acts||[]).filter(a=>a.verb==='set'); if(sets.length<2) return acts||[];
  const args=[]; for(const a of sets) for(const it of setPairsOf(a.args)) if(it.v!==undefined) args.push(it.k+'='+it.v);
  const out=[]; let put=false;
  for(const a of acts){ if(a.verb!=='set'){ out.push(a); continue; } if(!put){ out.push({verb:'set', args}); put=true; } }
  return out; }
// His own words this turn name the change: a word of its key, label, name, value or `words` (first four letters).
const SET_STOP=new Set('with from that this what turn make when your them they want like just have luke please could would should also then about more less into onto over than does were will been some each only very much setting settings change value'.split(' '));
const setWords=t=>String(t||'').toLowerCase().replace(/[’']/g,'').replace(/([a-z])([A-Z])/g,'$1 $2').split(/[^a-z0-9]+/).filter(w=>w.length>=4 && !SET_STOP.has(w));
function setNamed(said, r, v){ const sw=new Set(setWords(said).map(w=>w.slice(0,4))); if(!sw.size) return false;
  const cand=[...setWords(r.key.replace(/([a-z])([A-Z])/g,'$1 $2').replace(/[_:]/g,' ')), ...setWords(r.label), ...setWords(r.name||''),
    ...(isToggle(r)?[]:setWords(showVal(r,v))), ...(r.words||[])];
  return cand.some(c=>sw.has(String(c).toLowerCase().slice(0,4))); }
async function settingVerb(x, barge, said, lead){ const items=setPairsOf(x);
  if(items.length>1) return await settingsMany(items, barge, said);
  const it=items[0]||{k:x&&x[0], v:x&&x[1]}, r=regOf(it.k);
  if(!r){ await whenQuiet(8000); localReply('', `I don’t have a setting called “${it.k||''}”.`); return false; }
  if(r.pref && !PREFS) await prefsLoad();
  const v=setParse(r, it.v);
  if(v===undefined){ await whenQuiet(8000); const ch=setChoices(r); localReply('', `${capFirst(setName(r))} can be ${ch.join(', ')||'changed in Settings'}. Which?`); return false; }
  if(sameVal(r, setNow(r), v)){ await whenQuiet(8000); localReply('', `${capFirst(setName(r))} is already ${showVal(r,v)}.`); return true; }
  const c=await prefCheck(r, v);
  if(!(c&&c.ok)){ await whenQuiet(8000); localReply('', `I can’t use that for ${setName(r)}: ${String((c&&c.error)||'it wasn’t taken').replace(/\.$/,'')}.`); return false; }
  if(barge || loosens(r, v)){ await whenQuiet(8000); askDo('set', [r.key, v], '', lead||''); return true; }
  const res=await setApply(r, v), ok=res===true||!!(res&&res.ok); await whenQuiet(8000);
  localReply('', res&&res.say?res.say:ok?`Done. ${setLabel(r)}: ${showVal(r,v)}.`:`I couldn’t change ${setLabel(r).toLowerCase()}.`); return ok; }
// Several settings: each checked, then one read-back list and one yes (anything loosening, over his voice, or not named
// in his own words), or done at once with one summary line and one Undo. Unknown or refused ones are said as not done.
async function settingsMany(items, barge, said){ const plan=[], left=[], already=[], seen=new Set();
  // at most MAX_ACTS settings in one go, as for any request in several parts (19-commands.js); the rest are left
  const over=items.length>MAX_ACTS; if(over) items=items.slice(0, MAX_ACTS);
  for(const it of items){ const r=regOf(it.k);
    if(!r){ left.push(`I don’t have a setting called “${it.k}”`); continue; }
    if(seen.has(r.key)) continue; seen.add(r.key);
    if(r.pref && !PREFS) await prefsLoad();
    const v=setParse(r, it.v);
    if(v===undefined){ left.push(`${setName(r)} can be ${setChoices(r).join(', ')||'changed in Settings'}`); continue; }
    if(sameVal(r, setNow(r), v)){ already.push(`${setName(r)} is already ${showVal(r,v)}`); continue; }
    const c=await prefCheck(r, v);
    if(!(c&&c.ok)){ left.push(`${setName(r)}: ${String((c&&c.error)||'it wasn’t taken').replace(/\.$/,'')}`); continue; }
    plan.push([r.key, v]); }
  // what is already so is said only when nothing else changes (Claude often restates a switch that is on: "quiet_on=on")
  const notes=[...(plan.length?[]:already), ...left.map(x=>x+', so that one isn’t done')],
    tail=((notes.length?capFirst(notes.join('; '))+'.':'')+(over?` That was more than ${numWord(MAX_ACTS)} settings, so I left the rest. Say those again.`:'')).trim();
  await whenQuiet(8000);
  if(!plan.length){ localReply('', tail||'Nothing needed changing.'); return !left.length; }
  const b=setBatch(plan), loose=plan.some(([k,v])=>loosens(regOf(k), v, b)), mine=plan.every(([k,v])=>setNamed(said||'', regOf(k), v));
  if(barge || loose || !mine){ askDo('set', ['*', plan], '', tail?tail+' ':''); return true; }
  await setApplyMany(plan, '', tail); return true; }
// Apply the list, say it in one line, and offer one Undo that puts every changed one back.
async function setApplyMany(plan, yesText, tail){ const done=[], failed=[]; let away='';
  for(const [k,v] of plan){ const r=regOf(k); if(!r){ failed.push(k); continue; }
    const was=setNow(r), res=await setApply(r, v), ok=res===true||!!(res&&res.ok);
    if(ok&&r.away&&v&&res.say) away=' '+res.say;
    if(ok) done.push([r, v, was]); else failed.push(setName(r)); }
  const line=(done.length?'Done: '+done.map(([r,v])=>`${setName(r)} ${showVal(r,v)}`).join(', ')+'.'+away:'')
    +(failed.length?` I couldn’t change ${andList(failed)}.`:'')+(tail?' '+tail:'');
  const bubble=localReply(yesText||'', line.trim()||'Nothing changed.');
  if(done.length && bubble) setUndoBtn(bubble, done);
  return done.length>0; }
function setUndoBtn(bubble, done){ const row=document.createElement('div'); row.className='askrow';
  const u=document.createElement('button'); u.type='button'; u.className='askbtn'; u.textContent='Undo';
  u.setAttribute('aria-label','Undo these setting changes');
  u.onclick=async()=>{ u.disabled=true; let n=0;
    for(const [r,,was] of done.slice().reverse()) if(was!==undefined){ const res=await setApply(r, was); if(res===true||(res&&res.ok)) n++; }
    row.classList.add('done'); u.textContent=n===done.length?'Undone':'Partly undone';
    showToast(n===done.length?'Put back as it was.':'I couldn’t put every one back.', n===done.length?'good':'warn'); };
  row.append(u); addKept(bubble,row); }
async function setConfirmed(pd, yesText){
  if(pd.args[0]==='*'){ await setApplyMany(pd.args[1]||[], yesText, ''); return; }
  const r=regOf(pd.args[0]); const res=r&&await setApply(r, pd.args[1]), ok=res===true||!!(res&&res.ok);
  localReply(yesText, res&&res.say?res.say:ok?`Done. ${setLabel(r)}: ${showVal(r,pd.args[1])}.`:'I couldn’t change that setting.'); }
// What Claude is shown: every setting, its value now, and what it may be.
function settingsCtx(){ const parts=allRegs().filter(r=>!r.when||r.when())
    .filter(r=>r.pref?(PREFS&&PREFS.applies&&PREFS.applies[r.key]):(r.conn||r.away||$(r.ctl))).map(r=>{
    const now=setNow(r), ch=setChoices(r); return `${r.key} = ${now===undefined?'?':showVal(r,now)} (${r.label}${ch.length?'; '+ch.slice(0,8).join(' / '):''})`; });
  return parts.length?'SETTINGS YOU CAN CHANGE when they ask (write [[do: set | key | value]]; several in one request go in one line: [[do: set | key=value; key=value]]; I read back any change that loosens safety): '+parts.join('; ')+'.\n':''; }
// The new rows in Settings: hands-free, rule offers, the channel Enter (Windows). Same markup as the rows around them.
function setRowsInit(){ const anchor=$('t-asksend'); if(!anchor||$('t-takecharge')) return; const row=anchor.closest('.sw'); if(!row) return;
  const mk=(id,text,tip)=>{ const d=document.createElement('div'); d.className='sw'; d.innerHTML=`<span></span><div class="toggle" id="${id}" role="switch" tabindex="0"></div>`;
    d.firstChild.textContent=text; d.lastChild.title=tip; return d; };
  const tc=mk('t-takecharge','Hands-free: act without asking','On: what you tell him to pass on, open or allow is done at once and he says what he did. Off: he asks first (the default for new installs).');
  const ro=mk('t-ruleoffers','Offer always-allow rules','After you allow the same command three times in a project, he offers once to stop it asking. A rule is written only after your yes.');
  const ce=mk('t-chanenter','Press Enter on the channel warning (Windows)','For sessions opened in a window of their own with his channel: he presses Enter on Claude Code’s “Loading development channels” warning. Off by default.');
  row.after(tc); tc.after(ro); ro.after(ce);
  tc.lastChild.onclick=()=>{ S.takeCharge=!S.takeCharge; saveSettings(); setRowsSync(); showToast(S.takeCharge?'Hands-free: I’ll act at once and say what I did.':'I’ll ask before I send, open or press anything.','good'); };
  ro.lastChild.onclick=async()=>{ await setApply(regOf('ruleOffers'), !(PREFS&&PREFS.prefs&&PREFS.prefs.ruleOffers)); };
  ce.lastChild.onclick=async()=>{ await setApply(regOf('channelEnter'), !(PREFS&&PREFS.prefs&&PREFS.prefs.channelEnter)); };
  [tc,ro,ce].forEach(d=>d.lastChild.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); d.lastChild.click(); } });
  prefsLoad().then(setRowsSync); setRowsSync(); }
// 1.3.1: two more rows in General, after Away mode: the care card and Getting set up in Today (both this browser's).
function setRowsMore(){ const anchor=$('t-away'); if(!anchor||$('t-carecard')) return; const row=anchor.closest('.sw'); if(!row) return;
  const mk=(id,text,foot)=>{ const d=document.createElement('div'); d.className='sw';
    d.innerHTML=`<span></span><div class="toggle" id="${id}" role="switch" tabindex="0"></div><small class="foot"></small>`;
    d.children[0].textContent=text; d.children[1].setAttribute('aria-label',text); d.children[2].textContent=foot; return d; };
  const cc=mk('t-carecard','Look after card','Once a day: work not pushed, changes not committed, a disk filling up.');
  const sc=mk('t-setupcard','Getting set up in Today','Phone, calendar, email and notifications, until each is done.');
  row.after(cc); cc.after(sc);
  cc.children[1].onclick=()=>{ S.careCard=S.careCard===false; saveSettings(); setRowsSync();
    if(S.careCard===false){ try{ CARE.card=null; cardsRender(); }catch(e){} } else { try{ careClaim(); }catch(e){} } };
  sc.children[1].onclick=()=>{ const hidden=setupHidden();
    if(hidden){ try{ localStorage.removeItem('luke.setupHidden'); }catch(e){} try{ setupCheckLoad(true); }catch(e){} }
    else { try{ setupCheckHide(); }catch(e){} }
    setRowsSync(); };
  [cc,sc].forEach(d=>d.children[1].onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); d.children[1].click(); } });
  setRowsSync(); }
function setRowsSync(){ const t=$('t-takecharge'); if(t){ t.classList.toggle('on',!!S.takeCharge); t.setAttribute('aria-checked',String(!!S.takeCharge)); }
  const sw=(id,on)=>{ const e=$(id); if(e){ e.classList.toggle('on',!!on); e.setAttribute('aria-checked',String(!!on)); } };
  sw('t-carecard', S.careCard!==false); try{ sw('t-setupcard', !setupHidden()); }catch(e){}
  const p=PREFS&&PREFS.prefs; if(!p) return;
  const le=$('t-learn'); if(le){ le.classList.toggle('on',p.learn!==false); le.setAttribute('aria-checked',String(p.learn!==false)); }
  const ro=$('t-ruleoffers'); if(ro){ ro.classList.toggle('on',!!p.ruleOffers); ro.setAttribute('aria-checked',String(!!p.ruleOffers)); }
  const ce=$('t-chanenter'); if(ce){ ce.classList.toggle('on',!!p.channelEnter); ce.setAttribute('aria-checked',String(!!p.channelEnter));
    const row=ce.closest('.sw'); if(row) row.hidden=!(PREFS.applies&&PREFS.applies.channelEnter); } }
window.addEventListener('load', ()=>{ try{ setRowsInit(); setRowsMore(); }catch(e){ console.warn('LUKE settings rows:',e); } });
