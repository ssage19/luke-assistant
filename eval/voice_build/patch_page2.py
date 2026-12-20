"""ui\\index.html, after the first look: the bar's mark on the meter is easier to see; the two links at the foot stand apart."""
import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
from pathlib import Path

P = Path(r"D:\LUKE\interface\ui\index.html")
s = P.read_bytes().decode("utf-8")
for old, new in [
    (".tunemeter b{position:absolute; top:-4px; bottom:-4px; width:1px; background:var(--warn); opacity:.8}",
     ".tunemeter b{position:absolute; top:-5px; bottom:-5px; width:2px; background:var(--warn); box-shadow:0 0 6px var(--warn)}"),
    (".tunerow{display:flex; gap:10px; align-items:center; min-height:38px; flex-wrap:wrap}",
     ".tunerow{display:flex; gap:10px 18px; align-items:center; min-height:38px; flex-wrap:wrap}"),
]:
    assert s.count(old) == 1, old[:50]
    s = s.replace(old, new)
P.write_bytes(s.encode("utf-8"))
print("ok")
