"""Luke takes charge on the PC too (2026-12-16). Built from backups/index.html.before-takecharge each time:
    python patch_page.py            -> out/index.html (+ out/page_script.js for node --check)
    python patch_page.py install    -> also copies it over interface/ui/index.html
Changes:
  1. "Ask before sending" is off by default, and switched off once for the existing settings (flag luke.takeCharge);
     the Settings toggle still turns it back on.
  2. namesIt(): the user's own words name a project when they say it exactly (mentions), loosely ("YarrowRackPanel",
     "YarrowPanel" for Yarrow Panel; looseName, the server's _loose), or say "it/that/this session" while that project is
     the focus. Used for straight sends and for the model's open/tell actions (runActions namedIt).
  3. A message Claude worded for you goes straight when most of its telling words are yours (closeWords: half of the
     words of four letters or more, or a message of five words or fewer); before, every word had to be yours.
  4. TELL_WORDS also takes "have/get/make … ", proceed, go ahead, continue, carry on, keep going.
  5. A straight send is not read back: "Sent to X."
  6. A project the model names in its own spelling is found loosely (tellCommand's toName lookup).
"""
import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "backups" / "index.html.before-takecharge"
DST = Path(r"D:\LUKE\interface\ui\index.html")
OUT = HERE / "out" / "index.html"
raw = SRC.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def rep(old, new):
    global s
    assert s.count(old) == 1, (old[:90], s.count(old))
    s = s.replace(old, new)


# 1. ask before sending: off
rep("shareProfile:false, length:'brief', askSend:true,", "shareProfile:false, length:'brief', askSend:false,")
rep("let S=loadSettings();\n", """let S=loadSettings();
// He takes charge (2026-12-16, the user's wish): what you tell him to pass on goes without "Send it?". Switched off once
// for settings saved before; the toggle in Settings still turns the question back on.
try{ if(!localStorage.getItem('luke.takeCharge')){ S.askSend=false; localStorage.setItem('luke.settings',JSON.stringify(S)); localStorage.setItem('luke.takeCharge','1'); } }catch(e){}
""")

# 1b. a hands-free answer without his name goes straight too (seen 2026-12-16 08:41: The Anchored's question was read
# out, "You can answer him and tell him to push the forty seven commits" got "Send it?"). Kept: words said over his
# voice (his own question heard back) and words the recogniser had to mend or correct.
# 1d. ... nor words the recogniser mended or a learned correction changed (the user, the same morning: "if he is getting
# a response from me, he should assume it is a direct command"). Only words said over his own voice still ask.
rep("const cleanTurn=t=>!!t && Date.now()-t.t<120000 && !t.fixed && !t.barge && (!t.voice||t.named);",
    "const cleanTurn=t=>!!t && Date.now()-t.t<120000 && !t.barge;      // his name, and mended words, are fine (2026-12-16)")

# 1e. what the model opens or passes on for this turn is done, never asked about first ("Open X?", "X isn't linked to
# me. Open it and send …?"): a question the user asks that the model takes to a session is the user's wish too.
rep("{confirm:!namedIt, askAfter:!OPEN_WORDS.test(said||'')}", "{confirm:false, askAfter:!OPEN_WORDS.test(said||'')}")
rep("{confirm:!namedIt||!(TELL_WORDS.test(said||'')||OPEN_WORDS.test(said||'')), fresh:wantsNew}", "{confirm:false, fresh:wantsNew}")
rep("await startCommand('', blocked, !blockedNew, false, null, {confirm:true, lead:claim?'I spoke too soon: nothing is open yet. ':''}); return; }",
    "await startCommand('', blocked, !blockedNew, false, null, {confirm:false}); return; }")

# 1f. he reports back: a session's answer to what you sent is said in a line or two, not "X has answered."
rep("  sayWhenFree(`${rw.name} has answered.`); }",
    """  (async()=>{ let g=null; try{ g=await termApi('/phonelink/gist?folder='+encodeURIComponent(row.folder||rw.folder||'')+'&sid='+encodeURIComponent(row.sid||'')); }catch(e){}
    sayWhenFree(g&&g.text ? `${rw.name}: ${g.text}` : `${rw.name} has answered.`); })(); }""")

# 1c. a project whose question he reads out becomes the focus, so "tell him to …" right after it means that project
rep("function askLine(p){ const qs=qsOf(p), q=qs[0]||'';",
    "function askLine(p){ const qs=qsOf(p), q=qs[0]||''; try{ setFocus(p.name, p.folder); }catch(e){}")

# 2 + 3. names and words
rep("function saidWords(said, msg){", """// The user's own way of writing a project's name: every word of the name of three letters or more, in order, run
// together or not ("YarrowRackPanel" for Yarrow Panel; one word alone only when it has five letters or more), or the name
// run together within a letter or two of something said. The server's _loose() in luke_phone.py.
function looseName(said, name){ const words=(String(name||'').toLowerCase().match(/[a-z0-9]+/g)||[]).filter(w=>w.length>=3&&!['the','and','project','projects','session'].includes(w));
  const s=squash(said); if(!words.length||!s) return false;
  let i=0, hit=true; for(const w of words){ const j=s.indexOf(w,i); if(j<0){ hit=false; break; } i=j+w.length; }
  if(hit && (words.length>1 || words[0].length>=5)) return true;
  const whole=words.join(''); if(whole.length<7) return false;
  const edits=(a,b)=>{ let p=[...Array(b.length+1).keys()];                 // edit distance (a letter added, dropped or changed)
    for(let x=1;x<=a.length;x++){ const q=[x]; for(let y=1;y<=b.length;y++) q[y]=Math.min(p[y]+1,q[y-1]+1,p[y-1]+(a[x-1]===b[y-1]?0:1)); p=q; }
    return p[b.length]; };
  const lim=whole.length>=10?2:1;
  for(let len=whole.length-lim;len<=whole.length+lim;len++) for(let k=0;k+len<=s.length;k++) if(edits(s.slice(k,k+len),whole)<=lim) return true;
  return false; }
const IT_RE=/\\b(?:it|that|this|them|there|him|her|his|that session|this session|that project)\\b/i;
function namesIt(said, name){ if(!name) return false; if(mentions(said||'',name) || looseName(said,name)) return true;
  const f=liveFocus(); return !!(f && squash(f.name)===squash(name) && IT_RE.test(said||'')); }
// Is the message the model worded mostly yours? Half of its words of four letters or more are among the words you
// said (or it is five words or fewer). Text it was shown is not in your words, so it does not go without a question.
function closeWords(said, msg){ const W=s=>(String(s||'').toLowerCase().match(/[a-z0-9’']+/g)||[]).map(squash).filter(Boolean);
  const all=W(msg); if(!all.length) return false; if(all.length<=5) return true;
  const have=new Set(W(said)), want=all.filter(w=>w.length>=4); if(!want.length) return true;
  return want.filter(w=>have.has(w)||[...have].some(h=>h.length>=4&&(h.startsWith(w.slice(0,5))||w.startsWith(h.slice(0,5))))).length*2>=want.length; }
function saidWords(said, msg){""")
rep("const straight=mayGoStraight(info) && (toName===undefined || !!asIs || (mentions(said||'',toName) && saidWords(said,message)));",
    "const straight=mayGoStraight(info) && (toName===undefined || !!asIs || (namesIt(said||'',toName) && closeWords(said,message)));")
rep("const namedIt=mentions(said||'',x[0]||'');", "const namedIt=namesIt(said||'',x[0]||'');")

# 4. what counts as asking for something to be passed on
rep(r"const TELL_WORDS=/\b(?:tell|ask|answer|reply|respond|send|resend|message|pass|relay|forward|again|retry|let\s+(?!me\b|us\b)(?:\S+\s+){1,4}know)\b/i;",
    r"const TELL_WORDS=/\b(?:tell|ask|answer|reply|respond|send|resend|message|pass|relay|forward|again|retry|let\s+(?!me\b|us\b)(?:\S+\s+){1,4}know|(?:have|get|make)\s+(?:it|them|that|this|\w+(?:\s+\w+)?)\s+\w+|proceed|go\s+ahead|continue|carry\s+on|keep\s+going)\b/i;")

# 5. no read-back
rep("""  if(ok && straight) line=`Sent to ${d.name}: “${quote(ps.text)}”`+(String(ps.text).length>220?' That’s how it began; all of it went.':'');""",
    """  if(ok && straight) line=`Done. I’ve passed that to ${d.name}.`;      // no read-back: he takes charge (2026-12-16)""")
# 5c. polite and plain, the user's wish: "clean proper and polite responses … that he will execute my request"
rep("let line=ok?`Sent to ${d.name}.`:`It didn’t go through: ${d&&d.message?d.message:'my server did not answer'}. Nothing was sent.`;",
    "let line=ok?`Done. I’ve passed that to ${d.name}.`:`I’m sorry, that didn’t go through: ${d&&d.message?d.message:'my server did not answer'}. Nothing was sent.`;")

# 5b. "tell it to …" with a project in focus: straight like any other send (it used to always ask); the reply names it
rep("    if(await tellCommand(text, f.name, capFirst(m[1].trim()), false, null, text, {...turnInfo, fixed:true})) return true; }      // always \"Send it?\", naming the project",
    "    if(await tellCommand(text, f.name, capFirst(m[1].trim()), false, null, text, turnInfo)) return true; }      // straight; \"Sent to X.\" names the project")

# 6. the model's spelling of a project
rep("    const name=names.find(n=>squash(n)===squash(toName)); if(!name) return false;",
    "    const name=names.find(n=>squash(n)===squash(toName)) || (l=>l.length===1?l[0]:null)(names.filter(n=>looseName(toName,n))); if(!name) return false;")

# 7. One inbox on the PC (2026-12-16): the phone's inbox in a strip above the conversation box, answerable here, with
# away mode beside it; and "stop <project>" (the interrupt action: Esc in that session in Luke's window).
rep("""      <div class="heard" id="heard"></div>""", """      <div class="inbox" id="inboxBar" style="display:none" aria-live="polite"></div>
      <div class="heard" id="heard"></div>""")
rep("</style>", """#inboxBar{margin:0 0 8px; border:1px solid var(--warn); background:rgba(255,166,48,.06); padding:6px 10px}
#inboxBar .ibhead{display:flex; gap:12px; align-items:center; font-family:'Oxanium',sans-serif; font-size:11px; letter-spacing:.14em}
#inboxBar .ibtitle{color:var(--warn); flex:1}
#inboxBar .ibaway{color:var(--bg-0); background:var(--warn); padding:1px 6px}
#inboxBar .ibbtn{cursor:pointer; color:var(--ink-2); border:1px solid var(--line-3); padding:2px 8px}
#inboxBar .ibbtn:hover{color:var(--glow); border-color:var(--glow)}
#inboxBar .ibitem{border-top:1px solid var(--line-2); margin-top:8px; padding-top:8px; display:flex; flex-direction:column; gap:6px; max-height:46vh; overflow:auto}
#inboxBar .ibname{color:var(--ink); font-weight:600}
#inboxBar .ibq{color:var(--ink-2); white-space:pre-wrap}
#inboxBar .ibcmd{font-family:'IBM Plex Mono',monospace; color:var(--glow); font-size:12px}
#inboxBar .ibopts{display:flex; flex-wrap:wrap; gap:6px}
#inboxBar .ibopt{cursor:pointer; border:1px solid var(--line-3); padding:4px 10px; color:var(--ink)}
#inboxBar .ibopt.sel{border-color:var(--warn)}
#inboxBar .ibopt:hover{border-color:var(--glow); color:var(--glow)}
#inboxBar .ibrow{display:flex; gap:6px}
#inboxBar .ibrow input{flex:1; background:var(--bg-0); color:var(--ink); border:1px solid var(--line-3); padding:4px 8px; font:inherit}
#inboxBar .ibnote{color:var(--ink-3); font-size:12px}
</style>""")
rep("\ntermInit();\nitemsInit();\n", """
// ---------- One inbox (2026-12-16): every prompt, question and permission waiting, answerable here as on the phone ----------
const IB={items:[], away:null, open:false};
async function inboxPoll(){ if(standby||asleepPage||document.hidden) return; let d=null; try{ d=await termApi('/phonelink/inbox'); }catch(e){}
  if(!d||!Array.isArray(d.items)) return; IB.items=d.items; IB.away=d.away||null;
  const el=$('inboxBar'); if(el && el.contains(document.activeElement) && document.activeElement.tagName==='INPUT') return;   // not while you type
  inboxRender(); }
function ibItem(it,i){ const nm=esc(it.name||'');
  if(it.kind==='prompt' && it.prompt){ const p=it.prompt;
    const opts=(p.options||[]).filter(o=>!o.free).map(o=>`<span class="ibopt${o.selected?' sel':''}" data-i="${i}" data-n="${o.n}" title="${esc(o.desc||'')}">${o.n}. ${esc(o.label)}</span>`).join('');
    const free=(p.options||[]).find(o=>o.free);
    return `<div class="ibitem"><div class="ibname">${nm} <span class="ibnote">is asking</span></div>`+(p.title?`<div class="ibq">${esc(p.title)}</div>`:'')+
      (p.command?`<div class="ibcmd">${esc(p.command)}</div>`:'')+(p.question?`<div class="ibq">${esc(p.question)}</div>`:'')+
      (p.sure?`<div class="ibopts">${opts}</div>`+(free?`<div class="ibrow"><input data-i="${i}" data-free="${free.n}" placeholder="Or type your own answer…"><span class="ibbtn" data-go="${i}">ANSWER</span></div>`:'')
             :`<div class="ibnote">I can’t read this prompt with certainty: answer it in its tab.</div>`)+`</div>`; }
  if(it.kind==='question') return `<div class="ibitem"><div class="ibname">${nm} <span class="ibnote">asks</span></div>`+
    (it.questions||[]).map((q,k)=>`<div class="ibq">${(it.questions.length>1?(k+1)+'. ':'')+esc(q)}</div>`).join('')+
    (it.window?`<div class="ibnote">It is asking in its own window: answer it there.</div>`:`<div class="ibrow"><input data-i="${i}" placeholder="Your answer…"><span class="ibbtn" data-go="${i}">SEND</span></div>`)+`</div>`;
  return `<div class="ibitem"><div class="ibname">${nm} <span class="ibnote">waits for permission</span></div>`+(it.text?`<div class="ibcmd">${esc(it.text)}</div>`:'')+
    `<div class="ibnote">It is in a window of its own: allow it there.</div></div>`; }
function inboxRender(){ const el=$('inboxBar'); if(!el) return; const n=IB.items.length, away=!!(IB.away&&IB.away.on);
  if(!n && !away){ el.style.display='none'; el.innerHTML=''; return; }
  el.style.display='';
  el.innerHTML=`<div class="ibhead"><span class="ibtitle">${n?`INBOX · ${n} WAITING`:'INBOX'}</span>${away?'<span class="ibaway">AWAY MODE</span>':''}`+
    `<span class="ibbtn" id="ibAway" title="Away mode: risky commands wait for your answer in every session">${away?'AWAY OFF':'AWAY ON'}</span>`+
    (n?`<span class="ibbtn" id="ibToggle">${IB.open?'HIDE':'SHOW'}</span>`:'')+`</div>`+(IB.open?IB.items.map(ibItem).join(''):'');
  const tg=$('ibToggle'); if(tg) tg.onclick=()=>{ IB.open=!IB.open; inboxRender(); };
  $('ibAway').onclick=async()=>{ const r=await termApi('/phonelink/away',{on:!away}).catch(()=>null);
    showToast(r&&r.on?'Away mode is on: risky commands will ask you first.':'Away mode is off.', r&&r.on?'warn':'good'); inboxPoll(); };
  el.querySelectorAll('.ibopt').forEach(b=>b.onclick=async()=>{ const it=IB.items[+b.dataset.i]; if(!it) return;
    const r=await termApi('/phonelink/answer',{id:it.session_id, sig:it.prompt.sig, n:+b.dataset.n}).catch(()=>null);
    showToast(r&&r.ok?`Answered ${it.name}: ${r.chose||b.textContent}`:(r&&r.message)||'That didn’t go through.', r&&r.ok?'good':'warn'); inboxPoll(); });
  el.querySelectorAll('[data-go]').forEach(b=>b.onclick=async()=>{ const i=+b.dataset.go, it=IB.items[i], inp=el.querySelector(`input[data-i="${i}"]`);
    const text=(inp&&inp.value||'').trim(); if(!it||!text) return; let r=null;
    if(inp.dataset.free) r=await termApi('/phonelink/answer',{id:it.session_id, sig:it.prompt.sig, n:+inp.dataset.free, text}).catch(()=>null);
    else r=await termApi('/phonelink/reply',{project_id:it.project_id, text}).catch(()=>null);
    showToast(r&&(r.text||r.ok)?(r.text||`Answered ${it.name}.`):(r&&r.message)||'That didn’t go through.', r&&r.ok?'good':'warn'); inp.value=''; inboxPoll(); });
  el.querySelectorAll('input[data-i]').forEach(inp=>inp.onkeydown=e=>{ if(e.key==='Enter'){ const b=el.querySelector(`[data-go="${inp.dataset.i}"]`); if(b) b.click(); } }); }
function inboxInit(){ inboxPoll(); setInterval(inboxPoll, 8000); }

termInit();
itemsInit();
try{ inboxInit(); }catch(e){ console.warn('LUKE inbox:',e); }
""")
# "stop <project>": the interrupt action
rep("  carry_on:/\\b(carry on|go on|continue|keep going|finish|were saying)\\b/i };",
    "  carry_on:/\\b(carry on|go on|continue|keep going|finish|were saying)\\b/i,\n"
    "  interrupt:/\\b(stop|interrupt|halt|abort|cancel|kill|hold off|pause)\\b/i };")
rep("    else if(a.verb==='remember' && x[0]){",
    "    else if(a.verb==='interrupt' && x[0]){ did=true; const r=await termApi('/phonelink/interrupt',{project:x[0]}).catch(()=>null);\n"
    "      localReply('', (r&&r.text)||'I’m sorry, I couldn’t stop it.'); }\n"
    "    else if(a.verb==='remember' && x[0]){")

# ---- 8. No follow-ups for one instruction (2026-12-16 15:35: "tell it to proceed" -> "Send it?" three times) ----
# (a) "the anchor" for The Anchored: a name that begins with "The" is also matched with it, so the dropped "-ed" of an
#     11-letter whole is within the two edits allowed.
rep("  const lim=whole.length>=10?2:1;\n"
    "  for(let len=whole.length-lim;len<=whole.length+lim;len++) for(let k=0;k+len<=s.length;k++) if(edits(s.slice(k,k+len),whole)<=lim) return true;\n"
    "  return false; }",
    "  const alts=[whole]; if(/^\\s*the\\s/i.test(String(name||''))) alts.push('the'+whole);\n"
    "  for(const wh of alts){ const lim=wh.length>=10?2:1;\n"
    "    for(let len=wh.length-lim;len<=wh.length+lim;len++) for(let k=0;k+len<=s.length;k++) if(edits(s.slice(k,k+len),wh)<=lim) return true; }\n"
    "  return false; }")
# (b) A yes that carries a word or two more ("Yes, proceed.", "yes, perceive.") is a yes; so is the message said back.
rep("const mayGoStraight=inf=>",
    "const YES_LEAD=/^(?:(?:yes|yeah|yep|yup|ok(?:ay)?|sure|please|go ahead|do it|send it|send that)[\\s,.!]*)+([\\s\\S]*)$/i;\n"
    "const NOT_YES=/\\b(?:no|not|don[’']?t|never|cancel|wait|hold|stop|instead|but|change|actually|rather|also|and)\\b/i;\n"
    "function sendYes(text, ps){ const t=String(text||'').trim(); if(SEND_YES.test(t)) return true;\n"
    "  const m=t.match(YES_LEAD); if(m){ const rest=m[1].trim(); if(!rest) return true;\n"
    "    return !NOT_YES.test(rest) && !/\\?\\s*$/.test(rest) && rest.split(/\\s+/).filter(Boolean).length<=4; }\n"
    "  return !!ps && squash(t).length>=4 && squash(t)===squash(ps.text||''); }\n"
    "const mayGoStraight=inf=>")
rep("    if(READBACK_RE.test(text) && !SEND_YES.test(text)){", "    if(READBACK_RE.test(text) && !sendYes(text,ps)){")
rep("    const ad=!CANCEL_RE.test(text) && !SEND_YES.test(text) && text.match(ADD_RE);",
    "    const ad=!CANCEL_RE.test(text) && !sendYes(text,ps) && text.match(ADD_RE);")
rep("    if(SEND_YES.test(text)){ tidy(); await deliver(ps,text); return true; }",
    "    if(sendYes(text,ps)){ tidy(); await deliver(ps,text); return true; }")
rep("!!((pendingSend&&SEND_YES.test(body))||", "!!((pendingSend&&sendYes(body,pendingSend))||")
# (c) "give it the permission", "whatever it's asking for", "tell it to proceed" while a session in his window is at a
#     prompt: he presses its Yes at once (the user's instruction is the answer; no read-back). Said over his voice, the
#     read-back stays. A named project that is not asking, or no prompt open, goes on as before (a tell).
rep("  if((m=text.match(TERM_PERM_RE))){",
    "  if(GIVE_RE.test(text) && !/\\?\\s*$/.test(text) && !CANCEL_RE.test(text)){\n"
    "    const asking=TERM.rows.filter(r=>r.alive&&r.state==='prompt'&&r.prompt&&r.prompt.sure);\n"
    "    const named=asking.filter(r=>namesIt(text,r.name)), other=namedProject(text), fx=liveFocus();\n"
    "    let r=named.length===1?named[0]:null;\n"
    "    if(!r && !named.length && !(other&&!other.many&&!asking.some(x=>squash(x.name)===squash(other.name)))){\n"
    "      r=(fx&&asking.find(x=>squash(x.name)===squash(fx.name))) || (asking.length===1?asking[0]:null); }\n"
    "    const p=r&&r.prompt, opt=p&&(p.options.find(o=>/^yes\\b/i.test(o.text)&&o.n===1)||p.options.find(o=>/^yes\\b/i.test(o.text)));\n"
    "    if(r&&opt&&!(pendingSend&&squash(pendingSend.name||'')!==squash(r.name))){ tidy();\n"
    "      if(pendingSend){ pendingSend=null; closeRows(); }        // its \"Send it?\" was for the same project: the prompt is the answer\n"
    "      if(turnInfo&&turnInfo.barge){ TERM.perm={id:r.id, sig:p.sig, n:opt.n, t:Date.now()}; localReply(text,`${r.name} is asking. Allow it?`); return true; }\n"
    "      await termPress(r.id, p.sig, opt.n, text); return true; } }\n"
    "  if((m=text.match(TERM_PERM_RE))){")
rep("const TERM_PERM_RE=",
    "const GIVE_RE=/\\b(?:give|grant)\\b[^.?!]*\\bpermission\\b|\\bwhatever (?:it|he|she|they)(?:[’']s| is| are|[’']re)? asking\\b|\\b(?:tell|let)\\b[^.?!]{0,40}\\b(?:proceed|go ahead|carry on|continue|go on)\\b|^(?:please\\s+)?(?:yes[\\s,]+)?(?:proceed|go ahead|carry on)\\b[\\s\\w,]{0,30}[.!]?$/i;\n"
    "const TERM_PERM_RE=")

out = s.replace("\n", "\r\n") if crlf else s
OUT.parent.mkdir(exist_ok=True)
OUT.write_bytes(out.encode("utf-8"))
m = re.findall(r"<script>(.*?)</script>", s, re.S)
(HERE / "out" / "page_script.js").write_text(max(m, key=len), encoding="utf-8")
print("built", OUT, len(out))
if len(sys.argv) > 1 and sys.argv[1] == "install":
    shutil.copyfile(OUT, DST)
    print("installed")
