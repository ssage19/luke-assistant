// ---------- hold-to-talk, the talk key, corrections and vocabulary ----------
// HOLD-TO-TALK: while the key (or the MIC button) is held, every block from the microphone goes straight into a
// buffer: no wake word, no waiting for a pause. Letting go sends it to /transcribe and on to handleHeard(), the
// same path as any other speech, so it opens no new way to an action. The words stay on this PC.
const holdOk=()=>!!(CFG&&CFG.stt&&CFG.stt.local&&navigator.mediaDevices&&window.AudioWorkletNode);
const holdKeyCode=()=>S.holdKey==='off'?'':(HOLD_KEYS[S.holdKey]?S.holdKey:'ControlRight');
function capFeed(b){ capRing.push(b); if(capRing.length>24) capRing.shift();   // the last 768 ms, so the start of a sentence is never lost
  if(WIZ.mic){ wizMicFeed(b); return; }                          // the setup wizard's microphone check has it
  if(tune.on){ tuneFeed(b); return; }                             // "Tune to my voice" has the microphone: no wake word, no hold, no interruption
  if(hold.on){ hold.blocks.push(b); hold.n++; return; }
  if((micActive&&micEngine==='local') || talkUntil) vadFeed(b); }
function holdFail(e){ if(e&&e.name==='AbortError') return;
  if(e&&(e.name==='NotAllowedError'||e.name==='SecurityError')) notify('Microphone blocked. Allow it via the address-bar icon, then try again.','warn','mic');
  else micSay(e); }                                              // the words hands-free uses, and the same one alert (20-microphone.js)
// Closes a microphone that was opened only for a hold or the talk key, a little later, so the next press is instant.
function holdClose(){ clearTimeout(holdCloseTimer); if(micActive&&micEngine==='local') return;
  holdCloseTimer=setTimeout(()=>{ if(!(micActive&&micEngine==='local') && !hold.on && !hold.opening && !talkUntil) localStop(); },HOLD.keepOpen); }
async function holdStart(src){
  if(hold.on||hold.opening||asleepPage||standby||!CFG||tune.on) return;
  if(!holdOk()){ $('heard').textContent='Hold-to-talk needs the private voice input on this PC'; return; }
  const wasTalking=speaking||ttsBusy, st0=[stateRaw(), $('dot').className.replace(/^dot\s*/,'')];
  if(wasTalking) ttsHold();                                   // he pauses the moment you start; he stops only if you go on to say something (Right Ctrl+C must not cost a reply)
  armed=false; clearTimeout(armTimer); followUntil=0; talkUntil=0; clearTimeout(holdCloseTimer);
  if(micEngine==='browser'&&recog){ try{recog.stop()}catch(_){} }
  if(!micCtx){ hold.opening=true; hold.cancelled=false;
    try{ await openCapture(); }catch(e){ hold.opening=false; ttsRelease(); holdFail(e); updateMic(); return; }
    hold.opening=false; resolveAlert('mic');
    if(hold.cancelled||asleepPage||standby){ hold.cancelled=false; ttsRelease(); holdClose(); return; } }   // let go (or the window lost focus) before the microphone was ready
  if(micCtx.state==='suspended') micCtx.resume().catch(()=>{});
  const floor=vad&&vad.floor; vadReset(); if(floor) vad.floor=floor;      // a half-heard hands-free sentence is dropped here, not sent twice
  const lead=Math.min(capRing.length,(wasTalking?0:HOLD.preroll)+Math.ceil((Date.now()-hold.downAt)/32));   // what was said since the key went down, and a moment before it
  hold.blocks=lead>0?capRing.slice(-lead):[]; hold.n=0; hold.src=src; hold.ending=false;
  hold.state=wasTalking?st0:[stateRaw(), $('dot').className.replace(/^dot\s*/,'')]; hold.on=true;
  app.classList.add('holding','listening'); $('micBtn').classList.add('hold');
  plate('HOLD · LISTENING','on'); $('heard').textContent='● Listening — let go when you’re done';
  hold.maxTimer=setTimeout(()=>holdEnd('max'),HOLD.maxMs); }
function holdEnd(why){                                           // why: 'up' | 'max' | 'cancel' | 'gone' (the microphone was unplugged)
  if(hold.opening){ hold.cancelled=true; return; }
  if(!hold.on||hold.ending) return;
  clearTimeout(hold.maxTimer); hold.ending=true;
  const held=Date.now()-hold.downAt, tooShort=why==='up'&&held<HOLD.minMs;
  speechEndAt=performance.now();                               // turn timing: you stopped when you let go
  const finish=()=>{ const blocks=hold.blocks, st=hold.state||['ONLINE','on'];
    hold.on=false; hold.ending=false; hold.blocks=[];
    const floor=vad&&vad.floor; vadReset(); if(floor) vad.floor=floor;
    app.classList.remove('holding'); $('micBtn').classList.remove('hold'); plate(st[0],st[1]); updateMic(); holdClose();
    if(micEngine==='browser'&&canListen()){ try{recog.start()}catch(_){} }
    if(why!=='gone'&&S.micOn&&!micActive&&micWait) micRetry();     // it opened for the hold, so hands-free can have it back too
    if(why==='cancel'||why==='gone'||tooShort||blocks.length<4){ ttsRelease(); /* nothing was said: he carries on where he paused */ if(why==='cancel'){ const note='Nothing sent'; $('heard').textContent=note; setTimeout(()=>{ if($('heard').textContent===note) updateMic(); },2500); } return; }
    $('heard').textContent='● Heard — working out what you said'; pulse($('micBtn'));      // the recording is taken: the talk button confirms it at once
    sttQueue=sttQueue.then(()=>holdTranscribe(blocks)).catch(()=>{}); };
  if(why==='up'&&!tooShort) setTimeout(finish,HOLD.tail); else finish(); }   // a moment more after letting go, so the last consonant is not cut
async function holdTranscribe(blocks){
  try{ const text=await whisper(blocks); resolveAlert('stt');
    if(squash(text).length<2){ ttsRelease(); const note='● I didn’t catch that'; $('heard').textContent=note; setTimeout(()=>{ if($('heard').textContent===note) updateMic(); },2500); return; }
    if(ttsHeld||speaking||ttsBusy||busy) stop();                  // you did say something: now he yields
    if(await termDictate(text)) return;                              // a session tab in front: the words are for it ("Luke, …" is still for him)
    keyTurn=true; try{ handleHeard(text,true); } finally{ keyTurn=false; } }
  catch(e){ ttsRelease(); updateMic(); notify('Voice input stopped: the transcriber on this PC did not answer.','warn','stt'); } }
function holdAbort(){ hold.keyDown=false; clearTimeout(hold.startTimer); clearTimeout(micPress); if(hold.on||hold.opening) holdEnd('cancel'); }
function otherField(){ const a=document.activeElement; return !!(a && a!==$('in') && !(a.classList&&a.classList.contains('xterm-helper-textarea')) && (/^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName)||a.isContentEditable)); }
document.addEventListener('keydown',e=>{
  const code=holdKeyCode();
  if(code && e.code===code){
    if(code!=='ControlRight') e.preventDefault();                // a function key must not do what the browser does with it
    if(e.repeat||hold.keyDown) return;                           // the keyboard repeating while it is held
    if(e.altKey||e.shiftKey||e.metaKey||(code!=='ControlRight'&&e.ctrlKey)) return;
    if(otherField()||asleepPage||standby) return;
    hold.keyDown=true; hold.downAt=Date.now(); hold.startTimer=setTimeout(()=>holdStart('key'),HOLD.delay); return; }
  if(e.key==='Escape' && (hold.on||hold.opening)){ e.preventDefault(); e.stopPropagation(); clearTimeout(hold.startTimer); holdEnd('cancel'); return; }
  if(hold.keyDown){ clearTimeout(hold.startTimer); if(hold.opening||(hold.on&&hold.src==='key')) holdEnd('cancel'); }   // Right Ctrl+C and the like: a shortcut, not talking
},true);
document.addEventListener('keyup',e=>{ const code=holdKeyCode(); if(!code||e.code!==code||!hold.keyDown) return;
  hold.keyDown=false; clearTimeout(hold.startTimer); if(hold.opening||(hold.on&&hold.src==='key')) holdEnd('up'); },true);
addEventListener('blur',holdAbort);
document.addEventListener('visibilitychange',()=>{ if(document.hidden) holdAbort(); });
// The MIC button: a click switches hands-free on or off as before; pressing and holding it talks.
(()=>{ const mb=$('micBtn');
  mb.onpointerdown=e=>{ if(e.button) return; micHeld=false; clearTimeout(micPress); try{ mb.setPointerCapture(e.pointerId); }catch(_){}
    const t0=Date.now(); micPress=setTimeout(()=>{ micHeld=true; hold.downAt=t0; holdStart('mouse'); },350); };
  mb.onpointerup=mb.onpointercancel=()=>{ clearTimeout(micPress); if(micHeld&&(hold.opening||(hold.on&&hold.src==='mouse'))) holdEnd('up'); };
  mb.onclick=()=>{ if(micHeld){ micHeld=false; return; } setMicOn(!S.micOn); };
  mb.oncontextmenu=e=>{ if(micHeld) e.preventDefault(); }; })();

// THE TALK KEY (Ctrl+Alt+Space from anywhere): his server brings the window forward and counts the press; the page
// then listens for eight seconds with no name needed, opening the microphone for that long if hands-free is off.
function talkSeen(t){ if(!t||typeof t.seq!=='number') return;
  if(talkSeq===null||t.seq<talkSeq){ const first=talkSeq===null; talkSeq=t.seq;   // the first reading, or his server restarted
    // ...unless the key was pressed moments ago and this window has only just opened: then the key is what opened it.
    if(first && t.seq>0 && t.age_s!=null && t.age_s<10 && Date.now()-pageT0<20000){ talkAtLoad=true; talkWake(); }
    return; }
  if(t.seq!==talkSeq){ talkSeq=t.seq; if(t.age_s!=null && t.age_s<6) talkWake(); } }
function talkWake(){ if(standby) return; if(asleepPage) wakePage(true); talkNow(); }      // asleep: he wakes without a word, and listens
async function talkCheck(){ if(asleepPage||standby||!CFG) return; try{ talkSeen((await (await fetch('/stats?v=awake')).json()).talk); }catch(e){} }
addEventListener('focus',talkCheck);                            // the key brings this window forward: look at once, not at the next poll
async function talkNow(){
  if(asleepPage||standby||hold.on||hold.opening||!CFG||tune.on) return;
  if(speaking||ttsBusy||busy) stop();
  if(!micActive){                                                // hands-free is off: the microphone is opened for this window only
    if(!holdOk()){ $('heard').textContent='The talk key needs the private voice input on this PC'; return; }
    clearTimeout(holdCloseTimer);
    try{ await openCapture(); }catch(e){ holdFail(e); return; }
    resolveAlert('mic');
    if(micCtx&&micCtx.state!=='running'){ micCtx.resume().catch(()=>{}); await new Promise(r=>setTimeout(r,400)); }
    if(!micCtx||asleepPage||standby||hold.on) return;
    if(micCtx.state!=='running'){                                // the browser wants one click in this window before it lets the microphone run
      $('heard').textContent='● Click this window once and I’ll listen'; holdClose();
      const go=()=>{ removeEventListener('pointerdown',go,true); if(micCtx&&Date.now()-t0<15000) talkNow(); }, t0=Date.now();
      addEventListener('pointerdown',go,true); setTimeout(()=>removeEventListener('pointerdown',go,true),15000); return; }
    const floor=vad&&vad.floor; vadReset(); if(floor) vad.floor=floor; vadPaused=false; }
  armed=false; clearTimeout(armTimer);
  if(!talkUntil) talkPrev=[stateRaw(), $('dot').className.replace(/^dot\s*/,'')];
  talkUntil=followUntil=Date.now()+8000; setState('LISTENING','on'); updateMic();
  clearTimeout(talkTimer); talkTimer=setTimeout(talkTick,400); }
function talkTick(){ if(!talkUntil) return;
  if((vad&&vad.utt) || Date.now()<talkUntil){ talkTimer=setTimeout(talkTick,400); return; }   // still inside the window, or you are in mid-sentence
  if(followUntil && followUntil<=Date.now()) followUntil=0;
  talkEnd(); holdClose(); }
function talkEnd(){ if(!talkUntil) return; talkUntil=0; clearTimeout(talkTimer);
  if(talkPrev && stateRaw()==='LISTENING') setState(talkPrev[0],talkPrev[1]);
  talkPrev=null; updateMic(); }

// CORRECTING WHAT HE MISHEARD. A line that came from your voice can be corrected: the text becomes a field, Enter
// sends the corrected words as the prompt (taking back the misheard turn if it was the latest), Esc leaves it alone.
// The two versions go to /vocab, where the short difference between them is learned for next time.
function heardInfo(text){ const L=lastHeard; if(!L||Date.now()-L.t>20000) return null;
  const t=squash(text), named=afterName(L.text,false);
  return t && (t===squash(L.text) || (named!==null && t===squash(named))) ? L : null; }
function showHeard(text){ const h=$('heard'), L=heardInfo(text); h.textContent='▸ '+text;
  if(L && L.fixed.length){ const s=document.createElement('span'); s.className='was'; s.textContent=' (heard '+L.fixed.map(f=>'“'+f.heard+'”').join(', ')+')'; h.appendChild(s); }
  heardShown={text, raw:L?L.raw:'', display:h.textContent}; heardMark(); }
function heardMark(){ const h=$('heard'), on=!!(heardShown && h.textContent===heardShown.display);
  h.classList.toggle('fixable',on); if(on) h.title='Click to correct what I heard'; else h.removeAttribute('title'); }
new MutationObserver(heardMark).observe($('heard'),{childList:true,characterData:true,subtree:true});
function markVoice(msgEl, text, raw){ const who=msgEl&&msgEl.querySelector('.who'); if(!who||who.querySelector('.fix')) return;
  msgEl.dataset.voice='1'; msgEl._heard={text, raw:raw||''};
  const f=document.createElement('span'); f.className='fix'; f.textContent='fix'; f.title='Correct what I heard'; f.onclick=()=>fixTurn(msgEl); who.appendChild(f); }
function fixField(text, done){ const ta=document.createElement('textarea'); ta.className='fixin'; ta.rows=1; ta.value=text; ta.spellcheck=false; ta.maxLength=2000;
  ta.setAttribute('aria-label','Correct what Luke heard'); ta.title='Enter sends the corrected words · Esc leaves it';
  let closed=false; const end=v=>{ if(closed) return; closed=true; done(v); };
  const fit=()=>{ ta.style.height='auto'; ta.style.height=Math.min(180,ta.scrollHeight+2)+'px'; };
  ta.addEventListener('keydown',e=>{ e.stopPropagation();
    if(e.key==='Enter'&&!e.shiftKey){ e.preventDefault(); end(ta.value); } else if(e.key==='Escape'){ e.preventDefault(); end(null); } });
  ta.addEventListener('input',fit); ta.addEventListener('blur',()=>setTimeout(()=>end(null),0)); setTimeout(fit,0);
  return ta; }
function fixTurn(msgEl){ const body=msgEl.querySelector('.body'), h=msgEl._heard; if(!body||!h||body.querySelector('.fixin')) return;
  const kept=[...body.childNodes];
  const ta=fixField(h.text, v=>{ body.replaceChildren(...kept); if(v!==null) applyFix(h, v, msgEl); });
  body.replaceChildren(ta); ta.focus(); }
$('heard').onclick=()=>{ const hs=heardShown, h=$('heard'); if(!hs||h.textContent!==hs.display||$('heardFix')) return;
  const ta=fixField(hs.text, v=>{ ta.remove(); h.style.display=''; if(v!==null) applyFix(hs, v, null); });
  ta.id='heardFix'; h.style.display='none'; h.before(ta); ta.focus(); };
function applyFix(h, meant, msgEl){ meant=(meant||'').trim(); if(!meant||meant===h.text.trim()) return;
  learnFix(h.raw||h.text, meant);
  if(standby||asleepPage) return;
  const t=lastTurn, latest=!!(t && (msgEl ? t.userEl===msgEl : (t.voice && t.text===h.text)));
  if(busy||speaking||ttsBusy) stop();
  if(latest){ runId++;                                           // whatever he was still writing for the misheard words is dropped
    const n=history.length; if(n>1 && history[n-1].role==='assistant' && history[n-2].role==='user' && history[n-2].content===t.text) history.pop();
    retract(t); lastTurn=null; }
  heardShown=null; $('heard').textContent=''; send(meant); }
function learnFix(heard, meant){ if(heard.length<=400 && meant.length<=400) postVocab({learn:{heard, meant}}); }

// VOCABULARY: the names he should always get right, and the corrections he has learned (Settings > Advanced).
setTimeout(()=>{ try{ brainMemory(); }catch(e){} }, 3000);
async function loadVocab(){ try{ brainMemory(); }catch(e){} try{ const d=await (await fetch('/vocab')).json(); vocab={words:d.words||[], fixes:d.fixes||[], projects:d.projects||[]}; }catch(e){} renderVocab(); }
async function postVocab(body){ try{ const d=await (await fetch('/vocab',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})).json();
    if(Array.isArray(d.words)){ vocab={words:d.words, fixes:d.fixes||[], projects:d.projects||vocab.projects||[]}; renderVocab(); } return d; }catch(e){ return null; } }
function renderVocab(){ const w=$('vocList'), f=$('fixList'); if(!w||!f) return;
  // The board's project names come first, read-only: the recogniser favours them already (luke_hear.project_names).
  const own=new Set(vocab.words.map(x=>String(x).toLowerCase())), pj=(vocab.projects||[]).filter(x=>!own.has(String(x).toLowerCase()));
  w.innerHTML=pj.map(x=>`<div class="listrow projname"><span>${esc(x)}</span><i>from your projects</i></div>`).join('')+
    (vocab.words.length?vocab.words.map((x,i)=>`<div class="listrow"><span>${esc(x)}</span><b data-i="${i}" title="Remove this name">✕</b></div>`).join(''):`<div class="listempty">${pj.length?'None of your own yet. Add':'None yet. Add'} the project, product and people names he keeps getting wrong.</div>`);
  w.querySelectorAll('b[data-i]').forEach(b=>b.onclick=()=>postVocab({remove:vocab.words[+b.dataset.i]}));
  const low=vocab.words.map(x=>' '+x.toLowerCase()+' '), used=x=>x.n>=2 || low.some(k=>(' '+String(x.meant).toLowerCase()+' ').includes(k));
  f.innerHTML=vocab.fixes.length?vocab.fixes.map((x,i)=>`<div class="listrow"><span>“${esc(x.heard)}” → ${esc(x.meant)} <i>${used(x)?'in use':'seen once — used after one more correction'}</i></span><b data-i="${i}" title="Forget this correction">✕</b></div>`).join(''):'<div class="listempty">None yet. Click “fix” beside anything he misheard and he learns from it.</div>';
  f.querySelectorAll('b').forEach(b=>b.onclick=()=>postVocab({forget_fix:vocab.fixes[+b.dataset.i].heard})); }
async function refreshCfg(){ try{ const c=await (await fetch('/config')).json(); if(CFG&&c){ CFG.autolink=c.autolink; CFG.talkKey=c.talkKey; fillAdvanced(); } }catch(e){} }

