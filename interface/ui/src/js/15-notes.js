// ---------- things he is asked to remember ----------
const REMEMBER_RE=/^(?:please\s+)?(?:remember|make a note|take a note|note|keep in mind|don'?t forget)(?:\s+(?:that|this))?[\s:,]+(.{3,})$/i;
const FORGET_RE=/^(?:please\s+)?forget(?:\s+(?:that|about|what i said about|the note about))?[\s:,]+(.{3,})$/i;
let notes=[];
async function loadNotes(){ try{ notes=(await (await fetch('/memory')).json()).notes||[]; }catch(e){} renderNotes(); }
async function postNote(body){ try{ const d=await (await fetch('/memory',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})).json(); notes=d.notes||notes; renderNotes(); return d; }catch(e){ return null; } }
// Each memory with where it came from: "learned" (from what you said, luke_learn.py) or "you" (you asked him). Newest first.
function renderNotes(){ const h=$('memList'); if(!h) return;
  const src=n=>n.source==='learned'?'learned':'you';
  h.innerHTML=notes.length?notes.slice().reverse().map(n=>`<div class="listrow memrow"><span>${esc(n.text)}</span><i class="memsrc ${src(n)}" title="${src(n)==='learned'?'Learned from what you said':'You asked him to remember this'}">${src(n)}</i><b data-id="${esc(n.id)}" role="button" tabindex="0" aria-label="Forget: ${esc(n.text)}" title="Forget this">✕</b></div>`).join('')
    :'<div class="listempty">Nothing yet. He keeps what you ask him to remember, and lasting things you tell him.</div>';
  h.querySelectorAll('b[data-id]').forEach(b=>{ b.onclick=()=>postNote({forget:b.dataset.id}); b.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); b.click(); } }; }); }
// Said without the model, so it works at once and even while the model is resting.
// unasked: he is speaking up on his own (a project's question, a session that linked). That never opens the few
// seconds of listening without his name that follow a reply to something you said.
function localReply(userText, reply, unasked, spokenAs){ if(busy||speaking||ttsBusy) stop(); cutOff=''; dropCarryOn();
  if(!sir() && typeof reply==='string') reply=reply.replace(/,\s+(?=[.!?])/g,'');   // no name yet: "Here, ." -> "Here."
  if(userText && !synthTurn){ addMsg('user',userText); history.push({role:'user',content:userText,t:Date.now()}); }
  const bodyEl=addMsg('assistant',reply); history.push({role:'assistant',content:reply,t:Date.now()}); saveHistory(); hideChips();
  replied=!unasked; if(S.voiceOn) speak(spokenAs||reply); else ttsDone(); return bodyEl; }
// Requests the HUD handles itself. Returns true when the text was one of them.
async function localCommand(text){ const tidy=()=>{ const ta=$('in'); ta.value=''; autoGrow(); $('heard').textContent=''; closeAlerts(); }; let m;
  if(ONB.step){ tidy(); await onboardTake(text); return true; }     // the first-run questions (36-onboarding.js)
  if(compose){ tidy(); await composeTake(text); return true; }      // ux8: he is taking something down
  if(pendingFor){ const pf=pendingFor; pendingFor=null;          // "Who is that for?"
    if(CANCEL_RE.test(text)){ tidy(); localReply(text,'Understood. Nothing was sent.'); return true; }
    const n=namedProject(text); if(n && !n.many){ tidy(); if(await tellCommand(text, n.name, capFirst(pf.text), false, null, '', {voice:true, fixed:true, barge:false, named:true, t:Date.now()})) return true; }
    showToast('Left unsent: “'+quote(pf.text)+'”','warn'); }
  const BR=S.brain!==false;
  if(BR && openQ() && !plainAnswer(text) && !SLEEP_RE.test(text)) return false;   // brain: a reply in other words is read by Claude against his question
  if(await termVoice(text, tidy)) return true;
  if(await itemsVoice(text, tidy)) return true;                  // i712: what happened today in X, pop X out, bring X back                   // sessions in his window: go to X, allow/deny X's prompt, and its yes
  if(SLEEP_RE.test(text)){ tidy(); goToSleep(text); return true; }
  // A question of his that is waiting for a yes or a no comes first, and a "no" is heard before any "yes".
  if(pendingAskOff){ const po=pendingAskOff; pendingAskOff=null;      // his offer to stop asking "Send it?"
    if(Date.now()<po.until){
      if(CANCEL_RE.test(text)){ tidy(); localReply(text,'Understood. I’ll keep asking.'); return true; }
      if(says(YES_RE,text)){ tidy(); setAskSend(false,text); return true; } } }
  if(pendingSend){ const ps=pendingSend; pendingSend=null;
    // ux8: "read that back", "no, say … instead", "also …" keep the message; only a plain no lets it go.
    if(READBACK_RE.test(text) && !sendYes(text,ps)){ tidy(); reoffer(text, ps, '', true); return true; }
    const am=amendOf(text); if(am){ tidy(); ps.text=am; if(ps.opening){ ps.opening.msg=am; saveOpening(); } reoffer(text, ps, 'Changed. '); return true; }
    const ad=!CANCEL_RE.test(text) && !sendYes(text,ps) && text.match(ADD_RE);
    if(ad && ad[1].split(/\s+/).length>=2){ tidy(); ps.text=ps.text.replace(/[\s.]+$/,'')+'. '+capFirst(ad[1].trim()); if(ps.opening){ ps.opening.msg=ps.text; saveOpening(); } reoffer(text, ps, 'Added. '); return true; }
    if(CANCEL_RE.test(text)){ tidy(); closeRows(); if(ps.opening){ ps.opening.msg=''; saveOpening(); } localReply(text,'Understood. Nothing was sent.'); return true; }
    if(sendYes(text,ps)){ tidy(); await deliver(ps,text); return true; }
    // The rest of a sentence you paused in, said straight after his question: it joins the message, which is read back again.
    if(turnInfo.voice && ps.at && Date.now()-ps.at<9000 && !STANDS_ALONE_RE.test(text.replace(/’/g,"'")) && !REPLY_RE.test(text) && !/\?\s*$/.test(text) && text.trim().split(/\s+/).length>=2){
      tidy(); ps.text=ps.text.replace(/[\s.]+$/,'')+' '+text.trim(); if(ps.opening){ ps.opening.msg=ps.text; saveOpening(); } reoffer(text, ps, ''); return true; }
    // Anything else: the message is kept (not sent), and offered again once that has been dealt with (parkSend).
    parkSend(ps); }
  if(pendingPick){ const pp=pendingPick; pendingPick=null;      // "which one?": say which, or say no
    if(CANCEL_RE.test(text)){ tidy(); closeRows(); localReply(text,'Understood. Nothing was sent.'); return true; }
    const i=pickIndex(text,pp.cands);
    if(i>=0){ tidy(); closeRows(); showUser(text); pp.choose(i); return true; }
    closeRows(); }
  if(pendingStart){ const ps=pendingStart; pendingStart=null;
    if(CANCEL_RE.test(text)){ tidy(); closeRows(); queuedTell=null; localReply(text,ps.nothing||'Understood. Nothing was started.'); return true; }
    if(says(START_YES,text)){ tidy(); await openSession(ps,text); return true; }
    closeRows(); }
  if(pendingAccess){ const pa=pendingAccess; pendingAccess=null;
    if(CANCEL_RE.test(text)){ tidy(); closeRows(); if(pa.look) declineLook(pa.path); localReply(text,'Understood. I’ll leave that folder closed.'); return true; }
    if(says(YES_RE,text)){ tidy(); await grantAndRead(pa,text); return true; }
    closeRows(); }
  if(pendingDo){ const pd=pendingDo; pendingDo=null;            // ux8: one of his questions about an action
    if(CANCEL_RE.test(text)){ tidy(); closeRows(); localReply(text,'Understood. I’ve left it.'); return true; }
    if(says(YES_RE,text)){ tidy(); closeRows(); await doNow(pd,text); return true; }
    closeRows(); }
  // "No, wait, cancel" after your yes, or with the question switched off: a message that is waiting for its window
  // to link is called back, and he says what is true. A bare "no" counts only just after he spoke of it.
  if(CANCEL_RE.test(text) && !pendingAnswer){ const st=opening&&!opening.done?opening:null, waits=!!(st&&((st.msg&&st.confirmed)||st.more.length)), firm=CANCEL_FIRM.test(text);
    if((waits||queuedTell) && (firm || (st&&Date.now()-(st.saidAt||0)<20000))){ tidy(); const nm=st?st.name:queuedTell.name;
      logFact(`The message for ${nm} was NOT sent: the user called it back before it went.`);
      if(st){ st.msg=''; st.more=[]; st.confirmed=false; saveOpening(); } queuedTell=null;
      localReply(text, st?`Understood. Nothing was sent. ${nm}’s window is still opening.`:'Understood. I’ve let that message go. Nothing was sent.'); return true; }
    if(st && !waits && firm && Date.now()-st.t<20000){ tidy(); localReply(text,`${st.name}’s window is already opening, and I can’t call it back. Nothing was sent to it.`); return true; }
    if(lastSent && Date.now()-lastSent.t<10000){ tidy(); const nm=lastSent.name; lastSent=null; localReply(text,`It has already gone to ${nm}.`); return true; } }
  if(pendingAnswer){ const pa=pendingAnswer;      // a project is asking
    if(LATER_RE.test(text)){ tidy(); dropAnswer(true); return true; }       // it stays on the board, and he says no more
    const other=BRIEF_RE.test(text)||START_RE.test(text)||RESUME_RE.test(text)||REMEMBER_RE.test(text)||FORGET_RE.test(text)||(/^(?:what|why|how|which|who|where|when)\b/i.test(text)&&/\?\s*$/.test(text));
    dropAnswer(true);
    // You pressed ANSWER: this is the answer. He raised it himself: only what reads as a reply is one; the rest is an ordinary request.
    if(!other && (pa.chosen || REPLY_RE.test(text))){ tidy(); if(await answerProject(pa,text)) return true; } }
  // ux8: the project in focus, taking something down, carry on, voice, clear.
  if(FOCUS_OFF_RE.test(text)){ tidy(); const was=focusP; dropFocus(); localReply(text, was?`Understood. ${was.name} is no longer in focus.`:'Understood. Nothing is in focus.'); return true; }
  if((m=text.match(FOCUS_RE))){ const n=namedProject(m[1]); if(n && !n.many){ tidy(); setFocus(n.name, n.folder); localReply(text, `${n.name} it is.`); return true; } }
  if((m=text.match(DICTATE_RE))){ const n=m[1]?namedProject(m[1]):null;
    if(m[1] && !(n&&!n.many)){ tidy(); localReply(text, `I can’t find a project called “${m[1]}”.`); return true; }
    const f=n||liveFocus(); tidy(); startCompose(f?f.name:'', f?f.folder:'', text); return true; }
  if(!BR && (m=text.match(TELL_IT_RE)) && liveFocus()){ const f=focusP; f.t=Date.now(); tidy();
    if(await tellCommand(text, f.name, capFirst(m[1].trim()), false, null, text, turnInfo)) return true; }      // straight; "Sent to X." names the project
  if(CARRY_RE.test(text) && cutOff && Date.now()-cutAt<60000){ tidy(); showUser(text); carryOn(); return true; }
  if(VOICE_OFF_RE.test(text)){ tidy(); voiceTo(false, text); return true; }
  if(VOICE_ON_RE.test(text)){ tidy(); voiceTo(true, text); return true; }
  if(CLEAR_RE.test(text)){ tidy(); askDo('clear', [], text); return true; }
  // "Ask before sending to a session", switched by voice. Off only on a turn he heard cleanly; otherwise he asks.
  if(ASK_ON_RE.test(text)){ tidy(); setAskSend(true,text); return true; }
  if(ASK_OFF_RE.test(text)){ tidy(); if(cleanTurn(turnInfo)) setAskSend(false,text); else { localReply(text,'Stop asking before I send to a session?'); pendingAskOff={until:Date.now()+60000}; } return true; }
  if(!BR && TELL_RE.test(text) && await tellCommand(text)){ tidy(); return true; }
  if(!BR && (START_RE.test(text)||RESUME_RE.test(text)) && await startCommand(text)){ tidy(); return true; }
  if(!BR && (m=text.match(REMEMBER_RE)) && !/^(?:when|what|how|why|where|who|if|the time)\b/i.test(m[1]) && !/\?\s*$/.test(text)){ tidy();
    const d=await postNote({text:m[1]}); localReply(text, d?pick(['Noted. I’ll remember that.','Understood — I’ll keep that in mind.','I’ll remember that, '+sir()+'.']):'I couldn’t save that just now — my server didn’t answer.'); return true; }
  if(!BR && (m=text.match(FORGET_RE))){ tidy(); const d=await postNote({forget_match:m[1]});
    localReply(text, d&&d.removed?`Forgotten. I had noted: “${d.removed}”.`:'I don’t have a note like that. Everything I remember is listed in Settings, under Advanced.'); return true; }
  if(BRIEF_RE.test(text)){ tidy(); if(!modelUp){ showToast('The model isn’t ready yet — one moment.','crit'); return true; }
    if(busy||speaking||ttsBusy) stop(); addMsg('user',text); history.push({role:'user',content:text,t:Date.now()}); saveHistory(); hideChips(); briefing(false); return true; }
  return false; }

