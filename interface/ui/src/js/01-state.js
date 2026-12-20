const app=document.getElementById('app'), $=id=>document.getElementById(id);
let CFG=null, history=[], busy=false, throttle={voice:true,defer:false}, loadState='nominal', modelUp=false;
// rate = speech speed (higher is faster). barge = saying "Luke" while he talks interrupts him.
const DEF={temp:0.7, max:4096, voice:'', voiceOn:true, micOn:false, think:false, rate:1.1, sys:'', barge:true, watch:true, stt:'local', claudeModel:'sonnet', claudeEffort:'', shareProfile:false, length:'brief', askSend:true, takeCharge:false, brain:true, holdKey:'ControlRight', endWait:'quick', micBar:0.008, leadIn:24, talkBar:0.03, sttModel:'base.en', appearance:'dark', v:4};
let heldLine='', heardNote='', noteUntil=0;     // the line under the conversation: what it said before he paused; a note that stays readable a few seconds
let S=loadSettings();
// Safe defaults for new installs (2026-12-18): he asks before sending to a session ("Send it?"), before opening one the
// model named, and before pressing anything on a prompt. "Hands-free" (S.takeCharge, Settings or "Luke, take charge")
// turns those questions off. An install from before keeps what it had: hands-free on (the owner's wish of 2026-12-16,
// marked by luke.takeCharge = '1'), and its own Ask-before-sending choice.
try{ const raw=JSON.parse(localStorage.getItem('luke.settings')||'null'), was=localStorage.getItem('luke.takeCharge');
  if(raw && raw.takeCharge===undefined){ S.takeCharge=(was==='1'); localStorage.setItem('luke.settings',JSON.stringify(S)); }
  if(!was) localStorage.setItem('luke.takeCharge','2'); }catch(e){}
const tune={on:false, open:false};      // "Tune to my voice" (further down); on = it has the microphone
// Hold-to-talk, the talk key and corrections (the code is beside the microphone section; the state is here because setState reads it).
let hold={on:false, src:'', n:0, blocks:[], maxTimer:null, startTimer:null, keyDown:false, opening:false, cancelled:false, ending:false, state:null, downAt:0};
let capRing=[], holdCloseTimer=null, micPress=null, micHeld=false, talkSeq=null, talkAtLoad=false, talkUntil=0, talkTimer=null, talkPrev=null;
let lastHeard=null, heardShown=null, voiceTurn=null, vocab={words:[],fixes:[]};
const HOLD={delay:150, minMs:250, maxMs:30000, preroll:8, tail:200, keepOpen:15000}, HOLD_KEYS={ControlRight:'Right Ctrl', F9:'F9'};

function loadSettings(){ try{ const old=localStorage.getItem('anorak.settings');   // the name from before he was Luke
  if(old){ if(!localStorage.getItem('luke.settings')) localStorage.setItem('luke.settings',old); localStorage.removeItem('anorak.settings'); }
  const s={...DEF, ...JSON.parse(localStorage.getItem('luke.settings')||'{}')};
  if(s.v!==DEF.v){ s.temp=DEF.temp; s.max=DEF.max; s.v=DEF.v;   // apply new defaults on upgrade, keep other prefs
    if(s.sys&&s.sys.trim()){ localStorage.setItem('luke.sys.before-v4',s.sys); s.sys=''; }   // his instructions were rewritten: an edited older copy is set aside, not lost
    localStorage.setItem('luke.settings',JSON.stringify(s)); }
  return s; }catch(e){ return {...DEF}; } }
function saveSettings(){ try{localStorage.setItem('luke.settings',JSON.stringify(S))}catch(e){} try{ phonePrefs(); }catch(e){} }
function setState(t,c){ if(hold.on){ hold.state=[t,c||'']; return; } plate(t,c); }   // while a key is held the plate says so; the state underneath is kept for afterwards
function plate(t,c){ plateWant=[t,c]; try{ const o=t==='ONLINE'?plateOver():null; if(o){ t=o[0]; c=o[1]; } }catch(_){}      // ux8
  const st=$('statetext'), w=stateWord(t); st.dataset.raw=t; if(st.textContent!==w) st.textContent=w; $('dot').className='dot '+(c||'');
  st.parentElement.classList.toggle('rest', t==='ONLINE');     // "Ready" is not shown (2026-12-19): the word appears beside the line only when it says something
  document.title=(t==='ONLINE'?'':'● ')+((CFG&&CFG.name)||'LUKE')+(window.__termCount?' ('+window.__termCount+')':'')+(t==='ONLINE'?'':' · '+w.toLowerCase()); }
// The state is kept in capitals as a key (the code compares it); it is shown in sentence case ("Model offline").
const STATE_WORDS={'HOLD · LISTENING':'Listening while you hold', ONLINE:'Ready', 'MODEL OFF':'Resting', 'MODEL RESTING':'Resting'};
function stateWord(t){ t=String(t||''); if(STATE_WORDS[t]) return STATE_WORDS[t]; return /[a-z]/.test(t) ? t : t.charAt(0)+t.slice(1).toLowerCase(); }
const stateRaw=()=>{ const st=$('statetext'); return st.dataset.raw||st.textContent; };

