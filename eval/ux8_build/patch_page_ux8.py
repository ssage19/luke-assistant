"""ux8 (2026-12-14): the eight audit items and the Enter at the channel warning, in the page.
Applied after the hands-free chain (build_page.sh in this folder). Inserts page_block_ux8.js before boot().
"""
import sys
from pathlib import Path
sys.path.insert(0, r"D:\LUKE\eval\ux8_build")
from patchlib import Patch

F = Patch(sys.argv[1], "ux8 (2026-12-14)")
rep = F.rep
BLOCK = Path(r"D:\LUKE\eval\ux8_build\page_block_ux8.js").read_text(encoding="utf-8").replace("\r\n", "\n")

# ---------------- markup (no restyle: existing classes; new ids/classes are listed in the report)
rep('''<div class="hint"><b>Enter</b> send · <b>Shift+Enter</b> newline · <b>Esc</b> stop · <b>/</b> focus · <span id="holdHint"></span><b>MIC</b> hands-free: say “Luke, …” · click a project for its actions</div>''',
    '''<div class="hint" id="statusLine" aria-live="polite"></div>''')
rep('''placeholder="Say “Luke…”, or write to him here"''', '''placeholder="Write to him here"''')
rep('''<span id="statetext">CONNECTING</span></div>''', '''<span id="statetext">CONNECTING</span><span class="focustag" id="focusTag" hidden></span></div>''')
rep('''  <div class="set"><label>Pause before he answers</label>''',
    '''  <div class="set" id="keysSet"><label>Keys</label><div class="rangeends"><span><b>Enter</b> send · <b>Shift+Enter</b> new line · <b>Esc</b> stop · <b>/</b> write to him · <span id="holdHint"></span>click a project for its actions</span></div></div>
  <div class="set"><label>Pause before he answers</label>''')
rep('''<span>Hands-free mic (just say “Luke”)</span>''', '''<span>Hands-free mic</span>''')
rep('''Wake by voice when my window is closed — say “Luke, wake up”''', '''Wake by voice when my window is closed''', 2)
rep('''What Luke remembers — say “Luke, remember that…”''', '''What Luke remembers''')
rep('''<div class="sleephint" id="sleepHint">Say “Luke, wake up”</div>''', '''<div class="sleephint" id="sleepHint">He wakes by voice, or with the button below.</div>''')
rep('''$('sleepHint').textContent=byVoice?'Say “Luke, wake up”':'Press Ctrl + Alt + L, or click below';''',
    '''$('sleepHint').textContent=byVoice?'He wakes by voice, or with the button below.':'Press Ctrl + Alt + L, or click below';''')
rep('''title="Hands-free: just say 'Luke'"''', '''title="Hands-free listening"''')
rep('''</style>''', '''  /* ux8: the live status line, the project in focus, the compact board rows. Existing variables only. */
  .hint#statusLine{letter-spacing:.16em; text-transform:uppercase; color:var(--steel); min-height:14px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis}
  .hint#statusLine.live{color:var(--mic)} .hint#statusLine.wait{color:var(--warn)}
  .dot.wait{background:var(--warn); box-shadow:0 0 10px var(--warn)}
  .focustag{color:var(--glow); margin-left:2px} .focustag[hidden]{display:none}
  .prow.focus{box-shadow:inset 2px 0 0 var(--glow); padding-left:9px}
  .prow.compact{display:flex; align-items:baseline; gap:10px; padding:6px 0}
  .prow.compact.focus{padding-left:9px}
  .prow.compact .pmeta{display:contents}
  .prow.compact .ptag{order:1; flex:none; min-width:74px}
  .prow.compact .pname{order:2; flex:1 1 auto; min-width:0; margin-top:0; font-size:14px}
  .prow.compact .pright{order:3; flex:none}
  .prow.compact .ppurp,.prow.compact .pstand,.prow.compact .pq,.prow.compact .pwant,.prow.compact .pacts,.prow.compact .plive{display:none}
  @media (max-width:980px){ .desk{max-height:40vh} .prow:not(.open) .ppurp{display:none} }
</style>''')

# ---------------- the strip plate says when he is waiting for your yes, or taking something down
rep('''function plate(t,c){ $('statetext').textContent=t;''',
    '''function plate(t,c){ plateWant=[t,c]; try{ const o=t==='ONLINE'?plateOver():null; if(o){ t=o[0]; c=o[1]; } }catch(_){}      // ux8
  $('statetext').textContent=t;''')
F.s = F.s.replace('''pendingAnswer||queuedTell||(opening&&!opening.done&&opening.msg)''', '''pendingAnswer||pendingDo||compose||pendingFor||queuedTell||(opening&&!opening.done&&opening.msg)''', 1)

# ---------------- board: compact rows, the row in focus, answers announced
rep('''  const cls='prow '+p.state+(perm?' perm':'')+(q?' hasq':'')+(p.id===boardOpen?' open':''); if(el.className!==cls) el.className=cls;
  el._p=p;''', '''  const small=compactRow(p), cls='prow '+p.state+(perm?' perm':'')+(q?' hasq':'')+(p.id===boardOpen?' open':'')+(small?' compact':'')+(isFocusRow(p)?' focus':''); if(el.className!==cls) el.className=cls;
  el._p=p; { const tt=small?String(p.standing||p.purpose||''):''; if(el.title!==tt) el.title=tt; }''')
rep('''  const ids=new Set(list.map(p=>p.id));''', '''  boardDense=list.length>=5;                                       // ux8: five or more, and the quiet ones take one line each
  const ids=new Set(list.map(p=>p.id));''')
rep('''renderBoard(); checkNeedsYou(); checkFinished(); }catch(e){''', '''renderBoard(); checkNeedsYou(); checkReplied(); checkFinished(); }catch(e){''')

# ---------------- what the model is told: the project in focus, the bell
rep('''  c+=factsText();
''', '''  c+=factsText();
  c+=alertsCtx(); if(liveFocus()) c+=`The project in focus: ${focusP.name}. The user has been talking about it, so “it” or “the session” usually means it; name it when you act on it.\\n`;
''')
# ---------------- "what did it say?"
rep('''async function gatherContext(text, opts){ const out={extra:'', file:'', fileName:'', ask:null, look:null, lookName:''}, sess=await sessionMention(text), parts=[sess];''',
    '''async function gatherContext(text, opts){ const out={extra:'', file:'', fileName:'', ask:null, look:null, lookName:''}, sess=await sessionMention(text), parts=[sess];
  if(WHAT_SAID_RE.test(text)){ const n=namedProject(text), t=n?(n.many?null:n):refTarget(); if(t){ const rb=await replyBlock(t); if(rb) parts.push(rb); } }      // ux8''')

# ---------------- sending: the reply is watched, the project is in focus, a long message is spoken short
rep('''  if(ok){ logFact(`${d.name} took your message “${quote(ps.text)}” (its session acknowledged receiving it).`); if(straight) lastSent={name:d.name, t:Date.now()}; watchPickup(d.name); boardSoon(4000); }''',
    '''  if(ok){ logFact(`${d.name} took your message “${quote(ps.text)}” (its session acknowledged receiving it).`); if(straight) lastSent={name:d.name, t:Date.now()}; watchPickup(d.name); boardSoon(4000);
    const ch0=channels.find(c=>c.id===ps.id), fd=(ch0&&ch0.cwd)||folderOfName(d.name); watchReply(d.name, fd); setFocus(d.name, fd); }''')
rep('''  if(busy||speaking||ttsBusy||standby) notify(msg,'warn','pickup:'+name); else localReply('',msg,true); }''',
    '''  if(standby) notify(msg,'warn','pickup:'+name); else { await whenQuiet(30000); localReply('',msg,true); } }      // said aloud once you are both quiet, never left in the bell''')
rep('''  const bodyEl=localReply(userText,`${lead||''}To ${chanLabel(ch)}: “${msg}” Send it?`,unasked);
  pendingSend={id:ch.id, name:ch.name, text:msg}; sendRow(bodyEl); }''',
    '''  const bodyEl=localReply(userText,`${lead||''}To ${chanLabel(ch)}: “${msg}” Send it?`,unasked,sendSpoken(lead,chanLabel(ch),msg));
  pendingSend={id:ch.id, name:ch.name, text:msg, at:Date.now()}; sendRow(bodyEl); }''')
rep('''  if(st.msg && o.ask){ const b=localReply(o.userText||'',`${line} To ${d.name}: “${st.msg}” Send it?`); pendingSend={opening:st, name:d.name, text:st.msg}; sendRow(b); }''',
    '''  if(st.msg && o.ask){ const b=localReply(o.userText||'',`${line} To ${d.name}: “${st.msg}” Send it?`,false,sendSpoken(line+' ',d.name,st.msg)); pendingSend={opening:st, name:d.name, text:st.msg, at:Date.now()}; sendRow(b); }''')
rep('''function localReply(userText, reply, unasked){''', '''function localReply(userText, reply, unasked, spokenAs){''')
rep('''  replied=!unasked; if(S.voiceOn) speak(reply); else ttsDone(); return bodyEl; }''',
    '''  replied=!unasked; if(S.voiceOn) speak(spokenAs||reply); else ttsDone(); return bodyEl; }''')
rep('''    if(!hit.text){ localReply(text,`What would you like me to tell ${ch.name}?`); return true; }''',
    '''    if(!hit.text){ startCompose(ch.name, ch.cwd||'', text, `What would you like me to tell ${ch.name}?`); return true; }      // ux8: what follows is taken down''')
rep('''  if(hit.text) return await tellUnlinked(text, hit.name, hit.name, cap(hit.text), asIs, null, straight, opt);
  return false; }''', '''  if(hit.text) return await tellUnlinked(text, hit.name, hit.name, cap(hit.text), asIs, null, straight, opt);
  if(!asIs && !opt.fresh){ startCompose(hit.name, folderOfName(hit.name), text, `What would you like me to tell ${hit.name}?`); return true; }
  return false; }''')
rep('''  if(opt.confirm){ const bodyEl=localReply(text,fresh?`Open a new session in ${d.name}?`:`Open ${d.name}?`);''',
    '''  if(opt.confirm){ const bodyEl=localReply(text,(opt.lead||'')+(fresh?`Open a new session in ${d.name}?`:`Open ${d.name}?`));''')
rep('''  const head=o.needsContext?`The ${d.name} session that asked is open in a window I can’t reach, so it needs your answer there.`:working?`${d.name} is busy in a window I can’t reach.`:`${d.name} is open in a window I can’t reach.`;''',
    '''  const head=o.needsContext?`The ${d.name} session that asked is open in a window I can’t reach, so it needs your answer there.`:`${d.name} is open in a window I can’t reach.`;      // ux8: "busy" was said of an idle window''')

# ---------------- localCommand: taking things down, a correction during "Send it?", the new spoken commands
rep('''async function localCommand(text){ const tidy=()=>{ const ta=$('in'); ta.value=''; autoGrow(); $('heard').textContent=''; closeAlerts(); }; let m;
  if(SLEEP_RE.test(text)){ tidy(); goToSleep(text); return true; }''',
    '''async function localCommand(text){ const tidy=()=>{ const ta=$('in'); ta.value=''; autoGrow(); $('heard').textContent=''; closeAlerts(); }; let m;
  if(compose){ tidy(); await composeTake(text); return true; }      // ux8: he is taking something down
  if(pendingFor){ const pf=pendingFor; pendingFor=null;          // "Who is that for?"
    if(CANCEL_RE.test(text)){ tidy(); localReply(text,'Understood. Nothing was sent.'); return true; }
    const n=namedProject(text); if(n && !n.many){ tidy(); if(await tellCommand(text, n.name, capFirst(pf.text), false, null, '', {voice:true, fixed:true, barge:false, named:true, t:Date.now()})) return true; }
    showToast('Left unsent: “'+quote(pf.text)+'”','warn'); }
  if(SLEEP_RE.test(text)){ tidy(); goToSleep(text); return true; }''')
rep('''  if(pendingSend){ const ps=pendingSend; pendingSend=null;
    if(CANCEL_RE.test(text)){''', '''  if(pendingSend){ const ps=pendingSend; pendingSend=null;
    // ux8: "read that back", "no, say … instead", "also …" keep the message; only a plain no lets it go.
    if(READBACK_RE.test(text) && !SEND_YES.test(text)){ tidy(); reoffer(text, ps, '', true); return true; }
    const am=amendOf(text); if(am){ tidy(); ps.text=am; if(ps.opening){ ps.opening.msg=am; saveOpening(); } reoffer(text, ps, 'Changed. '); return true; }
    const ad=!CANCEL_RE.test(text) && !SEND_YES.test(text) && text.match(ADD_RE);
    if(ad && ad[1].split(/\\s+/).length>=2){ tidy(); ps.text=ps.text.replace(/[\\s.]+$/,'')+'. '+capFirst(ad[1].trim()); if(ps.opening){ ps.opening.msg=ps.text; saveOpening(); } reoffer(text, ps, 'Added. '); return true; }
    if(CANCEL_RE.test(text)){''')
rep('''    // You said something else: the message is let go, and that is on record (and on screen) so it is never taken for sent.
    if(ps.opening){ ps.opening.msg=''; saveOpening(); } closeRows();
    logFact(`The message “${quote(ps.text)}” for ${ps.name} was NOT sent: the user said something else instead of yes, and it was dropped.`);
    showToast(`Left unsent: the message for ${ps.name}.`,'warn'); }''',
    '''    // The rest of a sentence you paused in, said straight after his question: it joins the message, which is read back again.
    if(turnInfo.voice && ps.at && Date.now()-ps.at<9000 && !STANDS_ALONE_RE.test(text.replace(/’/g,"'")) && !REPLY_RE.test(text) && !/\\?\\s*$/.test(text) && text.trim().split(/\\s+/).length>=2){
      tidy(); ps.text=ps.text.replace(/[\\s.]+$/,'')+' '+text.trim(); if(ps.opening){ ps.opening.msg=ps.text; saveOpening(); } reoffer(text, ps, ''); return true; }
    // Anything else: the message is kept (not sent), and offered again once that has been dealt with (parkSend).
    parkSend(ps); }''')
rep('''    if(says(YES_RE,text)){ tidy(); await grantAndRead(pa,text); return true; }
    closeRows(); }''', '''    if(says(YES_RE,text)){ tidy(); await grantAndRead(pa,text); return true; }
    closeRows(); }
  if(pendingDo){ const pd=pendingDo; pendingDo=null;            // ux8: one of his questions about an action
    if(CANCEL_RE.test(text)){ tidy(); closeRows(); localReply(text,'Understood. I’ve left it.'); return true; }
    if(says(YES_RE,text)){ tidy(); closeRows(); await doNow(pd,text); return true; }
    closeRows(); }''')
rep('''  // "Ask before sending to a session", switched by voice. Off only on a turn he heard cleanly; otherwise he asks.''',
    '''  // ux8: the project in focus, taking something down, carry on, voice, clear.
  if(FOCUS_OFF_RE.test(text)){ tidy(); const was=focusP; dropFocus(); localReply(text, was?`Understood. ${was.name} is no longer in focus.`:'Understood. Nothing is in focus.'); return true; }
  if((m=text.match(FOCUS_RE))){ const n=namedProject(m[1]); if(n && !n.many){ tidy(); setFocus(n.name, n.folder); localReply(text, `${n.name} it is.`); return true; } }
  if((m=text.match(DICTATE_RE))){ const n=m[1]?namedProject(m[1]):null;
    if(m[1] && !(n&&!n.many)){ tidy(); localReply(text, `I can’t find a project called “${m[1]}”.`); return true; }
    const f=n||liveFocus(); tidy(); startCompose(f?f.name:'', f?f.folder:'', text); return true; }
  if((m=text.match(TELL_IT_RE)) && liveFocus()){ const f=focusP; f.t=Date.now(); tidy();
    if(await tellCommand(text, f.name, capFirst(m[1].trim()), false, null, text, {...turnInfo, fixed:true})) return true; }      // always "Send it?", naming the project
  if(CARRY_RE.test(text) && cutOff && Date.now()-cutAt<60000){ tidy(); showUser(text); carryOn(); return true; }
  if(VOICE_OFF_RE.test(text)){ tidy(); voiceTo(false, text); return true; }
  if(VOICE_ON_RE.test(text)){ tidy(); voiceTo(true, text); return true; }
  if(CLEAR_RE.test(text)){ tidy(); askDo('clear', [], text); return true; }
  // "Ask before sending to a session", switched by voice. Off only on a turn he heard cleanly; otherwise he asks.''')

# ---------------- actions: the gate, new verbs, and no claim left standing
rep('''  length:/\\b(short|shorter|brief|briefer|concise|long|longer|detail|detailed|normal|wordy|length|less|more)\\b/i };''',
    '''  length:/\\b(short|shorter|brief|briefer|concise|long|longer|detail|detailed|normal|wordy|length|less|more)\\b/i,
  voice:/\\b(voice|speak|speaking|talk|talking|aloud|out loud|mute|unmute|quiet|silent|screen|text)\\b/i, clear:/\\b(clear|wipe|empty|clean)\\b/i,
  carry_on:/\\b(carry on|go on|continue|keep going|finish|were saying)\\b/i };''')
F.between('async function runActions(', '// How long his answers are.', '''async function runActions(acts, said, spoke, shown, info){
  const all=acts||[]; acts=all.slice(0,2);
  const claim=shown ? claimOf(shown) : null, other=shown ? claimKind(shown) : null, empty=!String(shown||'').trim();
  if(!acts.length && !claim && !other) return;
  for(let i=0;i<50 && (speaking||ttsBusy);i++) await new Promise(r=>setTimeout(r,200));   // let him finish the few words he said with it
  const telling=acts.some(a=>a.verb==='tell'&&a.args[0]&&a.args[1]); let did=false, blocked='', blockedNew=false; const done=new Set(), refused=[];
  const wantsNew=NEW_RE.test(said||'') && acts.some(a=>a.verb==='start_session'&&a.args[0]);      // "a fresh one in X, and have it …"
  for(const a of acts){ const g=DO_GATE[a.verb], x=a.args, opens=a.verb==='start_session'||a.verb==='resume_session';
    if(opens && telling) continue;                               // the tell opens what it needs, once, and takes the message with it
    if(!g || !g.test(said||'')){ if(opens&&x[0]){ blocked=x[0]; blockedNew=a.verb==='start_session'&&NEW_RE.test(said||''); } else if(g) refused.push(a); continue; }
    // The project is the model's word for it. Unless you named it yourself this turn, no window is opened without a
    // question (text a session wrote is in front of the model, and must never be able to open a project by itself).
    const namedIt=mentions(said||'',x[0]||'');
    if(opens && x[0]){ did=true; await startCommand('', x[0], !(a.verb==='start_session'&&NEW_RE.test(said||'')), spoke, null, {confirm:!namedIt, askAfter:!OPEN_WORDS.test(said||'')}); }
    else if(a.verb==='tell' && x[0] && x[1]){ did=true; if(!(await tellCommand('', x[0], x.slice(1).join(' | '), false, null, said||'', info, {confirm:!namedIt||!(TELL_WORDS.test(said||'')||OPEN_WORDS.test(said||'')), fresh:wantsNew}))) localReply('',`I couldn’t find a project called ${x[0]} to pass that to.`); }
    else if(a.verb==='remember' && x[0]){ done.add('remember'); const d=await postNote({text:x[0]}); if(d) showToast('Noted.','good'); else { await whenQuiet(8000); localReply('','I couldn’t save that note: my server didn’t answer.'); } }
    else if(a.verb==='forget' && x[0]){ done.add('forget'); const d=await postNote({forget_match:x[0]}); if(d&&d.removed) showToast('Forgotten: '+d.removed,'good'); else { await whenQuiet(8000); localReply('', d?'I had no note like that, so nothing was forgotten.':'I couldn’t reach my notes: my server didn’t answer.'); } }
    else if(a.verb==='brief') briefing(false);
    else if(a.verb==='mode' && x[0] && /^(fast|deep|claude)$/i.test(x[0])){ done.add('mode'); setMode(x[0].toLowerCase()); }
    else if(a.verb==='sleep'){ done.add('sleep'); goToSleep('', spoke); }
    else if(a.verb==='length' && /^(brief|normal|detailed)$/i.test(x[0]||'')){ done.add('length'); S.length=x[0].toLowerCase(); saveSettings(); applySettingsUI(); showToast('Reply length: '+S.length+'.','good'); }
    else if(a.verb==='voice' && /^(on|off)$/i.test(x[0]||'')){ done.add('voice'); const on=/^on$/i.test(x[0]); if(on!==!!S.voiceOn){ await whenQuiet(8000); voiceTo(on,''); } }
    else if(a.verb==='clear'){ done.add('clear'); await whenQuiet(8000); askDo('clear', [], ''); }
    else if(a.verb==='carry_on'){ done.add('carry_on'); if(cutOff) carryOn(); } }
  if(all.length>2){ await whenQuiet(8000); localReply('','I did the first two of those and left the rest.'); }
  // A reply that said it opened or sent something, or an open your words did not ask for: never left standing.
  if(!did && !pendingSend && !pendingStart && !pendingPick && !(opening&&!opening.done) && (claim || (blocked && empty))){
    await whenQuiet(8000);
    if(blocked && !(claim && SENT_WORD.test(claim))){ await startCommand('', blocked, !blockedNew, false, null, {confirm:true, lead:claim?'I spoke too soon: nothing is open yet. ':''}); return; }
    localReply('', SENT_WORD.test(claim) ? 'I spoke too soon: nothing was sent.' : 'I spoke too soon: nothing has been opened.'); return; }
  // Any other action your words did not quite ask for is put to you as a question, if he spoke of it or said nothing at all.
  const r=refused.find(a=>!done.has(a.verb) && DO_ASK[a.verb] && ((other&&other.kind===a.verb) || empty));
  if(r){ await whenQuiet(8000); askDo(r.verb, r.args, ''); return; }
  if(other && !done.has(other.kind)){ await whenQuiet(8000); localReply('', other.undo); } }
''')

rep('''if(rest.length>=12) cutOff=rest; }''', '''if(rest.length>=12){ cutOff=rest; cutAt=Date.now(); } }''')
rep('''  const myInfo=turnInfo;
''', '''  const myInfo=turnInfo;
  if(!(opts&&opts.auto) && extra===undefined && !compose) noteFocus(text);      // ux8: one project named in your words is the one in focus
''')
rep('''task:["On it.","Consider it done, sir.","Right away…","I'll see to it…"],''', '''task:["One moment…","Let me see…","A moment, sir…"],''')

# ---------------- hearing: dictation, a longer wait once a message to a session has begun
rep('''  get endBlocks(){ return S.endWait==='patient'?32:S.endWait==='slow'?44:24; } };''',
    '''  get endBlocks(){ if(compose) return COMPOSE_END_BLOCKS; return S.endWait==='patient'?32:S.endWait==='slow'?44:24; } };      // ux8: 2.5 s while he takes something down''')
rep('''  const open=barge || armed || talk || Date.now()<followUntil || carried || !!half;''',
    '''  const open=barge || armed || talk || Date.now()<followUntil || carried || !!half || !!compose;      // ux8: nothing needs his name while he takes something down''')
rep('''      const audible=speaking||ttsBusy;                     // was his voice actually in the room?
''', '''      const audible=speaking||ttsBusy;                     // was his voice actually in the room?
      if(compose && squash(text).length>=2 && !(audible && soundsLikeHim(text))){ stop(); handleHeard(text,true,true); return; }      // ux8: dictation goes on over his "go ahead"
''')
rep('''      if(!talk && !carried && unfinished(text)){ await new Promise(r=>setTimeout(r,600));
        if((vad && vad.utt && !vad.barge) || sttPending>1){ holdHalf({text, open:wasOpen}); return; } }''',
    '''      // ux8: a message for a session (tell …) waits 1.5 s for more before it is acted on; halves are joined.
      const longTell=!talk && !carried && !unfinished(text) && tellStart(text);
      if(!talk && !carried && (longTell || unfinished(text))){ const t0w=Date.now(), wait=longTell?TELL_MORE_MS:600;
        while(Date.now()-t0w<wait){ await new Promise(r=>setTimeout(r,100)); if((vad && vad.utt && !vad.barge) || sttPending>1) break; }
        if((vad && vad.utt && !vad.barge) || sttPending>1){ holdHalf({text, open:wasOpen}); return; } }''')
rep('''(armed||Date.now()<followUntil)?'● Listening — go ahead':'Listening for “Luke”') : ''; }''',
    '''(armed||Date.now()<followUntil)?'● Listening — go ahead':'Listening') : ''; if(compose && !speaking && !ttsHeld) $('heard').textContent=composeLine(); }''')
rep('''  const no=CANCEL_RE.test(body), confirm=pendingSend||pendingStart||pendingPick||pendingAccess;''',
    '''  const no=CANCEL_RE.test(body), confirm=pendingSend||pendingStart||pendingPick||pendingAccess||pendingDo;''')
rep('''||(pendingPick&&pickIndex(body,pendingPick.cands)>=0));''', '''||(pendingPick&&pickIndex(body,pendingPick.cands)>=0)||(pendingDo&&says(YES_RE,body)));''')
rep('''const mayFollow=replied||busy||!(pendingSend||pendingStart||pendingPick||pendingAccess);''',
    '''const mayFollow=replied||busy||!(pendingSend||pendingStart||pendingPick||pendingAccess||pendingDo);''')

# ---------------- the window he is opening: the Enter he presses himself
rep('''  const asking=()=>!!(pendingSend||pendingPick||pendingStart||pendingAccess||pendingAnswer);''',
    '''  const asking=()=>!!(pendingSend||pendingPick||pendingStart||pendingAccess||pendingAnswer||pendingDo);''')
rep('''    if(st.msg && !st.confirmed && !(pendingSend&&pendingSend.opening===st)){ st.msg=''; saveOpening(); }''',
    '''    if(st.msg && !st.confirmed && !(pendingSend&&pendingSend.opening===st) && !(parked&&parked.ps.opening===st)){ st.msg=''; saveOpening(); }''')
rep('''    const age=Date.now()-st.t; st.waiting=!!(d&&d.waiting&&!d.linked);''',
    '''    const age=Date.now()-st.t; st.waiting=!!(d&&d.waiting&&!d.linked);
    st.auto=!!(d&&d.auto_enter); st.entered=!!(d&&d.entered); st.screen=(d&&d.screen)||'';      // ux8: he presses Enter at the channel warning himself''')
rep('''      if(!st.confirmed){ if(pendingSend&&pendingSend.opening===st) pendingSend.id=d.linked.id; return; }''',
    '''      if(!st.confirmed){ if(pendingSend&&pendingSend.opening===st) pendingSend.id=d.linked.id; if(parked&&parked.ps.opening===st) parked.ps.id=d.linked.id; return; }''')
rep('''    if(st.waiting && !st.saidWait && age>WAIT_SAY_MS && !asking()''', '''    if(st.waiting && !st.saidWait && age>WAIT_SAY_MS && (!st.auto || st.entered || st.screen==='other' || age>30000) && !asking()''')
rep('''      localReply('',`${st.name}’s window is waiting at Claude Code’s start-up prompt. It needs Enter there`+((st.msg&&st.confirmed)||st.more.length?', then your message goes.':'.'),true); }''',
    '''      const goes=(st.msg&&st.confirmed)||st.more.length;
      localReply('', st.auto?`${st.name}’s window has a Claude Code prompt open that needs you there.`+(goes?' Your message goes once it is answered.':'')
        :`${st.name}’s window is waiting at Claude Code’s start-up prompt. It needs Enter there`+(goes?', then your message goes.':'.'),true); }''')
rep('''    if(st.waiting){ localReply(yesText,`It goes once Enter is pressed in ${st.name}’s window.`); }      // one line, not three''',
    '''    if(st.waiting && !(st.auto && !st.entered && st.screen!=='other')){ localReply(yesText, st.auto?`It goes once the prompt in ${st.name}’s window is answered.`:`It goes once Enter is pressed in ${st.name}’s window.`); }      // one line, not three''')

# ---------------- settings wording, clear, chips, reload guard
rep('''modeState.label+' — change it at the top, or say “Luke, fast mode”, “deep mode” or “Claude mode”':'—']''', '''modeState.label+' — change it at the top, or ask him':'—']''')
rep('''(S.length||'brief')+' — say “shorter answers” or “more detail from now on” to change it; hard ceiling '+S.max+' tokens']''',
    '''(S.length||'brief')+' — change it above, or ask him; hard ceiling '+S.max+' tokens']''')
rep('''$('clearBtn').onclick=()=>{ stop(); history=[]; saveHistory(); $('log').innerHTML=''; renderChips(); addMsg('assistant','All cleared, '+sir()+'. What would you like to do next?'); };''',
    '''$('clearBtn').onclick=()=>clearConversation();''')
rep('''  h.style.display=history.length?'none':'flex'; }''', '''  h.style.display='none'; }      // ux8: no suggested phrasings; he is never shown what to say''')
rep('''&& !pendingAnswer && !tune.on && !tune.starting){''', '''&& !pendingAnswer && !pendingDo && !compose && !parked && !pendingFor && !tune.on && !tune.starting){''')

rep('''\nboot();\n</script>''', '\n' + BLOCK.rstrip() + '\nboot();\n</script>')
F.save()
