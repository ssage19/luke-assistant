// ---------- microphone ----------
// Two engines. LOCAL (default): the page captures audio, cuts it into utterances, and Whisper running on
// this machine turns each one into text — nothing leaves the PC. BROWSER: the browser's own speech
// service, which sends audio to the browser vendor; used only when the user chose it (S.stt), never instead of the other.
let armed=false, armTimer=null, micActive=false, micEngine='', hintTimer=null;
let micStream=null, micCtx=null, micAnalyser=null, micFreq=null;
function useLocal(){ return S.stt!=='browser' && CFG && CFG.stt && CFG.stt.local && navigator.mediaDevices && window.AudioWorkletNode; }

// ----- LOCAL engine: capture → find speech → /transcribe
// One block = 32 ms; 5 loud blocks let a lone "Luke" through. preroll 24 keeps 0.67 s before the first loud sound, so a soft
// "Luke" is not cut off (his server removes the repeated name that a long lead-in used to cause). The wait that ends an
// utterance is the setting "Pause before he answers": Quick 24 blocks (0.77 s), Patient 32 (1.02 s). Not lower:
// at 0.64 s most half-second pauses split a sentence in two.
// The bar, the lead-in and the bar while he talks are settings (S.micBar, S.leadIn, S.talkBar) that only "Tune to my voice"
// changes; anything but a known value reads as today's default (0.008, 24 blocks, 0.03).
const TUNE_OK={bars:[0.004,0.006,0.008,0.012], leads:[24,36,48], ends:['quick','patient','slow'], talks:[0.03,0.045,0.06,0.09], models:['base.en','small.en']};
const VAD={ block:512, rate:16000, startBlocks:3, maxBlocks:625, minVoiced:5,
  get preroll(){ return TUNE_OK.leads.includes(S.leadIn)?S.leadIn:24; },
  get bar(){ return TUNE_OK.bars.includes(S.micBar)?S.micBar:0.008; },
  get talkBar(){ return TUNE_OK.talks.includes(S.talkBar)?S.talkBar:0.03; },
  get endBlocks(){ if(compose) return COMPOSE_END_BLOCKS; return S.endWait==='patient'?32:S.endWait==='slow'?44:24; } };      // ux8: 2.5 s while he takes something down
const CAP_WORKLET='/cap-worklet.js';      // a file, not a blob: URL, so the page's script-src stays 'self' (luke_csp.py)
let vad=null, sttQueue=Promise.resolve(), vadPaused=false, sttPending=0;
const BARGE_LEAD=10;        // blocks kept before a sound that starts over his voice (0.32 s), so the first word of an interruption is not cut
function vadReset(){ vad={pre:[], utt:null, voiced:0, run:0, quiet:0, floor:0.004}; }
// Called every 32 ms. Starts an utterance after ~100 ms of sound above the room's noise level (keeping the
// 670 ms before it, so a soft "Luke" is not cut off) and ends it after the chosen wait (VAD.endBlocks).
function vadFeed(block){
  if(!vad) vadReset();
  let sum=0; for(let i=0;i<block.length;i++) sum+=block[i]*block[i];
  const rms=Math.sqrt(sum/block.length);
  const hisVoice=(speaking||ttsBusy) && !ttsHeld;          // he is audibly talking right now
  const base=Math.max(VAD.bar, vad.floor*3.2), loud=rms>(hisVoice?Math.max(VAD.talkBar,base*2.2):base);   // a higher bar while his voice is in the room
  if(!hisVoice) vad.floor = loud ? vad.floor*0.999+rms*0.001 : vad.floor*0.95+rms*0.05;          // follow the room, but never learn his voice as "noise"
  if(!vad.utt){
    if(vadPaused){ vad.pre.length=0; vad.run=0; return; }
    vad.pre.push(block); if(vad.pre.length>VAD.preroll) vad.pre.shift();
    vad.run = loud ? vad.run+1 : 0;
    if(vad.run>=VAD.startBlocks){   // ~100 ms of sound; while he talks the bar for "sound" is higher instead
      vad.barge=speaking||ttsBusy||busy; vad.talk=Date.now()<talkUntil; vad.t0=Date.now();                   // you started talking over him, or while he was still thinking
      vad.utt=vad.barge?vad.pre.slice(-BARGE_LEAD):vad.pre.slice(); vad.pre=[]; vad.voiced=vad.run; vad.quiet=0; vad.run=0;   // keep the lead-in so the first consonant is not lost; over his voice keep less (his own last words are taken off the transcript: dropHisLead)
      if(vad.barge) ttsHold(); else $('heard').textContent='● hearing you…'; }
    return; }
  vad.utt.push(block); if(loud){ vad.voiced++; vad.quiet=0; } else vad.quiet++;
  if(vad.quiet>=VAD.endBlocks || vad.utt.length>=VAD.maxBlocks){ const utt=vad.utt, voiced=vad.voiced, barge=vad.barge, talk=!!vad.talk||Date.now()<talkUntil, began=vad.t0||0; vad.utt=null; vad.voiced=0; vad.quiet=0; vad.barge=false; vad.talk=false;
    // over his voice 5 loud blocks are enough to be looked at, but under 8 only his name or the answer to a question is taken (transcribeUtterance)
    if(voiced>=VAD.minVoiced){ sttPending++; sttQueue=sttQueue.then(()=>transcribeUtterance(utt,barge,voiced,talk,began)).catch(()=>{}).then(()=>{ sttPending--; }); }
    else if(barge) ttsRelease(); else if(!speaking) updateMic(); }
}
function wavFrom(blocks){ const n=blocks.length*VAD.block, buf=new ArrayBuffer(44+n*2), v=new DataView(buf);
  const w=(o,t)=>{ for(let i=0;i<t.length;i++) v.setUint8(o+i,t.charCodeAt(i)); };
  w(0,'RIFF'); v.setUint32(4,36+n*2,true); w(8,'WAVE'); w(12,'fmt '); v.setUint32(16,16,true); v.setUint16(20,1,true); v.setUint16(22,1,true);
  v.setUint32(24,VAD.rate,true); v.setUint32(28,VAD.rate*2,true); v.setUint16(32,2,true); v.setUint16(34,16,true); w(36,'data'); v.setUint32(40,n*2,true);
  let o=44; for(const blk of blocks) for(let i=0;i<blk.length;i++,o+=2){ const x=Math.max(-1,Math.min(1,blk[i])); v.setInt16(o, x<0?x*0x8000:x*0x7fff, true); }
  return buf; }
async function whisper(blocks){ const t0=performance.now(), end=speechEndAt&&t0-speechEndAt<5000?speechEndAt:t0; speechEndAt=0;
  try{ return await whisper0(blocks); } finally { heardClock={end, stt0:t0, stt1:performance.now()}; } }
async function whisper0(blocks){ const r=await fetch('/transcribe'+(S.stt==='local-accurate'?'?m='+(S.sttModel==='small.en'?'small.en':'base.en'):''),{method:'POST',headers:{'Content-Type':'audio/wav'},body:wavFrom(blocks)});
  if(!r.ok) throw new Error('transcribe '+r.status); const d=await r.json();
  lastHeard={text:d.text||'', raw:d.raw||'', fixed:Array.isArray(d.fixed)?d.fixed.filter(f=>f&&typeof f.heard==='string'):[], repaired:!!d.repaired, t:Date.now()};   // raw and fixed: only when a learned correction was applied
  return d.text||''; }
function startsWithWake(t){ const w=t.trim().split(/\s+/), c=x=>(x||'').toLowerCase().replace(/[^a-z]/g,''); return WAKE.includes(c(w[0])) || (c(w[0])==='hey' && WAKE.includes(c(w[1]))); }
// Is this transcript just his own speech picked up by the microphone? True when most of it is one unbroken
// run of words from what he is saying (a few wrong words in the transcript do not matter).
// It is compared with the reply as shown AND with the words his server gave the voice, which differ wherever a number,
// a unit or a path was put into words. A word or two is his only when he has that moment said exactly those words: that
// is what keeps the "Send it?" at the end of his own question from being taken as your "send it".
const heardWords=t=>String(t||'').toLowerCase().replace(/’/g,"'").replace(/[^a-z0-9' ]/g,' ').split(/\s+/).filter(Boolean);
// The last word heard may be cut off (his voice stops the moment he is paused, so the transcript ends in "the f" for "the first"):
// after at least one whole word, a last word that is the beginning of his next word counts as that word.
function longestRun(W,E){ let best=0; for(let i=0;i<W.length;i++) for(let j=0;j<E.length;j++){ let k=0; while(i+k<W.length && j+k<E.length && W[i+k]===E[j+k]) k++;
    if(k>0 && i+k===W.length-1 && j+k<E.length && E[j+k].startsWith(W[i+k])) k++;
    if(k>best) best=k; } return best; }
// The words he has just said: the piece being played, up to where it stands (it is paused while this is worked out), and the end of the one before.
function justSaid(){ const cur=heardWords(nowSaying.text), n=cur.length; let upto=n;
  try{ if(audioEl && audioEl.duration>0 && isFinite(audioEl.duration)) upto=Math.min(n, Math.ceil(n*audioEl.currentTime/audioEl.duration)+2); }catch(_){}
  return heardWords(nowSaying.prev).slice(-6).concat(cur.slice(Math.max(0,upto-10),upto)); }
function soundsLikeHim(text){
  const W=heardWords(text); if(!W.length) return true;
  if(W.length<3){ const J=justSaid(); return J.length>0 && longestRun(W,J)===W.length; }
  return [echoText, echoSaid].some(e=>{ const E=heardWords(e); if(!E.length) return false; const best=longestRun(W,E); return best>=3 && best/W.length>=0.5; }); }
// Said over him, however briefly, these are orders and not "be quiet": anything addressed to him by name, a "no" to a
// question of his that is open, the reply to a project's question, or a short answer to a question he is asking now.
// Without his name, over his own voice, a "yes" never sends, starts or allows anything (it could be a television, or
// the end of his own question heard back): he stops, the question stays open, and the yes has to be said in quiet.
// Sleep, a briefing, a mode and a session need his name when said over him.
const NOISE_RE=/^(?:(?:h+m+|m+h*m+|u+h+|u+m+|e+r+m*|a+h+|o+h+|oo+h*|huh|eh|ha+|a+ha+|phew|ugh|whoa|wow|excuse me|bless you|you|the|a|i|and|so|oh no)[\s,.!?…-]*){1,3}$/i;
const ENDS_ASKING=/\?["”’')\]]*\s*$/;
const askedNow=()=>ENDS_ASKING.test(nowSaying.text||'') || ENDS_ASKING.test(echoText||'');     // he is asking something, or has just asked it
const QUIET_RE=/^(?:wait|hold on|hang on|stop)\b/i;                 // over him these still mean "be quiet and listen", even with a question open
// The same with nothing else in it ("Luke, hold on a second"): however long it took to say, and with his name too.
const HUSH_RE=/^(?:(?:ok(?:ay)?|please|just)[\s,.]+)*(?:wait|hold on|hang on|stop)(?:[\s,.]+(?:there|it|up|for|a|one|just|second|sec|moment|minute|bit|please|luke|now))*[\s.!]*$/i;
// "Cancel", "never mind" are among the words that silence him, and also a no to what he has asked (B1): with something
// waiting on you they go on to it. Returns those words, or '' when they only silence him.
function noToHim(rest, over){ const t=rest.replace(/^(?:(?:ok(?:ay)?|please)[\s,.]+)+/i,'').replace(/’/g,"'").trim(); if(!t) return '';
  if((over && QUIET_RE.test(t)) || /^stop (?:it|talking|speaking)\b/i.test(t)) return '';
  if(compose) return COMPOSE_CANCEL_RE.test(t)?t:'';
  if(openQ()||pendingFor) return CANCEL_RE.test(t)?t:'';
  return pendingAnswer && LATER_RE.test(t)?t:''; }
function orderOverHim(said, body){
  if(said!==null && squash(body).length>=2) return true;
  if(QUIET_RE.test(body)) return false;
  const no=CANCEL_RE.test(body), confirm=pendingSend||pendingStart||pendingPick||pendingAccess||pendingDo;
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
const TO_SLEEP_RE=/^(?:please\s+)?(?:(?:go|goes|going|gone|got)(?: back)? to sleep|go to standby|sleep now)[\s.!]*$/i;   // "Luke, go to sleep" heard without its first word
async function transcribeUtterance(utt, barge, voicedBlocks, talk, began){
  if(!micActive && !talk){ if(barge) ttsRelease(); return; }
  speechEndAt=performance.now()-VAD.endBlocks*VAD.block/VAD.rate*1000;   // turn timing: the quiet he waited for is part of it
  noteUntil=0;
  if(talk && talkUntil) talkUntil=1;                         // the talk key's window took its one sentence
  // You paused in mid-sentence, the first half was sent, and you had already carried on before he began on it: this is
  // the rest of that request (it began too early to count as talking over him). handleHeard joins the two.
  const carried=!barge && utt.length<=190 && !!began && !!lastTurn && !!lastTurn.voice && began<=lastTurn.t && (busy||speaking||ttsBusy) && Date.now()-lastTurn.t<((speaking||ttsBusy)?7000:12000);
  const half=barge?null:takeHalf();                          // the first half of a request, held because it stopped mid-sentence
  const open=barge || armed || talk || Date.now()<followUntil || carried || !!half || !!compose;      // ux8: nothing needs his name while he takes something down     // no name needed: you interrupted him, or you are answering him
  try{
    // Long speech that is not addressed to him (a call, a video) is dropped after checking only its first three seconds.
    if(!open && utt.length>VAD.preroll+VAD.endBlocks+81){ const opening=await whisper(utt.slice(0,VAD.preroll+82)); if(!startsWithWake(opening)){ updateMic(); return; } }   // more than about 2.6 s of speech
    if(!barge) $('heard').textContent='… working out what you said';
    let text=await whisper(utt); resolveAlert('stt');
    if(barge){
      const audible=speaking||ttsBusy;                     // was his voice actually in the room?
      if(compose && squash(text).length>=2 && !(audible && soundsLikeHim(text))){ stop(); handleHeard(text,true,true); return; }      // ux8: dictation goes on over his "go ahead"
      // Once he has fallen silent, a long stretch of speech can only be you, even if you repeat words he has just used.
      // Only a short sound is checked against his own words (his voice coming back through the microphone).
      const long=(voicedBlocks||0)>=22;
      if(squash(text).length<2){ if(long){ stop(); followUntil=Date.now()+8000; setTimeout(updateMic,8100); $('heard').textContent='● I didn’t catch that — go ahead'; } else ttsRelease(); return; }
      if(!long && audible && !STOP_RE.test(text.trim()) && soundsLikeHim(text)){ ttsRelease(); return; }   // a short sound matching his own words: he carries on
      // A brief word over him ("wait", "hang on", a misheard "stop") means "be quiet and listen", not "answer this":
      // he stops and waits for what you say next. Only a real sentence becomes the new prompt.
      // Judged by how long you spoke (under about 0.8 s), not by the words: Whisper invents words for very short sounds.
      // An order is kept however short it was (orderOverHim): it becomes a new turn and his old reply is not resumed.
      // A hum or a cough is nothing: he carries on. The second half of a sentence you paused in, said while he is still
      // thinking about the first half, is joined to it (the `more` branch in handleHeard).
      // What decides is what was heard, not how many loud blocks were counted: three words or more that are not his own
      // are a request and are kept (a quiet "what time is it" used to be thrown away). One or two words still only quieten him.
      if(audible) text=dropHisLead(text);
      const said=afterName(text,true); const body=(said!==null?said:text).trim().replace(/’/g,"'");
      const order=orderOverHim(said, body), v=voicedBlocks||0;
      if(v<8 && said===null && !order){ ttsRelease(); return; }   // under a quarter of a second: only his name or an answer to his question is taken from so little
      const yes=said===null && !CANCEL_RE.test(body) && !!((pendingSend&&wideYes(body,pendingSend))||(pendingStart&&says(START_YES,body))||(pendingAccess&&says(YES_RE,body))||(pendingPick&&pickIndex(body,pendingPick.cands)>=0)||(pendingDo&&says(YES_RE,body))||(!!TERM.perm&&says(YES_RE,body))||(!!TERM.copy&&says(YES_RE,body)));
      const guarded=yes || (said===null && !!(CFG&&CFG.modes&&CFG.modes.length) && MODE_RE.test(body));      // never carried out without his name over his voice
      const spoke=utt.length-VAD.endBlocks-BARGE_LEAD, W=heardWords(body).length;
      const sentence=!guarded && !QUIET_RE.test(body) && !NOISE_RE.test(body) && !(audible && soundsLikeHim(body))
        && ((W>=3 && spoke>=16) || (W===2 && spoke>=19 && /^(?:what|which|who|where|when|why|how|and|no|not|but)\b/i.test(body)));
      const hush=audible && !compose && HUSH_RE.test(body) && !STOP_RE.test(body);      // "hold on a second", said slowly or with his name: he stops and listens, his question stands
      if(guarded || hush || (v<25 && !STOP_RE.test(body) && !order && !sentence)){
        if(!guarded && said===null && NOISE_RE.test(body)){ ttsRelease(); return; }
        if(!guarded && said===null && !audible && busy && !greeting && lastTurn && lastTurn.voice && Date.now()-lastTurn.t<12000 && squash(body).length>=2 && !CANCEL_RE.test(body)){ handleHeard(text,true); return; }
        // A question he raised unasked never opens listening without his name, and being interrupted does not change that.
        const mayFollow=replied||busy||!(pendingSend||pendingStart||pendingPick||pendingAccess||pendingDo);
        keepCut(); stop(); if(mayFollow){ followUntil=Date.now()+8000; setTimeout(updateMic,8100); } updateMic();
        if(yes){ heardNote='● I was still talking — go ahead'; noteUntil=Date.now()+6000; setTimeout(updateMic,6100); $('heard').textContent=heardNote; } else offerCarryOn(); return; }
      overHim=!!audible; try{ handleHeard(text,true,order); } finally{ overHim=false; } return; }   // it was you: he yields, and your words are the new prompt
    let wasOpen=open;
    if(half){ text=text?half.text+' '+text:half.text; wasOpen=half.open; }
    if(!text){ updateMic(); return; }
    if(wasOpen || startsWithWake(text)){
      // He waits a moment longer when the words stop mid-sentence; if you have carried on, the halves are joined before anything is done.
      // ux8: a message for a session (tell …) waits 1.5 s for more before it is acted on; halves are joined.
      const longTell=!talk && !carried && !unfinished(text) && tellStart(text);
      if(!talk && !carried && (longTell || unfinished(text))){ const t0w=Date.now(), wait=longTell?TELL_MORE_MS:600;
        while(Date.now()-t0w<wait){ await new Promise(r=>setTimeout(r,100)); if((vad && vad.utt && !vad.barge) || sttPending>1) break; }
        if((vad && vad.utt && !vad.barge) || sttPending>1){ holdHalf({text, open:wasOpen}); return; } }
      keyTurn=!!talk; try{ handleHeard(text, wasOpen, !half && carried && afterName(text,true)!==null, carried); } finally{ keyTurn=false; } }
    else if(TO_SLEEP_RE.test(text.trim()) && utt.length<=VAD.preroll+VAD.endBlocks+70) handleHeard('Luke, '+text.trim(), false);   // his name was lost from the front of "go to sleep": he rests, and one phrase wakes him
    else { $('heard').textContent='“'+text+'” — I didn’t hear my name'; clearTimeout(hintTimer); hintTimer=setTimeout(()=>{ if(!busy&&!speaking) updateMic(); },4000); }
  }catch(e){ if(half) handleHeard(half.text, half.open); if(barge) ttsRelease(); else updateMic(); notify('Voice input stopped: the transcriber on this PC did not answer.','warn','stt'); }
}
// The microphone is opened in one place, for hands-free listening, hold-to-talk and the talk key alike. A second
// caller while it is opening waits for the same one; closing it while it opens abandons that attempt.
let capOpening=null, capGen=0, capOpenGen=0, capPrev=null;
function openCapture(){ if(micCtx) return Promise.resolve();
  // An attempt abandoned while it was opening (the microphone was switched off) is going to fail: wait for it, then open afresh.
  if(capOpening && capOpenGen!==capGen){ const again=()=>openCapture(); return capOpening.then(again,again); }
  if(!capOpening){ const p=capOpen(), clear=()=>{ if(capOpening===p) capOpening=null; }; capOpening=p; capOpenGen=capGen; p.then(clear,clear); }
  return capOpening; }
async function capOpen(){ const gen=capGen; let stream=null, cx=null;
  try{
    if(!navigator.mediaDevices||!window.AudioWorkletNode) throw new Error('this browser can’t reach a microphone');
    stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true,channelCount:1}});
    cx=new AudioContext({sampleRate:VAD.rate});
    await cx.audioWorklet.addModule(CAP_WORKLET);
    if(gen!==capGen){ const e=new Error('closed while opening'); e.name='AbortError'; throw e; }
    const src=cx.createMediaStreamSource(stream), node=new AudioWorkletNode(cx,'cap'), mute=cx.createGain(), an=cx.createAnalyser(); mute.gain.value=0;
    an.fftSize=128; an.smoothingTimeConstant=.72;
    src.connect(an); src.connect(node); node.connect(mute); mute.connect(cx.destination);   // muted path keeps the graph running
    node.port.onmessage=e=>capFeed(e.data);
    if(micEngine==='browser') capPrev=[micAnalyser,micFreq];     // the browser engine's own meter comes back when this closes
    micStream=stream; micCtx=cx; micAnalyser=an; micFreq=new Uint8Array(an.frequencyBinCount); capRing=[];
    stream.getAudioTracks().forEach(t=>{ t.onended=()=>{ if(micStream===stream) micGone(); }; });      // unplugged (Luke's own stop() does not fire this)
    if(cx.state==='suspended') cx.resume().catch(()=>{});
  }catch(e){ try{ stream&&stream.getTracks().forEach(t=>t.stop()); }catch(_){} try{ cx&&cx.close(); }catch(_){}
    // AbortError means one thing to the callers: it was switched off while it was opening. A browser that gives the same
    // name to a real failure (the capture file did not load) must not pass for that.
    const e2=gen!==capGen?new Error('closed while opening'):(e&&e.name==='AbortError')?new Error('the browser stopped it while it was opening'):e;
    if(gen!==capGen) e2.name='AbortError'; else if(e2!==e) e2.name='CaptureError';
    throw e2; } }
// The microphone he wants is not there (S.micOn is on, micActive off): why, for the line, the button and Settings.
// It is tried again when a device is connected, and when the window comes to the front (another program has let go of it).
let micWait='', micRetryT=0;
// micSay is the one alert about it, for hands-free, hold-to-talk and the talk key alike; it promises to try again by itself
// only while hands-free is on (micRetry).
function micFailed(e, quietly){ micActive=false; if(micEngine) micEngine=''; micSay(e, quietly); updateMic(); }
function micSay(e, quietly){ const n=(e&&e.name)||'', on=S.micOn&&!micActive;
  const why=/^(?:NotFoundError|DevicesNotFoundError)$/.test(n)?'missing':/^(?:NotReadableError|TrackStartError)$/.test(n)?'busy':'failed';
  if(on) micWait=why;
  notify((why==='missing'?'I can’t find a microphone, so I’m not listening. '+(on?'I’ll try again when one is connected.':'Connect one and try again.')
    :why==='busy'?'Something else is using the microphone, so I’m not listening. '+(on?'I’ll try again when you come back to this window.':'Close it there and try again.')
    :'The microphone didn’t open, so I’m not listening'+(e&&e.message?' ('+String(e.message).replace(/\.$/,'')+')':'')+'. '+(on?'I’ll try again when you come back to this window.':'Try again in a moment.'))
    +(quietly?'':' Nothing was sent anywhere.'),'warn','mic'); }
function micGone(){ const was=micActive&&micEngine==='local', held=!!(vad&&vad.barge), used=(hold.on&&!hold.ending)||!!talkUntil;
  if(used){ holdEnd('gone'); talkEnd(); }                        // a held key or the talk key had it: that ends too
  localStop(); if(held) try{ ttsRelease(); }catch(e){}
  if(was) micFailed({name:'NotFoundError'}); else { if(used) micSay({name:'NotFoundError'}); updateMic(); } }
function micRetry(){ clearTimeout(micRetryT); micRetryT=setTimeout(()=>{      // several events come for one plug
  if(!S.micOn||micActive||!micWait||micWait==='noprivate'||asleepPage||standby||hold.on||hold.opening||talkUntil||tune.on||WIZ.mic) return; micStart(); },600); }
try{ navigator.mediaDevices.addEventListener('devicechange', micRetry); }catch(e){}
addEventListener('focus', micRetry);
async function localStart(){
  try{
    clearTimeout(holdCloseTimer); await openCapture();
    if(!micActive){ holdClose(); return; }                       // switched off again while it was opening
    vadReset(); vadPaused=false;
    micEngine='local'; micWait=''; resolveAlert('mic'); resolveAlert('stt');
  }catch(e){ if(e&&e.name==='AbortError') return;
    localStop();
    if(e && (e.name==='NotAllowedError'||e.name==='SecurityError')){ micActive=false; S.micOn=false; saveSettings(); notify('Microphone blocked. Allow it via the address-bar icon, then toggle MIC again.','warn','mic'); }
    else micFailed(e); }                                         // never the browser's service instead: that sends what he says out
  updateMic();
}
function localStop(){ capGen++; clearTimeout(holdCloseTimer); try{ micStream&&micStream.getTracks().forEach(t=>t.stop()); }catch(_){} try{ micCtx&&micCtx.close(); }catch(_){}
  micStream=null; micCtx=null; vad=null; capRing=[];
  if(capPrev){ micAnalyser=capPrev[0]; micFreq=capPrev[1]; capPrev=null; } else if(micEngine!=='browser') micAnalyser=null; }

// ----- BROWSER engine (only when the user chose it)
let recog=null, netErrs=0, recogStart=0, meterStream=null;
function micSupported(){ return 'webkitSpeechRecognition' in window || 'SpeechRecognition' in window; }
function canListen(){ return micActive && micEngine==='browser' && (!speaking || S.barge); }
function initRecog(){ if(recog)return; const SR=window.SpeechRecognition||window.webkitSpeechRecognition; recog=new SR();
  recog.continuous=true; recog.interimResults=true; recog.lang='en-US';
  recog.onstart=()=>{ recogStart=Date.now(); };
  recog.onresult=e=>{ if(netErrs){ netErrs=0; resolveAlert('stt'); } let interim='';
    for(let i=e.resultIndex;i<e.results.length;i++){ const res=e.results[i]; const txt=res[0].transcript;
      if(res.isFinal) handleHeard(txt.trim(), !speaking && Date.now()<followUntil); else interim+=txt; }
    if(interim && !speaking) $('heard').textContent='… '+interim; };
  recog.onend=()=>{ if(netErrs && Date.now()-recogStart>10000){ netErrs=0; resolveAlert('stt'); }
    if(!canListen()) return; const wait=netErrs?Math.min(30000,2000*netErrs):300;
    setTimeout(()=>{ if(canListen()){ try{recog.start()}catch(_){} } },wait); };
  recog.onerror=ev=>{ if(ev.error==='not-allowed'||ev.error==='service-not-allowed'){ micActive=false; S.micOn=false; saveSettings(); updateMic(); notify('Microphone blocked. Allow it via the address-bar icon, then toggle MIC again.','warn','mic'); }
    else if(ev.error==='audio-capture'){ if(micEngine!=='browser') return; micActive=false; browserStop(); micFailed({name:'NotFoundError'}, true); }
    else if(ev.error==='network'){ netErrs++; if(netErrs>=4) notify('Voice input can’t reach the browser’s speech service. Still retrying quietly — typing works meanwhile.','warn','stt'); } };
}
async function meterStart(){ if(meterStream||!navigator.mediaDevices) return;
  try{ initAudio(); meterStream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true}});
    micAnalyser=actx.createAnalyser(); micAnalyser.fftSize=128; micAnalyser.smoothingTimeConstant=.72;
    actx.createMediaStreamSource(meterStream).connect(micAnalyser); micFreq=new Uint8Array(micAnalyser.frequencyBinCount); }catch(e){ meterStream=null; } }
function browserStart(){ if(!micSupported()){ notify('This browser has no speech recognition. Use Chrome or Edge for hands-free mic.','warn','mic'); micActive=false; S.micOn=false; updateMic(); return; }
  initRecog(); micEngine='browser'; micWait=''; netErrs=0; resolveAlert('mic'); meterStart();
  try{ recog.start(); }catch(e){ try{recog.stop()}catch(_){} setTimeout(()=>{ if(canListen()){ try{recog.start()}catch(_){} } },350); } }
function browserStop(){ try{ recog&&recog.stop(); }catch(_){} if(meterStream){ meterStream.getTracks().forEach(t=>t.stop()); meterStream=null; } }

// ----- shared controls
function micStart(pressed){ micActive=true; if(useLocal()) localStart(); else if(S.stt==='browser') browserStart(); else micNoPrivate(pressed); updateMic(); }
// Private voice input was chosen (it is the default) and is not there: the line above the message box says so for as long
// as it is so, a notice once when he presses for it, and he listens to nothing. How to add it is in Settings › Listening.
function micNoPrivate(pressed){ micActive=false; if(!CFG) return; micWait='noprivate'; resolveAlert('mic');
  const t=CFG.stt&&CFG.stt.local?'This browser can’t reach the microphone, so I’m not listening. Open Luke in Edge or Chrome.'
    :'Private voice input isn’t installed, so I’m not listening.';
  if(pressed) showToast(t,'warn',{text:'Voice Settings', go:()=>{ openDrawer(true); setTimeout(()=>{ const b=document.querySelector('#setNav button[data-sec="secListen"]'); if(b) b.click(); },80); }}); }
function micStop(){ micActive=false; armed=false; talkUntil=0; localStop(); browserStop(); micEngine=''; micAnalyser=null; app.classList.remove('listening'); $('heard').textContent=''; updateMic(); }
function micPause(){ if(S.barge) return; if(micEngine==='local') vadPaused=true; else if(recog&&micActive){ try{recog.stop()}catch(_){} } }   // with voice-interrupt on, he keeps listening while he talks
function micResume(){ if(micEngine==='local') vadPaused=false; else if(recog&&micActive){ setTimeout(()=>{ if(canListen()){ try{recog.start()}catch(_){} } },250); } }
function updateMic(){ $('micBtn').classList.toggle('on',S.micOn); $('t-mic').classList.toggle('on',S.micOn);
  const ml=$('micLbl'), mt=S.micOn?'Listening':'Mic'; if(ml && ml.textContent!==mt) ml.textContent=mt; $('micBtn').setAttribute('aria-label', S.micOn?'Hands-free listening is on':'Microphone: click for hands-free, hold to talk');
  $('micBtn').title = (micEngine==='browser' ? 'Listening through the browser’s speech service' : 'Private: your voice is transcribed on this PC')+' · click: hands-free on or off · press and hold: talk';
  if(hold.on) return;                                            // a held key owns the line and the plate until it is let go
  const on=S.micOn||!!talkUntil; app.classList.toggle('listening',on&&!speaking);
  if(!speaking && !ttsHeld) $('heard').textContent = on ? (Date.now()<noteUntil?heardNote:(armed||Date.now()<followUntil)?'● Listening — go ahead':'Listening') : ''; if(compose && !speaking && !ttsHeld) $('heard').textContent=composeLine(); }
// "Luke" is often transcribed as look/luc/etc — accept those, but only as the FIRST word (or right
// after "hey"), so a mid-sentence "take a look" never triggers him.
const WAKE=['luke','look','luc','lukes','lucas','lube','duke','dook','kook','looke','wuk','luk','wook'];
// Said on their own, these silence him. They are never sent as a prompt.
const STOP_RE=/^(?:ok(?:ay)?[\s,.]+|please[\s,]+)?(?:stop|stop it|stop talking|quiet|be quiet|enough|that'?s enough|that'?s all|cancel|never ?mind|silence|hush|shh+|shush|shut up|thank you|thanks)(?:[\s,]+(?:please|luke|thanks|thank you))?[\s.!]*$/i;
// Returns what follows his name, or null if the sentence does not start with it.
function afterName(t, exact){ const words=t.trim().split(/\s+/), c=x=>(x||'').toLowerCase().replace(/[^a-z]/g,''), ok=w=>exact?w==='luke':WAKE.includes(w);
  const start=ok(c(words[0]))?1:(c(words[0])==='hey'&&ok(c(words[1]))?2:-1);
  return start<0 ? null : words.slice(start).join(' ').replace(/^[\s,.:!?]+/,'').trim(); }
// open = no name needed, because you interrupted him or you are answering right after he spoke.
// fresh = an order said over him: a turn of its own, never joined to the request he was answering.
// carried = it began before he had started on the first half: always joined.
// Otherwise words said within a few seconds are joined only when they do not make a request by themselves ("graphics
// card", "no, the other one"); a new question ("what time is my first meeting?") is sent alone.
const STANDS_ALONE_RE=/^(?:what|what's|whats|when|where|who|whose|why|how|which|is|are|was|were|am|can|could|would|will|do|does|did|should|shall|have|has|tell|show|open|start|give|read|check|find|list|set|play|remember|brief|go|switch|stop|send|look|run|make|turn|put|write|search|explain|summari[sz]e|describe|help|please|let's)\b/i;
const JOINS_RE=/^(?:no|not|nope|i meant?|actually|sorry|or|and|but|also|plus|rather|instead)\b/i;
function handleHeard(t, open, fresh, carried){ if(!t) return; const talking=speaking||ttsBusy; open=open||(armed&&!talking);
  const named=afterName(t, open);                          // when no name is needed, "Look at this" keeps its "Look"
  let rest = named!==null ? named : (open ? t.trim() : null);
  if(rest===null) return;                                  // not addressed to him
  if(talking && !open && rest && soundsLikeHim(rest)) return;   // browser engine: his own voice coming back
  armed=false; clearTimeout(armTimer);
  const no=STOP_RE.test(rest)?noToHim(rest, talking||overHim):'';
  if(!no && (STOP_RE.test(rest) || ((talking||overHim) && !compose && HUSH_RE.test(rest)))){ stop(); $('heard').textContent='▸ stopped'; return; }
  if(no) rest=no;                                          // a no is taken at once, by whatever is waiting on you
  // He was still thinking about what you said a moment ago and you carried on: it is one request, not two.
  const more = !fresh && !no && rest && (busy||talking) && lastTurn && lastTurn.voice && Date.now()-lastTurn.t<(talking?7000:12000)   // …or he had only just begun to answer
    && (carried || DANGLING_RE.test(lastTurn.text) || JOINS_RE.test(rest.replace(/’/g,"'")) || !STANDS_ALONE_RE.test(rest.replace(/’/g,"'")));
  if(more){ const prev=lastTurn; stop(); retract(prev); rest=prev.text.replace(/[\s.]+$/,'')+' '+rest; }
  else if(talking||busy) stop();                           // he yields to you
  heardNamed=named!==null||(!!more&&heardNamed);
  if(rest){ showHeard(rest); send(rest, undefined, true); }
  else { armed=true; updateMic(); armTimer=setTimeout(()=>{armed=false;updateMic();},9000); }   // just his name: he waits for the rest
}

