// ---------- brain (2026-12-16) ----------
// His own question that is still waiting: shown to Claude as YOUR OPEN QUESTION (the words he last said, which held it).
function openQ(){ if(!(pendingSend||pendingStart||pendingAccess||pendingPick||pendingDo||pendingAskOff||(TERM&&(TERM.perm||TERM.copy)))) return '';
  const a=[...history].reverse().find(m=>m.role==='assistant'); return a?String(a.content).slice(0,400):'(a yes-or-no question)'; }
function plainAnswer(t){ t=String(t||'').trim();
  return CANCEL_RE.test(t) || sendYes(t, pendingSend) || says(YES_RE,t) || says(START_YES,t) || (!!pendingPick && pickIndex(t,pendingPick.cands)>=0); }
function dropOpen(){ pendingSend=null; pendingStart=null; pendingAccess=null; pendingPick=null; pendingDo=null; pendingAskOff=null; if(TERM){ TERM.perm=null; TERM.copy=null; } closeRows(); }
let synthTurn=false;
async function brainContext(text){
  const q=openQ(), ql=q?`YOUR OPEN QUESTION, still waiting for their answer: “${q}” If this turn answers it, write [[do: confirm]] or [[do: cancel]].\n`:'';
  if(S.brain===false) return liveContext()+ql;
  try{ const d=await Promise.race([termApi('/brain/context?said='+encodeURIComponent(String(text||'').slice(0,300))), new Promise((_,j)=>setTimeout(()=>j(new Error('slow')),5000))]);
    if(d&&d.text) return d.text+liveContext(true)+ql; }catch(e){ console.warn('LUKE brain context:', e&&e.message); }
  return liveContext()+ql; }
function brainLog(o){ try{ termApi('/brain/turn', o).catch(()=>{}); }catch(e){} }
// Turn timing (2026-12-17): from the moment you stop talking to his first sound, in parts, logged with the turn.
// speechEndAt is set where an utterance ends (the quiet the cutter waited for is subtracted; the talk key: letting go),
// heardClock by whisper(), turnClock by send(); pumpTTS marks the first sound of the turn's own speech (same ttsGen).
let speechEndAt=0, heardClock=null, turnClock=null;
function turnTiming(c){
  const ms=(a,b)=>(a!=null&&b!=null&&b>=a)?Math.round(b-a):undefined, h=c.heard||{};
  const from=h.end!=null?h.end:c.start, last=c.sound!=null?c.sound:c.first;
  return {listen:ms(h.end,h.stt0), stt:ms(h.stt0,h.stt1), prep:ms(h.stt1!=null?h.stt1:c.start,c.sent), model:ms(c.sent,c.first),
          voice:ms(c.first,c.sound), total:ms(from,last), spoken:c.sound!=null};
}
// Logged once his first sound is out (or after 20 s, or at once when nothing will be spoken).
function brainLogTimed(o, c, willSpeak){
  const go=()=>brainLog(Object.assign(o,{timing:turnTiming(c)}));
  if(!willSpeak || c.sound!=null) return go();
  const t=performance.now(); (function wait(){ if(c.sound!=null || performance.now()-t>20000 || turnClock!==c) go(); else setTimeout(wait,100); })(); }
// extra: {yes:true} after his yes or a click of his; {said, confirmed} for an action the model chose (the server asks
// back with {ask:true, text} when his words did not name the project: luke_brain.ask_first, 2026-12-19)
async function brainAct(verb, args, extra){ const r=await termApi('/brain/act',Object.assign({verb, args}, extra||{yes:true})).catch(()=>null); return r||{ok:false, text:'I’m sorry, my server didn’t answer.'}; }
// "go to X": its tab in front, opened first if it is not open (the old TERM_GO_RE branch, now an action).
async function termGo(name, text){ const n=namedProject(name); if(!n||n.many) return false;
  const have=TERM.rows.find(r=>r.alive&&(n.folder?sameFolder(r.folder,n.folder):squash(r.name)===squash(n.name)));
  if(have){ termFold(false); if(TERM.active===have.id) termSince(have.id,{voice:true, text}); else termActivate(have.id,{focus:true, voice:true, text}); return true; }
  const folder=n.folder||folderOfName(n.name); if(!folder) return false;
  const row=((board&&board.projects)||[]).find(p=>sameFolder(p.folder,folder));
  await termOpen({name:n.name, folder, sid:row&&row.sid||''},{focus:true, voice:true, text}); if(TERM.copy) TERM.copy.voice=true; return true; }
async function brainMemory(){ const el=$('brainMem'); if(!el) return; let d=null, rl=null; try{ d=await termApi('/brain/memory'); rl=await termApi('/brain/rules'); }catch(e){}
  if(!d){ el.innerHTML='<div class="listempty">Not available right now.</div>'; return; }
  const spokenRule=r=>String(r||'').replace(/^\w+\((.*?)(?: \*)?\)$/,'$1');
  const rows=[...(d.aliases||[]).map(a=>`<div class="listrow"><span>“${esc(a.words)}” means ${esc(a.project)}</span><b data-k="alias" data-v="${esc(a.words)}" title="Forget this">✕</b></div>`),
    ...((rl&&rl.added)||[]).map(a=>`<div class="listrow"><span>${esc(a.name)} always allows “${esc(spokenRule(a.rule))}”</span><b data-k="rule" data-p="${esc(a.name)}" data-v="${esc(a.rule)}" title="Ask again">✕</b></div>`)];
  el.innerHTML=rows.length?rows.join(''):'<div class="listempty">Nothing yet. He learns your names for projects here; memories are listed above.</div>';
  const fr=d.friction, n2=fr?Object.values(fr.by_kind||{}).reduce((a,b)=>a+b,0):0;
  if(fr&&fr.turns) el.insertAdjacentHTML('beforeend', `<div class="listempty">This week: ${fr.turns} turns, ${n2} of them needed a second try.</div>`);
  el.querySelectorAll('b[data-k]').forEach(b=>b.onclick=async()=>{ if(b.dataset.k==='alias') await termApi('/brain/forget',{kind:'alias', key:b.dataset.v}).catch(()=>null);
    else if(b.dataset.k==='rule'){ const x=await brainAct('rule',[b.dataset.p,'remove',b.dataset.v]); showToast(x.text||'Done.', x.ok?'good':'warn'); }
    else await postNote({forget_match:b.dataset.v}); brainMemory(); }); }
const mayGoStraight=inf=>S.askSend===false && cleanTurn(inf||turnInfo);
const rowFor=folder=>((board&&board.projects)||[]).find(p=>p.folder&&sameFolder(p.folder,folder))||null;
const knownNames=()=>[...new Set([...channels.map(c=>c.name), ...((window.__sessions&&window.__sessions.sessions)||[]).map(x=>baseName(x.project)), ...projects.map(p=>p.name), ...((board&&board.projects)||[]).map(p=>p.name)])].filter(Boolean);
// Is every word of the message one you said this turn? (A message the model worded for you goes without "Send it?"
// only then: what arrives must be your words, not its summary of something it was shown.)
// The user's own way of writing a project's name: every word of the name of three letters or more, in order, run
// together or not ("YarrowRackPanel" for Yarrow Panel; one word alone only when it has five letters or more), or the name
// run together within a letter or two of something said. The server's _loose() in luke_phone.py.
function looseName(said, name){ const words=(String(name||'').toLowerCase().match(/[a-z0-9]+/g)||[]).filter(w=>w.length>=3&&!['the','and','project','projects','session'].includes(w));
  const s=squash(said); if(!words.length||!s) return false;
  let i=0, hit=true; for(const w of words){ const j=s.indexOf(w,i); if(j<0){ hit=false; break; } i=j+w.length; }
  if(hit && (words.length>1 || words[0].length>=5)) return true;
  const whole=words.join(''); if(whole.length<7) return false;
  const edits=(a,b)=>{ let p=[...Array(b.length+1).keys()];                 // edit distance (a letter added, dropped or changed)
    for(let x=1;x<=a.length;x++){ const q=[x]; for(let y=1;y<=b.length;y++) q[y]=Math.min(p[y]+1,q[y-1]+1,p[y-1]+(a[x-1]===b[y-1]?0:1)); p=q; }
    return p[b.length]; };
  const alts=[whole]; if(/^\s*the\s/i.test(String(name||''))) alts.push('the'+whole);
  for(const wh of alts){ const lim=wh.length>=10?2:1;
    for(let len=wh.length-lim;len<=wh.length+lim;len++) for(let k=0;k+len<=s.length;k++) if(edits(s.slice(k,k+len),wh)<=lim) return true; }
  return false; }
const IT_RE=/\b(?:it|that|this|them|there|him|her|his|that session|this session|that project)\b/i;
function namesIt(said, name){ if(!name) return false; if(mentions(said||'',name) || looseName(said,name)) return true;
  const f=liveFocus(); return !!(f && squash(f.name)===squash(name) && IT_RE.test(said||'')); }
// Is the message the model worded mostly yours? Half of its words of four letters or more are among the words you
// said (or it is five words or fewer). Text it was shown is not in your words, so it does not go without a question.
function closeWords(said, msg){ const W=s=>(String(s||'').toLowerCase().match(/[a-z0-9’']+/g)||[]).map(squash).filter(Boolean);
  const all=W(msg); if(!all.length) return false; if(all.length<=5) return true;
  const have=new Set(W(said)), want=all.filter(w=>w.length>=4); if(!want.length) return true;
  return want.filter(w=>have.has(w)||[...have].some(h=>h.length>=4&&(h.startsWith(w.slice(0,5))||w.startsWith(h.slice(0,5))))).length*2>=want.length; }
// Stricter (1.3), for a list item or a reminder: no short-text shortcut; numbers must be his (luke_brain.own_words).
function ownWords(said, text){ const W=s=>(String(s||'').toLowerCase().match(/[a-z0-9’']+/g)||[]).map(squash).filter(Boolean);
  const all=W(text); if(!all.length) return false; const have=new Set(W(said));
  if(all.some(w=>/^\d+$/.test(w) && !have.has(w))) return false;
  const want=all.filter(w=>w.length>=4 && !/^\d+$/.test(w)); if(!want.length) return all.every(w=>have.has(w));
  const hit=want.filter(w=>have.has(w)||[...have].some(h=>h.length>=4&&(h.startsWith(w.slice(0,5))||w.startsWith(h.slice(0,5))))).length;
  return hit>0 && hit*2>=want.length; }
function saidWords(said, msg){ const W=s=>(String(s||'').toLowerCase().match(/[a-z0-9’']+/g)||[]).map(squash).filter(Boolean);
  const have=new Set(W(said)), want=W(msg); return want.length>0 && want.every(w=>have.has(w)); }
function showUser(text){ if(!text||synthTurn) return; addMsg('user',text); history.push({role:'user',content:text,t:Date.now()}); saveHistory(); }
// WHAT HE HAS OPENED AND SENT in the last hour, as plain facts for the model (liveContext), so that "did it get
// that?" and "does it have the context from before?" are answered from what happened and not guessed.
let sessLog=[];
function logFact(line){ sessLog.push({t:Date.now(), line}); sessLog=sessLog.filter(e=>Date.now()-e.t<3600000).slice(-12); }
function factsText(){ const L=sessLog.filter(e=>Date.now()-e.t<3600000); if(!L.length) return '';
  return 'WHAT YOU OPENED AND SENT in the last hour, oldest first. These are facts about what you did; state them plainly when asked whether a session got a message or has its earlier context.\n'
    +L.map(e=>`- ${new Date(e.t).toLocaleTimeString([], {hour:'numeric', minute:'2-digit'})}: ${e.line}`).join('\n')+'\n'; }
const OPENED_AS={resume:'you reopened its own earlier conversation by its id, so it has that conversation’s whole history', fork:'you opened a linked copy of its conversation; the copy has the whole history up to that moment, and the old window is still open separately and did not get what you send', new:'you opened a new, empty conversation there; it knows nothing of earlier ones'};
// He waits for a gap before he speaks up about something that has just happened, so he never cuts himself or you off.
async function whenQuiet(ms){ const t0=Date.now(); while((busy||speaking||ttsBusy||hearingYou()) && Date.now()-t0<(ms||20000)) await nap(300); }
// Does `rest` begin with the name of a session? Every name that fits, longest first, each {name, text} with the
// words that follow it. More than one means the words can be read two ways ("The Anchored" + "Web to deploy", or
// "The Anchored Web" + "deploy"): he then asks which, and never chooses.
function splitTargets(rest, names){ const words=rest.trim().split(/\s+/), out=[], seen=new Set();
  for(const name of names.slice().sort((a,b)=>b.length-a.length)){ const want=squash(name); if(want.length<3||seen.has(want)) continue;
    for(let k=1;k<=Math.min(words.length,6);k++){ const got=squash(words.slice(0,k).join(''));
      if(got===want){ seen.add(want); out.push({name, text:words.slice(k).join(' ').replace(/^[\s:,;—–-]+/,'').replace(/^(?:to|that)\s+/i,'').trim()}); break; }
      if(!want.startsWith(got)) break; } }
  return out; }
function splitTarget(rest, names){ return splitTargets(rest,names)[0]||null; }
function sendRow(bodyEl){ const row=document.createElement('div'); row.className='askrow'; row.innerHTML='<span class="askbtn yes">Send</span><span class="askbtn">Cancel</span>';
  const [y,n]=row.children; bodyEl.appendChild(row);
  y.onclick=()=>{ const ps=pendingSend; if(!ps) return; pendingSend=null; row.classList.add('done'); deliver(ps,'Send it.'); };
  n.onclick=()=>{ const ps=pendingSend; if(!ps) return; pendingSend=null; if(ps.opening){ ps.opening.msg=''; saveOpening(); } row.classList.add('done'); localReply('Cancel.','Understood. Nothing was sent.'); }; }
// straight: it went without "Send it?", so he says back what he sent and to whom, and a mishearing is caught at once.
async function deliver(ps, yesText, straight){ closeRows();
  if(ps.opening && !ps.id){ const st=ps.opening;       // its window is still coming up: your yes is kept, and the message goes when the link is there
    if(st.failed){ holdTell(st); localReply(yesText,`${st.name} didn’t open, so nothing was sent. I’ve kept your message.`); return false; }
    st.confirmed=true; st.saidAt=Date.now(); if(st.waiting) st.saidWait=true; saveOpening();
    if(st.waiting && !(st.auto && !st.entered && st.screen!=='other')){ localReply(yesText, st.auto?`It goes once the prompt in ${st.name}’s window is answered.`:`It goes once Enter is pressed in ${st.name}’s window.`); }      // one line, not three
    else localReply(yesText,`It goes as soon as ${st.name} is ready for it.`);
    return true; }
  let d=null; try{ d=await postJSON('/session_send',{to:ps.id,text:ps.text}); }catch(e){}
  const ok=!!(d&&d.ok); if(ok) dropKept(d.name||ps.name, ps.text); let line=ok?`Done. I’ve passed that to ${d.name}.`:`I’m sorry, that didn’t go through: ${d&&d.message?d.message:'my server did not answer'}. Nothing was sent.`;
  if(ok && straight) line=`Done. I’ve passed that to ${d.name}.`;      // no read-back: he takes charge (2026-12-16)
  if(ok && !straight && !ps.unasked && S.askSend!==false){      // after a few confirmed sends he offers, once ever, to stop asking
    let n=0, off=false; try{ n=(+localStorage.getItem('luke.sendYes')||0)+1; localStorage.setItem('luke.sendYes',String(n)); off=!!localStorage.getItem('luke.askOffer'); }catch(e){ off=true; }
    if(n>=3 && !off){ try{ localStorage.setItem('luke.askOffer','1'); }catch(e){} line+=' Shall I stop asking first, and just say back what I sent?'; pendingAskOff={until:Date.now()+60000}; } }
  localReply(yesText, line, !!ps.unasked);
  if(ok){ logFact(`${d.name} took your message “${quote(ps.text)}” (its session acknowledged receiving it).`); if(straight) lastSent={name:d.name, t:Date.now()}; watchPickup(d.name); boardSoon(4000);
    const ch0=channels.find(c=>c.id===ps.id), fd=(ch0&&ch0.cwd)||folderOfName(d.name); watchReply(d.name, fd); setFocus(d.name, fd); }
  else logFact(`A message for ${ps.name||'a session'} did NOT go through; nothing was sent.`);
  return ok; }
function setAskSend(on, userText){ S.askSend=!!on; saveSettings(); applySettingsUI();
  localReply(userText||'', on?'Understood. I’ll ask before I send anything to a session.':'Understood. I’ll send what you dictate and say back what I sent.'); }
// A session can be linked and still not be listening (its window may be sitting at one of Claude Code's own prompts).
// So after sending, look for signs of life in that session; stay quiet if there are, speak up once if there are not.
async function watchPickup(name){ const t0=Date.now();
  for(const pause of [8000,12000,25000]){ await new Promise(r=>setTimeout(r,pause));
    try{ const a=await (await fetch('/project_activity?name='+encodeURIComponent(name))).json();
      if(a.age_s!=null && a.age_s*1000 < Date.now()-t0+1500){ logFact(`${name} reacted after it took that message: its conversation has moved on since.`); return; } }catch(e){} }
  const msg=`${name} hasn’t reacted to that message. Its window may be waiting on one of Claude Code’s prompts.`;
  logFact(`${name} has not reacted to the message since; its window may be waiting on one of Claude Code’s prompts.`);
  if(standby) notify(msg,'warn','pickup:'+name); else { await whenQuiet(30000); localReply('',msg,true); } }      // said aloud once you are both quiet, never left in the bell
// A message whose window failed to open, or never linked, is kept for ten minutes: if a session links in that folder
// after all, it is offered for sending (always with the question: time has passed since you said it). When the ten
// minutes are up he says that he has let it go.
// A kept message that has gone after all (you asked again and it was delivered) is not offered a second time.
function dropKept(name, text){ const q=queuedTell; if(!q) return; const a=squash(q.text), b=squash(text||'');
  if(squash(q.name)===squash(name||'') && a && b && (a===b || a.includes(b) || b.includes(a))) queuedTell=null; }
function holdTell(st){ const text=st?[...(st.more||[]), st.msg].filter(Boolean).join(' '):''; if(text) queuedTell={name:st.name, folder:st.folder, text, t:Date.now()}; }
function checkQueuedTell(){ const q=queuedTell; if(!q) return;
  if(Date.now()-q.t>600000){ queuedTell=null; const line=`I’ve let go of the message I was keeping for ${q.name}. It was never sent.`;
    logFact(`The message “${quote(q.text)}” for ${q.name} was NOT sent: its window never linked, and you let the message go.`);
    if(busy||speaking||ttsBusy||standby) notify(line,'warn','kept:'+q.name); else localReply('',line,true); return; }
  const ch=channels.find(c=>(q.folder?sameFolder(c.cwd,q.folder):squash(c.name)===squash(q.name)) && c.connected_s*1000<=Date.now()-q.t+15000);   // the one that linked after you asked
  if(!ch||pendingSend||pendingStart||pendingPick||pendingAccess||pendingAnswer||busy||speaking||ttsBusy) return;
  queuedTell=null; offerSend('',ch,q.text,`${ch.name} is linked. `,true); }
// The folder is shown beside the name whenever another linked session has the same name.
const chanLabel=c=>c.name+(channels.some(x=>x.id!==c.id&&squash(x.name)===squash(c.name))?` (${c.cwd})`:'');
function offerSend(userText, ch, msg, lead, unasked, straight){
  if(straight && !unasked){ showUser(userText); deliver({id:ch.id, name:ch.name, text:msg}, '', true); return; }
  const bodyEl=localReply(userText,`${lead||''}To ${chanLabel(ch)}: “${msg}” Send it?`,unasked,sendSpoken(lead,chanLabel(ch),msg));
  pendingSend={id:ch.id, name:ch.name, text:msg, at:Date.now()}; sendRow(bodyEl); }
// More than one session it could mean: he never chooses. Each is named by its folder, in words as well as on a
// button, so you can say which ("the first", "the second", a part of the folder only one of them has) or press it.
const PICK_ORD=[/\b(?:first|1st|number one|former)\b|^\W*one\W*$/i, /\b(?:second|2nd|number two|latter)\b|^\W*two\W*$/i, /\b(?:third|3rd|number three)\b|^\W*three\W*$/i, /\b(?:fourth|4th|number four)\b|^\W*four\W*$/i];
function pickIndex(text, cands){ const t=String(text||''); if(!cands||!cands.length) return -1;
  const hits=cands.map((c,i)=>i).filter(i=>PICK_ORD[i]&&PICK_ORD[i].test(t)); if(hits.length===1) return hits[0]; if(hits.length>1) return -1;
  if(/\blast\b/i.test(t)) return cands.length-1;
  if(cands[0].byName){ const m=cands.map((c,i)=>mentions(t,c.name)?i:-1).filter(i=>i>=0);      // two project names: the longest one you said
    return m.length?m.sort((a,b)=>squash(cands[b].name).length-squash(cands[a].name).length)[0]:-1; }
  const parts=c=>String(c.cwd||'').split(/[\\/]/).map(x=>x.trim()).filter(x=>squash(x).length>=4);
  const by=cands.map((c,i)=>parts(c).some(p=>!cands.some((x,j)=>j!==i&&parts(x).some(q=>squash(q)===squash(p))) && mentions(t,p))?i:-1).filter(i=>i>=0);
  if(by.length===1) return by[0]; if(by.length>1) return -1;
  const age=cands.map(c=>+c.connected_s||0), lo=Math.min(...age), hi=Math.max(...age);
  if(lo!==hi && /\b(?:newest|newer|latest|most recent|just linked)\b/i.test(t)) return age.indexOf(lo);
  if(lo!==hi && /\b(?:oldest|older|earlier|earliest)\b/i.test(t)) return age.indexOf(hi);
  return -1; }
function pickRow(userText, cands, msg, lead){ cands=cands.slice(0,4); const ORD=['first','second','third','fourth'];
  const dup=c=>cands.some(x=>x!==c&&sameFolder(x.cwd,c.cwd));
  const said=cands.map((c,i)=>`the ${ORD[i]} ${dup(c)?'linked '+ago(c.connected_s):'is in '+(c.cwd||c.name)}`).join(', ');
  const bodyEl=localReply(userText,`${lead} ${said.charAt(0).toUpperCase()+said.slice(1)}. Which one?`), row=document.createElement('div'); row.className='askrow';
  const choose=i=>{ const c=cands[i], live=channels.find(x=>x.id===c.id); if(live) offerSend('',live,msg); else localReply('',`${c.name} is no longer linked. Nothing was sent.`); };
  const add=(label,fn,title)=>{ const b=document.createElement('span'); b.className='askbtn'; b.textContent=label; if(title) b.title=title;
    b.onclick=()=>{ if(row.classList.contains('done')) return; row.classList.add('done'); pendingPick=null; fn(); }; row.appendChild(b); };
  cands.forEach((c,i)=>add((c.cwd||c.name)+(dup(c)?' · linked '+ago(c.connected_s):''), ()=>choose(i), 'The session linked '+ago(c.connected_s)+' in '+c.cwd));
  add('Cancel', ()=>localReply('Cancel.','Understood. Nothing was sent.')); bodyEl.appendChild(row);
  pendingPick={cands, choose, row}; }
// Your words begin with two project names at once: he names both and asks. Answered by voice or by a button, and
// what follows always waits for "Send it?", whatever the setting.
function pickName(userText, hits, go){ hits=hits.slice(0,4);
  const bodyEl=localReply(userText, hits.map(h=>h.name).join(', or ')+'?'), row=document.createElement('div'); row.className='askrow';
  const add=(label,fn)=>{ const b=document.createElement('span'); b.className='askbtn'; b.textContent=label;
    b.onclick=()=>{ if(row.classList.contains('done')) return; row.classList.add('done'); pendingPick=null; fn(); }; row.appendChild(b); };
  hits.forEach(h=>add(h.name, ()=>go(h))); add('Cancel', ()=>localReply('Cancel.','Understood. Nothing was sent.')); bodyEl.appendChild(row);
  pendingPick={cands:hits.map(h=>({name:h.name, cwd:'', byName:true})), choose:i=>go(hits[i]), row}; }

