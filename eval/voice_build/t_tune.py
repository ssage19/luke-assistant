"""Unit tests for luke_tune on made-up clips with known answers. No microphone, no recogniser, no network: "speech" is
shaped noise at a set level, and the transcriber is a stand-in that knows which clip it was handed.
Run: D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe t_tune.py
"""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

IFACE = next(p for p in __import__("pathlib").Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
import luke_tune as T

OK = BAD = 0
rng = np.random.default_rng(3)


def check(name, cond, detail=""):
    global OK, BAD
    if cond:
        OK += 1
    else:
        BAD += 1
        print("FAIL", name, detail)


def nz(sec, level):
    w = rng.normal(0, 1, int(sec * 16000))
    return (w * level).astype(np.float32)


def clip(parts, room=0.0006, lead=1.2, tail=2.2):
    """parts: (seconds, level) for sound, a bare number for a pause. Returns audio with room noise under everything."""
    seg = [np.zeros(int(lead * 16000), np.float32)]
    for p in parts:
        seg.append(np.zeros(int(p * 16000), np.float32) if isinstance(p, (int, float)) else nz(*p))
    seg.append(np.zeros(int(tail * 16000), np.float32))
    x = np.concatenate(seg)
    return x + nz(len(x) / 16000, room)[:len(x)]


TEXTS = [ln for ln in T.lines(["Yarrow Panel", "Stone Under Harbor", "atlas"]) if ln["kind"] not in ("room", "echo")]


def make_run(build, room=0.0006, room_extra=None, echo=None, settings=None):
    """build(i, text, named) -> parts for line i. Returns (run, meta)."""
    run = T.new_run()
    meta = {"lines": [], "settings": settings or dict(T.DEFAULTS)}
    r = nz(5.1, room)
    if room_extra is not None:
        r = room_extra(r)
    T.save_clip(run, 0, T.wav_bytes(r)); meta["lines"].append({"i": 0, "id": "room", "kind": "room", "text": ""})
    for k, ln in enumerate(TEXTS):
        x = clip(build(k, ln["text"], ln["text"].lower().startswith("luke")), room=room)
        ok, why = T.save_clip(run, k + 1, T.wav_bytes(x))
        assert ok, why
        meta["lines"].append({"i": k + 1, "id": ln["id"], "kind": ln["kind"], "text": ln["text"]})
    if echo is not None:
        x, marks = echo
        T.save_clip(run, 13, T.wav_bytes(x)); meta["lines"].append({"i": 13, "id": "echo", "kind": "echo", "text": T.ECHO_LINE, "marks": marks})
    return run, meta


def item(res, control):
    return next(i for i in res["items"] if i["control"] == control)


with tempfile.TemporaryDirectory() as td:
    T.STORE = Path(td) / "voice_check"

    # ---- 1. words
    check("norm numbers", T.norm("Luke, set a reminder for seven forty five tomorrow morning.") == T.norm("Luke set a reminder for 7:45 tomorrow morning"))
    check("norm digits", T.norm("the port number is eight seven five zero") == T.norm("The port number is 8750."))
    check("norm 8 7 5 0", T.norm("port 8 7 5 0") == ["port", "8750"])
    check("norm twenty twenty six", T.norm("twenty twenty six") == ["2026"])
    check("norm what's", T.norm("What is the status?") == T.norm("what's the status"))
    check("edits same", T.edits(T.norm("Luke, go to sleep."), T.norm("luke go to sleep")) == (0, 4))
    check("edits one wrong", T.edits(T.norm("Luke, go to sleep."), T.norm("Look goes to sleep")) == (2, 4))
    check("edits missing name", T.edits(T.norm("Luke, brief me."), T.norm("brief me")) == (1, 3))
    check("name kept", T.name_first("Luke, stop.") and T.name_first("Hey look, stop") and not T.name_first("Stop, Luke"))

    # ---- 2. the cutter on a single burst: exact blocks
    x = clip([(1.0, 0.05)], lead=2.0, tail=3.0)
    fr = T.block_rms(x)
    m = T.measure(fr)
    check("burst onset", abs(m["on"] - 2.0 * 16000 / 512) <= 1, m["on"])
    check("burst level", abs(m["level"] - 0.05) < 0.004, m["level"])
    check("burst no pauses", m["pauses"] == [], m["pauses"])
    for lead in T.LEADS:
        for name, end in T.ENDS.items():
            u = T.run_cutter(fr, lead=lead, end=end)
            check(f"one utterance lead {lead} {name}", len(u) == 1 and u[0]["kept"], u)
            first_loud = next(i for i, r in enumerate(fr) if r > 0.008)
            last_loud = max(i for i, r in enumerate(fr) if r > 0.02)
            check(f"lead-in is {lead} blocks", u[0]["first"] == first_loud + 2 - (lead - 1), (u[0]["first"], first_loud))
            check(f"handed on {end} blocks after the last loud one", u[0]["sent_at"] == last_loud + end, (u[0]["sent_at"], last_loud))
            j = T.judge(fr, m, 0.008, lead, end)
            check(f"judge heard whole {lead} {name}", j["heard"] and not j["cut"] and not j["split"] and abs(j["delay_ms"] - end * 32) <= 64, j)
    # pauses measured
    x = clip([(0.8, 0.04), 0.5, (0.9, 0.04), 0.9, (0.7, 0.04)])
    m = T.measure(T.block_rms(x))
    check("pauses found", len(m["pauses"]) == 2 and abs(m["pauses"][0] - 0.5) < 0.08 and abs(m["pauses"][1] - 0.9) < 0.08, m["pauses"])
    j = {e: T.judge(T.block_rms(x), m, 0.008, 24, T.ENDS[e]) for e in T.ENDS}
    check("0.9 s pause splits on Quick only", j["quick"]["split"] and not j["patient"]["split"] and not j["slow"]["split"], {k: v["pieces"] for k, v in j.items()})
    check("silence is no speech", not T.measure(T.block_rms(nz(4, 0.0008)))["speech"])
    # over his voice: quiet leak is ignored, loud leak starts an utterance marked as an interruption
    lk = T.block_rms(nz(3, 0.02)); ld = T.block_rms(nz(3, 0.06))
    check("leak under the talk bar", T.run_cutter(np.concatenate([lk, T.block_rms(nz(2, 0.0005))]), his=lambda i: True) == [])
    u = T.run_cutter(np.concatenate([ld, T.block_rms(nz(2, 0.0005))]), his=lambda i: i < len(ld))
    check("loud leak interrupts", len(u) == 1 and u[0]["barge"], u)
    check("a higher talk bar ignores it", T.run_cutter(np.concatenate([ld, T.block_rms(nz(2, 0.0005))]), his=lambda i: i < len(ld), talk_bar=0.09) == [])

    # ---- 3. whole analyses
    said = {}

    def fake(wav, engine):            # knows the clip by its samples; "parakeet" hears everything, "base.en" drops the name, "small.en" garbles
        piece = T.read_wav(wav)
        body = (np.round(piece * 32768).astype("<i2")).tobytes()
        for text, raw in said.items():
            at = raw.find(body[:2000])
            if at >= 0 and at % 2 == 0:
                has_start = at // 2 <= said_on[text] * 512 + 1024              # the piece begins before the first sound
                t = text if has_start else " ".join(text.split()[1:])
                if engine == "base.en":
                    t = " ".join(t.split()[1:]) if t.lower().startswith("luke") else t
                if engine == "small.en":
                    t = "something else entirely"
                return {"text": t, "ms": {"parakeet": 150, "base.en": 300, "small.en": 900}[engine]}
        return {"text": "", "ms": 100}
    said_on = {}

    def run_case(build, **kw):
        said.clear(); said_on.clear()
        run, meta = make_run(build, **kw)
        for ln in meta["lines"]:
            if ln["kind"] not in ("room", "echo"):
                raw = (T.STORE / run / f"{ln['i']:02d}.wav").read_bytes()[44:]
                said[ln["text"]] = raw
                said_on[ln["text"]] = T.measure(T.block_rms(T.read_wav((T.STORE / run / f"{ln['i']:02d}.wav").read_bytes())))["on"]
        prog = []
        res = T.analyse(run, meta, fake, ("parakeet", "base.en", "small.en"), lambda a, b: prog.append((a, b)))
        return res, run, prog

    # a. an ordinary voice: loud, short pauses -> nothing changes
    res, run, prog = run_case(lambda k, t, named: [(0.35, 0.04), 0.15, (1.2, 0.05), 0.3, (0.8, 0.05)])
    check("normal: nothing recommended", res["changed"] == 0 and res["recommend"] == res["current"], res["recommend"])
    check("normal: every item says no change", all(not i["change"] and "no change" in i["say"].lower() for i in res["items"]), [i["say"] for i in res["items"]])
    check("normal: five controls judged", [i["control"] for i in res["items"]] == ["leadIn", "micBar", "endWait", "stt", "talkBar"])
    check("normal: level", abs(res["voice"]["level"] - 0.048) < 0.006, res["voice"])
    check("normal: room", abs(res["voice"]["room"] - 0.0006) < 0.0002, res["voice"])
    check("normal: 12 lines", res["lines_read"] == 12)
    check("normal: nothing cut or split now", res["now"]["bad"] == 0, res["now"])
    check("normal: engines", res["engines"]["parakeet"]["errors"] == 0 and res["engines"]["base.en"]["name_kept"] == 0 and res["engines"]["parakeet"]["name_kept"] == res["engines"]["parakeet"]["named"] == 9, res["engines"])
    check("normal: engine stays", item(res, "stt")["to"] == "parakeet")
    check("normal: progress reported", prog and prog[-1][0] == prog[-1][1] == 36, prog[-1:])
    check("normal: result saved in the run folder", (T.STORE / run / "result.json").is_file())
    check("normal: echo not measured", res["echo"]["measured"] is False and not item(res, "talkBar")["change"])

    # b. a soft name with a pause after it -> more lead-in, nothing else
    res, run, _ = run_case(lambda k, t, named: [(0.3, 0.005), 0.65, (1.4, 0.05)] if named else [(1.2, 0.05)])
    check("soft name: lead-in goes up", res["recommend"]["leadIn"] > 24, res["recommend"])
    check("soft name: only the lead-in changes", res["changed"] == 1 and res["recommend"]["micBar"] == 0.008 and res["recommend"]["endWait"] == "quick", res["recommend"])
    check("soft name: said plainly", item(res, "leadIn")["say"].startswith("Your “Luke” is quiet at the start"), item(res, "leadIn")["say"])
    check("soft name: starts cut now, none after", res["now"]["start_cut"] == 9 and res["best"]["start_cut"] == 0, (res["now"], res["best"]))
    check("soft name: name heard after, not before", res["engines"]["parakeet"]["name_kept"] == 9 and res["engines"]["_as_cut_today"]["name_kept"] == 0, res["engines"])
    check("soft name: onset under the bar", res["voice"]["name_onset"] < 0.008, res["voice"])

    # c. long pauses in mid-sentence -> a longer wait
    res, run, _ = run_case(lambda k, t, named: [(0.9, 0.05), 0.9, (0.9, 0.05)] if k >= 8 else [(1.0, 0.05)])
    check("0.9 s pauses: Patient", res["recommend"]["endWait"] == "patient" and res["changed"] == 1, res["recommend"])
    check("0.9 s pauses: sentence", item(res, "endWait")["say"] == "You pause up to 0.9 s mid-sentence: Patient suits you better.", item(res, "endWait")["say"])
    res, run, _ = run_case(lambda k, t, named: [(0.9, 0.05), 1.25, (0.9, 0.05)] if k >= 8 else [(1.0, 0.05)])
    check("1.25 s pauses: Very patient", res["recommend"]["endWait"] == "slow", res["recommend"])
    res, run, _ = run_case(lambda k, t, named: [(0.9, 0.05), 1.9, (0.9, 0.05)] if k >= 8 else [(1.0, 0.05)])
    check("1.9 s pauses: no setting helps, nothing changes", res["recommend"]["endWait"] == "quick" and "longer than any setting" in item(res, "endWait")["say"], item(res, "endWait")["say"])
    res, run, _ = run_case(lambda k, t, named: [(0.9, 0.05), 0.9, (0.9, 0.05)], settings=dict(T.DEFAULTS, endWait="patient"))
    check("already Patient: no change, never quicker", res["recommend"]["endWait"] == "patient" and res["changed"] == 0, res["recommend"])

    # d. a quiet voice in a quiet room -> a lower bar
    res, run, _ = run_case(lambda k, t, named: [(1.3, 0.0068)], room=0.0004)
    check("quiet voice: lower bar", res["recommend"]["micBar"] in (0.004, 0.006) and item(res, "micBar")["say"].startswith("You speak quietly"), res["recommend"])
    check("quiet voice: not heard now, heard after", res["now"]["not_heard"] == 12 and res["best"]["not_heard"] == 0, (res["now"], res["best"]))
    # e. the same voice in a loud room -> a lower bar would not stand clear of the room: no change, and it says so
    res, run, _ = run_case(lambda k, t, named: [(1.3, 0.012)], room=0.0045)
    check("loud room: bar stays", res["recommend"]["micBar"] == 0.008 and res["changed"] == 0, res["recommend"])
    check("loud room: says the lines are lost", "lost under the room" in item(res, "micBar")["say"], item(res, "micBar")["say"])

    # f. a room that sets him off -> a higher bar
    def bumps(r):
        r = r.copy()
        for at in (1.5, 3.2):
            a = int(at * 16000)
            r[a:a + 6000] = nz(6000 / 16000, 0.0105)
        return r
    res, run, _ = run_case(lambda k, t, named: [(1.2, 0.05)], room_extra=bumps)
    check("room sets him off: higher bar", res["recommend"]["micBar"] == 0.012 and res["now"]["room_false"] == 2 and res["best"]["room_false"] == 0, (res["recommend"], res["now"]))

    # g. his own voice coming back
    def echo_clip(leak, over):
        x = np.concatenate([nz(0.6, 0.0006), nz(2.8, leak), nz(1.0, leak), nz(1.5, leak) + nz(1.5, over), nz(2.0, leak), nz(0.6, 0.0006)])
        return x, {"start": int(0.6 * 16000 / 512), "cue": int(3.4 * 16000 / 512), "end": int(7.9 * 16000 / 512)}
    res, run, _ = run_case(lambda k, t, named: [(1.2, 0.05)], echo=echo_clip(0.004, 0.08))
    check("faint echo: no change", res["echo"]["measured"] and not item(res, "talkBar")["change"] and "barely comes back" in item(res, "talkBar")["say"], item(res, "talkBar"))
    check("faint echo: his voice over it is heard", res["echo"]["over_heard"]["0.03"] is True)
    check("faint echo: level", abs(res["echo"]["leak"] - 0.004) < 0.0006, res["echo"])
    res, run, _ = run_case(lambda k, t, named: [(1.2, 0.05)], echo=echo_clip(0.05, 0.12))
    check("loud echo: talk bar 0.06", res["recommend"]["talkBar"] == 0.06 and res["echo"]["trips"] == {"0.03": True, "0.045": True, "0.06": False, "0.09": False}, (res["recommend"], res["echo"]))
    check("loud echo: said plainly", item(res, "talkBar")["say"].startswith("My own voice comes back through your microphone loud enough to interrupt me: I’ll ask for more"), item(res, "talkBar")["say"])
    res, run, _ = run_case(lambda k, t, named: [(1.2, 0.05)], echo=echo_clip(0.2, 0.25))
    check("deafening echo: nothing here stops it, no change", res["recommend"]["talkBar"] == 0.03 and "no setting here stops that" in item(res, "talkBar")["say"], item(res, "talkBar")["say"])
    res, run, _ = run_case(lambda k, t, named: [(1.2, 0.05)], echo=(nz(3, 0.01), {"start": "x"}))
    check("echo without marks: not measured", res["echo"]["measured"] is False)

    # h. another engine is clearly better -> it is recommended; a slightly better one is not
    def better(wav, engine):
        r = fake(wav, "parakeet")
        if engine == "parakeet":
            r["text"] = " ".join(r["text"].split()[:-2])           # the engine in use loses two words a line
        return {"text": r["text"], "ms": 400}
    said.clear(); said_on.clear()
    run, meta = make_run(lambda k, t, named: [(1.2, 0.05)])
    for ln in meta["lines"][1:]:
        raw = (T.STORE / run / f"{ln['i']:02d}.wav").read_bytes()[44:]
        said[ln["text"]] = raw; said_on[ln["text"]] = 37
    res = T.analyse(run, meta, better, ("parakeet", "base.en", "small.en"))
    check("better engine recommended", res["recommend"]["stt"] == "local-accurate" and res["recommend"]["sttModel"] in ("base.en", "small.en") and item(res, "stt")["change"], res["recommend"])
    res = T.analyse(run, meta, lambda w, e: dict(fake(w, "parakeet"), ms=5000 if e != "parakeet" else 100) if e != "parakeet" else {"text": " ".join(fake(w, e)["text"].split()[:-2]), "ms": 100},
                    ("parakeet", "base.en"))
    check("a better engine that takes 5 s is not recommended", res["recommend"]["stt"] == "local", res["recommend"])
    res = T.analyse(run, meta, None)
    check("no recogniser: still answers", not item(res, "stt")["change"] and res["engines"] == {})
    res = T.analyse(run, dict(meta, settings=dict(T.DEFAULTS, stt="browser")), fake, ("parakeet",))
    check("browser engine: not measured, not changed", res["recommend"]["stt"] == "browser" and "would send your voice out" in item(res, "stt")["say"], item(res, "stt")["say"])

    def boom(wav, engine):
        raise RuntimeError("engine fell over")
    res = T.analyse(run, meta, boom, ("parakeet",))
    check("recogniser failing: no change, no crash", res["changed"] == 0)
    check("junk settings read as defaults", T._settings({"micBar": "abc", "leadIn": 7, "endWait": "x", "talkBar": 1, "stt": "evil", "sttModel": "../x"}) == T.DEFAULTS)
    check("recommended values are always known ones", all(r in T.BARS for r in [res["recommend"]["micBar"]]) and res["recommend"]["leadIn"] in T.LEADS)

    # i. a name so soft that the recogniser does not hear it even when it is kept -> more lead-in is NOT recommended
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
    check("pause after the name: the page waits for the rest, so no longer wait is bought", res["recommend"]["endWait"] == "quick" and res["changed"] == 0 and res["now"]["name_alone"] == 9 and res["now"]["split"] == 0, (res["recommend"], res["now"]))
    check("pause after the name: sentence", item(res, "endWait")["say"] == "No sentence of yours was cut in two by a pause: no change.", item(res, "endWait")["say"])
    res, run, _ = run_case(lambda k, t, named: [(0.35, 0.05), 0.9, (0.8, 0.05), 0.9, (0.8, 0.05)] if named else [(1.2, 0.05)])
    check("pause after the name and another later: the later one counts", res["recommend"]["endWait"] == "patient" and res["now"]["split"] == 9, (res["recommend"], res["now"]))
    # k. his voice over Luke's is measured on its loudest second
    res, run, _ = run_case(lambda k, t, named: [(1.2, 0.05)], echo=echo_clip(0.004, 0.08))
    check("over level is his voice, not the average", abs(res["echo"]["over_level"] - 0.08) < 0.012, res["echo"])

    # l. a quiet voice that dips under the bar in mid-sentence -> a lower bar, and no longer wait is bought for it
    res, run, _ = run_case(lambda k, t, named: [(0.8, 0.02), (1.6, 0.0068), (0.8, 0.02)], room=0.0004)
    check("dips: sentences are cut in two today", res["now"]["split"] == 12 and res["now"]["start_cut"] == 0, res["now"])
    check("dips: a lower bar, the wait unchanged", res["recommend"]["micBar"] == 0.006 and res["recommend"]["endWait"] == "quick" and res["best"]["split"] == 0, (res["recommend"], res["best"]))
    check("dips: said and shown", item(res, "micBar")["say"].startswith("You speak quietly") and "dips under the bar: 12 of 12 at 0.008, 0 of 12 at 0.006" in item(res, "micBar")["evidence"], item(res, "micBar"))
    res, run, _ = run_case(lambda k, t, named: [(0.8, 0.02), (1.6, 0.0068), (0.8, 0.02)], room=0.0036)
    check("dips in a loud room: the bar may not go under the room", res["recommend"]["micBar"] == 0.008, res["recommend"])

    # ---- 4. storage stays inside its folder
    outside = Path(td) / "outside.wav"
    good = T.wav_bytes(nz(1, 0.01))
    for bad in ("..", "../x", "2026-12-14_101010/../..", "C:\\x", "", None, 5, "2026-12-14_10101", "nope"):
        check(f"bad run name {bad!r}", T.save_clip(bad, 0, good)[0] is False)
    run = T.new_run()
    check("clip number out of range", not T.save_clip(run, 20, good)[0] and not T.save_clip(run, -1, good)[0] and not T.save_clip(run, "1", good)[0])
    check("not a wav", not T.save_clip(run, 1, b"x" * 500)[0])
    check("wrong rate refused", not T.save_clip(run, 1, good[:24] + (8000).to_bytes(4, "little") + good[28:])[0])
    check("too big refused", not T.save_clip(run, 1, good + b"\0" * T.MAX_CLIP_BYTES)[0])
    check("good clip saved", T.save_clip(run, 1, good)[0] and (T.STORE / run / "01.wav").read_bytes() == good)
    check("wav round trip exact", T.wav_bytes(T.read_wav(good)) == good)
    try:
        T.analyse(run, {"lines": [{"i": 1, "kind": "short", "text": "Send it."}]})
        check("too few lines raises", False)
    except ValueError as e:
        check("too few lines raises", "too few" in str(e))
    st = T.stored()
    check("stored counts", st["runs"] >= 1 and st["clips"] >= 13 and st["bytes"] > 100000, st)
    (T.STORE / run / "result.json").write_text("{}", encoding="utf-8")     # a finished run: one that never reached a result is cleared by the next start (review 2)
    for _ in range(3):
        T.new_run()
    check("old runs are pruned", T.stored()["runs"] <= T.KEEP_RUNS, T.stored())
    check("delete one unknown run does nothing", T.delete("../..") == 0 and T.delete("2020-01-01_000000") == 0)
    check("delete one", T.delete(run) == 1 and not (T.STORE / run).exists())
    (T.STORE / "keep.txt").write_text("not a run")
    n = T.delete()
    check("delete all", n >= 1 and T.stored() == {"runs": 0, "clips": 0, "bytes": 0}, T.stored())
    check("a file that is not a run is left alone", (T.STORE / "keep.txt").exists())
    check("nothing written outside the store", sorted(p.name for p in Path(td).iterdir()) == ["voice_check"], list(Path(td).iterdir()))

    # ---- 5. the lines
    L = T.lines(["Yarrow Panel", "REC_20261207_183257", "Stone Under Harbor", "x", "atlas", "yarrow panel"])
    check("14 steps", len(L) == 14 and L[0]["kind"] == "room" and L[-1]["kind"] == "echo")
    check("project names used, junk names not", "Yarrow Panel" in L[6]["text"] and "Stone Under Harbor" in L[7]["text"] and "atlas" in L[8]["text"] and not any("REC" in x["text"] for x in L), [x["text"] for x in L[6:9]])
    check("no names: stand-ins", "the workshop" in T.lines([])[6]["text"])
    check("two long lines", sum(1 for x in L if x.get("long")) == 2)

# ---- 6. the module can reach nothing but the disk
src = (IFACE / "luke_tune.py").read_text(encoding="utf-8")
for word in ("urllib", "http", "socket", "requests", "subprocess", "luke_claude", "claude_relay", "os.system", "anthropic"):
    check(f"luke_tune has no '{word}'", word not in src.replace("eval\\\\voice_build", ""))

print(f"{OK} passed, {BAD} failed")
sys.exit(1 if BAD else 0)
