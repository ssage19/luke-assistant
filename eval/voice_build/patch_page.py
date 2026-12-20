"""Adds "Tune to my voice" to ui\\index.html: stored listening settings (bar, lead-in, bar while he talks, a third end
wait), the Settings row, the panel, and the recording flow. Defaults are today's constants."""
import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
from pathlib import Path

P = Path(r"D:\LUKE\interface\ui\index.html")
s = P.read_bytes().decode("utf-8")
CRLF = "\r\n" in s
s = s.replace("\r\n", "\n")
assert "tuneFeed" not in s, "already patched"


def rep(old, new, count=1):
    global s
    assert s.count(old) == count, (old[:70], s.count(old))
    s = s.replace(old, new)


# ---- settings: the cutter's numbers become stored settings, with today's values as the defaults
rep("holdKey:'ControlRight', endWait:'quick', v:4}",
    "holdKey:'ControlRight', endWait:'quick', micBar:0.008, leadIn:24, talkBar:0.03, sttModel:'base.en', v:4}")
rep("const VAD={ block:512, rate:16000, startBlocks:3, preroll:24, maxBlocks:625, minVoiced:5, get endBlocks(){ return S.endWait==='patient'?32:24; } };",
    "// The bar, the lead-in and the bar while he talks are settings (S.micBar, S.leadIn, S.talkBar) that only \"Tune to my voice\"\n"
    "// changes; anything but a known value reads as today's default (0.008, 24 blocks, 0.03).\n"
    "const TUNE_OK={bars:[0.004,0.006,0.008,0.012], leads:[24,36,48], ends:['quick','patient','slow'], talks:[0.03,0.045,0.06,0.09], models:['base.en','small.en']};\n"
    "const VAD={ block:512, rate:16000, startBlocks:3, maxBlocks:625, minVoiced:5,\n"
    "  get preroll(){ return TUNE_OK.leads.includes(S.leadIn)?S.leadIn:24; },\n"
    "  get bar(){ return TUNE_OK.bars.includes(S.micBar)?S.micBar:0.008; },\n"
    "  get talkBar(){ return TUNE_OK.talks.includes(S.talkBar)?S.talkBar:0.03; },\n"
    "  get endBlocks(){ return S.endWait==='patient'?32:S.endWait==='slow'?44:24; } };")
rep("const base=Math.max(0.008, vad.floor*3.2), loud=rms>(hisVoice?Math.max(0.03,base*2.2):base);",
    "const base=Math.max(VAD.bar, vad.floor*3.2), loud=rms>(hisVoice?Math.max(VAD.talkBar,base*2.2):base);")
rep("fetch('/transcribe'+(S.stt==='local-accurate'?'?m=base.en':''),", "fetch('/transcribe'+(S.stt==='local-accurate'?'?m='+(S.sttModel==='small.en'?'small.en':'base.en'):''),")
rep("(S.stt==='local-accurate'?'Whisper base.en':", "(S.stt==='local-accurate'?'Whisper '+(S.sttModel==='small.en'?'small.en':'base.en'):")

# ---- nothing listens or speaks for itself while the check runs
rep("function capFeed(b){ capRing.push(b); if(capRing.length>24) capRing.shift();   // the last 768 ms, so the start of a sentence is never lost\n",
    "function capFeed(b){ capRing.push(b); if(capRing.length>24) capRing.shift();   // the last 768 ms, so the start of a sentence is never lost\n"
    "  if(tune.on){ tuneFeed(b); return; }                             // \"Tune to my voice\" has the microphone: no wake word, no hold, no interruption\n")
rep("  if(hold.on||hold.opening||asleepPage||standby||!CFG) return;\n  if(!holdOk()){ $('heard').textContent='Hold-to-talk needs",
    "  if(hold.on||hold.opening||asleepPage||standby||!CFG||tune.on) return;\n  if(!holdOk()){ $('heard').textContent='Hold-to-talk needs")
rep("  if(asleepPage||standby||hold.on||hold.opening||!CFG) return;\n  if(speaking||ttsBusy||busy) stop();",
    "  if(asleepPage||standby||hold.on||hold.opening||!CFG||tune.on) return;\n  if(speaking||ttsBusy||busy) stop();")
rep("function enqueueTTS(text,voice,speed){ if(!text) return; initAudio(); const gen=ttsGen;",
    "function enqueueTTS(text,voice,speed){ if(!text||tune.on) return; initAudio(); const gen=ttsGen;    // during the voice check he says nothing of his own")
rep("  ttsReset(); holdAbort(); micStop(); asleepPage=true;", "  tuneClose(); ttsReset(); holdAbort(); micStop(); asleepPage=true;")
rep("let S=loadSettings();", "let S=loadSettings();\nconst tune={on:false, open:false};      // \"Tune to my voice\" (further down); on = it has the microphone")

# ---- Settings
rep("""<option value="patient">Patient — waits if you pause to think</option></select><div class="rangeends"><span>how long a silence ends your turn</span></div></div>
""", """<option value="patient">Patient — waits if you pause to think</option><option value="slow">Very patient — for long pauses</option></select><div class="rangeends"><span>how long a silence ends your turn</span></div></div>
  <div class="set" id="tuneSet" style="display:none"><label>Tune to my voice <span class="prev" id="tuneBtn">▶ START</span></label><div class="rangeends"><span id="tuneState">two minutes · stays on this PC</span><span class="tunedef" id="tuneDef" style="display:none">restore listening defaults</span></div></div>
""")
rep("  $('s-endwait').value=S.endWait==='patient'?'patient':'quick';\n",
    "  $('s-endwait').value=TUNE_OK.ends.includes(S.endWait)?S.endWait:'quick';\n"
    "  $('tuneSet').style.display=(CFG&&CFG.tune&&holdOk())?'':'none'; $('tuneDef').style.display=LISTEN_KEYS.some(k=>S[k]!==DEF[k])?'':'none';\n")
rep("$('s-endwait').onchange=e=>{ S.endWait=e.target.value==='patient'?'patient':'quick'; saveSettings(); };",
    "$('s-endwait').onchange=e=>{ S.endWait=TUNE_OK.ends.includes(e.target.value)?e.target.value:'quick'; saveSettings(); applySettingsUI(); };")
rep("$('s-stt').onchange=e=>{ S.stt=e.target.value; saveSettings(); if(S.micOn){ micStop(); micStart(); } fillAdvanced(); };",
    "$('s-stt').onchange=e=>{ S.stt=e.target.value; saveSettings(); if(S.micOn){ micStop(); micStart(); } applySettingsUI(); fillAdvanced(); };")
rep("    ['Hold to talk',holdKeyCode()?",
    "    ['Listening','a sound must pass '+VAD.bar+' · '+(VAD.preroll*0.032).toFixed(2)+' s kept before the first word · '+VAD.talkBar+' while he talks'+(['micBar','leadIn','talkBar'].some(k=>S[k]!==DEF[k])?' — set by Tune to my voice':'')],\n"
    "    ['Hold to talk',holdKeyCode()?")

# ---- the panel
rep("""<div class="toast" id="toast"></div>
""", """<div class="tune" id="tune"><div class="tunebox">
  <div class="tunehead"><span class="tunetitle">TUNE TO MY VOICE</span><span class="tunestep" id="tuneStep"></span><span class="tunex" id="tuneX" title="Stop">✕</span></div>
  <div class="tuneprog"><i id="tuneProg"></i></div>
  <div class="tunehint" id="tuneHint"></div>
  <div class="tuneline" id="tuneLine"></div>
  <div class="tunemeter" id="tuneMeter"><i id="tuneLevel"></i><b id="tuneMark"></b></div>
  <div class="tunelist" id="tuneList"></div>
  <div class="tunerow" id="tuneRow"></div>
  <div class="tunenote" id="tuneNote"></div>
</div></div>
<div class="toast" id="toast"></div>
""")
rep("""  .toast{position:fixed; bottom:24px;""", """  .tune{position:fixed; inset:0; z-index:150; display:none; place-items:center; background:radial-gradient(circle at 50% 40%,rgba(98,216,255,.07),transparent 60%),rgba(3,7,14,.93); backdrop-filter:blur(4px)}
  .tune.show{display:grid}
  .tunebox{position:relative; width:min(780px,92vw); padding:24px 30px 22px; border:1px solid var(--line2); background:linear-gradient(180deg,#081120,var(--bg2) 55%);
    clip-path:polygon(16px 0,100% 0,100% calc(100% - 16px),calc(100% - 16px) 100%,0 100%,0 16px)}
  .tunebox::before,.tunebox::after{content:""; position:absolute; width:46px; height:2px; background:var(--glow); box-shadow:0 0 12px var(--glow)}
  .tunebox::before{top:0; right:0} .tunebox::after{bottom:0; left:0}
  .tunehead{display:flex; align-items:baseline; gap:16px}
  .tunetitle{font:700 14px var(--display); letter-spacing:.36em; color:#fff; text-shadow:0 0 16px var(--glow-soft)}
  .tunestep{font:400 11px var(--mono); letter-spacing:.14em; color:var(--glow); margin-left:auto}
  .tunex{cursor:pointer; color:var(--steel); font-size:17px; padding:0 2px} .tunex:hover{color:var(--glow)}
  .tuneprog{height:3px; margin:14px 0 26px; background:var(--line)} .tuneprog i{display:block; height:100%; width:0; background:var(--glow); box-shadow:0 0 10px var(--glow); transition:width .3s}
  .tunehint{min-height:16px; font:600 10.5px var(--display); letter-spacing:.24em; text-transform:uppercase; color:var(--silver)}
  .tunehint.ok{color:var(--good)} .tunehint.warn{color:var(--warn)}
  .tuneline{min-height:112px; margin:12px 0 18px; display:flex; align-items:center; font:500 33px/1.28 var(--body); color:var(--ink); text-shadow:0 0 22px rgba(98,216,255,.22)}
  .tuneline.small{font:400 19px/1.45 var(--body); color:var(--silver); text-shadow:none}
  .tuneline.dim{color:var(--faint); text-shadow:none}
  .tunemeter{position:relative; height:14px; margin:0 0 20px; background:repeating-linear-gradient(90deg,rgba(110,200,255,.13) 0 9px,transparent 9px 12px)}
  .tunemeter i{display:block; height:100%; width:0; background:repeating-linear-gradient(90deg,var(--glow) 0 9px,transparent 9px 12px); filter:drop-shadow(0 0 5px var(--glow-soft))}
  .tunemeter b{position:absolute; top:-4px; bottom:-4px; width:1px; background:var(--warn); opacity:.8}
  .tunelist{display:none; margin:0 0 18px} .tunelist.show{display:block}
  .tuneitem{display:flex; gap:12px; padding:10px 0; border-top:1px solid var(--line); font:400 16px/1.4 var(--body); color:var(--silver)}
  .tuneitem:first-child{border-top:0}
  .tuneitem.change{color:var(--ink)} .tuneitem .mk{flex:none; width:14px; color:var(--faint); font:600 12px var(--display); padding-top:3px}
  .tuneitem.change .mk{color:var(--glow); text-shadow:0 0 10px var(--glow)}
  .tuneitem small{display:none; margin-top:5px; font:400 10.5px/1.5 var(--mono); color:var(--steel)}
  .tunelist.nums .tuneitem small{display:block}
  .tunerow{display:flex; gap:10px; align-items:center; min-height:38px; flex-wrap:wrap}
  .tunerow .tlink{font:400 10.5px var(--mono); letter-spacing:.1em; color:var(--steel); cursor:pointer; text-transform:uppercase}
  .tunerow .tlink:hover{color:var(--glow)} .tunerow .sp{flex:1}
  .tunenote{margin-top:14px; font:400 10px var(--mono); letter-spacing:.12em; text-transform:uppercase; color:var(--steel)}
  .tunedef{cursor:pointer; color:var(--glow)} .tunedef:hover{text-decoration:underline}
  .toast{position:fixed; bottom:24px;""")

TUNE_JS = r"""// ---------- "Tune to my voice" ----------
// A two-minute check of how he really sounds. The page shows a line, he reads it, the next one appears. Every block the
// microphone delivers (the same getUserMedia stream and worklet as all other listening) is kept RAW around each line —
// it does not pass through vadFeed — and posted to his server, which stores it in interface\voice_check and works out
// on this PC what the cutter and the recogniser would have made of it under each setting (luke_tune.py). Nothing is sent
// to Claude or anywhere else, and nothing from it enters the conversation. While tune.on is true capFeed hands every
// block here: the wake word, hold-to-talk, the talk key and speaking over him are off, and his own voice says nothing but
// the one test passage. tuneRestore() ends that, and every way out of the panel goes through it.
const LISTEN_KEYS=['micBar','leadIn','endWait','talkBar','stt','sttModel'];
const TUNE={settle:8, noSpeech:280, endShort:47, endLong:62, maxLine:620, roomBlocks:157, echoLead:16, echoCue:88, echoTail:20};
const tuneEl=id=>$(id);
function tuneShow(hint, line, cls, hintCls){ tuneEl('tuneHint').textContent=hint||''; tuneEl('tuneHint').className='tunehint'+(hintCls?' '+hintCls:'');
  const l=tuneEl('tuneLine'); l.textContent=line||''; l.className='tuneline'+(cls?' '+cls:''); l.style.display=''; }
function tuneRow(parts){ const row=tuneEl('tuneRow'); row.innerHTML='';
  parts.forEach(p=>{ const el=document.createElement('span'); if(p==='sp'){ el.className='sp'; } else { el.className=p.link?'tlink':'askbtn'+(p.yes?' yes':''); el.textContent=p.text; el.id=p.id||''; el.onclick=p.go; } row.appendChild(el); }); }
function tuneProgress(){ const n=tune.lines?tune.lines.length:0, i=Math.min(tune.i||0,n);
  tuneEl('tuneStep').textContent=tune.on&&n?(i+1)+' / '+n:''; tuneEl('tuneProg').style.width=n?(100*i/n)+'%':'0'; }
function tuneMeter(rms){ const pos=x=>Math.max(0,Math.min(1,(20*Math.log10(x+1e-6)+66)/60));
  tuneEl('tuneLevel').style.width=(100*pos(rms)).toFixed(1)+'%'; tuneEl('tuneMark').style.left=(100*pos(VAD.bar)).toFixed(1)+'%'; }
const tunePost=(what,body)=>fetch('/voice_check/'+what,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})}).then(r=>r.json());
async function tuneOpen(){ if(tune.open||asleepPage||standby) return; openDrawer(false); closeAlerts();
  tune.open=true; tune.lines=null; tune.i=0; tuneEl('tune').classList.add('show'); tuneEl('tuneList').className='tunelist'; tuneEl('tuneMeter').style.display='none'; tuneProgress();
  tuneShow('Two minutes','Read each line aloud as it appears. I listen to how you really sound and set my hearing from it.','small');
  tuneRow([{text:'START',yes:true,id:'tuneGo',go:tuneStart},{text:'NOT NOW',go:tuneClose}]);
  tuneEl('tuneNote').textContent='Your recordings stay on this PC.';
  try{ const d=await (await fetch('/voice_check')).json(); if(tune.open&&!tune.on&&d&&d.stored&&d.stored.clips>0&&tuneEl('tuneGo')) tuneRow([{text:'START',yes:true,id:'tuneGo',go:tuneStart},{text:'NOT NOW',go:tuneClose},'sp',{text:'delete my recordings',link:true,id:'tuneDel',go:tuneDelete}]); }catch(e){} }
function tuneFail(msg){ tuneRestore(); if(!tune.open) return; tuneEl('tuneMeter').style.display='none'; tuneEl('tuneList').className='tunelist'; tuneShow('It could not be done',msg,'small','warn'); tuneRow([{text:'CLOSE',go:tuneClose}]); }
async function tuneStart(){ if(tune.on||tune.starting||!tune.open) return; tune.starting=true;
  try{ tuneRow([]); tuneShow('One moment','','small');
    stop(); holdAbort(); armed=false; clearTimeout(armTimer); followUntil=0; talkUntil=0;
    const d=await (await fetch('/voice_check')).json(); if(!d||!d.ok||!Array.isArray(d.lines)||!d.lines.length) throw new Error('lines');
    if(d.busy) throw new Error('busy');
    const r=await tunePost('start'); if(!r||!r.ok||!r.run) throw new Error('start');
    if(!tune.open){ tunePost('delete',{run:r.run}).catch(()=>{}); return; }
    clearTimeout(holdCloseTimer); await openCapture();
    if(micCtx&&micCtx.state==='suspended') await micCtx.resume().catch(()=>{});
    if(!tune.open||!micCtx){ tunePost('delete',{run:r.run}).catch(()=>{}); holdClose(); return; }
    if(micEngine==='browser'&&recog){ try{recog.stop()}catch(_){} }
    Object.assign(tune,{run:r.run, lines:d.lines.filter(l=>l&&(l.kind!=='echo'||S.voiceOn)), i:0, meta:[], uploads:[], roomP:0, gen:(tune.gen||0)+1, on:true});
    clearInterval(tune.watch); tune.watch=setInterval(()=>{ if(tune.on&&(asleepPage||standby||!micCtx)) tuneClose(); },1000);
    tuneEl('tuneMeter').style.display=''; tuneStep();
  }catch(e){ const blocked=e&&(e.name==='NotAllowedError'||e.name==='SecurityError');
    tuneFail(blocked?'The microphone is blocked. Allow it with the address-bar icon and start again.':e&&e.message==='busy'?'The last check is still being worked out. Try again in a minute.':'The voice check could not start.'); }
  finally{ tune.starting=false; } }
// One step: the room, a line to read, or the line read over his voice.
function tuneStep(){ if(!tune.on) return; const line=tune.lines[tune.i]; tuneProgress();
  if(!line){ tuneFinish(); return; }
  Object.assign(tune,{blocks:[], n:0, run3:0, voiced:0, quiet:0, marks:null, phase:line.kind==='room'?'room':line.kind==='echo'?'echo-load':'wait'});
  if(line.kind==='room') tuneShow('Stay quiet for a moment','I’m listening to the room.','dim');
  else if(line.kind==='echo'){ tuneShow('Stay quiet while I talk','A line will appear here.','dim'); tuneEcho(line, tune.gen); }
  else tuneShow('Read this aloud',line.text);
  tuneRow([{text:'stop',link:true,id:'tuneStop',go:tuneClose}]); }
function tuneAccept(){ const line=tune.lines[tune.i], i=tune.i, blocks=tune.blocks, m={i, id:line.id, kind:line.kind, text:line.text||''}; if(tune.marks) m.marks=tune.marks;
  tune.phase='got'; tune.blocks=[]; tune.meta.push(m);
  tune.uploads.push(fetch('/voice_check/clip?run='+encodeURIComponent(tune.run)+'&i='+i,{method:'POST',headers:{'Content-Type':'audio/wav'},body:wavFrom(blocks)}).then(r=>r.json()).catch(()=>({ok:false})));
  if(line.kind!=='room') tuneShow('✓ Got it',line.text,'dim','ok');
  const gen=tune.gen; tune.i++; setTimeout(()=>{ if(tune.on&&tune.gen===gen) tuneStep(); }, line.kind==='room'?150:420); }
function tuneAsk(){ tune.phase='ask'; tune.blocks=[]; tuneShow('I didn’t hear that',tune.lines[tune.i].text,'dim','warn');
  tuneRow([{text:'AGAIN',yes:true,id:'tuneAgain',go:()=>{ if(tune.on) tuneStep(); }},{text:'SKIP',id:'tuneSkip',go:()=>{ if(tune.on){ tune.i++; tuneStep(); } }},'sp',{text:'stop',link:true,id:'tuneStop',go:tuneClose}]); }
// Every block from the microphone while the check runs. Nothing here may throw: a failure ends the check and gives listening back.
function tuneFeed(b){ try{
    let sum=0; for(let i=0;i<b.length;i++) sum+=b[i]*b[i]; const rms=Math.sqrt(sum/b.length); tuneMeter(rms);
    const ph=tune.phase, line=tune.lines&&tune.lines[tune.i]; if(!line||ph==='got'||ph==='ask'||!ph) return;
    tune.blocks.push(b); tune.n++;
    if(ph==='room'){ (tune.roomL=tune.n===1?[]:tune.roomL).push(rms);
      if(tune.n>=TUNE.roomBlocks){ const a=tune.roomL.slice(3).sort((x,y)=>x-y); tune.roomP=a[Math.floor(a.length*0.95)]||0; tuneAccept(); } return; }
    if(ph==='echo-load'||ph==='echo'||ph==='echo-tail'){ if(ph==='echo'&&tune.marks&&tune.n-tune.marks.start===TUNE.echoCue){ tune.marks.cue=tune.n; tuneShow('Now read this over me',line.text); }
      if(ph==='echo-tail'&&tune.n-tune.marks.end>=TUNE.echoTail){ if(tune.marks.cue) tuneAccept(); else { tune.i++; tuneStep(); } }
      if(tune.n>1250){ tuneEchoStop(); tune.i++; tuneStep(); } return; }
    const loud=rms>Math.max(0.0025, tune.roomP*2.2);
    if(ph==='wait'){ if(tune.n<=TUNE.settle) return; tune.run3=loud?tune.run3+1:0;
      if(tune.run3>=3){ tune.phase='speak'; tune.voiced=tune.run3; tune.quiet=0; tuneEl('tuneHint').textContent='● hearing you'; }
      else if(tune.n>=TUNE.noSpeech) tuneAsk(); return; }
    if(loud){ tune.voiced++; tune.quiet=0; } else tune.quiet++;
    if(tune.quiet>=(line.long?TUNE.endLong:TUNE.endShort) || tune.n>=TUNE.maxLine){
      const words=String(line.text).trim().split(/\s+/).length; if(tune.voiced>=Math.max(6,Math.round(words*2.2))) tuneAccept(); else tuneAsk(); }
  }catch(e){ console.warn('LUKE voice check:',e); tuneFail('The voice check stopped.'); } }
// The one line said while he talks: his voice plays the passage, the recording notes when it starts, when the line appears and when it ends.
async function tuneEcho(line, gen){ const skip=()=>{ if(tune.on&&tune.gen===gen&&tune.phase==='echo-load'){ tune.i++; tuneStep(); } };
  try{ initAudio(); if(actx.state==='suspended') await actx.resume().catch(()=>{});
    const r=await fetch('/speak',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:line.say||'',voice:S.voice,rate:+(1/S.rate).toFixed(3)})});
    if(!r.ok||r.status===204) return skip();
    const buf=await actx.decodeAudioData(await r.arrayBuffer());
    if(!tune.on||tune.gen!==gen||tune.phase!=='echo-load') return;
    if(buf.duration<6) return skip();
    const lead=tune.n+TUNE.echoLead; while(tune.on&&tune.gen===gen&&tune.n<lead) await new Promise(res=>setTimeout(res,40));
    if(!tune.on||tune.gen!==gen||tune.phase!=='echo-load') return;
    const src=actx.createBufferSource(); src.buffer=buf; src.connect(actx.destination); tune.src=src;
    src.onended=()=>{ if(tune.src===src) tune.src=null; if(tune.on&&tune.gen===gen&&tune.phase==='echo'){ tune.marks.end=tune.n; tune.phase='echo-tail'; } };
    tune.marks={start:tune.n, cue:0, end:0}; tune.phase='echo'; src.start();
  }catch(e){ skip(); } }
function tuneEchoStop(){ const s=tune.src; tune.src=null; if(s){ try{ s.onended=null; s.stop(); }catch(_){} } }
// Listening goes back to what it was: hands-free and the wake word, hold-to-talk, the talk key, speaking over him.
function tuneRestore(){ const was=tune.on; tune.on=false; tune.phase=''; tune.blocks=[]; clearInterval(tune.watch); tuneEchoStop();
  if(!was) return;
  try{ const floor=vad&&vad.floor; vadReset(); if(floor) vad.floor=floor; }catch(_){}
  try{ if(micEngine==='browser'&&canListen()) recog.start(); }catch(_){}
  try{ holdClose(); updateMic(); }catch(_){} }
function tuneClose(){ if(!tune.open&&!tune.on) return; const run=tune.on?tune.run:null; tune.gen=(tune.gen||0)+1;
  tuneRestore(); tune.open=false; tuneEl('tune').classList.remove('show');
  if(run) tunePost('delete',{run}).catch(()=>{}); }            // stopped half-way: what was recorded so far is not kept
async function tuneFinish(){ const run=tune.run, meta=tune.meta, ups=tune.uploads, gen=tune.gen;
  tuneRestore(); tuneEl('tuneMeter').style.display='none'; tune.i=tune.lines.length; tuneProgress(); tuneEl('tuneStep').textContent='';
  tuneShow('Working it out','This takes about a minute. Nothing leaves this PC.','small'); tuneRow([{text:'close',link:true,go:tuneClose}]);
  try{ await Promise.all(ups);
    const cur={micBar:VAD.bar, leadIn:VAD.preroll, endWait:TUNE_OK.ends.includes(S.endWait)?S.endWait:'quick', talkBar:VAD.talkBar, stt:S.stt, sttModel:S.sttModel};
    const f=await tunePost('finish',{run, lines:meta, settings:cur}); if(!f||!f.ok) throw new Error('finish');
    for(let k=0;k<400;k++){ await new Promise(res=>setTimeout(res,700)); if(!tune.open||tune.gen!==gen) return;
      const d=await (await fetch('/voice_check?run='+encodeURIComponent(run))).json();
      if(d.state==='done'){ tuneResult(d.result); return; }
      if(d.state!=='working') throw new Error(d.error||'analysis');
      if(d.of) tuneEl('tuneHint').textContent='Working it out · '+d.done+' / '+d.of; }
    throw new Error('slow');
  }catch(e){ if(tune.open&&tune.gen===gen) tuneFail(/too few/.test(String(e&&e.message))?'Too few lines were heard to judge anything.':'The recordings could not be worked out.'); } }
function tuneResult(res){ if(!tune.open||!res||!Array.isArray(res.items)) return tuneFail('The recordings could not be worked out.');
  const items=res.items.filter(it=>it&&typeof it.say==='string'), changes=items.filter(it=>it.change), list=tuneEl('tuneList');
  tune.rec=res.recommend||null;
  tuneShow(changes.length?'Here is what I found':'Nothing needs changing', '', 'small', 'ok'); tuneEl('tuneLine').style.display='none';
  list.innerHTML=''; list.className='tunelist show';
  changes.concat(items.filter(it=>!it.change)).forEach(it=>{ const row=document.createElement('div'), mk=document.createElement('span'), tx=document.createElement('div'), ev=document.createElement('small');
    row.className='tuneitem'+(it.change?' change':''); mk.className='mk'; mk.textContent=it.change?'▸':'·'; tx.textContent=it.say; ev.textContent=it.evidence||''; tx.appendChild(ev); row.append(mk,tx); list.appendChild(row); });
  const nums={text:'the numbers',link:true,id:'tuneNums',go:()=>list.classList.toggle('nums')}, del={text:'delete my recordings',link:true,id:'tuneDel',go:tuneDelete};
  tuneRow(changes.length?[{text:'USE THESE',yes:true,id:'tuneUse',go:tuneApply},{text:'KEEP AS IS',id:'tuneKeep',go:tuneClose},'sp',nums,del]:[{text:'KEEP AS IS',yes:true,id:'tuneKeep',go:tuneClose},'sp',nums,del]);
  tuneEl('tuneNote').textContent='Your recordings stay on this PC.'; }
// Only USE THESE changes anything, and only to values the page knows.
function tuneApply(){ const r=tune.rec; if(!r) return tuneClose(); const before=S.stt+S.sttModel;
  if(TUNE_OK.bars.includes(r.micBar)) S.micBar=r.micBar; if(TUNE_OK.leads.includes(r.leadIn)) S.leadIn=r.leadIn; if(TUNE_OK.ends.includes(r.endWait)) S.endWait=r.endWait;
  if(TUNE_OK.talks.includes(r.talkBar)) S.talkBar=r.talkBar; if(r.stt==='local'||r.stt==='local-accurate') S.stt=r.stt; if(TUNE_OK.models.includes(r.sttModel)) S.sttModel=r.sttModel;
  saveSettings(); tune.rec=null; applySettingsUI(); fillAdvanced(); if(before!==S.stt+S.sttModel && S.micOn){ micStop(); micStart(); }
  tuneClose(); notify('Listening is now set to your voice.','good'); }
function listenDefaults(){ const before=S.stt; LISTEN_KEYS.forEach(k=>{ S[k]=DEF[k]; }); saveSettings(); applySettingsUI(); fillAdvanced(); if(before!==S.stt && S.micOn){ micStop(); micStart(); }
  notify('Listening is back to the defaults.','good'); }
async function tuneDelete(){ let ok=false; try{ const d=await tunePost('delete',{}); ok=!!(d&&d.ok); }catch(e){}
  const el=tuneEl('tuneDel'); if(el&&ok) el.remove(); tuneEl('tuneNote').textContent=ok?'Your recordings are deleted.':'The recordings could not be deleted just now.'; }
tuneEl('tuneBtn').onclick=tuneOpen; tuneEl('tuneX').onclick=tuneClose; tuneEl('tuneDef').onclick=listenDefaults;
document.addEventListener('keydown',e=>{ if(e.key==='Escape'&&tune.open){ e.preventDefault(); e.stopPropagation(); tuneClose(); } },true);

"""
rep("// ---------- settings ----------\n", TUNE_JS + "// ---------- settings ----------\n")

P.write_bytes((s.replace("\n", "\r\n") if CRLF else s).encode("utf-8"))
print("patched", len(s))
