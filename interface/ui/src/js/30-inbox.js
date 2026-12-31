// ---------- One inbox (2026-12-16): every prompt, question and permission waiting, answerable here as on the phone ----------
// 1.3.1 audit (I1, W7): each drawn item keeps the very thing it shows (its prompt's sig, its question's ask_id), and its
// buttons and field answer that, never "the item now in this place". A new list adds, removes and moves items; one that
// is still there is not redrawn, so a half-typed answer stays with its own question. One with words in its field is kept
// when its question goes, with one line under it, until he clears them or sends them; what a Send came to is said there too.
const IB={items:[], away:null, open:false, els:new Map()};
const GONE_LINE='This is no longer what it is asking. Nothing here will be sent.';
async function inboxPoll(){ if(standby||asleepPage||document.hidden) return; let d=null; try{ d=await termApi('/phonelink/inbox'); }catch(e){}
  if(!d||!Array.isArray(d.items)) return; IB.items=d.items; IB.away=d.away||null; try{ statusArea(); }catch(e){}      // away mode lives in the toolbar now (38-cards.js)
  inboxRender(); }
const ibWho=it=>String(it.kind==='prompt'?it.session_id||'':it.project_id||it.session_id||it.name||'');
// What an item asks, named: another prompt or another question of the same project is another item.
const ibKey=it=>JSON.stringify([it.kind, ibWho(it), it.kind==='prompt'&&it.prompt?it.prompt.sig||'':it.kind==='question'?it.ask_id||(it.questions||[]):it.text||'']);
const ibStands=it=>IB.items.some(x=>ibKey(x)===ibKey(it));
function ibItem(it){ const nm=esc(it.name||''), box=(hint,label)=>`<div class="ibrow"><input placeholder="${hint}" aria-label="Your answer to ${nm}"><button type="button" class="ibbtn" data-go="1">${label}</button></div>`;
  if(it.kind==='prompt' && it.prompt){ const p=it.prompt;
    // an option is read in full before it is pressed: its words wrap, and what the screen says under it is shown too (P2)
    const opts=(p.options||[]).filter(o=>!o.free).map(o=>`<button type="button" class="ibopt${o.selected?' sel':''}" data-n="${o.n}"><span class="ibol">${o.n}. ${esc(o.label)}</span>${o.desc?`<span class="ibod">${esc(o.desc)}</span>`:''}</button>`).join('');
    const free=(p.options||[]).find(o=>o.free);
    return `<div class="ibname">${nm} <span class="ibnote">is asking</span></div>`+(p.title?`<div class="ibq">${esc(p.title)}</div>`:'')+
      (p.command?`<div class="ibcmd">${esc(p.command)}</div>`:'')+(p.question?`<div class="ibq">${esc(p.question)}</div>`:'')+
      (p.cut?`<div class="ibnote">There is more of this command than fits here. Read it in its tab before you allow it.</div>`
      :p.sure?`<div class="ibopts">${opts}</div>`+(free?box('Or type your own answer…','Answer'):'')
             :`<div class="ibnote">I can’t read this prompt with certainty: answer it in its tab.</div>`); }
  if(it.kind==='question') return `<div class="ibname">${nm} <span class="ibnote">asks</span></div>`+
    (it.questions||[]).map((q,k)=>`<div class="ibq">${(it.questions.length>1?(k+1)+'. ':'')+esc(q)}</div>`).join('')+
    (it.window?`<div class="ibnote">It is asking in its own window: answer it there.</div>`:box('Your answer…','Send'));
  return `<div class="ibname">${nm} <span class="ibnote">waits for permission</span></div>`+(it.text?`<div class="ibcmd">${esc(it.text)}</div>`:'')+
    `<div class="ibnote">It is in a window of its own: allow it there.</div>`; }
const ibField=e=>e.querySelector('input');
// The one line under an item's field ('' takes it away).
function ibSay(e, text){ e._say=text||''; let s=e.querySelector('.ibsay'); if(!text){ if(s) s.remove(); return; }
  if(!s){ s=document.createElement('div'); s.className='ibnote ibsay'; s.setAttribute('role','status'); e.appendChild(s); } setText(s,text); }
function ibDraw(e, it){ const html=ibItem(it); if(e._html===html) return; const old=ibField(e), typed=old?old.value:'';
  if(old && old===document.activeElement) return;                  // the same question, worded a little differently: not under his hands
  e._html=html; e.innerHTML=html; if(typed && ibField(e)) ibField(e).value=typed; if(e._say) ibSay(e,e._say);
  e.querySelectorAll('.ibopt').forEach(b=>b.onclick=()=>ibPress(e, it, (it.prompt.options||[]).find(o=>String(o.n)===b.dataset.n)));
  const go=e.querySelector('[data-go]'), inp=ibField(e);
  if(go) go.onclick=()=>ibSend(e, it);
  if(inp){ inp.onkeydown=ev=>{ if(ev.key==='Enter') ibSend(e, it); }; inp.oninput=()=>{ if(!e._gone) ibSay(e,''); }; inp.onblur=()=>{ if(e._gone&&!inp.value.trim()) setTimeout(inboxRender,0); }; } }
// Nothing went: his words stay in the field, and why is said once, under it. When another question stands there now, both
// move under that one (inboxRender).
function ibKept(e, message){ e._told=true; ibSay(e, e._gone?GONE_LINE:message||ASK_STALE); }
async function ibPress(e, it, o){ if(!o||e._busy) return; if(!ibStands(it)){ showToast(ASK_STALE,'warn'); inboxRender(); return; }
  e._busy=true; const r=await termApi('/phonelink/answer',{id:it.session_id, sig:it.prompt.sig, n:o.n}).catch(()=>null); e._busy=false;
  if(r&&r.ok) pulse(e); showToast(r&&r.ok?`Answered ${it.name}: ${r.chose||o.label}`:(r&&r.message)||'That didn’t go through.', r&&r.ok?'good':'warn'); inboxPoll(); }
async function ibSend(e, it){ const inp=ibField(e), text=(inp&&inp.value||'').trim(); if(!text||e._busy) return;
  if(!ibStands(it)){ ibKept(e); inboxRender(); return; }
  e._busy=true; let r=null; const free=it.kind==='prompt'&&(it.prompt.options||[]).find(o=>o.free);
  if(it.kind==='prompt') r=free?await termApi('/phonelink/answer',{id:it.session_id, sig:it.prompt.sig, n:+free.n, text}).catch(()=>null):null;
  else r=await termApi('/phonelink/reply',{project_id:it.project_id, text, ask_id:String(it.ask_id||'')}).catch(()=>null);
  e._busy=false;
  if(r&&r.ok){ showToast(r.text||`Answered ${it.name}.`,'good'); inp.value=''; ibSay(e,''); }
  else ibKept(e, (r&&(r.message||r.text))||'That didn’t go through.');      // stale, not_sent, no answer: his words stay
  await inboxPoll(); }
// The inbox is part of the Alerts popover (2026-12-19): no strip above the composer; its count is the Alerts badge
// (updateBell) and opening Alerts shows every item with its answers. Away mode is the header's Away control and Settings.
function inboxRender(){ const el=$('inboxBar'); if(!el) return; const n=IB.items.length, now=Date.now();
  try{ updateBell(); renderAlerts(); }catch(e){}
  let head=el.querySelector('.ibhead'); if(!head){ el.textContent=''; IB.els.clear(); head=document.createElement('div'); head.className='ibhead'; head.innerHTML='<span class="ibtitle"></span>'; el.appendChild(head); }
  setText(head.firstChild, n?`Inbox · ${n} waiting`:'Inbox');
  const want=[]; for(const it of IB.items){ const k=ibKey(it); if(want.some(w=>w.k===k)) continue; let e=IB.els.get(k), fresh=!e;
    if(fresh){ e=document.createElement('div'); e.className='ibitem'; IB.els.set(k,e); }
    e._it=it; if(e._gone){ e._gone=false; e.classList.remove('gone'); ibSay(e,''); } ibDraw(e,it); want.push({k,e,it,fresh}); }
  const here=new Set(want.map(w=>w.k)), focus=document.activeElement&&el.contains(document.activeElement)&&document.activeElement.closest('.ibitem')||null;
  for(const [k,e] of [...IB.els]){ if(here.has(k)) continue; const inp=ibField(e), typed=inp?inp.value.trim():'';
    // he pressed Send and was told it had changed: his words, and that line, go under what that project asks now
    if(typed && e._told){ const to=want.find(w=>ibWho(w.it)===ibWho(e._it)&&ibField(w.e)&&!ibField(w.e).value); if(to){ ibField(to.e).value=inp.value; ibSay(to.e,e._gone?ASK_STALE:e._say); e.remove(); IB.els.delete(k); continue; } }
    if(typed || e===focus){ if(!e._gone){ e._gone=true; e.classList.add('gone'); ibSay(e,GONE_LINE); } continue; }
    e.remove(); IB.els.delete(k); }
  // in order, without moving the item he is typing in (that would take the cursor out of it)
  const seq=want.map(w=>w.e), at=focus?seq.indexOf(focus):-1;
  if(at>=0){ seq.slice(0,at).forEach((e,i,a)=>{ const next=a[i+1]||focus; if(e.nextElementSibling!==next||e.parentNode!==el) el.insertBefore(e,focus); });
    let prev=focus; seq.slice(at+1).forEach(e=>{ if(prev.nextElementSibling!==e) prev.after(e); prev=e; }); }
  else { let prev=head; seq.forEach(e=>{ if(prev.nextElementSibling!==e) prev.after(e); prev=e; }); }
  el.hidden=!n && el.children.length<2; }
function inboxInit(){ inboxPoll(); setInterval(inboxPoll, 30000); }     // a fallback: pollKick reads it at once on a change
