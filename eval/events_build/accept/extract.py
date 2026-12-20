"""Extract the page's inline scripts to accept\page_script.js (one statement per line where lines are huge is not
attempted; use fn.py to print a function)."""
import re, sys
src = open(r"D:\LUKE\interface\ui\index.html", encoding="utf-8").read()
parts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", src, flags=re.S)
open(r"D:\LUKE\eval\events_build\accept\page_script.js", "w", encoding="utf-8", newline="\n").write("\n;\n".join(parts))
print("scripts:", len(parts), "chars:", sum(map(len, parts)), "html bytes:", len(src.encode("utf-8")))
