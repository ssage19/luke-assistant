"""Patch ui/index.html for sessions inside Luke's window. Always applied to the backup taken before this build
(index.html.before-sessions), so it can be re-run while iterating: python patch_page_sessions.py [install]"""
import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
import re
import shutil
import subprocess
import sys
from pathlib import Path

B = Path(r"D:\LUKE\eval\sessions_build")
SRC = B / "backups" / "index.html.before-sessions"
OUT = B / "index.html.sessions"
LIVE = Path(r"D:\LUKE\interface\ui\index.html")
s = SRC.read_text(encoding="utf-8")


def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        sys.exit(f"expected {count} of {old[:80]!r}, found {n}")
    s = s.replace(old, new)


css = (B / "page_sessions.css").read_text(encoding="utf-8")
js = (B / "page_block_sessions.js").read_text(encoding="utf-8")

# 1. styles (the terminal's own sheet first, then the theme's rules for the pane)
rep('<link rel="stylesheet" href="/fonts/fonts.css" />',
    '<link rel="stylesheet" href="/fonts/fonts.css" />\n<link rel="stylesheet" href="/vendor/xterm-6.0.0.css" />')
i = s.find("</style>")
s = s[:i] + css + s[i:]

# 2. the pane, between the conversation and the desk
rep('''  <aside class="desk">''', '''  <section class="term" id="termPane" aria-label="Sessions">
    <div class="tsplit" id="termSplit" title="Drag to widen · double-click to reset"></div>
    <div class="thead">
      <div class="ttabs" id="termTabs" role="tablist" aria-label="Open sessions"></div>
      <div class="tctl"><span class="tbtn" id="termPop" title="Pop this session out into its own window">POP OUT</span><span class="tbtn" id="termFold" title="Collapse the session pane">⟩</span></div>
    </div>
    <div class="trail" id="termRailWrap"><span class="tunfold" id="termUnfold" title="Show the session pane">⟨</span><div id="termRail" style="display:contents"></div></div>
    <div class="tsince" id="termSince" hidden></div>
    <div class="tcards" id="termCards" hidden></div>
    <div class="tbody" id="termBody"></div>
    <div class="tfoot" id="termFoot"></div>
  </section>

  <aside class="desk">''')

# 3. xterm before the page script (served from ui/vendor; no network)
i = s.find("<script", s.find("<body"))
s = s[:i] + '<script src="/vendor/xterm-6.0.0.js"></script>\n<script src="/vendor/addon-fit-0.11.0.js"></script>\n' + s[i:]

# 4. hooks into the existing page
rep("function otherField(){ const a=document.activeElement; return !!(a && a!==$('in') && (",
    "function otherField(){ const a=document.activeElement; return !!(a && a!==$('in') && !(a.classList&&a.classList.contains('xterm-helper-textarea')) && (")
rep("    evSeen(s.events);                                           // a session has reported something: look at the board now\n",
    "    evSeen(s.events);                                           // a session has reported something: look at the board now\n"
    "    try{ termSeen(s.term); }catch(e){ console.warn('LUKE sessions:',e); }      // the session host's sessions changed\n")
rep("    keyTurn=true; try{ handleHeard(text,true); } finally{ keyTurn=false; } }",
    "    if(await termDictate(text)) return;                              // a session tab in front: the words are for it (\"Luke, …\" is still for him)\n"
    "    keyTurn=true; try{ handleHeard(text,true); } finally{ keyTurn=false; } }")
rep("  if(SLEEP_RE.test(text)){ tidy(); goToSleep(text); return true; }\n",
    "  if(await termVoice(text, tidy)) return true;                   // sessions in his window: go to X, allow/deny X's prompt, and its yes\n"
    "  if(SLEEP_RE.test(text)){ tidy(); goToSleep(text); return true; }\n")
rep("||(pendingDo&&says(YES_RE,body)));",
    "||(pendingDo&&says(YES_RE,body))||(!!TERM.perm&&says(YES_RE,body))||(!!TERM.copy&&says(YES_RE,body)));")
rep("document.title=(t==='ONLINE'?'':'● ')+((CFG&&CFG.name)||'LUKE')+(t==='ONLINE'?'':' · '+t.toLowerCase()); }",
    "document.title=(t==='ONLINE'?'':'● ')+((CFG&&CFG.name)||'LUKE')+(window.__termCount?' ('+window.__termCount+')':'')+(t==='ONLINE'?'':' · '+t.toLowerCase()); }")
rep("  el.onclick=e=>{ const b=e.target.closest('.pbtn'); if(b){ rowAct(id,b.dataset.act); return; } toggleRow(id); };",
    "  el.onclick=e=>{ const b=e.target.closest('.pbtn'); if(b){ rowAct(id,b.dataset.act); return; } toggleRow(id); try{ termRowClick(el._p); }catch(err){ console.warn('LUKE sessions:',err); } };")
rep("  focusP={name, folder:folder||(same?focusP.folder:'')||folderOfName(name), t:Date.now()}; if(!same) renderFocus(); }",
    "  focusP={name, folder:folder||(same?focusP.folder:'')||folderOfName(name), t:Date.now()}; if(!same) renderFocus(); try{ termFocus(name, focusP.folder); }catch(e){} }")
rep("  boardBusy=false; try{ renderBoard(); checkNeedsYou(); checkReplied(); checkFinished(); }catch(e){ console.error('board',e); } }",
    "  boardBusy=false; try{ renderBoard(); checkNeedsYou(); checkReplied(); checkFinished(); }catch(e){ console.error('board',e); } try{ termAlerts(); }catch(e){} }")
# the page reloads itself when index.html changes: not while a permission question of his is open
rep("&& !pendingFor && !tune.on && !tune.starting){",
    "&& !pendingFor && !tune.on && !tune.starting && !TERM.perm && !TERM.copy){")

# 5. the module, before boot()
js = js.replace("TERM.count=n; try{", "TERM.count=n; window.__termCount=n; try{")
js = js.replace("$('termFold').onclick=()=>termFold(!TERM.fold);", "$('termFold').onclick=()=>termFold(!TERM.fold); $('termUnfold').onclick=()=>termFold(false);")
i = s.rfind("\nboot();")
s = s[:i] + "\n" + js + "\ntermInit();" + s[i:]

OUT.write_text(s, encoding="utf-8")
# script check
m = list(re.finditer(r"<script>(.*?)</script>", s, re.S))
main = max(m, key=lambda x: len(x.group(1))).group(1)
(B / "page_check.js").write_text(main, encoding="utf-8")
r = subprocess.run(["node", "--check", str(B / "page_check.js")], capture_output=True, text=True)
print("node --check:", "ok" if r.returncode == 0 else r.stderr[:2000])
if r.returncode == 0 and "install" in sys.argv:
    shutil.copyfile(OUT, LIVE)
    print("installed", LIVE)
