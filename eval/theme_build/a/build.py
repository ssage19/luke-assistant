"""Theme A build: theme.css -> themed.html (via the shared build_theme.py), then the listed script-colour swaps.
    python build.py            Everything this changes outside the stylesheet is in SWAPS below, nothing else."""
import subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "base"
subprocess.run([sys.executable, str(BASE / "build_theme.py"), str(HERE / "theme.css")], check=True)
SWAPS = [  # (old, new, how many times it must occur)
    # canvas#viz, the moving line: critical / listening / speaking via Claude / everything else
    ("loadState==='critical'?'255,92,110':(li&&!sp&&data?'93,242,182':(sp&&inClaude()?'183,161,255':'98,216,255'))",
     "loadState==='critical'?'255,107,120':(li&&!sp&&data?'88,224,166':(sp&&inClaude()?'185,166,255':'92,211,242'))", 1),
    # canvas#spark: grid lines, memory, CPU, GPU
    ("g.strokeStyle='rgba(110,200,255,.10)'", "g.strokeStyle='rgba(143,160,178,.14)'", 1),
    ("line(ramH,'rgba(163,184,204,.6)',1); line(cpuH,'#ffb25a',1.3); line(gpuH,'#62d8ff',1.6);",
     "line(ramH,'rgba(124,142,161,.9)',1); line(cpuH,'#e9eff5',1.2); line(gpuH,'#5cd3f2',1.6);", 1),
]
f = HERE / "themed.html"; page = f.read_text(encoding="utf-8")
for old, new, n in SWAPS:
    if page.count(old) != n: sys.exit(f"expected {n}x: {old[:60]}")
    page = page.replace(old, new)
f.write_text(page, encoding="utf-8", newline="\n"); print("script colours swapped:", len(SWAPS))
