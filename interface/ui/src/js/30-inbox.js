// ---------- One inbox (2026-12-16): every prompt, question and permission waiting, answerable here as on the phone ----------
const IB={items:[], away:null, open:false};
async function inboxPoll(){ if(standby||asleepPage||document.hidden) return; let d=null; try{ d=await termApi('/phonelink/inbox'); }catch(e){}
  if(!d||!Array.isArray(d.items)) return; IB.items=d.items; IB.away=d.away||null; try{ statusArea(); }catch(e){}      // away mode lives in the toolbar now (38-cards.js)
  const el=$('inboxBar'); if(el && el.contains(document.activeElement) && document.activeElement.tagName==='INPUT') return;   // not while you type
  inboxRender(); }
function ibItem(it,i){ const nm=esc(it.name||'');
  if(it.kind==='prompt' && it.prompt){ const p=it.prompt;
    const opts=(p.options||[]).filter(o=>!o.free).map(o=>`<span class="ibopt${o.selected?' sel':''}" data-i="${i}" data-n="${o.n}" title="${esc(o.desc||'')}">${o.n}. ${esc(o.label)}</span>`).join('');
    const free=(p.options||[]).find(o=>o.free);
    return `<div class="ibitem"><div class="ibname">${nm} <span class="ibnote">is asking</span></div>`+(p.title?`<div class="ibq">${esc(p.title)}</div>`:'')+
      (p.command?`<div class="ibcmd">${esc(p.command)}</div>`:'')+(p.question?`<div class="ibq">${esc(p.question)}</div>`:'')+
      (p.sure?`<div class="ibopts">${opts}</div>`+(free?`<div class="ibrow"><input data-i="${i}" data-free="${free.n}" placeholder="Or type your own answer…"><span class="ibbtn" data-go="${i}">Answer</span></div>`:'')
             :`<div class="ibnote">I can’t read this prompt with certainty: answer it in its tab.</div>`)+`</div>`; }
  if(it.kind==='question') return `<div class="ibitem"><div class="ibname">${nm} <span class="ibnote">asks</span></div>`+
    (it.questions||[]).map((q,k)=>`<div class="ibq">${(it.questions.length>1?(k+1)+'. ':'')+esc(q)}</div>`).join('')+
    (it.window?`<div class="ibnote">It is asking in its own window: answer it there.</div>`:`<div class="ibrow"><input data-i="${i}" placeholder="Your answer…"><span class="ibbtn" data-go="${i}">Send</span></div>`)+`</div>`;
  return `<div class="ibitem"><div class="ibname">${nm} <span class="ibnote">waits for permission</span></div>`+(it.text?`<div class="ibcmd">${esc(it.text)}</div>`:'')+
    `<div class="ibnote">It is in a window of its own: allow it there.</div></div>`; }
// The inbox is part of the Alerts popover (2026-12-19): no strip above the composer; its count is the Alerts badge
// (updateBell) and opening Alerts shows every item with its answers. Away mode is the header's Away control and Settings.
function inboxRender(){ const el=$('inboxBar'); if(!el) return; const n=IB.items.length;
  try{ updateBell(); renderAlerts(); }catch(e){}
  if(!n){ el.hidden=true; el.innerHTML=''; return; }
  el.hidden=false;
  el.innerHTML=`<div class="ibhead"><span class="ibtitle">Inbox · ${n} waiting</span></div>`+IB.items.map(ibItem).join('');
  el.querySelectorAll('.ibopt').forEach(b=>b.onclick=async()=>{ const it=IB.items[+b.dataset.i]; if(!it) return;
    const r=await termApi('/phonelink/answer',{id:it.session_id, sig:it.prompt.sig, n:+b.dataset.n}).catch(()=>null);
    if(r&&r.ok) pulse(b.closest('.ibitem')); showToast(r&&r.ok?`Answered ${it.name}: ${r.chose||b.textContent}`:(r&&r.message)||'That didn’t go through.', r&&r.ok?'good':'warn'); inboxPoll(); });
  el.querySelectorAll('[data-go]').forEach(b=>b.onclick=async()=>{ const i=+b.dataset.go, it=IB.items[i], inp=el.querySelector(`input[data-i="${i}"]`);
    const text=(inp&&inp.value||'').trim(); if(!it||!text) return; let r=null;
    if(inp.dataset.free) r=await termApi('/phonelink/answer',{id:it.session_id, sig:it.prompt.sig, n:+inp.dataset.free, text}).catch(()=>null);
    else r=await termApi('/phonelink/reply',{project_id:it.project_id, text}).catch(()=>null);
    showToast(r&&(r.text||r.ok)?(r.text||`Answered ${it.name}.`):(r&&r.message)||'That didn’t go through.', r&&r.ok?'good':'warn'); inp.value=''; inboxPoll(); });
  el.querySelectorAll('input[data-i]').forEach(inp=>inp.onkeydown=e=>{ if(e.key==='Enter'){ const b=el.querySelector(`[data-go="${inp.dataset.i}"]`); if(b) b.click(); } }); }
function inboxInit(){ inboxPoll(); setInterval(inboxPoll, 30000); }     // a fallback: pollKick reads it at once on a change

