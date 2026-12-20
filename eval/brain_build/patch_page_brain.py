"""Luke's brain on the page (2026-12-16). Built on top of the take-charge page:
    python patch_page_brain.py            -> runs eval\\takecharge_build\\patch_page.py (build only), then out\\index.html here
    python patch_page_brain.py install    -> also copies it over interface\\ui\\index.html
Changes (S.brain, on unless set to false in luke.settings: the old path stays whole behind it):
  1. Claude decides. localCommand keeps only what is instant and unmistakable (taking something down, sleep, carry on,
     voice on/off, a plain yes or no to his own open question, the briefing, focus, pop-outs). A reply to his question
     in other words goes to Claude with YOUR OPEN QUESTION in view; tell / open / remember / forget / go to / allow and
     deny patterns are no longer matched by the page.
  2. The context comes from the server (/brain/context: projects, what each session in his window shows, prompts with
     their choices, the user's names for projects); the page adds the machine, what he opened and sent, the focus,
     alerts, allowed folders and his open question.
  3. New actions: answer (a prompt in his window), go, end, away, alias, confirm, cancel. Over his voice, answer / end /
     away ask once (as a tell does). Any other action drops a question of his that is still open.
  4. Claude only: no mode switch (the server sends no modes); "Luke, deep mode" is no longer a command.
  5. Every turn is written to logs\\turns.jsonl through /brain/turn (local only), for the friction report.
  6. Settings > "What he has learned": the user's names for projects and his notes, each with a remove control.
"""
import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TC = Path(r"D:\LUKE\eval\takecharge_build")
DST = Path(r"D:\LUKE\interface\ui\index.html")
OUT = HERE / "out" / "index.html"
subprocess.run([sys.executable, str(TC / "patch_page.py")], check=True)
raw = (TC / "out" / "index.html").read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def rep(old, new, n=1):
    global s
    c = s.count(old)
    if c != n:
        raise SystemExit(f"expected {n}, found {c}: {old[:90]!r}")
    s = s.replace(old, new)


# ---- settings: brain on by default
rep("length:'brief', askSend:false,", "length:'brief', askSend:false, brain:true,")

# ---- 1. localCommand: the instant set only
rep("""    showToast('Left unsent: “'+quote(pf.text)+'”','warn'); }
  if(await termVoice(text, tidy)) return true;""",
    """    showToast('Left unsent: “'+quote(pf.text)+'”','warn'); }
  const BR=S.brain!==false;
  if(BR && openQ() && !plainAnswer(text) && !SLEEP_RE.test(text)) return false;   // brain: a reply in other words is read by Claude against his question
  if(await termVoice(text, tidy)) return true;""")
rep("  if(GIVE_RE.test(text) && !/\\?\\s*$/.test(text) && !CANCEL_RE.test(text)){",
    "  if(S.brain===false && GIVE_RE.test(text) && !/\\?\\s*$/.test(text) && !CANCEL_RE.test(text)){")
rep("  if((m=text.match(TERM_PERM_RE))){", "  if(S.brain===false && (m=text.match(TERM_PERM_RE))){")
rep("  if((m=text.match(TERM_GO_RE))){", "  if(S.brain===false && (m=text.match(TERM_GO_RE))){")
rep("  if((m=text.match(TELL_IT_RE)) && liveFocus()){", "  if(!BR && (m=text.match(TELL_IT_RE)) && liveFocus()){")
rep("  if(TELL_RE.test(text) && await tellCommand(text)){", "  if(!BR && TELL_RE.test(text) && await tellCommand(text)){")
rep("  if((START_RE.test(text)||RESUME_RE.test(text)) && await startCommand(text)){",
    "  if(!BR && (START_RE.test(text)||RESUME_RE.test(text)) && await startCommand(text)){")
rep("  if((m=text.match(REMEMBER_RE)) && !/^(?:when|", "  if(!BR && (m=text.match(REMEMBER_RE)) && !/^(?:when|")
rep("  if((m=text.match(FORGET_RE))){ tidy(); const d=await postNote({forget_match:m[1]});",
    "  if(!BR && (m=text.match(FORGET_RE))){ tidy(); const d=await postNote({forget_match:m[1]});")

# ---- his open question, for Claude; a plain answer to it; synthetic yes/no for confirm/cancel
rep("const mayGoStraight=inf=>", r"""// ---------- brain (2026-12-16) ----------
// His own question that is still waiting: shown to Claude as YOUR OPEN QUESTION (the words he last said, which held it).
function openQ(){ if(!(pendingSend||pendingStart||pendingAccess||pendingPick||pendingDo||pendingAskOff||(TERM&&(TERM.perm||TERM.copy)))) return '';
  const a=[...history].reverse().find(m=>m.role==='assistant'); return a?String(a.content).slice(0,400):'(a yes-or-no question)'; }
function plainAnswer(t){ t=String(t||'').trim();
  return CANCEL_RE.test(t) || sendYes(t, pendingSend) || says(YES_RE,t) || says(START_YES,t) || (!!pendingPick && pickIndex(t,pendingPick.cands)>=0); }
function dropOpen(){ pendingSend=null; pendingStart=null; pendingAccess=null; pendingPick=null; pendingDo=null; pendingAskOff=null; if(TERM){ TERM.perm=null; TERM.copy=null; } closeRows(); }
let synthTurn=false;
async function brainContext(text){
  const q=openQ(), ql=q?`YOUR OPEN QUESTION, still waiting for their answer: “${q}” If this turn answers it, write [[do: confirm]] or [[do: cancel]].\n`:'';
  if(S.brain===false) return liveContext()+ql;
  try{ const d=await Promise.race([termApi('/brain/context?said='+encodeURIComponent(String(text||'').slice(0,300))), new Promise((_,j)=>setTimeout(()=>j(new Error('slow')),5000))]);
    if(d&&d.text) return d.text+liveContext(true)+ql; }catch(e){ console.warn('LUKE brain context:', e&&e.message); }
  return liveContext()+ql; }
function brainLog(o){ try{ termApi('/brain/turn', o).catch(()=>{}); }catch(e){} }
async function brainAct(verb, args){ const r=await termApi('/brain/act',{verb, args}).catch(()=>null); return r||{ok:false, text:'I’m sorry, my server didn’t answer.'}; }
// "go to X": its tab in front, opened first if it is not open (the old TERM_GO_RE branch, now an action).
async function termGo(name, text){ const n=namedProject(name); if(!n||n.many) return false;
  const have=TERM.rows.find(r=>r.alive&&(n.folder?sameFolder(r.folder,n.folder):squash(r.name)===squash(n.name)));
  if(have){ termFold(false); if(TERM.active===have.id) termSince(have.id,{voice:true, text}); else termActivate(have.id,{focus:true, voice:true, text}); return true; }
  const folder=n.folder||folderOfName(n.name); if(!folder) return false;
  const row=((board&&board.projects)||[]).find(p=>sameFolder(p.folder,folder));
  await termOpen({name:n.name, folder, sid:row&&row.sid||''},{focus:true, voice:true, text}); if(TERM.copy) TERM.copy.voice=true; return true; }
async function brainMemory(){ const el=$('brainMem'); if(!el) return; let d=null; try{ d=await termApi('/brain/memory'); }catch(e){}
  if(!d){ el.innerHTML='<div class="listempty">Not available right now.</div>'; return; }
  const rows=[...(d.aliases||[]).map(a=>`<div class="listrow"><span>“${esc(a.words)}” means ${esc(a.project)}</span><b data-k="alias" data-v="${esc(a.words)}" title="Forget this">✕</b></div>`),
    ...(d.notes||[]).map(n=>`<div class="listrow"><span>${esc(n)}</span><b data-k="note" data-v="${esc(n)}" title="Forget this note">✕</b></div>`)];
  el.innerHTML=rows.length?rows.join(''):'<div class="listempty">Nothing yet. He learns your names for projects and keeps notes you ask him to.</div>';
  const fr=d.friction, n2=fr?Object.values(fr.by_kind||{}).reduce((a,b)=>a+b,0):0;
  if(fr&&fr.turns) el.insertAdjacentHTML('beforeend', `<div class="listempty">This week: ${fr.turns} turns, ${n2} of them needed a second try.</div>`);
  el.querySelectorAll('b[data-k]').forEach(b=>b.onclick=async()=>{ if(b.dataset.k==='alias') await termApi('/brain/forget',{kind:'alias', key:b.dataset.v}).catch(()=>null);
    else await postNote({forget_match:b.dataset.v}); brainMemory(); }); }
const mayGoStraight=inf=>""")

# synthetic yes/no (confirm/cancel): the user's own words are already on screen
rep("function localReply(userText, reply, unasked, spokenAs){ if(busy||speaking||ttsBusy) stop(); cutOff=''; dropCarryOn();\n  if(userText){",
    "function localReply(userText, reply, unasked, spokenAs){ if(busy||speaking||ttsBusy) stop(); cutOff=''; dropCarryOn();\n  if(userText && !synthTurn){")
rep("function showUser(text){ if(!text) return;", "function showUser(text){ if(!text||synthTurn) return;")

# ---- 2. the context: the server's picture + the page's own parts
rep("function liveContext(){\n  const s=window.__stats, d=window.__sessions; if(!s&&!d&&!board) return '';\n  let c='[LIVE SYSTEM CONTEXT — read from this machine just now. Real data you can see and discuss.]\\n';\n  {",
    "function liveContext(slim){\n  const s=window.__stats, d=window.__sessions; if(!slim&&!s&&!d&&!board) return '';\n  let c=slim?'':'[LIVE SYSTEM CONTEXT — read from this machine just now. Real data you can see and discuss.]\\n';\n  if(!slim){")
rep("  if(bp){ c+='The user’s projects, read from their Claude Code sessions just now,", "  if(bp&&!slim){ c+='The user’s projects, read from their Claude Code sessions just now,")
rep("  if(rest.length){ c+=bp?'Also working right now:\\n'", "  if(rest.length&&!slim){ c+=bp?'Also working right now:\\n'")
rep("  else if(d&&!bp) c+='No Claude Code sessions are active right now.\\n';", "  else if(d&&!bp&&!slim) c+='No Claude Code sessions are active right now.\\n';")
rep("  if(modeState&&modeState.label) c+=`You are answering in", "  if(false) c+=`You are answering in")
rep("  c+='Sessions linked to you right now, which you can pass a message to with the tell action: '",
    "  if(!slim) c+='Sessions linked to you right now, which you can pass a message to with the tell action: '")
rep("  const ctxBlock=[liveContext(), extra, lengthNote()].filter(Boolean).join('\\n\\n');",
    "  const ctxBlock=[await brainContext(text), extra, lengthNote()].filter(Boolean).join('\\n\\n');\n  if(my!==runId) return;")

# ---- 4. Claude only
rep("  const mm=CFG.modes && text.match(MODE_RE);", "  const mm=!!(CFG.modes&&CFG.modes.length) && text.match(MODE_RE);")
rep("(said===null && !!(CFG&&CFG.modes) && MODE_RE.test(body))", "(said===null && !!(CFG&&CFG.modes&&CFG.modes.length) && MODE_RE.test(body))")
rep("'The model isn’t running — choose a mode at the top to start it.'", "'Claude isn’t ready — one moment, or check that Claude Code is signed in on this PC.'")
rep('  <div class="sw"><span>Model reasoning, FAST and DEEP (slower, deeper)</span><div class="toggle" id="t-think"></div></div>',
    '  <div class="sw" style="display:none"><span>Model reasoning, FAST and DEEP (slower, deeper)</span><div class="toggle" id="t-think"></div></div>\n'
    '  <div class="set" id="brainSet"><label>What he has learned</label><div id="brainMem" class="vlist"></div></div>')

# ---- 5. the record of turns
rep("  if(extra===undefined && !opts && await localCommand(text)) return;",
    "  if(extra===undefined && !opts && await localCommand(text)){ brainLog({said:text, heard:(voiceTurn&&voiceTurn.raw)||'', local:'command', voice:!!viaVoice, barge:!!(turnInfo&&turnInfo.barge)}); return; }")
rep("  if(!(opts&&opts.auto)) runActions(acts, text, !!acc, r.stopped||r.failed?'':acc, myInfo);      // only on a turn you worded yourself",
    "  if(!(opts&&opts.auto)) brainLog({said:text, heard:(voiceTurn&&voiceTurn.raw)||'', reply:acc, actions:acts, voice:!!viaVoice, barge:!!(myInfo&&myInfo.barge), ms:Math.round(((r.tFirst||r.t0)-r.t0))});\n"
    "  if(!(opts&&opts.auto)) runActions(acts, text, !!acc, r.stopped||r.failed?'':acc, myInfo);      // only on a turn you worded yourself")

# ---- 3. the actions
rep("  for(const a of acts){ const g=DO_GATE[a.verb], x=a.args, opens=a.verb==='start_session'||a.verb==='resume_session';\n    if(opens && telling) continue;                               // the tell opens what it needs, once, and takes the message with it\n    if(!g || !g.test(said||'')){",
    "  const BR=S.brain!==false;\n"
    "  if(BR && acts.some(a=>!['confirm','cancel'].includes(a.verb)) && openQ() && !acts.some(a=>['confirm','cancel'].includes(a.verb))) dropOpen();   // a new instruction supersedes his question\n"
    "  for(const a of acts){ const g=DO_GATE[a.verb], x=a.args, opens=a.verb==='start_session'||a.verb==='resume_session';\n    if(opens && telling) continue;                               // the tell opens what it needs, once, and takes the message with it\n"
    "    if(BR && BRAIN_VERBS.has(a.verb)){ if(await brainVerb(a, said, info, spoke)) { did=true; done.add(a.verb); } continue; }\n"
    "    if(BR ? !g : (!g || !g.test(said||''))){")
rep("// How long his answers are. It rides with every question,",
    r"""const BRAIN_VERBS=new Set(['answer','go','end','away','alias','confirm','cancel']);
// The brain's own verbs. Over his voice (said while he talked, without his name) answer / end / away ask once, as a tell does.
async function brainVerb(a, said, info, spoke){ const x=a.args||[], barge=!!(info&&info.barge);
  if(a.verb==='confirm'||a.verb==='cancel'){
    if(!openQ()) return false;
    if(barge && a.verb==='confirm'){ await whenQuiet(8000); localReply('','I was still talking. Say yes again and I’ll do it.'); return true; }
    synthTurn=true; try{ await localCommand(a.verb==='confirm'?'yes':'no'); } finally{ synthTurn=false; } return true; }
  if(a.verb==='go'){ if(!x[0]) return false; if(!(await termGo(x[0], ''))){ await whenQuiet(8000); localReply('',`I couldn’t find ${x[0]} to show it.`); } return true; }
  if(a.verb==='alias'){ if(x.length<2) return false; const r=await brainAct('alias', x); if(r.ok) showToast(`Got it: “${x[0]}” means ${x[1]}.`,'good'); return !!r.ok; }
  if(barge && DO_ASK[a.verb]){ await whenQuiet(8000); askDo(a.verb, x, ''); return true; }
  const r=await brainAct(a.verb, x); await whenQuiet(8000); if(r.text) localReply('', r.text);
  if(a.verb==='answer'||a.verb==='end'){ try{ $('termCards')._k=''; termRefresh(); }catch(e){} }
  return !!r.ok; }
// How long his answers are. It rides with every question,""")
# the brain's questions for answer / end / away over his voice: added once DO_ASK exists
rep("function askDo(verb, args, userText, lead){ const q=DO_ASK[verb]; if(!q) return false;",
    "DO_ASK.answer=a=>`Answer ${a[0]||'its'} prompt with “${a[1]||''}”?`; DO_ASK.end=a=>`Close ${a[0]||'that'} session?`;\n"
    "DO_ASK.away=a=>/^on$/i.test(a[0]||'')?'Switch away mode on?':'Switch away mode off?';\n"
    "function askDo(verb, args, userText, lead){ const q=DO_ASK[verb]; if(!q) return false;")
# a confirmed answer/end/away from his own question (askDo -> doNow)
rep("async function doNow(pd, yesText){ const x=pd.args||[];",
    "async function doNow(pd, yesText){ const x=pd.args||[];\n"
    "  if(pd.verb==='answer'||pd.verb==='end'||pd.verb==='away'){ const r=await brainAct(pd.verb, x); localReply(yesText, r.text||'Done.'); return; }")

# Settings: fill "What he has learned" when Settings opens
rep("async function loadVocab(){", "setTimeout(()=>{ try{ brainMemory(); }catch(e){} }, 3000);\nasync function loadVocab(){ try{ brainMemory(); }catch(e){}")

out = s.replace("\n", "\r\n") if crlf else s
OUT.parent.mkdir(exist_ok=True)
OUT.write_bytes(out.encode("utf-8"))
m = re.findall(r"<script>(.*?)</script>", s, re.S)
(HERE / "out" / "page_script.js").write_text(max(m, key=len), encoding="utf-8")
print("built", OUT, len(out))
if len(sys.argv) > 1 and sys.argv[1] == "install":
    shutil.copyfile(OUT, DST)
    print("installed")
