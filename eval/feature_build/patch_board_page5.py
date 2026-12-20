import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
from pathlib import Path
P = Path(r"D:\LUKE\interface\ui\index.html")
s = P.read_text(encoding="utf-8")
def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:60])
    s = s.replace(a, b)
rep("  const cardLine=x=>{ const b=onB(x);",
    "  // One answer to \"is it waiting on you\": where the board has the project, its state decides the group, so the briefing and the board never disagree.\n"
    "  const B2B={needs_you:'waiting', running:'running', done:'finished', stalled:'stopped'};\n"
    "  items.forEach(x=>{ const b=((board&&board.projects)||[]).find(p=>p.id===x.id||squash(p.name)===squash(x.name)); if(b&&B2B[b.state]) x.state=B2B[b.state]; });\n"
    "  items.sort((a,b)=>(a.state==='waiting'?0:1)-(b.state==='waiting'?0:1));\n"
    "  const cardLine=x=>{ const b=onB(x);")
P.write_text(s, encoding="utf-8", newline="")
print("ok")
