"""Retire the page patch scripts (2026-12-16): the page is now built from interface\\ui\\src by interface\\ui\\build_page.py,
and running an old patch script with `install` would overwrite index.html and silently drop every edit made in src.
Each one gets a first statement that stops it. Tests that only read the page are not touched; nor are backups.
    python retire_patches.py [--write]
"""
import re
import sys
from pathlib import Path

EVAL = Path(r"D:\LUKE\eval")
NAME = re.compile(r"^(patch.*page.*|patch_holdtalk|patch_old_question|build_page)\.(py|sh)$")
GUARD_PY = ('import sys as _retired; _retired.exit("Retired 2026-12-16: Luke\'s page is built from interface\\\\ui\\\\src '
            'by interface\\\\ui\\\\build_page.py. This patch script is kept as history only.")  # noqa: E702\n')
GUARD_SH = 'echo "Retired 2026-12-16: the page is built from interface/ui/src by interface/ui/build_page.py."; exit 1\n'
DOC = re.compile(r'^(\s*(?:#[^\n]*\n)*\s*(?:[rRuU]?"""[\s\S]*?"""|[rRuU]?\'\'\'[\s\S]*?\'\'\')[^\n]*\n)')

done = []
for f in sorted(EVAL.rglob("*")):
    if not f.is_file() or not NAME.match(f.name) or "backups" in f.parts or "refactor" in f.parts:
        continue
    t = f.read_text(encoding="utf-8", errors="strict")
    if "index.html" not in t or "Retired 2026-12-16" in t:
        continue
    if f.suffix == ".py":
        m = DOC.match(t)
        new = (t[:m.end()] + GUARD_PY + t[m.end():]) if m else GUARD_PY + t
    else:
        first, _, rest = t.partition("\n")
        new = (first + "\n" + GUARD_SH + rest) if first.startswith("#!") else GUARD_SH + t
    done.append(f)
    if "--write" in sys.argv:
        f.write_bytes(new.encode("utf-8"))
print(len(done), "scripts", "retired" if "--write" in sys.argv else "would be retired")
for f in done:
    print("  ", f.relative_to(EVAL))
