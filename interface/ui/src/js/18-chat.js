// ---------- chat ----------
let currentAbort=null, runId=0, greeting=false, lastTurn=null;
// Takes back the last prompt (and its unfinished reply) so it can be re-sent with what you added.
function retract(turn){ const h=history[history.length-1]; if(h && h.role==='user' && h.content===turn.text){ history.pop(); saveHistory(); }
  try{ turn.userEl.remove(); turn.botEl.remove(); }catch(_){} }
function atBottom(){ const l=$('log'); return l.scrollHeight-l.scrollTop-l.clientHeight < 90; }
function updateStop(){ $('stopBtn').classList.toggle('show', busy || speaking || ttsBusy); }
// He was cut off by a short sound that was not a request (a word to someone else in the room): what he had not yet said
// is kept for ten seconds behind one small control. Nothing is said about it, and a real turn clears it.
let cutOff='', cutTimer=null;
function keepCut(){ cutOff=''; if(!(speaking||ttsBusy)) return;
  const rest=[nowSaying.text].concat(ttsQueue.filter(q=>q.gen===ttsGen).map(q=>q.text)).filter(Boolean).join(' ').trim(); if(rest.length>=12){ cutOff=rest; cutAt=Date.now(); } }
function dropCarryOn(){ clearTimeout(cutTimer); const b=$('carryOn'); if(b) b.remove(); }
function offerCarryOn(){ dropCarryOn(); if(!cutOff) return; const b=document.createElement('span'); b.id='carryOn'; b.className='askbtn'; b.textContent='Carry On';
  b.title='He says the rest of what he was saying'; b.style.cssText='display:inline-block;padding:5px 10px;margin:0 0 6px;font-size:10px';
  b.onclick=()=>{ const t=cutOff; cutOff=''; dropCarryOn(); if(t && !busy && !speaking && !ttsBusy){ followUntil=0; replied=true; if(S.voiceOn) speak(t); updateMic(); } };
  $('heard').after(b); try{ b.style.marginLeft=Math.max(0,$('heard').offsetLeft-b.offsetLeft)+'px'; }catch(_){} cutTimer=setTimeout(dropCarryOn,10000); }
function stop(){ if(currentAbort){ try{currentAbort.abort()}catch(_){} } ttsReset();
  busy=false; greeting=false; replied=false; followUntil=0; app.classList.remove('thinking'); ttsDone(); }
// How he addresses you: taken from your profile ("Mr. Hale"); "sir" only if there is no profile.
const sir=()=>(CFG&&CFG.profile&&CFG.profile.address)||'';      // no name yet: none (36-onboarding.js asks for one)
function claudeName(id){ const k=Object.keys(CLAUDE_NAMES).find(k=>String(id||'').includes(k)); return k?CLAUDE_NAMES[k]:String(id||'Claude'); }
// The profile goes to a model on this PC, and to Claude when you have chosen to share it ("Share my profile with Claude"
// means Claude: no other service gets it). Any other model is told only how to address you. The server does the same.
function profileGoes(){ const p=provNow();      // null: a server without /setup, which knows only Claude and a model on this PC
  if(p===null ? inClaude() : (p==='claude_code'||p==='anthropic_api')) return !!S.shareProfile;
  return p===null ? !(CFG&&CFG.mode==='api') : !!p && !provLeaves(p); }
function persona(){ let base=(S.sys&&S.sys.trim())?S.sys:(CFG.systemPrompt||'');
  const pr=CFG.profile; if(pr&&pr.text&&!profileGoes()){ if(pr.address) base+='\n\nAddress the user as '+pr.address+', never as "sir", and use the name sparingly.'; }
  else if(pr&&pr.text) base+='\n\n# About the user: their own profile\nThe user wrote the profile below for you. Follow what it says about how to address and assist them. It is background to draw on when relevant, not something to recite.\n\n'+pr.text;
  return notes.length ? base+'\n\n# What you know about the user\nLasting notes: some in the user’s own words ("I" and "my" mean the user), some learned from what they said. Use them naturally; do not recite them unless asked.\n'+notes.map(n=>'- '+n.text).join('\n') : base; }

