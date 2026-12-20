import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
# Review fixes to interface\ui\index.html (2026-12-14). Each replacement must match exactly once.
import io
import sys

P = r"D:\LUKE\interface\ui\index.html"
s = io.open(P, encoding="utf-8", newline="").read()
n_done = 0


def rep(old, new):
    global s, n_done
    if s.count(old) != 1:
        sys.exit("patch_page3: expected one match, found %d for:\n%s" % (s.count(old), old[:200]))
    s = s.replace(old, new)
    n_done += 1


# ---- Settings: plain wording -------------------------------------------------------------------------------------
rep(r'''<label>How long he waits after you stop</label><select id="s-endwait"><option value="quick">Quick — 0.77 s (recommended)</option><option value="patient">Patient — 1.0 s</option></select></div>''',
    r'''<label>Pause before he answers</label><select id="s-endwait"><option value="quick">Quick — answers sooner (recommended)</option><option value="patient">Patient — waits if you pause to think</option></select><div class="rangeends"><span>how long a silence ends your turn</span></div></div>''')
rep(r'''utterance is the setting "How long he waits after you stop": Quick''', r'''utterance is the setting "Pause before he answers": Quick''')
rep(r'''o.textContent=v.replace(/^en_[A-Z]+-/,'').replace('-',' · ');''', r'''o.textContent=voiceLabel(v);''')
rep(r'''async function loadVoices(){''', r'''// A blend of two stock voices is shown by the two names, not by its file name.
function voiceLabel(v){ const b=String(v).match(/^kokoro-([a-z]+)\+([a-z]+) \((\w+) blend\)$/i), cap=x=>x.charAt(0).toUpperCase()+x.slice(1);
  return b ? cap(b[1])+' and '+cap(b[2])+' ('+b[3]+')' : String(v).replace(/^en_[A-Z]+-/,'').replace('-',' · '); }
async function loadVoices(){''')

# ---- forSpeech: a leading number goes only when it is a list mark -------------------------------------------------
rep(r'''function forSpeech(t){ t=t.replace(/\bMr\.(?=\s)/g,'Mister')''',
    r'''// "1." or "2)" at the start of a line is a list mark when the count runs on: 1 always, N when a line before it starts
// with N-1. A lone "42." is the answer and is said. whole = the reply so far, when t is only a piece of it.
function listMark(n, whole){ const at=k=>new RegExp('(?:^|\\n)[ \\t]*'+k+'[.)][ \\t]+\\S').test(whole); return at(n) && (n===1 || at(n-1)); }
function forSpeech(t, whole){ t=t.replace(/\bMr\.(?=\s)/g,'Mister')''')
rep(r'''.replace(/^\s*(?:[-*•]|\d{1,2}[.)])\s+/gm,'').replace(/([^\s.,;:!?])[ \t]*\n+/g,'$1. ');''',
    r'''.replace(/^\s*[-*•]\s+/gm,'').replace(/^(\s*)(\d{1,2})[.)][ \t]+(?=\S)/gm,(m,_g,n)=>listMark(+n,whole||t)?'':m).replace(/([^\s.,;:!?])[ \t]*\n+/g,'$1. ');''')
rep(r'''      const t=forSpeech(pend); if(t.length>=(first?16:24)){ enqueueTTS(t); pend=''; first=false; } }
    if(final){ pend+=rest; spoken=acc.length; const t=forSpeech(pend); if(t) enqueueTTS(t); pend=''; } } };''',
    r'''      const t=forSpeech(pend,acc); if(t.length>=(first?16:24)){ enqueueTTS(t); pend=''; first=false; } }
    if(final){ pend+=rest; spoken=acc.length; const t=forSpeech(pend,acc); if(t) enqueueTTS(t); pend=''; } } };''')

# ---- the first piece of a reply keeps a slightly longer lead-in ---------------------------------------------------
rep(r'''if(SPEECH.cancel){ body.page=PAGE_ID.slice(0,40); body.gen=gen; }''',
    r'''if(SPEECH.cancel){ body.page=PAGE_ID.slice(0,40); body.gen=gen; }
  if(!ttsBusy && !ttsQueue.length) body.first=true;          // the first piece after silence: his server leaves a little more quiet before it''')

# ---- yes lists ------------------------------------------------------------------------------------------------------
rep(r'''const SEND_YES=/^(?=.*\b(?:yes|yeah|yep|yup|ok|okay|sure|send|go ahead|do it|confirm|confirmed)\b)(?:(?:yes|yeah|yep|yup|ok(?:ay)?|sure|please|send(?: it| that)?(?: now| on| over)?|go ahead|do it|confirm(?:ed)?|luke|thanks|thank you)[\s,.!]*){1,4}$/i;''',
    r'''const SEND_YES=/^(?=.*\b(?:yes|yeah|yep|yup|ok|okay|sure|send|go ahead|do it|confirm|confirmed|correct|that[’']?s right)\b)(?:(?:yes|yeah|yep|yup|ok(?:ay)?|sure thing|sure|please|send(?: it| that)?(?: now| on| over)?|go ahead|do it|confirm(?:ed)?|correct|that[’']?s right|luke|thanks|thank you)[\s,.!]*){1,4}$/i;''')

# ---- carry on: a way back after he was cut off by a sound that was not a request -------------------------------------
rep(r'''function stop(){ if(currentAbort){ try{currentAbort.abort()}catch(_){} } ttsReset();''',
    r'''// He was cut off by a short sound that was not a request (a word to someone else in the room): what he had not yet said
// is kept for ten seconds behind one small control. Nothing is said about it, and a real turn clears it.
let cutOff='', cutTimer=null;
function keepCut(){ cutOff=''; if(!(speaking||ttsBusy)) return;
  const rest=[nowSaying.text].concat(ttsQueue.filter(q=>q.gen===ttsGen).map(q=>q.text)).filter(Boolean).join(' ').trim(); if(rest.length>=12) cutOff=rest; }
function dropCarryOn(){ clearTimeout(cutTimer); const b=$('carryOn'); if(b) b.remove(); }
function offerCarryOn(){ dropCarryOn(); if(!cutOff) return; const b=document.createElement('span'); b.id='carryOn'; b.className='askbtn'; b.textContent='▸ carry on';
  b.title='He says the rest of what he was saying'; b.style.cssText='display:inline-block;padding:5px 10px;margin:0 0 6px;font-size:10px';
  b.onclick=()=>{ const t=cutOff; cutOff=''; dropCarryOn(); if(t && !busy && !speaking && !ttsBusy){ followUntil=0; replied=true; if(S.voiceOn) speak(t); updateMic(); } };
  $('heard').after(b); cutTimer=setTimeout(dropCarryOn,10000); }
function stop(){ if(currentAbort){ try{currentAbort.abort()}catch(_){} } ttsReset();''')
rep(r'''  ttsReset(); followUntil=0; armed=false;                        // a new prompt cuts off whatever he was still saying''',
    r'''  ttsReset(); followUntil=0; armed=false; cutOff=''; dropCarryOn();   // a new prompt cuts off whatever he was still saying''')
rep(r'''function localReply(userText, reply, unasked){ if(busy||speaking||ttsBusy) stop();''',
    r'''function localReply(userText, reply, unasked){ if(busy||speaking||ttsBusy) stop(); cutOff=''; dropCarryOn();''')

# ---- capture over his voice ---------------------------------------------------------------------------------------------
rep(r'''let vad=null, sttQueue=Promise.resolve(), vadPaused=false;''',
    r'''let vad=null, sttQueue=Promise.resolve(), vadPaused=false, sttPending=0;
const BARGE_LEAD=10;        // blocks kept before a sound that starts over his voice (0.32 s), so the first word of an interruption is not cut''')
rep(r'''vad.utt=vad.barge?vad.pre.slice(-5):vad.pre.slice();''', r'''vad.utt=vad.barge?vad.pre.slice(-BARGE_LEAD):vad.pre.slice();''')
rep(r'''keep the lead-in so the first consonant is not lost; over his voice keep less, so his last word is not mixed into yours''',
    r'''keep the lead-in so the first consonant is not lost; over his voice keep less (his own last words are taken off the transcript: dropHisLead)''')
rep(r'''    if(voiced>=(barge?8:VAD.minVoiced)) sttQueue=sttQueue.then(()=>transcribeUtterance(utt,barge,voiced,talk,began)).catch(()=>{});''',
    r'''    // over his voice 5 loud blocks are enough to be looked at, but under 8 only his name or the answer to a question is taken (transcribeUtterance)
    if(voiced>=VAD.minVoiced){ sttPending++; sttQueue=sttQueue.then(()=>transcribeUtterance(utt,barge,voiced,talk,began)).catch(()=>{}).then(()=>{ sttPending--; }); }''')

# ---- orderOverHim -----------------------------------------------------------------------------------------------------------
rep(r'''// Said over him, however briefly, these are orders and not "be quiet": anything addressed to him by name, something he
// does himself (sleep, a briefing, a mode, a session), or the reply to a question of his that is open.
const NOISE_RE=/^(?:(?:h+m+|m+h*m+|u+h+|u+m+|e+r+m*|a+h+|o+h+|oo+h*|huh|eh|ha+|a+ha+|phew|ugh|whoa|wow|sorry|i'?m sorry|excuse me|bless you|you|the|a|i|and|so|oh no)[\s,.!?…-]*){1,3}$/i;''',
    r'''// Said over him, however briefly, these are orders and not "be quiet": anything addressed to him by name, a "no" to a
// question of his that is open, the reply to a project's question, or a short answer to a question he is asking now.
// Without his name, over his own voice, a "yes" never sends, starts or allows anything (it could be a television, or
// the end of his own question heard back): he stops, the question stays open, and the yes has to be said in quiet.
// Sleep, a briefing, a mode and a session need his name when said over him.
const NOISE_RE=/^(?:(?:h+m+|m+h*m+|u+h+|u+m+|e+r+m*|a+h+|o+h+|oo+h*|huh|eh|ha+|a+ha+|phew|ugh|whoa|wow|excuse me|bless you|you|the|a|i|and|so|oh no)[\s,.!?…-]*){1,3}$/i;
const ENDS_ASKING=/\?["”’')\]]*\s*$/;
const askedNow=()=>ENDS_ASKING.test(nowSaying.text||'') || ENDS_ASKING.test(echoText||'');     // he is asking something, or has just asked it''')
rep(r'''  if(said!==null && squash(body).length>=2) return true;
  if(SLEEP_RE.test(body)||BRIEF_RE.test(body)||(CFG&&CFG.modes&&MODE_RE.test(body))||START_RE.test(body)||RESUME_RE.test(body)) return true;
  if(QUIET_RE.test(body)) return false;
  const no=CANCEL_RE.test(body);
  return !!((pendingSend && (no||SEND_YES.test(body))) || (pendingStart && (no||says(START_YES,body))) || (pendingAccess && (no||says(YES_RE,body)))
    || (pendingAnswer && (no||LATER_RE.test(body)||REPLY_RE.test(body)))); }''',
    r'''  if(said!==null && squash(body).length>=2) return true;
  if(QUIET_RE.test(body)) return false;
  const no=CANCEL_RE.test(body), confirm=pendingSend||pendingStart||pendingAccess;
  if(confirm) return no;                                     // only a "no" without his name; a yes is held (transcribeUtterance)
  if(pendingAnswer) return !!(no||LATER_RE.test(body)||REPLY_RE.test(body));
  return askedNow() && REPLY_RE.test(body) && heardWords(body).length<=4; }     // "yes" to a question the model worded: a new turn, to the model only
// His own last words, caught in the lead-in of your interruption, are taken off the front of the transcript.
function dropHisLead(text){ const J=justSaid().slice(-4), parts=String(text).trim().split(/\s+/); if(!J.length) return text;
  for(let k=Math.min(3,parts.length-1,J.length);k>=1;k--){ const W=heardWords(parts.slice(0,k).join(' '));
    if(W.length && W.join(' ')===J.slice(-W.length).join(' ')) return parts.slice(k).join(' '); }
  return text; }
// A request that stops where a request cannot ("…the temperature of the", "remember that the dentist"): you may have paused to think.
const DANGLING_RE=/\b(?:the|a|an|of|to|for|and|or|but|that|in|on|at|with|my|your|his|her|their|our|is|are|was|from|by|about|if|because|so|then|into|than)[\s,.…]*$/i;
function unfinished(text){ const named=afterName(text,false), body=(named!==null?named:text).trim(); if(!body || ENDS_ASKING.test(body)) return false;
  return DANGLING_RE.test(body) || (REMEMBER_RE.test(body) && !pendingSend && !pendingStart && !pendingAccess); }
// The first half is held while you finish; if nothing follows it is handled as it stands.
let heldHalf=null, halfTimer=null;
function takeHalf(){ const h=heldHalf; heldHalf=null; clearInterval(halfTimer); return h; }
function flushHalf(){ const h=takeHalf(); if(h) handleHeard(h.text,h.open); }
function holdHalf(h){ heldHalf=h; $('heard').textContent='▸ '+h.text+' …'; clearInterval(halfTimer);
  halfTimer=setInterval(()=>{ if(!heldHalf){ clearInterval(halfTimer); return; } if(!(vad&&vad.utt) && !sttPending) flushHalf(); },400); }
const TO_SLEEP_RE=/^(?:please\s+)?(?:(?:go|goes|going|gone|got)(?: back)? to sleep|go to standby|sleep now)[\s.!]*$/i;   // "Luke, go to sleep" heard without its first word''')

# ---- transcribeUtterance ----------------------------------------------------------------------------------------------------
rep(r'''  const carried=!barge && !!began && !!lastTurn''', r'''  const carried=!barge && utt.length<=190 && !!began && !!lastTurn''')     # under about 6 s; longer speech goes through the usual name check
rep(r'''  const open=barge || armed || talk || Date.now()<followUntil || carried;     // no name needed: you interrupted him, or you are answering him''',
    r'''  const half=barge?null:takeHalf();                          // the first half of a request, held because it stopped mid-sentence
  const open=barge || armed || talk || Date.now()<followUntil || carried || !!half;     // no name needed: you interrupted him, or you are answering him''')
rep(r'''    const text=await whisper(utt); resolveAlert('stt');
    if(barge){''', r'''    let text=await whisper(utt); resolveAlert('stt');
    if(barge){''')
rep(r'''      const said=afterName(text,true); const body=(said!==null?said:text).trim().replace(/’/g,"'");
      const order=orderOverHim(said, body);
      if((voicedBlocks||0)<25 && !STOP_RE.test(body) && !order){
        if(said===null && NOISE_RE.test(body)){ ttsRelease(); return; }
        if(said===null && !audible && busy && !greeting && lastTurn && lastTurn.voice && Date.now()-lastTurn.t<12000 && squash(body).length>=2 && !CANCEL_RE.test(body)){ handleHeard(text,true); return; }
        stop(); followUntil=Date.now()+8000; setTimeout(updateMic,8100); updateMic(); return; }
      handleHeard(text,true,order); return; }              // it was you: he yields, and your words are the new prompt''',
    r'''      // What decides is what was heard, not how many loud blocks were counted: three words or more that are not his own
      // are a request and are kept (a quiet "what time is it" used to be thrown away). One or two words still only quieten him.
      if(audible) text=dropHisLead(text);
      const said=afterName(text,true); const body=(said!==null?said:text).trim().replace(/’/g,"'");
      const order=orderOverHim(said, body), v=voicedBlocks||0;
      if(v<8 && said===null && !order){ ttsRelease(); return; }   // under a quarter of a second: only his name or an answer to his question is taken from so little
      const yes=said===null && !CANCEL_RE.test(body) && !!((pendingSend&&SEND_YES.test(body))||(pendingStart&&says(START_YES,body))||(pendingAccess&&says(YES_RE,body)));
      const guarded=yes || (said===null && !!(CFG&&CFG.modes) && MODE_RE.test(body));      // never carried out without his name over his voice
      const spoke=utt.length-VAD.endBlocks-BARGE_LEAD, W=heardWords(body).length;
      const sentence=!guarded && !QUIET_RE.test(body) && !NOISE_RE.test(body) && !(audible && soundsLikeHim(body))
        && ((W>=3 && spoke>=16) || (W===2 && spoke>=19 && /^(?:what|which|who|where|when|why|how|and|no|not|but)\b/i.test(body)));
      if(guarded || (v<25 && !STOP_RE.test(body) && !order && !sentence)){
        if(!guarded && said===null && NOISE_RE.test(body)){ ttsRelease(); return; }
        if(!guarded && said===null && !audible && busy && !greeting && lastTurn && lastTurn.voice && Date.now()-lastTurn.t<12000 && squash(body).length>=2 && !CANCEL_RE.test(body)){ handleHeard(text,true); return; }
        // A question he raised unasked never opens listening without his name, and being interrupted does not change that.
        const mayFollow=replied||busy||!(pendingSend||pendingStart||pendingAccess);
        keepCut(); stop(); if(mayFollow){ followUntil=Date.now()+8000; setTimeout(updateMic,8100); } updateMic();
        if(yes) $('heard').textContent='● I was still talking — go ahead'; else offerCarryOn(); return; }
      handleHeard(text,true,order); return; }              // it was you: he yields, and your words are the new prompt''')
rep(r'''    if(!text){ updateMic(); return; }
    if(open || startsWithWake(text)) handleHeard(text, open, carried && afterName(text,true)!==null);
    else { $('heard').textContent='Start with “Luke” — I heard: “'+text+'”'; clearTimeout(hintTimer); hintTimer=setTimeout(()=>{ if(!busy&&!speaking) updateMic(); },4000); }
  }catch(e){ if(barge) ttsRelease(); else updateMic();''',
    r'''    let wasOpen=open;
    if(half){ text=text?half.text+' '+text:half.text; wasOpen=half.open; }
    if(!text){ updateMic(); return; }
    if(wasOpen || startsWithWake(text)){
      // He waits a moment longer when the words stop mid-sentence; if you have carried on, the halves are joined before anything is done.
      if(!talk && !carried && unfinished(text)){ await new Promise(r=>setTimeout(r,600));
        if((vad && vad.utt && !vad.barge) || sttPending>1){ holdHalf({text, open:wasOpen}); return; } }
      handleHeard(text, wasOpen, !half && carried && afterName(text,true)!==null, carried); }
    else if(TO_SLEEP_RE.test(text.trim()) && utt.length<=VAD.preroll+VAD.endBlocks+70) handleHeard('Luke, '+text.trim(), false);   // his name was lost from the front of "go to sleep": he rests, and one phrase wakes him
    else { $('heard').textContent='“'+text+'” — I didn’t hear my name'; clearTimeout(hintTimer); hintTimer=setTimeout(()=>{ if(!busy&&!speaking) updateMic(); },4000); }
  }catch(e){ if(half) handleHeard(half.text, half.open); if(barge) ttsRelease(); else updateMic();''')

rep(r'''(armed||Date.now()<followUntil)?'● Listening — go ahead':'Say “Luke, …” and your request')''',
    r'''(armed||Date.now()<followUntil)?'● Listening — go ahead':'Listening for “Luke”')''')

# ---- handleHeard: what is joined to the request before it ------------------------------------------------------------------
rep(r'''// fresh = an order said over him: a turn of its own, never joined to the request he was answering.
function handleHeard(t, open, fresh){ if(!t) return;''',
    r'''// fresh = an order said over him: a turn of its own, never joined to the request he was answering.
// carried = it began before he had started on the first half: always joined.
// Otherwise words said within a few seconds are joined only when they do not make a request by themselves ("graphics
// card", "no, the other one"); a new question ("what time is my first meeting?") is sent alone.
const STANDS_ALONE_RE=/^(?:what|what's|whats|when|where|who|whose|why|how|which|is|are|was|were|am|can|could|would|will|do|does|did|should|shall|have|has|tell|show|open|start|give|read|check|find|list|set|play|remember|brief|go|switch|stop|send|look|run|make|turn|put|write|search|explain|summari[sz]e|describe|help|please|let's)\b/i;
const JOINS_RE=/^(?:no|not|nope|i meant?|actually|sorry|or|and|but|also|plus|rather|instead)\b/i;
function handleHeard(t, open, fresh, carried){ if(!t) return;''')
rep(r'''  const more = !fresh && rest && (busy||talking) && lastTurn && lastTurn.voice && Date.now()-lastTurn.t<(talking?7000:12000);   // …or he had only just begun to answer''',
    r'''  const more = !fresh && rest && (busy||talking) && lastTurn && lastTurn.voice && Date.now()-lastTurn.t<(talking?7000:12000)   // …or he had only just begun to answer
    && (carried || DANGLING_RE.test(lastTurn.text) || JOINS_RE.test(rest.replace(/’/g,"'")) || !STANDS_ALONE_RE.test(rest.replace(/’/g,"'")));''')

io.open(P, "w", encoding="utf-8", newline="").write(s)
print("patch_page3: %d replacements applied" % n_done)
