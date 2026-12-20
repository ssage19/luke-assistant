import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
from pathlib import Path
P = Path(r"D:\LUKE\interface\ui\index.html")
s = P.read_text(encoding="utf-8")
a = "const askVerb=q=>/\?\s*[”\"’']?$/.test(q)?'is asking':'is waiting on you';"
b = "const askVerb=q=>(/\?\s*[”\"’']?$/.test(q)||/^(?:should|shall|do|does|did|is|are|can|could|would|will|which|what|how|where|when|who|whether)\b/i.test(q))?'is asking':'is waiting on you';"
assert s.count(a) == 1
P.write_text(s.replace(a, b), encoding="utf-8", newline="")
print("ok")
