// ---------------------------------------------------------------- Wrap up the day; guard your unsaved work (1.3.1)
// "Luke, wrap up": the server gathers (luke_wrapup.py): commits not pushed, sessions still at work, anything waiting on
// you, the care checks and the list. The model may word those facts (checked by the server, as the brief is); anything
// else gets the server's own sentences. Then one question, "What are your top three for tomorrow?": your next words
// are the answer, kept as tasks due tomorrow morning that the morning brief opens with (POST /brain/wrapup/top). Only
// when you asked for it in the same words ("…and go to sleep") does he go to sleep afterwards (14-sleep.js).
// The care checks (luke_care.py: unpushed for days, uncommitted since yesterday, a disk 90% full) are one quiet card at
// most once a day (the server keeps the day), a "Look after" part of Today, and part of the wrap-up.
const WRAP={pending:null, busy:false};
const CARE={card:null, timer:0};
const WRAP_RE=/^(?:luke[,\s]+)?(?:(?:ok(?:ay)?|right|so|well|alright)[\s,]+)?(?:(?:let'?s|let us|can we|time to|please)\s+)?(?:wrap(?:\s+(?:it|things|everything|the day))?\s+up|wind\s+(?:it\s+)?down|call it a day)(?:\s+(?:for\s+)?(?:the\s+day|today|tonight|the\s+night|now))?(?:[\s,]+(?:and|then)\s+(?:then\s+)?(?:(?:you\s+can\s+)?go\s+to\s+sleep|sleep|good ?night))?$|^(?:luke[,\s]+)?(?:i'?m|i am|we'?re|we are)\s+done\s+for\s+(?:the\s+day|today|tonight)(?:[\s,]+(?:and|so)\s+(?:(?:you\s+can\s+)?go\s+to\s+sleep|good ?night))?$/i;
const WRAP_SLEEP_RE=/\b(?:sleep|good ?night)\b/i;
DO_GATE.wrapup=/\b(?:wrap|wind|done|day|finish|finished|tomorrow|night|evening|call it)\b/i;

async function wrapUp(userText, sleepAfter){ if(WRAP.busy) return; WRAP.busy=true; WRAP.pending=null;
  try{ let d=null; try{ d=await termApi('/brain/wrapup'); }catch(e){}
    if(!d || !d.question){ localReply(userText||'', 'I couldn’t gather the day just now.'); return; }
    let text=d.plain||'';
    if(d.use_model && (d.facts||[]).length && modelUp && !standby) text=await wrapWord(d, text);
    localReply(userText||'', (text?text+' ':'')+d.question);
    WRAP.pending={at:Date.now(), sleep:!!sleepAfter}; }
  finally{ WRAP.busy=false; } }
// The model words the facts silently; the server checks the words against them, or its own sentences stand.
async function wrapWord(d, plain){ app.classList.add('thinking'); setState('THINKING','on');
  try{ const ask='[Say these end-of-day facts to the user, in order, as a short spoken wrap-up. Invent nothing; use only these facts; under 60 words; plain spoken words; no lists or ids; do not ask anything.]\n\n'+d.facts.map(f=>`${f.id}. ${f.text}`).join('\n');
    const r=await streamReply(document.createElement('div'),[{role:'system',content:persona()},{role:'user',content:ask}],300,false,{silent:true, purpose:'wrapup'});
    currentAbort=null;
    if(!r.acc || r.stopped || r.failed) return plain;
    let c=null; try{ c=await termApi('/brain/wrapup/check',{reply:r.acc, id:d.id||''}); }catch(e){}
    return (c && c.ok && typeof c.text==='string' && c.text) ? c.text : plain; }
  finally{ app.classList.remove('thinking'); if(!speaking && !ttsBusy) ttsDone(); } }
// -> false when the server says the words are not his top three (a no or "hold on", a question, an instruction to a
// session: luke_wrapup.not_an_answer): nothing is kept and the words are read as usual.
async function wrapTake(text, pend){
  let r=null; try{ r=await termApi('/brain/wrapup/top',{said:text}); }catch(e){}
  if(!r){ localReply(text, 'I’m sorry, my server didn’t answer. Nothing was kept.'); return true; }
  if(r.not_answer) return false;
  localReply(text, r.text||'Done.');
  for(const c of (r.changes||[])) addQuiet(c.text, Date.now(), 'task:'+c.id);
  try{ tasksLook(false); }catch(e){} try{ if(todayShown()) todayLoad(false, true); }catch(e){}
  if(pend && pend.sleep && r.ok!==false) goToSleep('');
  return true; }
// The local shortcut, before anything else reads the words: the wrap-up itself, and the answer to its question.
{ const _lc=localCommand;
  localCommand=async function(text){ const t=String(text||'').trim().replace(/[.!]+$/,'');
    const tidy=()=>{ const ta=$('in'); ta.value=''; autoGrow(); $('heard').textContent=''; };
    const others=pendingSend||pendingStart||pendingDo||pendingPick||pendingAccess||compose||(typeof ONB!=='undefined'&&ONB.step);
    if(WRAP.pending && !others){ const pend=WRAP.pending;
      if(Date.now()-pend.at>180000) WRAP.pending=null;                       // three minutes on, an answer is not one
      else if(turnInfo && turnInfo.barge){ tidy(); localReply(text, 'I was still talking. What are your top three for tomorrow?'); WRAP.pending={at:Date.now(), sleep:pend.sleep}; return true; }
      else if(SLEEP_RE.test(t) || WRAP_RE.test(t) || /\?\s*$/.test(t)) WRAP.pending=null;   // something else: the question lapses
      else { WRAP.pending=null; if(await wrapTake(text, pend)){ tidy(); return true; } } }   // not an answer: read as usual
    if(!others && WRAP_RE.test(t)){ tidy(); await wrapUp(text, WRAP_SLEEP_RE.test(t)); return true; }
    return _lc(text); }; }

// ---------- the care card: claimed from the server at most once a day, shown until dismissed ----------
// Settings › General › "Look after card" off (S.careCard false, 33-settings-voice.js): no card, and nothing claimed.
function careCards(){ const c=CARE.card; if(!c || S.careCard===false || CARDS.dismissed.has('care:'+c.day)) return [];
  return [{key:'care', dk:'care:'+c.day, kind:'care', word:'Look after', name:'Care', title:c.title, qs:(c.lines||[]).slice(0,6), dismiss:true}]; }
async function careClaim(){ clearTimeout(CARE.timer); CARE.timer=setTimeout(careClaim, 3600000);
  if(CARE.card || S.careCard===false || document.hidden || asleepPage || standby || greeting) return;
  let r=null; try{ r=await termApi('/brain/care/claim',{}); }catch(e){}
  if(r && r.card){ CARE.card=r.card; try{ cardsRender(); }catch(e){} } }
// ---------- Today: a "Look after" part under the rest (luke_care.today_part, in the Today document) ----------
function careToday(d){ const body=$('todayBody'), c=d&&d.care; if(!body || !c || !(c.lines||[]).length) return;
  const [s,l]=tdSection('care','Look after'); c.lines.slice(0,6).forEach(x=>l.append(tdRow(x,'',''))); body.append(s); }
{ const _tr=todayRender; todayRender=function(d){ _tr(d); try{ careToday(d); }catch(e){ console.warn('LUKE care today:',e); } }; }
window.addEventListener('load', ()=>{ CARE.timer=setTimeout(careClaim, 30000); });
