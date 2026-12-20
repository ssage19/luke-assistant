"""Patch interface\\ui\\index.html: the WORK IN PROGRESS row, the context lines and the spoken line carry every open
question of a project. The original is in orig\\index.html beside this file."""
import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
import sys
from pathlib import Path

F = Path(r"D:\LUKE\interface\ui\index.html")
raw = F.read_bytes()
s = raw.decode("utf-8")
if "nyAsked" in s:
    sys.exit("already patched")


def once(text, old, new):
    assert text.count(old) == 1, (text.count(old), old[:90])
    return text.replace(old, new)


# ---------------------------------------------------------------- style: a short numbered list in the question's own style
s = once(s, "  .prow.hasq:not(.open) .pstand{display:none}\n",
         "  .pq.multi{display:block; overflow:visible; -webkit-line-clamp:unset}\n"
         "  .pqi{display:flex; align-items:baseline; gap:7px} .pqi+.pqi{margin-top:5px}\n"
         "  .pqn{flex:none; min-width:10px; font:600 10px var(--mono); color:var(--warn)}\n"
         "  .pqt{flex:1; min-width:0; display:-webkit-box; -webkit-box-orient:vertical; -webkit-line-clamp:2; overflow:hidden; overflow-wrap:anywhere}\n"
         "  .prow.open .pqt{display:block; -webkit-line-clamp:unset}\n"
         "  .prow.hasq:not(.open) .pstand{display:none}\n")

# ---------------------------------------------------------------- the row
s = once(s, "function fillRow(el,p){ const q=(p.state==='needs_you'&&p.question)||'';\n  const cls='prow '+p.state+(q?' hasq':'')",
         "// Everything a project is asking, in the order asked. An entry from before there could be several has only `question`.\n"
         "const qsOf=p=>{ if(!p||p.state!=='needs_you') return []; const a=(Array.isArray(p.questions)?p.questions:[]).map(q=>String(q||'').trim()).filter(Boolean);\n"
         "  return (a.length?a:[String(p.question||'').trim()].filter(Boolean)).slice(0,6); };\n"
         "// One question is the plain line it always was; several are a short numbered list. Plain text only, touched only when it differs.\n"
         "function fillQ(el,qs){ const k=qs.join('\\n'); if(el._k===k) return; el._k=k;\n"
         "  if(qs.length<2){ el.classList.remove('multi'); el.textContent=qs[0]||''; return; }\n"
         "  el.classList.add('multi'); el.textContent='';\n"
         "  qs.forEach((q,i)=>{ const d=document.createElement('div'), n=document.createElement('span'), t=document.createElement('span');\n"
         "    d.className='pqi'; n.className='pqn'; n.textContent=String(i+1); t.className='pqt'; t.textContent=q; d.append(n,t); el.appendChild(d); }); }\n"
         "function fillRow(el,p){ const qs=qsOf(p), q=qs[0]||'';\n  const cls='prow '+p.state+(q?' hasq':'')")
s = once(s, "  setText(el.querySelector('.pq'), q);\n", "  fillQ(el.querySelector('.pq'), qs);\n")

# ---------------------------------------------------------------- the lines the model is given
s = once(s, """(p.state==='needs_you'&&p.question?` What it is asking the user — "${p.question}"`:'')+'\\n'; }); }""", """asksCtx(p)+'\\n'; }); }""")
s = once(s, """(st==='waiting'&&b.state==='needs_you'&&b.question?` What it is asking the user — "${b.question}"`:'')""", """(st==='waiting'?asksCtx(b):'')""")
s = once(s, "return b?((x.state==='waiting'&&b.state==='needs_you'&&b.question)||b.standing||b.purpose):(x.goal||''); };",
         "const qs=b?qsOf(b):[]; return b?((x.state==='waiting'&&qs.length&&(qs[0]+(qs.length>1?` (+${qs.length-1} more)`:'')))||b.standing||b.purpose):(x.goal||''); };")

# ---------------------------------------------------------------- saying it once
a = s.index("let pendingAnswer=null, paTimer=null, nyFirst=true, nyRetry=null, nySeen=loadSeen();")
b = s.index("function answerRow(bodyEl,p){")
old_block = s[a:b]
for must in ("const nyTold={};", "const LATER_RE=", "const NUM_WORD=", "function loadSeen()", "function saveSeen()", "const nyKey=", "const askVerb=", "function askLine(p)", "function checkNeedsYou()"):
    assert old_block.count(must) == 1, must
later = old_block[old_block.index("const LATER_RE="):old_block.index("const NUM_WORD=")]
ask_verb = old_block[old_block.index("const askVerb="):old_block.index("function askLine(p)")]
load_save = old_block[old_block.index("function loadSeen()"):old_block.index("const nyKey=")]
busy_line = [ln for ln in old_block.split("\n") if ln.lstrip().startswith("if(busy||speaking||ttsBusy||pendingSend")]
wait_line = [ln for ln in old_block.split("\n") if ln.lstrip().startswith("if(tell.some(p=>!p.summarised")]
assert len(busy_line) == 1 and len(wait_line) == 1

new_block = (
    "let pendingAnswer=null, paTimer=null, nyFirst=true, nyRetry=null, nySeen=loadSeen(), nyAsked=loadAsked(), nyV2=false;\n"
    "try{ nyV2=localStorage.getItem('luke.needsV')==='2'; }catch(e){}\n"
    + later +
    "const NUM_WORD=['No','One','Two','Three','Four','Five','Six','Seven','Eight','Nine'];\n"
    "const numWord=n=>(NUM_WORD[n]||String(n)).toLowerCase();\n"
    + load_save +
    "// What he has told you of (or kept quiet about), by project: which report was asking, and its questions as worded then.\n"
    "function loadAsked(){ try{ const o=JSON.parse(localStorage.getItem('luke.needsAsked')||'{}'), out={}; if(o&&typeof o==='object'&&!Array.isArray(o)) Object.keys(o).forEach(k=>{ const a=o[k];\n"
    "    if(a&&typeof a==='object') out[k]={r:String(a.r||''), turn:String(a.turn||''), qs:(Array.isArray(a.qs)?a.qs:[]).map(String).slice(0,12), t:+a.t||0}; }); return out; }catch(e){ return {}; } }\n"
    "function saveAsked(){ const o={}; Object.keys(nyAsked).sort((a,b)=>nyAsked[b].t-nyAsked[a].t).slice(0,40).forEach(k=>o[k]=nyAsked[k]); nyAsked=o;\n"
    "  try{ localStorage.setItem('luke.needsAsked',JSON.stringify(o)); }catch(e){} }\n"
    "// Once per report. The server names the report that is asking (ask_id), so the same report never speaks twice, however\n"
    "// its questions are worded by the summary and however many of them the summary finds. Without that name: the question.\n"
    "const nyKey=p=>p.id+'|'+(p.ask_id?'r:'+p.ask_id:squash(qsOf(p)[0]||'').slice(0,160));\n"
    "const nyOldKey=p=>p.id+'|'+squash(p.question||'').slice(0,160);      // the key as it was before reports had a name\n"
    "const Q_SMALL=new Set('the and for you your its with that this should shall would could does did are can will may want like have has'.split(' '));\n"
    "const qWords=q=>new Set(String(q||'').toLowerCase().replace(/[^a-z0-9 ]+/g,' ').split(/\\s+/).filter(w=>w.length>2&&!Q_SMALL.has(w)));\n"
    "// The same question in other words: most of the telling words of the shorter one are in the other.\n"
    "function sameQ(a,b){ const A=qWords(a), B=qWords(b); if(!A.size||!B.size) return squash(a)===squash(b); let n=0; A.forEach(w=>{ if(B.has(w)) n++; }); return n/Math.min(A.size,B.size)>=0.6; }\n"
    "// A new report that only asks again what he has already told you of, with no word from you in the session since.\n"
    "function askedBefore(p){ const a=nyAsked[p.id], qs=qsOf(p); return !!(a && a.qs.length && qs.length && p.ask_id && a.r!==p.ask_id && a.turn===String(p.turn||'') && qs.every(q=>a.qs.some(x=>sameQ(q,x)))); }\n"
    + ask_verb +
    "function askLine(p){ const qs=qsOf(p), q=qs[0]||'';\n"
    "  if(qs.length>1) return `${p.name} has ${numWord(qs.length)} questions for you. The first: “${q}”`;\n"
    "  return q?`${p.name} ${askVerb(q)}: “${q}”`:`${p.name} is waiting on you.`; }\n"
    "function checkNeedsYou(){ clearTimeout(nyRetry); if(!board||standby||asleepPage) return;\n"
    "  const first=nyFirst, upgraded=nyV2; nyFirst=false; let dirty=false;\n"
    "  if(!nyV2){ nyV2=true; try{ localStorage.setItem('luke.needsV','2'); }catch(e){} }\n"
    "  // Keep what was said in step with the board: a report still asking keeps every wording its questions have had; a\n"
    "  // project that has moved on (you answered, it went back to work) starts afresh, so its next question is a new one.\n"
    "  board.projects.forEach(p=>{ const a=nyAsked[p.id]; if(!a) return;\n"
    "    if(p.state!=='needs_you'){ if(a.qs.length){ a.qs=[]; dirty=true; } }\n"
    "    else if(a.r && a.r===p.ask_id && a.qs.length){ qsOf(p).forEach(q=>{ q=q.slice(0,200); if(!a.qs.includes(q) && a.qs.length<12){ a.qs.push(q); dirty=true; } }); } });\n"
    "  if(dirty) saveAsked();\n"
    "  const fresh=board.projects.filter(p=>p.state==='needs_you' && !(nyKey(p) in nySeen));\n"
    "  if(!fresh.length) return;\n"
    "  const mark=ps=>{ ps.forEach(p=>{ nySeen[nyKey(p)]=Date.now(); nyAsked[p.id]={r:String(p.ask_id||''), turn:String(p.turn||''), qs:qsOf(p).map(q=>q.slice(0,200)), t:Date.now()}; }); saveSeen(); saveAsked(); };\n"
    "  if(!S.watch){ mark(fresh); return; }                             // the setting is off: note them, say nothing, now or later\n"
    "  // already waiting a good while when this window opened: it is on the board, and that is enough\n"
    "  const old=first?fresh.filter(p=>p.age_s>900):[];\n"
    "  // said before this page knew reports by name (looked at once, the first time this version runs)\n"
    "  const was=upgraded?[]:fresh.filter(p=>!old.includes(p) && p.question && (nyOldKey(p) in nySeen));\n"
    "  // a new report asking the same again\n"
    "  const again=fresh.filter(p=>!old.includes(p) && !was.includes(p) && askedBefore(p));\n"
    "  const quiet=[...old, ...was, ...again]; if(quiet.length) mark(quiet);\n"
    "  const tell=fresh.filter(p=>!quiet.includes(p)); if(!tell.length) return;\n"
    + wait_line[0] + "\n"
    "  // one thing at a time: never over a reply, another question of his, or something you are typing\n"
    + busy_line[0] + "\n"
    "  mark(tell);\n"
    "  const o=tell.slice().sort((a,b)=>b.age_s-a.age_s)[0], qs=qsOf(o), q=qs[0]||'';\n"
    "  const line=tell.length>1 ? `${NUM_WORD[tell.length]||tell.length} projects are waiting on you. The oldest is ${o.name}${qs.length>1?`, with ${numWord(qs.length)} questions. The first: “${q}”`:q?(askVerb(q)==='is asking'?', asking: “':': “')+q+'”':'.'}` : askLine(o);\n"
    "  const bodyEl=localReply('',line,true); holdAnswer(o, 20000, answerRow(bodyEl,o), false); }\n"
)
s = s[:a] + new_block + s[b:]

# ---------------------------------------------------------------- ANSWER: one message to that project
s = once(s, "  localReply('',`What would you like me to tell ${p.name}?`); holdAnswer(p, 60000, null, true); $('in').focus(); }",
         "  const n=qsOf(p).length;                                         // several questions: one answer, to that project\n"
         "  localReply('',n>1?`What would you like me to tell ${p.name} about its ${numWord(n)} questions?`:`What would you like me to tell ${p.name}?`); holdAnswer(p, 60000, null, true); $('in').focus(); }")

# the helper for the context lines, beside the board code
s = once(s, "function rowActions(p){ if(p.chan) return ['tell'];",
         "// For the model: one question as it always was, several as a numbered run.\n"
         "const asksCtx=p=>{ const qs=qsOf(p); return !qs.length?'':qs.length===1?` What it is asking the user — \"${qs[0]}\"`:` What it is asking the user (${qs.length} questions) — `+qs.map((q,i)=>`${i+1}. \"${q}\"`).join(' '); };\n"
         "function rowActions(p){ if(p.chan) return ['tell'];")
s = once(s, "// When a project newly needs you he says so once, in one line, with the question the board was given (the model is\n",
         "// When a project newly needs you he says so once, in one line, with the question the board was given, or with how\n"
         "// many it has and the first of them; the rest are on the board (the model is\n")

out = s.encode("utf-8")
F.write_bytes(out)
print("patched", len(raw), "->", len(out))
