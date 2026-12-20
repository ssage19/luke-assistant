"""luke_tune.py: the bar is raised only when the room recording itself started false turns (seen: it went up with the
words "your room sets me off" because a higher bar happened to keep a soft name out of the cutter's way).
What the page sent with the run (lines, marks, settings) is kept beside the clips as meta.json, so a run can be worked
out again later; it is deleted with the recordings."""
from pathlib import Path

P = Path(r"D:\LUKE\interface\luke_tune.py")
s = P.read_bytes().decode("utf-8")
for old, new in [
    ('''                   and (g["bar"] >= cur["micBar"] or g["bar"] >= room_peak * 2.0)]''',
     '''                   and (g["bar"] == cur["micBar"] or (g["bar"] > cur["micBar"] and now["room_false"] > 0)
                        or (g["bar"] < cur["micBar"] and g["bar"] >= room_peak * 2.0))]'''),
    ('''        "less lead-in is never offered."""''', '''        "less lead-in is never offered; the bar goes up only when the room alone started a turn."""'''),
    ('''    cur = _settings(meta.get("settings"))
''', '''    cur = _settings(meta.get("settings"))
    if save:
        try:
            (d / "meta.json").write_text(json.dumps({"lines": meta.get("lines"), "settings": meta.get("settings")}, indent=1, ensure_ascii=False)[:60000], encoding="utf-8")
        except (OSError, TypeError, ValueError):
            pass
'''),
]:
    assert s.count(old) <= 1, old[:60]
    if s.count(old) == 1:
        s = s.replace(old, new)
    else:
        print("not found (skipped):", old[:60])
P.write_bytes(s.encode("utf-8"))
print("ok")
