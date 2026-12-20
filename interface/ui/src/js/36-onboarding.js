// ---------------------------------------------------------------- Meeting someone new (2026-12-18)
// The first time his window opens with no name in the profile, Luke introduces himself and asks two things: what to call
// you, and how to greet you when you open him (a hello, a hello with a quick rundown of your projects, or nothing).
// The name goes into the profile file (POST /brain/profile -> save_address), the greeting into luke.settings
// (S.greeting: 'rundown' = the daily briefing and a hello, as before; 'hello' = a hello only; 'none' = nothing).
// Both can be changed any time in Settings or by voice ("call me Robin", "just say hello when I open you"); a new name
// said by voice is read back once, because a misheard name would stick.
const ONB={step:'', tries:0};
const hasName=()=>!!(CFG&&CFG.profile&&CFG.profile.address);
const needsIntro=()=>!hasName() && (()=>{ try{ return !localStorage.getItem('luke.onboarded'); }catch(e){ return true; } })();
// "Robin" from "call me Robin", "I'm Robin.", "my name is Dr. Robin Hale", "it's Robin"; '' when it does not look like a name.
function nameFrom(text){ let t=String(text||'').trim().replace(/^luke[,.!]?\s+/i,'');
  t=t.replace(/^(?:(?:you can |just |please )?call me|i'?m|i am|my name(?:'s| is)|it'?s|this is|name'?s|you can say)\s+/i,'');
  if(/\?/.test(t)) return '';                                       // a question back is not a name
  t=t.replace(/[.!,]+$/,'').trim();
  if(!t || t.split(/\s+/).length>4 || t.length>38 || /\d/.test(t)) return '';
  if(/\b(?:hmm+|um+|uh+|er+m?|huh|eh|what|why|how|who|where|when|sorry|pardon|again|repeat|is|are|do|does|the|you|your|me|my|it|this|that|okay|ok|yes|yeah|wait|hold on|nothing)\b/i.test(t)) return '';
  if(/^(?:no|nothing|skip|never ?mind|later|don'?t|none)\b/i.test(t)) return '';
  return t.replace(/\b([a-z])/g,(m,c)=>c.toUpperCase()); }
function greetFrom(text){ const t=String(text||'').toLowerCase();
  if(/\b(?:nothing|none|no greeting|silent|quiet|don'?t greet|no thanks|just open)\b/.test(t)) return 'none';
  if(/\b(?:rundown|run-down|run down|projects?|brief(?:ing)?|summary|update|catch me up|what'?s going on|status)\b/.test(t)) return 'rundown';
  if(/\b(?:hello|hi|hey|short|just|simple|quick hello|plain)\b/.test(t)) return 'hello';
  return ''; }
const GREET_WORDS={rundown:'a hello with a quick rundown of your projects', hello:'just a hello', none:'nothing at all'};
async function saveName(name){ const r=await termApi('/brain/profile',{address:name}).catch(()=>null);
  if(r&&r.ok&&r.profile){ CFG.profile=Object.assign({}, CFG.profile||{}, {address:r.profile.address, file:r.profile.file}); try{ onbRowsSync(); }catch(e){} return true; }
  return false; }
function onboardStart(){ ONB.step='name'; ONB.tries=0;
  localReply('', `Hello, I'm ${CFG.name||'Luke'}. I keep an eye on your Claude Code sessions, pass on what you tell me, and let you know what needs you. What should I call you?`, true); }
// The answers come through here, before anything else (localCommand calls it first).
async function onboardTake(text){
  if(wizVoice(text)) return;                                        // the setup wizard's Hello step takes the answers into its form
  if(ONB.step==='name'){
    const n=nameFrom(text);
    if(!n){ if(++ONB.tries<2){ localReply(text, 'Sorry, I didn’t catch a name. What should I call you?'); return; }
      ONB.step='greet'; localReply(text, 'No problem, I’ll do without one for now. You can tell me any time: just say “call me” and your name. When you open me, how should I greet you: just a hello, a hello with a quick rundown of your projects, or nothing at all?'); return; }
    const ok=await saveName(n); ONB.step='greet'; ONB.tries=0;
    localReply(text, `${ok?`Nice to meet you, ${n}.`:`Nice to meet you, ${n}. I couldn’t save that to your profile, so I may ask again.`} When you open me, how should I greet you: just a hello, a hello with a quick rundown of your projects, or nothing at all?`);
    return; }
  if(ONB.step==='greet'){
    const g=greetFrom(text);
    if(!g && ++ONB.tries<2){ localReply(text, 'Just a hello, a hello with a quick rundown, or nothing at all?'); return; }
    S.greeting=g||'hello'; saveSettings(); try{ onbRowsSync(); }catch(e){}
    ONB.step=''; try{ localStorage.setItem('luke.onboarded','1'); }catch(e){}
    localReply(text, `Done: ${GREET_WORDS[S.greeting]}. You can change either one any time in Settings, or just tell me, like “call me Robin” or “just say hello when I open”. What would you like to start with?`);
  } }
// ---- the two settings, for Settings and for [[do: set | …]] (SET_REG in 33-settings-voice.js knows them as custom)
function onbRowsInit(){ const anchor=$('t-takecharge')||$('t-asksend'); if(!anchor||$('s-address')) return; const row=anchor.closest('.sw'); if(!row) return;
  const nameRow=document.createElement('div'); nameRow.className='set';
  nameRow.innerHTML='<label for="s-address">What I call you</label><input id="s-address" type="text" maxlength="38" autocomplete="off" spellcheck="false"><small class="foot">Used in greetings and replies; saved in your profile on this PC.</small>';
  const greetRow=document.createElement('div'); greetRow.className='set';
  greetRow.innerHTML='<label for="s-greeting">When you open me</label><select id="s-greeting"><option value="rundown">A hello and a quick rundown</option><option value="hello">Just a hello</option><option value="none">Nothing</option></select><small class="foot">How Luke greets you when his window opens.</small>';
  const parent=row.parentElement; parent.insertBefore(nameRow, parent.firstElementChild); nameRow.after(greetRow);
  const inp=$('s-address'); try{ floatField(inp); }catch(e){}
  inp.onchange=async()=>{ const n=nameFrom(inp.value); if(!n){ showToast('That doesn’t look like a name.','warn'); onbRowsSync(); return; }
    showToast(await saveName(n)?`I’ll call you ${n}.`:'I couldn’t save that.', 'good'); };
  $('s-greeting').onchange=e=>{ S.greeting=e.target.value; saveSettings(); showToast(`When you open me: ${GREET_WORDS[S.greeting]}.`,'good'); };
  onbRowsSync(); }
function onbRowsSync(){ const i=$('s-address'); if(i && document.activeElement!==i) i.value=(CFG&&CFG.profile&&CFG.profile.address)||'';
  const g=$('s-greeting'); if(g) g.value=S.greeting||'rundown'; }
window.addEventListener('load', ()=>{ setTimeout(()=>{ try{ onbRowsInit(); }catch(e){ console.warn('LUKE onboarding rows:',e); } }, 50); });
// ---- the reply ceiling (2026-12-18): with Claude it follows the model; the slider is for the local models only
const CLAUDE_CEILING={haiku:8000, sonnet:16000, opus:16000, fable:16000};
function replyCeiling(){ return inClaude() ? (CLAUDE_CEILING[S.claudeModel]||16000) : S.max; }
// Follows the chosen provider where the server has /setup (37-setup-wizard.js); else Claude mode as before.
function localOnlyRows(){ const pv=provNow(), c=pv===null?inClaude():pv!=='local'; ['s-temp','s-max'].forEach(id=>{ const el=$(id), row=el&&el.closest('.set'); if(row) row.hidden=c; }); }
