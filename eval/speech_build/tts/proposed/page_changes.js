// PROPOSED changes to interface\ui\index.html (speech study, 2026-12-13; not applied).
// Each block replaces the function of the same name in the page script. Names and behaviour not mentioned stay as they are.
// Tested outside the page: `node proposed\page_changes_test.js` runs speakPieces() and the splitter on sample text.

// ---- 1. one id per window, so the server can drop speech this window no longer wants ---------------------------------
const PAGE_ID = Math.random().toString(36).slice(2, 10);
let ttsAborts = [];

// ---- 2. enqueueTTS: every request can be abandoned; an abandoned one comes back as 204 with no audio ---------------------
function enqueueTTS(text, voice, speed){ if(!text) return; initAudio(); const gen=ttsGen;
  const sp=speed||S.rate, ls=+(1/sp).toFixed(3);
  const ac=new AbortController(); ttsAborts.push(ac);
  const blobP=fetch('/speak',{method:'POST',signal:ac.signal,headers:{'Content-Type':'application/json'},
      body:JSON.stringify({text,voice:voice||S.voice,rate:ls,page:PAGE_ID,gen})})
    .then(r=>(r.ok&&r.status!==204)?r.blob():null).catch(()=>null);
  ttsQueue.push({blobP,gen,speed:sp}); if(!ttsBusy) pumpTTS(); }

// ---- 3. ttsReset: stop the requests already sent, and tell the server to stop working on them ---------------------------
function ttsReset(){ ttsHeld=false; ttsGen++; ttsQueue.length=0;
  ttsAborts.forEach(a=>{ try{ a.abort(); }catch(_){} }); ttsAborts=[];
  fetch('/speak_cancel',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({page:PAGE_ID,gen:ttsGen})}).catch(()=>{});
  try{ if(audioEl){ audioEl.pause(); } }catch(_){} if(ttsResolve) ttsResolve(); speaking=false; app.classList.remove('speaking'); }

// ---- 4. speak(): replies the page words itself (briefings, confirmations, the greeting) go sentence by sentence too ------
// Today the whole text is one request, so nothing is heard until all of it has been made.
function speakPieces(t){ const out=[]; let buf='';
  for(const s of t.split(/(?<=[.!?…]["')\]]?)\s+(?=\S)/)){ buf=buf?buf+' '+s:s; if(buf.length>=24){ out.push(buf); buf=''; } }
  if(buf){ if(out.length && buf.length<12) out[out.length-1]+=' '+buf; else out.push(buf); }
  return out; }
function speak(text, voice, speed){ const t=forSpeech(text); echoText=t; for(const p of speakPieces(t)) enqueueTTS(p, voice, speed); }

// ---- 5. forSpeech: leave symbols, underscores and line ends for the server's normaliser (luke_say.spoken) ----------------
// Kept here: titles, code blocks, links. Removed: the blanket stripping of # * _ > | and of lone dashes, which destroyed
// "5 > 3", "->", and numbered lists before the server could word them. A line end becomes a sentence end.
function forSpeech(t){ return t.replace(/\bMr\.(?=\s)/g,'Mister').replace(/\bMrs\.(?=\s)/g,'Missus').replace(/\bDr\.(?=\s)/g,'Doctor').replace(/\bProf\.(?=\s)/g,'Professor')
  .replace(/```[\s\S]*?```/g,' code block omitted. ').replace(/\[(.*?)\]\(.*?\)/g,'$1')
  .replace(/^\s*(?:[-*•]|\d{1,2}[.)])\s+/gm,'').replace(/([^\s.,;:!?])[ \t]*\n+/g,'$1. ')
  .replace(/\s+/g,' ').trim().slice(0,1200); }

// ---- 6. makeSpeaker: do not go silent after an early first clause -------------------------------------------------------
// Today only the FIRST piece may end at a comma; every later piece waits for a full stop. With a slow model that leaves
// a hole of 1.6-1.9 s after "Nothing needs you right now," (measured at 8 words a second). A later piece may now also end
// at a comma or semicolon, but only when nothing is queued or playing ahead of it and the clause is long enough.
function makeSpeaker(){ let spoken=0, pend='', first=true;
  const CLAUSE=/^[\s\S]*?(?:[.!?…:,;—]["')\]]?(?=\s)|\n+)/, SENT=/^[\s\S]*?(?:[.!?…:]["')\]]?(?=\s)|\n+)/;
  return { feed(acc,final){ if(!(S.voiceOn&&throttle.voice)) return;
    let rest=acc.slice(spoken);
    while(true){ const starving=!first && !ttsQueue.length && (!speaking || (audioEl && audioEl.duration && audioEl.duration-audioEl.currentTime<1.2));
      const m=rest.match((first||starving) ? CLAUSE : SENT); if(!m) break;
      const piece=m[0]; if(((acc.slice(0,spoken+piece.length).match(/```/g)||[]).length)%2===1) break;
      spoken+=piece.length; rest=acc.slice(spoken); pend+=piece;
      if(TITLE_END.test(pend)) continue;
      const t=forSpeech(pend), need=first?16:(/[,;—]["')\]]?\s*$/.test(pend)?40:24);
      if(t.length>=need){ enqueueTTS(t); pend=''; first=false; } }
    if(final){ pend+=rest; spoken=acc.length; const t=forSpeech(pend); if(t) enqueueTTS(t); pend=''; } } };
}

// ---- 7. warm the chosen voice when the window opens (add after loadVoices() has set S.voice) ----------------------------
// A Kokoro voice is loaded on its first sentence: 1.8-2.6 s on a quiet machine, far longer on a busy one.
function warmVoice(){ if(!S.voiceOn) return;
  fetch('/speak',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:'Ready.',voice:S.voice,rate:1,page:PAGE_ID,gen:ttsGen})}).catch(()=>{}); }

if (typeof module !== 'undefined') module.exports = { speakPieces, forSpeech };
