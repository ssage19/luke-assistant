"""luke_tune.py: a pause right after his name does not count as a sentence cut in two. The page waits nine seconds for
the rest after hearing only "Luke" (handleHeard: armed), so that is not a failure and must not buy a longer wait."""
from pathlib import Path

P = Path(r"D:\LUKE\interface\luke_tune.py")
s = P.read_bytes().decode("utf-8")


def rep(old, new, count=1):
    global s
    assert s.count(old) == count, (old[:70], s.count(old))
    s = s.replace(old, new)


rep('''def judge(fr, m, bar, lead, end):
    """One clip under one setting of the cutter: heard, how much of the start is lost, split or not, the delay."""''',
    '''def judge(fr, m, bar, lead, end, named=False):
    """One clip under one setting of the cutter: heard, how much of the start is lost, split or not, the delay.
    named: the line opens with his name. A first piece that ends in the pause right after the name is the name alone:
    the page then waits for the rest, so it is noted (name_alone) and not counted as a split."""''')
rep('''    lost = int(act[on:max(on, over[0]["first"])].sum())
    return {"heard": True, "lost_ms": lost * MS, "cut": lost >= 3, "pieces": len(over), "split": len(over) > 1,
            "delay_ms": (over[-1]["sent_at"] + 1 - off) * MS, "utts": over}''',
    '''    lost = int(act[on:max(on, over[0]["first"])].sum())
    g = m["gaps"][0] if named and m["gaps"] else None
    name_alone = bool(g and g[0] <= NAME_BLOCKS and len(over) > 1 and on + g[0] <= over[0]["last"] + 1 <= on + g[0] + round(g[1] * 1000 / MS) + 1)
    return {"heard": True, "lost_ms": lost * MS, "cut": lost >= 3, "pieces": len(over), "split": len(over) - name_alone > 1, "name_alone": name_alone,
            "delay_ms": (over[-1]["sent_at"] + 1 - off) * MS, "utts": over}''')
rep('''                js = [judge(r["fr"], r["m"], bar, lead, end) for r in spoken]''',
    '''                js = [judge(r["fr"], r["m"], bar, lead, end, r["named"]) for r in spoken]''')
rep('''                     "split": sum(j["split"] for j in js), "room_false": false_room,''',
    '''                     "split": sum(j["split"] for j in js), "name_alone": sum(bool(j.get("name_alone")) for j in js), "room_false": false_room,''')
rep('''             (f"You pause up to {_sec(pause_max)} mid-sentence: {END_NAMES[rec['endWait']]} suits you better." if pause_max >= name_pause
              else f"You pause up to {_sec(name_pause)} after my name: {END_NAMES[rec['endWait']]} suits you better."),''',
    '''             f"You pause up to {_sec(pause_max)} mid-sentence: {END_NAMES[rec['endWait']]} suits you better.",''')
rep('''               else f"You pause up to {_sec(max(pause_max, name_pause))}, longer than any setting here waits: no change.")''',
    '''               else f"You pause up to {_sec(pause_max)} mid-sentence, longer than any setting here waits: no change.")''')
rep('''after “Luke” the longest was {name_pause:.2f} s. Sentences cut in two: "''',
    '''after “Luke” the longest was {name_pause:.2f} s (after my name alone I wait for the rest, {now['name_alone']} of {n} lines). Sentences cut in two: "''')
P.write_bytes(s.encode("utf-8"))

T = Path(r"D:\LUKE\eval\voice_build\t_tune.py")
t = T.read_text(encoding="utf-8")
old = '''    check("pause after the name: Patient, worded for the name", res["recommend"]["endWait"] == "patient" and "after my name" in item(res, "endWait")["say"], item(res, "endWait")["say"])'''
assert t.count(old) == 1
t = t.replace(old, '''    check("pause after the name: the page waits for the rest, so no longer wait is bought", res["recommend"]["endWait"] == "quick" and res["changed"] == 0 and res["now"]["name_alone"] == 9 and res["now"]["split"] == 0, (res["recommend"], res["now"]))
    check("pause after the name: sentence", item(res, "endWait")["say"] == "No sentence of yours was cut in two by a pause: no change.", item(res, "endWait")["say"])
    res, run, _ = run_case(lambda k, t, named: [(0.35, 0.05), 0.9, (0.8, 0.05), 0.9, (0.8, 0.05)] if named else [(1.2, 0.05)])
    check("pause after the name and another later: the later one counts", res["recommend"]["endWait"] == "patient" and res["now"]["split"] == 9, (res["recommend"], res["now"]))''')
T.write_text(t, encoding="utf-8", newline="\n")
print("ok")
