"""Review fixes to interface\\ui\\index.html (2026-12-13). Every replacement must match exactly once, or nothing is written.

    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe D:\\LUKE\\eval\\feature_build\\patch_reviewfix_page.py
"""
import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
import sys
from pathlib import Path

PAGE = Path(r"D:\LUKE\interface\ui\index.html")
s = PAGE.read_bytes().decode("utf-8")
if "function chanLabel" in s or "const REPLY_RE" in s:
    sys.exit("already patched")
done = []


def rep(old, new, label):
    global s
    n = s.count(old)
    if n != 1:
        sys.exit(f"{label}: expected one match, found {n}")
    s = s.replace(old, new)
    done.append(label)


def between(start, end, new, label):
    """Replace from the start marker up to (not including) the end marker."""
    global s
    if s.count(start) != 1 or s.count(end) != 1:
        sys.exit(f"{label}: markers found {s.count(start)} and {s.count(end)} times")
    a, b = s.index(start), s.index(end)
    if b <= a:
        sys.exit(f"{label}: markers out of order")
    s = s[:a] + new + s[b:]
    done.append(label)


# ---------------------------------------------------------------- helpers
rep(r'''const baseName=p=>(p||'').split(/[\\/]/).pop()||p||'';''',
    r'''const baseName=p=>(p||'').split(/[\\/]/).pop()||p||'';
// Is a project's name said in the text as whole words ("yarrow panel" for Yarrow-Panel)? Never as letters inside other words.
function mentions(text,name){ const want=squash(name); if(want.length<4) return false;
  const w=String(text||'').toLowerCase().split(/[^a-z0-9]+/).filter(Boolean);
  for(let i=0;i<w.length;i++){ let got=''; for(let k=i;k<w.length&&k<i+6;k++){ got+=w[k]; if(got===want) return true; if(!want.startsWith(got)) break; } }
  return false; }
const normPath=f=>String(f||'').toLowerCase().replace(/\//g,'\\').replace(/\\+$/,'');
const sameFolder=(a,b)=>!!a&&!!b&&normPath(a)===normPath(b);''', "helpers")

rep('talkSeq=null, talkUntil=0,', 'talkSeq=null, talkAtLoad=false, talkUntil=0,', "talkAtLoad")

# ---------------------------------------------------------------- the board: linked by folder, quiet while asleep
rep(r'''const isLinked=p=>!!p.linked||channels.some(c=>squash(c.name)===squash(p.name));''',
    r'''// Linked means a session with my channel is open in this project's own folder. Sharing a folder name is not enough.
const isLinked=p=>!!p.linked||(p.folder?channels.some(c=>sameFolder(c.cwd,p.folder)):channels.some(c=>c.name===p.name));''', "isLinked")
rep(r'''channels.filter(c=>!ps.some(p=>squash(p.name)===squash(c.name)))''',
    r'''channels.filter(c=>!ps.some(p=>p.folder?sameFolder(p.folder,c.cwd):p.name===c.name))''', "idle rows by folder")
rep(r'''.map(c=>({id:'ch:'+c.id, name:c.name, folder:'', state:'idle',''',
    r'''.map(c=>({id:'ch:'+c.id, name:c.name, folder:c.cwd||'', chanId:c.id, state:'idle',''', "idle row folder")
rep('async function refreshBoard(){ if(boardBusy) return; boardBusy=true;',
    'async function refreshBoard(){ if(boardBusy||asleepPage||standby) return; boardBusy=true;      // nobody is looking: ask for nothing', "refreshBoard asleep")
rep('boardTimer=setTimeout(pollBoard,20000); }); }',
    'boardTimer=setTimeout(pollBoard, document.hidden?60000:20000); }); }', "pollBoard hidden")
rep('''else if(act==='tell'){ const ta=$('in');''',
    '''else if(act==='tell'){ tellHint={name:p.name, folder:p.folder||'', chanId:p.chanId||'', t:Date.now()}; const ta=$('in');''', "tellHint")

# ---------------------------------------------------------------- a project is asking: no listening window he opened himself
rep("pendingAccess||pendingAnswer||$('in').value.trim()||Date.now()-pageT0<5000",
    "pendingAccess||pendingAnswer||queuedTell||$('in').value.trim()||Date.now()-pageT0<5000", "checkNeedsYou waits for queuedTell")
rep("const bodyEl=localReply('',line); holdAnswer(o, 20000, answerRow(bodyEl,o)); }",
    "const bodyEl=localReply('',line,true); holdAnswer(o, 20000, answerRow(bodyEl,o), false); }", "announce without a follow window")
rep('''// not asked). What you say next is your answer to it and goes down the ordinary "tell" path: he shows the words and
// sends only after "send it". Say "later", or nothing for twenty seconds, and it simply stays on the board.''',
    '''// not asked). He spoke up unasked, so he does not start listening without his name, and only something that reads as
// a reply (said to him, or typed) is offered as your answer; anything else is an ordinary request. Press ANSWER and
// what you say next is the answer. Either way it goes down the ordinary "tell" path: he shows the words and sends
// only after "send it". Say "later", or nothing for twenty seconds, and it simply stays on the board.''', "comment")

between("// While this is set, what you say or type next is taken as your answer to that project.", "function dropAnswer(",
        r'''// While this is set an answer to that project is expected. chosen: you pressed ANSWER, so the next thing you say
// or type is the answer, and you may say it without his name. Not chosen: he raised it himself (see localCommand).
function holdAnswer(p, ms, row, chosen){ clearInterval(paTimer); pendingAnswer={id:p.id, name:p.name, folder:p.folder||'', running:!!p.running, row:row||null, ms, until:0, chosen:!!chosen};
  paTimer=setInterval(()=>{ const pa=pendingAnswer; if(!pa){ clearInterval(paTimer); return; }
    if(speaking||ttsBusy||busy){ pa.until=0; return; }             // the clock starts when he has finished saying it
    if(!pa.until){ pa.until=Date.now()+pa.ms; if(pa.chosen&&S.barge&&S.micOn){ followUntil=pa.until; setTimeout(updateMic,pa.ms+100); updateMic(); } return; }
    if(Date.now()>pa.until && !(pa.chosen&&$('in').value.trim())) dropAnswer(false); }, 400); }
''', "holdAnswer")

between("function answerPrompt(p){", "// ---------- a look at a project's folder ----------",
        r'''function answerPrompt(p){ if(standby||asleepPage) return;
  if(pendingSend||pendingStart||pendingAccess){ showToast('One thing at a time: the question above is still waiting.','info'); return; }
  localReply('',`What would you like me to tell ${p.name}?`); holdAnswer(p, 60000, null, true); $('in').focus(); }
// Your words, as you said them, offered to the session in that project's own folder through the ordinary tell path
// (which waits for "send it"). An answer is never handed to a new, empty session: it would not know the question.
async function answerProject(pa, text){
  if(TELL_RE.test(text) && await tellCommand(text)) return true;   // you named a session outright
  const words=text.replace(/^(?:please\s+)?(?:tell|answer|reply to|say to|message)\s+(?:it|them|that|the session|the project)\b[\s,:]*(?:to\s+|that\s+)?/i,'').trim()||text;
  if(!(await tellCommand(text, pa.name, words, true, pa.folder?{folder:pa.folder, running:pa.running}:null))) localReply(text,`I can’t reach ${pa.name} from here. Nothing was sent.`);
  return true; }

''', "answerPrompt / answerProject")

# ---------------------------------------------------------------- project names as whole words
rep(r'''  const n=squash(text), all=[...((board&&board.projects)||[]).map(p=>({name:p.name, folder:p.folder})), ...projects.map(p=>({name:p.name, folder:p.cwd}))]
    .filter(p=>p.folder && squash(p.name).length>=4 && n.includes(squash(p.name))).sort''',
    r'''  const all=[...((board&&board.projects)||[]).map(p=>({name:p.name, folder:p.folder})), ...projects.map(p=>({name:p.name, folder:p.cwd}))]
    .filter(p=>p.folder && mentions(text,p.name)).sort''', "lookTarget")
rep(r'''async function sessionMention(text){ const n=squash(text), d=window.__sessions;
  for(const s of (d&&d.sessions)||[]){ const name=baseName(s.project), nm=squash(name); if(nm.length>=4 && n.includes(nm)) return await fetchDetail(s.id,name); }
  for(const p of projects.slice().sort((a,b)=>b.name.length-a.name.length)){ const nm=squash(p.name); if(nm.length>=4 && n.includes(nm)) return await fetchDetail(p.id,p.name); }''',
    r'''async function sessionMention(text){ const d=window.__sessions;
  for(const s of (d&&d.sessions)||[]){ const name=baseName(s.project); if(mentions(text,name)) return await fetchDetail(s.id,name); }
  for(const p of projects.slice().sort((a,b)=>b.name.length-a.name.length)){ if(mentions(text,p.name)) return await fetchDetail(p.id,p.name); }''', "sessionMention")

# ---------------------------------------------------------------- prompts the page wrote itself run no actions
rep("{look:{name:p.name, q:p.folder||p.name, explicit:true}}); }",
    "{look:{name:p.name, q:p.folder||p.name, explicit:true}, auto:true}); }      // auto: the page worded this, not you, so it can start nothing", "lookProject auto")
rep("whether it needs me.`, await fetchDetail(s.id,name)); }",
    "whether it needs me.`, await fetchDetail(s.id,name), false, {auto:true}); }", "askSession auto")
rep("pendingAccess={path:g.ask, text:lookFor, voice:!!viaVoice, look:g.look};",
    "pendingAccess={path:g.ask, text:lookFor, voice:!!viaVoice, look:g.look, auto:!!(opts&&opts.auto)};", "pendingAccess auto")
rep("send(yesText, undefined, pa.voice, {lookupText:pa.text, look:pa.look||undefined}); }",
    "send(yesText, undefined, pa.voice, {lookupText:pa.text, look:pa.look||undefined, auto:!!pa.auto}); }", "grantAndRead auto")
rep("  if(acts.length) runActions(acts, text, !!acc);",
    "  if(acts.length && !(opts&&opts.auto)) runActions(acts, text, !!acc);      // only on a turn you worded yourself", "no actions on auto turns")
rep("  if(extra===undefined && !opts && await localCommand(text)) return;",
    "  if(extra===undefined && !opts && await localCommand(text)) return;\n  if(pendingAnswer) dropAnswer(true);                             // any other request ends the wait for an answer", "send drops pendingAnswer")

# ---------------------------------------------------------------- yes and no
rep(r'''const SEND_YES=/^(?:yes|yeah|yep|yup|send(?: it| that)?|go ahead|do it|ok(?:ay)?|sure|please do|confirm(?:ed)?)\b[\s\w,.!’']{0,30}$/i;''',
    r'''// Sending is the one step that leaves this PC for a session, so only a plain confirmation counts: "ok never mind" or "yeah, what did it say" is not one.
const SEND_YES=/^(?=.*\b(?:yes|yeah|yep|yup|ok|okay|sure|send|go ahead|do it|confirm|confirmed)\b)(?:(?:yes|yeah|yep|yup|ok(?:ay)?|sure|please|send(?: it| that)?(?: now| on| over)?|go ahead|do it|confirm(?:ed)?|luke|thanks|thank you)[\s,.!]*){1,4}$/i;
// A "no" in any of its forms, heard before any "yes"; and words that turn a "yes, …" into something else.
const CANCEL_RE=/^(?:(?:ok(?:ay)?|yeah|yes|oh|um+|uh+|actually|well|sorry)[\s,.!]+)*(?:no|nope|not now|not yet|don[’']?t|do not|never ?mind|cancel|leave it|wait|hold on|hang on|stop|scrap (?:it|that)|forget (?:it|that))\b/i;
const NEG_RE=/\b(?:no|nope|not|don[’']?t|never ?mind|cancel|wait|stop|hold on|hang on|what|who|which|how)\b|\?\s*$/i;
const says=(re,t)=>re.test(t)&&!NEG_RE.test(t.replace(/\bwhy not\b/ig,''));
// After he has raised a project's question on his own: does this read as a reply to it?
const REPLY_RE=/^(?:yes|yeah|yep|yup|no|nope|ok(?:ay)?|sure|go ahead|go for it|go with|do it|do that|don[’']?t|do not|please do|proceed|approved?|confirm(?:ed)?|agreed|correct|right|fine|sounds good|that[’']?s (?:fine|right|correct|good)|option\s+\w+|number\s+\w+|the\s+(?:first|second|third|fourth|last|former|latter)\b|the\s+\w+\s+one\b|first|second|third|both|neither|either|use|pick|choose|(?:tell|answer|reply to|say to|message)\s+(?:it|them|that|the session|the project))\b/i;''', "confirm regexes")
rep("let channels=[], pendingSend=null;", "let channels=[], pendingSend=null, tellHint=null;      // tellHint: the board row whose TELL… you pressed", "tellHint var")

# ---------------------------------------------------------------- telling a session: by folder, never by a shared name
rep(r'''  if(busy||speaking||ttsBusy||standby) notify(msg,'warn','pickup:'+name); else localReply('',msg); }''',
    r'''  if(busy||speaking||ttsBusy||standby) notify(msg,'warn','pickup:'+name); else localReply('',msg,true); }''', "watchPickup unasked")

between("// A message that was waiting for its session to open: as soon as the session links, offer it for sending.",
        "// ---------- starting a Claude session in a folder, linked to Luke ----------",
        r'''// A message that was waiting for its session to open: as soon as a session links in that folder, offer it for sending.
function checkQueuedTell(){ const q=queuedTell; if(!q) return; if(Date.now()-q.t>300000){ queuedTell=null; return; }
  const ch=channels.find(c=>(q.folder?sameFolder(c.cwd,q.folder):squash(c.name)===squash(q.name)) && c.connected_s*1000<=Date.now()-q.t+15000);   // the one that linked after you asked
  if(!ch||pendingSend||pendingStart||pendingAccess||pendingAnswer||busy||speaking||ttsBusy) return;
  queuedTell=null; offerSend('',ch,q.text,`${ch.name} is linked. `,true); }
// The folder is shown beside the name whenever another linked session has the same name.
const chanLabel=c=>c.name+(channels.some(x=>x.id!==c.id&&squash(x.name)===squash(c.name))?` (${c.cwd})`:'');
function offerSend(userText, ch, msg, lead, unasked){ const bodyEl=localReply(userText,`${lead||''}To ${chanLabel(ch)}: “${msg}” Send it?`,unasked);
  pendingSend={id:ch.id, name:ch.name, text:msg}; sendRow(bodyEl); }
// More than one session it could mean: he never chooses. Each is shown by its folder, and you pick.
function pickRow(userText, cands, msg, line){ const bodyEl=localReply(userText,line), row=document.createElement('div'); row.className='askrow';
  const add=(label,fn,title)=>{ const b=document.createElement('span'); b.className='askbtn'; b.textContent=label; if(title) b.title=title;
    b.onclick=()=>{ if(row.classList.contains('done')) return; row.classList.add('done'); fn(); }; row.appendChild(b); };
  cands.slice(0,4).forEach(c=>add((c.cwd||c.name)+(cands.some(x=>x!==c&&sameFolder(x.cwd,c.cwd))?' · linked '+ago(c.connected_s):''), ()=>{
    const live=channels.find(x=>x.id===c.id); if(live) offerSend('',live,msg); else localReply('',`${c.name} is no longer linked. Nothing was sent.`); }, 'The session linked '+ago(c.connected_s)+' in '+c.cwd));
  add('CANCEL', ()=>localReply('Cancel.','Understood. Nothing was sent.')); bodyEl.appendChild(row); }
// A project he knows, but with no link to it: say so instead of pretending.
async function tellUnlinked(text, q, name, msg, asIs, where){ let d=null; try{ d=await (await fetch('/session_target?q='+encodeURIComponent(q))).json(); }catch(e){}
  if(!(d&&d.folder)){ localReply(text,`I can’t reach ${name}. It has no session linked to me, and I couldn’t find its folder.`); return true; }
  if(asIs){   // an answer: only the conversation that asked can use it
    if(d.running||(where&&where.running)){ localReply(text,`${d.name} isn’t linked to me, so I can’t reach the session that asked. It will need your answer in its own window.`); return true; }
    queuedTell={name:d.name, folder:d.folder, text:msg, t:Date.now()};
    const bodyEl=localReply(text,`${d.name} isn’t linked to me yet. Reopen its conversation and pass that on?`);
    pendingStart={folder:d.folder, resume:true, name:d.name}; startRow(bodyEl, d.folder); return true; }
  queuedTell={name:d.name, folder:d.folder, text:msg, t:Date.now()};      // not linked yet: offer to open it, and keep the message ready
  const bodyEl=localReply(text,`${d.name} isn’t linked to me yet. Open a session there and pass that on?`);
  pendingStart={folder:d.folder, resume:false, name:d.name}; startRow(bodyEl, d.folder); return true; }
// Returns true when the text was a "tell <session> …" request (handled here), false otherwise.
// asIs: an answer, passed on word for word. where: {folder, running} of the board row it answers; the message can
// then only go to a session linked in that very folder.
async function tellCommand(text, toName, message, asIs, where){ const m=toName===undefined?text.match(TELL_RE):[0,toName+' '+message]; if(!m) return false;
  try{ channels=(await (await fetch('/channels')).json()).channels||[]; }catch(e){}
  const cap=t=>t.charAt(0).toUpperCase()+t.slice(1), count=n=>n===2?'Two':String(n);
  if(where&&where.folder){ const msg=cap(String(message).trim()), cands=channels.filter(c=>sameFolder(c.cwd,where.folder));
    if(!msg) return false;
    if(cands.length===1){ offerSend(text,cands[0],msg); return true; }
    if(cands.length>1){ pickRow(text,cands,msg,`${count(cands.length)} sessions in ${toName} are linked to me, and I can’t tell which of them asked. Which one should have it?`); return true; }
    return await tellUnlinked(text, where.folder, toName, msg, asIs, where); }
  const hit=splitTarget(m[1], channels.map(c=>c.name)); if(hit&&asIs) hit.text=String(message).trim();
  if(hit){ let cands=channels.filter(c=>squash(c.name)===squash(hit.name));
    if(cands.length>1 && tellHint && Date.now()-tellHint.t<180000 && squash(tellHint.name)===squash(hit.name)){      // you pressed TELL… on one of them
      const h=cands.filter(c=>tellHint.chanId?c.id===tellHint.chanId:sameFolder(c.cwd,tellHint.folder)); if(h.length===1) cands=h; }
    const ch=cands[0];
    if(!hit.text){ localReply(text,`What would you like me to tell ${ch.name}?`); return true; }
    const msg=cap(hit.text);
    if(cands.length>1){ pickRow(text,cands,msg,`${count(cands.length)} linked sessions are called ${ch.name}. Which one?`); return true; }
    offerSend(text,ch,msg); return true; }
  const known=[...new Set([...((window.__sessions&&window.__sessions.sessions)||[]).map(x=>baseName(x.project)), ...projects.map(p=>p.name), ...((board&&board.projects)||[]).map(p=>p.name)])];
  const miss=splitTarget(m[1], known); if(miss&&asIs) miss.text=String(message).trim();
  if(miss && miss.text) return await tellUnlinked(text, miss.name, miss.name, cap(miss.text), asIs, null);
  return false; }

''', "tell section")

# ---------------------------------------------------------------- a folder path is not a spoken phrase
rep(r'''  const phrase=(named!==undefined?named:(m[1]||m[2]||'')).replace(/^(?:the|my)\s+/i,'').replace(/\s+(?:folder|directory|project|repo)$/i,'').trim(); if(!phrase) return false;''',
    r'''  const isPath=named!==undefined && /^(?:[A-Za-z]:[\\/]|[\\/]{2})/.test(named);      // a full path (a board row): taken exactly as it is
  const phrase=isPath?named.trim():(named!==undefined?named:(m[1]||m[2]||'')).replace(/^(?:the|my)\s+/i,'').replace(/\s+(?:folder|directory|project|repo)$/i,'').trim(); if(!phrase) return false;''', "startCommand path")

# ---------------------------------------------------------------- waking, and things he says unasked
rep("function wakePage(){ const was=asleepPage; asleepPage=false; $('asleep').classList.remove('show');",
    "function wakePage(quiet){ const was=asleepPage; asleepPage=false; $('asleep').classList.remove('show'); if(was) boardSoon(800);", "wakePage quiet")
rep("  if(was||document.hidden) localReply('',pick([", "  if(quiet!==true && (was||document.hidden)) localReply('',pick([", "wakePage greeting")
rep("$('wakeBtn').onclick=wakePage;", "$('wakeBtn').onclick=()=>wakePage();", "wakeBtn")
rep('''function localReply(userText, reply){ if(busy||speaking||ttsBusy) stop();''',
    '''// unasked: he is speaking up on his own (a project's question, a session that linked). That never opens the few
// seconds of listening without his name that follow a reply to something you said.
function localReply(userText, reply, unasked){ if(busy||speaking||ttsBusy) stop();''', "localReply signature")
rep("  replied=true; if(S.voiceOn) speak(reply); else ttsDone(); return bodyEl; }",
    "  replied=!unasked; if(S.voiceOn) speak(reply); else ttsDone(); return bodyEl; }", "localReply unasked")
rep("  if(bootNote){ bootNote.remove(); bootNote=null; }",
    "  if(bootNote){ bootNote.remove(); bootNote=null; }\n  if(talkAtLoad) return;                                        // opened by the talk key: he is listening, not greeting", "welcome after talk key")

between("  if(pendingAnswer){ const pa=pendingAnswer;      // he has just said a project is asking", "  if((m=text.match(REMEMBER_RE))",
        r'''  // A question of his that is waiting for a yes or a no comes first, and a "no" is heard before any "yes".
  const closeRows=()=>document.querySelectorAll('.askrow').forEach(r=>r.classList.add('done'));
  if(pendingSend){ const ps=pendingSend; pendingSend=null;
    if(CANCEL_RE.test(text)){ tidy(); closeRows(); localReply(text,'Understood. Nothing was sent.'); return true; }
    if(SEND_YES.test(text)){ tidy(); await deliver(ps,text); return true; }
    closeRows(); }
  if(pendingStart){ const ps=pendingStart; pendingStart=null;
    if(CANCEL_RE.test(text)){ tidy(); closeRows(); queuedTell=null; localReply(text,'Understood. Nothing was started.'); return true; }
    if(says(START_YES,text)){ tidy(); await openSession(ps,text); return true; }
    closeRows(); }
  if(pendingAccess){ const pa=pendingAccess; pendingAccess=null;
    if(CANCEL_RE.test(text)){ tidy(); closeRows(); if(pa.look) declineLook(pa.path); localReply(text,'Understood. I’ll leave that folder closed.'); return true; }
    if(says(YES_RE,text)){ tidy(); await grantAndRead(pa,text); return true; }
    closeRows(); }
  if(pendingAnswer){ const pa=pendingAnswer;      // a project is asking
    if(LATER_RE.test(text)){ tidy(); dropAnswer(true); return true; }       // it stays on the board, and he says no more
    const other=BRIEF_RE.test(text)||START_RE.test(text)||RESUME_RE.test(text)||REMEMBER_RE.test(text)||FORGET_RE.test(text)||(/^(?:what|why|how|which|who|where|when)\b/i.test(text)&&/\?\s*$/.test(text));
    dropAnswer(true);
    // You pressed ANSWER: this is the answer. He raised it himself: only what reads as a reply is one; the rest is an ordinary request.
    if(!other && (pa.chosen || REPLY_RE.test(text))){ tidy(); if(await answerProject(pa,text)) return true; } }
  if(TELL_RE.test(text) && await tellCommand(text)){ tidy(); return true; }
  if((START_RE.test(text)||RESUME_RE.test(text)) && await startCommand(text)){ tidy(); return true; }
''', "localCommand order")

# ---------------------------------------------------------------- what STALLED means
rep("STALLED means it stopped partway and has gone quiet.",
    "STALLED means it has gone quiet partway through: it may have stopped, or be on a long job, or be waiting on the user in its own window; say only that.", "stalled wording")

# ---------------------------------------------------------------- the microphone: an abandoned attempt is not joined
between("let capOpening=null, capGen=0, capPrev=null;", "async function capOpen(){",
        r'''let capOpening=null, capGen=0, capOpenGen=0, capPrev=null;
function openCapture(){ if(micCtx) return Promise.resolve();
  // An attempt abandoned while it was opening (the microphone was switched off) is going to fail: wait for it, then open afresh.
  if(capOpening && capOpenGen!==capGen){ const again=()=>openCapture(); return capOpening.then(again,again); }
  if(!capOpening){ const p=capOpen(), clear=()=>{ if(capOpening===p) capOpening=null; }; capOpening=p; capOpenGen=capGen; p.then(clear,clear); }
  return capOpening; }
''', "openCapture")

# ---------------------------------------------------------------- hold-to-talk pauses him; only real words stop him
rep("  const wasTalking=speaking||ttsBusy;\n", "  const wasTalking=speaking||ttsBusy, st0=[$('statetext').textContent, $('dot').className.replace(/^dot\\s*/,'')];\n", "hold st0")
rep("  if(wasTalking||busy) stop();", "  if(wasTalking) ttsHold();", "hold pauses")
rep("// he goes quiet the moment you start", "// he pauses the moment you start; he stops only if you go on to say something (Right Ctrl+C must not cost a reply)", "hold comment")
rep("try{ await openCapture(); }catch(e){ hold.opening=false; holdFail(e); updateMic(); return; }",
    "try{ await openCapture(); }catch(e){ hold.opening=false; ttsRelease(); holdFail(e); updateMic(); return; }", "hold open failed")
rep("if(hold.cancelled||asleepPage||standby){ hold.cancelled=false; holdClose(); return; } }",
    "if(hold.cancelled||asleepPage||standby){ hold.cancelled=false; ttsRelease(); holdClose(); return; } }", "hold cancelled while opening")
rep("  hold.state=[$('statetext').textContent, $('dot').className.replace(/^dot\\s*/,'')]; hold.on=true;",
    "  hold.state=wasTalking?st0:[$('statetext').textContent, $('dot').className.replace(/^dot\\s*/,'')]; hold.on=true;", "hold state")
rep("    if(why==='cancel'||tooShort||blocks.length<4){ if(why==='cancel'){",
    "    if(why==='cancel'||tooShort||blocks.length<4){ ttsRelease(); /* nothing was said: he carries on where he paused */ if(why==='cancel'){", "hold cancel releases")
rep("    if(squash(text).length<2){ const note='● I didn’t catch that';", "    if(squash(text).length<2){ ttsRelease(); const note='● I didn’t catch that';", "hold nothing heard")
rep("    handleHeard(text,true); }\n  catch(e){ updateMic(); notify(", "    if(ttsHeld||speaking||ttsBusy||busy) stop();                  // you did say something: now he yields\n    handleHeard(text,true); }\n  catch(e){ ttsRelease(); updateMic(); notify(", "hold transcribed")

# ---------------------------------------------------------------- the talk key on a window it has just opened, or an asleep one
between("function talkSeen(t){", "async function talkCheck(){",
        r'''function talkSeen(t){ if(!t||typeof t.seq!=='number') return;
  if(talkSeq===null||t.seq<talkSeq){ const first=talkSeq===null; talkSeq=t.seq;   // the first reading, or his server restarted
    // ...unless the key was pressed moments ago and this window has only just opened: then the key is what opened it.
    if(first && t.seq>0 && t.age_s!=null && t.age_s<10 && Date.now()-pageT0<20000){ talkAtLoad=true; talkWake(); }
    return; }
  if(t.seq!==talkSeq){ talkSeq=t.seq; if(t.age_s!=null && t.age_s<6) talkWake(); } }
function talkWake(){ if(standby) return; if(asleepPage) wakePage(true); talkNow(); }      // asleep: he wakes without a word, and listens
''', "talkSeen")

PAGE.write_bytes(s.encode("utf-8"))
print(f"{len(done)} changes written:")
for d in done:
    print(" -", d)
