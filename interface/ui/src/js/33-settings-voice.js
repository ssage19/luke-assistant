// ---------------------------------------------------------------- Settings he can change for you (2026-12-18)
// "Make your answers longer", "talk faster", "stop asking before you send", "take charge": Claude writes
// [[do: set | key | value]] with a key from SET_REG (listed in the context by settingsCtx). The change goes through the
// setting's own control (its click / change handler), so every side effect is the same as a click in Settings.
// A change that loosens safety (SET_REG[].loosen) is read back and waits for a yes (the owner's choice, 2026-12-18);
// said over his voice, any change asks first. Server-side settings (luke_prefs.py) go through /brain/prefs.
const SET_REG=[
  {key:'address',      ctl:'s-address',    label:'What I call you', confirm:true},
  {key:'greeting',     ctl:'s-greeting',   label:'How I greet you when you open me'},
  {key:'voiceOn',      ctl:'t-voice',      label:'Spoken replies'},
  {key:'micOn',        ctl:'t-mic',        label:'Hands-free microphone (listening for his name)'},
  {key:'barge',        ctl:'t-barge',      label:'Free conversation (talk over him)'},
  {key:'watch',        ctl:'t-watch',      label:'Tell me when a project needs me'},
  {key:'askSend',      ctl:'t-asksend',    label:'Ask before sending to a session', loosen:false},
  {key:'takeCharge',   ctl:'t-takecharge', label:'Hands-free: send, open and answer prompts without asking', loosen:true},
  {key:'shareProfile', ctl:'t-share',      label:'Share my profile with Claude', loosen:true},
  {key:'wake',         ctl:'t-wake',       label:'Wake by voice when the window is closed'},
  {key:'length',       ctl:'s-length',     label:'Reply length'},
  {key:'appearance',   ctl:'s-appearance', label:'Appearance (dark, light, or follow the system)'},
  {key:'rate',         ctl:'s-rate',       label:'Speaking speed'},
  {key:'voice',        ctl:'s-voice',      label:'Voice'},
  // who does his thinking (37-setup-wizard.js); switching to the local model loads a large model, so it is read back first
  {key:'provider',     ctl:'s-provider',   label:'Who answers (your Claude account, an API key, or a model on this PC)', ask:'local',
                       when:()=>!!WIZ.avail, apply:v=>providerSet(v)},
  {key:'claudeModel',  ctl:'s-claude',     label:'Claude model'},
  {key:'claudeEffort', ctl:'s-effort',     label:'Claude reasoning effort'},
  {key:'endWait',      ctl:'s-endwait',    label:'How long he waits after you stop'},
  {key:'holdKey',      ctl:'s-holdkey',    label:'Hold-to-talk key'},
  {key:'learn',        pref:true,          label:'Learn about me automatically from what I say (off: only what I ask you to remember)'},
  {key:'ruleOffers',   pref:true,          label:'Offer always-allow rules for commands I keep allowing'},
  {key:'channelEnter', pref:true,          label:'Press Enter on Claude Code’s channel warning for me (Windows)', loosen:true},
  {key:'away',         away:true,          label:'Away mode (risky commands wait for me)', loosen:false},
];
let PREFS=null;
async function prefsLoad(){ try{ PREFS=await termApi('/brain/prefs'); }catch(e){} return PREFS; }
const regOf=k=>{ const s=String(k||'').trim().toLowerCase(); return SET_REG.find(r=>r.key.toLowerCase()===s) || SET_REG.find(r=>r.label.toLowerCase().includes(s)&&s.length>3) || null; };
const isToggle=r=>!!(r.pref||r.away||String(r.ctl||'').startsWith('t-'));
function setNow(r){ if(r.pref) return PREFS&&PREFS.prefs?PREFS.prefs[r.key]:undefined;
  if(r.away) return !!(typeof IB!=='undefined' && IB.away && IB.away.on);       // the inbox's poll (30-inbox.js)
  const el=$(r.ctl); if(!el) return undefined;
  return isToggle(r) ? el.classList.contains('on') : el.value; }
function setChoices(r){ if(isToggle(r)) return ['on','off'];
  const el=$(r.ctl); if(!el) return [];
  if(el.tagName==='SELECT') return [...el.options].map(o=>o.value);
  if(el.type==='range') return [`${el.min} to ${el.max}`];
  return []; }
const showVal=(r,v)=>isToggle(r)?(v?'on':'off'):(v===''?'default':String(v));
// Their words -> a value the control takes, or undefined.
function setParse(r, raw){ const s=String(raw==null?'':raw).trim().toLowerCase();
  if(isToggle(r)){ if(/^(on|yes|true|enable|enabled|start|1)$/.test(s)) return true; if(/^(off|no|false|disable|disabled|stop|0)$/.test(s)) return false; return undefined; }
  const el=$(r.ctl); if(!el) return undefined;
  if(el.type==='range'){ const cur=parseFloat(el.value), st=parseFloat(el.step||'0.1')||0.1;
    let v=/^(faster|quicker|up|more)$/.test(s)?cur+st*2:/^(slower|down|less)$/.test(s)?cur-st*2:parseFloat(s);
    if(!isFinite(v)) return undefined; return Math.min(parseFloat(el.max), Math.max(parseFloat(el.min), Math.round(v/st)*st)).toFixed(2); }
  if(el.tagName==='SELECT'){ const os=[...el.options];
    const hit=os.find(o=>o.value.toLowerCase()===s)||os.find(o=>o.textContent.trim().toLowerCase()===s)||
      (s==='default'?os.find(o=>o.value===''):null)||os.filter(o=>s.length>2&&(o.textContent.toLowerCase().includes(s)||o.value.toLowerCase().includes(s)))[0];
    return hit?hit.value:undefined; }
  if(el.tagName==='INPUT' && el.type==='text') return nameFrom(raw)||undefined;   // a name (36-onboarding.js)
  return undefined; }
// Does this change loosen safety? Then it is read back first (Settings > "Hands-free" and the like).
function loosens(r, v){ return !!r.confirm || (r.loosen!==undefined && v===r.loosen) || (r.ask!==undefined && v===r.ask); }   // confirm: read back always (a new name)
async function setApply(r, v){
  if(r.apply) return await r.apply(v);                                   // {ok, say}: a setting with its own way of being changed
  if(r.pref){ const d=await termApi('/brain/prefs',{key:r.key, value:v}).catch(()=>null); if(d&&d.prefs) PREFS=d; setRowsSync(); return !!(d&&d.ok); }
  if(r.away){ const x=await brainAct('away',[v?'on':'off']); return !!x.ok; }
  const el=$(r.ctl); if(!el) return false;
  if(isToggle(r)){ if(el.classList.contains('on')!==v) el.click(); return true; }
  el.value=v; el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('change',{bubbles:true})); return el.value===String(v); }
DO_ASK.set=a=>{ const r=regOf(a[0]); if(!r) return 'Change that setting?';
  if(r.key==='address') return `Call you ${a[1]}?`;
  if(r.key==='provider' && a[1]==='local'){ const l=(WIZ.st&&WIZ.st.local)||{}, m=(l.models||[]).find(x=>x.id===l.local_model)||(l.models||[]).find(x=>x.ready);
    return `Switch to the model on this PC? It loads ${m?m.id+(m.size_gb?', '+m.size_gb+' GB,':''):'a large model'} into this PC’s memory, and replies stay here.`; }
  return r.key==='takeCharge'&&a[1]===true ? 'Turn on hands-free? I’ll send messages, open sessions and press Yes on prompts without asking you first.'
    : r.key==='askSend'&&a[1]===false ? 'Stop asking before I send to a session? What you tell me to pass on will go at once.'
    : r.key==='shareProfile'&&a[1]===true ? 'Share your profile with Claude? It goes with every request from then on.'
    : r.key==='channelEnter'&&a[1]===true ? 'Let me press Enter on Claude Code’s channel warning in windows I open?'
    : r.key==='away'&&a[1]===false ? 'Switch away mode off? Risky commands will no longer wait for you.'
    : `Set ${r.label.toLowerCase()} to ${showVal(r,a[1])}?`; };
async function settingVerb(x, barge){ const r=regOf(x[0]);
  if(!r){ await whenQuiet(8000); localReply('', `I don’t have a setting called “${x[0]||''}”.`); return false; }
  if(r.pref && !PREFS) await prefsLoad();
  const v=setParse(r, x[1]);
  if(v===undefined){ await whenQuiet(8000); const ch=setChoices(r); localReply('', `${r.label} can be ${ch.join(', ')||'changed in Settings'}. Which?`); return false; }
  if(String(setNow(r))===String(v)){ await whenQuiet(8000); localReply('', `${r.label} is already ${showVal(r,v)}.`); return true; }
  if(barge || loosens(r, v)){ await whenQuiet(8000); askDo('set', [r.key, v], ''); return true; }
  const res=await setApply(r, v), ok=res===true||!!(res&&res.ok); await whenQuiet(8000);
  localReply('', res&&res.say?res.say:ok?`Done. ${r.label}: ${showVal(r,v)}.`:`I couldn’t change ${r.label.toLowerCase()}.`); return ok; }
async function setConfirmed(pd, yesText){ const r=regOf(pd.args[0]); const res=r&&await setApply(r, pd.args[1]), ok=res===true||!!(res&&res.ok);
  localReply(yesText, res&&res.say?res.say:ok?`Done. ${r.label}: ${showVal(r,pd.args[1])}.`:'I couldn’t change that setting.'); }
// What Claude is shown: every setting, its value now, and what it may be.
function settingsCtx(){ const parts=SET_REG.filter(r=>!r.when||r.when()).filter(r=>r.pref?(PREFS&&PREFS.applies&&PREFS.applies[r.key]):(r.away||$(r.ctl))).map(r=>{
    const now=setNow(r), ch=setChoices(r); return `${r.key} = ${now===undefined?'?':showVal(r,now)} (${r.label}${ch.length?'; '+ch.slice(0,8).join(' / '):''})`; });
  return parts.length?'SETTINGS YOU CAN CHANGE when they ask (write [[do: set | key | value]]; I read back any change that loosens safety): '+parts.join('; ')+'.\n':''; }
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
function setRowsSync(){ const t=$('t-takecharge'); if(t){ t.classList.toggle('on',!!S.takeCharge); t.setAttribute('aria-checked',String(!!S.takeCharge)); }
  const p=PREFS&&PREFS.prefs; if(!p) return;
  const le=$('t-learn'); if(le){ le.classList.toggle('on',p.learn!==false); le.setAttribute('aria-checked',String(p.learn!==false)); }
  const ro=$('t-ruleoffers'); if(ro){ ro.classList.toggle('on',!!p.ruleOffers); ro.setAttribute('aria-checked',String(!!p.ruleOffers)); }
  const ce=$('t-chanenter'); if(ce){ ce.classList.toggle('on',!!p.channelEnter); ce.setAttribute('aria-checked',String(!!p.channelEnter));
    const row=ce.closest('.sw'); if(row) row.hidden=!(PREFS.applies&&PREFS.applies.channelEnter); } }
window.addEventListener('load', ()=>{ try{ setRowsInit(); }catch(e){ console.warn('LUKE settings rows:',e); } });
