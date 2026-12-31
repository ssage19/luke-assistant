// ---------- speech: spoken sentence by sentence WHILE the reply streams ----------
let actx,analyser,srcNode,audioEl,freq, speaking=false, ttsQueue=[], ttsBusy=false, ttsGen=0, ttsResolve=null, echoText='', curSpeed=0, ttsHeld=false, followUntil=0, replied=false;
// SPEECH: what his server offers (from /voices): normaliser, cancel, warm. Empty means the earlier behaviour throughout.
// echoSaid: the words his server really gave the voice for this reply ("forty six degrees" where the screen says 46°C).
// nowSaying: the piece being played and the one before it, to tell a word or two of his own voice from yours.
let SPEECH={}, ttsAborts=[], ttsAsked=false, echoSaid='', nowSaying={text:'',prev:''}, warmedFor='';
function initAudio(){ if(actx)return; actx=new (window.AudioContext||window.webkitAudioContext)(); audioEl=new Audio(); audioEl.crossOrigin='anonymous';
  srcNode=actx.createMediaElementSource(audioEl); analyser=actx.createAnalyser(); analyser.fftSize=128; analyser.smoothingTimeConstant=.78;
  srcNode.connect(analyser); analyser.connect(actx.destination); freq=new Uint8Array(analyser.frequencyBinCount); }
// Synthesis starts the moment a sentence is queued, so the next one is usually ready before the current one ends.
// Each request names this window and the reply it belongs to, so his server can drop it once it is no longer wanted;
// a dropped one (or one with nothing to say) comes back empty and is skipped.
function enqueueTTS(text,voice,speed){ if(!text||tune.on) return; initAudio(); const gen=ttsGen;    // during the voice check he says nothing of his own
  const sp=speed||S.rate, ls=+(1/sp).toFixed(3);   // S.rate is speed; Piper's length_scale is its inverse
  const body={text,voice:voice||S.voice,rate:ls}; if(SPEECH.cancel){ body.page=PAGE_ID.slice(0,40); body.gen=gen; }
  if(!ttsBusy && !ttsQueue.length) body.first=true;          // the first piece after silence: his server leaves a little more quiet before it
  const item={gen,speed:sp,text,said:''}; let ac=null; try{ ac=new AbortController(); ttsAborts.push(ac); }catch(_){ ac=null; }
  ttsAsked=true;
  item.blobP=fetch('/speak',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),...(ac?{signal:ac.signal}:{})})
    .then(r=>{ if(!r.ok||r.status===204) return null;
      try{ const h=r.headers.get('X-Luke-Spoken'); if(h){ item.said=decodeURIComponent(h); if(gen===ttsGen) echoSaid=(echoSaid+' '+item.said).slice(-6000); } }catch(_){}
      return r.blob(); })
    .catch(()=>null).finally(()=>{ const i=ttsAborts.indexOf(ac); if(i>=0) ttsAborts.splice(i,1); });
  ttsQueue.push(item); if(!ttsBusy) pumpTTS(); }
async function pumpTTS(){ ttsBusy=true;
  while(ttsQueue.length){ const item=ttsQueue.shift(); if(item.gen!==ttsGen) continue;
    const blob=await item.blobP; if(!blob||item.gen!==ttsGen) continue;
    while(ttsHeld && item.gen===ttsGen) await new Promise(r=>setTimeout(r,120));   // you are talking: wait
    if(item.gen!==ttsGen) continue;
    try{ if(actx.state==='suspended') await actx.resume(); }catch(_){}
    micPause(); speaking=true; app.classList.add('speaking'); setState('SPEAKING','on'); updateStop(); updateMic();
    nowSaying={text:item.said||item.text||'', prev:nowSaying.text};
    await new Promise(res=>{ const url=URL.createObjectURL(blob); const done=()=>{ URL.revokeObjectURL(url); ttsResolve=null; res(); };
      ttsResolve=done; audioEl.onended=done; audioEl.onerror=done; audioEl.src=url; curSpeed=item.speed;
      audioEl.preservesPitch=true; audioEl.defaultPlaybackRate=audioEl.playbackRate=S.rate/curSpeed;
      audioEl.play().then(()=>{ if(turnClock && turnClock.sound==null && item.gen===turnClock.gen) turnClock.sound=performance.now(); }).catch(done); });
  }
  ttsBusy=false; if(!busy) ttsDone();
}
// The moment he hears sound while talking he goes quiet (hold). If it turns out to be you, the reply is
// dropped and your words become the next prompt; if it was only his own voice or a noise, he carries on (release).
function ttsHold(){ if(ttsHeld) return; ttsHeld=true; try{ audioEl&&audioEl.pause(); }catch(_){} setState('LISTENING','on'); heldLine=$('heard').textContent; $('heard').textContent='● go ahead — I’m listening'; }
function ttsRelease(){ if(!ttsHeld) return; ttsHeld=false;
  if(speaking && audioEl && audioEl.paused && audioEl.src){ audioEl.play().catch(()=>{}); setState('SPEAKING','on');
    if($('heard').textContent==='● go ahead — I’m listening') $('heard').textContent=heldLine; }          // he carries on: the line no longer says he is listening
  updateMic(); }
function ttsDone(){ speaking=false; app.classList.remove('speaking');
  if(replied && !busy){ replied=false; if(S.barge && S.micOn){ followUntil=Date.now()+8000; setTimeout(updateMic,8100); } }   // you can answer him without saying his name
  setState(modelUp?(busy?'THINKING':'ONLINE'):'MODEL OFFLINE', modelUp?'on':'off'); updateStop(); updateMic(); if(S.micOn) micResume(); }
// Whatever he was saying is dropped for good (an interruption, STOP, a new turn, sleep): the requests already sent are
// abandoned and his server is told, so the next reply's first sentence does not wait behind them.
function ttsReset(){ ttsHeld=false; ttsGen++; ttsQueue.length=0; echoSaid=''; nowSaying={text:'',prev:''};
  if(ttsAsked){ ttsAsked=false; const open=ttsAborts; ttsAborts=[]; open.forEach(a=>{ try{ a.abort(); }catch(_){} }); speakCancel(); }
  try{ if(audioEl){ audioEl.pause(); } }catch(_){} if(ttsResolve) ttsResolve(); speaking=false; app.classList.remove('speaking'); }
function speakCancel(leaving){ if(!SPEECH.cancel) return; const b=JSON.stringify({page:PAGE_ID.slice(0,40),gen:ttsGen});
  try{ if(leaving&&navigator.sendBeacon){ navigator.sendBeacon('/speak_cancel',b); return; }
    fetch('/speak_cancel',{method:'POST',headers:{'Content-Type':'application/json'},body:b,keepalive:true}).catch(()=>{}); }catch(_){} }
addEventListener('pagehide',()=>{ if(ttsAsked){ ttsGen++; speakCancel(true); } });      // the window is closing: nothing it asked for is wanted
// What the page words itself (a briefing line, a confirmation, the greeting, a project's question) is spoken sentence
// by sentence, like a streamed reply, so the first sentence is heard while the rest is still being made.
let SENT_SPLIT=null; try{ SENT_SPLIT=new RegExp('(?<=[.!?…]["\'”’)\\]]?)\\s+(?=\\S)'); }catch(_){ console.warn('LUKE speech: sentence splitting is not available here; a line is spoken in one piece.'); }
function speakPieces(t){ if(!SENT_SPLIT) return [t]; const out=[]; let buf='';
  for(const s of t.split(SENT_SPLIT)){ buf=buf?buf+' '+s:s; if(buf.length>=24){ out.push(buf); buf=''; } }
  if(buf){ if(out.length && buf.length<12) out[out.length-1]+=' '+buf; else out.push(buf); }
  return out; }
function speak(text,voice,speed){ const t=forSpeech(text); echoText=t; let ps; try{ ps=speakPieces(t); }catch(_){ ps=[t]; }
  for(const p of ps) enqueueTTS(p,voice,speed); }
// The chosen voice is loaded while the window opens, so his first sentence does not wait for it. It makes no sound, and
// is not asked for while he is asleep, the window is hidden, or spoken replies are off.
function warmVoice(again){ if(!SPEECH.warm||!S.voiceOn||!throttle.voice||!S.voice||asleepPage||standby||document.hidden) return;
  if(!again && warmedFor===S.voice) return; warmedFor=S.voice;
  fetch('/speak_warm',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({voice:S.voice})}).catch(()=>{ warmedFor=''; }); }
document.addEventListener('visibilitychange',()=>{ if(!document.hidden) warmVoice(); });
// Splits the growing reply into sentences and hands each finished one to the speech queue.
// 1.3.1: a bulleted list is for the screen. What comes before it is said; the list itself (and anything after it) is
// not read out, and a reply that is only a list says "It’s on the screen."
function listAt(s){ const re=/(^|\n)[ \t]*[-*•][ \t]+\S/g; let m;
  while((m=re.exec(s))){ const at=m.index+m[1].length; if(((s.slice(0,at).match(/```/g)||[]).length)%2===0) return at; }
  return -1; }
function makeSpeaker(){ let spoken=0, pend='', first=true;
  return { feed(acc,final){ if(!(S.voiceOn&&throttle.voice)) return;
    const cut=listAt(acc); if(cut>=0){ acc=acc.slice(0,cut); if(spoken>acc.length) spoken=acc.length; }
    if(final && cut>=0 && first && !(pend+acc.slice(spoken)).trim()){ enqueueTTS('It’s on the screen.'); first=false; return; }
    let rest=acc.slice(spoken);
    while(true){ const m=rest.match(first ? /^[\s\S]*?(?:[.!?…:,;—]["')\]]?(?=\s)|\n+)/ : /^[\s\S]*?(?:[.!?…:]["')\]]?(?=\s)|\n+)/); if(!m) break;
      const piece=m[0]; if(((acc.slice(0,spoken+piece.length).match(/```/g)||[]).length)%2===1) break;   // never split inside a code block
      spoken+=piece.length; rest=acc.slice(spoken); pend+=piece;
      if(TITLE_END.test(pend)) continue;                 // "Mr." is not the end of a sentence
      const t=forSpeech(pend,acc); if(t.length>=(first?16:24)){ enqueueTTS(t); pend=''; first=false; } }
    if(final){ pend+=rest; spoken=acc.length; const t=forSpeech(pend,acc); if(t) enqueueTTS(t); pend=''; } } };
}

