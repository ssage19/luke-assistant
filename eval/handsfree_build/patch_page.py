"""Hands-free sessions: the page half. Writes to a copy first (argument 1), never straight to the live page."""
import sys
sys.path.insert(0, r"D:\LUKE\eval\handsfree_build")
from patchlib import Patch

target = sys.argv[1]
F = Patch(target, "pendingPick")
rep = F.rep

# 1. the page does not reload itself in the middle of opening a window or a "which one?"
rep("&& !pendingAccess && !pendingSend && !pendingStart && !pendingAnswer && !tune.on",
    "&& !pendingAccess && !pendingSend && !pendingStart && !pendingPick && !(opening&&!opening.done) && !pendingAnswer && !tune.on")

# 2-4. the board buttons: OPEN & LINK reopens the row's own conversation; NEW SESSION is a new one
rep("tell:'TELL…', open:'OPEN & LINK', resume:'RESUME'};", "tell:'TELL…', open:'OPEN & LINK', fresh:'NEW SESSION'};")
rep("open:'Open a new session there, linked to me, so I can pass it your messages', resume:'Reopen its latest conversation, linked to me'};",
    "open:'Reopen this conversation with everything it knows, linked to me. If its window is still open I link a copy of it', fresh:'Start a new, empty conversation there, linked to me'};")
rep("if(p.linked) a.push('tell'); else { a.push('open'); if(!p.running) a.push('resume'); }",
    "if(p.linked) a.push('tell'); else a.push('open','fresh');")
rep("""  else if(act==='open') startCommand('', p.folder||p.name, false);
  else if(act==='resume') startCommand('', p.folder||p.name, true);""",
    """  else if(act==='open') startCommand('', p.folder||p.name, true, false, {sid:p.sid||''});      // this row's conversation, by its id
  else if(act==='fresh') startCommand('', p.folder||p.name, false);""")

# 5. he raises nothing unasked while a message is on its way to a window that is opening
rep("const sayBusy=()=>!!(busy||speaking||ttsBusy||pendingSend||pendingStart||pendingAccess||pendingAnswer||queuedTell||",
    "const sayBusy=()=>!!(busy||speaking||ttsBusy||pendingSend||pendingStart||pendingPick||pendingAccess||pendingAnswer||queuedTell||(opening&&!opening.done&&opening.msg)||")

# 7. the tell / open block
block = open(r"D:\LUKE\eval\handsfree_build\page_block.js", encoding="utf-8").read().replace("\r\n", "\n").rstrip("\n")
F.between("let channels=[], pendingSend=null, tellHint=null;", "\n\n\n// ---------- asleep and awake ----------", block)

# 6. every "is a question of his open?" test knows about "which one?"
rep("pendingSend||pendingStart||pendingAccess", "pendingSend||pendingStart||pendingPick||pendingAccess", 3)

# 8. answers to his questions, by voice or typed
rep("""  const closeRows=()=>document.querySelectorAll('.askrow').forEach(r=>r.classList.add('done'));
  if(pendingSend){ const ps=pendingSend; pendingSend=null;
    if(CANCEL_RE.test(text)){ tidy(); closeRows(); localReply(text,'Understood. Nothing was sent.'); return true; }
    if(SEND_YES.test(text)){ tidy(); await deliver(ps,text); return true; }
    closeRows(); }
  if(pendingStart){ const ps=pendingStart; pendingStart=null;""",
    """  if(pendingSend){ const ps=pendingSend; pendingSend=null;
    if(CANCEL_RE.test(text)){ tidy(); closeRows(); if(ps.opening) ps.opening.msg=''; localReply(text,'Understood. Nothing was sent.'); return true; }
    if(SEND_YES.test(text)){ tidy(); await deliver(ps,text); return true; }
    if(ps.opening) ps.opening.msg=''; closeRows(); }
  if(pendingPick){ const pp=pendingPick; pendingPick=null;      // "which one?": say which, or say no
    if(CANCEL_RE.test(text)){ tidy(); closeRows(); localReply(text,'Understood. Nothing was sent.'); return true; }
    const i=pickIndex(text,pp.cands);
    if(i>=0){ tidy(); closeRows(); showUser(text); pp.choose(i); return true; }
    closeRows(); }
  if(pendingStart){ const ps=pendingStart; pendingStart=null;""")

# 9. actions
F.between("const DO_GATE={ start_session:", "// How long his answers are.", r"""// Opening a project is also asked for by asking him to tell or answer it, so those words pass too.
const DO_GATE={ start_session:/\b(start|open|launch|begin|spin|fire|create|bring|new|session|work on|pull up|load|tell|answer|reply|respond|send|message|pass)\b/i,
  resume_session:/\b(resume|continue|reopen|re-open|pick|back|session|carry on|open|bring|pull up|load|tell|answer|reply|respond|send|message|pass)\b/i,
  tell:/\S/, remember:/\b(remember|note|keep in mind|forget)\b/i, forget:/\b(forget|remove|delete|drop|scrap)\b/i, brief:/\S/,
  mode:/\b(fast|deep|claude|cloud|local|mode|model|quick|smart)\b/i, sleep:/\b(sleep|night|rest|stand|that'?s all|done|close|bye|goodbye|shut)\b/i,
  length:/\b(short|shorter|brief|briefer|concise|long|longer|detail|detailed|normal|wordy|length|less|more)\b/i };
// A short reply that says he is opening or sending something. If nothing of the kind was then done (no action line,
// or one your words did not ask for), he takes it back in one line: he never leaves a claim standing that is not true.
const SAYS_DOING=/^(?:(?:ok(?:ay)?|sure|right|on it|will do|got it|of course|certainly|yes)[\s,.!—-]+)*(re-?opening|opening|starting|resuming|launching|bringing|pulling|sending|passing|telling)\b/i;
async function runActions(acts, said, spoke, shown){
  acts=(acts||[]).slice(0,2);
  const claim=shown && String(shown).trim().split(/\s+/).length<=12 ? String(shown).trim().match(SAYS_DOING) : null;
  if(!acts.length && !claim) return;
  for(let i=0;i<50 && (speaking||ttsBusy);i++) await new Promise(r=>setTimeout(r,200));   // let him finish the few words he said with it
  const telling=acts.some(a=>a.verb==='tell'&&a.args[0]&&a.args[1]); let did=false, blocked='';
  for(const a of acts){ const g=DO_GATE[a.verb], x=a.args, opens=a.verb==='start_session'||a.verb==='resume_session';
    if(opens && telling) continue;                               // the tell opens what it needs, once, and takes the message with it
    if(!g || !g.test(said||'')){ if(opens&&x[0]) blocked=x[0]; continue; }
    if(opens && x[0]){ did=true; await startCommand('', x[0], !(a.verb==='start_session'&&NEW_RE.test(said||'')), spoke); }
    else if(a.verb==='tell' && x[0] && x[1]){ did=true; if(!(await tellCommand('', x[0], x.slice(1).join(' | '), false, null, said||''))) localReply('',`I couldn’t find a project called ${x[0]} to pass that to.`); }
    else if(a.verb==='remember' && x[0]){ const d=await postNote({text:x[0]}); showToast(d?'Noted.':'I couldn’t save that note.', d?'good':'crit'); }
    else if(a.verb==='forget' && x[0]){ const d=await postNote({forget_match:x[0]}); showToast(d&&d.removed?'Forgotten: '+d.removed:'I had no note like that.', d&&d.removed?'good':'warn'); }
    else if(a.verb==='brief') briefing(false);
    else if(a.verb==='mode' && x[0] && /^(fast|deep|claude)$/i.test(x[0])) setMode(x[0].toLowerCase());
    else if(a.verb==='sleep') goToSleep('', spoke);
    else if(a.verb==='length' && /^(brief|normal|detailed)$/i.test(x[0]||'')){ S.length=x[0].toLowerCase(); saveSettings(); applySettingsUI(); showToast('Reply length: '+S.length+'.','good'); } }
  if(claim && !did && !pendingSend && !pendingStart && !pendingPick && !(opening&&!opening.done)){
    await whenQuiet(8000);
    localReply('', /^(?:send|pass|tell)/i.test(claim[1]) ? 'I spoke too soon: nothing was sent.' : blocked ? `I spoke too soon: ${blocked} isn’t open.` : 'I spoke too soon: nothing has been opened.'); } }
""")

# 10. send(): how the words reached him; actions (and the check on what he claimed) after every turn you worded
rep("""  voiceTurn=viaVoice?{text, raw:(heardInfo(text)||{}).raw||''}:null;   // lets the line be corrected if he misheard it
""", """  voiceTurn=viaVoice?{text, raw:(heardInfo(text)||{}).raw||''}:null;   // lets the line be corrected if he misheard it
  { const L=viaVoice?heardInfo(text):null;                      // joined halves, or anything he cannot match to what was heard, count as mended
    turnInfo={voice:!!viaVoice, fixed:!!viaVoice&&(!L||!!((L.fixed&&L.fixed.length)||L.raw||L.repaired)), barge:!!(viaVoice&&overHim), named:!viaVoice||heardNamed||Date.now()-keyTurnAt<4000, t:Date.now()}; }
""")
rep("  if(acts.length && !(opts&&opts.auto)) runActions(acts, text, !!acc);      // only on a turn you worded yourself",
    "  if(!(opts&&opts.auto)) runActions(acts, text, !!acc, r.stopped||r.failed?'':acc);      // only on a turn you worded yourself")

# 11. where a voice turn comes from
rep("      handleHeard(text,true,order); return; }              // it was you: he yields, and your words are the new prompt",
    "      overHim=!!audible; try{ handleHeard(text,true,order); } finally{ overHim=false; } return; }   // it was you: he yields, and your words are the new prompt")
rep("      handleHeard(text, wasOpen, !half && carried && afterName(text,true)!==null, carried); }",
    "      if(talk) keyTurnAt=Date.now();\n      handleHeard(text, wasOpen, !half && carried && afterName(text,true)!==null, carried); }")
rep("  if(rest){ showHeard(rest); send(rest, undefined, true); }",
    "  heardNamed=named!==null||(!!more&&heardNamed);\n  if(rest){ showHeard(rest); send(rest, undefined, true); }")
rep("    if(ttsHeld||speaking||ttsBusy||busy) stop();                  // you did say something: now he yields\n    handleHeard(text,true); }",
    "    if(ttsHeld||speaking||ttsBusy||busy) stop();                  // you did say something: now he yields\n    keyTurnAt=Date.now(); handleHeard(text,true); }")

# 12. the recogniser says when it mended its own text
rep("fixed:Array.isArray(d.fixed)?d.fixed.filter(f=>f&&typeof f.heard==='string'):[], t:Date.now()};",
    "fixed:Array.isArray(d.fixed)?d.fixed.filter(f=>f&&typeof f.heard==='string'):[], repaired:!!d.repaired, t:Date.now()};")

# 13. a choice said over his voice without his name is held, like a yes
rep("(pendingAccess&&says(YES_RE,body)));\n      const guarded=",
    "(pendingAccess&&says(YES_RE,body))||(pendingPick&&pickIndex(body,pendingPick.cands)>=0));\n      const guarded=")

# 14. the setting
rep("""  <div class="sw"><span>Tell me when a project needs me</span><div class="toggle on" id="t-watch"></div></div>
""", """  <div class="sw"><span>Tell me when a project needs me</span><div class="toggle on" id="t-watch"></div></div>
  <div class="sw"><span>Ask before sending to a session</span><div class="toggle on" id="t-asksend" title="On: he shows you the words and waits for your yes. Off: what you dictate with his name goes at once and he says back what he sent. He still asks when he had to mend what he heard, when it is not clear which session you mean, or when you spoke over him."></div></div>
""")
rep("length:'brief', holdKey:'ControlRight',", "length:'brief', askSend:true, holdKey:'ControlRight',")
rep("$('t-watch').classList.toggle('on',S.watch);", "$('t-watch').classList.toggle('on',S.watch); $('t-asksend').classList.toggle('on',S.askSend!==false);")
rep("$('t-watch').onclick=()=>{S.watch=!S.watch;saveSettings();applySettingsUI()};",
    "$('t-watch').onclick=()=>{S.watch=!S.watch;saveSettings();applySettingsUI()};\n$('t-asksend').onclick=()=>{ S.askSend=(S.askSend===false); saveSettings(); applySettingsUI(); showToast(S.askSend?'I’ll ask before I send anything to a session.':'I’ll send what you dictate, and say back what I sent.','good'); };")

F.save()
