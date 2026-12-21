// ---------- LUKE on the phone (phone build, 2026-12-15) ----------
// Settings > Phones: PAIR A PHONE shows a six-digit code for five minutes; paired phones are listed with REMOVE.
// The conversation reaches the phone because this page posts the lines it shows (/phonelink/lines; a reply built
// from a file or a project look goes as one fixed line, never its text). What the phone says and sends comes back
// through /phonelink/feed and is shown here, marked "from your phone"; it is never spoken and runs no action.
// Every /phonelink route is Luke's own page only (the same key as /term).
const PH={seq:null, postedT:Date.now(), paired:0, st:null, code:'', codeEnd:0, codeT:0, timer:null, prefsSent:''};
async function phoneApi(path, body){ try{ return await termApi(path, body); }catch(e){ return null; } }
function phoneAgo(t){ if(!t) return 'never'; const s=Math.max(0,Date.now()/1000-t); return s<90?'just now':s<5400?Math.round(s/60)+' min ago':s<129600?Math.round(s/3600)+' h ago':Math.round(s/86400)+' days ago'; }
function phoneRender(){ const st=PH.st, list=$('phoneList'), stEl=$('phoneState'); if(!list||!stEl) return;
  if(!st){ stEl.textContent='Not available'; return; }
  if(!st.up){ stEl.textContent='Phone access is off'+(st.error?': '+st.error:''); }
  else stEl.textContent=st.devices.length?st.devices.length+' paired · over Tailscale only':'None paired · over Tailscale only';
  list.innerHTML=st.devices.map(d=>`<div class="phrow"><span class="phname">${esc(d.name)}</span><span class="phmeta">seen ${esc(phoneAgo(d.last_seen))}${d.push?' · push':''}</span><span class="tunedef phrm" data-id="${esc(d.device_id)}">Remove</span></div>`).join('');
  list.querySelectorAll('.phrm').forEach(b=>b.onclick=async()=>{ const nm=b.parentElement.querySelector('.phname').textContent;
    if(b.dataset.sure!=='1'){ b.dataset.sure='1'; b.textContent='Remove '+nm+'?'; setTimeout(()=>{ b.dataset.sure=''; b.textContent='Remove'; },4000); return; }
    const r=await phoneApi('/phonelink/remove',{device_id:b.dataset.id}); if(r&&r.ok) showToast('Removed: '+nm); phoneRefresh(); });
  const sel=$('s-phonepush'); if(sel && st.push){ sel.value=st.push.content||'full'; $('phonePushNote').textContent=st.push.configured?(st.push.error?'Push: '+st.push.error:'Push is set up.'):'Push is off until a key is added (see the README).'; }
  const box=$('phoneCode');
  if(st.pair && st.pair.active){ PH.code=st.pair.code; PH.codeEnd=Date.now()+st.pair.expires_in*1000; if(st.pair.links) PH.links=st.pair.links; }
  else if(PH.code){ const last=st.pair&&st.pair.last; PH.code='';
    if(last && last.t*1000>=PH.codeT-2000){ box.style.display=''; box.dataset.k=''; box.innerHTML=`<div class="phdone">Paired: ${esc(last.name)}</div>`; showToast('Paired: '+last.name); setTimeout(()=>{ if(!PH.code) box.style.display='none'; },6000); return; } }
  phoneCodeTick(); }
function phoneCodeTick(){ const box=$('phoneCode'); if(!box) return;
  if(!PH.code){ if(!box.querySelector('.phdone')) box.style.display='none'; return; }
  const left=Math.max(0,Math.round((PH.codeEnd-Date.now())/1000));
  if(!left){ PH.code=''; box.style.display='none'; return; }
  box.style.display='';
  const key=PH.code+'|'+pairQrText(PH.links,PH.code,PH.qrFor);
  if(box.dataset.k!==key){ box.dataset.k=key; box.innerHTML=pairBlock(PH.code,PH.links,PH.qrFor)+`<button type="button" class="tunedef" id="phoneCancel">Cancel</button>`;
    $('phoneCancel').onclick=async()=>{ await phoneApi('/phonelink/cancel',{}); PH.code=''; box.dataset.k=''; phoneRefresh(); };
    pairBlockWire(box,()=>{ PH.qrFor=PH.qrFor==='app'?'web':'app'; box.dataset.k=''; phoneCodeTick(); }); }
  const t=box.querySelector('.pairleft'); if(t) t.textContent=`${Math.floor(left/60)}:${String(left%60).padStart(2,'0')} left · one use`; }
// The code, its QR code and what scanning it does (2026-12-18). links = /phonelink/code's {address, web, app, qr}.
function pairQrText(links, code, forWhat){ const l=links||{}; return forWhat==='app'&&l.app?l.app:(l.web||l.qr||code||''); }
function pairBlock(code, links, forWhat){ const l=links||{}, text=pairQrText(l,code,forWhat), app=forWhat==='app'&&!!l.app;
  const how=!l.web?'Luke doesn’t know his tailnet address (tailscale serve isn’t publishing the phone listener), so the QR code holds the six digits only: type the address in the app.'
    :app?'Scan it with the phone’s camera: it opens the LUKE Android app with the address and code filled in.'
    :'Scan it with the phone’s camera: it opens Luke in the phone’s browser and pairs it. Using the Android app? Show its code instead.';
  return `<div class="pairqr">${qrSvg(text, app?'QR code for the LUKE Android app with the pairing code':'QR code with the pairing code')}</div>`+
    pairDigits(code)+
    `<small class="foot pairhow">${esc(how)}</small>`+
    (l.web&&l.app?`<button type="button" class="tunedef pairfor" aria-pressed="${app?'true':'false'}">${app?'Show the web app’s code':'Show the Android app’s code'}</button>`:'')+
    `<small class="foot"><span>Or enter the digits in Luke on the phone · </span><span class="pairleft"></span></small>`; }
function pairBlockWire(box, flip){ const b=box.querySelector('.pairfor'); if(b) b.onclick=flip; try{ pairCopyWire(box); }catch(e){} }
async function phoneRefresh(){ const st=await phoneApi('/phonelink/state'); if(st&&Array.isArray(st.devices)){ PH.st=st; PH.paired=st.devices.length; } phoneRender(); }
async function phonePair(){ const r=await phoneApi('/phonelink/code',{}); if(!r||!r.code){ showToast('Could not make a code.','warn'); return; }
  PH.code=r.code; PH.codeEnd=Date.now()+r.expires_in*1000; PH.codeT=Date.now(); PH.links=r.links||null; PH.qrFor='web'; phoneCodeTick(); }
// Lines this page shows go to the phone's feed (only while a phone is paired; nothing older than this page's start).
function phoneLines(){ if(!PH.paired) return; const out=[];
  // A notice (note:1: a reminder, "X is asking", a usage line) is not copied: the server already puts each of those in
  // the phone's feed as its own event, and a copy came through as a Luke line that can notify (validation 2026-12-21).
  for(const m of history){ if(!m||m.ph||m.note||!m.t||m.t<=PH.postedT||(m.role!=='user'&&m.role!=='assistant')) continue;
    out.push({role:m.role, text:String(m.content||'').slice(0,2000), t:m.t, fx:m.fx?1:0}); }
  if(!out.length) return; PH.postedT=Math.max(...out.map(o=>o.t)); phoneApi('/phonelink/lines',{items:out.slice(-20)}); }
function phonePrefs(){ if(!PH.paired||!S) return; const sp=S.rate||1;
  const p={voice:S.voice||'', rate:+(1/sp).toFixed(3), claudeModel:S.claudeModel||'', claudeEffort:S.claudeEffort||'', length:S.length||'brief', share:!!S.shareProfile};
  const k=JSON.stringify(p); if(k===PH.prefsSent) return; PH.prefsSent=k; phoneApi('/phonelink/page',p); }
// What the phone said or sent, shown here; never spoken, never acted on.
async function phoneSeen(p){ if(!p) return; const was=PH.paired; PH.paired=p.paired||0;
  try{ hoSeen(p); }catch(e){ console.warn('LUKE hand-off:',e); }      // a hand-off from the phone (50-handoff.js)
  if(PH.paired && !was){ phonePrefs(); }
  if(PH.seq===null){ PH.seq=p.seq; return; }
  if(p.seq===PH.seq) return;
  const d=await phoneApi('/phonelink/feed?since='+PH.seq); if(!d||!Array.isArray(d.items)) return; PH.seq=d.seq;
  let moved=false;
  for(const it of d.items){ const role=it.kind==='you'?'user':'assistant'; if(!it.text) continue;
    // A session asking, waiting, stopped at the limit or finished is a live card, not a message (38-cards.js): it is
    // kept for the model, and the cards are read again now. What the phone itself did ("sent", "opened") is one quiet line.
    if(it.kind==='event'){ history.push({role:'assistant', content:it.text, t:Date.now(), ph:1, note:1}); moved=true;
      if(/^(?:sent|opened|not_sent|waiting)$/.test(it.event||'')) addQuiet(it.text);
      continue; }
    const body=addMsg(role, it.text), el=body.parentElement; el.classList.add('fromphone'); phoneMark(el, it.kind==='you'?'from':'to');
    history.push({role, content:it.text, t:Date.now(), ph:1}); }
  saveHistory();
  if(moved){ try{ termRefresh(); }catch(e){} try{ boardSoon(300); }catch(e){} try{ inboxPoll(); }catch(e){} } }
function phoneInit(){ const b=$('phonePair'); if(!b) return;
  b.onclick=()=>phonePair();
  const sel=$('s-phonepush'); if(sel) sel.onchange=async()=>{ const r=await phoneApi('/phonelink/settings',{push_content:sel.value}); if(r&&r.ok) showToast(sel.value==='ping'?'Pushes carry no text now.':'Pushes carry the line now.'); };
  phoneRefresh();
  setInterval(()=>{ const set=$('phoneSet'); if(set&&$('drawer').classList.contains('open')){ /* no layout read at rest */ if(PH.code) phoneCodeTick(); if(PH.code||(!document.hidden&&Date.now()%15000<1000)) phoneRefresh(); } }, 1000); }

