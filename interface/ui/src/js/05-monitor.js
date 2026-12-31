// ---------- monitor ----------
function colorFor(v,e,c){return v>=c?'var(--red)':v>=e?'var(--orange)':'var(--accent)'}     // the row also says "high" / "critical" in words (04-inspector.css)
const LOAD_WORDS={ok:'Normal', nominal:'Normal', elevated:'Elevated', critical:'Critical'};
// The bar moves by transform, not width: a width transition laid the page out on every frame of every poll.
function setBar(f,pct,e,c){ const el=$(f), s=(Math.min(100,Math.max(0,pct||0))/100).toFixed(3), bg=colorFor(pct||0,e,c);
  if(el.dataset.s!==s){ el.dataset.s=s; el.style.transform='scaleX('+s+')'; } if(el.dataset.bg!==bg){ el.dataset.bg=bg; el.style.background=bg; } }
function fmtUp(s){const h=Math.floor(s/3600),m=Math.floor(s%3600/60);return h?`${h}h ${m}m`:`${m}m`}
async function pollStats(){
  try{ const view=asleepPage?'asleep':((document.hidden && !micActive)?'hidden':'awake');   // lets the server know whether to listen for the wake phrase
    const s=await (await fetch('/stats?v='+view)).json(), T=CFG.thresholds; window.__stats=s;
    if(s.wake){ wakeInfo=s.wake; $('t-wake').classList.toggle('on',!!s.wake.on); $('t-wake').style.opacity=s.wake.available?'':'.35';
      $('wakeLabel').textContent=s.wake.available?'Wake by voice when my window is closed':'Wake by voice — not available: '+(s.wake.error||'no microphone');
      if(wakeSeq===null) wakeSeq=s.wake.seq; else if(s.wake.seq!==wakeSeq){ wakeSeq=s.wake.seq; wakePage(); } }
    talkSeen(s.talk);                                           // the talk key was pressed
    evSeen(s.events);                                           // a session has reported something: look at the board now
    try{ termSeen(s.term); }catch(e){ console.warn('LUKE sessions:',e); }
    try{ phoneSeen(s.phone); }catch(e){ console.warn('LUKE phone:',e); }
    try{ rtSeen(s); }catch(e){ console.warn('LUKE rules/instructions:',e); }
    try{ learnSeen(s); }catch(e){ console.warn('LUKE learning:',e); }
    try{ tasksSeen(s.tasks); }catch(e){ console.warn('LUKE reminders:',e); }
    try{ todaySeen(s.today, s.tasks); }catch(e){ console.warn('LUKE today:',e); }   // the Today panel and a brief at a set time (47-today.js)   // the list and reminders (48-tasks.js)   // a memory learned from what you said (41-learn.js)
    try{ pollKick(s); }catch(e){}                                  // something moved: the session list and inbox now   // always-allow offers, chained instructions      // the session host's sessions changed
    // The page file changed on disk (an update): reload quietly once nothing is going on.
    if(s.ui){ if(!uiVer) uiVer=s.ui; else if(s.ui!==uiVer && !busy && !speaking && !ttsBusy && !$('in').value.trim() && !pendingAccess && !pendingSend && !pendingStart && !pendingPick && !(opening&&!opening.done) && !pendingAnswer && !pendingDo && !compose && !halfTyped() && !pendingFor && !tune.on && !tune.starting && !TERM.perm && !TERM.copy && !(typeof WRAP!=='undefined'&&(WRAP.pending||WRAP.busy)) && !(typeof PARTS!=='undefined'&&PARTS) && !(typeof SVC!=='undefined'&&SVC.busy()) && !(typeof SIGNIN!=='undefined'&&SIGNIN.busy())){ try{sessionStorage.setItem('luke.quiet','1')}catch(e){} location.reload(); return; } }
    if(!standby && Date.now()-seenSaved>60000){ seenSaved=Date.now(); try{localStorage.setItem('luke.lastSeen',String(seenSaved))}catch(e){} }
    if(s.cpu!=null){$('v-cpu').textContent=s.cpu.toFixed(0)+'%';setBar('f-cpu',s.cpu,101,101)}
    if(s.ram&&s.ram.pct!=null){$('v-ram').textContent=`${s.ram.used_gb}/${s.ram.total_gb} GB`;setBar('f-ram',s.ram.pct,T.ram_elevated,T.ram_critical)}
    if(s.gpu){ $('gpuName').textContent=s.gpu.name?'GPU · '+s.gpu.name:'GPU —';
      if(s.gpu.util!=null){$('v-gpu').textContent=s.gpu.util.toFixed(0)+'%';setBar('f-gpu',s.gpu.util,101,101)}
      if(s.gpu.vram_pct!=null){$('v-vram').textContent=`${(s.gpu.vram_used/1024).toFixed(1)}/${(s.gpu.vram_total/1024).toFixed(1)} GB`;setBar('f-vram',s.gpu.vram_pct,T.vram_elevated,T.vram_critical)}
      if(s.gpu.temp!=null){$('v-temp').textContent=s.gpu.temp.toFixed(0)+'°C'+(s.gpu.power!=null?`  ·  ${s.gpu.power.toFixed(0)}W`:'');setBar('f-temp',s.gpu.temp,T.gputemp_elevated,T.gputemp_critical)} }
    if(s.swap)$('v-swap').textContent=`${s.swap.used_gb}/${s.swap.total_gb} GB`;
    if(s.procs!=null)$('v-procs').textContent=s.procs;
    (s.disks||[]).forEach(d=>{ if(d.drive==='C')$('v-cfree').textContent=d.free_gb+' GB'; if(d.drive==='D')$('v-dfree').textContent=d.free_gb+' GB'; });
    $('v-up').textContent=fmtUp(s.uptime_s); $('v-model').textContent=stateWord(({loading:'LOADING',off:'OFF',asleep:'RESTING',stopping:'RESTING'})[s.model&&s.model.status]||(s.model_up?((s.model&&s.model.label)||'ONLINE'):'OFFLINE')); applyModel(s.model);
    const pill=$('statePill'), pc='pill '+s.state, pw=LOAD_WORDS[s.state]||stateWord(String(s.state||'').toUpperCase()); if(pill.className!==pc) pill.className=pc; if(pill.textContent!==pw) pill.textContent=pw;
    $('reasons').textContent=s.reasons.length?s.reasons.join(' · '):''; try{ pcBarSet(s); }catch(e){}
    pushHist(cpuH,s.cpu); pushHist(gpuH,s.gpu&&s.gpu.util); pushHist(ramH,s.ram&&s.ram.pct); drawSpark();
    const prev=loadState; loadState=s.state; throttle={voice:s.recommend.voice, defer:s.recommend.defer};
    if(s.state==='critical'&&prev!=='critical') notify(`Machine under heavy load (${s.reasons.join(', ')}) — voice is paused until it clears.`,'crit','load');
    else if(s.state!=='critical'&&prev==='critical') resolveAlert('load');
    // connect / disconnect on our own when the model server comes and goes
    if(s.model_up && !modelUp){ modelUp=true; resolveAlert('model'); if(!busy) setState('ONLINE','on'); modelArrived(s.model); welcome(); }
    else if(!s.model_up && modelUp){ modelUp=false; setState('MODEL OFFLINE','off'); notify('The model server went offline.','crit','model'); }
  }catch(e){}
  setTimeout(pollStats, CFG?.statsIntervalMs||2000);
}
let sessKey='', prevActive=null, lastAnnounce={};
const sayName=n=>n.replace(/([a-z])([A-Z])/g,'$1 $2').replace(/[-_]+/g,' ');
// He speaks up, once, when a session that was working stops — that is usually the moment it needs you.
function sessionQuiet(name){ showToast(`${name} has gone quiet — it may be waiting on you.`,'info');
  if(S.voiceOn && throttle.voice && !busy && !speaking && !ttsBusy) speak(`Sir, ${sayName(name)} has gone quiet. It may be waiting on you.`); }
async function pollSessions(){
  try{ const d=await (await fetch('/sessions')).json(); window.__sessions=d;
    try{ channels=(await (await fetch('/channels')).json()).channels||[]; checkQueuedTell(); }catch(e){}
    const nowActive=new Map(d.sessions.filter(s=>!s.subagent).map(s=>[s.id,baseName(s.project)]));
    // The board's "needs you" notice has taken this one's place; it is kept only for a server that has no board.
    if(prevActive && S.watch && !board){ for(const [id,name] of prevActive){ if(!nowActive.has(id) && Date.now()-(lastAnnounce[id]||0)>600000){ lastAnnounce[id]=Date.now(); sessionQuiet(name); } } }
    const moved=!!prevActive && (nowActive.size!==prevActive.size || [...nowActive.keys()].some(k=>!prevActive.has(k)));
    prevActive=nowActive;
    const ck=channels.map(c=>c.id).join(',');
    if(moved || ck!==chanKey){ chanKey=ck; refreshBoard(); }      // a session started, stopped or linked: the board has changed
  }catch(e){}
  sessionsSoon(Math.max(15000, CFG?.sessionsIntervalMs||0));     // a slow fallback: a change shows at once (pollKick)
}
// The session list and the inbox are read again at once when /stats says something moved (session events, the
// session host, the phone), instead of on short timers (2026-12-18: 75 requests a minute at rest before).
let sessTimer=null, kickKey=null;
function sessionsSoon(ms){ clearTimeout(sessTimer); sessTimer=setTimeout(pollSessions, ms); }
function pollKick(s){ const k=[(s.events||{}).seq, (s.term||{}).seq, (s.phone||{}).seq].join('|');
  if(kickKey!==null && k!==kickKey){ sessionsSoon(300); try{ inboxPoll(); }catch(e){} } kickKey=k; }

