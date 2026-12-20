import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
# Final check fix: a question that was already old when the window opened (so kept quiet) was announced anyway
# once the summary reworded it. Record it in nyTold so the existing "same question, now in a sentence" rule covers it.
import io, shutil
p = r"D:\LUKE\interface\ui\index.html"
shutil.copy2(p, r"D:\LUKE\eval\feature_build\backups\index.html.before-final-check")
s = io.open(p, encoding="utf-8", newline="").read()
old = "const old=first?fresh.filter(p=>p.age_s>900):[]; if(old.length) mark(old);"
new = "const old=first?fresh.filter(p=>p.age_s>900):[]; if(old.length){ mark(old); old.forEach(p=>{ nyTold[p.id]={raw:!p.summarised}; }); }"
assert s.count(old) == 1, s.count(old)
io.open(p, "w", encoding="utf-8", newline="").write(s.replace(old, new))
print("patched")
