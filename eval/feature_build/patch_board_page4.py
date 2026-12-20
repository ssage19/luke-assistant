import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
from pathlib import Path
P = Path(r"D:\LUKE\interface\ui\index.html")
s = P.read_text(encoding="utf-8")
def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:60])
    s = s.replace(a, b)
rep("  .pill.needs{color:var(--warn)}\n", "  .pill.needs{color:var(--warn)}\n  .card.work .mhead{flex-wrap:wrap; row-gap:5px} .card.work .mhead .ttl,.card.work .mhead .pill{white-space:nowrap}\n")
rep("click a project for what you can do with it", "click a project for its actions")
P.write_text(s, encoding="utf-8", newline="")
print("ok")
