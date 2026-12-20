"""Review 2, ui\\index.html.
- A permission wait is said only once Claude Code has confirmed it (wait_sure), from a board read just before, and at
  most once in two minutes per project.
- Nothing unprompted is said while he is speaking, a sentence of his is being written out, the talk key is held, or
  the voice check is open.
- "X has finished." waits for the session's own idle notice (nobody at that window), a headless run, or this window
  being the one in front.
- Voice check: a time limit, the run deleted when the window closes or the start fails, REDO LAST LINE, USE THESE can
  be undone, the defaults link covers only what the check owns.
- One line under the board while the hooks are installed and no session has reported yet.
"""
import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
import sys
sys.path.insert(0, r"D:\LUKE\eval\events_build\review2")
from patchlib import patch

P = r"D:\LUKE\interface\ui\index.html"
patch(P, [
    # ---------------------------------------------------------------- styles
    ("""  .pwant:empty{display:none} .prow.open .pwant{white-space:normal; overflow-wrap:anywhere}
""",
     """  .pwant:empty{display:none} .prow.open .pwant{white-space:normal; overflow-wrap:anywhere}
  .snote{font:400 9.5px/1.5 var(--mono); letter-spacing:.08em; text-transform:uppercase; color:var(--steel); opacity:.8; padding:9px 0 0}
  .toast .tact{font:600 10.5px var(--display); letter-spacing:.18em; text-transform:uppercase; color:var(--glow); cursor:pointer; margin-left:14px; pointer-events:auto}
  .toast .tact:hover{text-decoration:underline}
  .tunedef+.tunedef{margin-top:4px}
"""),
    # ---------------------------------------------------------------- settings row: two links
    ("""<div class="tunedef" id="tuneDef" style="display:none">restore listening defaults</div></div>""",
     """<div class="tunedef" id="tuneBack" style="display:none">put back what I had</div><div class="tunedef" id="tuneDef" style="display:none">undo the voice check’s settings</div></div>"""),
    # ---------------------------------------------------------------- toast with one action
    ("""function showToast(text,level){ const el=$('toast'); el.className='toast show '+level; el.textContent=text;
  clearTimeout(toastTimer); toastTimer=setTimeout(()=>{el.className='toast';},4500); }""",
     """function showToast(text,level,act){ const el=$('toast'); el.className='toast show '+level; el.textContent=text;
  if(act&&act.text&&typeof act.go==='function'){ const a=document.createElement('span'); a.className='tact'; a.textContent=act.text;      // one way back, for a few seconds
    a.onclick=()=>{ clearTimeout(toastTimer); el.className='toast'; try{ act.go(); }catch(e){ console.warn('LUKE toast:',e); } }; el.appendChild(a); }
  clearTimeout(toastTimer); toastTimer=setTimeout(()=>{el.className='toast';},act?10000:4500); }"""),
    # ---------------------------------------------------------------- no reload in the middle of a voice check
    ("""if(s.ui){ if(!uiVer) uiVer=s.ui; else if(s.ui!==uiVer && !busy && !speaking && !ttsBusy && !$('in').value.trim() && !pendingAccess && !pendingSend && !pendingStart && !pendingAnswer){""",
     """if(s.ui){ if(!uiVer) uiVer=s.ui; else if(s.ui!==uiVer && !busy && !speaking && !ttsBusy && !$('in').value.trim() && !pendingAccess && !pendingSend && !pendingStart && !pendingAnswer && !tune.on && !tune.starting){"""),
    # ---------------------------------------------------------------- the note under the board
    ("""function evSeen(e){ if(!e||typeof e.seq!=='number') return;
""",
     """// Installed, but no session has reported since his server started: the rows are still read from the transcripts.
// One quiet line says so, and goes with the first report.
function evNote(e){ try{ const host=$('sessList'); if(!host) return; let n=$('sessNote');
    const show=!!(e&&e.hooks&&e.received===0&&board&&Array.isArray(board.projects)&&board.projects.length&&!asleepPage&&!standby);
    if(!show){ if(n) n.remove(); return; }
    if(!n){ n=document.createElement('div'); n.id='sessNote'; n.className='snote'; n.textContent='No live reports yet. Sessions opened before the link was added report once reopened.'; host.parentNode.insertBefore(n,host.nextSibling); } }catch(_){} }
function evSeen(e){ evNote(e); if(!e||typeof e.seq!=='number') return;
"""),
    # ---------------------------------------------------------------- waits: confirmed, fresh, not twice in two minutes
    ("""const PERM_SAY_S=8;                                               // you may be at that window answering it: give it this long first
const waitedS=p=>(p.wait_s||0)+(Date.now()-boardAt)/1000;
""",
     """// A permission prompt is said only when Claude Code itself has confirmed that nobody has answered it (wait_sure: its own
// notice, about six seconds in). Never on age alone: the session reports the request, not your answer, so a command you
// allowed at once and that then runs for a minute would otherwise be announced as waiting.
const PERM_QUIET_MS=120000, BOARD_FRESH_MS=3000;                  // one such line per project in two minutes; said only from a board this fresh
const permSaid={}; let nyFreshAt=0, finFreshAt=0;
const permQuiet=p=>Date.now()-(permSaid[p.id]||0)<PERM_QUIET_MS;
// Before a line about a wait or a finish is said after a delay, the board is read again: what it says may be over.
// True when a fresh read has been asked for (the caller returns; refreshBoard runs the check again).
function staleBoard(which){ if(Date.now()-boardAt<=BOARD_FRESH_MS) return false;
  const last=which==='fin'?finFreshAt:nyFreshAt; if(Date.now()-last>5000){ if(which==='fin') finFreshAt=Date.now(); else nyFreshAt=Date.now(); setTimeout(refreshBoard,0); }
  return true; }
"""),
    ("""const sayBusy=()=>!!(busy||speaking||ttsBusy||pendingSend||pendingStart||pendingAccess||pendingAnswer||queuedTell||$('in').value.trim()||Date.now()-pageT0<5000||(!welcomed&&Date.now()-pageT0<15000));
""",
     """// You are in the middle of saying something (an utterance is open, a sentence is being written out, the talk key is
// held), or the voice check has the microphone: nothing is said unasked until that is over.
const hearingYou=()=>{ try{ return !!((vad&&vad.utt)||sttPending>0||hold.on||hold.opening||tune.on||tune.open||tune.starting); }catch(e){ return false; } };
const sayBusy=()=>!!(busy||speaking||ttsBusy||pendingSend||pendingStart||pendingAccess||pendingAnswer||queuedTell||$('in').value.trim()||Date.now()-pageT0<5000||(!welcomed&&Date.now()-pageT0<15000)||hearingYou());
"""),
    ("""  const waits=tell.filter(p=>p.wait);
  if(waits.length){ const rest=tell.filter(p=>!p.wait), due=waits.filter(p=>p.wait!=='permission'||waitedS(p)>=PERM_SAY_S);
    if(due.length){
      if(sayBusy()){ nyRetry=setTimeout(checkNeedsYou,4000); return; }
      mark(due); localReply('',waitLine(due),true);
      if(rest.length||due.length<waits.length) nyRetry=setTimeout(checkNeedsYou,8000);
      return; }
    nyRetry=setTimeout(refreshBoard,3000);                         // still inside those first seconds: look again shortly
    if(!rest.length) return;
    tell.splice(0,tell.length,...rest); }
  if(tell.some(p=>!p.summarised && p.age_s<(p.pending?90:45))){ nyRetry=setTimeout(refreshBoard,6000); return; }   // its question is being put into a sentence: wait for that
  // one thing at a time: never over a reply, another question of his, or something you are typing
  if(busy||speaking||ttsBusy||pendingSend||pendingStart||pendingAccess||pendingAnswer||queuedTell||$('in').value.trim()||Date.now()-pageT0<5000||(!welcomed&&Date.now()-pageT0<15000)){ nyRetry=setTimeout(checkNeedsYou,4000); return; }
""",
     """  const waits=tell.filter(p=>p.wait);
  if(waits.length){ const rest=tell.filter(p=>!p.wait);
    // you are working through that project's prompts: it was said a moment ago, the row shows the rest
    const hush=waits.filter(p=>p.wait==='permission'&&p.wait_sure&&permQuiet(p)); if(hush.length) mark(hush);
    const live=waits.filter(p=>!hush.includes(p)), due=live.filter(p=>p.wait!=='permission'||p.wait_sure);
    if(due.length){
      if(sayBusy()){ nyRetry=setTimeout(checkNeedsYou,4000); return; }
      if(staleBoard('ny')){ nyRetry=setTimeout(checkNeedsYou,5000); return; }      // waited to speak: make sure it is still true
      mark(due); due.forEach(p=>{ if(p.wait==='permission') permSaid[p.id]=Date.now(); }); localReply('',waitLine(due),true);
      if(rest.length||due.length<live.length) nyRetry=setTimeout(checkNeedsYou,8000);
      return; }
    // not confirmed yet: his server says so when it is (events.seq), or drops the wait when it was answered
    if(!rest.length) return;
    tell.splice(0,tell.length,...rest); }
  if(tell.some(p=>!p.summarised && p.age_s<(p.pending?90:45))){ nyRetry=setTimeout(refreshBoard,6000); return; }   // its question is being put into a sentence: wait for that
  // one thing at a time: never over a reply, another question of his, something you are typing or saying, or the voice check
  if(sayBusy()){ nyRetry=setTimeout(checkNeedsYou,4000); return; }
"""),
    # ---------------------------------------------------------------- finished: only when he was not watching it
    ("""  if(tell.some(p=>age(p)<4)){ finRetry=setTimeout(refreshBoard,4000); return; }       // its last words may hold a question: let the board settle
  if(sayBusy()){ finRetry=setTimeout(checkFinished,4000); return; }
  markF(tell);
  localReply('',tell.length>1?`${NUM_WORD[tell.length]||tell.length} projects have finished.`:`${tell[0].name} has finished.`,true); }
""",
     """  if(tell.some(p=>age(p)<4)){ finRetry=setTimeout(refreshBoard,4000); return; }       // its last words may hold a question: let the board settle
  // You may be sitting at that window and have watched it end. It is said when the session's own idle notice has come
  // (a minute there with no word from you), for a run nobody sits at, or when this window is the one in front.
  let here=false; try{ here=document.hasFocus(); }catch(e){}
  const say=tell.filter(p=>p.finished.away||here);
  if(!say.length){ finRetry=setTimeout(checkFinished,15000); return; }
  if(sayBusy()){ finRetry=setTimeout(checkFinished,4000); return; }
  if(staleBoard('fin')){ finRetry=setTimeout(checkFinished,5000); return; }            // waited to speak: make sure it is still true
  markF(say);
  localReply('',say.length>1?`${NUM_WORD[say.length]||say.length} projects have finished.`:`${say[0].name} has finished.`,true);
  if(say.length<tell.length) finRetry=setTimeout(checkFinished,15000); }
"""),
    # ---------------------------------------------------------------- voice check
    ("""const LISTEN_KEYS=['micBar','leadIn','endWait','talkBar','stt','sttModel'];
const TUNE={settle:8, noSpeech:280, endShort:47, endLong:62, maxLine:620, roomBlocks:157, echoLead:16, echoCue:88, echoTail:20};
""",
     """const LISTEN_KEYS=['micBar','leadIn','endWait','talkBar','stt','sttModel'];
const TUNE_OWN=['micBar','leadIn','talkBar'];                     // set by the check and by nothing else
// askMs: left at AGAIN / SKIP this long, the check ends itself; maxMs: the whole check; deadMs: no sound from the microphone at all.
// While the check runs he hears nothing else (no "Luke", no talk key), so it must never be left holding the microphone.
const TUNE={settle:8, noSpeech:280, endShort:47, endLong:62, maxLine:620, roomBlocks:157, echoLead:16, echoCue:88, echoTail:20, askMs:60000, maxMs:480000, deadMs:20000};
"""),
    ("""  tuneShow('Two minutes','Read each line aloud as it appears. I listen to how you really sound and set my hearing from it.','small');
""",
     """  tuneShow('Two minutes','Read each line aloud as it appears. I listen to how you really sound and set my hearing from it. The lines are only sounds to me: you never have to word things this way.','small');
"""),
    ("""async function tuneStart(){ if(tune.on||tune.starting||!tune.open) return; tune.starting=true;
  try{ tuneRow([]); tuneShow('One moment','','small');
""",
     """async function tuneStart(){ if(tune.on||tune.starting||!tune.open) return; tune.starting=true; let made=null;
  try{ tuneRow([]); tuneShow('One moment','','small');
"""),
    ("""    const r=await tunePost('start'); if(!r||!r.ok||!r.run) throw new Error('start');
    if(!tune.open){ tunePost('delete',{run:r.run}).catch(()=>{}); return; }
    clearTimeout(holdCloseTimer); await openCapture();
    if(micCtx&&micCtx.state==='suspended') await micCtx.resume().catch(()=>{});
    if(!tune.open||!micCtx){ tunePost('delete',{run:r.run}).catch(()=>{}); holdClose(); return; }
    if(micEngine==='browser'&&recog){ try{recog.stop()}catch(_){} }
    Object.assign(tune,{run:r.run, lines:d.lines.filter(l=>l&&(l.kind!=='echo'||S.voiceOn)), i:0, meta:[], uploads:[], roomP:0, gen:(tune.gen||0)+1, on:true});
    clearInterval(tune.watch); tune.watch=setInterval(()=>{ if(tune.on&&(asleepPage||standby||!micCtx)) tuneClose(); },1000);
    tuneEl('tuneMeter').style.display=''; tuneStep();
  }catch(e){ const blocked=e&&(e.name==='NotAllowedError'||e.name==='SecurityError');
""",
     """    const r=await tunePost('start'); if(!r||!r.ok||!r.run) throw new Error('start');
    made=r.run;
    if(!tune.open){ tunePost('delete',{run:r.run}).catch(()=>{}); return; }
    clearTimeout(holdCloseTimer); await openCapture();
    if(micCtx&&micCtx.state==='suspended') await micCtx.resume().catch(()=>{});
    if(!tune.open||!micCtx){ tunePost('delete',{run:r.run}).catch(()=>{}); holdClose(); return; }
    if(micEngine==='browser'&&recog){ try{recog.stop()}catch(_){} }
    Object.assign(tune,{run:r.run, lines:d.lines.filter(l=>l&&(l.kind!=='echo'||S.voiceOn)), i:0, meta:[], uploads:[], roomP:0, gen:(tune.gen||0)+1, on:true, t0:Date.now(), fedAt:Date.now(), askAt:0});
    made=null;                                                    // the run now belongs to the check: tuneClose deletes it
    clearInterval(tune.watch); tune.watch=setInterval(()=>{ if(!tune.on) return;
      if(asleepPage||standby||!micCtx){ tuneClose(); return; }
      const t=Date.now(), left=tune.phase==='ask'&&tune.askAt&&t-tune.askAt>TUNE.askMs;
      if(left||t-tune.t0>TUNE.maxMs||t-tune.fedAt>TUNE.deadMs){ tuneClose(); notify(left?'The voice check ended: nobody was there. I’m listening again.':'The voice check ended by itself. I’m listening again.','info'); } },1000);
    tuneEl('tuneMeter').style.display=''; tuneStep();
  }catch(e){ const blocked=e&&(e.name==='NotAllowedError'||e.name==='SecurityError');
    if(made) tunePost('delete',{run:made}).catch(()=>{});          // nothing was recorded: no empty folder is left behind
"""),
    ("""  else tuneShow('Read this aloud',line.text);
  tuneRow([{text:'stop',link:true,id:'tuneStop',go:tuneClose}]); }
""",
     """  else tuneShow('Read this aloud',line.text);
  const prev=tune.i>0?tune.lines[tune.i-1]:null, redo=line.kind!=='room'&&line.kind!=='echo'&&prev&&prev.kind!=='room'&&prev.kind!=='echo'&&tune.meta.some(m=>m.i===tune.i-1);
  tuneRow((redo?[{text:'redo last line',link:true,id:'tuneRedo',go:tuneRedo},'sp']:[]).concat([{text:'stop',link:true,id:'tuneStop',go:tuneClose}])); }
// The line before went wrong (a cough, a stumble): read it again. Its recording is replaced, not kept twice.
function tuneRedo(){ if(!tune.on||tune.i<1||(tune.phase!=='wait'&&tune.phase!=='speak')) return;
  tune.i--; tune.meta=tune.meta.filter(m=>m.i!==tune.i); tuneStep(); }
"""),
    ("""function tuneAsk(){ tune.phase='ask'; tune.blocks=[]; tuneShow('I didn’t hear that',tune.lines[tune.i].text,'dim','warn');
""",
     """function tuneAsk(){ tune.phase='ask'; tune.askAt=Date.now(); tune.blocks=[]; tuneShow('I didn’t hear that',tune.lines[tune.i].text,'dim','warn');
"""),
    ("""    let sum=0; for(let i=0;i<b.length;i++) sum+=b[i]*b[i]; const rms=Math.sqrt(sum/b.length); tuneMeter(rms);
""",
     """    let sum=0; for(let i=0;i<b.length;i++) sum+=b[i]*b[i]; const rms=Math.sqrt(sum/b.length); tuneMeter(rms); tune.fedAt=Date.now();
"""),
    ("""// Only USE THESE changes anything, and only to values the page knows.
function tuneApply(){ const r=tune.rec; if(!r) return tuneClose(); const before=S.stt+S.sttModel;
  if(TUNE_OK.bars.includes(r.micBar)) S.micBar=r.micBar; if(TUNE_OK.leads.includes(r.leadIn)) S.leadIn=r.leadIn; if(TUNE_OK.ends.includes(r.endWait)) S.endWait=r.endWait;
  if(TUNE_OK.talks.includes(r.talkBar)) S.talkBar=r.talkBar; if(r.stt==='local'||r.stt==='local-accurate') S.stt=r.stt; if(TUNE_OK.models.includes(r.sttModel)) S.sttModel=r.sttModel;
  saveSettings(); tune.rec=null; applySettingsUI(); fillAdvanced(); if(before!==S.stt+S.sttModel && S.micOn){ micStop(); micStart(); }
  tuneClose(); notify('Listening is now set to your voice.','good'); }
function listenDefaults(){ const before=S.stt; LISTEN_KEYS.forEach(k=>{ S[k]=DEF[k]; }); saveSettings(); applySettingsUI(); fillAdvanced(); if(before!==S.stt && S.micOn){ micStop(); micStart(); }
  notify('Listening is back to the defaults.','good'); }
""",
     """// Only USE THESE changes anything, and only to values the page knows. What it replaces is kept (S.listenPrev: the six
// values before, and the six it set), so one step takes it back: UNDO on the confirmation, or the link in Settings.
function tuneApply(){ const r=tune.rec; if(!r) return tuneClose(); const before=S.stt+S.sttModel, was={}; LISTEN_KEYS.forEach(k=>{ was[k]=S[k]; });
  if(TUNE_OK.bars.includes(r.micBar)) S.micBar=r.micBar; if(TUNE_OK.leads.includes(r.leadIn)) S.leadIn=r.leadIn; if(TUNE_OK.ends.includes(r.endWait)) S.endWait=r.endWait;
  if(TUNE_OK.talks.includes(r.talkBar)) S.talkBar=r.talkBar; if(r.stt==='local'||r.stt==='local-accurate') S.stt=r.stt; if(TUNE_OK.models.includes(r.sttModel)) S.sttModel=r.sttModel;
  const set={}; LISTEN_KEYS.forEach(k=>{ set[k]=S[k]; }); S.listenPrev={was,set};
  saveSettings(); tune.rec=null; applySettingsUI(); fillAdvanced(); if(before!==S.stt+S.sttModel && S.micOn){ micStop(); micStart(); }
  tuneClose(); showToast('Listening is now set to your voice.','good',{text:'UNDO',go:tuneUndo}); }
// One step back: each value the check set, and that you have not changed since, goes back to what you had.
function tuneUndo(){ const p=S.listenPrev; if(!p||typeof p!=='object'||!p.was||!p.set){ delete S.listenPrev; saveSettings(); applySettingsUI(); return; }
  const before=S.stt+S.sttModel; LISTEN_KEYS.forEach(k=>{ if(k in p.was && S[k]===p.set[k]) S[k]=p.was[k]; }); delete S.listenPrev;
  saveSettings(); applySettingsUI(); fillAdvanced(); if(before!==S.stt+S.sttModel && S.micOn){ micStop(); micStart(); }
  notify('Listening is back to what you had.','good'); }
// The three values only the check sets go back to the defaults. Your own Pause and engine choices are not touched.
function listenDefaults(){ TUNE_OWN.forEach(k=>{ S[k]=DEF[k]; }); delete S.listenPrev; saveSettings(); applySettingsUI(); fillAdvanced();
  notify('The voice check’s settings are undone.','good'); }
"""),
    ("""tuneEl('tuneBtn').onclick=tuneOpen; tuneEl('tuneX').onclick=tuneClose; tuneEl('tuneDef').onclick=listenDefaults;
""",
     """tuneEl('tuneBtn').onclick=tuneOpen; tuneEl('tuneX').onclick=tuneClose; tuneEl('tuneDef').onclick=listenDefaults; tuneEl('tuneBack').onclick=tuneUndo;
// The window is closing or reloading in the middle of a check: what was recorded so far is not kept.
addEventListener('pagehide',()=>{ try{ if(tune.on&&tune.run&&navigator.sendBeacon) navigator.sendBeacon('/voice_check/delete',JSON.stringify({run:tune.run})); }catch(_){} });
"""),
    ("""$('tuneDef').style.display=LISTEN_KEYS.some(k=>S[k]!==DEF[k])?'':'none';""",
     """$('tuneBack').style.display=(S.listenPrev&&S.listenPrev.was&&S.listenPrev.set&&LISTEN_KEYS.some(k=>S[k]===S.listenPrev.set[k]&&S[k]!==S.listenPrev.was[k]))?'':'none';
  $('tuneDef').style.display=(TUNE_OWN.some(k=>S[k]!==DEF[k])&&$('tuneBack').style.display==='none')?'':'none';"""),
])
