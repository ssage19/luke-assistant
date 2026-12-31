// ---------- Settings › Advanced › Check This PC: the doctor's fixes, each after a press (1.3.1, roadmap item 33) ----------
// GET /setup/fixes lists what luke_fix.py can put right here (a stuck model server, missing session hooks, the model on
// this PC not running) and what needs the user (an expired GitHub sign-in: what to type). A fix runs only when its own
// button is pressed (that press is the yes); POST /setup/fix {id} looks again first and does nothing that is no longer
// needed. From the command line the same list is `doctor.py --fix`.
const PCFIX={busy:false};
function pcFixInit(){ const diag=$('diagBtn'); if(!diag || $('fixBtn')) return;
  const b=document.createElement('button'); b.type='button'; b.className='reset'; b.id='fixBtn'; b.textContent='Check This PC';
  b.title='Looks for things Luke can put right on this PC; each fix waits for you to press it';
  b.setAttribute('aria-controls','pcFixes'); b.setAttribute('aria-expanded','false'); b.onclick=pcFixLoad;
  diag.before(b);
  const box=document.createElement('div'); box.className='list pcfixes'; box.id='pcFixes'; box.hidden=true; box.setAttribute('aria-live','polite');
  diag.parentElement.after(box); }
async function pcFixLoad(){ const box=$('pcFixes'), b=$('fixBtn'); if(!box||PCFIX.busy) return; PCFIX.busy=true;
  b.disabled=true; b.textContent='Checking…';
  const r=await Promise.race([setupApi('/setup/fixes'), new Promise(res=>setTimeout(()=>res({ok:false, error:'No answer after half a minute.'}),30000))]);
  PCFIX.busy=false; b.disabled=false; b.textContent='Check Again'; b.setAttribute('aria-expanded','true');
  box.hidden=false; box.textContent='';
  if(!r || !Array.isArray(r.fixes)){ box.append(pcFixLine('foot bad', r&&r._missing?'This needs a newer Luke server.':((r&&r.error)||'I couldn’t check just now.'))); return; }
  if(!r.fixes.length){ box.append(pcFixLine('foot ok','Nothing to fix here.')); return; }
  r.fixes.forEach(x=>box.append(pcFixRow(x))); }
function pcFixLine(cls, text){ const s=document.createElement('small'); s.className=cls; s.textContent=text; return s; }
function pcFixRow(x){ const r=document.createElement('div'); r.className='set pcfix'; r.dataset.fix=x.id;
  const t=document.createElement('span'); t.className='pcfixwhat'; t.textContent=x.what; r.append(t);
  r.append(pcFixLine('foot', x.detail||''));
  const st=pcFixLine('foot pcfixst', x.action?(x.how||''):'');
  if(x.action){ const b=document.createElement('button'); b.type='button'; b.className='askbtn yes pcfixgo'; b.textContent=x.action;
    b.onclick=()=>pcFixDo(x, b, st); r.append(b); }
  else { const h=document.createElement('small'); h.className='foot pcfixhow'; h.textContent=x.how||''; r.append(h); }
  r.append(st); return r; }
async function pcFixDo(x, b, st){ b.disabled=true; const was=b.textContent; b.textContent='Working…'; st.textContent='';
  const r=await Promise.race([setupApi('/setup/fix',{id:x.id}), new Promise(res=>setTimeout(()=>res({ok:false, text:'No answer after a minute.'}),60000))]);
  st.textContent=(r&&(r.text||r.error))||'That didn’t work.'; st.className='foot pcfixst '+(r&&r.ok?'ok':'bad');
  if(r&&r.ok){ b.remove(); try{ pulse(st); }catch(e){} } else { b.disabled=false; b.textContent=was; } }

// ---------- away mode says what is so (1.3.1) ----------
// Away mode holds a risky command only through a check in Claude Code's own settings (luke_guard.py). The server says
// whether that check is there and is this Luke's: `guard`, with `text`, one sentence that is true now (the inbox, POST
// /phonelink/away). Every place on the page that speaks of away mode shows that, and when the check is missing an
// Install button beside the switch puts it in (fix id away_guard, the press is the yes). The button is there only when
// Install can do it (`can_install`); otherwise the server's sentence stands alone.
const AWAY_FOOT={yes:'Risky commands wait for your yes in every session. Click Away in the header to end it.',
  no:'Its check isn’t in place, so risky commands may not wait for you. Install puts it in.',
  cant:'Its check isn’t in force on this PC, so risky commands don’t wait for you.',
  unknown:'For when you’re out. Click Away in the header to end it.'};
function awayWords(){ const a=(typeof IB!=='undefined'&&IB.away)||{}, g=a.guard===true?'yes':a.guard===false?(a.can_install===true?'no':'cant'):'unknown';
  const set=(el,k,v)=>{ if(el && el[k]!==v) el[k]=v; };                        // written only on a change: this runs with every poll
  set($('awayFoot'),'textContent',g==='cant'&&a.on&&a.text?String(a.text).trim():AWAY_FOOT[g]);
  set($('stAway'),'title',(a.on&&a.text?String(a.text).trim():'Away mode is on.')+' Click to turn it off.');
  const b=awayFixBtn(); if(b && !b.disabled) set(b,'hidden',g!=='no'); }
function awayFixBtn(){ let b=$('awayFix'); const t=$('t-away'), row=t&&t.closest('.sw'); if(b||!row) return b;
  b=document.createElement('button'); b.type='button'; b.className='prev awayfix'; b.id='awayFix'; b.textContent='Install'; b.hidden=true;
  b.setAttribute('aria-label','Install away mode’s check'); b.setAttribute('aria-describedby','awayFixNote'); b.onclick=awayInstall;
  const n=document.createElement('small'); n.className='fieldnote'; n.id='awayFixNote'; n.setAttribute('role','status');
  row.classList.add('awayrow'); t.before(b); row.append(n); return b; }
async function awayInstall(){ const b=$('awayFix'), n=$('awayFixNote'); if(b.disabled) return; b.disabled=true; b.textContent='Installing…'; n.textContent='';
  const r=await Promise.race([setupApi('/setup/fix',{id:'away_guard'}), new Promise(res=>setTimeout(()=>res({ok:false, text:'No answer after a minute.'}),60000))]);
  n.textContent=r&&r._missing?'This needs a newer Luke server.':String((r&&(r.text||r.error))||'That didn’t work.'); n.className='fieldnote '+(r&&r.ok?'ok':'bad');
  try{ await inboxPoll(); }catch(e){}                                          // whether it is really there is the server's to say
  b.disabled=false; b.textContent='Install'; awayWords(); }
{ const base=statusArea; statusArea=function(){ const r=base.apply(this, arguments); try{ awayWords(); }catch(e){} return r; }; }
// here: pressed in Settings, where the switch and the line under it already say so.
async function awayToggle(here){ const on=!!(IB.away&&IB.away.on); const r=await termApi('/phonelink/away',{on:!on}).catch(()=>null), ok=!!(r&&typeof r.on==='boolean');
  if(ok){ IB.away={...(IB.away||{}), on:r.on, guard:r.guard, can_install:r.can_install, text:r.text||''}; statusArea(); try{ pulse($('stAway')); }catch(e){} }
  if(!ok||!here) showToast(!ok?'That didn’t go through.':r.text||(r.on?'Away mode is on.':'Away mode is off.'), ok&&!r.on?'good':'warn'); try{ inboxPoll(); }catch(e){} }

window.addEventListener('load', ()=>{ try{ awayWords(); }catch(e){} try{ pcFixInit(); }catch(e){ console.warn('LUKE fixes:',e); } });
