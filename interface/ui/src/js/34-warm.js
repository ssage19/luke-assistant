// ---------------------------------------------------------------- A Claude process waiting before the first turn (2026-12-18)
// Claude's first word comes 1.1 s after a request when a process is already waiting, 2.0 s from a cold start (measured,
// eval/latency_build). The server starts the next one after every reply; this makes sure one is waiting from the moment
// the window opens or wakes too, for exactly the instructions the next turn will send (persona(), the Claude model and
// effort, and whether the profile is shared). The server does nothing when a matching one already waits, so calling
// often is cheap. Never while asleep, in standby or out of Claude mode.
// 1.3.1: the instructions change when a note is added or forgotten, or a setting changes; the process waiting for the
// old ones would then be no use and the next turn would start cold. A change is noticed within a few seconds and a
// process for the new instructions is asked for at once (the server keeps the newest one even if a reply is running).
let warmAt=0, warmSys='';
function claudeWarm(force){ try{
  if(!CFG||!inClaude()||provNow()===''||asleepPage||standby||document.hidden) return;      // '': nobody is chosen to answer
  const sys=persona(), key=sys+'\n'+S.claudeModel+'\n'+S.claudeEffort+'\n'+!!S.shareProfile;
  if(!force && key===warmSys && Date.now()-warmAt<55000) return; warmAt=Date.now(); warmSys=key;
  termApi('/brain/warm',{system:sys, claude:{model:S.claudeModel, effort:S.claudeEffort, share:!!S.shareProfile}}).catch(()=>{});
}catch(e){} }
setInterval(()=>claudeWarm(false), 5000);      // cheap: a string is compared; a request goes only on a change or once a minute
document.addEventListener('visibilitychange', ()=>{ if(!document.hidden) claudeWarm(true); });
window.addEventListener('focus', ()=>claudeWarm(false));
window.addEventListener('load', ()=>setTimeout(()=>claudeWarm(true), 4000));
['s-claude','s-effort','t-share'].forEach(id=>{ const el=$(id); if(el) el.addEventListener(id==='t-share'?'click':'change', ()=>setTimeout(()=>claudeWarm(true), 300)); });
