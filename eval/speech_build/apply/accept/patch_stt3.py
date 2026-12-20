"""The builder's t_stt.py failed one check after the review fix: "Luke Luke- Luke what is 312 times 19." kept its
repeated name, because a second "Luke" followed by a hyphen was excluded (to keep "Luke-warm"). Only a hyphen that
joins a word is excluded now; "Luke- " is a repeat like any other."""
import io
p = r"D:\LUKE\interface\luke_stt.py"
s = io.open(p, encoding="utf-8", newline="").read()
old = r'''_REPEAT = re.compile(r"^\W*((?:hey\W+)?luke)(?:\W+luke(?![\w'’\-]))+", re.I)'''
new = r'''_REPEAT = re.compile(r"^\W*((?:hey\W+)?luke)(?:\W+luke(?![\w'’]|-\w))+", re.I)'''
assert s.count(old) == 1, s.count(old)
s = s.replace(old, new)
old = r'''_TAIL = re.compile(r"\s*(?:\bluke\b(?![\w'’\-])\W*){2,}$", re.I)'''
new = r'''_TAIL = re.compile(r"\s*(?:\bluke\b(?![\w'’]|-\w)\W*){2,}$", re.I)'''
assert s.count(old) == 1, s.count(old)
s = s.replace(old, new)
io.open(p, "w", encoding="utf-8", newline="").write(s)
print("patched")
