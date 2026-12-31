// ================================================================================================================
// LIVE CARDS AND A QUIETER CONVERSATION (2026-12-18). What a session wants from you (a permission, a question, a
// prompt on its screen), the account's usage and a long run that has finished are cards in one strip above the
// composer, one card per project, built from what the page already reads live (the host's screens in TERM.rows, the
// board, Claude Code's own usage line). A card changes in place and goes when the thing is over; a card that waited on
// you leaves one quiet line in the conversation ("Heron Yard — answered 1:42 PM"). The conversation itself holds your
// turns and his replies. Spoken lines are still said, and still go into the history the model reads (marked note:1),
// only they are not put in the log.
// ================================================================================================================
const CARDS={els:new Map(), gone:new Map(), done:new Map(), pressed:new Map(), dismissed:new Set(), first:{}, tm:null};
const CARD_GONE_MS=2500, CARD_DONE_MS=90000, CARD_PRESS_MS=60000;
const QUIET_KEY='luke.quietLines';
const PHONE_SVG='<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><rect width="14" height="20" x="5" y="2" rx="2" ry="2"/><path d="M12 18h.01"/></svg>';
// A question you can answer with a yes or a no: it opens like one and does not offer a choice ("A or B?").
const YESNO_RE=/^(?:should|shall|can|could|do|does|did|is|are|was|were|will|would|may|might|must|want|have|has|ok(?:ay)?)\b/i;
const isYesNo=q=>{ const s=String(q||'').trim().replace(/^[“"'(]+/,''); return YESNO_RE.test(s) && !/\bor\b[^?]{0,80}\?\s*[”"’']?$/i.test(s); };
// Something put to you, never "Nothing is waiting on you." (the same test the server makes, luke_projects.is_question)
const Q_NONE_RE=/^(?:there (?:is|are) )?(?:nothing|none|no (?:\w+ )?(?:questions?|decisions?|actions?|input|answers?|replies|requests?|blockers?)|not (?:waiting|blocked))\b|\b(?:nothing|no one|none)\b[^?]{0,40}\b(?:waiting|needed|pending|needs? you|for you|required)\b/i;
const Q_OPEN_RE=/^(?:should|shall|can|could|do|does|did|is|are|was|were|will|would|may|might|must|which|what|how|where|when|who|whom|whose|why|whether|have|has|want|ok(?:ay)?|(?:please\s+)?(?:confirm|approve|choose|pick|decide|select|review|tell me|let me know))\b/i;
function isQuestion(q){ let s=String(q||'').trim().replace(/^(?:\s*(?:[-*•–]|\(?(?:\d{1,2}|[A-Za-z])[.)])\s+)+/,'').replace(/[\s"'“”‘’)\]*_.!]+$/,'').replace(/^[\s"'“”‘’(\[*_]+/,'');
  if(!s || Q_NONE_RE.test(s)) return false; return /\?$/.test(s) || Q_OPEN_RE.test(s) || /\b(?:please (?:confirm|approve|choose|pick|decide)|let me know (?:which|whether|if)|waiting (?:on|for) your (?:approval|decision|answer|go-ahead))\b/i.test(s); }

// ---------- long things shorten: one line with "…", a button to see it all ----------
// opt.fit: always one line (a command), and the button only when the line really is cut (measured after layout).
function setLong(el, text, opt){ opt=opt||{}; text=String(text||''); const long=!!text&&(!!opt.fit||text.length>(opt.max||90)||/\n/.test(text));
  if(el._lt===text+'|'+long) return; el._lt=text+'|'+long; el.textContent=''; el.classList.toggle('lt',long); el.classList.remove('open');
  if(!long){ el.textContent=text; return; }
  const t=document.createElement('span'); t.className='ltx'; t.textContent=text;
  const b=document.createElement('button'); b.type='button'; b.className='ltb'; b.setAttribute('aria-expanded','false'); b.setAttribute('aria-label','Show all'); b.title='Show all';
  b.onclick=e=>{ e.stopPropagation(); const on=!el.classList.contains('open'); growRows([el],()=>el.classList.toggle('open',on)); b.setAttribute('aria-expanded',on?'true':'false'); b.setAttribute('aria-label',on?'Show less':'Show all'); b.title=b.getAttribute('aria-label'); };
  b.onkeydown=e=>e.stopPropagation(); el.append(t,b);
  if(opt.fit && !/\n/.test(text)) requestAnimationFrame(()=>{ if(!t.clientWidth||el.classList.contains('open')) return; b.hidden=t.scrollWidth<=t.clientWidth+1; }); }
// A shell line with several commands in it ("git commit … && git log … && for w in …") is a list of one-liners.
function splitCmds(cmd){ cmd=String(cmd||'').trim(); if(!cmd) return [];
  const out=[]; let cur='', q='', i=0;
  const push=()=>{ const s=cur.trim(); cur=''; if(!s) return; if(out.length && /^(?:do|done|then|fi|else|elif|esac|\|)\b/.test(s)) out[out.length-1]+=' ; '+s; else out.push(s); };
  while(i<cmd.length){ const c=cmd[i], two=cmd.slice(i,i+2);
    if(q){ cur+=c; if(c==='\\' && q==='"' && i+1<cmd.length){ cur+=cmd[i+1]; i+=2; continue; } if(c===q) q=''; i++; continue; }
    if(c==='"'||c==="'"){ q=c; cur+=c; i++; continue; }
    if(two==='&&'||two==='||'){ push(); i+=2; continue; }
    if(c===';'||c==='\n'){ push(); i++; continue; }
    cur+=c; i++; }
  push(); return out; }                                // all of them: one left out would be allowed unseen

// ---------- what the cards say, from the live state ----------
const cardKey=(folder,name)=>'p:'+(folder?normPath(folder):squash(name));
function boardRowFor(folder,name){ return ((board&&board.projects)||[]).find(p=>(folder&&p.folder)?sameFolder(p.folder,folder):squash(p.name)===squash(name))||null; }
function hostedIn(folder){ return (TERM.rows||[]).find(r=>r.alive&&folder&&r.folder&&sameFolder(r.folder,folder))||null; }
function cardsModel(){ const out=new Map(), now=Date.now();
  // 1. a prompt on the screen of a session in Luke's window: answerable here
  for(const r of (TERM.rows||[])){ if(!(r.alive&&r.state==='prompt'&&r.prompt)) continue; const p=r.prompt, k=cardKey(r.folder,r.name);
    const base={key:k, name:r.name, folder:r.folder, term:r.id, sig:p.sig||'', resolves:true};
    if(!p.sure){ out.set(k,{...base, kind:'prompt', word:'Needs you', title:`${r.name} has a prompt open`, note:'I can’t read it with certainty: answer it in its tab.', opts:[], open:true}); continue; }
    const opts=(p.options||[]).map(o=>({n:o.n, label:String(o.text||o.label||'').replace(/^\d+\.\s*/,''), free:!!o.free||/^type something/i.test(String(o.text||o.label||'')), chat:!!o.chat||/^chat about this/i.test(String(o.text||o.label||''))}));
    if(p.cut){ out.set(k,{...base, kind:'prompt', word:'Permission', title:`${r.name} wants to run a long command`, note:'There is more of it than fits here. Read it in its session before you allow it.', opts:[], open:true}); continue; }
    if(p.kind==='permission'){ const cmds=splitCmds(p.command);
      const yes=opts.find(o=>o.n===1&&/^yes\b/i.test(o.label))||opts.find(o=>/^yes\b/i.test(o.label)), no=opts.slice().reverse().find(o=>/^no/i.test(o.label));
      out.set(k,{...base, kind:'perm', word:'Permission', title:cmds.length>1?`${r.name} wants to run ${numWord(cmds.length)} commands`:cmds.length?`${r.name} wants to run a command`:`${r.name} wants your permission`,
        cmds, text:cmds.length?'':(p.title||p.question||''), yes, no, open:true}); continue; }
    if(p.kind==='question'){ out.set(k,{...base, kind:'ask', word:'Asking', title:`${r.name} is asking`, text:String(p.question||p.title||''), opts:opts.filter(o=>!o.chat&&!o.free).slice(0,6), free:opts.find(o=>o.free)||null, open:true}); continue; }
    out.set(k,{...base, kind:'prompt', word:TERM_KIND[p.kind]||'Prompt', title:`${r.name}: ${TERM_KIND[p.kind]||'a prompt'}`, text:String(p.question||p.title||''), opts:opts.filter(o=>!o.chat&&!o.free).slice(0,4), open:true}); }
  // 2. what the board says is waiting on you, for projects whose screen is not here (or not at a prompt)
  for(const p of ((board&&board.projects)||[])){ if(p.state!=='needs_you') continue; const k=cardKey(p.folder,p.name); if(out.has(k)) continue;
    const h=hostedIn(p.folder);
    if(h && h.state==='working') continue;                           // its session here is at work again: whatever was asked has been answered
    const base={key:k, name:p.name, folder:p.folder||'', row:p, resolves:true};
    if(p.wait==='permission'){ if(h) continue;                       // its screen here is the truth, and it shows no prompt
      const cmds=splitCmds(p.wants); out.set(k,{...base, kind:'perm', word:'Permission', title:cmds.length>1?`${p.name} wants to run ${numWord(cmds.length)} commands`:cmds.length?`${p.name} wants to run a command`:`${p.name} wants your permission`,
        cmds, note:'It is in a window of its own: allow or deny it there.'}); continue; }
    if(p.wait==='window'){ out.set(k,{...base, kind:'window', word:'Needs you', title:`${p.name} is asking you something`, note:'It is asking in its own window: answer it there.'}); continue; }
    const qs=qsOf(p); if(!qs.length) continue;
    out.set(k,{...base, kind:'question', word:'Needs you', title:qs.length>1?`${p.name} has ${numWord(qs.length)} questions`:`${p.name} is asking`, qs, yesno:qs.length===1&&isYesNo(qs[0]), ask:p.ask_id||''}); }
  // 3. the account's usage, once for every session that shows it
  const u=usageNow(); if(u){ const k='u:'+u.kind+':'+squash(u.line).slice(0,80);
    if(!CARDS.dismissed.has(k)) out.set('usage',{key:'usage', dk:k, kind:'usage', word:u.kind==='hit'?'Usage limit':'Near the limit', name:'Claude',
      title:u.kind==='hit'?'Your Claude account has hit its usage limit':'Your Claude account is near its usage limit', text:u.line?'Claude Code says: '+u.line:'', dismiss:true}); }
  // 4. a long run that has finished: for a minute and a half, then one quiet line
  for(const [k,d] of [...CARDS.done]){ if(now-d.t>CARD_DONE_MS){ CARDS.done.delete(k); addQuiet(`${d.name} — finished ${hm(new Date(d.t))}`, d.t); continue; }
    if(!out.has(k)) out.set(k,{key:k, kind:'done', word:'Done', name:d.name, folder:d.folder, title:`${d.name} has finished`, dismiss:true}); }
  // 5. reminders that have come due and are not done (48-tasks.js)
  try{ for(const c of tasksCards()) out.set(c.key,c); }catch(e){}
  // and the care checks, once a day (52-wrapup.js)
  try{ for(const c of careCards()) out.set(c.key,c); }catch(e){}
  // 6. a workbench job that is done and waits to be copied back (51-workbench.js)
  try{ for(const c of wbCards()) out.set(c.key,c); }catch(e){}
  return out; }
function usageNow(){ let best=null;
  for(const r of (TERM.rows||[])) if(r.alive&&r.usage&&r.usage.line){ if(!best||r.usage.kind==='hit') best={kind:r.usage.kind, line:r.usage.line}; }
  if(!best && ((board&&board.projects)||[]).some(p=>p.stopped_by==='rate_limit'&&p.state==='stalled')) best={kind:'hit', line:''};
  return best; }

// ---------- drawing them ----------
const CARD_ORDER={perm:0, ask:1, reminder:2, prompt:3, question:4, window:5, result:6, usage:7, done:8, care:9};
function cardsRender(){ const host=$('cards'); if(!host) return; let model;
  try{ model=cardsModel(); }catch(e){ console.warn('LUKE cards:',e); return; }
  // (2026-12-19) where the cards are now, so they can glide when one comes, goes or changes kind (measured only then:
  // this runs every two seconds and a measurement at rest would cost a layout each time)
  const moves=[...CARDS.els.keys()].some(k=>!model.has(k)||(CARDS.els.get(k)._c&&model.get(k).kind!==CARDS.els.get(k)._c.kind))||[...model.keys()].some(k=>!CARDS.els.has(k));
  marksCheck(model);
  const now=Date.now(), snap=moves&&typeof flipSnap==='function'?flipSnap([...CARDS.els.values()]):null;
  for(const [k,c] of model){ CARDS.gone.delete(k); if(!CARDS.first[k]) CARDS.first[k]=now;
    let el=CARDS.els.get(k); if(!el){ el=document.createElement('div'); el.className='lcard'; el.dataset.key=k; CARDS.els.set(k,el); host.appendChild(el); if(!quiet()){ el.classList.add('new'); el.addEventListener('animationend',()=>el.classList.remove('new'),{once:true}); } }
    cardFill(el,c); }
  for(const [k,el] of [...CARDS.els]){ if(model.has(k)) continue;
    const g=CARDS.gone.get(k); if(!g){ CARDS.gone.set(k,now); clearTimeout(CARDS.tm); CARDS.tm=setTimeout(cardsRender,CARD_GONE_MS+150); continue; }
    if(now-g<CARD_GONE_MS) continue;
    const c=el._c, pr=CARDS.pressed.get(k), said=el._held; if(cardHeld(el,c)){ el._held=true; continue; }      // half an answer in it: it stays until he clears that
    CARDS.gone.delete(k); CARDS.els.delete(k); delete CARDS.first[k]; el.remove();
    CARDS.pressed.delete(k);
    if(!said && c && c.resolves && !(pr&&pr.noLine)) addQuiet(`${c.name} — ${pr&&pr.what?pr.what:c.goneWhat||(c.kind==='perm'?'permission answered':'answered')} ${hm(new Date())}`); }
  [...CARDS.els.entries()].sort((a,b)=>(CARD_ORDER[a[1]._c.kind]-CARD_ORDER[b[1]._c.kind])||(CARDS.first[a[0]]-CARDS.first[b[0]])).forEach(([k,el],i)=>{ if(host.children[i]!==el) host.insertBefore(el,host.children[i]||null); });
  host.hidden=!CARDS.els.size; try{ flipPlay(snap); }catch(e){} }
function cardSig(c){ const pr=CARDS.pressed.get(c.key); return JSON.stringify([c.kind,c.title,c.text,c.note,c.cmds,c.qs,(c.opts||[]).map(o=>o.n+o.label),c.sig,c.yesno,!!c.free,pr?pr.what:'']); }
const CARD_MOVED='It is asking something else now. Look at it again before you answer.';
// What a card is asking: its prompt, or its question. A mark ("· Answered") belongs to that one, so the next prompt of the
// same project is live at once (it looked answered, with dead buttons, for a minute).
const cardId=c=>String(c.sig||c.ask||(c.row&&c.row.ask_id)||'');
function marksCheck(model){ let gone=false; for(const [k,p] of [...CARDS.pressed]){ const c=model.get(k); if(!p.id||!c||cardId(c)===p.id) continue;
    CARDS.pressed.delete(k); gone=true; addQuiet(`${c.name} — ${p.what||'answered'} ${hm(new Date(p.t))}`); }
  if(gone) try{ renderBoard(); }catch(e){} }
// Words typed in a card's reply box are his until he sends or clears them. When what the card asks has changed they stay,
// with one line under them; when it is gone altogether the card stays for them, says so and sends nothing, and goes once
// they are cleared.
const cardBox=el=>el.querySelector('.lcin input');
function cardSay(el, text){ el._say=text||''; let s=el.querySelector('.lcsay'); if(!text){ if(s) s.remove(); return; }
  if(!s){ s=document.createElement('div'); s.className='lcnote lcsay'; s.setAttribute('role','status'); const f=el.querySelector('.lcin'); if(f) f.after(s); else el.appendChild(s); } setText(s,text); }
function cardHeld(el,c){ const inp=cardBox(el); if(!inp || !inp.value.trim()) return false;
  if(!el._held){ el.classList.add('held'); el.querySelectorAll('.cbtn').forEach(b=>{ b.disabled=true; }); cardSay(el,'Your words are still here.');
    const t=`${c.name} isn’t asking that any more`; el.querySelector('.lctitle').textContent=t; el.setAttribute('aria-label',t); } return true; }
const cardTakes=c=>c.kind==='question'||(c.kind==='ask'&&!!c.term&&!!c.free);      // can this card be answered in words?
// Half an answer, in a card or in Alerts: the page must not reload itself under it.
const halfTyped=()=>[...document.querySelectorAll('#cards .lcin input, #inboxBar .ibitem input')].some(i=>i.value.trim());
function cardFill(el,c){ el._c=c; const sig=cardSig(c); if(el._sig===sig && !el._held) return;
  const typed=cardBox(el), other=!!typed&&el._id!==cardId(c);
  if(typed && typed===document.activeElement){ if(other&&typed.value.trim()) cardSay(el,CARD_MOVED); return; }      // not while you type in it
  const draft=typed&&typed.value.trim()?typed.value:'', say=draft?(!cardTakes(c)?GONE_LINE:other?CARD_MOVED:el._held?'':el._say||''):''; el._id=cardId(c); el._held=false;
  el._sig=sig; el.className='lcard k-'+c.kind+(el.classList.contains('new')?' new':''); el.textContent=''; el.setAttribute('role','group'); el.setAttribute('aria-label',c.title);
  const pr=CARDS.pressed.get(c.key); if(pr) el.classList.add('answered');
  const h=document.createElement('div'); h.className='lch';
  const w=document.createElement('span'); w.className='lcw'; w.textContent=c.word||''; const tt=document.createElement('span'); tt.className='lctitle'; tt.textContent=c.title+(pr?' · '+(pr.label||'Answered'):'');
  const tm=document.createElement('span'); tm.className='lctm'; tm.textContent=hm(new Date(CARDS.first[c.key]||Date.now()));
  h.append(w,tt,tm);
  if(c.dismiss){ const x=document.createElement('button'); x.type='button'; x.className='lcx'; x.setAttribute('aria-label','Dismiss'); x.title='Dismiss'; x.textContent='✕';
    x.onclick=()=>{ if(c.dk) CARDS.dismissed.add(c.dk); if(c.kind==='done'){ const d=CARDS.done.get(c.key); CARDS.done.delete(c.key); if(d) addQuiet(`${d.name} — finished ${hm(new Date(d.t))}`, d.t); } CARDS.gone.set(c.key,0); cardsRender(); };
    h.appendChild(x); }
  el.appendChild(h);
  if(c.cmds&&c.cmds.length){ const ol=document.createElement('ol'); ol.className='lccmds'; c.cmds.forEach(cm=>{ const li=document.createElement('li'); setLong(li,cm,{fit:true}); ol.appendChild(li); }); el.appendChild(ol); }
  if(c.text){ const d=document.createElement('div'); d.className='lcq'; setLong(d,c.text,{max:140}); el.appendChild(d); }
  if(c.qs){ const ol=document.createElement(c.qs.length>1?'ol':'div'); ol.className='lcqs'; c.qs.forEach(q=>{ const li=document.createElement(c.qs.length>1?'li':'div'); li.className='lcq'; setLong(li,q,{max:140}); ol.appendChild(li); }); el.appendChild(ol); }
  if(c.note){ const d=document.createElement('div'); d.className='lcnote'; d.textContent=c.note; el.appendChild(d); }
  const row=document.createElement('div'); row.className='lcacts'; el.appendChild(row);
  const btn=(label,cls,go,tip)=>{ const b=document.createElement('button'); b.type='button'; b.className='cbtn'+(cls?' '+cls:''); b.textContent=label; if(tip) b.title=tip; b.disabled=!!pr;
    b.onclick=()=>{ if(b.disabled) return; go(b); }; row.appendChild(b); return b; };
  if(c.kind==='perm' && c.term){
    if(c.yes) btn('Allow','go',b=>cardPress(c,b,c.yes,'allowed'),`Press ${c.yes.n} (“${c.yes.label}”) in ${c.name}`);
    if(c.no) btn('Deny','deny',b=>cardPress(c,b,c.no,'denied'),`Press ${c.no.n} (“${c.no.label}”) in ${c.name}`); }
  if((c.kind==='ask'||c.kind==='prompt') && c.term) (c.opts||[]).forEach((o,i)=>btn(o.label||String(o.n), i===0&&c.kind==='ask'?'go':'', b=>cardPress(c,b,o,'answered “'+o.label+'”'), `Press ${o.n} in ${c.name}`));
  if(c.kind==='question'){
    if(c.yesno){ btn('Yes','go',b=>cardAnswer(c,b,'Yes.')); btn('No','',b=>cardAnswer(c,b,'No.')); }
    btn('Reply…', 'reply'+(c.yesno?'':' go'), ()=>cardReplyBox(c,el,row)); }
  if(c.kind==='ask' && c.term && c.free) btn('Reply…','reply',()=>cardReplyBox(c,el,row));
  if(c.kind==='reminder') taskCardButtons(c, el, row, btn);                                      // 48-tasks.js
  if(c.kind==='result' && c.job) wbCardButtons(c, el, row, btn);                                 // 51-workbench.js
  if(c.open && c.term) btn('Open','',()=>{ try{ termFold(false); termActivate(c.term,{focus:true}); if(innerWidth<900) showView('sessions'); }catch(e){} }, 'Show its session');
  if((c.kind==='window'||(c.kind==='perm'&&!c.term)||c.kind==='question') && c.row) btn('Show','',()=>cardShowRow(c), 'Show it in Work in progress');
  if(draft&&!pr) cardReplyBox(c,el,row,draft,say);
  if(!row.firstChild) row.remove(); }
function cardShowRow(c){ try{ if(innerWidth<900) showView('projects'); else { if(DESK.fold) deskFold(false); deskView('work'); } const el=boardRows.get(c.row.id); if(el){ if(boardOpen!==c.row.id) toggleRow(c.row.id); el.scrollIntoView({block:'nearest'}); el.focus(); } }catch(e){} }
// Optimistic: the card says "· Answered" at once, its buttons go, and it corrects itself if the press did not take.
function cardMark(c,b,what){ CARDS.pressed.set(c.key,{what, t:Date.now(), id:cardId(c)}); const el=CARDS.els.get(c.key); if(el){ el._sig=''; cardFill(el,c); try{ pulse(el); }catch(e){} }
  try{ renderBoard(); }catch(e){}                                   // its board row loses its Yes / No / Answer at the same moment
  setTimeout(()=>{ const p=CARDS.pressed.get(c.key); if(p && Date.now()-p.t>=CARD_PRESS_MS-50){ CARDS.pressed.delete(c.key); cardUnmark(c); } }, CARD_PRESS_MS); }
function cardUnmark(c){ const p=CARDS.pressed.get(c.key); if(p&&p.id&&p.id!==cardId(c)) return;      // a newer prompt's own mark
  CARDS.pressed.delete(c.key); const el=CARDS.els.get(c.key); if(el){ el._sig=''; cardsRender(); } try{ renderBoard(); }catch(e){} }
async function cardPress(c,b,o,what){ cardMark(c,b,what);
  let d=null; try{ d=await termApi('/term/answer',{id:c.term, sig:c.sig, n:o.n}); }catch(e){ d=null; }
  if(d&&d.ok){ logFact(`${c.name}: you answered its prompt with “${(d.option&&d.option.text)||o.label}” (pressed ${o.n}).`); try{ const row=[...boardRows.values()].find(x=>x._p&&((x._p.folder&&c.folder&&sameFolder(x._p.folder,c.folder))||x._p.name===c.name)); if(row) pulse(row); }catch(e){} }
  else { cardUnmark(c); const why=d&&d.changed?'its prompt changed before I pressed anything':(d&&d.gone)?'the prompt had already gone':((d&&d.error)||'my server did not answer'); showToast(`${c.name}: nothing was pressed — ${why}.`,'warn'); }
  try{ $('termCards')._k=''; termRefresh(); }catch(e){} }
// An answer to a project's question goes to the conversation that asked, the way an answer always goes (tellCommand
// with the row's folder and conversation id); a click is your own words, so it is never "said over him".
// c is the card as it was drawn, so its ask_id is the question he was looking at. 'stale': another one stands now.
// box: typed in the card's own box, which says what came of it. -> '' when it went on, else why nothing went.
async function cardAnswer(c,b,text,box){ const p=c.row; if(!p) return ''; const no=line=>{ if(!box) showToast(line,'warn'); return line; };
  cardMark(c,b,'answered “'+text.replace(/[.]$/,'')+'”');
  const where=p.folder?{folder:p.folder, running:!!p.running, sid:p.sid||p.id||'', id:p.id, ask:String(p.ask_id||'')}:null;
  if(!(await askStill(where))){ cardUnmark(c); await refreshBoard(); return no(ASK_STALE); }
  const inf={voice:false, fixed:false, barge:false, named:true, t:Date.now()};
  let ok=false; try{ ok=await tellCommand(`${text} — to ${p.name}`, p.name, text, true, where, '', inf); }catch(e){ console.warn('LUKE card answer:',e); }
  if(!ok){ cardUnmark(c); return no(`I can’t reach ${p.name} from here. Nothing was sent.`); }
  try{ if(pendingAnswer&&pendingAnswer.id===p.id) dropAnswer(true); }catch(e){} boardSoon(2500); return ''; }
async function cardPressFree(c,b,text){ cardMark(c,b,'answered “'+quote(text)+'”');
  let r=null; try{ r=await termApi('/phonelink/answer',{id:'host:'+c.term, sig:c.sig, n:c.free.n, text}); }catch(e){}
  const ok=!!(r&&r.ok); if(!ok) cardUnmark(c);
  try{ await termRefresh(); }catch(e){} return ok?'':(r&&r.message)||'That didn’t go through.'; }
// draft: words he had typed already, put back (never sent by themselves). say: the line under them.
function cardReplyBox(c,el,row,draft,say){ if(cardBox(el)) { cardBox(el).focus(); return; }
  const f=document.createElement('div'); f.className='lcin'; const inp=document.createElement('input'); inp.type='text'; inp.placeholder=`Your answer to ${c.name}…`; inp.setAttribute('aria-label',`Your answer to ${c.name}`);
  const go=document.createElement('button'); go.type='button'; go.className='cbtn go'; go.textContent='Send'; go.hidden=!cardTakes(c);
  const t0=Date.now(), send=()=>{ const t=inp.value.trim(); if(!t || el._held || !cardTakes(c) || (say===CARD_MOVED&&Date.now()-t0<1000)) return;      // it changed under his finger: not that press
    inp.blur(); f.remove(); cardSay(el,'');
    (c.kind==='ask'?cardPressFree(c,go,t):cardAnswer(c,go,t,true)).then(why=>{ if(!why) return;      // nothing went: his words come back, under what is asked now, with why
      cardsRender(); const e2=CARDS.els.get(c.key), r2=e2&&e2.querySelector('.lcacts'); if(r2) cardReplyBox(e2._c,e2,r2,t,why); else showToast(`Nothing was sent. You wrote: “${quote(t)}”`,'warn'); }); };
  go.onclick=send; inp.onkeydown=e=>{ e.stopPropagation(); if(e.key==='Enter'){ e.preventDefault(); send(); } else if(e.key==='Escape'){ f.remove(); cardSay(el,''); if(el._held) cardsRender(); } };
  inp.oninput=()=>{ if(el._say && !el._held && cardTakes(c) && el._id===cardId(c)) cardSay(el,''); }; inp.onblur=()=>{ if(!inp.value.trim() && el._say) setTimeout(()=>{ if(!f.isConnected||inp.value.trim()) return; f.remove(); cardSay(el,''); cardsRender(); },0); };
  f.append(inp,go); el.insertBefore(f,row); if(draft) inp.value=draft; else inp.focus(); cardSay(el,say||''); }

// ---------- notices: said, kept for the model, never a chat message ----------
function noticeSay(line, spokenAs){ if(!line) return; askStamp(); if(busy||speaking||ttsBusy) stop(); cutOff=''; try{ dropCarryOn(); }catch(e){}
  if(!sir()) line=line.replace(/,\s+(?=[.!?])/g,'');
  history.push({role:'assistant', content:line, t:Date.now(), note:1}); saveHistory(); try{ hideChips(); }catch(e){}
  replied=false; if(S.voiceOn) speak(spokenAs||line); else ttsDone();
  try{ cardsRender(); }catch(e){} }
function cardDone(ps){ for(const p of ps){ const k=cardKey(p.folder,p.name); CARDS.done.set(k,{name:p.name, folder:p.folder||'', t:Date.now()}); } cardsRender(); }

// ---------- the end of the conversation stays in view ----------
// Something added under what he says (the buttons of his question), or the conversation made shorter by a card, a reply box
// or a longer message being typed: when its end was in view it still is afterwards. Scrolled up to read, nothing moves.
let logAtEnd=true;
const logEnd=()=>{ const l=$('log'); return l.scrollHeight-l.scrollTop-l.clientHeight<24; };
function addKept(into, el){ const end=logEnd(); into.appendChild(el); if(end) $('log').scrollTop=1e9; return el; }
(()=>{ const l=$('log'); l.addEventListener('scroll',()=>{ if(l.clientHeight) logAtEnd=logEnd(); },{passive:true});
  new ResizeObserver(()=>{ if(logAtEnd) l.scrollTop=1e9; }).observe(l); })();

// ---------- quiet lines in the conversation ----------
function quietLoad(){ try{ const a=JSON.parse(localStorage.getItem(QUIET_KEY)||'[]'); return Array.isArray(a)?a.filter(x=>x&&typeof x.text==='string'&&+x.t):[]; }catch(e){ return []; } }
// mem: the id of a memory Luke learned (41-learn.js): the line carries Undo, never folds away, and says "Forgotten." once undone.
// mem "task:<change id>" (48-tasks.js): a change to your list, with Undo (POST /brain/task {op:"undo"}).
// mem "rec:<ledger id>" (49-record.js): an entry of the record, with Undo (POST /brain/record/undo).
function quietEl(text,t,mem,gone){ const d=document.createElement('div'); d.className='qline'; d.dataset.t=String(t||Date.now()); const s=document.createElement('span'); s.className='qtx';
  const task=typeof mem==='string'&&mem.startsWith('task:'), rec=typeof mem==='string'&&mem.startsWith('rec:');
  setLong(s,gone?((task||rec)?text:'Forgotten.'):text,{max:120}); d.appendChild(s);
  if(mem && task){ d.classList.add('qmem','qtask'); d.dataset.mem=mem; if(!gone) d.appendChild(taskUndoBtn(mem.slice(5),s,mem)); }
  else if(mem && rec){ d.classList.add('qmem','qrec'); d.dataset.mem=mem; if(!gone && typeof recUndoBtn==='function') d.appendChild(recUndoBtn(mem.slice(4),s,mem)); }
  else if(mem){ d.classList.add('qmem'); d.dataset.mem=mem; if(!gone) d.appendChild(memUndoBtn(mem,s)); } return d; }
function addQuiet(text,t,mem){ t=t||Date.now(); const log=$('log'); if(!log) return; const atEnd=log.scrollHeight-log.scrollTop-log.clientHeight<80; log.appendChild(quietEl(text,t,mem)); foldQuiet(log); if(atEnd) log.scrollTop=1e9;
  try{ const a=quietLoad(); a.push({t,text:String(text).slice(0,300),...(mem?{mem:String(mem)}:{})}); localStorage.setItem(QUIET_KEY,JSON.stringify(a.slice(-40))); }catch(e){} }
function quietClear(){ try{ localStorage.removeItem(QUIET_KEY); }catch(e){} }

// Three or more quiet lines in a row fold into one closed line (the user's request): "24 updates from your sessions".
let qFoldN=0;
function qFoldEl(){ const f=document.createElement('div'); f.className='qfold';
  const b=document.createElement('button'); b.type='button'; b.className='qfoldbtn'; b.setAttribute('aria-expanded','false');
  const l=document.createElement('div'); l.className='qfoldlist'; l.hidden=true; l.id='qfold'+(++qFoldN); b.setAttribute('aria-controls',l.id);
  b.onclick=()=>{ const open=l.hidden; glideToggle(l, open, on=>{ l.hidden=!on; }); b.setAttribute('aria-expanded',String(open)); qFoldCount(f); };
  f.append(b,l); f._list=l; f._btn=b; return f; }
function qFoldCount(f){ const lines=f._list.querySelectorAll('.qline'), n=lines.length, open=!f._list.hidden, last=lines[n-1];
  const at=last&&+last.dataset.t ? hm(new Date(+last.dataset.t)) : '';
  f._btn.innerHTML=`<span class="qfc">${n} updates from your sessions</span>${at?`<span class="qft">latest ${esc(at)}</span>`:''}<span class="qfa">${open?'Hide':'Show'}</span>`; }
function foldQuiet(root){ if(!root) return; let run=[];
  const flush=()=>{ const lines=[]; run.forEach(e=>e.classList.contains('qfold') ? lines.push(...e._list.querySelectorAll('.qline')) : lines.push(e));
    if(lines.length>=3){ let f=run.find(e=>e.classList.contains('qfold')); if(!f){ f=qFoldEl(); run[0].before(f); } else if(run[0]!==f) run[0].before(f);
      f._list.replaceChildren(...lines); run.forEach(e=>{ if(e!==f && e.classList.contains('qfold')) e.remove(); }); qFoldCount(f); }
    run=[]; };
  [...root.children].forEach(e=>{ if((e.classList.contains('qline')&&!e.classList.contains('qmem'))||e.classList.contains('qfold')) run.push(e); else flush(); }); flush();
  root.querySelectorAll(':scope > .earlier').forEach(foldQuiet); }
// ---------- the conversation as it was: today shown, anything older behind "Show earlier" ----------
function phoneMark(el,how){ const w=el.querySelector('.who'); if(!w) return; const s=document.createElement('span'); s.className='phico'; s.setAttribute('role','img');
  s.setAttribute('aria-label',how==='to'?'to your phone':'from your phone'); s.title=s.getAttribute('aria-label'); s.innerHTML=PHONE_SVG; w.insertBefore(s,w.children[1]||null); }
// A notice saved as a message by an older page ("X is waiting for your answer: …", "X is asking: …"): shown as a quiet line.
const OLD_NOTICE=/^[^\n:]{1,60}? (?:is waiting for your (?:answer|permission)|is asking:|is waiting on you:|is near the usage limit|has hit the usage limit|has (?:a|one|two|three|four|five|six|\d+) questions? for you)|^Your Claude account (?:is near|has hit)/i;
function renderPrior(prior){ const log=$('log'); const day=new Date(); day.setHours(0,0,0,0); const t0=day.getTime();
  const oldNote=m=>m.role==='assistant' && typeof m.content==='string' && OLD_NOTICE.test(m.content.trim());   // saved before cards existed
  const short=s=>{ s=String(s).replace(/\s+/g,' ').trim(); return s.length>140 ? s.slice(0,139)+'…' : s; };
  const items=[...prior.filter(m=>!m.note && !oldNote(m)).map(m=>({t:+m.t||0, m})),
    ...prior.filter(m=>!m.note && oldNote(m)).map(m=>({t:+m.t||0, q:{text:short(m.content), t:+m.t||0}})),
    ...quietLoad().map(q=>({t:+q.t, q}))].sort((a,b)=>a.t-b.t);
  const old=items.filter(x=>x.t<t0), today=items.filter(x=>x.t>=t0);
  const put=(x,into)=>{ if(x.q){ into.appendChild(quietEl(x.q.text,x.q.t,x.q.mem,x.q.gone)); return; } const m=x.m, b=addMsg(m.role,m.content,{time:m.t}), el=b.parentElement;
    if(m.v && m.role==='user') markVoice(el, m.content, m.h||''); if(m.ph) phoneMark(el, m.role==='user'?'from':'to'); if(m.src && typeof srcLine==='function') el.appendChild(srcLine(m.src)); if(into!==log) into.appendChild(el); };
  if(old.length){ const wrap=document.createElement('div'); wrap.className='earlier'; wrap.id='logEarlier'; wrap.hidden=true;
    const b=document.createElement('button'); b.type='button'; b.className='showearlier'; b.id='showEarlier'; b.setAttribute('aria-expanded','false'); b.setAttribute('aria-controls','logEarlier');
    b.textContent=`Show earlier (${old.length})`; b.onclick=()=>{ const on=wrap.hidden; glideToggle(wrap, on, v=>{ wrap.hidden=!v; }); b.setAttribute('aria-expanded',on?'true':'false'); b.textContent=on?'Hide earlier':`Show earlier (${old.length})`; };
    log.appendChild(b); log.appendChild(wrap); old.forEach(x=>put(x,wrap)); }
  today.forEach(x=>put(x,log));
  foldQuiet(log); try{ foldReplies(); }catch(e){}
  try{ const a=quietLoad().filter(q=>+q.t>=t0-86400000*2); localStorage.setItem(QUIET_KEY,JSON.stringify(a)); }catch(e){} }

// ---------- the header's Away control (2026-12-19) ----------
// The chips are gone: the provider is in Settings > Model, the microphone is the composer's Mic button, the focus is in
// Work in progress and on the session tab. Away is a small orange control among the header's buttons, shown only while
// away mode is on; a click turns it off (it is turned on in Settings, by voice or from the phone): awayToggle, 57-pc-fixes.js.
function statusArea(){ try{
  const aw=$('stAway'); if(aw){ const on=!!(typeof IB!=='undefined'&&IB.away&&IB.away.on);
    if(aw.hidden!==!on) aw.hidden=!on; const p=on?'true':'false'; if(aw.getAttribute('aria-pressed')!==p) aw.setAttribute('aria-pressed',p); aw.classList.toggle('on',on); }
  const tg=$('t-away'); if(tg){ const on=!!(typeof IB!=='undefined'&&IB.away&&IB.away.on), c=on?'true':'false'; tg.classList.toggle('on',on); if(tg.hasAttribute('aria-checked')&&tg.getAttribute('aria-checked')!==c) tg.setAttribute('aria-checked',c); }
}catch(e){} }

// ---------- a line above each session's terminal: its state and what it is doing, and compact / expand ----------
function termSummary(){ const pane=$('termPane'); if(!pane) return; let s=$('termSum');
  if(!s){ s=document.createElement('div'); s.id='termSum'; s.className='tsum'; s.hidden=true; s.setAttribute('role','status');
    const d=document.createElement('i'); d.className='tsdot'; const t=document.createElement('span'); t.className='tstext';
    const b=document.createElement('button'); b.type='button'; b.className='tsbtn'; b.id='termCompact'; b.onclick=()=>termCompact(!TERM.compact);
    s.append(d,t,b); try{ hoSumButton(s,b); }catch(e){} const since=$('termSince'); since.parentNode.insertBefore(s,since); termCompact(TERM.compact,true); }
  const r=termRow(TERM.active); if(!r||(typeof DIFF!=='undefined'&&DIFF.show)){ s.hidden=true; return; }
  const p=boardRowFor(r.folder,r.name), others=[...CARDS.els.values()].filter(el=>el._c&&el._c.resolves&&!el._held&&el._c.name!==r.name).length;
  const gist=p&&p.standing?String(p.standing).replace(/\s+/g,' ').trim():'';
  let st='idle', text;
  if(!r.alive){ st='end'; text=r.lost?'Ended when my session host restarted':'Ended'+(r.exit&&r.exit.code?` (exit ${r.exit.code})`:''); }
  else if(r.state==='prompt'&&r.prompt){ st='need'; const pr=r.prompt;
    text=!pr.sure?'A prompt is open on its screen':pr.kind==='permission'?'Waiting for your permission'+(pr.command?': '+splitCmds(pr.command).join(' · '):''):pr.kind==='question'?'Asking you: '+(pr.question||pr.title||''):'Waiting at a prompt: '+(TERM_KIND[pr.kind]||pr.kind); }
  else if(r.state==='working'){ st='run'; text=['Working', gist, others?`${numWord(others)} other${others>1?'s need':' needs'} you`:'nothing needs you'].filter(Boolean).join(' · '); }
  else if(r.state==='input'){ text=['Ready for your next message', gist].filter(Boolean).join(' · '); }
  else text='Starting';
  s.className='tsum '+st; const tx=s.querySelector('.tstext'); setLong(tx, text, {fit:true}); s.hidden=false; try{ hoSumSync(r); }catch(e){} }
function termCompact(on, init){ TERM.compact=!!on; if(!init){ try{ localStorage.setItem('luke.termCompact',TERM.compact?'1':'0'); }catch(e){} }
  const pane=$('termPane'); if(pane) pane.classList.toggle('compact',TERM.compact);
  const b=$('termCompact'); if(b){ b.textContent=TERM.compact?'Expand':'Compact'; b.setAttribute('aria-expanded',TERM.compact?'false':'true'); b.setAttribute('aria-controls','termBody');
    b.title=TERM.compact?'Show the terminal again':'Hide the terminal and keep this line and its cards'; }
  if(!TERM.compact && !init){ const t=TERM.tabs.get(TERM.active); if(t) setTimeout(()=>{ try{ termFit(t); }catch(e){} },40); } }
try{ TERM.compact=localStorage.getItem('luke.termCompact')==='1'; }catch(e){ TERM.compact=false; }

function cardsInit(){ const aw=$('stAway'); if(aw) aw.onclick=()=>awayToggle(); const tg=$('t-away'); if(tg) tg.onclick=()=>awayToggle(true);
  setInterval(()=>{ statusArea(); if(!document.hidden){ try{ cardsRender(); termSummary(); }catch(e){} } }, 2000); statusArea(); }
