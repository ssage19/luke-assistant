import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
import sys
from pathlib import Path
P = Path(r"D:\LUKE\interface\ui\index.html")
s = P.read_text(encoding="utf-8")
def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:60])
    s = s.replace(a, b)
rep("function askLine(p){ const q=(p.question||'').trim(); return q?`${p.name} is asking: “${q}”`:`${p.name} is waiting on you.`; }",
    "const askVerb=q=>/\?\s*[”\"’']?$/.test(q)?'is asking':'is waiting on you';      // only call it a question when it is one\nfunction askLine(p){ const q=(p.question||'').trim(); return q?`${p.name} ${askVerb(q)}: “${q}”`:`${p.name} is waiting on you.`; }")
rep("The oldest is ${o.name}${q?', asking: “'+q+'”':'.'}`", "The oldest is ${o.name}${q?(askVerb(q)==='is asking'?', asking: “':': “')+q+'”':'.'}`")
rep("if(tell.some(p=>p.pending && !p.summarised && p.age_s<90))", "if(tell.some(p=>!p.summarised && p.age_s<(p.pending?90:45)))")
P.write_text(s, encoding="utf-8", newline="")
print("ok")
