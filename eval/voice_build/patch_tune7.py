"""luke_tune.py: the two questions are answered apart. The bar and the lead-in are chosen on starts cut off, lines not
heard and the room setting him off; the end wait is chosen only on sentences cut in two. (Seen in the browser: a longer
wait was recommended with the words "you pause up to 0.3 s" because it happened to keep a soft name.)"""
from pathlib import Path

P = Path(r"D:\LUKE\interface\luke_tune.py")
s = P.read_bytes().decode("utf-8")


def rep(old, new, count=1):
    global s
    assert s.count(old) == count, (old[:70], s.count(old))
    s = s.replace(old, new)


def between(a, b, new):
    global s
    i, j = s.index(a), s.index(b)
    assert s.count(a) == 1 and s.count(b) == 1 and i < j
    s = s[:i] + new + s[j:]


between("    def cost(g):          # how far a setting is from today's", "    # --- the recognisers, on the sound the page would have sent\n",
        '''    def at(bar, lead, end):
        return next(g for g in grid if (g["bar"], g["lead"], g["end"]) == (bar, lead, end))

    def starts(g):        # what the bar and the lead-in are judged on
        return g["not_heard"] + g["start_cut"] + 2 * g["room_false"]

    def cost(g):          # how far from today's: the lead-in before the bar, then small steps
        c = 0.0
        if g["lead"] != cur["leadIn"]: c += 1 + 0.1 * abs(LEADS.index(g["lead"]) - LEADS.index(cur["leadIn"]))                  # noqa: E701
        if g["bar"] != cur["micBar"]: c += 1.3 + 0.1 * abs(BARS.index(g["bar"]) - BARS.index(cur["micBar"]))                    # noqa: E701
        return c

    def pick_end(bar, lead):
        """The shortest wait, never shorter than today's, that cuts the fewest sentences in two."""
        opts = [at(bar, lead, e) for e in ENDS if ENDS[e] >= ENDS[cur["endWait"]]]
        g = min(opts, key=lambda g: (g["split"], ENDS[g["end"]]))
        return g if g["split"] < opts[0]["split"] else opts[0]

    def pick_start():
        """The bar and lead-in nearest today's that lose the fewest starts. A lower bar must still stand clear of the room;
        less lead-in is never offered."""
        allowed = [g for g in grid if g["end"] == cur["endWait"] and g["lead"] >= cur["leadIn"]
                   and (g["bar"] >= cur["micBar"] or g["bar"] >= room_peak * 2.0)]
        g = min(allowed, key=lambda g: (starts(g), cost(g)))
        return g if starts(g) < starts(now) else now

    first = pick_start()
    best = pick_end(first["bar"], first["lead"])
    rec = dict(cur, micBar=best["bar"], leadIn=best["lead"], endWait=best["end"])
    key_rec = (best["bar"], best["lead"], best["end"])

''')
rep('''                back = next(g for g in grid if (g["bar"], g["lead"], g["end"]) == (max(best["bar"], cur["micBar"]), cur["leadIn"], best["end"]))
                best = back if back["bad"] < now["bad"] else now
''', '''                back = at(max(best["bar"], cur["micBar"]), cur["leadIn"], cur["endWait"])
                first = back if starts(back) < starts(now) else now
                best = pick_end(first["bar"], first["lead"])
''')
rep('''             f"{ev_levels} Lines cut, split or missed: {now['bad']} of {n} at {cur['micBar']}, {best['bad']} of {n} at {rec['micBar']}; the room alone sets nothing off at either.")''',
    '''             f"{ev_levels} Lines cut at the start or missed: {cut_now} of {n} at {cur['micBar']}, {cut_best} of {n} at {rec['micBar']}; the room alone sets nothing off at either.")''')
P.write_bytes(s.encode("utf-8"))
print("ok")
