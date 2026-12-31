// ---------- things Luke does himself ----------
// The model asks for an action by ending its reply with a line such as [[do: start_session | Stone Under Harbor]].
// The line is never shown or spoken; the page carries it out. So an order works however it is phrased or misheard.
const DO_RE=/\[\[\s*do\s*:\s*([a-z_]+)\s*(?:\|([^\]]*))?\]\]/gi;
function splitActions(raw){ const acts=[];
  const shown=raw.replace(DO_RE,(m,verb,args)=>{ acts.push({verb:verb.toLowerCase(), args:(args||'').split('|').map(x=>x.trim()).filter(Boolean)}); return ''; })
    .replace(/\[\[[^\]]*$/,'').replace(/\[$/,'').replace(/[ \t]+\n/g,'\n').trimEnd();
  return {shown, acts}; }
// An action is carried out only if what you said this turn plausibly asked for it. What a session or a file says can
// reach the model too, and must never be able to start something on its own.
// Opening a project is also asked for by asking him to tell or answer it, so those words pass too.
const DO_GATE={ start_session:/\b(start|open|launch|begin|spin|fire|create|bring|new|session|work on|pull up|load|tell|answer|reply|respond|send|message|pass)\b/i,
  resume_session:/\b(resume|continue|reopen|re-open|pick|back|session|carry on|open|bring|pull up|load|tell|answer|reply|respond|send|message|pass)\b/i,
  tell:/\S/, remember:/\b(remember|note|keep in mind|forget)\b/i, forget:/\b(forget|remove|delete|drop|scrap)\b/i, brief:/\S/,
  mode:/\b(fast|deep|claude|cloud|local|mode|model|quick|smart)\b/i, sleep:/\b(sleep|night|rest|stand|that'?s all|done|close|bye|goodbye|shut)\b/i,
  length:/\b(short|shorter|brief|briefer|concise|long|longer|detail|detailed|normal|wordy|length|less|more)\b/i,
  voice:/\b(voice|speak|speaking|talk|talking|aloud|out loud|mute|unmute|quiet|silent|screen|text)\b/i, clear:/\b(clear|wipe|empty|clean)\b/i,
  carry_on:/\b(carry on|go on|continue|keep going|finish|were saying)\b/i,
  interrupt:/\b(stop|interrupt|halt|abort|cancel|kill|hold off|pause)\b/i,
  guide:/\b(phones?|mobile|iphone|android|tailscale|calendars?|diary|e-?mails?|mail|inbox|gmail)\b/i };   // opens a setup flow only (52-phone-connect.js, 58-voice-guide.js)
// A short reply that says he is opening or sending something. If nothing of the kind was then done (no action line,
// or one your words did not ask for), he takes it back in one line: he never leaves a claim standing that is not true.
// Caught: a sentence that opens with "Opening / Sending …", and "I'll / I'm / I've / let me" followed by an open or
// send word and then a session, a window, "that / it" (for sending) or the name of a project he knows.
const SAYS_DOING=/^(?:(?:ok(?:ay)?|sure|right|on it|will do|got it|of course|certainly|yes|understood|alright)[\s,.!—-]+)*(re-?opening|opening|starting|resuming|launching|bringing|pulling|sending|passing|telling)\b/i;
const SAYS_WILL=/\b(?:i(?:’|')?ll|i(?:’|')?m|i am|i will|i(?:’|')?ve|i have|let me)\s+(?:just\s+|now\s+|go ahead and\s+)?(re-?open(?:ing|ed)?|open(?:ing|ed)?|start(?:ing|ed)?|resum(?:e|ing|ed)|launch(?:ing|ed)?|sen[dt](?:ing)?|pass(?:ing|ed)?|tell(?:ing)?|told|let(?:ting)?)\s+/i;
const SENT_WORD=/^(?:sen|pass|tel|tol|let)/i;
// Your own words ask for something to be passed on. Naming a project while asking about it is not that.
const TELL_WORDS=/\b(?:tell|ask|answer|reply|respond|send|resend|message|pass|relay|forward|again|retry|let\s+(?!me\b|us\b)(?:\S+\s+){1,4}know|(?:have|get|make)\s+(?:it|them|that|this|\w+(?:\s+\w+)?)\s+\w+|proceed|go\s+ahead|continue|carry\s+on|keep\s+going)\b/i;
const OPEN_WORDS=/\b(start|open|launch|begin|spin|fire|create|bring|new|session|work on|pull up|load|resume|continue|reopen|re-open|pick|back|carry on)\b/i;
function claimOf(shown){ const s=String(shown||'').trim(), n=s?s.split(/\s+/).length:0; if(!n || n>40) return null;
  const names=knownNames();
  for(const part of s.split(/(?<=[.!?…])\s+/)){
    const a=part.match(SAYS_DOING), b=a?null:part.match(SAYS_WILL); if(!a && !b) continue;
    const verb=(a||b)[1], after=part.slice(a?a[0].length:b.index+b[0].length).trim(), rest=after.replace(/^(?:up\s+)?(?:a\s+|an\s+|the\s+|that\s+|this\s+)?(?:new\s+|fresh\s+|linked\s+)?/i,'');
    if((a && n<=12) || /^(?:session|window|conversation|copy)\b/i.test(rest) || (SENT_WORD.test(verb) && /^(?:that|it|this|them|your|the message|word)\b/i.test(after)) || splitTargets(rest,names).length || splitTargets(after,names).length) return verb; }
  return null; }
// A request in several parts (1.3.1): up to six actions, each through its own gate; the questions are asked together
// and the outcome is one short list (53-multi-part.js). A batched set is one action.
const MAX_ACTS=6;
async function runActions(acts, said, spoke, shown, info){ ASK_ACTS++; try{ return await runActions0(acts, said, spoke, shown, info); } finally{ ASK_ACTS--; } }      // his open question is not timed out under them (25-ux8.js)
async function runActions0(acts, said, spoke, shown, info){
  // a reply built on a connection asks first, about one action and one setting only (46-connections.js): checked
  // before set lines are merged, so a read email can never put a list of changes behind one yes
  if(info && info.sources && (acts||[]).length){ await connActions(acts, said, shown, info); return; }
  const all=setsAsOne(acts||[]); acts=all.slice(0,MAX_ACTS);   // several set lines are one action (33-settings-voice.js)
  const claim=shown ? claimOf(shown) : null, other=shown ? claimKind(shown) : null, empty=!String(shown||'').trim();
  if(!acts.length && !claim && !other) return;
  for(let i=0;i<50 && (speaking||ttsBusy);i++) await new Promise(r=>setTimeout(r,200));   // let him finish the few words he said with it
  const telling=acts.some(a=>a.verb==='tell'&&a.args[0]&&a.args[1]); let did=false, blocked='', blockedNew=false; const done=new Set(), refused=[];
  const wantsNew=NEW_RE.test(said||'') && acts.some(a=>a.verb==='start_session'&&a.args[0]);      // "a fresh one in X, and have it …"
  const BR=S.brain!==false;
  if(BR && acts.some(a=>!['confirm','cancel'].includes(a.verb)) && openQ() && !acts.some(a=>['confirm','cancel'].includes(a.verb))){ const ps=pendingSend; dropOpen(); if(ps && !acts.some(a=>a.verb==='tell')) sendLetGo(ps); }   // a new instruction supersedes his question; a message left behind is said (one quiet line)
  const multi=acts.filter(a=>a.verb!=='confirm'&&a.verb!=='cancel').length>1, tellsTo=new Set(acts.filter(a=>a.verb==='tell'&&a.args[0]&&a.args[1]).map(a=>squash(a.args[0])));
  if(multi) partsBegin(said, info);                              // 53-multi-part.js: questions gathered, outcomes listed
  try{
  for(const a of acts){ const g=DO_GATE[a.verb], x=a.args, opens=a.verb==='start_session'||a.verb==='resume_session';
    if(opens && telling && (acts.length<=2 || tellsTo.has(squash(x[0]||'')))) continue;   // the tell opens what it needs, once, and takes the message with it
    if(BR && BRAIN_VERBS.has(a.verb)){ if(await brainVerb(a, said, info, spoke)) { did=true; done.add(a.verb); } continue; }
    if(BR ? !g : (!g || !g.test(said||''))){ if(opens&&x[0]){ blocked=x[0]; blockedNew=a.verb==='start_session'&&NEW_RE.test(said||''); } else if(g) refused.push(a); continue; }
    // The project is the model's word for it. Unless you named it yourself this turn, no window is opened without a
    // question (text a session wrote is in front of the model, and must never be able to open a project by itself).
    const namedIt=namesIt(said||'',x[0]||'');
    if(opens && x[0] && PARTS && (!S.takeCharge||!namedIt)){ did=true; partsAsk('open', x, {fresh:a.verb==='start_session'&&NEW_RE.test(said||''), askAfter:!OPEN_WORDS.test(said||'')}); }   // asked with the others
    else if(opens && x[0]){ did=true; await startCommand('', x[0], !(a.verb==='start_session'&&NEW_RE.test(said||'')), spoke, null, {confirm:!S.takeCharge||!namedIt, askAfter:!OPEN_WORDS.test(said||'')}); }   // not named by you: asked first (2026-12-21)
    else if(a.verb==='tell' && x[0] && x[1] && PARTS && !tellKnown(x[0])){ partLine(`I couldn’t find a project called ${x[0]} to pass that to.`, 'left'); }
    else if(a.verb==='tell' && x[0] && x[1] && PARTS && !tellGoesStraight(x, said, info)){ did=true; partsAsk('tell', x, {said:said||'', info, fresh:wantsNew}); }   // "Send it?" asked with the others
    else if(a.verb==='tell' && x[0] && x[1]){ did=true; if(!(await tellCommand('', x[0], x.slice(1).join(' | '), false, null, said||'', info, {confirm:!S.takeCharge, fresh:wantsNew}))) partLine(`I couldn’t find a project called ${x[0]} to pass that to.`, 'left'); }
    else if(a.verb==='interrupt' && x[0] && (!yoursToDo('interrupt', x, said) || (info&&info.barge))){ did=true; await whenQuiet(8000); askDo('interrupt', x, ''); }
    else if(a.verb==='interrupt' && x[0]){ did=true; const r=await termApi('/phonelink/interrupt',{project:x[0]}).catch(()=>null);
      partLine((r&&r.text)||'I’m sorry, I couldn’t stop it.', r&&r.text?'done':'left'); }
    else if(a.verb==='remember' && x[0] && !closeWords(said||'', x[0])){ done.add('remember'); await whenQuiet(8000); askDo('remember', x, ''); }   // mostly not your words: asked (2026-12-21)
    else if(a.verb==='remember' && x[0]){ done.add('remember'); const d=await postNote({text:x[0]}); if(d) showToast('Noted.','good'); else { await whenQuiet(8000); localReply('','I couldn’t save that note: my server didn’t answer.'); } }
    else if(a.verb==='forget' && x[0]){ done.add('forget'); const d=await postNote({forget_match:x[0]}); if(d&&d.removed) showToast('Forgotten: '+d.removed,'good'); else { await whenQuiet(8000); localReply('', d?'I had no note like that, so nothing was forgotten.':'I couldn’t reach my notes: my server didn’t answer.'); } }
    else if(a.verb==='brief') briefing(false);
    else if(a.verb==='mode' && x[0] && /^(fast|deep|claude)$/i.test(x[0])){ done.add('mode'); setMode(x[0].toLowerCase()); }
    else if(a.verb==='sleep'){ done.add('sleep'); goToSleep('', spoke); }
    else if(a.verb==='length' && /^(brief|normal|detailed)$/i.test(x[0]||'')){ done.add('length'); S.length=x[0].toLowerCase(); saveSettings(); applySettingsUI(); showToast('Reply length: '+S.length+'.','good'); }
    else if(a.verb==='voice' && /^(on|off)$/i.test(x[0]||'')){ done.add('voice'); const on=/^on$/i.test(x[0]); if(on!==!!S.voiceOn){ await whenQuiet(8000); voiceTo(on,''); } }
    else if(a.verb==='clear'){ done.add('clear'); await whenQuiet(8000); askDo('clear', [], ''); }
    else if(a.verb==='carry_on'){ done.add('carry_on'); if(cutOff) carryOn(); }
    else if(a.verb==='guide' && x[0]){ done.add('guide'); try{ if(await guideOpen(x[0], said||'')) did=true; }catch(e){ console.warn('LUKE guide:',e); } }   // "connect my phone", "add my calendar" (1.3.1)
    else if(a.verb==='wrapup'){ done.add('wrapup'); await whenQuiet(8000); wrapUp('', /^sleep$/i.test(x[0]||'') && WRAP_SLEEP_RE.test(said||'')); } }   // 52-wrapup.js: sleep only if you said so
  } finally{ if(multi) await partsEnd(all.length-acts.length); }
  // A reply that said it opened or sent something, or an open your words did not ask for: never left standing.
  if(!did && !pendingSend && !pendingStart && !pendingPick && !(opening&&!opening.done) && (claim || (blocked && empty))){
    await whenQuiet(8000);
    if(blocked && !(claim && SENT_WORD.test(claim))){ await startCommand('', blocked, !blockedNew, false, null, {confirm:!S.takeCharge}); return; }
    localReply('', SENT_WORD.test(claim) ? 'I spoke too soon: nothing was sent.' : 'I spoke too soon: nothing has been opened.'); return; }
  // Any other action your words did not quite ask for is put to you as a question, if he spoke of it or said nothing at all.
  const r=refused.find(a=>!done.has(a.verb) && DO_ASK[a.verb] && ((other&&other.kind===a.verb) || empty));
  if(r){ await whenQuiet(8000); askDo(r.verb, r.args, ''); return; }
  if(other && !done.has(other.kind)){ await whenQuiet(8000); localReply('', other.undo); } }
const BRAIN_VERBS=new Set(['answer','go','end','away','alias','confirm','cancel','rule','when','unwhen','set','task','remind','job']);
// An action that presses keys in a session, closes or stops one, writes a permission rule or arms a chained instruction
// is the model's choice; it is carried out without a question only when your own words this turn name the project
// (namesIt) and, for a chained tell, the message is mostly yours (closeWords), as for a tell (2026-12-19). Text the
// model read (a session's report, a file) can never arm one by itself. luke_brain.ask_first is the same rule server-side.
function yoursToDo(verb, x, said){ x=x||[]; said=said||'';
  if(verb==='task') return taskYours(x, said);                                   // 48-tasks.js (luke_brain._task_ask)
  if(verb==='remind') return ownWords(said, x.slice(1).join(' | ')) && closeWords(said, x[0]||'');
  if(verb==='job') return jobYours(x, said);                                      // 51-workbench.js (luke_brain._job_ask)
  if(verb==='answer') return namesIt(said, x[0]||'') && !againstIt(x, said);
  if(verb==='end'||verb==='rule'||verb==='interrupt') return namesIt(said, x[0]||'');
  if(verb==='when'){ if(!namesIt(said, x[0]||'')) return false; const then=String(x[2]||'').toLowerCase();
    if(/^(?:tell|send|pass|ask|message)$/.test(then)) return namesIt(said, x[3]||'') && closeWords(said, x.slice(4).join(' | '));
    if(/^(?:interrupt|stop|halt|esc)$/.test(then)) return namesIt(said, x[3]||'');
    // a scheduled session (1.3 item 15) is armed only when you named where it runs and the instruction is yours
    if(/^(?:session|run|start|start session|new session)$/.test(then)) return namesIt(said, x[3]||'') && closeWords(said, x.slice(4).join(' | '));
    if(/^(?:notify|say|tell me|remind|let me know|me)$/.test(then)) return true;
    return false; }
  if(verb==='away') return /^(?:on|yes|true|1)$/i.test(String(x[0]||'')) || AWAY_OFF_OWN.test(said);       // turning it on only tightens safety
  if(verb==='unwhen') return dropYours(x, said);
  return true; }
// Would this answer to a prompt allow something your words refuse ("don't allow heron yard", and the model wrote yes)?
// The phone's _against (luke_phone_chat) is the same. A number whose choice cannot be looked up counts as allowing.
function againstIt(x, said){ if(!/\b(?:no|nope|nah|not|don['’]?t|never|can['’]?t|cannot|deny|refuse|reject|decline)\b/i.test(said)) return false;
  let c=String(x[1]||'').trim(); if(/^\d{1,2}$/.test(c)){ const L=(TERM.rows||[]).filter(r=>r.alive&&r.prompt&&(squash(r.name)===squash(x[0])||looseName(String(x[0]||''),r.name))), o=L.length===1&&(L[0].prompt.options||[]).find(o=>o.n===+c); c=o?String(o.label||o.text||''):'yes'; }
  return /^\s*(?:yes|y|allow|approve|ok(?:ay)?|accept|go ahead|proceed|trust)\b|\balways\b|don['’]?t ask (?:me )?again|never ask/i.test(c); }
// Away mode off lets risky commands through again, and "drop everything" ends what he is waiting to do: a session's
// report must not be able to ask for either (B12). His own words that turn must: that away mode ends or he is back; the
// project, or that what waits be dropped (all of it only when he means all, or one thing waits). The three lists are
// luke_brain's, word for word (it trusts what this page marks as his): change them together.
const AWAY_OFF_OWN=/\b(?:off|out of|stop|end|exit|quit|disable|cancel|drop|undo|not|no longer|isn['’]?t|finished with|done with)\s+(?:(?:the|my|being|of|from)\s+){0,2}away\b|\baway(?:\s+mode)?\s+(?:is\s+|to\s+|can\s+(?:be|go)\s+|should\s+(?:be|go)\s+)?(?:off|over|done)\b|\baway mode\b[^.?!]{0,30}\b(?:off|any ?more|disabled|cancelled|stopped)\b|\b(?:i|we)(?:['’]?m|['’]?re| am| are)\s+(?:(?:now|just|already|finally)\s+)?(?:back|home|at my desk)\b|\b(?:i|we)(?:['’]?ve)?\s+(?:(?:just|now)\s+)?(?:got|come|came|returned|arrived)\s*(?:back|home)\b|^\W*(?:(?:hi|hey|hello|ok(?:ay)?|right|well|luke)\W+)*back\s*(?:$|[.,!]|(?:at|in|home|now|again|from)\b)/i;
const UNWHEN_OWN=/(?<!don.t )(?<!dont )(?<!not )\b(?:drop|cancel|scrap|scratch|forget|undo|never ?mind|call (?:it |that |them |this )?off|skip|no longer)\b|\b(?:don['’]?t|do not)\s+(?:\w+\s+)?(?:tell|send|do|bother|start|run|pass|message|remind|notify|ask|interrupt|let|wait)\b|\bstop\s+(?:that|it|them|those|this|waiting|the|all|every\w*)\b|\b(?:remove|delete|clear)\b[^.?!]{0,30}\b(?:instructions?|schedules?|runs?|waiting|that|them|those|all|it|everything)\b/i;
const UNWHEN_ALL=/\b(?:all|every\w*|any(?:thing)?|them|those|both|the lot|whatever)\b/i;
function dropYours(x, said){ const what=String(x[0]||'all').trim(), drop=UNWHEN_OWN.test(said);
  if(!/^(?:all|everything)$/i.test(what)) return drop || namesIt(said, what);
  const w=window.__trigWaiting; return drop && ((Array.isArray(w)&&w.length<2) || UNWHEN_ALL.test(said)); }
// The brain's own verbs. Over his voice (said while he talked, without his name) answer / end / away ask once, as a tell does.
async function brainVerb(a, said, info, spoke){ const x=a.args||[], barge=!!(info&&info.barge);
  if(a.verb==='confirm'||a.verb==='cancel'){
    if(!openQ()) return false;
    if(info && info.asked!==undefined && info.asked!==((askOpen()||{}).o||null)) return false;      // a yes to the question you were answering, never to one that came after it
    if(barge && a.verb==='confirm'){ await whenQuiet(8000); localReply('','I was still talking. Say yes again and I’ll do it.'); return true; }
    synthTurn=true; try{ await localCommand(a.verb==='confirm'?'yes':'no'); } finally{ synthTurn=false; } return true; }
  if(a.verb==='go'){ if(!x[0]) return false; if(!(await termGo(x[0], ''))){ await whenQuiet(8000); localReply('',`I couldn’t find ${x[0]} to show it.`); } return true; }
  if(a.verb==='alias'){ if(x.length<2) return false; const r=await brainAct('alias', x); if(r.ok) showToast(`Got it: “${x[0]}” means ${x[1]}.`,'good'); return !!r.ok; }
  if(a.verb==='set'){ return await settingVerb(x, barge, said); }               // 33-settings-voice.js (said: his own words name them)
  const mine=yoursToDo(a.verb, x, said), sig=a.verb==='answer'?await promptFor(x[0]||''):'';      // his own words named it (2026-12-19); sig: the prompt that answer is about
  if(sig===null){ await whenQuiet(8000); partLine(`${andList([...new Set(ctxPrompts.map(p=>p.project||p.name))])} are asking. Which one?`, 'left'); return true; }      // two are up, and the name fits neither
  if(a.verb==='when' && WHEN_RUN_RE.test(String(x[2]||'').toLowerCase()) && x[1] && !WHEN_TIME_RE.test(x[1])){ await whenQuiet(8000);      // nothing to say yes to: it cannot be done
    partLine(`I can start a session at a time, like “every night at 2”, but not when another one ${x[1]}.`, 'left'); return true; }
  if((barge || !S.takeCharge || !mine) && DO_ASK[a.verb]){ await whenQuiet(8000); askDo(a.verb, x, '', '', sig); return true; }   // ask first
  const r=await brainAct(a.verb, x, {said:said||'', confirmed:mine, ...(sig?{sig}:{})}); await whenQuiet(8000);
  if(r.ask && DO_ASK[a.verb]){ askDo(a.verb, x, '', '', sig); return true; }              // the server's own check asked back
  if(a.verb==='task'||a.verb==='remind'){ tasksAfter(r); return !!r.ok; }       // a quiet line with Undo (48-tasks.js)
  if(a.verb==='job') try{ wbLoad(); }catch(e){}                                  // 51-workbench.js
  if(r.text) partLine(r.text, r.ok?'done':'left');                              // one line, or one part of the list (53-multi-part.js)
  if(a.verb==='answer'||a.verb==='end'){ try{ $('termCards')._k=''; termRefresh(); }catch(e){} }
  return !!r.ok; }
// How long his answers are. It rides with every question, right beside it, because that is where a model heeds it most.
function lengthNote(){ return S.length==='detailed' ? '[Length: answer as fully as the question deserves.]'
  : S.length==='normal' ? '[Length: this is spoken aloud. Up to four sentences, about 80 words, unless they ask for more or want something written out.]'
  : '[Length: this is spoken aloud. One or two short sentences, 40 words at most. Go past that only if they ask for detail, a list, or something written out. Do not say their name in this reply.]'; }

// Streams one reply into a bubble and speaks each sentence as soon as it is complete.
// opt.silent (1.3, the brief): nothing is drawn or spoken while it streams; the caller checks the words first.
// opt.purpose (1.3): 'brief' names the request in what left this PC (the server's record, luke_egress).
async function streamReply(bodyEl, messages, maxTokens, think, opt){
  const out={acc:'', stopped:false, failed:'', timings:null, nTok:0, t0:performance.now(), tFirst:0, actions:[]}; let raw='';
  const silent=!!(opt&&opt.silent), spk=silent?{feed(){}}:makeSpeaker(); if(!silent) echoText=''; currentAbort=new AbortController();
  try{
    const res=await fetch(CFG.apiBase+'/chat/completions',{method:'POST',headers:{'Content-Type':'application/json',...(opt&&opt.purpose?{'X-Luke-Purpose':String(opt.purpose)}:{})},signal:currentAbort.signal,
      body:JSON.stringify({model:CFG.model,messages,stream:true,temperature:S.temp,top_p:CFG.params.top_p,max_tokens:maxTokens,chat_template_kwargs:{enable_thinking:!!think},timings_per_token:true,claude:{model:S.claudeModel,effort:S.claudeEffort,share:!!S.shareProfile}})});
    if(!res.ok) throw new Error((res.headers.get('Content-Type')||'').startsWith('text/plain') ? (await res.text()).slice(0,260) : 'model server returned '+res.status);
    const reader=res.body.getReader(), dec=new TextDecoder(); let buf='';
    while(true){ const {value,done}=await reader.read(); if(done)break; buf+=dec.decode(value,{stream:true}); const lines=buf.split('\n'); buf=lines.pop();
      for(const line of lines){ const t=line.trim(); if(!t.startsWith('data:'))continue; const pl=t.slice(5).trim(); if(pl==='[DONE]')continue;
        try{ const j=JSON.parse(pl); if(j.luke&&Array.isArray(j.luke.sources)){ out.sources=j.luke.sources.map(String).filter(Boolean).slice(0,12); out.how=j.luke.how||''; } if(j.timings) out.timings=j.timings; if(j.claude) out.claude=j.claude; if(j.error) out.failed=j.error.message||'the reply ended early';
          const d=j.choices?.[0]?.delta?.content;
          if(d){ if(!out.tFirst) out.tFirst=performance.now(); out.nTok++; raw+=d; out.acc=splitActions(raw).shown;
            if(!silent){ echoText=out.acc; const stick=atBottom(); bodyEl.innerHTML=mdLite(out.acc); if(stick)$('log').scrollTop=1e9;
              spk.feed(out.acc,false); } } }catch(_){} } }
  }catch(e){ if(e.name==='AbortError') out.stopped=true; else out.failed=e.message||'connection lost'; }
  out.actions=splitActions(raw).acts;
  out.finish=()=>{ if(!out.stopped) spk.feed(out.acc,true); };   // speak whatever follows the last full sentence
  return out;
}

async function send(text, extra, viaVoice, opts){
  const ta=$('in'); text=(text!==undefined?text:ta.value).trim(); if(!text||!CFG||standby||asleepPage) return;
  const tStart=performance.now(), heardC=(viaVoice&&heardClock&&tStart-heardClock.stt1<30000)?heardClock:null; heardClock=null;
  voiceTurn=viaVoice?{text, raw:(heardInfo(text)||{}).raw||''}:null;   // lets the line be corrected if he misheard it
  { const L=viaVoice?heardInfo(text):null;                      // joined halves, or anything he cannot match to what was heard, count as mended
    turnInfo={voice:!!viaVoice, fixed:!!viaVoice&&(!L||!!((L.fixed&&L.fixed.length)||L.raw||L.repaired)), barge:!!(viaVoice&&overHim), named:!viaVoice||heardNamed||keyTurn, t:Date.now()}; }
  const myInfo=turnInfo;
  if(!(opts&&opts.auto) && extra===undefined && !compose) noteFocus(text);      // ux8: one project named in your words is the one in focus
  const mm=!!(CFG.modes&&CFG.modes.length) && text.match(MODE_RE);                     // "Luke, deep mode" — a command for the HUD, not a question for the model
  if(mm){ ta.value=''; autoGrow(); $('heard').textContent=''; setMode(modeFor(mm[1])); return; }
  askStamp();
  if(extra===undefined && !opts && await localCommand(text)){ brainLog({said:text, heard:(voiceTurn&&voiceTurn.raw)||'', local:'command', voice:!!viaVoice, barge:!!(turnInfo&&turnInfo.barge)}); return; }
  if(pendingAnswer) dropAnswer(true);                             // any other request ends the wait for an answer   // remember / forget / brief me / answering a permission question
  if(!modelUp){ showToast(modeState&&modeState.status==='loading'?'Still loading the model — one moment.':'Claude isn’t ready — one moment, or check that Claude Code is signed in on this PC.','crit'); return; }
  const askWas=(askOpen()||{}).o||null; if(myInfo) myInfo.asked=askWas;      // his question this turn may answer
  if(busy){ if(greeting) stop(); else return; }                 // talking over his greeting is fine; it just stops
  closeAlerts(); ta.value=''; autoGrow(); if(viaVoice) showHeard(text); else $('heard').textContent=''; hideChips();
  ttsReset(); followUntil=0; armed=false; cutOff=''; dropCarryOn();   // a new prompt cuts off whatever he was still saying
  const clock=turnClock={start:tStart, heard:heardC, gen:ttsGen};
  const my=++runId; busy=true; app.classList.add('thinking'); setState('THINKING','on'); updateStop();
  const userEl=addMsg('user',text).parentElement; history.push({role:'user',content:text,t:Date.now(), ...(viaVoice?{v:1, ...(voiceTurn&&voiceTurn.raw?{h:voiceTurn.raw}:{})}:{})}); saveHistory(); const uMsg=history[history.length-1];
  const bodyEl=addMsg('assistant',''), msgEl=bodyEl.parentElement; bodyEl.classList.add('cursor');
  bodyEl.innerHTML='<span style="opacity:.5">'+esc(pick(ACKS[intentOf(text)]||ACKS.default))+'</span>';   // replaced by the first real words
  lastTurn={text, t:Date.now(), voice:!!viaVoice, userEl, botEl:msgEl};
  let readName='', lookName='';
  const ctxP=brainContext(text);      // 1.3.1: asked for now, while the session text and folder checks below are fetched (it was after them)
  if(extra===undefined){ const lookFor=(opts&&opts.lookupText)||text, g=await gatherContext(lookFor, opts);   // session transcript, folder check, file text
    if(my!==runId) return;
    if(g.ask){   // a real folder he has not been allowed into: he asks, and nothing is read until you say yes
      const line=`I can see ${g.ask}, but I haven’t been given permission to read what’s inside it. Shall I? It would be read-only.`;
      pendingAccess={path:g.ask, text:lookFor, voice:!!viaVoice, look:g.look, auto:!!(opts&&opts.auto)};
      bodyEl.classList.remove('cursor'); bodyEl.innerHTML=mdLite(line); msgEl.dataset.raw=line; askRow(bodyEl);
      history.push({role:'assistant',content:line,t:Date.now()}); saveHistory();
      busy=false; app.classList.remove('thinking'); replied=true; if(S.voiceOn) speak(line); else ttsDone(); updateStop(); return; }
    extra=g.extra; lookName=g.lookName||'';
    if(lookName && !g.file) setState('LOOKING AT '+lookName.toUpperCase(),'on');
    if(g.file){ uMsg.file=g.file; uMsg.fileName=g.fileName; readName=g.fileName; saveHistory(); setState('READING '+g.fileName.toUpperCase(),'on'); } }
  if(my!==runId) return;                                        // you carried on talking while that was being looked up
  // The persona comes first and never changes, and the window of earlier messages only moves in steps of
  // ten, so the model server can reuse its cached work for everything already said. What changes every
  // turn (machine state, sessions, checks) rides along with the newest message only.
  let from=history.length>CTX_MSGS ? Math.ceil((history.length-CTX_MSGS)/10)*10 : 0;
  while(history[from] && history[from].role!=='user') from++;
  // File text stays attached to the message it was read for (so it is not re-read every turn), for the two most recent files.
  const keep=[]; for(let i=history.length-1;i>=from&&keep.length<2;i--) if(history[i].file) keep.push(history[i]);
  const withFile=m=>m.file?(keep.includes(m)?m.file:`[The file ${m.fileName||''} was shown to you here earlier; its text is no longer in view.]`)+'\n\n[The user says:]\n'+m.content:m.content;
  const messages=[{role:'system',content:persona()}, ...history.slice(from).map(m=>({role:m.role,content:withFile(m)}))];
  const ctxBlock=[await ctxP, extra, lengthNote()].filter(Boolean).join('\n\n');
  if(my!==runId) return;
  if(ctxBlock) messages[messages.length-1]={role:'user',content:(uMsg.file?uMsg.file+'\n\n':'')+ctxBlock+'\n\n[The user says:]\n'+text};
  // Reply length is ALWAYS the Max tokens setting — nothing else changes it.
  const r=await streamReply(bodyEl, messages, replyCeiling(), S.think);   // Claude: by model (36-onboarding.js)
  if(my!==runId){ if(r.acc) askSettle(askWas); return; }      // cut off part-way: his older question is not what your next yes is about
  currentAbort=null; r.finish();
  if(r.failed && r.acc) notify('A reply was cut off: '+r.failed,'warn','reply');      // with no words at all, why is the message itself
  const acc=r.acc, acts=r.stopped?[]:yesAgain(r.actions||[], text, askWas), src=(r.sources&&r.sources.length)?r.sources:null;   // src: it drew on your connections
  const actInfo=src?Object.assign({}, myInfo||{}, {sources:src}):myInfo; bodyEl.classList.remove('cursor'); bodyEl.innerHTML=acc||r.failed?mdLite(acc||r.failed):'<span style="opacity:.4">(stopped)</span>'; msgEl.dataset.raw=acc;
  if(!acc && acts.length) msgEl.remove();                       // he simply did it: no empty line
  if(acc){ if(!r.stopped&&!r.failed) resolveAlert('reply'); history.push({role:'assistant',content:acc,t:Date.now(), ...((readName||lookName||src)?{fx:1}:{}), ...(src?{src}:{})}); saveHistory();
    const tm=r.timings, tps=lastTps=Math.round((tm&&tm.predicted_per_second)||(r.nTok/Math.max(0.1,(performance.now()-(r.tFirst||r.t0))/1000)));
    const used=tm&&tm.prompt_n!=null?((tm.cache_n||0)+tm.prompt_n+(tm.predicted_n||r.nTok)):null;   // cached + new + reply
    const meta=document.createElement('div'); meta.className='meta';
    meta.textContent=(readName?'read '+readName+' · ':'')+(lookName?'looked in '+lookName+' · ':'')+(modeState&&modeState.label?stateWord(modeState.label):'')+(r.claude?' · '+claudeName(r.claude.model):'')+` · ${(((r.tFirst||r.t0)-r.t0)/1000).toFixed(1)}s`+(r.stopped?' · stopped':'');
    msgEl.appendChild(meta); if(src) msgEl.appendChild(srcLine(src)); tick(); if(atBottom()) $('log').scrollTop=1e9; }
  busy=false; app.classList.remove('thinking'); replied=!!acc && !r.stopped;
  if(ttsBusy) setState('SPEAKING','on'); else ttsDone();
  updateStop();
  clock.sent=r.t0; clock.first=r.tFirst||undefined;
  if(!(opts&&opts.auto)) brainLogTimed({said:text, heard:(voiceTurn&&voiceTurn.raw)||'', reply:acc, fx:!!(readName||lookName||src), actions:acts, voice:!!viaVoice, barge:!!(myInfo&&myInfo.barge), ms:Math.round(((r.tFirst||r.t0)-r.t0)), claude:r.claude||null},
                                       clock, !!acc && !!S.voiceOn && !r.stopped && !r.failed);
  const over=()=>{ if(acc && !r.failed && !acts.some(a=>a.verb==='confirm')) askSettle(askWas); };      // you talked past his question; a yes he could not take yet leaves it standing
  if(!(opts&&opts.auto)) runActions(acts, text, !!acc, r.stopped||r.failed?'':acc, actInfo).finally(over); else over();      // only on a turn you worded yourself
}

