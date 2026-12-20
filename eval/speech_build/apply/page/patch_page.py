import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
# Applies the page half of the speech changes to interface\ui\index.html.
# Every replacement must match exactly once, or nothing is written.
import io, sys

P = r"D:\LUKE\interface\ui\index.html"
s = io.open(P, encoding="utf-8", newline="").read()
R = []


def rep(old, new, count=1):
    R.append((old, new, count))


# ---- settings: default and the control ------------------------------------------------------------------------------
rep(r"""length:'brief', holdKey:'ControlRight', v:4};""",
    r"""length:'brief', holdKey:'ControlRight', endWait:'quick', v:4};""")

rep(r"""<div class="rangeends"><span>pressing and holding MIC does the same</span></div></div>
""",
    r"""<div class="rangeends"><span>pressing and holding MIC does the same</span></div></div>
  <div class="set"><label>How long he waits after you stop</label><select id="s-endwait"><option value="quick">Quick — 0.77 s (recommended)</option><option value="patient">Patient — 1.0 s</option></select></div>
""")

rep(r"""  $('s-holdkey').value=holdKeyCode()||'off'; $('holdHint')""",
    r"""  $('s-endwait').value=S.endWait==='patient'?'patient':'quick';
  $('s-holdkey').value=holdKeyCode()||'off'; $('holdHint')""")

rep(r"""$('s-holdkey').onchange=e=>{ holdAbort(); S.holdKey=e.target.value; saveSettings(); applySettingsUI(); fillAdvanced(); };""",
    r"""$('s-holdkey').onchange=e=>{ holdAbort(); S.holdKey=e.target.value; saveSettings(); applySettingsUI(); fillAdvanced(); };
$('s-endwait').onchange=e=>{ S.endWait=e.target.value==='patient'?'patient':'quick'; saveSettings(); };""")

rep(r"""$('s-voice').onchange=e=>{S.voice=e.target.value;saveSettings()};""",
    r"""$('s-voice').onchange=e=>{S.voice=e.target.value;saveSettings();warmVoice(true)};""")

rep(r"""function setVoiceOn(on){ S.voiceOn=on; saveSettings(); applySettingsUI(); if(!on){ ttsReset(); if(!busy) ttsDone(); } }""",
    r"""function setVoiceOn(on){ S.voiceOn=on; saveSettings(); applySettingsUI(); if(!on){ ttsReset(); if(!busy) ttsDone(); } else warmVoice(); }""")

# ---- /voices also says what his server can do for speech ----------------------------------------------------------------
rep(r"""async function loadVoices(){ try{ const d=await (await fetch('/voices')).json(); const sel=$('s-voice'); sel.innerHTML='';""",
    r"""async function loadVoices(){ try{ const d=await (await fetch('/voices')).json(); const sel=$('s-voice'); sel.innerHTML='';
  SPEECH=(d&&d.speech&&typeof d.speech==='object')?d.speech:{};
  if(!SPEECH.normaliser||!SPEECH.cancel||!SPEECH.warm) console.warn('LUKE speech: his server does not offer '+['normaliser','cancel','warm'].filter(k=>!SPEECH[k]).join(', ')+'; the earlier behaviour is used for that.');""")

rep(r"""o.textContent=v.replace(/^en_[A-Z]+-/,'').replace('-',' · '); if(v===S.voice)o.selected=true; sel.appendChild(o); }); }catch(e){} }""",
    r"""o.textContent=v.replace(/^en_[A-Z]+-/,'').replace('-',' · '); if(v===S.voice)o.selected=true; sel.appendChild(o); }); }catch(e){ SPEECH={}; console.warn('LUKE speech: /voices did not answer; the earlier behaviour is used.'); } }""")

rep(r"""  await loadVoices(); applySettingsUI(); renderChips(); await Promise.all([loadNotes(), loadAccess(), loadVocab()]);""",
    r"""  await loadVoices(); warmVoice(); applySettingsUI(); renderChips(); await Promise.all([loadNotes(), loadAccess(), loadVocab()]);""")

# ---- forSpeech: his server words the symbols now -------------------------------------------------------------------------
rep(r"""function forSpeech(t){ return t.replace(/\bMr\.(?=\s)/g,'Mister').replace(/\bMrs\.(?=\s)/g,'Missus').replace(/\bDr\.(?=\s)/g,'Doctor').replace(/\bProf\.(?=\s)/g,'Professor').replace(/```[\s\S]*?```/g,' code block omitted. ').replace(/`([^`]+)`/g,'$1').replace(/\[(.*?)\]\(.*?\)/g,'$1')
  .replace(/[#*_>|]/g,' ').replace(/(^|\s)-+(\s|$)/g,'$1$2').replace(/\s+/g,' ').trim().slice(0,1200); }""",
    r"""// What is handed to the voice. His server (luke_say.py) turns numbers, units, paths, names and symbols into words, so
// the page keeps only titles, code blocks, links and line ends, and leaves "5 > 3", "->" and the "_" of a file name for it.
// A server without that step gets the text cleaned the way it always was.
function forSpeech(t){ t=t.replace(/\bMr\.(?=\s)/g,'Mister').replace(/\bMrs\.(?=\s)/g,'Missus').replace(/\bDr\.(?=\s)/g,'Doctor').replace(/\bProf\.(?=\s)/g,'Professor').replace(/```[\s\S]*?```/g,' code block omitted. ').replace(/`([^`]+)`/g,'$1').replace(/\[(.*?)\]\(.*?\)/g,'$1');
  if(SPEECH.normaliser) t=t.replace(/^[ \t]*[-=_*|:][-=_*|: \t]{2,}$/gm,'').replace(/^\s*(?:[-*•]|\d{1,2}[.)])\s+/gm,'').replace(/([^\s.,;:!?])[ \t]*\n+/g,'$1. ');   // a rule is not read; a list mark goes; a line end is a sentence end
  else t=t.replace(/[#*_>|]/g,' ').replace(/(^|\s)-+(\s|$)/g,'$1$2');
  return t.replace(/\s+/g,' ').trim().slice(0,1200); }""")

# ---- speech queue: cancel, 204, the words really said -------------------------------------------------------------------
rep(r"""let actx,analyser,srcNode,audioEl,freq, speaking=false, ttsQueue=[], ttsBusy=false, ttsGen=0, ttsResolve=null, echoText='', curSpeed=0, ttsHeld=false, followUntil=0, replied=false;""",
    r"""let actx,analyser,srcNode,audioEl,freq, speaking=false, ttsQueue=[], ttsBusy=false, ttsGen=0, ttsResolve=null, echoText='', curSpeed=0, ttsHeld=false, followUntil=0, replied=false;
// SPEECH: what his server offers (from /voices): normaliser, cancel, warm. Empty means the earlier behaviour throughout.
// echoSaid: the words his server really gave the voice for this reply ("forty six degrees" where the screen says 46°C).
// nowSaying: the piece being played and the one before it, to tell a word or two of his own voice from yours.
let SPEECH={}, ttsAborts=[], ttsAsked=false, echoSaid='', nowSaying={text:'',prev:''}, warmedFor='';""")

rep(r"""function enqueueTTS(text,voice,speed){ if(!text) return; initAudio(); const gen=ttsGen;
  const sp=speed||S.rate, ls=+(1/sp).toFixed(3);   // S.rate is speed; Piper's length_scale is its inverse
  const blobP=fetch('/speak',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text,voice:voice||S.voice,rate:ls})})
    .then(r=>r.ok?r.blob():null).catch(()=>null);
  ttsQueue.push({blobP,gen,speed:sp}); if(!ttsBusy) pumpTTS(); }""",
    r"""// Each request names this window and the reply it belongs to, so his server can drop it once it is no longer wanted;
// a dropped one (or one with nothing to say) comes back empty and is skipped.
function enqueueTTS(text,voice,speed){ if(!text) return; initAudio(); const gen=ttsGen;
  const sp=speed||S.rate, ls=+(1/sp).toFixed(3);   // S.rate is speed; Piper's length_scale is its inverse
  const body={text,voice:voice||S.voice,rate:ls}; if(SPEECH.cancel){ body.page=PAGE_ID.slice(0,40); body.gen=gen; }
  const item={gen,speed:sp,text,said:''}; let ac=null; try{ ac=new AbortController(); ttsAborts.push(ac); }catch(_){ ac=null; }
  ttsAsked=true;
  item.blobP=fetch('/speak',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),...(ac?{signal:ac.signal}:{})})
    .then(r=>{ if(!r.ok||r.status===204) return null;
      try{ const h=r.headers.get('X-Luke-Spoken'); if(h){ item.said=decodeURIComponent(h); if(gen===ttsGen) echoSaid=(echoSaid+' '+item.said).slice(-6000); } }catch(_){}
      return r.blob(); })
    .catch(()=>null).finally(()=>{ const i=ttsAborts.indexOf(ac); if(i>=0) ttsAborts.splice(i,1); });
  ttsQueue.push(item); if(!ttsBusy) pumpTTS(); }""")

rep(r"""    micPause(); speaking=true; app.classList.add('speaking'); setState('SPEAKING','on'); updateStop(); updateMic();
    await new Promise(res=>{ const url=URL.createObjectURL(blob);""",
    r"""    micPause(); speaking=true; app.classList.add('speaking'); setState('SPEAKING','on'); updateStop(); updateMic();
    nowSaying={text:item.said||item.text||'', prev:nowSaying.text};
    await new Promise(res=>{ const url=URL.createObjectURL(blob);""")

rep(r"""function ttsReset(){ ttsHeld=false; ttsGen++; ttsQueue.length=0; try{ if(audioEl){ audioEl.pause(); } }catch(_){} if(ttsResolve) ttsResolve(); speaking=false; app.classList.remove('speaking'); }
function speak(text,voice,speed){ const t=forSpeech(text); echoText=t; enqueueTTS(t,voice,speed); }""",
    r"""// Whatever he was saying is dropped for good (an interruption, STOP, a new turn, sleep): the requests already sent are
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
document.addEventListener('visibilitychange',()=>{ if(!document.hidden) warmVoice(); });""")

# ---- sleep: nothing more is wanted from the voice ---------------------------------------------------------------------
rep(r"""  for(let i=0;i<60 && (speaking||ttsBusy);i++) await new Promise(r=>setTimeout(r,250));   // let him finish saying it
  holdAbort(); micStop(); asleepPage=true;""",
    r"""  for(let i=0;i<60 && (speaking||ttsBusy);i++) await new Promise(r=>setTimeout(r,250));   // let him finish saying it
  ttsReset(); holdAbort(); micStop(); asleepPage=true;""")

rep(r"""  if(standby) return; setState(modelUp?'ONLINE':'LOADING MODEL', 'on'); if(S.micOn && !micActive) micStart();""",
    r"""  if(standby) return; setState(modelUp?'ONLINE':'LOADING MODEL', 'on'); if(S.micOn && !micActive) micStart(); if(was) warmVoice(true);""")

# ---- capture: more lead-in, a lower bar, the wait that ends an utterance ------------------------------------------------
rep(r"""const VAD={ block:512, rate:16000, startBlocks:3, endBlocks:32, preroll:12, maxBlocks:625, minVoiced:5 };   // one block = 32 ms; 5 blocks lets a lone "Luke" through""",
    r"""// One block = 32 ms; 5 loud blocks let a lone "Luke" through. preroll 24 keeps 0.67 s before the first loud sound, so a soft
// "Luke" is not cut off (his server removes the repeated name that a long lead-in used to cause). The wait that ends an
// utterance is the setting "How long he waits after you stop": Quick 24 blocks (0.77 s), Patient 32 (1.02 s). Not lower:
// at 0.64 s most half-second pauses split a sentence in two.
const VAD={ block:512, rate:16000, startBlocks:3, preroll:24, maxBlocks:625, minVoiced:5, get endBlocks(){ return S.endWait==='patient'?32:24; } };""")

rep(r"""// Called every 32 ms. Starts an utterance after ~100 ms of sound above the room's noise level (keeping the
// 400 ms before it, so the "L" of "Luke" is not cut off) and ends it after about a second of quiet.""",
    r"""// Called every 32 ms. Starts an utterance after ~100 ms of sound above the room's noise level (keeping the
// 670 ms before it, so a soft "Luke" is not cut off) and ends it after the chosen wait (VAD.endBlocks).""")

rep(r"""  const base=Math.max(0.012, vad.floor*3.2), loud=""",
    r"""  const base=Math.max(0.008, vad.floor*3.2), loud=""")

rep(r"""    if(!open && utt.length>125){ const opening=await whisper(utt.slice(0,94)); if(!startsWithWake(opening)){ updateMic(); return; } }""",
    r"""    if(!open && utt.length>VAD.preroll+VAD.endBlocks+81){ const opening=await whisper(utt.slice(0,VAD.preroll+82)); if(!startsWithWake(opening)){ updateMic(); return; } }   // more than about 2.6 s of speech""")

# ---- his own voice, and orders said over him -------------------------------------------------------------------------------
rep(r"""function soundsLikeHim(text){
  const words=t=>t.toLowerCase().replace(/[^a-z0-9' ]/g,' ').split(/\s+/).filter(Boolean), W=words(text), E=words(echoText);
  if(!W.length) return true; if(!E.length) return false;
  if(W.length<3) return false;
  let best=0; for(let i=0;i<W.length;i++) for(let j=0;j<E.length;j++){ let k=0; while(i+k<W.length && j+k<E.length && W[i+k]===E[j+k]) k++; if(k>best) best=k; }
  return best>=3 && best/W.length>=0.5; }""",
    r"""// It is compared with the reply as shown AND with the words his server gave the voice, which differ wherever a number,
// a unit or a path was put into words. A word or two is his only when he has that moment said exactly those words: that
// is what keeps the "Send it?" at the end of his own question from being taken as your "send it".
const heardWords=t=>String(t||'').toLowerCase().replace(/’/g,"'").replace(/[^a-z0-9' ]/g,' ').split(/\s+/).filter(Boolean);
function longestRun(W,E){ let best=0; for(let i=0;i<W.length;i++) for(let j=0;j<E.length;j++){ let k=0; while(i+k<W.length && j+k<E.length && W[i+k]===E[j+k]) k++; if(k>best) best=k; } return best; }
// The words he has just said: the piece being played, up to where it stands (it is paused while this is worked out), and the end of the one before.
function justSaid(){ const cur=heardWords(nowSaying.text), n=cur.length; let upto=n;
  try{ if(audioEl && audioEl.duration>0 && isFinite(audioEl.duration)) upto=Math.min(n, Math.ceil(n*audioEl.currentTime/audioEl.duration)+2); }catch(_){}
  return heardWords(nowSaying.prev).slice(-6).concat(cur.slice(Math.max(0,upto-10),upto)); }
function soundsLikeHim(text){
  const W=heardWords(text); if(!W.length) return true;
  if(W.length<3){ const J=justSaid(); return J.length>0 && longestRun(W,J)===W.length; }
  return [echoText, echoSaid].some(e=>{ const E=heardWords(e); if(!E.length) return false; const best=longestRun(W,E); return best>=3 && best/W.length>=0.5; }); }
// Said over him, however briefly, these are orders and not "be quiet": anything addressed to him by name, something he
// does himself (sleep, a briefing, a mode, a session), or the reply to a question of his that is open.
const NOISE_RE=/^(?:(?:h+m+|m+h*m+|u+h+|u+m+|e+r+m*|a+h+|o+h+|oo+h*|huh|eh|ha+|a+ha+|phew|ugh|whoa|wow|sorry|i'?m sorry|excuse me|bless you|you|the|a|i|and|so|oh no)[\s,.!?…-]*){1,3}$/i;
const QUIET_RE=/^(?:wait|hold on|hang on|stop)\b/i;                 // over him these still mean "be quiet and listen", even with a question open
function orderOverHim(said, body){
  if(said!==null && squash(body).length>=2) return true;
  if(SLEEP_RE.test(body)||BRIEF_RE.test(body)||(CFG&&CFG.modes&&MODE_RE.test(body))||START_RE.test(body)||RESUME_RE.test(body)) return true;
  if(QUIET_RE.test(body)) return false;
  const no=CANCEL_RE.test(body);
  return !!((pendingSend && (no||SEND_YES.test(body))) || (pendingStart && (no||says(START_YES,body))) || (pendingAccess && (no||says(YES_RE,body)))
    || (pendingAnswer && (no||LATER_RE.test(body)||REPLY_RE.test(body)))); }""")

rep(r"""      const said=afterName(text,true); const body=(said!==null?said:text).trim();
      if((voicedBlocks||0)<25 && !STOP_RE.test(body)){ stop(); followUntil=Date.now()+8000; setTimeout(updateMic,8100); updateMic(); return; }
      handleHeard(text,true); return; }                    // it was you: he yields, and your words are the new prompt""",
    r"""      // An order is kept however short it was (orderOverHim): it becomes a new turn and his old reply is not resumed.
      // A hum or a cough is nothing: he carries on. The second half of a sentence you paused in, said while he is still
      // thinking about the first half, is joined to it (the `more` branch in handleHeard).
      const said=afterName(text,true); const body=(said!==null?said:text).trim().replace(/’/g,"'");
      const order=orderOverHim(said, body);
      if((voicedBlocks||0)<25 && !STOP_RE.test(body) && !order){
        if(said===null && NOISE_RE.test(body)){ ttsRelease(); return; }
        if(said===null && !audible && busy && !greeting && lastTurn && lastTurn.voice && Date.now()-lastTurn.t<12000 && squash(body).length>=2 && !CANCEL_RE.test(body)){ handleHeard(text,true); return; }
        stop(); followUntil=Date.now()+8000; setTimeout(updateMic,8100); updateMic(); return; }
      handleHeard(text,true,order); return; }              // it was you: he yields, and your words are the new prompt""")

rep(r"""function handleHeard(t, open){ if(!t) return; const talking=speaking||ttsBusy; open=open||(armed&&!talking);""",
    r"""// fresh = an order said over him: a turn of its own, never joined to the request he was answering.
function handleHeard(t, open, fresh){ if(!t) return; const talking=speaking||ttsBusy; open=open||(armed&&!talking);""")

rep(r"""  const more = rest && (busy||talking) && lastTurn && lastTurn.voice && Date.now()-lastTurn.t<(talking?7000:12000);""",
    r"""  const more = !fresh && rest && (busy||talking) && lastTurn && lastTurn.voice && Date.now()-lastTurn.t<(talking?7000:12000);""")

bad = [(o[:70], s.count(o)) for o, n, c in R if s.count(o) != c]
if bad:
    print("NOT APPLIED; these did not match exactly once:")
    for b in bad:
        print("  ", b)
    sys.exit(1)
for o, n, c in R:
    s = s.replace(o, n)
io.open(P, "w", encoding="utf-8", newline="").write(s)
print("applied", len(R), "replacements;", len(s), "characters")
