// ---------- live context: what Luke can see of the machine and the active sessions ----------
function liveContext(slim){
  const s=window.__stats, d=window.__sessions; if(!slim&&!s&&!d&&!board) return '';
  let c=slim?'':'[LIVE SYSTEM CONTEXT — read from this machine just now. Real data you can see and discuss.]\n';
  if(!slim){ const now=new Date(); c+=`Now: ${now.toLocaleDateString([], {weekday:'long',day:'numeric',month:'long',year:'numeric'})}, ${hm(now)} by this PC’s clock.\n`; }
  if(s){ const g=s.gpu||{};
    if(s.reasons&&s.reasons.length) c+=`ATTENTION: ${s.reasons.join(', ')}. If the user asks how the machine is doing, say this first and plainly.\n`;
    c+=`Host: CPU ${s.cpu}% · RAM ${s.ram?.used_gb}/${s.ram?.total_gb} GB (${Math.round(s.ram?.pct)}% full) · GPU ${g.util}% at ${g.temp}°C · VRAM ${g.vram_used!=null?(g.vram_used/1024).toFixed(1):'?'}/${g.vram_total!=null?(g.vram_total/1024).toFixed(1):'?'} GB · load state ${s.state}${s.reasons?.length?' ('+s.reasons.join(', ')+')':''}. Disks free: ${(s.disks||[]).map(x=>x.drive+': '+x.free_gb+'GB').join(', ')}.\n`; }
  // The board says more than a session's raw last words: what each project is for, where it stands, what it is asking.
  const bp=(board&&board.projects&&board.projects.length)?board.projects:null, el=Math.round((Date.now()-boardAt)/1000);
  if(bp&&!slim){ c+='The user’s projects, read from their Claude Code sessions just now, most recently active first. NEEDS YOU means it has asked the user something and is waiting for the answer; RUNNING means it is working right now; DONE means it finished what it was asked and is not waiting; STALLED means it has gone quiet partway through: it may have stopped, or be on a long job, or be waiting on the user in its own window; say only that.\n';
    bp.forEach(p=>{ c+=`- ${p.name} [${BOARD_LAB[p.state]||p.state}, last moved ${ago(Math.max(0,p.age_s+el))}${isLinked(p)?', linked to you':''}]`+(p.purpose?` What it is for — "${p.purpose}"`:'')+(p.standing?` Where it stands — "${p.standing}"`:'')+asksCtx(p)+'\n'; }); }
  const rest=((d&&d.sessions)||[]).filter(x=>!(bp&&bp.some(p=>squash(p.name)===squash(baseName(x.project)))));
  if(rest.length&&!slim){ c+=bp?'Also working right now:\n':'Active Claude Code sessions right now:\n';
    rest.forEach(x=>{ c+=`- ${baseName(x.project)}${x.subagent?' (subagent)':''}:`+asksLine(x)+(x.last?` Its latest report — "${x.last.text}"`:'')+'\n'; }); }
  else if(d&&!bp&&!slim) c+='No Claude Code sessions are active right now.\n';
  if(false) c+=`You are answering in ${modeState.label} mode (model: ${modeState.name}). The user changes it with the control at the top, or by saying "Luke, fast mode", "deep mode" or "Claude mode". Mention this only if asked.\n`;
  c+='When asked about sessions, give a brief HIGH-LEVEL status: what each one is trying to achieve and whether it needs the user. No memory sizes, IDs or byte counts unless asked. Mention machine numbers only when the question is about the machine.\n';
  if(!slim) c+='Sessions linked to you right now, which you can pass a message to with the tell action: '+(channels.length?channels.map(x=>x.name).join(', '):'none')+'. A tell to a project that is not linked opens its conversation by itself and then hands the message over: write only the tell, and never open or reopen a project yourself in order to tell it something.\n';
  c+=factsText();
  c+=alertsCtx(); if(liveFocus()) c+=`The project in focus: ${focusP.name}. The user has been talking about it, so “it” or “the session” usually means it; name it when you act on it.\n`;
  if(allowed.length) c+='Folders the user has allowed you to read files from (read-only): '+allowed.join('; ')+'.\n';
  try{ c+=settingsCtx(); }catch(e){}                                  // what he may change for them (33-settings-voice.js)
  c+='You cannot run commands, change anything or browse the web. You have read a file ONLY if its text appears in a FILE CONTENTS block in this conversation, and you have looked inside a project’s folder (its commits and changed files) ONLY if a PROJECT FILES block is in this message. The user can ask you to read a named file inside a folder they have allowed. Never claim to have looked at, opened, found or run anything you were not shown.';
  return c;
}
// What the user has been asking a session for, oldest first, and the short reply they gave it last if that is all it was.
function asksLine(x){ const a=(x.asks&&x.asks.length)?x.asks:(x.goal?[x.goal]:[]);
  return (a.length?` what the user has asked of it lately, oldest first — ${a.map(t=>'"'+t+'"').join(' / ')}.`:'')+(x.latest&&!a.includes(x.latest)?` Their most recent word to it — "${x.latest}".`:''); }
function detailText(name,d){ if(!d||!d.messages||!d.messages.length) return '';
  const when=d.age_s>120?` Its most recent Claude session was last active ${ago(d.age_s)} — it is NOT running now.`:'';
  return `[WHAT WAS SAID in the "${name}" project's Claude session, most recent last.${when} This is all you know about it — describe its goal and progress at a high level from this only.]\n`+d.messages.map(m=>`${m.role.toUpperCase()}: ${m.text}`).join('\n'); }
async function fetchDetail(id,name){ try{ return detailText(name, await (await fetch('/session_detail?id='+encodeURIComponent(id))).json()); }catch(e){ return ''; } }
async function askSession(s){ if(!modelUp || (busy&&!greeting)) return; const name=baseName(s.project);
  send(`Give me a high-level status of ${name} — its goal, where it stands, and whether it needs me.`, await fetchDetail(s.id,name), false, {auto:true}); }
// If a prompt names a project — running or not — pull what was last said there, so the answer is real.
let projects=[];
async function loadProjects(){ try{ projects=(await (await fetch('/projects')).json()).projects||[]; }catch(e){} setTimeout(loadProjects,120000); }
async function sessionMention(text){ const d=window.__sessions;
  for(const s of (d&&d.sessions)||[]){ const name=baseName(s.project); if(mentions(text,name)) return await fetchDetail(s.id,name); }
  for(const p of projects.slice().sort((a,b)=>b.name.length-a.name.length)){ if(mentions(text,p.name)) return await fetchDetail(p.id,p.name); }
  return ''; }
// Folder verification: when you mention a folder, the server checks what really exists BEFORE he answers.
const FS_RE=/\b(director(?:y|ies)|folders?|repos?|repository|drive|path|files?)\b|[A-Za-z]:[\\/]|(?:^|[\s"'(])~?\/[^\s\/]/i;   // a drive, or /… and ~/… (Linux, macOS)
function fsDesc(x){ return x.count!=null ? ` It holds ${x.count} items${x.changed_s!=null?', last changed '+ago(x.changed_s):''}; directly inside: ${x.items.join(', ')}.` : ''; }
function fsBlock(d){ if(!d) return '';
  let c='[FOLDER CHECK — run on this PC just now. This is your ONLY knowledge of which folders exist.]\n';
  (d.paths||[]).forEach(x=>{ c+= x.exists ? `The path ${x.path} exists.${fsDesc(x)}\n` : `The path ${x.path} does NOT exist.\n`; });
  if((d.matches||[]).length){ c+='Real folders whose names match words in the request:\n';
    d.matches.forEach(m=>{ c+=`- ${m.path} ${m.exact?'(its whole name matched)':'(only partly matched, on: '+m.matched.join(', ')+')'}.${fsDesc(m)}\n`; }); }
  else if(!(d.paths||[]).length) c+='No folder on this PC matches the name in the request.\n';
  c+='Rules: talk only about folders listed above. If the user’s wording is not the exact name of a real folder, do NOT play along — name the real folder you think they mean and ask them to confirm. If nothing matches, say you cannot find it and ask for the exact name. This check shows names only. You know what a file says only when a FILE CONTENTS block is present; without one, say you have not read it. Never offer to search or run anything.';
  return c; }
async function fsCheck(text){ try{ return fsBlock(await (await fetch('/fs_check?q='+encodeURIComponent(text))).json()); }catch(e){ return ''; } }
