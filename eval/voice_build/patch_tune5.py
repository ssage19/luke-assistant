"""luke_tune.py: only a change meant to hear MORE (longer lead-in, lower bar) has to be borne out by the recogniser; a bar
raised because the room sets him off stands on the room recording."""
from pathlib import Path

P = Path(r"D:\LUKE\interface\luke_tune.py")
s = P.read_bytes().decode("utf-8")
for old, new in [
    ('''        if (best["bar"], best["lead"]) != (cur["micBar"], cur["leadIn"]) and not today.get("error"):''',
     '''        if (best["bar"] < cur["micBar"] or best["lead"] > cur["leadIn"]) and not today.get("error"):'''),
    ('''                back = next(g for g in grid if (g["bar"], g["lead"], g["end"]) == (cur["micBar"], cur["leadIn"], best["end"]))''',
     '''                back = next(g for g in grid if (g["bar"], g["lead"], g["end"]) == (max(best["bar"], cur["micBar"]), cur["leadIn"], best["end"]))'''),
]:
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)
P.write_bytes(s.encode("utf-8"))
print("ok")
