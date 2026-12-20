"""luke_tune.py: a sentence also counts as cut in two when the part after a quiet stretch is not picked up at all (the
cutter learns a long quiet stretch as the room and then needs more sound than the rest of the sentence has)."""
from pathlib import Path

P = Path(r"D:\LUKE\interface\luke_tune.py")
s = P.read_bytes().decode("utf-8")
old = '''    return {"heard": True, "lost_ms": lost * MS, "cut": lost >= 3, "pieces": len(over), "split": len(over) - name_alone > 1, "name_alone": name_alone,'''
new = '''    covered = np.zeros(len(act), bool)
    for u in over:
        covered[max(0, u["first"]):u["last"] + 1] = True
    dropped = int((act[over[0]["first"]:off] & ~covered[over[0]["first"]:off]).sum())      # speech after the first piece that no piece holds
    return {"heard": True, "lost_ms": lost * MS, "cut": lost >= 3, "pieces": len(over), "name_alone": name_alone, "dropped_ms": dropped * MS,
            "split": len(over) - name_alone > 1 or dropped >= 8,'''
assert s.count(old) == 1
s = s.replace(old, new)
P.write_bytes(s.encode("utf-8"))

T = Path(r"D:\LUKE\eval\voice_build\t_tune.py")
t = T.read_text(encoding="utf-8")
for old, new in [
    ("res, run, _ = run_case(lambda k, t, named: [(0.8, 0.02), (1.0, 0.0068), (0.8, 0.02)], room=0.0004)",
     "res, run, _ = run_case(lambda k, t, named: [(0.8, 0.02), (1.6, 0.0068), (0.8, 0.02)], room=0.0004)"),
    ("res, run, _ = run_case(lambda k, t, named: [(0.8, 0.02), (1.0, 0.0068), (0.8, 0.02)], room=0.0036)",
     "res, run, _ = run_case(lambda k, t, named: [(0.8, 0.02), (1.6, 0.0068), (0.8, 0.02)], room=0.0036)"),
]:
    assert t.count(old) == 1, old
    t = t.replace(old, new)
T.write_text(t, encoding="utf-8", newline="\n")
print("ok")
