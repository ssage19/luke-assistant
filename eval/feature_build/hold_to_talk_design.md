# Hold-to-talk: implementation plan for `ui\index.html` (and one optional server piece)
Line numbers are the page as of 2026-12-13 (microphone section 1107-1262). Nothing below has been built or tested.
## 1. Which key
- **Default: hold Right Ctrl** (`e.code==='ControlRight'`, never `e.key`, so Left Ctrl is unaffected; AltGr reports
  `ControlLeft`+`AltRight`, so it does not trigger). It types nothing, so it works with the caret in `#in`, `#memIn`, `#accIn`.
- Not backquote (it types a character). Not F1/F3/F5/F6/F7/F10/F11/F12 (Edge uses them). **F9** is free: the alternative.
- New setting `holdKey` in `DEF` (line 404): `'ControlRight'` (default) | `'F9'` | `'off'`; one `<select id="s-holdkey">` in the
  drawer, wired in `applySettingsUI()`. Mention it in the `.hint` line. **Mouse: press and hold `#micBtn`**; a click still toggles.
## 2. State (new, next to line 1111)
```js
let hold={on:false, src:'', n:0, blocks:[], maxTimer:null, startTimer:null, keyDown:false, opening:false, cancelled:false, state:null};
let capRing=[], holdCloseTimer=null;   // capRing: the last 16 blocks (512 ms) of audio, kept whenever capture is running
const HOLD={delay:150, minBlocks:8 /*256 ms*/, maxMs:30000, preroll:8 /*256 ms*/, tail:200, keepOpen:15000};
```
## 3. Capture path (reuse `localStart`, do not copy it)
- Split `localStart()` in two. `openCapture()` = its `try` body up to and including `micCtx.resume()` (getUserMedia, AudioContext
  at `VAD.rate`, worklet, `micAnalyser`); it throws on failure and sets nothing else. `localStart()` = `await openCapture()` +
  `micEngine='local'; resolveAlert(...)` + the existing `catch` (which may set `S.micOn=false` or fall back to `browserStart()`).
- Replace `node.port.onmessage=e=>{ if(micActive) vadFeed(e.data); }` with `e=>capFeed(e.data)`:
```js
function capFeed(b){ capRing.push(b); if(capRing.length>16) capRing.shift();
  if(hold.on){ hold.blocks.push(b); hold.n++; return; }          // straight to the hold buffer: no wake word, no silence detector
  if(micActive || talkOpen()) vadFeed(b); }
```
- **Hands-free mic off** (`micCtx===null`): `holdStart` does `hold.opening=true; await openCapture()`. The first press costs the
  getUserMedia + worklet start (a few hundred ms, no pre-roll available); after release the capture is kept for `HOLD.keepOpen`
  so the next press is instant, then `localStop()` runs **only if `!micActive`** (`holdCloseTimer`). `S.micOn` is never changed.
  `NotAllowedError`/`SecurityError`: `notify('Microphone blocked…','warn','mic')` (the existing text), abandon the hold, leave
  `S.micOn` alone. Any other error: `notify(...,'warn','stt')`; do **not** fall back to the browser engine for a hold.
## 4. Start and end (at the 30 s cap the words are sent, not dropped; a press under 256 ms does nothing)
```js
async function holdStart(src){                       // src: 'key' | 'mouse'
  if(hold.on||hold.opening||asleepPage||standby||S.holdKey==='off'&&src==='key') return;
  if(!(CFG&&CFG.stt&&CFG.stt.local&&navigator.mediaDevices&&window.AudioWorkletNode)){ $('heard').textContent='Hold-to-talk needs the private voice input on this PC'; return; }
  if(speaking||ttsBusy||busy) stop();                // he goes quiet at key-down (stop() also aborts the reply being written)
  armed=false; clearTimeout(armTimer); followUntil=0; clearTimeout(holdCloseTimer);
  if(micEngine==='browser'){ try{recog.stop()}catch(_){} }     // see edge cases
  if(!micCtx){ hold.opening=true; try{ await openCapture(); }catch(e){ hold.opening=false; /* notify as in 3 */ return; }
               hold.opening=false; if(hold.cancelled){ hold.cancelled=false; holdClose(); return; } }
  const floor=vad&&vad.floor; vadReset(); if(floor) vad.floor=floor;      // a half-heard hands-free utterance is dropped, not sent twice
  hold.blocks=capRing.slice(-(HOLD.preroll+(src==='key'?5:11)));          // pre-roll + the 150/350 ms press delay
  hold.n=0; hold.src=src; hold.on=true; hold.state=[$('statetext').textContent, $('dot').className.replace('dot ','')];
  app.classList.add('holding','listening'); $('micBtn').classList.add('hold');
  setState('HOLD — LISTENING','on'); $('heard').textContent='● holding — go ahead';
  hold.maxTimer=setTimeout(()=>holdEnd('max'),HOLD.maxMs); }
function holdEnd(why){                               // why: 'up' | 'max' | 'cancel'
  if(hold.opening){ hold.cancelled=true; return; } if(!hold.on) return;
  clearTimeout(hold.maxTimer);
  const finish=()=>{ const blocks=hold.blocks, n=hold.n; hold.on=false; hold.blocks=[]; vadReset();
    app.classList.remove('holding'); $('micBtn').classList.remove('hold'); setState(...hold.state); updateMic(); holdClose();
    if(why==='cancel'||n<HOLD.minBlocks){ $('heard').textContent=why==='cancel'?'▸ let go — nothing sent':''; return; }
    $('heard').textContent='… working out what you said';
    sttQueue=sttQueue.then(()=>holdTranscribe(blocks)).catch(()=>{}); };
  why==='up' ? setTimeout(finish,HOLD.tail) : finish(); }      // 200 ms more after key-up: the last consonant is not cut
function holdClose(){ clearTimeout(holdCloseTimer); if(!micActive) holdCloseTimer=setTimeout(()=>{ if(!micActive&&!hold.on&&!talkOpen()) localStop(); },HOLD.keepOpen); }
async function holdTranscribe(blocks){
  try{ const text=await whisper(blocks); resolveAlert('stt');             // POST /transcribe; 30 s is 960 KB, under the 2 MB limit
    if(squash(text).length<2){ $('heard').textContent='● I didn’t catch that'; setTimeout(updateMic,2500); return; }
    handleHeard(text,true); }
  catch(e){ updateMic(); notify('Voice input stopped: the transcriber on this PC did not answer.','warn','stt'); } }
```
- **Why `handleHeard(text,true)` and not `send`**: it removes a leading "Luke," (`afterName(t,true)`), treats "stop"/"never mind"
  as silence (`STOP_RE`), joins a continuation to the previous voice turn, and calls `send(rest,undefined,true)` so the turn
  counts as the user's own spoken words for `DO_GATE` and "send it" confirmation. Hold-to-talk adds **no** new path to an action.
## 5. Keys and mouse (replace line 1352; add listeners beside line 1384)
```js
const isHold=e=>S.holdKey!=='off' && e.code===S.holdKey;
document.addEventListener('keydown',e=>{
  if(isHold(e)){ if(e.code==='F9') e.preventDefault();
    if(e.repeat||hold.keyDown) return;                                    // auto-repeat while held
    if(e.altKey||e.shiftKey||e.metaKey) return;
    hold.keyDown=true; hold.startTimer=setTimeout(()=>holdStart('key'),HOLD.delay); return; }
  if(hold.keyDown){ clearTimeout(hold.startTimer); if(hold.on&&hold.src==='key') holdEnd('cancel'); }   // Right Ctrl+C etc.: a shortcut, not talking
},true);
document.addEventListener('keyup',e=>{ if(!isHold(e)) return; hold.keyDown=false; clearTimeout(hold.startTimer);
  if(hold.opening||hold.on&&hold.src==='key') holdEnd('up'); },true);
const holdAbort=()=>{ hold.keyDown=false; clearTimeout(hold.startTimer); clearTimeout(micPress); if(hold.on||hold.opening) holdEnd('cancel'); };
addEventListener('blur',holdAbort); document.addEventListener('visibilitychange',()=>{ if(document.hidden) holdAbort(); });
let micPress=null, micHeld=false; const mb=$('micBtn');
mb.onpointerdown=e=>{ if(e.button) return; micHeld=false; try{mb.setPointerCapture(e.pointerId)}catch(_){}
  micPress=setTimeout(()=>{ micHeld=true; holdStart('mouse'); },350); };
mb.onpointerup=mb.onpointercancel=()=>{ clearTimeout(micPress); if(micHeld&&(hold.on||hold.opening)&&(hold.src==='mouse'||hold.opening)) holdEnd('up'); };
mb.onclick=()=>{ if(micHeld){ micHeld=false; return; } setMicOn(!S.micOn); };
mb.oncontextmenu=e=>{ if(micHeld) e.preventDefault(); };
```
The existing `Escape` branch (line 1385) gains a first test: `if(hold.on) holdEnd('cancel');`.
## 6. What the user sees
- Plate `HOLD — LISTENING` via `setState`, restored from `hold.state` on release. While `hold.on`, `setState` from anywhere else
  stores into `hold.state` and returns, and `updateMic()` skips its `#heard` and `app.listening` lines. No sound, no alert.
- Line turns green: in `draw()` add `const ho=app.classList.contains('holding')` and use `(li||ho)` where `li` selects
  `micAnalyser` data and `'93,242,182'`. CSS: `.app.holding .dot.on{background:var(--good); box-shadow:0 0 10px var(--good)}`,
  `.tbtn.mic.hold{color:var(--good); border-color:rgba(93,242,182,.7); background:rgba(93,242,182,.18)}`.
## 7. Edge cases
- **Key repeat**: `e.repeat` and `hold.keyDown` ignored. **Blur / hidden / missed key-up**: cancelled, nothing sent (never act on
  half a sentence); the 30 s cap is the last resort. **Focus in `#in`**: works; the box is neither read nor changed, and
  Right Ctrl+C/V still work (the second key cancels the hold; the shortcut is not prevented).
- **Asleep / standby page**: `holdStart` returns before the microphone is opened; call `holdAbort()` from `bc.onmessage`
  (line 460) and from `goToSleep` in case it happens while held. **`busy`**: the reply is stopped, as with a spoken interruption.
- **Browser engine** (`S.stt==='browser'` or the fallback): the hold still records through `openCapture()` and `/transcribe`;
  `recog` is stopped for the hold, restarted on release (`if(canListen()) recog.start()`), and `recog.onresult` returns early
  while `hold.on`. With no local engine or no `AudioWorkletNode` it is unavailable and says so; audio never goes to the vendor.
- **Hands-free running**: an utterance the VAD had begun is dropped at key-down (its audio is in `capRing`, so the hold has it);
  `sttQueue` keeps order. **`ttsHeld`** is cleared by `stop()`->`ttsReset()`, so `ttsRelease()` cannot resume him in mid-hold.
## 8. Optional: global "talk now" key (window not focused; key-down only, so a tap that opens an 8 s window)
- `luke_desktop.start_hotkey(spec, on_press=None, hk_id=1)`: pass `hk_id` to `RegisterHotKey`, call `on_press()` if given, else
  `show(toggle=True)`. One thread per key (registration and `GetMessageW` must share a thread). `MOD_NOREPEAT` is already set.
- `luke_server.py`: `_TALK={"seq":0}`; `talk_now()`: no page awake (`time.time()-_PAGE["awake"]>6`) -> do what the wake phrase
  does; else `luke_desktop.show()` and `_TALK["seq"]+=1`. Registered only if `luke_state.json` has `"talk_hotkey"` (suggest
  `"ctrl+alt+space"`). Add `"talk":{"seq":n}` to `/stats` and a `GET /talk` returning the same.
- Page: `let talkSeq=null, talkUntil=0; const talkOpen=()=>Date.now()<talkUntil || !!(talkUntil&&vad&&vad.utt);` Compare `seq` in
  `pollStats` and in a `focus` listener that fetches `/talk` (not `pollStats()`: it re-arms its own timer); first value is a
  baseline, as with `wakeSeq`. `talkNow()`: `if(asleepPage||standby||hold.on) return; if(speaking||ttsBusy||busy) stop();`
  `if(!micCtx) await openCapture(); talkUntil=followUntil=Date.now()+8000; setState('LISTENING','on');` The ordinary `vadFeed`
  takes one utterance, no name needed; `transcribeUtterance` starts `if(!micActive && !talkOpen())`. Afterwards, or after 8 s
  with nothing started: `talkUntil=0`, restore the plate, `holdClose()`.
- Unverified: an `AudioContext` made with no gesture may stay `suspended`; if so say "click here or hold Right Ctrl" and close the mic.
## 9. Tests (Playwright; stub `getUserMedia` with an oscillator stream and `/transcribe` with fixed text; `code:'ControlRight'`)
Plate and `app.holding` during the hold; one POST after key-up, `send` with `viaVoice===true`; under 256 ms, `repeat:true`, a
second key, `blur`, asleep, standby -> no POST; `S.micOn` unchanged and `micCtx` null 15 s later; 35 s hold -> one POST of 30 s.
