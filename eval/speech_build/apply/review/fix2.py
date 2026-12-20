import io
P=r"D:\LUKE\eval\speech_build\apply\server\normaliser_test.py"; old="'That leaves ten, four equals six items.'"
s = io.open(P, encoding="utf-8", newline="").read()
old2='"That leaves ten, four equals six items."'
assert s.count(old2)==1
io.open(P, "w", encoding="utf-8", newline="").write(s.replace(old2,'"That leaves ten minus four equals six items."'))
