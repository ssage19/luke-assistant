// ---------------------------------------------------------------- A Claude process waiting before the first turn (2026-12-18)
// Claude's first word comes 1.1 s after a request when a process is already waiting, 2.0 s from a cold start (measured,
// eval/latency_build). The server starts the next one after every reply; this makes sure one is waiting from the moment
// the window opens or wakes too, for exactly the instructions the next turn will send (persona(), the Claude model and
// effort, and whether the profile is shared). The server does nothing when a matching one already waits, so calling
// often is cheap. Never while asleep, in standby or out of Claude mode.
let warmAt=0;
function claudeWarm(force){ try{
  if(!CFG||!inClaude()||asleepPage||standby||document.hidden) return;
  if(!force && Date.now()-warmAt<55000) return; warmAt=Date.now();
  termApi('/brain/warm',{system:persona(), claude:{model:S.claudeModel, effort:S.claudeEffort, share:!!S.shareProfile}}).catch(()=>{});
}catch(e){} }
setInterval(()=>claudeWarm(false), 60000);
document.addEventListener('visibilitychange', ()=>{ if(!document.hidden) claudeWarm(true); });
window.addEventListener('focus', ()=>claudeWarm(false));
window.addEventListener('load', ()=>setTimeout(()=>claudeWarm(true), 4000));
['s-claude','s-effort','t-share'].forEach(id=>{ const el=$(id); if(el) el.addEventListener(id==='t-share'?'click':'change', ()=>setTimeout(()=>claudeWarm(true), 300)); });
