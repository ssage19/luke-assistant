// ---------- a look at a project's folder ----------
// Recent commits and changed files, read by the server (read-only, allowed folders only) and laid in front of the
// model for that one turn. The page decides when to look, from your words or the LOOK button; the model cannot ask for it.
const LOOK_FILES=/\b(?:what(?:'s|’s| has| is| have| was| were| did| got)?\b.{0,40}\b(?:changed?|committed|commits?|new in|different)|(?:last|latest|recent|newest)\s+(?:commits?|changes?|work)|commits?|committed|uncommitted|git (?:status|log)|changed files|files? (?:that )?(?:have |has |were |was )?changed)\b/i;
const LOOK_STAND=/\b(?:where (?:does|do|is|are|did)\b.{0,50}\b(?:stand|stands|at|up to|get to|leave off)|how (?:is|are|'s|’s)\b.{0,50}\b(?:going|doing|coming along|looking|getting on)|(?:status|state) of|progress (?:on|in|of|with)|(?:take|have) a look (?:at|in|into)|look (?:at|into|in on|over))\b/i;
let lookDeclined=new Set(); try{ lookDeclined=new Set(JSON.parse(localStorage.getItem('luke.lookDeclined')||'[]')); }catch(e){}
function declineLook(path){ lookDeclined.add(String(path).toLowerCase()); try{ localStorage.setItem('luke.lookDeclined',JSON.stringify([...lookDeclined].slice(-40))); }catch(e){} }
const inAllowed=f=>{ const x=String(f||'').toLowerCase().replace(/[\\/]+$/,''); return !!x && allowed.some(a=>{ const y=a.toLowerCase().replace(/[\\/]+$/,''); return x===y||x.startsWith(y+'\\')||x.startsWith(y+'/'); }); };
// Does the request ask what a project has been doing, and name one? Returns {name, q, files} or null.
function lookTarget(text){ const files=LOOK_FILES.test(text); if(!files && !(LOOK_STAND.test(text) && !STRONG_FILE.test(text))) return null;
  const all=[...((board&&board.projects)||[]).map(p=>({name:p.name, folder:p.folder})), ...projects.map(p=>({name:p.name, folder:p.cwd}))]
    .filter(p=>p.folder && mentions(text,p.name)).sort((a,b)=>b.name.length-a.name.length);
  if(!all.length) return null;
  const top=all[0], folders=new Set(all.filter(c=>squash(c.name)===squash(top.name)).map(c=>c.folder.toLowerCase()));
  return {name:top.name, q:folders.size===1?top.folder:top.name, files}; }      // two folders under one name: the server offers them, it does not choose
async function projectLook(q){ try{ return await (await fetch('/project_look?name='+encodeURIComponent(q))).json(); }catch(e){ return null; } }
function lookProject(p){ if(!modelUp){ showToast('The model isn’t ready yet — one moment.','crit'); return; } if(busy&&!greeting) return;
  send(`What has changed in ${p.name} lately, and what was committed last?`, undefined, false, {look:{name:p.name, q:p.folder||p.name, explicit:true}, auto:true}); }      // auto: the page worded this, not you, so it can start nothing

