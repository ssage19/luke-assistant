import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
from pathlib import Path
P = Path(r"D:\LUKE\interface\ui\index.html")
s = P.read_text(encoding="utf-8")
a = "  items.sort((a,b)=>(a.state==='waiting'?0:1)-(b.state==='waiting'?0:1));\n"
b = "  const ORD={waiting:0, running:1, finished:2, stopped:3}; items.sort((a,b)=>(ORD[a.state]-ORD[b.state])||(a.age_s-b.age_s));\n"
assert s.count(a) == 1
P.write_text(s.replace(a, b), encoding="utf-8", newline="")
print("ok")
