import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
# Applies the hold-to-talk / corrections / vocabulary changes to ui\index.html. Every anchor must occur exactly once.
import sys
from pathlib import Path

P = Path(r"D:\LUKE\interface\ui\index.html")
s = P.read_bytes().decode("utf-8")
assert "\r" not in s
if "holdtalk" in s or "function holdStart" in s:
    sys.exit("already patched")
block = Path(r"D:\LUKE\eval\feature_build\holdtalk_block.js").read_text(encoding="utf-8")


def one(a):
    n = s.count(a)
    if n != 1:
        sys.exit("anchor occurs %d times: %r" % (n, a[:90]))


def rep(a, b):
    global s
    one(a)
    s = s.replace(a, b)


def after_line(a, text):
    """Insert text as new line(s) after the line containing the anchor."""
    global s
    one(a)
    i = s.index("\n", s.index(a)) + 1
    s = s[:i] + text + s[i:]


def span(a, b, text):
    """Replace from the start of anchor a up to (not including) anchor b."""
    global s
    one(a)
    one(b)
    i, j = s.index(a), s.index(b)
    assert i < j
    s = s[:i] + text + s[j:]


# 1. CSS
after_line("  .heard{font:400 14px var(--body); color:var(--mic);", """  .heard.fixable{cursor:pointer} .heard.fixable:hover{text-decoration:underline dotted; text-underline-offset:4px}
  .heard .was{color:var(--steel); text-shadow:none; font-size:12.5px}
  .who .fix{font:400 10px var(--mono); letter-spacing:.08em; color:var(--steel); cursor:pointer; opacity:0; transition:.15s}
  .msg:hover .who .fix{opacity:.85} .who .fix:hover{color:var(--mic)}
  .fixin{display:block; width:100%; box-sizing:border-box; background:var(--bg); border:1px solid rgba(93,242,182,.55); border-radius:0; color:var(--ink); padding:7px 10px; font:400 15.5px/1.45 var(--body); resize:none; outline:none; box-shadow:0 0 14px rgba(93,242,182,.12); white-space:pre-wrap}
  #heardFix{margin-bottom:6px}
  .app.holding .dot.on{background:var(--good); box-shadow:0 0 10px var(--good)}
  .tbtn.mic{touch-action:none}
  .tbtn.mic.hold{color:var(--good); border-color:rgba(93,242,182,.7); background:rgba(93,242,182,.18); text-shadow:0 0 10px rgba(93,242,182,.6)}
  .listrow i{font-style:normal; color:var(--steel); font-size:12px; white-space:nowrap}
""")

# 2. hint line
rep("<b>MIC</b> hands-free: say “Luke, …”", "<span id=\"holdHint\"></span><b>MIC</b> hands-free: say “Luke, …”")

# 3. settings select
after_line("<option value=\"browser\">Browser speech service (sends audio out)</option></select></div>",
           "  <div class=\"set\"><label>Hold-to-talk key</label><select id=\"s-holdkey\"><option value=\"ControlRight\">Right Ctrl — hold it, talk, let go (recommended)</option><option value=\"F9\">F9</option><option value=\"off\">Off</option></select><div class=\"rangeends\"><span>pressing and holding MIC does the same</span></div></div>\n")

# 4. vocabulary lists
after_line("<span class=\"askbtn\" id=\"accAdd\">ALLOW</span></div>", """    <div class="advlbl" style="margin-top:18px">Names he should always get right</div>
    <div id="vocList"></div>
    <div class="addrow"><input id="vocIn" placeholder="A name, e.g. Yarrow Panel" maxlength="40"><span class="askbtn" id="vocAdd">ADD</span></div>
    <div class="advlbl" style="margin-top:18px">Corrections he has learned from you</div>
    <div id="fixList"></div>
""")

# 5-6. settings default and early state
rep("length:'brief', v:4};", "length:'brief', holdKey:'ControlRight', v:4};")
after_line("let S=loadSettings();", """// Hold-to-talk, the talk key and corrections (the code is beside the microphone section; the state is here because setState reads it).
let hold={on:false, src:'', n:0, blocks:[], maxTimer:null, startTimer:null, keyDown:false, opening:false, cancelled:false, ending:false, state:null, downAt:0};
let capRing=[], holdCloseTimer=null, micPress=null, micHeld=false, talkSeq=null, talkUntil=0, talkTimer=null, talkPrev=null;
let lastHeard=null, heardShown=null, voiceTurn=null, vocab={words:[],fixes:[]};
const HOLD={delay:150, minMs:250, maxMs:30000, preroll:8, tail:200, keepOpen:15000}, HOLD_KEYS={ControlRight:'Right Ctrl', F9:'F9'};
""")

# 7. the plate
rep("function setState(t,c){ $('statetext')",
    "function setState(t,c){ if(hold.on){ hold.state=[t,c||'']; return; } plate(t,c); }   // while a key is held the plate says so; the state underneath is kept for afterwards\nfunction plate(t,c){ $('statetext')")

# 8. standby, sleep
rep("try{ stop(); micStop(); }catch(_){} $('standby')", "try{ holdAbort(); stop(); micStop(); }catch(_){} $('standby')")
rep("  micStop(); asleepPage=true;", "  holdAbort(); micStop(); asleepPage=true;")

# 9. boot
rep("prior.forEach(m=>addMsg(m.role,m.content,{time:m.t}));",
    "prior.forEach(m=>{ const b=addMsg(m.role,m.content,{time:m.t}); if(m.v && m.role==='user') markVoice(b.parentElement, m.content, m.h||''); });")
rep("await Promise.all([loadNotes(), loadAccess()]);", "await Promise.all([loadNotes(), loadAccess(), loadVocab()]);")

# 10. addMsg
rep("  $('log').appendChild(el); $('log').scrollTop=1e9; return body; }",
    "  if(role==='user' && !opts.time && voiceTurn && voiceTurn.text===text) markVoice(el, text, voiceTurn.raw);   // said aloud: it can be corrected\n  $('log').appendChild(el); $('log').scrollTop=1e9; return body; }")

# 11. pollStats
rep("else if(s.wake.seq!==wakeSeq){ wakeSeq=s.wake.seq; wakePage(); } }",
    "else if(s.wake.seq!==wakeSeq){ wakeSeq=s.wake.seq; wakePage(); } }\n    talkSeen(s.talk);                                           // the talk key was pressed")

# 13. send
rep("text=(text!==undefined?text:ta.value).trim(); if(!text||!CFG||standby||asleepPage) return;",
    "text=(text!==undefined?text:ta.value).trim(); if(!text||!CFG||standby||asleepPage) return;\n  voiceTurn=viaVoice?{text, raw:(heardInfo(text)||{}).raw||''}:null;   // lets the line be corrected if he misheard it")
rep("closeAlerts(); ta.value=''; autoGrow(); $('heard').textContent=''; hideChips();\n  ttsReset();",
    "closeAlerts(); ta.value=''; autoGrow(); if(viaVoice) showHeard(text); else $('heard').textContent=''; hideChips();\n  ttsReset();")
rep("const userEl=addMsg('user',text).parentElement; history.push({role:'user',content:text,t:Date.now()}); saveHistory(); const uMsg",
    "const userEl=addMsg('user',text).parentElement; history.push({role:'user',content:text,t:Date.now(), ...(viaVoice?{v:1, ...(voiceTurn&&voiceTurn.raw?{h:voiceTurn.raw}:{})}:{})}); saveHistory(); const uMsg")

# 14. whisper keeps what the server corrected
rep("if(!r.ok) throw new Error('transcribe '+r.status); return (await r.json()).text||''; }",
    "if(!r.ok) throw new Error('transcribe '+r.status); const d=await r.json();\n  lastHeard={text:d.text||'', raw:d.raw||'', fixed:Array.isArray(d.fixed)?d.fixed.filter(f=>f&&typeof f.heard==='string'):[], t:Date.now()};   // raw and fixed: only when a learned correction was applied\n  return d.text||''; }")

# 15-16. the talk window in the silence detector
rep("vad.barge=speaking||ttsBusy||busy;", "vad.barge=speaking||ttsBusy||busy; vad.talk=Date.now()<talkUntil;")
rep("const utt=vad.utt, voiced=vad.voiced, barge=vad.barge; vad.utt=null; vad.voiced=0; vad.quiet=0; vad.barge=false;",
    "const utt=vad.utt, voiced=vad.voiced, barge=vad.barge, talk=!!vad.talk||Date.now()<talkUntil; vad.utt=null; vad.voiced=0; vad.quiet=0; vad.barge=false; vad.talk=false;")
rep("sttQueue=sttQueue.then(()=>transcribeUtterance(utt,barge,voiced)).catch(()=>{});", "sttQueue=sttQueue.then(()=>transcribeUtterance(utt,barge,voiced,talk)).catch(()=>{});")
rep("async function transcribeUtterance(utt, barge, voicedBlocks){\n  if(!micActive){ if(barge) ttsRelease(); return; }\n  const open=barge || armed || Date.now()<followUntil;",
    "async function transcribeUtterance(utt, barge, voicedBlocks, talk){\n  if(!micActive && !talk){ if(barge) ttsRelease(); return; }\n  if(talk && talkUntil) talkUntil=1;                         // the talk key's window took its one sentence\n  const open=barge || armed || talk || Date.now()<followUntil;")

# 17. capture: opened once, shared by hands-free, hold-to-talk and the talk key
span("async function localStart(){", "\n// ----- BROWSER engine (fallback)", """// The microphone is opened in one place, for hands-free listening, hold-to-talk and the talk key alike. A second
// caller while it is opening waits for the same one; closing it while it opens abandons that attempt.
let capOpening=null, capGen=0, capPrev=null;
function openCapture(){ if(micCtx) return Promise.resolve();
  if(!capOpening){ const p=capOpen(), clear=()=>{ if(capOpening===p) capOpening=null; }; capOpening=p; p.then(clear,clear); }
  return capOpening; }
async function capOpen(){ const gen=capGen; let stream=null, cx=null;
  try{
    stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true,channelCount:1}});
    cx=new AudioContext({sampleRate:VAD.rate});
    await cx.audioWorklet.addModule(URL.createObjectURL(new Blob([CAP_WORKLET],{type:'application/javascript'})));
    if(gen!==capGen){ const e=new Error('closed while opening'); e.name='AbortError'; throw e; }
    const src=cx.createMediaStreamSource(stream), node=new AudioWorkletNode(cx,'cap'), mute=cx.createGain(), an=cx.createAnalyser(); mute.gain.value=0;
    an.fftSize=128; an.smoothingTimeConstant=.72;
    src.connect(an); src.connect(node); node.connect(mute); mute.connect(cx.destination);   // muted path keeps the graph running
    node.port.onmessage=e=>capFeed(e.data);
    if(micEngine==='browser') capPrev=[micAnalyser,micFreq];     // the browser engine's own meter comes back when this closes
    micStream=stream; micCtx=cx; micAnalyser=an; micFreq=new Uint8Array(an.frequencyBinCount); capRing=[];
    if(cx.state==='suspended') cx.resume().catch(()=>{});
  }catch(e){ try{ stream&&stream.getTracks().forEach(t=>t.stop()); }catch(_){} try{ cx&&cx.close(); }catch(_){} throw e; } }
async function localStart(){
  try{
    clearTimeout(holdCloseTimer); await openCapture();
    if(!micActive){ holdClose(); return; }                       // switched off again while it was opening
    vadReset(); vadPaused=false;
    micEngine='local'; resolveAlert('mic'); resolveAlert('stt');
  }catch(e){ if(e&&e.name==='AbortError') return;
    localStop();
    if(e && (e.name==='NotAllowedError'||e.name==='SecurityError')){ micActive=false; S.micOn=false; saveSettings(); notify('Microphone blocked. Allow it via the address-bar icon, then toggle MIC again.','warn','mic'); }
    else { notify('Private voice input could not start, so the browser’s speech service is being used instead.','warn','stt'); browserStart(); } }
  updateMic();
}
function localStop(){ capGen++; clearTimeout(holdCloseTimer); try{ micStream&&micStream.getTracks().forEach(t=>t.stop()); }catch(_){} try{ micCtx&&micCtx.close(); }catch(_){}
  micStream=null; micCtx=null; vad=null; capRing=[];
  if(capPrev){ micAnalyser=capPrev[0]; micFreq=capPrev[1]; capPrev=null; } else if(micEngine!=='browser') micAnalyser=null; }
""")

# 18-19. shared controls
rep("function micStop(){ micActive=false; armed=false;", "function micStop(){ micActive=false; armed=false; talkUntil=0;")
span("function updateMic(){", "// \"Luke\" is often transcribed as", """function updateMic(){ $('micBtn').classList.toggle('on',S.micOn); $('t-mic').classList.toggle('on',S.micOn);
  $('micBtn').title = (micEngine==='browser' ? 'Listening through the browser’s speech service' : 'Private: your voice is transcribed on this PC')+' · click: hands-free on or off · press and hold: talk';
  if(hold.on) return;                                            // a held key owns the line and the plate until it is let go
  const on=S.micOn||!!talkUntil; app.classList.toggle('listening',on&&!speaking);
  if(!speaking && !ttsHeld) $('heard').textContent = on ? ((armed||Date.now()<followUntil)?'● Listening — go ahead':'Say “Luke, …” and your request') : ''; }
""")

# 20. handleHeard shows what was heard, with any correction applied
rep("if(rest){ $('heard').textContent='▸ '+rest; send(rest, undefined, true); }", "if(rest){ showHeard(rest); send(rest, undefined, true); }")

# 21. the new block
one("// ---------- visualizer ----------")
s = s.replace("// ---------- visualizer ----------", block + "// ---------- visualizer ----------")

# 22-23. settings
rep("$('s-rate').value=S.rate; $('s-length').value=S.length||'brief';",
    "$('s-rate').value=S.rate; $('s-length').value=S.length||'brief';\n  $('s-holdkey').value=holdKeyCode()||'off'; $('holdHint').innerHTML='<b>Hold '+(HOLD_KEYS[holdKeyCode()]||'MIC')+'</b> talk · ';")
rep("renderNotes(); renderAccess(); const c=CFG", "renderNotes(); renderAccess(); renderVocab(); const c=CFG")
rep("    ['Throttle triggers',", """    ['Hold to talk',holdKeyCode()?'hold '+HOLD_KEYS[holdKeyCode()]+' (or press and hold MIC), talk, let go — no name needed, nothing leaves this PC':'key off — press and hold MIC instead'],
    ['Talk key',c.talkKey&&c.talkKey.ok?c.talkKey.hotkey+' from anywhere — brings him forward and listens for 8 seconds':'not available'+(c.talkKey&&c.talkKey.error?': '+c.talkKey.error:'')],
    ['New Claude sessions',c.autolink?'link to Luke automatically when you type claude in PowerShell — to undo, run install_autolink.ps1 -Remove in Luke’s interface folder':'not linked automatically — run install_autolink.ps1 in Luke’s interface folder to switch that on'],
    ['Names and corrections',vocab.words.length+' names, '+vocab.fixes.length+' learned corrections — listed below'],
    ['Throttle triggers',""")

# 24-26. wiring
rep("$('micBtn').onclick=()=>setMicOn(!S.micOn);\n", "$('s-holdkey').onchange=e=>{ holdAbort(); S.holdKey=e.target.value; saveSettings(); applySettingsUI(); fillAdvanced(); };\n")
rep("if(open)fillAdvanced(); };", "if(open){ fillAdvanced(); loadVocab(); refreshCfg(); } };")
after_line("$('accIn').addEventListener('keydown',e=>{ if(e.key==='Enter') $('accAdd').click(); });",
           "$('vocAdd').onclick=async()=>{ const v=$('vocIn').value.trim(); if(!v) return; const d=await postVocab({add:v}); if(d&&d.ok){ $('vocIn').value=''; fillAdvanced(); } else showToast('That can’t be added: '+((d&&d.error)||'the LUKE server did not answer')+'.','crit'); };\n"
           "$('vocIn').addEventListener('keydown',e=>{ if(e.key==='Enter') $('vocAdd').click(); });\n")

P.write_bytes(s.encode("utf-8"))
print("patched", len(s))
