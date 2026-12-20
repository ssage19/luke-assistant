"""Review 2, luke_tune.py: one stray noise does not raise the bar and a raised bar may lose nothing; one hesitation
does not lengthen the wait; the talk bar is not raised past the user's own voice; singulars; an unfinished run is
cleared at the next start."""
import sys
sys.path.insert(0, r"D:\LUKE\eval\events_build\review2")
from patchlib import patch

P = r"D:\LUKE\interface\luke_tune.py"
patch(P, [
    ("import json\nimport re\n", "import json\nimport math\nimport re\n"),
    ("""ROOM_SECONDS = 5
""", """ROOM_SECONDS = 5
MIN_LINES_END = 8                                   # the wait after he stops is not judged on fewer lines than this
"""),
    # ---- storage: a run that never reached its result (the window was closed half-way) goes at the next start
    ("""def new_run():
    STORE.mkdir(exist_ok=True)
    old = sorted(d for d in STORE.iterdir() if d.is_dir() and RUN_RE.match(d.name))
""",
     """def new_run(keep=()):
    \"\"\"A new run folder. Runs that never reached a result (stopped half-way with the window closed, so nothing could
    delete them) are removed first; `keep` names runs still being worked out.\"\"\"
    STORE.mkdir(exist_ok=True)
    for d in list(STORE.iterdir()):
        if d.is_dir() and RUN_RE.match(d.name) and d.name not in keep and not (d / "result.json").is_file():
            shutil.rmtree(d, ignore_errors=True)
    old = sorted(d for d in STORE.iterdir() if d.is_dir() and RUN_RE.match(d.name))
"""),
    # ---- the wait: repetition, not one hesitation
    ("""    def pick_end(bar, lead):
        \"\"\"The shortest wait, never shorter than today's, that cuts the fewest sentences in two.\"\"\"
        opts = [at(bar, lead, e) for e in ENDS if ENDS[e] >= ENDS[cur["endWait"]]]
        g = min(opts, key=lambda g: (g["split"], ENDS[g["end"]]))
        return g if g["split"] < opts[0]["split"] else opts[0]
""",
     """    end_why = [""]        # why the wait was left alone: "few" lines, "one" split, "little" gained

    def pick_end(bar, lead):
        \"\"\"A longer wait, never a shorter one, and only on repetition: reading unfamiliar lines off a panel produces the
        odd hesitation that ordinary speech does not, and a longer wait is paid on every turn. Not judged on fewer than
        MIN_LINES_END lines. The first step up needs at least two lines cut in two (and 15 percent of those read) and
        must save two; each further step must save two more than the one before it.\"\"\"
        opts = [at(bar, lead, e) for e in ENDS if ENDS[e] >= ENDS[cur["endWait"]]]
        base = best = opts[0]
        end_why[0] = ""
        if not base["split"]:
            return base
        if len(spoken) < MIN_LINES_END:
            end_why[0] = "few"
            return base
        if base["split"] < max(2, math.ceil(0.15 * len(spoken))):
            end_why[0] = "one"
            return base
        for g in opts[1:]:
            if base["split"] - g["split"] >= (base["split"] - best["split"]) + 2:
                best = g
        if best is base:
            end_why[0] = "little" if any(g["split"] < base["split"] for g in opts[1:]) else ""
        return best
"""),
    # ---- the bar: up only on more than one transient, and only if nothing he says is lost by it
    ("""        allowed = [g for g in grid if g["end"] == cur["endWait"] and g["lead"] >= cur["leadIn"]
                   and (g["bar"] == cur["micBar"] or (g["bar"] > cur["micBar"] and now["room_false"] > 0)
                        or (g["bar"] < cur["micBar"] and g["bar"] >= room_peak * 2.0))]
""",
     """        allowed = [g for g in grid if g["end"] == cur["endWait"] and g["lead"] >= cur["leadIn"]
                   and (g["bar"] == cur["micBar"]
                        or (g["bar"] > cur["micBar"] and room_loud and all(g[k] <= now[k] for k in ("not_heard", "start_cut", "split")))
                        or (g["bar"] < cur["micBar"] and g["bar"] >= room_peak * 2.0))]
"""),
    ("""    first = pick_start()
    best, dips = pick_dips(pick_end(first["bar"], first["lead"]))
""",
     """    # The room is noisy enough to act on: it started two turns or more by itself, or its loud moments are over the bar.
    # One click in five seconds (a chair, a key) is not that.
    room_loud = now["room_false"] >= 2 or (room_fr is not None and room_peak > cur["micBar"])
    first = pick_start()
    best, dips = pick_dips(pick_end(first["bar"], first["lead"]))
"""),
    # ---- his own voice coming back: never at the price of the user's interruption
    ("""        quiet_bars = [b for b in TALKS if b >= cur["talkBar"] and not ech["trips"][str(b)]]
        if ech["trips"][str(cur["talkBar"])] and quiet_bars:
            rec["talkBar"] = quiet_bars[0]
""",
     """        quiet_bars = [b for b in TALKS if b >= cur["talkBar"] and not ech["trips"][str(b)]]
        if ech["trips"][str(cur["talkBar"])] and quiet_bars:
            if ech["over_heard"].get(str(quiet_bars[0]), False):
                rec["talkBar"] = quiet_bars[0]
            else:
                ech["blocked"] = quiet_bars[0]         # that bar would stop him interrupting too: not offered
"""),
    ("""    def words_wrong(k):
        return f"{k} word wrong" if k == 1 else f"{k} words wrong"
""",
     """    def words_wrong(k):
        return f"{k} word wrong" if k == 1 else f"{k} words wrong"

    def turns(k):
        return f"{k} false turn" if k == 1 else f"{k} false turns"
"""),
    ("""             f"In {ROOM_SECONDS} quiet seconds the room started {now['room_false']} false turns at {cur['micBar']} and {best['room_false']} at {rec['micBar']} (room {room_level:.4f}, loudest moments {room_peak:.4f}).")
    else:
        unheard = best["not_heard"]
        say = (f"{unheard} of {n} lines are lost under the room’s noise and no setting here brings them back: no change." if unheard
               else "Your voice is well clear of the bar and of the room: no change." if level >= bar_now * 2
               else "Your voice is close to the bar, but lowering it would not help: no change.")
        item("micBar", "How loud a sound must be", cur["micBar"], cur["micBar"], say, ev_levels)
""",
     """             f"In {ROOM_SECONDS} quiet seconds the room started {turns(now['room_false'])} at {cur['micBar']} and {best['room_false']} at {rec['micBar']} (room {room_level:.4f}, loudest moments {room_peak:.4f}). "
             f"Nothing you said is lost by it: lines missed or cut {now['not_heard'] + now['start_cut'] + now['split']} of {n} now, {best['not_heard'] + best['start_cut'] + best['split']} of {n} then.")
    elif now["room_false"] and not room_loud:
        item("micBar", "How loud a sound must be", cur["micBar"], cur["micBar"],
             "One noise in the room set me off while nobody was talking; one is too little to go on: no change.",
             f"{ev_levels} In {ROOM_SECONDS} quiet seconds the room started {turns(now['room_false'])} (loudest moments {room_peak:.4f}).")
    elif now["room_false"]:
        item("micBar", "How loud a sound must be", cur["micBar"], cur["micBar"],
             "Your room sets me off when nobody is talking, but asking for more sound would lose some of what you say: no change.",
             f"{ev_levels} In {ROOM_SECONDS} quiet seconds the room started {turns(now['room_false'])} (loudest moments {room_peak:.4f}).")
    else:
        unheard = best["not_heard"]
        say = (f"{unheard} of {n} lines are lost under the room’s noise and no setting here brings them back: no change." if unheard
               else "Your voice is well clear of the bar and of the room: no change." if level >= bar_now * 2
               else "Your voice is close to the bar, but lowering it would not help: no change.")
        item("micBar", "How loud a sound must be", cur["micBar"], cur["micBar"], say, ev_levels)
"""),
    ("""    else:
        say = ("No sentence of yours was cut in two by a pause: no change." if not splits_now and (pause_max < 0.3 or pause_max * 1000 >= ENDS[cur["endWait"]] * MS)
               else f"Your longest pause mid-sentence was {_sec(pause_max)}: {END_NAMES[cur['endWait']]} is right. No change." if not splits_now
               else f"You pause up to {_sec(pause_max)} mid-sentence, longer than any setting here waits: no change.")
""",
     """    else:
        say = ("No sentence of yours was cut in two by a pause: no change." if not splits_now and (pause_max < 0.3 or pause_max * 1000 >= ENDS[cur["endWait"]] * MS)
               else f"Your longest pause mid-sentence was {_sec(pause_max)}: {END_NAMES[cur['endWait']]} is right. No change." if not splits_now
               else "Too few lines were read to judge your pauses: no change." if end_why[0] == "few"
               else (f"One line was cut at a pause of {_sec(pause_max)}; one is too little to go on: no change." if splits_now == 1
                     else f"{splits_now} of {n} lines were cut at a pause; that is too few to go on: no change.") if end_why[0] == "one"
               else "A longer wait would save only one of the lines cut at a pause, and would cost time on every turn: no change." if end_why[0] == "little"
               else f"You pause up to {_sec(pause_max)} mid-sentence, longer than any setting here waits: no change.")
"""),
    ("""        elif ech["trips"][str(cur["talkBar"])]:
            item("talkBar", "Interrupting me", cur["talkBar"], cur["talkBar"],
                 "My own voice comes back through your microphone loud enough to interrupt me, and no setting here stops that: no change.", ev)
""",
     """        elif ech["trips"][str(cur["talkBar"])] and ech.get("blocked"):
            item("talkBar", "Interrupting me", cur["talkBar"], cur["talkBar"],
                 "My voice comes back loud enough to interrupt me, and raising the bar would stop you interrupting too: no change.", ev)
        elif ech["trips"][str(cur["talkBar"])]:
            item("talkBar", "Interrupting me", cur["talkBar"], cur["talkBar"],
                 "My own voice comes back through your microphone loud enough to interrupt me, and no setting here stops that: no change.", ev)
"""),
])
