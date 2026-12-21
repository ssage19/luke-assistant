// ---------- briefing: what happened while you were away ----------
const BRIEF_RE=/^(?:please\s+)?(?:(?:brief|breathe|breeze) me|(?:give me|what(?:'s| is)) (?:a|an|the|my) (?:daily |morning )?(?:briefing|brief|rundown|update)|what did i miss|(?:daily|morning) briefing|catch me up)[\s.!?]*$/i;
const BRIEF_LAB={waiting:'Waiting on you',running:'Running',finished:'Finished',stopped:'Stopped'};
// auto = the first visit of the day. Returns false when there was nothing to report (the caller then just greets).
// 1.3: with a server that has Today (/brain/today), the brief is the day's facts, worded by the model only when the
// server's check passes (briefToday in 47-today.js); an older server keeps the transcript-only path below.
async function briefing(auto){
  { let td=null; try{ td=await termApi('/brain/today?brief=1&fresh=1'); }catch(e){}
    if(td && td.v && td.brief && Array.isArray(td.brief.facts) && typeof briefToday==='function') return briefToday(td, auto); }
  const away=prevSeen?(Date.now()-prevSeen)/3600000:16, hours=Math.max(auto?8:12, Math.min(48, away+0.5));
  let d=null; try{ d=await (await fetch('/briefing?hours='+hours.toFixed(1))).json(); }catch(e){}
  try{ localStorage.setItem('luke.lastBrief', String(Date.now())); }catch(e){}
  const items=(d&&d.items)||[];
  if(!board) await refreshBoard();
  // The board's own lines for a project (what it is for, where it stands, what it asks), once they have been written.
  const onB=x=>{ const b=((board&&board.projects)||[]).find(p=>p.id===x.id||squash(p.name)===squash(x.name)); return (b&&b.summarised&&(b.purpose||b.standing))?b:null; };
  // One answer to "is it waiting on you": where the board has the project, its state decides the group, so the briefing and the board never disagree.
  const B2B={needs_you:'waiting', running:'running', done:'finished', stalled:'stopped'};
  items.forEach(x=>{ const b=((board&&board.projects)||[]).find(p=>p.id===x.id||squash(p.name)===squash(x.name)); if(b&&B2B[b.state]) x.state=B2B[b.state]; });
  const ORD={waiting:0, running:1, finished:2, stopped:3}; items.sort((a,b)=>(ORD[a.state]-ORD[b.state])||(a.age_s-b.age_s));
  const cardLine=x=>{ const b=onB(x); const qs=b?qsOf(b):[]; return b?((x.state==='waiting'&&qs.length&&(qs[0]+(qs.length>1?` (+${qs.length-1} more)`:'')))||b.standing||b.purpose):(x.goal||''); };
  if(!items.length){ if(auto) return false; localReply('','Nothing has moved since you were last here, '+sir()+'. None of your projects has been active.'); return true; }
  const card=document.createElement('div'); card.className='brief';
  card.innerHTML=`<div class="bh"><span>Briefing</span><span>${new Date().toLocaleDateString([], {weekday:'short',day:'numeric',month:'short'})} · last ${Math.round(d.hours)} hours</span></div>`
    +items.map((x,i)=>`<div class="brow" data-i="${i}" title="Ask about ${esc(x.name)}"><span class="bpill ${x.state}">${BRIEF_LAB[x.state]}</span><span class="bn">${esc(x.name)}</span><span class="bg">${esc(cardLine(x))}</span></div>`).join('');
  card.querySelectorAll('.brow').forEach(r=>r.onclick=()=>{ const x=items[+r.dataset.i]; askSession({id:x.id, project:x.name}); });
  $('log').appendChild(card); $('log').scrollTop=1e9;
  const st=window.__stats, machine=st?`memory ${Math.round(st.ram?.pct)}% full, load state ${st.state}${st.reasons?.length?' ('+st.reasons.join(', ')+')':''}`:'no readings yet';
  // The projects are handed over already sorted into groups, so a small model cannot put one in the wrong group.
  const group=(st,head)=>{ const g=items.filter(x=>x.state===st); return head+':'+(g.length?'\n'+g.map(x=>{ const b=onB(x); return b ? `- ${x.name} (last active ${ago(x.age_s)}).`+(b.purpose?` What it is for — "${b.purpose}"`:'')+(b.standing?` Where it stands — "${b.standing}"`:'')+(st==='waiting'?asksCtx(b):'')
      : `- ${x.name} (last active ${ago(x.age_s)}).${asksLine(x)} Its latest report — "${x.report||x.last||''}"`; }).join('\n'):' none'); };
  const ask=`[Give the user a spoken briefing in ${auto?'two sentences at most':'three sentences at most'}${auto?`, opening with a natural greeting along the lines of "${timeOfDay()}"`:''}. Go through the groups below in order. A project belongs ONLY to the group it is listed under: never say a project is waiting on the user unless it is under WAITING ON THE USER, and if that group says "none", say in a few words that nothing is waiting on them. For each project say what it is for and where it stands, in a clause or a sentence; for one that is waiting, say what it needs from them. Close with a few words on the machine only if the reading below is not steady. Plain everyday words, one person to another. No lists, no IDs, no sizes.]\n\nThe user's Claude Code projects over the last ${Math.round(d.hours)} hours:\n\n${group('waiting','WAITING ON THE USER')}\n\n${group('finished','FINISHED')}\n\n${group('running','STILL RUNNING')}\n\n${group('stopped','STOPPED PARTWAY')}\n\nMachine: ${machine}.`;
  const my=++runId; busy=true; greeting=true; app.classList.add('thinking'); setState('THINKING','on'); updateStop();
  const bodyEl=addMsg('assistant',''), msgEl=bodyEl.parentElement; bodyEl.classList.add('cursor');
  const r=await streamReply(bodyEl,[{role:'system',content:persona()},{role:'user',content:ask}],300,false,{purpose:'brief'});
  if(my!==runId){ bodyEl.classList.remove('cursor'); if(!r.acc) msgEl.remove(); return true; }
  currentAbort=null; greeting=false; const acc=r.acc; if(acc) r.finish();
  bodyEl.classList.remove('cursor'); bodyEl.innerHTML=mdLite(acc||'The summary above is what I have.'); msgEl.dataset.raw=acc;
  if(acc){ history.push({role:'assistant',content:acc,t:Date.now()}); saveHistory(); }
  busy=false; app.classList.remove('thinking'); replied=!!acc&&!r.stopped; if(ttsBusy) setState('SPEAKING','on'); else ttsDone(); updateStop(); return true; }


// ---------- instant, intent-aware acknowledgement shown while the model starts ----------
const ACKS={
  greeting:["I'm here.","Good to hear from you, sir.","Yes, sir?","Right here."],
  thanks:["Of course.","Anytime, sir.","Glad to be of use.","Think nothing of it."],
  status:["Checking the instruments…","Reading the system now…","One moment — taking a look…"],
  question:["Let me think on that…","A moment, sir…","Considering it…"],
  task:["One moment…","Let me see…","A moment, sir…"],
  default:["Let me look into that…","A moment, sir…","Working on it…"],
};
function intentOf(t){ const l=t.toLowerCase().trim();
  if(/\b(thank|thanks|appreciate|cheers)\b/.test(l)) return 'thanks';
  if(/^(hi|hey|hello|yo|good (morning|afternoon|evening)|luke)\b/.test(l) || l.length<5) return 'greeting';
  if(/\b(status|cpu|gpu|ram|memory|vram|temp|temperature|sessions?|running|load|uptime|disk)\b/.test(l)) return 'status';
  if(/^(write|create|make|build|add|fix|run|open|generate|do|set|update|change|give me|show me|list|find|search|install|delete|remove)\b/.test(l)) return 'task';
  if(/\?\s*$|^(what|why|how|when|who|where|which|can you|could you|do you|is |are |should)\b/.test(l)) return 'question';
  return 'default';
}

