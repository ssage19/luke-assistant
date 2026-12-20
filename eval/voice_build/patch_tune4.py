"""luke_tune.py, after the first browser runs:
- a longer lead-in or a lower bar is recommended only when the recogniser really hears more with it (seen: a very soft
  "Luke" kept by a longer lead-in turned "Go to sleep" into "Though it asleep");
- the pause after the name is counted apart from pauses in mid-sentence;
- his voice over Luke's is measured on its loudest second, not on the whole stretch;
- "1 word", not "1 words"."""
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


# ---- pauses with their place
rep('''def pauses(act, on, off, least=6):
    """Lengths in seconds of the quiet stretches inside the speech (at least `least` blocks, 0.19 s)."""
    out, i = [], on
    while i < off:
        if not act[i]:
            j = i
            while j < off and not act[j]:
                j += 1
            if j - i >= least:
                out.append(round((j - i) * MS / 1000, 2))
            i = j
        else:
            i += 1
    return out
''', '''def gaps(act, on, off, least=6):
    """The quiet stretches inside the speech (at least `least` blocks, 0.19 s): (blocks after the onset, seconds)."""
    out, i = [], on
    while i < off:
        if not act[i]:
            j = i
            while j < off and not act[j]:
                j += 1
            if j - i >= least:
                out.append((i - on, round((j - i) * MS / 1000, 2)))
            i = j
        else:
            i += 1
    return out


def pauses(act, on, off, least=6):
    return [g[1] for g in gaps(act, on, off, least)]


NAME_BLOCKS = 20          # a pause that begins within 0.64 s of the first sound of a line that opens with his name follows the name
''')
rep('''            "pauses": pauses(act, on, off), "speech_s": round((off - on) * MS / 1000, 2),''',
    '''            "pauses": pauses(act, on, off), "gaps": gaps(act, on, off), "speech_s": round((off - on) * MS / 1000, 2),''')
rep('''        return {"speech": False, "on": -1, "off": -1, "level": 0.0, "onset": 0.0, "pauses": [], "speech_s": 0.0,''',
    '''        return {"speech": False, "on": -1, "off": -1, "level": 0.0, "onset": 0.0, "pauses": [], "gaps": [], "speech_s": 0.0,''')
rep('''    all_p = sorted(p for r in spoken for p in r["m"]["pauses"])
    long_p = [p for p in all_p if p >= 0.3]
    pause_max = max(all_p) if all_p else 0.0
''', '''    after_name = sorted(g[1] for r in named for g in r["m"]["gaps"][:1] if g[0] <= NAME_BLOCKS)
    all_p = sorted(g[1] for r in spoken for k, g in enumerate(r["m"]["gaps"]) if not (r["named"] and k == 0 and g[0] <= NAME_BLOCKS))
    long_p = [p for p in all_p if p >= 0.3]
    pause_max = max(all_p) if all_p else 0.0
    name_pause = max(after_name) if after_name else 0.0
''')

# ---- the recognisers: first the engine in use, on today's cut and on the proposed one; then the others on the final cut
between("    # --- the recognisers, on the sound the page would have sent\n", "    # --- his own voice coming back\n", '''    # --- the recognisers, on the sound the page would have sent
    cur_engine = "parakeet" if cur["stt"] == "local" else cur["sttModel"]
    engines = list(engines) if transcribe else []
    steps = [len(spoken) * (len(engines) + (key_rec != key_now))]
    done, cache = [0], {}

    def heard_as(r, js, engine):
        """What the page would have got for this line: each piece it cut, written out and joined."""
        if not js["heard"]:
            return "", 0
        pieces = [r["x"][u["first"] * BLOCK:(u["last"] + 1) * BLOCK] for u in js["utts"]]
        texts, ms = [], 0
        for p in pieces:
            res = transcribe(wav_bytes(p), engine)
            texts.append(res.get("text") or "")
            ms += int(res.get("ms") or 0)
        return " ".join(t for t in texts if t).strip(), ms

    def score(engine, key):
        """Every line as cut under `key`, written by `engine`: word errors, names kept, time."""
        if (engine, key) in cache:
            return cache[(engine, key)]
        tot = {"errors": 0, "words": 0, "name_kept": 0, "named": 0, "exact": 0, "ms": [], "lines": len(spoken), "texts": {}}
        for r, js in zip(spoken, verdicts[key]):
            done[0] += 1
            if progress:
                progress(done[0], max(steps[0], done[0]))
            try:
                text, ms = heard_as(r, js, engine)
            except Exception as ex:  # noqa: BLE001
                tot["error"] = f"{type(ex).__name__}: {ex}"[:200]
                continue
            a, b = edits(norm(r["text"]), heard_words(text, norm(r["text"])))
            tot["errors"] += a; tot["words"] += b; tot["exact"] += a == 0
            if js["heard"]:
                tot["ms"].append(ms)
            if r["named"]:
                tot["named"] += 1; tot["name_kept"] += name_first(text)
            tot["texts"][r["i"]] = {"text": text, "errors": a, "ms": ms}
        tot["ms"] = int(statistics.median(tot["ms"])) if tot["ms"] else None
        tot["wer"] = round(tot["errors"] / max(1, tot["words"]), 4)
        cache[(engine, key)] = tot
        return tot

    eng, unproven = {}, None
    if transcribe and cur_engine in engines:
        today = score(cur_engine, key_now)
        if (best["bar"], best["lead"]) != (cur["micBar"], cur["leadIn"]) and not today.get("error"):
            # more lead-in or a lower bar must show in what is heard: fewer words wrong or the name kept more often
            prop = score(cur_engine, key_rec)
            if prop.get("error") or (today["errors"] - prop["errors"]) + 2 * (prop["name_kept"] - today["name_kept"]) <= 0:
                unproven = {"lead": best["lead"], "bar": best["bar"], "errors_now": today["errors"], "errors_then": prop.get("errors"),
                            "name_now": today["name_kept"], "name_then": prop.get("name_kept"), "named": today["named"]}
                back = next(g for g in grid if (g["bar"], g["lead"], g["end"]) == (cur["micBar"], cur["leadIn"], best["end"]))
                best = back if back["bad"] < now["bad"] else now
                rec.update(micBar=best["bar"], leadIn=best["lead"], endWait=best["end"])
                key_rec = (best["bar"], best["lead"], best["end"])
        steps[0] = done[0] + len(spoken) * (len(engines) - ((cur_engine, key_rec) in cache))
        for e in engines:
            eng[e] = {k: v for k, v in score(e, key_rec).items() if k != "texts"}
            for r in spoken:
                r.setdefault("heard", {})[e] = cache[(e, key_rec)]["texts"].get(r["i"])
        if key_rec != key_now:
            eng["_as_cut_today"] = {k: v for k, v in today.items() if k != "texts"}
            for r in spoken:
                r["heard_now"] = today["texts"].get(r["i"])
    elif transcribe:
        for e in engines:
            eng[e] = {k: v for k, v in score(e, key_rec).items() if k != "texts"}

''')
rep('''    eng, cur_engine = {}, ("parakeet" if cur["stt"] == "local" else cur["sttModel"])\n''', "", 0)

# ---- his voice over Luke's: its loudest second
rep('''           "over_level": _f(np.percentile(over, 90), 5) if len(over) else 0.0,''',
    '''           "over_level": _f(np.sqrt(np.mean(np.sort(over)[-31:] ** 2)), 5) if len(over) else 0.0,      # the loudest second after the line appeared''')

# ---- sentences
rep('''    def item(control, title, frm, to, say, evidence):''', '''    def words_wrong(k):
        return f"{k} word wrong" if k == 1 else f"{k} words wrong"

    def item(control, title, frm, to, say, evidence):''')
rep('''    else:
        item("leadIn", "Sound kept before the first word", cur["leadIn"], cur["leadIn"],
             "The start of what you say is kept whole: no change." if not cut_now else f"The start is cut in {cut_now} of {n} lines, and keeping more sound does not help: no change.",
             f"{ev_levels} Starts cut off or not heard: {cut_now} of {n} lines keeping {lead_s(cur['leadIn'])}.")''',
    '''    elif unproven:
        item("leadIn", "Sound kept before the first word", cur["leadIn"], cur["leadIn"],
             ("Your “Luke” is very quiet at the start, and keeping more sound did not make it heard: no change." if soft_name
              else "The start of what you say is quiet, and keeping more sound did not make it heard: no change."),
             f"{ev_levels} Keeping {lead_s(unproven['lead'])} at a bar of {unproven['bar']}: {words_wrong(unproven['errors_then'])} and the name kept "
             f"{unproven['name_then']} of {unproven['named']} times, against {words_wrong(unproven['errors_now'])} and {unproven['name_now']} of {unproven['named']} as it is cut today.")
    else:
        item("leadIn", "Sound kept before the first word", cur["leadIn"], cur["leadIn"],
             "The start of what you say is kept whole: no change." if not cut_now else f"The start is cut in {cut_now} of {n} lines, and keeping more sound does not help: no change.",
             f"{ev_levels} Starts cut off or not heard: {cut_now} of {n} lines keeping {lead_s(cur['leadIn'])}.")''')
rep('''    ev_pause = (f"Pauses of 0.3 s or more inside a sentence: {len(long_p)}, the longest {pause_max:.2f} s. Sentences cut in two: "''',
    '''    ev_pause = (f"Pauses of 0.3 s or more inside a sentence: {len(long_p)}, the longest {pause_max:.2f} s; after “Luke” the longest was {name_pause:.2f} s. Sentences cut in two: "''')
rep('''        say = (f"Your longest pause mid-sentence was {_sec(pause_max)}: {END_NAMES[cur['endWait']]} is right. No change." if not splits_now
               else f"You pause up to {_sec(pause_max)} mid-sentence, longer than any setting here waits: no change.")''',
    '''        say = ("No sentence of yours was cut in two by a pause: no change." if not splits_now and (pause_max < 0.3 or pause_max * 1000 >= ENDS[cur["endWait"]] * MS)
               else f"Your longest pause mid-sentence was {_sec(pause_max)}: {END_NAMES[cur['endWait']]} is right. No change." if not splits_now
               else f"You pause up to {_sec(max(pause_max, name_pause))}, longer than any setting here waits: no change.")''')
rep('''             f"You pause up to {_sec(pause_max)} mid-sentence: {END_NAMES[rec['endWait']]} suits you better.",''',
    '''             (f"You pause up to {_sec(pause_max)} mid-sentence: {END_NAMES[rec['endWait']]} suits you better." if pause_max >= name_pause
              else f"You pause up to {_sec(name_pause)} after my name: {END_NAMES[rec['endWait']]} suits you better."),''')
rep('''        others = "; ".join(f"{ENGINE_NAMES.get(e, e)} {eng[e]['errors']} of {eng[e]['words']} words wrong, name kept''',
    '''        others = "; ".join(f"{ENGINE_NAMES.get(e, e)} {words_wrong(eng[e]['errors'])} of {eng[e]['words']}, name kept''')
rep('''f"{ENGINE_NAMES.get(best_engine, best_engine)} hears you better than the engine I use now ({b['errors']} words wrong against {c['errors']}).", others + ".")''',
    '''f"{ENGINE_NAMES.get(best_engine, best_engine)} hears you better than the engine I use now ({words_wrong(b['errors'])} against {c['errors']}).", others + ".")''')
rep('''            say = (f"{ENGINE_NAMES.get(top, top)} did a little better on these lines ({eng[top]['errors']} words wrong against {c['errors']}), not by enough to change engines: no change."''',
    '''            say = (f"{ENGINE_NAMES.get(top, top)} did a little better on these lines ({words_wrong(eng[top]['errors'])} against {c['errors']}), not by enough to change engines: no change."''')
rep('''                   else f"The engine I use now hears you as well as any I have ({c['errors']} of {c['words']} words wrong): no change.")''',
    '''                   else f"The engine I use now hears you as well as any I have ({words_wrong(c['errors'])} of {c['words']}): no change.")''')
rep('''        "voice": {"level": _f(level), "name_onset": _f(onset), "room": _f(room_level, 5), "room_peak": _f(room_peak, 5), "bar_now": _f(bar_now),
                  "pause_max": pause_max, "pauses": all_p, "pauses_03": len(long_p)},''',
    '''        "voice": {"level": _f(level), "name_onset": _f(onset), "room": _f(room_level, 5), "room_peak": _f(room_peak, 5), "bar_now": _f(bar_now),
                  "pause_max": pause_max, "pauses": all_p, "pauses_03": len(long_p), "name_pause": name_pause},
        "unproven": unproven,''')
P.write_bytes(s.encode("utf-8"))
print("ok")
