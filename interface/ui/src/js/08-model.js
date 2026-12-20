// ---------- fast / deep: which model answers ----------
// The LUKE server owns the model process. The page only names a mode; /stats reports how the switch is going.
let modeState=null, modeAnnounce='';
const MODE_RE=/^(?:please\s+)?(?:(?:switch|change|go|move)(?:\s+(?:back|over))?\s+(?:in)?to\s+|use\s+)?(?:the\s+)?(fast|faster|quick|quicker|deep|deeper|smart|smarter|claude|cloud)\s+(?:mode|model)[\s.!]*$/i;
const modeFor=w=>/claude|cloud/i.test(w)?'claude':/fast|quick/i.test(w)?'fast':'deep';
const MODE_SAY={fast:'Fast mode. I’ll keep it quick.', deep:'Deep mode. I’ll take a little longer and think it through.',
  claude:'Claude mode. From here on, what you say goes to Anthropic through your subscription.'};
const CLAUDE_NAMES={haiku:'Haiku',sonnet:'Sonnet',opus:'Opus',fable:'Fable'}, EFFORT_NAMES={'':'Claude’s default',low:'Low',medium:'Medium',high:'High',xhigh:'Extra high'};
const inClaude=()=>(modeState?modeState.mode:(CFG&&CFG.mode))==='claude';   // before the first status arrives, go by what the server said at start-up
function modeLabel(k){ const m=((CFG&&CFG.modes)||[]).find(x=>x.key===k); return m?m.label:(k||'').toUpperCase(); }
function initModeSwitch(){ const seg=$('modeSeg'), modes=(CFG&&CFG.modes)||[]; seg.classList.toggle('show',modes.length>0);
  seg.querySelectorAll('div').forEach(d=>{ const m=modes.find(x=>x.key===d.dataset.mode); d.style.display=m?'':'none'; if(m) d.title=m.name+' — '+m.blurb; d.onclick=()=>setMode(d.dataset.mode); }); }
function applyModel(m){ if(!m||!CFG) return; const prev=modeState; modeState=m;
  if(m.alias) CFG.model=m.alias; if(m.ctx) CFG.ctx=m.ctx;
  const seg=$('modeSeg'); seg.classList.toggle('loading',m.status==='loading');
  seg.querySelectorAll('div').forEach(d=>d.classList.toggle('on',d.dataset.mode===m.mode));
  if(m.status==='loading'){ modelUp=false; setState('LOADING '+modeLabel(m.mode)+' MODEL','on'); }
  else if(m.status==='off'||m.status==='stopping'||m.status==='asleep'){ modelUp=false; setState(asleepPage?'ASLEEP':(m.status==='off'?'MODEL OFF':'MODEL RESTING'),'off'); }
  else if(m.status==='error' && (!prev||prev.status!=='error')){ modeAnnounce=''; notify(m.mode==='claude'?'Claude mode is not available. '+m.error:'The '+modeLabel(m.mode)+' model would not load: '+m.error,'crit','modelswitch'); }
  else if(m.status==='ready' && !m.error) resolveAlert('modelswitch'); }
// The model has just come up — after a switch you asked for, or on its own.
function modelArrived(m){ const asked=modeAnnounce; modeAnnounce='';
  if(!asked){ showToast('Model ready.','good'); return; }
  const lab=modeLabel(m&&m.mode);
  if(m&&m.mode===asked){ addDivider(lab+' mode'); showToast(lab+' mode is ready.','good'); if(S.voiceOn&&throttle.voice&&MODE_SAY[asked]) speak(MODE_SAY[asked]); }
  else notify('The '+modeLabel(asked)+' model would not load'+(m&&m.error?': '+m.error:'')+'. Still in '+lab+' mode.','warn','modelswitch'); }
async function setMode(mode){ if(!CFG||!((CFG.modes)||[]).some(x=>x.key===mode)) return;
  const cur=modeState||{}, label=modeLabel(mode);
  if(cur.status==='loading'){ showToast('Still loading the '+modeLabel(cur.mode)+' model — one moment.'); return; }
  if(cur.mode===mode && cur.status==='ready' && modelUp){ showToast(label+' mode is already on.','good'); return; }
  stop(); closeAlerts(); modeAnnounce=mode;
  try{ const r=await fetch('/model',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mode})}); if(!r.ok) throw 0;
    applyModel(await r.json()); showToast(mode==='claude'?'Connecting to Claude…':'Loading the '+label+' model…'); }
  catch(e){ modeAnnounce=''; showToast('Could not switch — the LUKE server did not answer.','crit'); } }

