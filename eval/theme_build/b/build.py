"""Build themed.html for theme B: the shared build_theme.py, then the listed script-colour patches.
   python build.py            (run from anywhere)"""
import subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "base"
subprocess.run([sys.executable, str(BASE / "build_theme.py"), str(HERE / "theme.css")], check=True)
out = HERE / "themed.html"
page = out.read_text(encoding="utf-8")
PATCHES = [
  # 1. the moving line (canvas#viz): critical, listening (now HOT), speaking via Claude (now ice), default (cold)
  ("const rgb=loadState==='critical'?'255,92,110':(li&&!sp&&data?'93,242,182':(sp&&inClaude()?'183,161,255':'98,216,255'));",
   "const rgb=loadState==='critical'?'255,92,108':(li&&!sp&&data?'255,166,48':(sp&&inClaude()?'226,242,248':'69,224,245'));"
   " const idleKey=(!data&&!th)?rgb+'|'+w+'|'+h+'|'+cv.width:''; if(idleKey&&idleKey===draw._k)return; draw._k=idleKey; ctx.clearRect(0,0,w,h);"),
  # 2. idle cost: do not repaint the canvas while nothing has changed (the clear moves below the check added in 1)
  ("if(!w)return; ctx.clearRect(0,0,w,h);", "if(!w)return;"),
  ("cv.height=r.height*dpr;ctx.setTransform(dpr,0,0,dpr,0,0)}", "cv.height=r.height*dpr;ctx.setTransform(dpr,0,0,dpr,0,0);draw._k=''}"),
  # 3. the load chart (canvas#spark): grid, memory, CPU (hot), GPU (cold)
  ("g.strokeStyle='rgba(110,200,255,.10)'; g.lineWidth=1;", "g.strokeStyle='rgba(74,106,132,.35)'; g.lineWidth=1;"),
  ("line(ramH,'rgba(163,184,204,.6)',1); line(cpuH,'#ffb25a',1.3); line(gpuH,'#62d8ff',1.6);",
   "line(ramH,'rgba(138,157,172,.8)',1); line(cpuH,'#ffa630',1.3); line(gpuH,'#45e0f5',1.6);"),
]
for old, new in PATCHES:
    if page.count(old) != 1:
        sys.exit("patch target not found exactly once: " + old[:70])
    page = page.replace(old, new)
out.write_text(page, encoding="utf-8", newline="\n")
print("patched", out)
