"""Print a function (or a const) of the page script by name, by brace matching.  python fn.py name [name...]"""
import re, sys
src = open(r"D:\LUKE\eval\events_build\accept\page_script.js", encoding="utf-8").read()
for name in sys.argv[1:]:
    hits = [m.start() for m in re.finditer(r"(?:async\s+)?function\s+%s\s*\(" % re.escape(name), src)]
    if not hits:
        hits = [m.start() for m in re.finditer(r"(?:const|let|var)\s+%s\s*=" % re.escape(name), src)]
        for h in hits[:1]:
            e = src.find(";", h)
            print("---", name, "---\n" + src[h:min(e + 1, h + 1500)])
        if not hits:
            print("---", name, ": not found")
        continue
    for h in hits:
        i = src.find("{", src.find(")", h))
        d, j, q = 0, i, None
        while j < len(src):
            c = src[j]
            if q:
                if c == "\\": j += 1
                elif c == q: q = None
            elif c in "\"'`": q = c
            elif c == "/" and src[j + 1] == "/":
                j = src.find("\n", j)
                if j < 0: j = len(src)
                continue
            elif c == "{": d += 1
            elif c == "}":
                d -= 1
                if d == 0: break
            j += 1
        print("---", name, "---\n" + src[h:j + 1][:6000])
