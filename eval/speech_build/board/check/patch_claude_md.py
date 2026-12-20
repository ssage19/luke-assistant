from pathlib import Path
p = Path(r"D:\LUKE\CLAUDE.md")
s = p.read_bytes().decode("utf-8")
Path(r"D:\LUKE\eval\speech_build\board\check\before\CLAUDE.md").write_bytes(s.encode("utf-8"))
old = "all match those (`sameQ`, word overlap) with no change"
new = "all match those (`sameQ`: every telling word of the shorter question is in the other) with no change"
assert s.count(old) == 1
s = s.replace(old, new)
add = ("- Acceptance check (`eval\\speech_build\\board\\check\\`, `t_check.py`): `sameQ` was a 60% word share, which kept a new report's\n"
       "  \"delete the repository?\" quiet after \"rename the repository?\"; it is now a strict subset test. `raw_questions()` keeps a line\n"
       "  break as a sentence end at an empty line, a list item, a heading or after a colon (`_LINE_END`), treats a line ending in a\n"
       "  colon as a heading, and drops box rules and stars before the words (`_DECOR`); both were seen on real reports.\n")
anchor = "- Not tested: a real spoken line (speech was off in the test profile)"
assert s.count(anchor) == 1
s = s.replace(anchor, add + anchor)
p.write_bytes(s.encode("utf-8"))
print("ok")
