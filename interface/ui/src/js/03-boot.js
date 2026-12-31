// ---------- boot ----------
// Only one window answers at a time: opening Luke somewhere else puts this one to rest.
const PAGE_ID=Math.random().toString(36).slice(2), bc=('BroadcastChannel' in window)?new BroadcastChannel('luke'):null;
let standby=false, welcomed=false, bootNote=null, seenSaved=0, uiVer=0, asleepPage=false, wakeInfo=null, wakeSeq=null;
const prevSeen=+(localStorage.getItem('luke.lastSeen')||0);       // when a Luke window was last open, before this one
if(bc) bc.onmessage=e=>{ const m=e.data||{}; if(m.hello && m.hello!==PAGE_ID && !standby){ standby=true; try{ holdAbort(); stop(); micStop(); }catch(_){} $('standby').classList.add('show'); } };
async function boot(){
  if(bc) bc.postMessage({hello:PAGE_ID});
  const prior=loadHistory();
  history=prior; renderPrior(prior);          // today in the log, anything older behind "Show earlier"; notices are cards, not messages (38-cards.js)
  try{
    CFG=await (await fetch('/config')).json();
    { const nm=String(CFG.name||'LUKE'), h=$('subtitle'), lg=h.querySelector('.logo'), ex=h.querySelector('.exp');   // the logo, and the expansion beside it
      const words=String(CFG.subtitle||'').trim().split(/\s+/).filter(Boolean).map(w=>w.charAt(0).toUpperCase()+w.slice(1).toLowerCase());
      if(lg) lg.setAttribute('aria-label', nm);
      if(ex && words.length) ex.innerHTML=words.map(w=>`<b>${esc(w.charAt(0))}</b>${esc(w.slice(1))}`).join(' ');
      h.setAttribute('aria-label', words.length ? nm+': '+words.join(' ') : nm); if(words.length) h.title=words.join(' '); }   // the logo only; the words are its name and tooltip (2026-12-19)
    if(!S.voice) S.voice=CFG.voice;
  }catch(e){ notify('The LUKE server on port 8750 is not answering.','crit','server'); return; }
  await loadVoices(); warmVoice(); applySettingsUI(); renderChips(); await Promise.all([loadNotes(), loadAccess(), loadVocab()]);
  try{ await wizBoot(); }catch(e){ console.warn('LUKE setup:',e); }   // first-run setup (37-setup-wizard.js); an older server has none
  try{
    await fetch(CFG.apiBase+'/models').then(r=>{if(!r.ok)throw 0;});
    modelUp=true; setState('ONLINE','on'); welcome();
  }catch(e){ const st=await fetch('/stats').then(r=>r.json()).catch(()=>null), loading=!!(st&&st.model&&st.model.status==='loading');
    setState(loading?'LOADING MODEL':'MODEL OFFLINE', loading?'on':'off');
    bootNote=addMsg('assistant', loading?'One moment — I’m waking up. I’ll be with you as soon as the model is loaded.':provWhyNobody()||'The model isn’t running. Settings › Model shows what it needs.').parentElement; }
  initModeSwitch();
  pollStats(); pollSessions(); pollBoard(); loadProjects(); tick();
  if(S.micOn) micStart();   // the saved MIC preference must actually start the recognizer
}
// First words when he comes up: a briefing on the first visit of the day, otherwise a greeting.
async function welcome(){ if(welcomed||standby) return; if(WIZ.open && !WIZ.sheet) return;   // the setup wizard first; it calls welcome() when it is done
  welcomed=true;
  if(bootNote){ bootNote.remove(); bootNote=null; }
  if(talkAtLoad) return;                                        // opened by the talk key: he is listening, not greeting
  try{ if(sessionStorage.getItem('luke.quiet')){ sessionStorage.removeItem('luke.quiet'); showToast('Luke was updated.','good'); return; } }catch(e){}   // reloaded itself after an update: no need to greet again
  if(!WIZ.avail && needsIntro()) return onboardStart();         // the chat-style questions only where the server has no setup wizard
  if(S.greeting==='none') return;                                   // they asked for no greeting
  const last=+(localStorage.getItem('luke.lastBrief')||0), now=new Date();
  if(S.greeting!=='hello' && new Date(last).toDateString()!==now.toDateString() && now.getHours()>=4 && await briefing(true)) return;
  history.length ? greetReturning() : greet(); }
function timeOfDay(){ const h=new Date().getHours(); return ((h<5?'You’re up late, ':h<12?'Good morning, ':h<18?'Good afternoon, ':'Good evening, ')+sir()+'.').replace(/,\s+\./,'.'); }
function greet(){
  const tod=timeOfDay(), hi=pick([
    `${tod} ${CFG.name} here, and everything is steady. What do you need?`,
    S.micOn ? `${tod} I'm here and listening — tell me where you'd like to begin.` : `${tod} I'm here. Tell me where you'd like to begin.`,
    `${tod} The machine is calm and your work is in view. How can I help?`,
    `${tod} Ready when you are. What are we doing today?`,
  ]);
  addMsg('assistant',hi); if(S.voiceOn) speak(hi);
}
// Coming back to an earlier conversation: he reminds you, in his own words, what you were last working on.
async function greetReturning(){
  const tod=timeOfDay(), fallback=`${tod} Good to have you back. Shall we pick up where we left off?`;
  const my=++runId; busy=true; greeting=true; app.classList.add('thinking'); setState('THINKING','on'); updateStop();
  const bodyEl=addMsg('assistant',''), msgEl=bodyEl.parentElement; bodyEl.classList.add('cursor');
  const recent=history.slice(-8).map(m=>`${m.role==='user'?'USER':'YOU'}: ${m.content.slice(0,400)}`).join('\n');
  const lastHi=localStorage.getItem('luke.lastGreeting')||'';
  const ask=`[The user has just opened your window. Say hello the way a colleague who knows them well would: one short, natural sentence, in the spirit of "${tod}" but in your own words. Then, only if the readings below show something worth knowing right now, add one short clause about it: a session that is waiting on them, or what is still running. Otherwise just ask what they need, or say nothing more. Twenty-five words at most in all. Do not recap the earlier conversation unless it was left unfinished. Do not repeat the wording of your last greeting, which was: "${lastHi.slice(0,160)}". No lists.]\n\n${liveContext()}\n\nWhat was said last time, most recent last:\n${recent}`;
  const r=await streamReply(bodyEl,[{role:'system',content:persona()},{role:'user',content:ask}],160,false);
  if(my!==runId){ bodyEl.classList.remove('cursor'); if(!r.acc) msgEl.remove(); return; }   // you started talking: that takes over
  currentAbort=null; greeting=false; let acc=r.acc;
  if(acc) r.finish(); else if(!r.stopped){ acc=fallback; if(S.voiceOn) speak(acc); }
  bodyEl.classList.remove('cursor'); bodyEl.innerHTML=mdLite(acc||fallback); msgEl.dataset.raw=acc||fallback; try{ localStorage.setItem('luke.lastGreeting',acc||fallback); }catch(e){}
  busy=false; app.classList.remove('thinking'); if(ttsBusy) setState('SPEAKING','on'); else ttsDone(); updateStop();
}

