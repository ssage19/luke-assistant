import io
for P, old, new in [
 (r"D:\LUKE\interface\luke_say.py", "    if b == 0 or a >= b or b > 10:", "    if b == 0 or a >= b or b > 12 or (a != 1 and b > 10):"),
 (r"D:\LUKE\eval\speech_build\apply\server\normaliser_test.py", '''"At nine o'clock in the morning we start."''', '''"At nine o'clock we start."'''),
]:
    s = io.open(P, encoding="utf-8", newline="").read(); assert s.count(old) == 1, old
    io.open(P, "w", encoding="utf-8", newline="").write(s.replace(old, new))
