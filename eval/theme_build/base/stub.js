/* LUKE THEME-BUILD STUB — not part of Luke. make_base.py puts this FIRST in <head> of base.html.
   It makes the page render completely offline with stand-in data: every fetch is answered here (nothing ever
   reaches the network), the microphone is a silent stream made in the page, nothing is spoken, storage is reset
   and seeded on every load, and ?state=… forces one named state for a screenshot. See README.md. */
(function(){
'use strict';
const Q=new URLSearchParams(location.search), opt=k=>(Q.get(k)||'').toLowerCase();
const STATE=opt('state')||'idle';
const MODE=opt('mode')||(STATE==='claudeoff'?'fast':'claude');
const NOW=Date.now(), MIN=60000;
const demo=window.__stub={state:STATE, mode:MODE, machine:STATE==='critical'?'critical':(opt('machine')==='elevated'?'elevated':'nominal'),
  model:'ready', loadingUntil:0, statN:0, calls:[], unknown:[], nextReply:'', ready:false, error:''};

/* ---------- stand-in data ---------- */
const MODES=[{key:'fast',label:'FAST',name:'Qwen3-14B (stand-in)',blurb:'Quick answers. Lives entirely on the graphics card.'},
  {key:'deep',label:'DEEP',name:'Qwen4-35B-A3B (stand-in)',blurb:'The larger model, for harder questions.'},
  {key:'claude',label:'CLAUDE',name:'Claude (your subscription)',blurb:'Anthropic\u2019s Claude, through this PC\u2019s Claude Code sign-in. What you say in this mode leaves the PC.',cloud:true}];
const modeInfo=k=>MODES.find(m=>m.key===k)||MODES[0];
function config(){ return {name:'LUKE', subtitle:'LOCAL UNIFIED KNOWLEDGE EXECUTIVE', apiBase:'/v1', model:demo.mode==='claude'?'claude':'stand-in', ctx:demo.mode==='claude'?200000:32768,
  voice:'en_GB-alan-medium', systemPrompt:'You are Luke. (Stand-in system message for the offline theme page; the real one is long.)\n\nAnswer first. Be brief. Sound like a person talking.',
  params:{temperature:0.7, top_p:0.95, max_tokens:4096, chat_template_kwargs:{enable_thinking:false}}, speech:{length_scale:1.0, sentence_silence:0.12},
  thresholds:{ram_elevated:92, ram_critical:96, vram_elevated:98, vram_critical:100, cpu_elevated:94, cpu_critical:99, gputemp_elevated:88, gputemp_critical:93},
  statsIntervalMs:2000, sessionsIntervalMs:5000, wakeWord:'luke', stt:{local:true, model:'parakeet', models:['parakeet','base.en','small.en'], label:'Parakeet'}, tune:true,
  integrations:{github:{enabled:false,status:'planned'}, mcp:{enabled:false,status:'planned'}, tools:{enabled:false,status:'planned'}},
  profile:{file:'profile.md', text:'', address:'Mr. Hale'}, channelLauncher:'D:\\LUKE\\interface\\channel\\claude_luke.ps1', handsfree:1, modes:MODES,
  claude:{models:['haiku','sonnet','opus','fable'], efforts:['low','medium','high','xhigh'], default:'sonnet'},
  desktop:{hotkey:'Ctrl + Alt + L', ok:true, error:''}, talkKey:{hotkey:'Ctrl + Alt + Space', ok:true, error:''}, autolink:true, mode:demo.mode}; }
const VOICES={voices:['en_GB-alan-medium','en_US-joe-medium','en_US-norman-medium','en_US-ryan-high','kokoro-george (British)','kokoro-lewis (British)','kokoro-daniel (British)','kokoro-michael (American)','kokoro-george+daniel (British blend)'],
  default:'en_GB-alan-medium', speech:{normaliser:true, cancel:true, warm:true}};
function modelState(){ const m=modeInfo(demo.mode);
  if(demo.loadingUntil){ if(Date.now()<demo.loadingUntil) demo.model='loading'; else { demo.model='ready'; demo.loadingUntil=0; } }
  return {mode:m.key, status:demo.model, error:'', label:m.label, name:m.name, alias:m.key==='claude'?'claude':'stand-in', ctx:m.key==='claude'?200000:32768, for_s:131}; }
function stats(){ const n=demo.statN++, r1=x=>Math.round(x*10)/10, wob=(a,b,f)=>a+b*Math.sin(n*f+a);
  const crit=demo.machine==='critical', elev=demo.machine==='elevated', local=demo.mode!=='claude', TOT=68.1, VT=16303;
  const ramPct=crit?97.1:elev?93.4:r1(wob(40.2,.6,.9)), vramPct=crit?99.2:(local?r1(wob(61.5,.4,.7)):r1(wob(13,.3,.7)));
  const temp=crit?94:elev?81:r1(wob(local?58:46,1.2,.8)), cpu=crit?97:r1(Math.max(1,wob(local?31:9,6,1.3))), util=crit?99:r1(Math.max(0,wob(local?44:5,4,1.1)));
  const reasons=crit?['RAM critical','GPU temp critical']:elev?['RAM high']:[], ms=modelState(), up=ms.status==='ready';
  return {cpu, ram:{used_gb:r1(TOT*ramPct/100), total_gb:TOT, pct:ramPct}, swap:{used_gb:crit?9.8:1.2, total_gb:17.3, pct:crit?56.6:7.1},
    gpu:{name:'NVIDIA GeForce RTX 4070', util, vram_used:Math.round(VT*vramPct/100), vram_total:VT, vram_pct:vramPct, temp, power:crit?148:r1(wob(local?96:33,3,.6)), power_limit:null},
    disks:[{drive:'C',free_gb:85,total_gb:990,pct:91.4},{drive:'D',free_gb:818,total_gb:4001,pct:79.6}], procs:584, uptime_s:19380+n*2,
    state:crit?'critical':elev?'elevated':'nominal', reasons, recommend:{max_tokens:crit?512:1024, voice:!crit, defer:crit},
    model_up:up, model:ms, psutil:true, ui:1, wake:{on:true, available:true, listening:false, error:'', seq:0}, talk:{seq:0, age_s:null},
    events:{seq:8, age_s:.2, sessions:3, received:opt('note')?0:5, hooks:true}}; }
/* Six projects, one per kind of row. boardList() puts the three that need you first. */
const P=(o)=>Object.assign({sid:o.id, question:(o.questions||[])[0]||'', questions:[], linked:false, open:false, running:false, live:false, summarised:true, pending:false, turn:'t1'}, o);
const PROJECTS=[
  P({id:'a1b2c3d4', name:'Yarrow Panel', folder:'D:\\Yarrow Panel', state:'needs_you', age_s:32*60, linked:true, open:true, ask_id:'ask-yarrow-1',
     purpose:'Checking the Yarrow Panel controller module and its two board variants.', standing:'Both versions pass every check; four small fixes are proposed.',
     questions:['Do you approve the four fixes, so it can make them and rebuild both versions?']}),
  P({id:'e5f6a7b8', name:'OspreyBayModels', folder:'D:\\OspreyBayModels', state:'needs_you', age_s:4*60, open:true, ask_id:'ask-owm-1',
     purpose:'Improving Luke\u2019s interface: session fixes, Enter-to-start, and the look of the page.', standing:'Three design directions are built on an offline copy; none is applied yet.',
     questions:['Should the chosen design be shown to you before it is applied?','Which direction do you prefer: Signal, Plate or Lattice?','May it replace the current stylesheet in one step, keeping a backup?','Should the settings panel be restyled in the same pass, or later?']}),
  P({id:'c9d0e1f2', name:'The Anchored', folder:'D:\\The Anchored', state:'needs_you', age_s:38, running:true, live:true, wait:'permission', wait_sure:true, wait_s:38, ask_id:'ask-ans-1',
     wants:'Bash: npm run build -- --release', purpose:'Building The Anchored and preparing its first release build.', standing:'Waiting for your permission in its own window.'}),
  P({id:'0a1b2c3d', name:'Night Desk', folder:'D:\\Night Desk', state:'running', age_s:6, running:true, linked:true, open:true, live:true,
     purpose:'Builds a voice-driven project board and session bridge.', standing:'Six pieces are still building in the background; server wiring and page integration come next.'}),
  P({id:'4e5f6a7b', name:'Parts Ledger', folder:'D:\\Parts Ledger', state:'done', age_s:11*60,
     purpose:'Updating the cost script with fixture and packaging fees.', standing:'Finished: the estimate is now within nine dollars of the live cart.', finished:{id:'fin-parts-1', ran_s:840, age_s:660, away:true}}),
  P({id:'8c9d0e1f', name:'Voice Bench', folder:'D:\\Voice Bench', state:'stalled', age_s:3*3600+12*60,
     purpose:'Comparing speech engines for latency and accuracy.', standing:'Went quiet partway through the third run; it may be waiting in its own window.'}),
  P({id:'7c8d9e0f', name:'Bench Rig', folder:'D:\\Bench Rig', state:'done', age_s:2*3600+5*60,
     purpose:'Tidying the bench power-supply logger.', standing:'Finished: the logger now writes one file per day.'})];
function boardData(){ const b=opt('board'); if(b==='empty') return {projects:[]};
  const n=parseInt(b,10); return {projects:(n>0?PROJECTS.slice(0,n):PROJECTS).map(p=>({...p}))}; }
function channels(){ const c=[{id:'ch-yarrow-0001', name:'Yarrow Panel', cwd:'D:\\Yarrow Panel', connected_s:1840, pid:'55384', tag:'', session:'a1b2c3d4'},
    {id:'ch-night-0002', name:'Night Desk', cwd:'D:\\Night Desk', connected_s:304, pid:'41220', tag:'', session:'0a1b2c3d'}];
  if(opt('idle')) c.push({id:'ch-scratch-0003', name:'Scratch', cwd:'D:\\Scratch', connected_s:40, pid:'9120', tag:'', session:''});
  return {channels:opt('board')==='empty'?[]:c}; }
const SESSIONS={sessions:[{id:'0a1b2c3d', project:'D:\\Night Desk', age_s:6, active:true, subagent:false, goal:'wire the board into the page', asks:['wire the board into the page'], latest:'wire the board into the page', last:{role:'assistant', text:'Six pieces are still building in the background.'}},
  {id:'c9d0e1f2', project:'D:\\The Anchored', age_s:38, active:true, subagent:false, goal:'make the release build', asks:[], latest:'make the release build', last:{role:'assistant', text:'Running the release build now.'}}], total:2};
const BRIEFING={hours:12, items:[
  {name:'Yarrow Panel', id:'a1b2c3d4', state:'waiting', age_s:32*60, goal:'check both board variants', asks:[], latest:'', report:'', last:''},
  {name:'OspreyBayModels', id:'e5f6a7b8', state:'waiting', age_s:4*60, goal:'improve the look of the page', asks:[], latest:'', report:'', last:''},
  {name:'Night Desk', id:'0a1b2c3d', state:'running', age_s:6, goal:'wire the board into the page', asks:[], latest:'', report:'', last:''},
  {name:'Parts Ledger', id:'4e5f6a7b', state:'finished', age_s:11*60, goal:'update the cost script', asks:[], latest:'', report:'', last:''},
  {name:'Voice Bench', id:'8c9d0e1f', state:'stopped', age_s:3*3600+12*60, goal:'compare speech engines', asks:[], latest:'', report:'', last:''}]};
let NOTES=[{id:'n1', text:'The port number is 8750.'},{id:'n2', text:'I prefer short spoken answers; details on screen.'}];
let ACCESS=['D:\\Yarrow Panel\\docs','D:\\Notes'];
let VOCAB={words:['Yarrow Panel','OspreyBayModels','The Anchored'], fixes:[{heard:'your panel', meant:'Yarrow Panel', n:3},{heard:'night dusk', meant:'Night Desk', n:1}]};
const TUNE_LINES=[{id:'room',kind:'room',text:'',seconds:5},{id:'l01',kind:'short',text:'Luke, go to sleep.'},{id:'l02',kind:'short',text:'Luke, brief me.'},{id:'l03',kind:'short',text:'Luke, stop.'},{id:'l04',kind:'short',text:'Send it.'},{id:'l05',kind:'short',text:'Yes, go ahead.'},
  {id:'l06',kind:'project',text:'Luke, start a session in Yarrow Panel.'},{id:'l07',kind:'project',text:'Luke, what does Osprey Bay Models need from me?'},{id:'l08',kind:'project',text:'Luke, what\u2019s the status of The Anchored?'},
  {id:'l09',kind:'number',text:'Luke, set a reminder for seven forty five tomorrow morning.'},{id:'l10',kind:'number',text:'Luke, remember the port number is eight seven five zero.'},
  {id:'l11',kind:'long',text:'Luke, when the build has finished, tell me what changed and whether anything still needs me.',long:true},{id:'l12',kind:'long',text:'I was thinking about the plan for next week, and I would like to go through it with you before Friday.',long:true},
  {id:'echo',kind:'echo',text:'Luke, hold on a moment.',say:'This is my voice.'}];
const TUNE_RESULT={items:[
  {say:'You speak more softly than I expected. I\u2019ll listen for quieter sound.', evidence:'median speech level 0.011 against a bar of 0.008 \u00b7 2 of 12 first words clipped', change:true},
  {say:'You pause mid-sentence. I\u2019ll wait a little longer before answering.', evidence:'longest pause inside a line 1.4 s \u00b7 end wait quick (0.9 s) cut 3 of 12 lines', change:true},
  {say:'I hear your name for me reliably.', evidence:'\u201cLuke\u201d recognised in 10 of 10 lines', change:false},
  {say:'My own voice doesn\u2019t come back loudly enough to confuse me.', evidence:'echo level 0.006 against a talk bar of 0.03', change:false}],
  recommend:{micBar:0.005, leadIn:32, endWait:'patient', talkBar:0.03, stt:'local', sttModel:'base.en'}};

/* ---------- storage: reset and seeded on every load, so every load looks the same ---------- */
const HISTORY=[
  {role:'user', content:'How is the machine holding up?', t:NOW-58*MIN},
  {role:'assistant', content:'Steady. Memory is about **two fifths full** and the graphics card is barely working. The only thing worth knowing is that `D:` has plenty of room, but `C:` is down to its last 85 GB.', t:NOW-58*MIN},
  {role:'user', content:'Luke, read the build notes in Yarrow Panel.', t:NOW-55*MIN, v:1, h:'luke read the build notes in your panel'},
  {role:'assistant', content:'The build notes are in D:\\Yarrow Panel\\docs, which I haven\u2019t been allowed to read. May I?', t:NOW-55*MIN}];
function seed(){ const wipe=st=>{ try{ const ks=[]; for(let i=0;i<st.length;i++){ const k=st.key(i); if(/^(luke|anorak)\./.test(k)) ks.push(k); } ks.forEach(k=>st.removeItem(k)); }catch(e){} };
  wipe(localStorage); wipe(sessionStorage);
  const put=(k,v)=>{ try{ localStorage.setItem(k, typeof v==='string'?v:JSON.stringify(v)); }catch(e){} };
  put('luke.settings',{voice:'en_GB-alan-medium', voiceOn:true, micOn:false, v:4});
  if(STATE!=='empty') put('luke.history',HISTORY);
  put('luke.lastBrief',String(NOW)); put('luke.lastSeen',String(NOW-60*MIN)); put('luke.needsV','2'); put('luke.lastGreeting','Good to have you back.');
  const seen={}, fin={}; PROJECTS.forEach(p=>{ if(p.state==='needs_you') seen[p.id+'|r:'+p.ask_id]=NOW; if(p.finished) fin[p.finished.id]=NOW; });   // he has already told you of these: nothing is announced by itself
  put('luke.needsSeen',seen); put('luke.finSeen',fin); }
try{ seed(); }catch(e){}

/* ---------- the network: every request is answered here ---------- */
const json=(o,status)=>new Response(JSON.stringify(o),{status:status||200, headers:{'Content-Type':'application/json'}});
function sse(text, slow){ const enc=new TextEncoder(), words=text.match(/\S+\s*/g)||[text];
  const tail=[{timings:{predicted_per_second:demo.mode==='claude'?123:58, prompt_n:940, predicted_n:words.length, cache_n:0}}];
  if(demo.mode==='claude') tail.push({claude:{model:'claude-sonnet'}});
  const frames=words.map(w=>({choices:[{delta:{content:w}}]})).concat(tail).map(o=>'data: '+JSON.stringify(o)+'\n\n').concat(['data: [DONE]\n\n']);
  const body=new ReadableStream({ async start(c){ if(slow) await new Promise(r=>setTimeout(r,900));
    for(const f of frames){ c.enqueue(enc.encode(f)); if(slow) await new Promise(r=>setTimeout(r,45)); } c.close(); } });
  return new Response(body,{status:200, headers:{'Content-Type':'text/event-stream'}}); }
function chat(body){ let last=''; try{ last=String(JSON.parse(body).messages.slice(-1)[0].content||''); }catch(e){}
  let t=demo.nextReply; demo.nextReply='';
  if(!t) t=/has just opened your window/.test(last)?'Good to have you back, Mr. Hale. Yarrow Panel is waiting on one answer from you.'
    :'This is a stand-in reply from the offline theme page. Nothing was sent anywhere, and no model is running behind it.';
  return sse(t, demo.ready); }
function route(path, q, m, body){ let j={}; if(m==='POST' && typeof body==='string'){ try{ j=JSON.parse(body); }catch(e){} }
  switch(path){
    case '/config': return json(config());
    case '/voices': return json(VOICES);
    case '/stats': return json(stats());
    case '/v1/models': return json({object:'list', data:[{id:'stand-in'}]});
    case '/v1/chat/completions': return chat(body);
    case '/sessions': return json(opt('board')==='empty'?{sessions:[],total:0}:SESSIONS);
    case '/channels': return json(channels());
    case '/board': return json(boardData());
    case '/projects': return json({projects:PROJECTS.map(p=>({name:p.name, folder:p.folder}))});
    case '/briefing': return json(BRIEFING);
    case '/memory': if(m==='POST'){ if(j.forget) NOTES=NOTES.filter(n=>n.id!==j.forget); else if(j.text) NOTES=NOTES.concat({id:'n'+Date.now(), text:String(j.text)}); return json({ok:true, notes:NOTES}); } return json({notes:NOTES});
    case '/access': if(m==='POST'){ ACCESS=j.allow?[...new Set(ACCESS.concat(String(j.path)))]:ACCESS.filter(f=>f!==j.path); return json({ok:true, folders:ACCESS}); } return json({folders:ACCESS});
    case '/vocab': if(m==='POST'){ if(j.add) VOCAB.words=[...new Set(VOCAB.words.concat(String(j.add)))]; if(j.remove) VOCAB.words=VOCAB.words.filter(w=>w!==j.remove); if(j.forget_fix) VOCAB.fixes=VOCAB.fixes.filter(f=>f.heard!==j.forget_fix);
        if(j.learn) VOCAB.fixes=VOCAB.fixes.concat({heard:j.learn.heard, meant:j.learn.meant, n:1}); return json({ok:true, words:VOCAB.words, fixes:VOCAB.fixes}); } return json(VOCAB);
    case '/model': demo.mode=modeInfo(j.mode).key; demo.model='loading'; demo.loadingUntil=Date.now()+2500; return json(modelState());
    case '/sleep': demo.model='asleep'; return json({ok:true});
    case '/wake_listen': return json({on:!!j.on, available:true, listening:false, error:'', seq:0});
    case '/speak': return new Response(null,{status:204});          // nothing is ever spoken
    case '/speak_cancel': case '/speak_warm': return json({ok:true});
    case '/transcribe': return json({text:'', raw:'', fixed:[]});
    case '/session_send': return json({ok:true, name:(channels().channels.find(c=>c.id===j.to)||{name:'the session'}).name});
    case '/session_start': return json({ok:false, message:'this is the offline theme page; nothing is opened'});
    case '/session_started': return json({ok:false});
    case '/session_target': return json({folder:null, name:null, suggest:[], running:false, linked:false});
    case '/session_detail': return json({age_s:40, messages:[{role:'user', text:'Stand-in request.'},{role:'assistant', text:'Stand-in report from a session.'}]});
    case '/project_look': return json({ok:false, reason:'not_found', text:'[PROJECT FILES \u2014 not read]'});
    case '/project_activity': return json({ok:false});
    case '/fs_check': return json({matches:[]});
    case '/fs_lookup': return null;                                  // answered with JSON null: "nothing found"
    case '/voice_check': if(q.get('run')) return json({ok:true, state:'done', result:TUNE_RESULT});
      return json({ok:true, lines:TUNE_LINES, stored:{runs:1, clips:13, bytes:2400000}, defaults:{micBar:0.008, leadIn:24, endWait:'quick', talkBar:0.03, stt:'local', sttModel:'base.en'}, busy:false});
    case '/voice_check/start': return json({ok:false});              // the check itself needs a real microphone
    case '/voice_check/delete': case '/voice_check/finish': case '/voice_check/clip': return json({ok:true});
  }
  return undefined; }
window.fetch=async function(url, o){ const u=String(url&&url.url||url), m=((o&&o.method)||'GET').toUpperCase();
  const full=u.replace(/^[a-z]+:\/\/[^/]*/i,'').replace(/^.*?(?=\/(?:v1\/|[a-z_]+(?:[/?]|$)))/i,''), path=full.split('?')[0], q=new URLSearchParams(full.split('?')[1]||'');
  demo.calls.push(m+' '+path);
  let r; try{ r=route(path, q, m, o&&o.body); }catch(e){ r=undefined; }
  if(r===null) return json(null);
  if(r===undefined){ demo.unknown.push(m+' '+path); console.warn('LUKE stub: no stand-in for', m, path); return json({ok:false, stub:true}); }
  return r; };
try{ window.XMLHttpRequest=function(){ throw new Error('LUKE stub: no network on this page'); }; }catch(e){}
try{ window.WebSocket=function(){ throw new Error('LUKE stub: no network on this page'); }; window.EventSource=window.WebSocket; }catch(e){}
try{ navigator.sendBeacon=()=>true; }catch(e){}
try{ delete window.BroadcastChannel; if('BroadcastChannel' in window) window.BroadcastChannel=function(){ this.postMessage=()=>{}; this.close=()=>{}; }; }catch(e){}   // two copies open side by side never put each other to rest

/* ---------- microphone, speech, audio: silent stand-ins ---------- */
let gumCtx=null, gumDest=null;
const fakeMic=async()=>{ if(!gumCtx){ gumCtx=new (window.AudioContext||window.webkitAudioContext)(); gumDest=gumCtx.createMediaStreamDestination(); const o=gumCtx.createConstantSource(); o.offset.value=0; o.connect(gumDest); o.start(); }
  if(gumCtx.state==='suspended') await gumCtx.resume().catch(()=>{});
  return gumDest.stream.clone(); };
try{ if(!navigator.mediaDevices) Object.defineProperty(navigator,'mediaDevices',{value:{}, configurable:true}); navigator.mediaDevices.getUserMedia=fakeMic; navigator.mediaDevices.enumerateDevices=async()=>[]; }catch(e){}
try{ delete window.SpeechRecognition; delete window.webkitSpeechRecognition; window.SpeechRecognition=window.webkitSpeechRecognition=undefined; }catch(e){}
try{ if(window.speechSynthesis){ window.speechSynthesis.speak=()=>{}; window.speechSynthesis.cancel=()=>{}; } }catch(e){}
try{ HTMLMediaElement.prototype.play=function(){ return Promise.resolve(); }; }catch(e){}       // no element ever plays a sound
/* a believable spectrum for the moving line: his voice (speaking) or yours (listening) */
const spectrum=k=>({ getByteFrequencyData(a){ const t=performance.now()/1000; for(let i=0;i<a.length;i++){ const f=i/a.length;
  a[i]=Math.max(0,Math.min(255,Math.round(255*k*(0.30+0.55*Math.exp(-Math.pow((f-0.10)/0.14,2))+0.25*Math.exp(-Math.pow((f-0.42)/0.10,2)))*(0.72+0.28*Math.sin(i*1.7+t*6)*Math.cos(i*0.6-t*2.3))))); } } });

/* ---------- after the page's own boot: the stand-in conversation, then the state asked for ---------- */
/* Everything below calls the page's own functions and globals (addMsg, sendRow, askRow, answerRow, toggleRow, openDrawer,
   tuneOpen …), so what is on screen is what the page itself draws. */
function settled(){ try{ return !!(CFG && welcomed && !busy && window.__stats && (board||STATE==='asleep')); }catch(e){ return false; } }
const nap=ms=>new Promise(r=>setTimeout(r,ms));
async function conversation(){
  const log=document.getElementById('log');
  const first=[...log.querySelectorAll('.msg.assistant')].find(el=>/May I\?/.test(el.textContent));          // the earlier permission question: answered, so its buttons are spent
  if(first){ askRow(first.querySelector('.body')); first.querySelector('.askrow').classList.add('done'); }
  addMsg('user','Brief me.');
  demo.nextReply='Two things are waiting on you: Yarrow Panel wants your approval for four fixes, and OspreyBayModels has four questions about the new look. Night Desk is still building, Parts Ledger finished, and Voice Bench has gone quiet.';
  try{ await briefing(false); }catch(e){ demo.error+=' briefing:'+e.message; }
  const u=addMsg('user','Tell Yarrow Panel to go ahead with option two.'); markVoice(u.parentElement,'Tell Yarrow Panel to go ahead with option two.','tell your panel to go ahead with option two');
  sendRow(addMsg('assistant','To Yarrow Panel: \u201cgo ahead with option two.\u201d Send it?'));
  addMsg('user','What does The Anchored need from me?');
  const b=addMsg('assistant','The Anchored is waiting for your permission to run its release build, `npm run build -- --release`. That has to be answered in its own window; I can\u2019t allow it from here. Everything else there is done, so once you say yes it should finish by itself.');
  const meta=document.createElement('div'); meta.className='meta'; meta.textContent=(demo.mode==='claude'?'CLAUDE \u00b7 Sonnet':modeInfo(demo.mode).label)+' \u00b7 1.3s'; b.parentElement.appendChild(meta);
  const p=board&&board.projects.find(x=>x.id==='e5f6a7b8');
  if(p) answerRow(addMsg('assistant',askLine(p)), p);
  else addMsg('assistant','Nothing is waiting on you right now.');
  for(let i=0;i<50 && (ttsBusy||speaking||busy);i++) await nap(40);      // his last reply is "said" (silently) first: finishing it clears the line below
  /* the line under the conversation: what he heard, with the word he mended; and the "carry on" control */
  const h=document.getElementById('heard'); h.textContent='\u25b8 Tell Yarrow Panel to go ahead with option two';
  const w=document.createElement('span'); w.className='was'; w.textContent=' (heard \u201cyour panel\u201d)'; h.appendChild(w);
  heardShown={text:'Tell Yarrow Panel to go ahead with option two', raw:'tell your panel to go ahead with option two', display:h.textContent}; heardMark();
  cutOff='and the rest of what he was saying when you spoke.'; offerCarryOn(); clearTimeout(cutTimer);
  log.scrollTop=1e9; }
function toast(kind){ const T={good:['Listening is now set to your voice.','good',{text:'UNDO',go(){}}], info:['Yarrow Panel has gone quiet \u2014 it may be waiting on you.','info'], warn:['A reply was cut off: connection lost','warn'], crit:['Could not switch \u2014 the LUKE server did not answer.','crit']};
  const a=T[kind]||T.good; showToast(a[0],a[1],a[2]); clearTimeout(toastTimer); }
const STATES={
  idle(){},
  claudeoff(){},                                                   // the mode is set before boot (FAST, on this PC); nothing more to force
  empty(){},                                                       // first run: no history, the greeting and the quick prompts
  listening(){ S.micOn=true; armed=true; micAnalyser=spectrum(.55); micFreq=new Uint8Array(64); dropCarryOn(); heardShown=null; updateMic(); },
  thinking(){ dropCarryOn(); document.getElementById('heard').textContent=''; closeRows();
    addMsg('user','What changed in Yarrow Panel since this morning?'); addMsg('assistant','').classList.add('cursor');
    busy=true; app.classList.add('thinking'); plate('THINKING','on'); updateStop(); },
  speaking(){ dropCarryOn(); document.getElementById('heard').textContent=''; closeRows();
    addMsg('user','What changed in Yarrow Panel since this morning?');
    addMsg('assistant','Two parts were swapped for ones that are in stock, and the cost files were rebuilt to match. Nothing else moved.');
    analyser=spectrum(.8); freq=new Uint8Array(64); speaking=true; app.classList.add('speaking'); plate('SPEAKING','on'); updateStop(); },
  holding(){ dropCarryOn(); micAnalyser=spectrum(.6); micFreq=new Uint8Array(64); hold.on=true; hold.state=['ONLINE','on']; app.classList.add('holding','listening'); document.getElementById('micBtn').classList.add('hold');
    plate('HOLD \u00b7 LISTENING','on'); document.getElementById('heard').textContent='\u25cf Listening \u2014 let go when you\u2019re done'; },
  async asleep(){ demo.model='asleep'; await goToSleep('',true); },
  standby(){ standby=true; document.getElementById('standby').classList.add('show'); },
  settings(){ openDrawer(true); },
  'settings-adv'(){ openDrawer(true); document.getElementById('advToggle').click(); const d=document.getElementById('drawer'); d.scrollTop=document.getElementById('advToggle').offsetTop-16; },
  async tune(){ await tuneOpen(); },
  async 'tune-line'(){ await tuneOpen(); tune.lines=TUNE_LINES; tune.i=6; tune.on=true; tuneProgress(); tuneShow('Read this aloud',TUNE_LINES[6].text);
    document.getElementById('tuneMeter').style.display=''; tuneMeter(0.02);
    tuneRow([{text:'redo last line',link:true,id:'tuneRedo',go(){}},'sp',{text:'stop',link:true,id:'tuneStop',go:tuneClose}]); document.getElementById('tuneNote').textContent='Your recordings stay on this PC.'; },
  async 'tune-result'(){ await tuneOpen(); tuneResult(TUNE_RESULT); if(opt('nums')) document.getElementById('tuneList').classList.add('nums'); },
  opened(){ const n=Math.max(1,parseInt(opt('row'),10)||1), el=document.querySelectorAll('#sessList .prow')[n-1]; if(el){ toggleRow(el.dataset.id); el.scrollIntoView({block:'nearest'}); } },
  critical(){ clearTimeout(toastTimer); const d=document.querySelector('.desk'); d.scrollTop=d.scrollHeight; },      // the load itself comes from /stats; the page raises the alert and the toast
  toast(){ toast(opt('toast')||'good'); },
  /* theme_apply additions: the live status line waiting on a yes (amber line + .dot.wait), and the Keys row in Settings */
  waiting(){ pendingSend={name:'Yarrow Panel', text:'go ahead with option two', to:'ch-yarrow-0001'}; try{ statusTick(); }catch(e){} },
  /* rarely seen pieces: a pre block and a list in a reply, a system line, the start-session path box, the correction field */
  extras(){ dropCarryOn(); document.getElementById('heard').textContent='';
    const b=addMsg('assistant','Here is the command, then the two steps:\n```\nnpm run build -- --release\ncd "D:\\The Anchored" && git status --short\n```');
    b.insertAdjacentHTML('beforeend','<ul><li>Check the board for anything new.</li><li>Send the answer to Yarrow Panel.</li></ul>');
    addMsg('sys','The model server stopped answering; trying again.');
    startRow(addMsg('assistant','Start a session in this folder?'),'D:\\Yarrow Panel\\firmware','START');
    const f=document.querySelector('.msg.user .who .fix'); if(f){ f.click(); } },
  /* for the forced-state build (":hover" -> ".fh", ":focus-visible" -> ".ff" in the stylesheet): mark one of each control */
  forced(){ const q=s=>document.querySelector(s), add=(s,c)=>{ const e=q(s); if(e) e.classList.add(c); };
    add('#micBtn','fh'); add('#clearBtn','ff'); add('.seg div[data-mode=fast]','fh'); add('.seg div[data-mode=deep]','ff'); add('#bellBtn','fh'); add('#gearBtn','ff');
    const live=[...document.querySelectorAll('.askrow:not(.done)')].pop(); if(live){ live.children[0].classList.add('ff'); live.children[1].classList.add('fh'); }
    const done=document.querySelector('.askrow:not(.done)'); if(done&&done!==live){ done.children[0].classList.add('fh'); done.children[1].classList.add('ff'); }
    add('.send','ff'); const rows=document.querySelectorAll('#sessList .prow'); if(rows[0]) rows[0].classList.add('fh'); if(rows[1]) rows[1].classList.add('ff');
    add('#machineMore','fh'); add('#carryOn','fh'); const m=[...document.querySelectorAll('.msg.assistant')].pop(); if(m) m.classList.add('fh'); },
  'forced-settings'(){ openDrawer(true); const d=document.getElementById('drawer'), all=s=>[...d.querySelectorAll(s)];
    const p=all('.prev'); if(p[0]) p[0].classList.add('fh'); const t=all('.toggle'); if(t[0]) t[0].classList.add('fh'); if(t[1]) t[1].classList.add('ff');
    const se=all('.set select'); if(se[0]) se[0].classList.add('fh'); if(se[1]) se[1].classList.add('ff');
    const r=all('input[type=range]'); if(r[0]) r[0].classList.add('ff'); if(r[1]) r[1].classList.add('fh');
    const c=document.getElementById('closeBtn'); if(c) c.classList.add('fh'); },
  'settings-keys'(){ openDrawer(true); const d=document.getElementById('drawer'), k=document.getElementById('keysSet'); if(k) d.scrollTop=k.offsetTop-120; },
  alerts(){ notify('The model server went offline.','crit','model'); notify('A reply was cut off: connection lost','warn','reply'); notify('A reply was cut off: connection lost','warn','reply'); clearTimeout(toastTimer); document.getElementById('toast').className='toast';
    document.getElementById('bellBtn').click(); },
};
async function stage(){
  for(let i=0;i<80 && !settled();i++) await nap(40);
  if(!settled()) demo.error+=' boot did not settle;';
  try{ lastTps=demo.mode==='claude'?123:58; tick(); }catch(e){}
  try{ for(let i=0;i<60;i++){ const k=i/59; cpuH.push(18+14*Math.sin(k*9)+8*Math.sin(k*31)); gpuH.push(30+26*Math.sin(k*6+1)+6*Math.sin(k*40)); ramH.push(40+2*Math.sin(k*4)); } while(cpuH.length>60){ cpuH.shift(); gpuH.shift(); ramH.shift(); } }catch(e){}
  try{ if(STATE!=='empty') await conversation(); }catch(e){ demo.error+=' conversation:'+e.message+';'; console.error('LUKE stub',e); }
  for(let i=0;i<40 && (function(){ try{ return busy; }catch(e){ return false; } })();i++) await nap(40);
  /* the project in focus (#focusTag, .prow.focus): Night Desk unless &focus=0 */
  try{ if(opt('focus')!=='0' && STATE!=='empty' && typeof setFocus==='function') setFocus('Night Desk','D:\\Night Desk'); }catch(e){ demo.error+=' focus:'+e.message+';'; }
  try{ if(STATES[STATE]) await STATES[STATE](); else demo.error+=' unknown state '+STATE+';'; }catch(e){ demo.error+=' state:'+e.message+';'; console.error('LUKE stub',e); }
  try{ if(opt('machine')==='open' || STATE==='critical'){ const c=document.getElementById('machineCard'); if(!c.classList.contains('open')) document.getElementById('machineMore').click(); if(STATE==='critical'){ const d=document.querySelector('.desk'); d.scrollTop=d.scrollHeight; } }
    if(opt('toast') && STATE!=='toast' && opt('toast')!=='off') toast(opt('toast'));
    if(opt('desk')==='bottom'){ const d=document.querySelector('.desk'); d.scrollTop=d.scrollHeight; }
    if(opt('log')==='top') document.getElementById('log').scrollTop=0; else if(parseInt(opt('log'),10)>=0) document.getElementById('log').scrollTop=parseInt(opt('log'),10);
    if(parseInt(opt('drawer'),10)>=0) document.getElementById('drawer').scrollTop=parseInt(opt('drawer'),10);
  }catch(e){ demo.error+=' options:'+e.message+';'; }
  /* still=1 (what shoot.py asks for): entrance animations and transitions are taken to their end, so a screenshot never
     catches the opening sweep or a panel half-way in. Endless ones (the emblem, blinking marks) are left running. */
  if(opt('still')){ await nap(80); try{ void document.body.offsetWidth; document.getAnimations().forEach(a=>{ try{ if(a.effect.getComputedTiming().iterations!==Infinity) a.finish(); }catch(e){} }); }catch(e){} }
  demo.ready=true; document.documentElement.setAttribute('data-stub-ready', demo.error?'error':'1');
  if(demo.error||demo.unknown.length) console.warn('LUKE stub:', demo.error, demo.unknown.join(', ')); }
addEventListener('DOMContentLoaded',()=>{ stage(); });
})();
