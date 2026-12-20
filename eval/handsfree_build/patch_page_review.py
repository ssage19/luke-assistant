"""Review fixes to hands-free sessions: the page half. Applied by build_page.sh after patch_page.py, to the copy."""
import sys
sys.path.insert(0, r"D:\LUKE\eval\handsfree_build")
from patchlib import Patch

target = sys.argv[1]
F = Patch(target, "pendingAskOff")
rep = F.rep

# 1. the tell / open block, whole
block = open(r"D:\LUKE\eval\handsfree_build\page_block2.js", encoding="utf-8").read().replace("\r\n", "\n").rstrip("\n")
F.between("let channels=[], pendingSend=null, tellHint=null;", "\n\n\n// ---------- asleep and awake ----------", block)

# 2. how the words reached him belongs to the turn: send() keeps its own copy for the actions after the reply,
#    and "the talk key was held" is tied to the utterance itself, not to a few seconds around it
rep("named:!viaVoice||heardNamed||Date.now()-keyTurnAt<4000, t:Date.now()}; }",
    "named:!viaVoice||heardNamed||keyTurn, t:Date.now()}; }\n  const myInfo=turnInfo;")
rep("runActions(acts, text, !!acc, r.stopped||r.failed?'':acc);", "runActions(acts, text, !!acc, r.stopped||r.failed?'':acc, myInfo);")
rep("      if(talk) keyTurnAt=Date.now();\n      handleHeard(text, wasOpen, !half && carried && afterName(text,true)!==null, carried); }",
    "      keyTurn=!!talk; try{ handleHeard(text, wasOpen, !half && carried && afterName(text,true)!==null, carried); } finally{ keyTurn=false; } }")
rep("    keyTurnAt=Date.now(); handleHeard(text,true); }", "    keyTurn=true; try{ handleHeard(text,true); } finally{ keyTurn=false; } }")

# 3. an answer goes to the conversation that asked: the row's own id travels with it
rep("pendingAnswer={id:p.id, name:p.name, folder:p.folder||'', running:!!p.running,",
    "pendingAnswer={id:p.id, sid:p.sid||p.id||'', name:p.name, folder:p.folder||'', running:!!p.running,")
rep("if(!(await tellCommand(text, pa.name, words, true, pa.folder?{folder:pa.folder, running:pa.running}:null))) localReply",
    "if(!(await tellCommand(text, pa.name, words, true, pa.folder?{folder:pa.folder, running:pa.running, sid:pa.sid||pa.id||''}:null))) localReply")

# 4. his questions, by voice or typed
rep("""  if(pendingSend){ const ps=pendingSend; pendingSend=null;
    if(CANCEL_RE.test(text)){ tidy(); closeRows(); if(ps.opening) ps.opening.msg=''; localReply(text,'Understood. Nothing was sent.'); return true; }
    if(SEND_YES.test(text)){ tidy(); await deliver(ps,text); return true; }
    if(ps.opening) ps.opening.msg=''; closeRows(); }""",
    """  if(pendingAskOff){ const po=pendingAskOff; pendingAskOff=null;      // his offer to stop asking "Send it?"
    if(Date.now()<po.until){
      if(CANCEL_RE.test(text)){ tidy(); localReply(text,'Understood. I’ll keep asking.'); return true; }
      if(says(YES_RE,text)){ tidy(); setAskSend(false,text); return true; } } }
  if(pendingSend){ const ps=pendingSend; pendingSend=null;
    if(CANCEL_RE.test(text)){ tidy(); closeRows(); if(ps.opening){ ps.opening.msg=''; saveOpening(); } localReply(text,'Understood. Nothing was sent.'); return true; }
    if(SEND_YES.test(text)){ tidy(); await deliver(ps,text); return true; }
    // You said something else: the message is let go, and that is on record (and on screen) so it is never taken for sent.
    if(ps.opening){ ps.opening.msg=''; saveOpening(); } closeRows();
    logFact(`The message “${quote(ps.text)}” for ${ps.name} was NOT sent: the user said something else instead of yes, and it was dropped.`);
    showToast(`Left unsent: the message for ${ps.name}.`,'warn'); }""")
rep("""    if(CANCEL_RE.test(text)){ tidy(); closeRows(); queuedTell=null; localReply(text,'Understood. Nothing was started.'); return true; }""",
    """    if(CANCEL_RE.test(text)){ tidy(); closeRows(); queuedTell=null; localReply(text,ps.nothing||'Understood. Nothing was started.'); return true; }""")
rep("""  if(pendingAnswer){ const pa=pendingAnswer;      // a project is asking""",
    """  // "No, wait, cancel" after your yes, or with the question switched off: a message that is waiting for its window
  // to link is called back, and he says what is true. A bare "no" counts only just after he spoke of it.
  if(CANCEL_RE.test(text) && !pendingAnswer){ const st=opening&&!opening.done?opening:null, waits=!!(st&&((st.msg&&st.confirmed)||st.more.length)), firm=CANCEL_FIRM.test(text);
    if((waits||queuedTell) && (firm || (st&&Date.now()-(st.saidAt||0)<20000))){ tidy(); const nm=st?st.name:queuedTell.name;
      logFact(`The message for ${nm} was NOT sent: the user called it back before it went.`);
      if(st){ st.msg=''; st.more=[]; st.confirmed=false; saveOpening(); } queuedTell=null;
      localReply(text, st?`Understood. Nothing was sent. ${nm}’s window is still opening.`:'Understood. I’ve let that message go. Nothing was sent.'); return true; }
    if(st && !waits && firm && Date.now()-st.t<20000){ tidy(); localReply(text,`${st.name}’s window is already opening, and I can’t call it back. Nothing was sent to it.`); return true; }
    if(lastSent && Date.now()-lastSent.t<10000){ tidy(); const nm=lastSent.name; lastSent=null; localReply(text,`It has already gone to ${nm}.`); return true; } }
  if(pendingAnswer){ const pa=pendingAnswer;      // a project is asking""")
rep("""  if(TELL_RE.test(text) && await tellCommand(text)){ tidy(); return true; }
  if((START_RE.test(text)||RESUME_RE.test(text)) && await startCommand(text)){ tidy(); return true; }""",
    """  // "Ask before sending to a session", switched by voice. Off only on a turn he heard cleanly; otherwise he asks.
  if(ASK_ON_RE.test(text)){ tidy(); setAskSend(true,text); return true; }
  if(ASK_OFF_RE.test(text)){ tidy(); if(cleanTurn(turnInfo)) setAskSend(false,text); else { localReply(text,'Stop asking before I send to a session?'); pendingAskOff={until:Date.now()+60000}; } return true; }
  if(TELL_RE.test(text) && await tellCommand(text)){ tidy(); return true; }
  if((START_RE.test(text)||RESUME_RE.test(text)) && await startCommand(text)){ tidy(); return true; }""")
rep("const CANCEL_RE=", """const CANCEL_FIRM=/\\b(?:cancel|don[’']?t|do not|never ?mind|scrap|forget (?:it|that)|leave it|wait|hold on|hang on|stop)\\b/i;
const ASK_OFF_RE=/^(?:please\\s+)?(?:you\\s+)?(?:(?:don[’']?t|do not|no need to|stop)\\s+(?:need to\\s+|have to\\s+)?ask(?:ing)?(?:\\s+me)?\\b(?=.*\\b(?:send|sending|sent|pass|passing|sessions?|messages?)\\b)|(?:just\\s+)?send\\s+(?:them|things|messages|everything|my messages)\\s+(?:straight(?:\\s+away)?|right\\s+away|directly|without\\s+asking)|send\\s+(?:\\w+\\s+)?without\\s+(?:asking|(?:my\\s+)?confirm\\w*))[^?]{0,70}$/i;
const ASK_ON_RE=/^(?:please\\s+)?(?:always\\s+)?(?:ask|check with|confirm with)(?:\\s+me)?\\s+(?:before|first)\\b(?=.*\\b(?:send|sending|sent|pass|passing|sessions?|messages?)\\b)[^?]{0,80}$/i;
const CANCEL_RE=""")

# 5. actions: a project the model names and you did not is never opened without a question; a new session asked
#    for together with a message gets the message; the "I spoke too soon" check reads more than "-ing" openings
F.between("// A short reply that says he is opening or sending something.", "// How long his answers are.", r"""// A short reply that says he is opening or sending something. If nothing of the kind was then done (no action line,
// or one your words did not ask for), he takes it back in one line: he never leaves a claim standing that is not true.
// Caught: a sentence that opens with "Opening / Sending …", and "I'll / I'm / I've / let me" followed by an open or
// send word and then a session, a window, "that / it" (for sending) or the name of a project he knows.
const SAYS_DOING=/^(?:(?:ok(?:ay)?|sure|right|on it|will do|got it|of course|certainly|yes|understood|alright)[\s,.!—-]+)*(re-?opening|opening|starting|resuming|launching|bringing|pulling|sending|passing|telling)\b/i;
const SAYS_WILL=/\b(?:i(?:’|')?ll|i(?:’|')?m|i am|i will|i(?:’|')?ve|i have|let me)\s+(?:just\s+|now\s+|go ahead and\s+)?(re-?open(?:ing|ed)?|open(?:ing|ed)?|start(?:ing|ed)?|resum(?:e|ing|ed)|launch(?:ing|ed)?|sen[dt](?:ing)?|pass(?:ing|ed)?|tell(?:ing)?|told|let(?:ting)?)\s+/i;
const SENT_WORD=/^(?:sen|pass|tel|tol|let)/i;
const OPEN_WORDS=/\b(start|open|launch|begin|spin|fire|create|bring|new|session|work on|pull up|load|resume|continue|reopen|re-open|pick|back|carry on)\b/i;
function claimOf(shown){ const s=String(shown||'').trim(), n=s?s.split(/\s+/).length:0; if(!n || n>40) return null;
  const names=knownNames();
  for(const part of s.split(/(?<=[.!?…])\s+/)){
    const a=part.match(SAYS_DOING), b=a?null:part.match(SAYS_WILL); if(!a && !b) continue;
    const verb=(a||b)[1], after=part.slice(a?a[0].length:b.index+b[0].length).trim(), rest=after.replace(/^(?:up\s+)?(?:a\s+|an\s+|the\s+|that\s+|this\s+)?(?:new\s+|fresh\s+|linked\s+)?/i,'');
    if((a && n<=12) || /^(?:session|window|conversation|copy)\b/i.test(rest) || (SENT_WORD.test(verb) && /^(?:that|it|this|them|your|the message|word)\b/i.test(after)) || splitTargets(rest,names).length || splitTargets(after,names).length) return verb; }
  return null; }
async function runActions(acts, said, spoke, shown, info){
  acts=(acts||[]).slice(0,2);
  const claim=shown ? claimOf(shown) : null;
  if(!acts.length && !claim) return;
  for(let i=0;i<50 && (speaking||ttsBusy);i++) await new Promise(r=>setTimeout(r,200));   // let him finish the few words he said with it
  const telling=acts.some(a=>a.verb==='tell'&&a.args[0]&&a.args[1]); let did=false, blocked='';
  const wantsNew=NEW_RE.test(said||'') && acts.some(a=>a.verb==='start_session'&&a.args[0]);      // "a fresh one in X, and have it …"
  for(const a of acts){ const g=DO_GATE[a.verb], x=a.args, opens=a.verb==='start_session'||a.verb==='resume_session';
    if(opens && telling) continue;                               // the tell opens what it needs, once, and takes the message with it
    if(!g || !g.test(said||'')){ if(opens&&x[0]) blocked=x[0]; continue; }
    // The project is the model's word for it. Unless you named it yourself this turn, no window is opened without a
    // question (text a session wrote is in front of the model, and must never be able to open a project by itself).
    const namedIt=mentions(said||'',x[0]||'');
    if(opens && x[0]){ did=true; await startCommand('', x[0], !(a.verb==='start_session'&&NEW_RE.test(said||'')), spoke, null, {confirm:!namedIt, askAfter:!OPEN_WORDS.test(said||'')}); }
    else if(a.verb==='tell' && x[0] && x[1]){ did=true; if(!(await tellCommand('', x[0], x.slice(1).join(' | '), false, null, said||'', info, {confirm:!namedIt, fresh:wantsNew}))) localReply('',`I couldn’t find a project called ${x[0]} to pass that to.`); }
    else if(a.verb==='remember' && x[0]){ const d=await postNote({text:x[0]}); showToast(d?'Noted.':'I couldn’t save that note.', d?'good':'crit'); }
    else if(a.verb==='forget' && x[0]){ const d=await postNote({forget_match:x[0]}); showToast(d&&d.removed?'Forgotten: '+d.removed:'I had no note like that.', d&&d.removed?'good':'warn'); }
    else if(a.verb==='brief') briefing(false);
    else if(a.verb==='mode' && x[0] && /^(fast|deep|claude)$/i.test(x[0])) setMode(x[0].toLowerCase());
    else if(a.verb==='sleep') goToSleep('', spoke);
    else if(a.verb==='length' && /^(brief|normal|detailed)$/i.test(x[0]||'')){ S.length=x[0].toLowerCase(); saveSettings(); applySettingsUI(); showToast('Reply length: '+S.length+'.','good'); } }
  if(claim && !did && !pendingSend && !pendingStart && !pendingPick && !(opening&&!opening.done)){
    await whenQuiet(8000);
    localReply('', SENT_WORD.test(claim) ? 'I spoke too soon: nothing was sent.' : blocked ? `I spoke too soon: ${blocked} isn’t open.` : 'I spoke too soon: nothing has been opened.'); } }
""")

# 6. what rides beside every question: a tell is all it takes, and what he has opened and sent is on record
rep("""'. A project that is not linked needs a session started or resumed there first; do that with the action, do not explain it.\\n';""",
    """'. A tell to a project that is not linked opens its conversation by itself and then hands the message over: write only the tell, and never open or reopen a project yourself in order to tell it something.\\n';
  c+=factsText();""")

# 7. the board says when a conversation is open in a window he cannot reach
rep("""const lk=el.querySelector('.plink'); if(lk.hidden!==!p.linked) lk.hidden=!p.linked;""",
    """const lk=el.querySelector('.plink'), un=!p.linked&&!!p.open, lt=un?'NOT LINKED':'LINKED'; if(lk.hidden!==!(p.linked||un)) lk.hidden=!(p.linked||un);
  if(lk.textContent!==lt){ lk.textContent=lt; lk.classList.toggle('off',un); lk.title=un?'Open in a window I can’t reach. I can only pass it a message through a linked copy':'Linked: I can pass it a message'; }""")
rep(""".plink[hidden]{display:none}""", """.plink[hidden]{display:none}
.plink.off{color:var(--warn); opacity:.75}""")

F.save()
