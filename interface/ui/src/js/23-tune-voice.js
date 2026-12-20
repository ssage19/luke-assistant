// ---------- "Tune to my voice" ----------
// A two-minute check of how he really sounds. The page shows a line, he reads it, the next one appears. Every block the
// microphone delivers (the same getUserMedia stream and worklet as all other listening) is kept RAW around each line —
// it does not pass through vadFeed — and posted to his server, which stores it in interface\voice_check and works out
// on this PC what the cutter and the recogniser would have made of it under each setting (luke_tune.py). Nothing is sent
// to Claude or anywhere else, and nothing from it enters the conversation. While tune.on is true capFeed hands every
// block here: the wake word, hold-to-talk, the talk key and speaking over him are off, and his own voice says nothing but
// the one test passage. tuneRestore() ends that, and every way out of the panel goes through it.
const LISTEN_KEYS=['micBar','leadIn','endWait','talkBar','stt','sttModel'];
const TUNE_OWN=['micBar','leadIn','talkBar'];                     // set by the check and by nothing else
// askMs: left at AGAIN / SKIP this long, the check ends itself; maxMs: the whole check; deadMs: no sound from the microphone at all.
// While the check runs he hears nothing else (no "Luke", no talk key), so it must never be left holding the microphone.
const TUNE={settle:8, noSpeech:280, endShort:47, endLong:62, maxLine:620, roomBlocks:157, echoLead:16, echoCue:88, echoTail:20, askMs:60000, maxMs:480000, deadMs:20000};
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
  tuneShow('Two minutes','Read each line aloud as it appears. I listen to how you really sound and set my hearing from it. The lines are only sounds to me: you never have to word things this way.','small');
  tuneRow([{text:'Start',yes:true,id:'tuneGo',go:tuneStart},{text:'Not Now',go:tuneClose}]);
  tuneEl('tuneNote').textContent='Your recordings stay on this PC.';
  try{ const d=await (await fetch('/voice_check')).json(); if(tune.open&&!tune.on&&d&&d.stored&&d.stored.clips>0&&tuneEl('tuneGo')) tuneRow([{text:'Start',yes:true,id:'tuneGo',go:tuneStart},{text:'Not Now',go:tuneClose},'sp',{text:'Delete my recordings',link:true,id:'tuneDel',go:tuneDelete}]); }catch(e){} }
function tuneFail(msg){ tuneRestore(); if(!tune.open) return; tuneEl('tuneMeter').style.display='none'; tuneEl('tuneList').className='tunelist'; tuneShow('It could not be done',msg,'small','warn'); tuneRow([{text:'Close',go:tuneClose}]); }
async function tuneStart(){ if(tune.on||tune.starting||!tune.open) return; tune.starting=true; let made=null;
  try{ tuneRow([]); tuneShow('One moment','','small');
    stop(); holdAbort(); armed=false; clearTimeout(armTimer); followUntil=0; talkUntil=0;
    const d=await (await fetch('/voice_check')).json(); if(!d||!d.ok||!Array.isArray(d.lines)||!d.lines.length) throw new Error('lines');
    if(d.busy) throw new Error('busy');
    const r=await tunePost('start'); if(!r||!r.ok||!r.run) throw new Error('start');
    made=r.run;
    if(!tune.open){ tunePost('delete',{run:r.run}).catch(()=>{}); return; }
    clearTimeout(holdCloseTimer); await openCapture();
    if(micCtx&&micCtx.state==='suspended') await micCtx.resume().catch(()=>{});
    if(!tune.open||!micCtx){ tunePost('delete',{run:r.run}).catch(()=>{}); holdClose(); return; }
    if(micEngine==='browser'&&recog){ try{recog.stop()}catch(_){} }
    Object.assign(tune,{run:r.run, lines:d.lines.filter(l=>l&&(l.kind!=='echo'||S.voiceOn)), i:0, meta:[], uploads:[], roomP:0, gen:(tune.gen||0)+1, on:true, t0:Date.now(), fedAt:Date.now(), askAt:0});
    made=null;                                                    // the run now belongs to the check: tuneClose deletes it
    clearInterval(tune.watch); tune.watch=setInterval(()=>{ if(!tune.on) return;
      if(asleepPage||standby||!micCtx){ tuneClose(); return; }
      const t=Date.now(), left=tune.phase==='ask'&&tune.askAt&&t-tune.askAt>TUNE.askMs;
      if(left||t-tune.t0>TUNE.maxMs||t-tune.fedAt>TUNE.deadMs){ tuneClose(); notify(left?'The voice check ended: nobody was there. I’m listening again.':'The voice check ended by itself. I’m listening again.','info'); } },1000);
    tuneEl('tuneMeter').style.display=''; tuneStep();
  }catch(e){ const blocked=e&&(e.name==='NotAllowedError'||e.name==='SecurityError');
    if(made) tunePost('delete',{run:made}).catch(()=>{});          // nothing was recorded: no empty folder is left behind
    tuneFail(blocked?'The microphone is blocked. Allow it with the address-bar icon and start again.':e&&e.message==='busy'?'The last check is still being worked out. Try again in a minute.':'The voice check could not start.'); }
  finally{ tune.starting=false; } }
// One step: the room, a line to read, or the line read over his voice.
function tuneStep(){ if(!tune.on) return; const line=tune.lines[tune.i]; tuneProgress();
  if(!line){ tuneFinish(); return; }
  Object.assign(tune,{blocks:[], n:0, run3:0, voiced:0, quiet:0, marks:null, phase:line.kind==='room'?'room':line.kind==='echo'?'echo-load':'wait'});
  if(line.kind==='room') tuneShow('Stay quiet for a moment','I’m listening to the room.','dim');
  else if(line.kind==='echo'){ tuneShow('Stay quiet while I talk','A line will appear here.','dim'); tuneEcho(line, tune.gen); }
  else tuneShow('Read this aloud',line.text);
  const prev=tune.i>0?tune.lines[tune.i-1]:null, redo=line.kind!=='room'&&line.kind!=='echo'&&prev&&prev.kind!=='room'&&prev.kind!=='echo'&&tune.meta.some(m=>m.i===tune.i-1);
  tuneRow((redo?[{text:'redo last line',link:true,id:'tuneRedo',go:tuneRedo},'sp']:[]).concat([{text:'Stop',link:true,id:'tuneStop',go:tuneClose}])); }
// The line before went wrong (a cough, a stumble): read it again. Its recording is replaced, not kept twice.
function tuneRedo(){ if(!tune.on||tune.i<1||(tune.phase!=='wait'&&tune.phase!=='speak')) return;
  tune.i--; tune.meta=tune.meta.filter(m=>m.i!==tune.i); tuneStep(); }
function tuneAccept(){ const line=tune.lines[tune.i], i=tune.i, blocks=tune.blocks, m={i, id:line.id, kind:line.kind, text:line.text||''}; if(tune.marks) m.marks=tune.marks;
  tune.phase='got'; tune.blocks=[]; tune.meta.push(m);
  tune.uploads.push(fetch('/voice_check/clip?run='+encodeURIComponent(tune.run)+'&i='+i,{method:'POST',headers:{'Content-Type':'audio/wav'},body:wavFrom(blocks)}).then(r=>r.json()).catch(()=>({ok:false})));
  if(line.kind!=='room') tuneShow('✓ Got it',line.text,'dim','ok');
  const gen=tune.gen; tune.i++; setTimeout(()=>{ if(tune.on&&tune.gen===gen) tuneStep(); }, line.kind==='room'?150:420); }
function tuneAsk(){ tune.phase='ask'; tune.askAt=Date.now(); tune.blocks=[]; tuneShow('I didn’t hear that',tune.lines[tune.i].text,'dim','warn');
  tuneRow([{text:'Again',yes:true,id:'tuneAgain',go:()=>{ if(tune.on) tuneStep(); }},{text:'Skip',id:'tuneSkip',go:()=>{ if(tune.on){ tune.i++; tuneStep(); } }},'sp',{text:'Stop',link:true,id:'tuneStop',go:tuneClose}]); }
// Every block from the microphone while the check runs. Nothing here may throw: a failure ends the check and gives listening back.
function tuneFeed(b){ try{
    let sum=0; for(let i=0;i<b.length;i++) sum+=b[i]*b[i]; const rms=Math.sqrt(sum/b.length); tuneMeter(rms); tune.fedAt=Date.now();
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
  tuneRow(changes.length?[{text:'Use These',yes:true,id:'tuneUse',go:tuneApply},{text:'Keep As Is',id:'tuneKeep',go:tuneClose},'sp',nums,del]:[{text:'Keep As Is',yes:true,id:'tuneKeep',go:tuneClose},'sp',nums,del]);
  tuneEl('tuneNote').textContent='Your recordings stay on this PC.'; }
// Only USE THESE changes anything, and only to values the page knows. What it replaces is kept (S.listenPrev: the six
// values before, and the six it set), so one step takes it back: UNDO on the confirmation, or the link in Settings.
function tuneApply(){ const r=tune.rec; if(!r) return tuneClose(); const before=S.stt+S.sttModel, was={}; LISTEN_KEYS.forEach(k=>{ was[k]=S[k]; });
  if(TUNE_OK.bars.includes(r.micBar)) S.micBar=r.micBar; if(TUNE_OK.leads.includes(r.leadIn)) S.leadIn=r.leadIn; if(TUNE_OK.ends.includes(r.endWait)) S.endWait=r.endWait;
  if(TUNE_OK.talks.includes(r.talkBar)) S.talkBar=r.talkBar; if(r.stt==='local'||r.stt==='local-accurate') S.stt=r.stt; if(TUNE_OK.models.includes(r.sttModel)) S.sttModel=r.sttModel;
  const set={}; LISTEN_KEYS.forEach(k=>{ set[k]=S[k]; }); S.listenPrev={was,set};
  saveSettings(); tune.rec=null; applySettingsUI(); fillAdvanced(); if(before!==S.stt+S.sttModel && S.micOn){ micStop(); micStart(); }
  tuneClose(); showToast('Listening is now set to your voice.','good',{text:'Undo',go:tuneUndo}); }
// One step back: each value the check set, and that you have not changed since, goes back to what you had.
function tuneUndo(){ const p=S.listenPrev; if(!p||typeof p!=='object'||!p.was||!p.set){ delete S.listenPrev; saveSettings(); applySettingsUI(); return; }
  const before=S.stt+S.sttModel; LISTEN_KEYS.forEach(k=>{ if(k in p.was && S[k]===p.set[k]) S[k]=p.was[k]; }); delete S.listenPrev;
  saveSettings(); applySettingsUI(); fillAdvanced(); if(before!==S.stt+S.sttModel && S.micOn){ micStop(); micStart(); }
  notify('Listening is back to what you had.','good'); }
// The three values only the check sets go back to the defaults. Your own Pause and engine choices are not touched.
function listenDefaults(){ TUNE_OWN.forEach(k=>{ S[k]=DEF[k]; }); delete S.listenPrev; saveSettings(); applySettingsUI(); fillAdvanced();
  notify('The voice check’s settings are undone.','good'); }
async function tuneDelete(){ let ok=false; try{ const d=await tunePost('delete',{}); ok=!!(d&&d.ok); }catch(e){}
  const el=tuneEl('tuneDel'); if(el&&ok) el.remove(); tuneEl('tuneNote').textContent=ok?'Your recordings are deleted.':'The recordings could not be deleted just now.'; }
tuneEl('tuneBtn').onclick=tuneOpen; tuneEl('tuneX').onclick=tuneClose; tuneEl('tuneDef').onclick=listenDefaults; tuneEl('tuneBack').onclick=tuneUndo;
// The window is closing or reloading in the middle of a check: what was recorded so far is not kept.
addEventListener('pagehide',()=>{ try{ if(tune.on&&tune.run&&navigator.sendBeacon) navigator.sendBeacon('/voice_check/delete',JSON.stringify({run:tune.run})); }catch(_){} });
document.addEventListener('keydown',e=>{ if(e.key==='Escape'&&tune.open){ e.preventDefault(); e.stopPropagation(); tuneClose(); } },true);

