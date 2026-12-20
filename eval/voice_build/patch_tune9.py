"""luke_tune.py: a quiet voice also dips under the bar in the middle of a sentence, which cuts it in two whatever the
wait. When sentences are still cut in two at the chosen wait, the nearest lower bar that stands clear of the room and
cuts fewer of them (without losing any start) is taken."""
from pathlib import Path

P = Path(r"D:\LUKE\interface\luke_tune.py")
s = P.read_bytes().decode("utf-8")
for old, new in [
    ('''    first = pick_start()
    best = pick_end(first["bar"], first["lead"])
    rec = dict(cur, micBar=best["bar"], leadIn=best["lead"], endWait=best["end"])
''', '''    def pick_dips(g):
        """Sentences still cut in two: the nearest lower bar, clear of the room, that cuts fewer and loses no start."""
        if g["split"] and g["bar"] <= cur["micBar"]:
            for b in sorted((b for b in BARS if b < g["bar"] and b >= room_peak * 2.0), reverse=True):
                lower = at(b, g["lead"], g["end"])
                if lower["split"] < g["split"] and starts(lower) <= starts(g):
                    return lower, g
        return g, None

    first = pick_start()
    best, dips = pick_dips(pick_end(first["bar"], first["lead"]))
    rec = dict(cur, micBar=best["bar"], leadIn=best["lead"], endWait=best["end"])
'''),
    ('''        if (best["bar"] < cur["micBar"] or best["lead"] > cur["leadIn"]) and not today.get("error"):''',
     '''        if ((best["bar"] < cur["micBar"] and not dips) or best["lead"] > cur["leadIn"]) and not today.get("error"):'''),
    ('''                first = back if starts(back) < starts(now) else now
                best = pick_end(first["bar"], first["lead"])
''', '''                first = back if starts(back) < starts(now) else now
                best, dips = pick_dips(pick_end(first["bar"], first["lead"]))
'''),
    ('''        item("micBar", "How loud a sound must be", cur["micBar"], rec["micBar"], "You speak quietly for this microphone: I’ll listen for softer sound.",
             f"{ev_levels} Lines cut at the start or missed:''',
     '''        item("micBar", "How loud a sound must be", cur["micBar"], rec["micBar"], "You speak quietly for this microphone: I’ll listen for softer sound.",
             f"{ev_levels} Sentences cut in two where your voice dips under the bar: {dips['split']} of {n} at {dips['bar']}, {best['split']} of {n} at {rec['micBar']}; the room alone sets nothing off at either." if dips else
             f"{ev_levels} Lines cut at the start or missed:'''),
]:
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)
P.write_bytes(s.encode("utf-8"))

T = Path(r"D:\LUKE\eval\voice_build\t_tune.py")
t = T.read_text(encoding="utf-8")
old = "    # ---- 4. storage stays inside its folder\n"
assert t.count(old) == 1
t = t.replace(old, '''    # l. a quiet voice that dips under the bar in mid-sentence -> a lower bar, and no longer wait is bought for it
    res, run, _ = run_case(lambda k, t, named: [(0.8, 0.02), (1.0, 0.0068), (0.8, 0.02)], room=0.0004)
    check("dips: sentences are cut in two today", res["now"]["split"] == 12 and res["now"]["start_cut"] == 0, res["now"])
    check("dips: a lower bar, the wait unchanged", res["recommend"]["micBar"] == 0.006 and res["recommend"]["endWait"] == "quick" and res["best"]["split"] == 0, (res["recommend"], res["best"]))
    check("dips: said and shown", item(res, "micBar")["say"].startswith("You speak quietly") and "dips under the bar: 12 of 12 at 0.008, 0 of 12 at 0.006" in item(res, "micBar")["evidence"], item(res, "micBar"))
    res, run, _ = run_case(lambda k, t, named: [(0.8, 0.02), (1.0, 0.0068), (0.8, 0.02)], room=0.0036)
    check("dips in a loud room: the bar may not go under the room", res["recommend"]["micBar"] == 0.008, res["recommend"])

''' + old)
T.write_text(t, encoding="utf-8", newline="\n")
print("ok")
