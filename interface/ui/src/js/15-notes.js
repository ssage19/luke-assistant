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
  askStamp(true);                                                 // the question that was open keeps the line that asked it (25-ux8.js)
  if(!sir() && typeof reply==='string') reply=reply.replace(/,\s+(?=[.!?])/g,'');   // no name yet: "Here, ." -> "Here."
  if(userText && !synthTurn){ addMsg('user',userText); history.push({role:'user',content:userText,t:Date.now()}); }
  const bodyEl=addMsg('assistant',reply); history.push({role:'assistant',content:reply,t:Date.now()}); saveHistory(); hideChips(); askStamp();
  replied=!unasked; if(S.voiceOn) speak(spokenAs||reply); else ttsDone(); return bodyEl; }
// Requests the HUD handles itself. Returns true when the text was one of them.
async function localCommand(text){ const tidy=()=>{ const ta=$('in'); ta.value=''; autoGrow(); $('heard').textContent=''; closeAlerts(); }; let m;
  if(ONB.step){ tidy(); await onboardTake(text); return true; }     // the first-run questions (36-onboarding.js)
  if(compose){ tidy(); await composeTake(text); return true; }      // ux8: he is taking something down
  if(pendingFor){ const pf=pendingFor, no=saysNo(text,{kind:'send',o:{name:'',text:pf.text}}); pendingFor=null;          // "Who is that for?"
    if(no==='no'){ tidy(); localReply(text,'Understood. Nothing was sent.'); return true; }
    const n=no?null:namedProject(text); if(n && !n.many){ tidy(); if(await tellCommand(text, n.name, capFirst(pf.text), false, null, '', {voice:true, fixed:true, barge:false, named:true, t:Date.now()})) return true; }
    addQuiet('Left unsent: “'+quote(pf.text)+'”'); }
  // A question of his that is waiting comes first: what your words are to it (askAnswer, 25-ux8.js). A no before any yes.
  const BR=S.brain!==false; let x0=askOpen(), ans=x0?askAnswer(text,x0):'', refused=false;
  if(ans==='yes' && turnInfo.voice && turnInfo.barge && !turnInfo.named && !synthTurn){      // over his voice, without his name: no yes, in whatever words
    tidy(); if(replied) followUntil=Date.now()+8000; heardNote='● I was still talking — go ahead'; noteUntil=Date.now()+6000; setTimeout(updateMic,6100); updateMic(); $('heard').textContent=heardNote; return true; }
  // ux8: "read that back", "no, say … instead", "also …" keep the message; only a no lets it go.
  const mine=!!x0&&x0.kind==='send'&&(!ans||ans==='more'), am=mine?amendOf(text,x0.o):null, back=mine&&READBACK_RE.test(text), atPrompt=!!x0&&(x0.kind==='perm'||x0.kind==='copy');
  if(ans==='more' && !am && !back){ askRefuse(x0); x0=null; ans=''; refused=true; }      // the no is taken, and the whole sentence goes on as any other
  else if(BR && x0 && !ans && !SLEEP_RE.test(text)) return false;                  // brain: a reply in other words is read by Claude against his question
  else if(atPrompt && !ans && says(YES_RE,text)) x0.drop();                        // "ok later" is not a yes to a prompt either: its question lapses, as for any other words
  const forPrompt=!atPrompt?text:ans==='yes'&&!says(YES_RE,text)?'yes':ans==='no'&&!CANCEL_RE.test(text)?'no':text;
  if(await termVoice(forPrompt, tidy)) return true;                // sessions in his window: go to X, allow/deny X's prompt, and its yes
  if(await itemsVoice(text, tidy)) return true;                  // i712: what happened today in X, pop X out, bring X back
  if(SLEEP_RE.test(text)){ tidy(); goToSleep(text); return true; }
  if(x0 && !atPrompt){ const o=x0.o, k=x0.kind, no=ans==='no', yes=ans==='yes';
    if(k==='send'){
      const say=(words,lead)=>{ tidy(); o.text=words; if(o.opening){ o.opening.msg=words; saveOpening(); } reoffer(text, o, lead); return true; }, base=o.text.replace(/[\s.]+$/,'');
      if(back){ tidy(); reoffer(text, o, '', true); return true; }
      if(am) return say(am,'Changed. ');
      const ad=!ans && text.match(ADD_RE); if(ad && ad[1].split(/\s+/).length>=2) return say(base+'. '+capFirst(ad[1].trim()),'Added. ');
      if(no){ tidy(); pendingSend=null; closeRows(); if(o.opening){ o.opening.msg=''; saveOpening(); } localReply(text,'Understood. Nothing was sent.'); return true; }
      if(yes){ tidy(); pendingSend=null; await deliver(o,text); return true; }
      // The rest of a sentence you paused in, said straight after his question: it joins the message, which is read back again.
      if(turnInfo.voice && o.at && Date.now()-o.at<9000 && !STANDS_ALONE_RE.test(text.replace(/’/g,"'")) && !REPLY_RE.test(text) && !/\?\s*$/.test(text) && text.trim().split(/\s+/).length>=2) return say(base+' '+text.trim(),''); }      // anything else: it stands for this one turn (askSettle)
    else{ x0.drop();
      if(k==='askoff'){                                            // his offer to stop asking "Send it?"
        if(no){ tidy(); localReply(text,'Understood. I’ll keep asking.'); return true; }
        if(yes){ tidy(); setAskSend(false,text); return true; } }
      else{ closeRows(); if(no||yes) tidy();
        if(k==='pick'){                                            // "which one?": say which, or say no
          if(no){ localReply(text,'Understood. Nothing was sent.'); return true; }
          if(yes){ showUser(text); o.choose(pickIndex(text,o.cands)); return true; } }
        if(k==='start'){
          if(no){ queuedTell=null; localReply(text,o.nothing||'Understood. Nothing was started.'); return true; }
          if(yes){ await openSession(o,text); return true; } }
        if(k==='access'){
          if(no){ if(o.look) declineLook(o.path); localReply(text,'Understood. I’ll leave that folder closed.'); return true; }
          if(yes){ await grantAndRead(o,text); return true; } }
        if(k==='do'){                                              // ux8: one of his questions about an action
          if(no){ localReply(text,'Understood. I’ve left it.'); return true; }
          if(yes){ await doNow(o,text); return true; } } } } }
  // "No, wait, cancel" after your yes, or with the question switched off: a message that is waiting for its window
  // to link is called back, and he says what is true. A bare "no" counts only just after he spoke of it. "Stop Heron
  // Yard" is not about a message for another project, nor "stop the music" about any; what follows a no goes on as an ordinary turn.
  if(!refused && !pendingAnswer){ const st=opening&&!opening.done?opening:null, waits=!!(st&&((st.msg&&st.confirmed)||st.more.length)), firm=CANCEL_FIRM.test(text), nm=st?st.name:queuedTell?queuedTell.name:lastSent?lastSent.name:'';
    const no=nm?saysNo(text,{kind:'send',o:{name:nm,text:''}}):'', p=no==='more'?namedProject(text):null, about=no==='no' || (no==='more' && (p?squash(p.name)===squash(nm):/\b(?:it|that|them|message|send)\b/i.test(text) && !/\?\s*$/.test(text)));
    if(about && (waits||queuedTell) && (firm || (st&&Date.now()-(st.saidAt||0)<20000))){
      logFact(`The message for ${nm} was NOT sent: the user called it back before it went.`);
      if(st){ st.msg=''; st.more=[]; st.confirmed=false; saveOpening(); } queuedTell=null;
      if(no==='no'){ tidy(); localReply(text, st?`Understood. Nothing was sent. ${nm}’s window is still opening.`:'Understood. I’ve let that message go. Nothing was sent.'); return true; }
      addQuiet(`Left unsent: the message for ${nm}.`); }
    else if(no==='no' && st && !waits && firm && Date.now()-st.t<20000){ tidy(); localReply(text,`${st.name}’s window is already opening, and I can’t call it back. Nothing was sent to it.`); return true; }
    else if(no==='no' && lastSent && Date.now()-lastSent.t<10000){ tidy(); const to=lastSent.name; lastSent=null; localReply(text,`It has already gone to ${to}.`); return true; } }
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

