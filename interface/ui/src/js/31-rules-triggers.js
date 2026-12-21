// ---------------------------------------------------------------- Always-allow offers and chained instructions (2026-12-18)
// /stats.rules.seq moves when an approval is counted, an offer is made or a rule is added (luke_rules.py);
// /stats.triggers.seq when an instruction is added, dropped or carried out (luke_triggers.py). A new offer shows as a
// toast with ALWAYS ALLOW (one click writes the rule; Settings > What he has learned lists rules with ✕). What an
// instruction did is said once, when he is quiet, and goes to a Windows notification when his window is not in front.
// Nothing that happened before this window opened is said. The server puts fired lines in the phone's feed itself,
// so they are kept out of the copy the page posts there (ph:1).
const RT={rules:null, trig:null, offSeen:new Set(), firedSeq:null, queue:[], timer:0, missed:new Set()};
function rtSeen(s){ if(!s) return;
  const r=s.rules&&s.rules.seq, t=s.triggers&&s.triggers.seq;
  if(typeof r==='number' && r!==RT.rules){ const first=RT.rules===null; RT.rules=r; rulesLook(first); }
  if(typeof t==='number' && t!==RT.trig){ const first=RT.trig===null; RT.trig=t; trigLook(first); } }
async function rulesLook(first){ let d=null; try{ d=await termApi('/brain/rules'); }catch(e){} if(!d) return;
  for(const o of d.offers||[]){ const k=o.folder+'|'+o.rule+'|'+o.t; if(RT.offSeen.has(k)) continue; RT.offSeen.add(k);
    if(first||asleepPage) continue;
    showToast(`You've allowed “${o.what}” in ${o.name} ${o.count} times.`, 'good', {text:'Always Allow', go:async()=>{
      const x=await brainAct('rule',[o.name,'add',o.what]); showToast(x.text||'Done.', x.ok?'good':'warn'); if($('brainMem')) brainMemory(); }}); } }
async function trigLook(first){ let d=null; try{ d=await termApi('/brain/triggers?since='+(RT.firedSeq||0)); }catch(e){} if(!d) return;
  const all=d.fired||[], top=Math.max(RT.firedSeq||0, ...all.map(f=>f.seq||0));
  const news=(first||RT.firedSeq===null)?[]:all.filter(f=>f.seq>RT.firedSeq);
  RT.firedSeq=top; window.__trigWaiting=d.waiting||[];
  for(const f of news){ RT.queue.push(f); if(f.missed) RT.missed.add(f.seq);
    if(!document.hasFocus() && !asleepPage) termApi('/term/notify',{key:'trig:'+f.seq, title:'LUKE', body:f.line}).catch(()=>{}); }
  // 1.3 item 15: "I was off at 02:00, so …" is said once, even when this window opened after it (the server keeps which)
  let ack=0; for(const f of d.unsaid||[]){ ack=Math.max(ack, f.seq||0); if(RT.missed.has(f.seq)) continue; RT.missed.add(f.seq); RT.queue.push(f); }
  if(ack) termApi('/brain/triggers/ack',{seq:ack}).catch(()=>{});
  trigPump(); }
// Said once he is quiet (not over you, not over a question of his), within ten minutes; then only shown.
// Spoken only when the server allows it when fired (f.speak) AND again at the moment he would say it (quiet hours, a
// calendar event: 1.3); otherwise only shown (trigLook already sent a Windows notification if the window is behind).
async function trigPump(){ clearTimeout(RT.timer); if(!RT.queue.length) return;
  if(sayBusy() && Date.now()-RT.queue[0].t*1000<600000){ RT.timer=setTimeout(trigPump, 3000); return; }
  const f=RT.queue.shift(); let aloud=Date.now()-f.t*1000<600000 && f.speak!==false;
  if(aloud && S.voiceOn && !asleepPage){ const q=await quietNow('trigger'); aloud=q.speak; }
  trigSay(f.line, aloud); if(RT.queue.length) RT.timer=setTimeout(trigPump, 1500); }
function trigSay(line, aloud){ addMsg('assistant', line); history.push({role:'assistant', content:line, t:Date.now(), ph:1}); saveHistory();
  if(aloud && S.voiceOn && !asleepPage) speak(line); }
