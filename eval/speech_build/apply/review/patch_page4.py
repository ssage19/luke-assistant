import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
# The "carry on" control lines up with the line above it. One replacement.
import io, sys
P = r"D:\LUKE\interface\ui\index.html"
s = io.open(P, encoding="utf-8", newline="").read()
old = "$('heard').after(b); cutTimer=setTimeout(dropCarryOn,10000); }"
new = "$('heard').after(b); try{ b.style.marginLeft=Math.max(0,$('heard').offsetLeft-b.offsetLeft)+'px'; }catch(_){} cutTimer=setTimeout(dropCarryOn,10000); }"
if s.count(old) != 1: sys.exit("no single match")
io.open(P, "w", encoding="utf-8", newline="").write(s.replace(old, new)); print("ok")
