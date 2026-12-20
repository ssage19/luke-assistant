"""Adds the cases found in the browser to t_tune.py."""
from pathlib import Path

P = Path(r"D:\LUKE\eval\voice_build\t_tune.py")
s = P.read_text(encoding="utf-8")
old = "    # ---- 4. storage stays inside its folder\n"
assert s.count(old) == 1
new = '''    # i. a name so soft that the recogniser does not hear it even when it is kept -> more lead-in is NOT recommended
    def deaf(wav, engine):
        r = fake(wav, engine)
        t = r["text"]
        if t.lower().startswith("luke"):
            t = "though " + " ".join(t.split()[1:])                # what was really seen: "Though it asleep" for "Luke, go to sleep"
        return {"text": t, "ms": r["ms"]}
    said.clear(); said_on.clear()
    run, meta = make_run(lambda k, t, named: [(0.3, 0.004), 0.65, (1.4, 0.05)] if named else [(1.2, 0.05)])
    for ln in meta["lines"][1:]:
        raw = (T.STORE / run / f"{ln['i']:02d}.wav").read_bytes()[44:]
        said[ln["text"]] = raw
        said_on[ln["text"]] = T.measure(T.block_rms(T.read_wav((T.STORE / run / f"{ln['i']:02d}.wav").read_bytes())))["on"]
    res = T.analyse(run, meta, deaf, ("parakeet", "base.en"))
    check("name too soft to be heard: lead-in stays", res["recommend"]["leadIn"] == 24 and res["changed"] == 0, res["recommend"])
    check("name too soft: said plainly", "keeping more sound did not make it heard: no change" in item(res, "leadIn")["say"], item(res, "leadIn")["say"])
    check("name too soft: the evidence gives both counts", res["unproven"] and res["unproven"]["errors_then"] >= res["unproven"]["errors_now"], res["unproven"])
    check("name too soft: engines judged on today's cut", "_as_cut_today" not in res["engines"] and res["engines"]["parakeet"]["errors"] == res["unproven"]["errors_now"], res["engines"])
    # j. a pause after the name is not a pause in mid-sentence
    res, run, _ = run_case(lambda k, t, named: [(0.35, 0.05), 0.9, (1.4, 0.05)] if named else [(1.2, 0.05)])
    check("pause after the name: counted apart", res["voice"]["name_pause"] >= 0.85 and res["voice"]["pause_max"] < 0.3, res["voice"])
    check("pause after the name: Patient, worded for the name", res["recommend"]["endWait"] == "patient" and "after my name" in item(res, "endWait")["say"], item(res, "endWait")["say"])
    # k. his voice over Luke's is measured on its loudest second
    res, run, _ = run_case(lambda k, t, named: [(1.2, 0.05)], echo=echo_clip(0.004, 0.08))
    check("over level is his voice, not the average", abs(res["echo"]["over_level"] - 0.08) < 0.012, res["echo"])

''' + old
P.write_text(s.replace(old, new), encoding="utf-8", newline="\n")
print("ok")
