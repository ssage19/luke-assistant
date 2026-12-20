"""Acceptance-check fix 2: a new report is kept quiet as "the same question again" only when every telling word of the
shorter question is in the other one. With the 0.6 share it had, "rename the repository" and "delete the repository"
counted as the same question and the second was never announced. Backup: check\\before\\index.html."""
from pathlib import Path

p = Path(r"D:\LUKE\interface\ui\index.html")
s = p.read_bytes().decode("utf-8")
old = "let n=0; A.forEach(w=>{ if(B.has(w)) n++; }); return n/Math.min(A.size,B.size)>=0.6; }"
new = "let n=0; A.forEach(w=>{ if(B.has(w)) n++; }); return n===Math.min(A.size,B.size); }"
assert s.count(old) == 1
s = s.replace(old, new)
old_c = "// The same question in other words: most of the telling words of the shorter one are in the other."
new_c = "// The same question again: every telling word of the shorter one is in the other (one changed word is a new question)."
assert s.count(old_c) == 1
s = s.replace(old_c, new_c)
p.write_bytes(s.encode("utf-8"))
print("patched")
