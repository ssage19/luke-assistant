// ---------- settings ----------
// A blend of two stock voices is shown by the two names, not by its file name.
function voiceLabel(v){ const b=String(v).match(/^kokoro-([a-z]+)\+([a-z]+) \((\w+) blend\)$/i), cap=x=>x.charAt(0).toUpperCase()+x.slice(1);
  return b ? cap(b[1])+' and '+cap(b[2])+' ('+b[3]+')' : String(v).replace(/^en_[A-Z]+-/,'').replace('-',' · '); }
async function loadVoices(){ try{ const d=await (await fetch('/voices')).json(); const sel=$('s-voice'); sel.innerHTML='';
  SPEECH=(d&&d.speech&&typeof d.speech==='object')?d.speech:{};
  if(!SPEECH.normaliser||!SPEECH.cancel||!SPEECH.warm) console.warn('LUKE speech: his server does not offer '+['normaliser','cancel','warm'].filter(k=>!SPEECH[k]).join(', ')+'; the earlier behaviour is used for that.');
  d.voices.forEach(v=>{ const o=document.createElement('option'); o.value=v; o.textContent=voiceLabel(v); if(v===S.voice)o.selected=true; sel.appendChild(o); }); }catch(e){ SPEECH={}; console.warn('LUKE speech: /voices did not answer; the earlier behaviour is used.'); } }
function applySettingsUI(){ try{ localOnlyRows(); onbRowsSync(); }catch(e){} $('s-temp').value=S.temp; $('c-temp').textContent=S.temp;
  $('s-max').value=S.max; $('c-max').textContent=S.max; $('s-rate').value=S.rate; $('s-length').value=S.length||'brief';
  $('s-endwait').value=TUNE_OK.ends.includes(S.endWait)?S.endWait:'quick'; $('s-appearance').value=S.appearance||'dark'; try{ applyAppearance(); }catch(e){}
  $('tuneSet').style.display=(CFG&&CFG.tune&&holdOk())?'':'none'; $('tuneBack').style.display=(S.listenPrev&&S.listenPrev.was&&S.listenPrev.set&&LISTEN_KEYS.some(k=>S[k]===S.listenPrev.set[k]&&S[k]!==S.listenPrev.was[k]))?'':'none';
  $('tuneDef').style.display=(TUNE_OWN.some(k=>S[k]!==DEF[k])&&$('tuneBack').style.display==='none')?'':'none';
  $('s-holdkey').value=holdKeyCode()||'off'; $('holdHint').innerHTML='<b>Hold '+(HOLD_KEYS[holdKeyCode()]||'the mic button')+'</b> talk · ';
  const localOk=!!(CFG&&CFG.stt&&CFG.stt.local), accOk=localOk&&(CFG.stt.models||[]).includes('small.en');
  $('s-stt').options[0].disabled=!localOk; $('s-stt').options[1].disabled=!accOk;
  $('s-stt').value = !localOk||S.stt==='browser' ? 'browser' : (S.stt==='local-accurate'&&accOk ? 'local-accurate' : 'local');
  const wp=$('whisperPill'); wp.textContent=localOk?'On':'Not installed'; wp.className=localOk?'pillon':'pillsoon';
  $('t-voice').classList.toggle('on',S.voiceOn); $('t-barge').classList.toggle('on',S.barge); $('t-watch').classList.toggle('on',S.watch); $('t-asksend').classList.toggle('on',S.askSend!==false);
  $('voiceBtn').classList.toggle('active',S.voiceOn); $('voiceLbl').textContent=S.voiceOn?'Voice':'Voice off'; $('voiceBtn').setAttribute('aria-pressed',String(!!S.voiceOn));
  $('t-mic').classList.toggle('on',S.micOn); $('t-think').classList.toggle('on',S.think); updateMic();
  const cl=CFG&&CFG.claude; $('claudeSet').style.display=cl?'':'none';
  if(cl){ const sm=$('s-claude'), se=$('s-effort');
    if(!sm.options.length){ cl.models.forEach(k=>sm.add(new Option(CLAUDE_NAMES[k]||k,k))); ['',...cl.efforts].forEach(k=>se.add(new Option(EFFORT_NAMES[k]||k,k))); }
    if(!cl.models.includes(S.claudeModel)) S.claudeModel=cl.default; if(S.claudeEffort&&!cl.efforts.includes(S.claudeEffort)) S.claudeEffort='';
    sm.value=S.claudeModel; se.value=S.claudeEffort; $('t-share').classList.toggle('on',!!S.shareProfile);
    $('c-claude').textContent=inClaude()?'In use':'Used when Claude is on'; }
  try{ if(WIZ.avail) setupRows(); }catch(e){} }
function fillAdvanced(){ if(!CFG)return; renderNotes(); renderAccess(); renderVocab(); const c=CFG,p=c.params,t=c.thresholds;
  const rows=[['Mode',modeState&&modeState.label?modeState.label+' — change it at the top, or ask him':'—'],['Model',inClaude()?'Claude '+(CLAUDE_NAMES[S.claudeModel]||S.claudeModel)+' — through this PC’s Claude Code sign-in; Luke holds no key':(modeState&&modeState.name)||c.model],
    ['Where replies are made',inClaude()?'at Anthropic — what you say, your notes and any file he reads for you are sent there'+(S.shareProfile?', and your profile':'; your profile is not'):'on this PC; nothing leaves it'],
    ['Model server',inClaude()?'not in use':'password-protected; reached only through Luke’s own server'],['Context window',(c.ctx||'?')+' tokens'],
    ['Temperature',S.temp],['Reply length',(S.length||'brief')+' — change it above, or ask him; hard ceiling '+S.max+' tokens'],['Top-p',p.top_p],['Reasoning',inClaude()?EFFORT_NAMES[S.claudeEffort]:(S.think?'on':'off')],
    ['Conversation sent','last '+CTX_MSGS+' messages'],['Conversation saved',history.length+' messages (this browser)'],
    ['Voice',S.voice],['Speech speed',S.rate<0.9?'slow':S.rate<1.05?'measured':S.rate<1.25?'brisk':'fast'],['Speech','sentence by sentence, as the reply streams; speed changes apply mid-sentence'],
    ['Voice input', useLocal() ? (S.stt==='local-accurate'?'Whisper '+(S.sttModel==='small.en'?'small.en':'base.en'):(c.stt.label||c.stt.model))+' on this PC — private' : 'browser speech service (audio leaves the PC)'],['Wake word','"'+c.wakeWord+'"'],['Free conversation',S.barge?'on — speak over him to interrupt; 8 s to answer without his name':'off — his name is always required'],['Project watch',S.watch?'speaks up, once, when a project asks you something':'off'],['Folder check','verifies folder names on C: and D: (names only, read-only)'],['File reading',allowed.length?allowed.length+(allowed.length>1?' folders':' folder')+' allowed, read-only — he asks before any other':'no folders allowed yet — he asks first'],['Commands / changes','no access'],['Messages to Claude sessions',channels.length?'linked: '+channels.map(x=>x.name).join(', ')+' — say “Luke, tell <project> …”; he sends only after you confirm':'no sessions linked — say “Luke, start a session in <folder>”'],['Remembered notes',notes.length+' — say “Luke, remember that…”'],['Sleep and wake',wakeInfo&&wakeInfo.available?(wakeInfo.on?'“Luke, go to sleep” closes him; “Luke, wake up” brings him back (the microphone listens only for that phrase while he is asleep)':'“Luke, go to sleep” closes him; voice wake is switched off'):'“Luke, go to sleep” closes him; voice wake is not available'],['Summon key',c.desktop?(c.desktop.ok?c.desktop.hotkey+' brings his window up, or tucks it away':c.desktop.hotkey+' — not available: '+c.desktop.error):'—'],['Model memory','loads when you open Luke; released 10 minutes after his last window closes'],
    ['Listening','a sound must pass '+VAD.bar+' · '+(VAD.preroll*0.032).toFixed(2)+' s kept before the first word · '+VAD.talkBar+' while he talks'+(['micBar','leadIn','talkBar'].some(k=>S[k]!==DEF[k])?' — set by Tune to my voice':'')],
    ['Hold to talk',holdKeyCode()?'hold '+HOLD_KEYS[holdKeyCode()]+' (or press and hold MIC), talk, let go — no name needed, nothing leaves this PC':'key off — press and hold MIC instead'],
    ['Talk key',c.talkKey&&c.talkKey.ok?c.talkKey.hotkey+' from anywhere — brings him forward and listens for 8 seconds':'not available'+(c.talkKey&&c.talkKey.error?': '+c.talkKey.error:'')],
    ['New Claude sessions',c.autolink?'link to Luke automatically when you type claude in PowerShell — to undo, run install_autolink.ps1 -Remove in Luke’s interface folder':'not linked automatically — run install_autolink.ps1 in Luke’s interface folder to switch that on'],
    ['Names and corrections',vocab.words.length+' names, '+vocab.fixes.length+' learned corrections — listed below'],
    ['Throttle triggers',`RAM ${t.ram_elevated}/${t.ram_critical}% · VRAM ${t.vram_elevated}/${t.vram_critical}% · GPU ${t.gputemp_elevated}/${t.gputemp_critical}°C (pauses voice only)`],
    ['Polling',`stats ${c.statsIntervalMs}ms · sessions ${c.sessionsIntervalMs}ms`]];
  $('advConfig').innerHTML=rows.map(r=>`<div><span>${esc(r[0])}</span><b>${esc(String(r[1]))}</b></div>`).join('');
  if(!$('s-sys').dataset.touched) $('s-sys').value=S.sys||c.systemPrompt||'';
}
function openDrawer(o){ const was=$('drawer').classList.contains('open'); $('drawer').classList.toggle('open',o); $('scrim').classList.toggle('open',o); try{ drawerChanged(!!o, was); }catch(e){} }
function setVoiceOn(on){ S.voiceOn=on; saveSettings(); applySettingsUI(); if(!on){ ttsReset(); if(!busy) ttsDone(); } else warmVoice(); }
function setMicOn(on){ S.micOn=on; saveSettings(); applySettingsUI(); on?micStart():micStop(); }

$('gearBtn').onclick=()=>{ closeAlerts(); openDrawer(true); }; $('closeBtn').onclick=()=>openDrawer(false); $('scrim').onclick=()=>openDrawer(false);
$('s-temp').oninput=e=>{S.temp=parseFloat(e.target.value);$('c-temp').textContent=S.temp;saveSettings()};
$('s-max').oninput=e=>{S.max=parseInt(e.target.value);$('c-max').textContent=S.max;saveSettings()};
$('s-voice').onchange=e=>{S.voice=e.target.value;saveSettings();warmVoice(true); sampleVoice();};     // live preview: a deliberate change is heard at once
$('s-length').onchange=e=>{ S.length=e.target.value; saveSettings(); fillAdvanced(); };
$('s-appearance').onchange=e=>{ S.appearance=['dark','system','light'].includes(e.target.value)?e.target.value:'dark'; saveSettings(); applyAppearance(); };
$('s-stt').onchange=e=>{ S.stt=e.target.value; saveSettings(); if(S.micOn){ micStop(); micStart(); } applySettingsUI(); fillAdvanced(); };
$('s-rate').oninput=e=>{ S.rate=parseFloat(e.target.value); saveSettings();
  if(audioEl && speaking && curSpeed) audioEl.playbackRate=S.rate/curSpeed; };   // heard at once, mid-sentence
$('s-rate').onchange=()=>{ if(!speaking && !ttsBusy) sampleVoice(); };          // let go of the slider: a short sample at the new speed
// One short sample in the chosen voice and speed, only on a deliberate change (never on load, never over him).
let sampleAt=0;
function sampleVoice(){ if(busy||Date.now()-sampleAt<600) return; sampleAt=Date.now(); try{ ttsReset(); speak('This is how I sound.', $('s-voice').value, parseFloat($('s-rate').value)); }catch(e){} }
$('t-voice').onclick=()=>setVoiceOn(!S.voiceOn);
$('voiceBtn').onclick=()=>setVoiceOn(!S.voiceOn);
$('t-mic').onclick=()=>setMicOn(!S.micOn);
$('s-holdkey').onchange=e=>{ holdAbort(); S.holdKey=e.target.value; saveSettings(); applySettingsUI(); fillAdvanced(); };
$('s-endwait').onchange=e=>{ S.endWait=TUNE_OK.ends.includes(e.target.value)?e.target.value:'quick'; saveSettings(); applySettingsUI(); };
$('t-think').onclick=()=>{S.think=!S.think;saveSettings();applySettingsUI()};
$('s-claude').onchange=e=>{ S.claudeModel=e.target.value; saveSettings(); fillAdvanced(); };
$('s-effort').onchange=e=>{ S.claudeEffort=e.target.value; saveSettings(); fillAdvanced(); };
$('t-share').onclick=()=>{ S.shareProfile=!S.shareProfile; saveSettings(); applySettingsUI(); fillAdvanced(); };
$('t-watch').onclick=()=>{S.watch=!S.watch;saveSettings();applySettingsUI()};
$('t-asksend').onclick=()=>{ S.askSend=(S.askSend===false); saveSettings(); applySettingsUI(); showToast(S.askSend?'I’ll ask before I send anything to a session.':'I’ll send what you dictate, and say back what I sent.','good'); };
$('t-barge').onclick=()=>{ S.barge=!S.barge; saveSettings(); applySettingsUI(); if(micActive && !speaking) micResume(); };
$('previewBtn').onclick=()=>{ ttsReset(); speak(pick(["I am Luke. I speak when you need me, and not before.","Systems are steady, "+sir()+". I am listening, and I am ready.","Tell me what you need, and consider it done."]), $('s-voice').value, parseFloat($('s-rate').value)); };
$('advToggle').onclick=()=>{ const ab=$('advBody'), open=!ab.classList.contains('open'); glideToggle(ab, open, on=>ab.classList.toggle('open',on)); $('advToggle').textContent=open?'Show Less':'Show More'; $('advToggle').setAttribute('aria-expanded',String(open)); if(open){ fillAdvanced(); loadVocab(); refreshCfg(); } };
$('s-sys').addEventListener('input',e=>{e.target.dataset.touched='1'});
$('sysSave').onclick=()=>{ S.sys=$('s-sys').value.trim(); if(CFG&&S.sys===CFG.systemPrompt.trim()) S.sys=''; saveSettings(); notify(S.sys?'System message updated — it now shapes every reply.':'Using the default system message.','good'); };
$('exportBtn').onclick=exportChat;
$('resetBtn').onclick=()=>{ const b=$('resetBtn');      // a destructive action asks once: the first press only changes the words
  if(!b.dataset.sure){ b.dataset.sure='1'; b.textContent='Reset Every Setting? Press Again'; setTimeout(()=>{ delete b.dataset.sure; b.textContent='Reset to Defaults'; },5000); return; }
  delete b.dataset.sure; b.textContent='Reset to Defaults'; S={...DEF,voice:CFG.voice}; saveSettings(); $('s-sys').dataset.touched=''; applySettingsUI(); loadVoices(); fillAdvanced(); micStop(); notify('Settings reset to the defaults.','good'); };
$('clearBtn').onclick=()=>clearConversation();
$('memAdd').onclick=async()=>{ const v=$('memIn').value.trim(); if(v){ $('memIn').value=''; await postNote({text:v}); fillAdvanced(); } };
$('memIn').addEventListener('keydown',e=>{ if(e.key==='Enter') $('memAdd').click(); });
$('accAdd').onclick=async()=>{ const v=$('accIn').value.trim(); if(!v) return; if(checkField('accIn')) return; const d=await setAccess(v,true); if(d.ok){ $('accIn').value=''; fieldNote('accIn','Allowed, read-only.','ok'); fillAdvanced(); } else fieldNote('accIn','That folder can’t be allowed: '+d.message+'.','bad'); };
$('accIn').addEventListener('keydown',e=>{ if(e.key==='Enter') $('accAdd').click(); });
$('vocAdd').onclick=async()=>{ const v=$('vocIn').value.trim(); if(!v) return; if(checkField('vocIn')) return; const d=await postVocab({add:v}); if(d&&d.ok){ $('vocIn').value=''; fieldNote('vocIn','Added.','ok'); fillAdvanced(); } else fieldNote('vocIn','That can’t be added: '+((d&&d.error)||'the LUKE server did not answer')+'.','bad'); };
$('vocIn').addEventListener('keydown',e=>{ if(e.key==='Enter') $('vocAdd').click(); });
$('standbyBtn').onclick=()=>location.reload();
$('wakeBtn').onclick=()=>wakePage();
$('t-wake').onclick=async()=>{ if(!wakeInfo||!wakeInfo.available) return; try{ wakeInfo=await (await fetch('/wake_listen',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({on:!wakeInfo.on})})).json(); $('t-wake').classList.toggle('on',!!wakeInfo.on); fillAdvanced(); }catch(e){} };
$('send').onclick=()=>send();
$('in').addEventListener('keydown',e=>{ if(e.key==='Enter'&&!e.shiftKey){ e.preventDefault(); send(); } });
$('in').addEventListener('input',autoGrow);
$('stopBtn').onclick=stop;
$('bellBtn').onclick=()=>{ openDrawer(false); const o=$('alertDrop').classList.toggle('open'); if(o){ unseen.clear(); updateBell(); renderAlerts(); } };
$('adclear').onclick=()=>{ alerts.clear(); unseen.clear(); updateBell(); renderAlerts(); closeAlerts(); };
document.addEventListener('visibilitychange',()=>{ if(document.hidden) closeAlerts(); });
addEventListener('blur',closeAlerts);
$('in').addEventListener('focus',closeAlerts);
$('scrollBtn').onclick=()=>{ $('log').scrollTop=1e9; };
$('log').addEventListener('scroll',()=>$('scrollBtn').classList.toggle('show',!atBottom()));
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'){ if($('alertDrop').classList.contains('open')) $('alertDrop').classList.remove('open'); else if($('drawer').classList.contains('open')) openDrawer(false); else if(busy||speaking||ttsBusy) stop(); }
  else if(e.key==='/' && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)){ e.preventDefault(); $('in').focus(); } });
document.addEventListener('click',e=>{ if($('alertDrop').classList.contains('open') && !e.target.closest('#alertDrop') && !e.target.closest('#bellBtn')) $('alertDrop').classList.remove('open'); });
// Browsers block audio until the first interaction; unlock it then.
addEventListener('pointerdown',()=>{ try{ initAudio(); if(actx.state==='suspended') actx.resume(); }catch(_){} },{once:true});

