"""Speech through the RUNNING server on 127.0.0.1:8750 (nothing else is contacted; POST /model is never called).

  interface\\server-venv\\Scripts\\python.exe t_server.py before     -> what the server did before the changes (words wrong, silences, stale wait)
  interface\\server-venv\\Scripts\\python.exe t_server.py after      -> the same measurements plus the checks of what is new

Speech is written back by Luke's own recogniser loaded in THIS process (interface\\luke_stt.py, no favoured names), as the
speech study did. Voices are the stock ones. Results: t_server_<mode>.json beside this file.
"""
import json
import re
import statistics as st
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, r"D:\LUKE\interface")
sys.path.insert(0, r"D:\LUKE\eval\speech_build\tts")
sys.stdout.reconfigure(encoding="utf-8")
from common import edges, errors, hear, read_wav_bytes

MODE = sys.argv[1] if len(sys.argv) > 1 else "after"
BASE = "http://127.0.0.1:8750"
ALAN, GEORGE, BLEND = "en_GB-alan-medium", "kokoro-george (British)", "kokoro-george+daniel (British blend)"
ok, out = [], {"mode": MODE, "at": time.strftime("%Y-%m-%d %H:%M:%S")}


def check(name, cond, detail=""):
    ok.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + name + (("  | " + str(detail)) if detail != "" else ""), flush=True)


def post(path, body, raw=False, timeout=240):
    data = body if raw else json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
    t = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(), dict(r.headers), time.perf_counter() - t
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers), time.perf_counter() - t


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=30) as r:
        return json.loads(r.read())


def speak(text, voice, rate=0.909, **more):
    return post("/speak", dict(text=text, voice=voice, rate=rate, **more))


def cpu():
    try:
        return get("/stats").get("cpu")
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------- words wrong on text full of numbers and names
LINES = [  # (what Luke's reply contains, what a person reading it aloud would say)
    ("LUKE and ATLAS share the GPU, and VRAM is at 2.4/15.9 GB.",
     "Luke and Atlas share the GPU, and VRAM is at two point four of fifteen point nine gigabytes."),
    ("The card is steady at 46°C and the first reply took 1.37s.",
     "The card is steady at forty six degrees and the first reply took one point three seven seconds."),
    ("Stone Under Harbor scored 17/18 and Yarrow Panel is 93% done in v5.9.",
     "Stone Under Harbor scored seventeen of eighteen and Yarrow Panel is ninety three percent done in version five point nine."),
    ("The fix is in luke_server.py, and 3 sessions with 53 items are waiting, Mister Hale.",
     "The fix is in luke server dot P Y, and three sessions with fifty three items are waiting, Mister Hale."),
    ("The PCB routes MIDI through a TRS jack; it was last changed on 2026-12-13 at 19:34.",
     "The PCB routes MIDI through a TRS jack; it was last changed on the thirteenth of December twenty twenty six at seven thirty four in the evening."),
]
FOLD = [(r"\bv[\s-]?ram\b", "vram"), (r"\bg\s?p\s?u\b", "gpu"), (r"\bp\s?c\s?b\b", "pcb"), (r"\bt\s?r\s?s\b", "trs"), (r"\.py\b", " dot py"), (r"\bp y\b", "py"),
        (r"\bluke[_ ]?server\b", "luke server"), (r"\b2026\b", "twenty twenty six"), (r"\b7:34\b", "seven thirty four"), (r"\b13th\b", "thirteenth"),
        (r"\bp\.?\s?m\b\.?", "in the evening"), (r"\bharbor's\b", "harbor"), (r"\byarrowpanel\b", "yarrow panel")]


def fold(t):
    t = t.lower()
    for a, b in FOLD:
        t = re.sub(a, b, t)
    return t


def words_wrong(voice):
    tot_e = tot_n = 0
    rows = []
    for text, ref in LINES:
        code, body, _, dt = speak(text, voice)
        x, sr = read_wav_bytes(body)
        h = hear(x, sr)
        e, n = errors(fold(ref), fold(h))
        tot_e += e; tot_n += n
        rows.append({"text": text, "heard": h, "wrong": e, "of": n, "s": round(dt, 2)})
        print(f"      {e:2d}/{n} wrong  {dt:5.2f} s  heard: {h}", flush=True)
    return {"wrong": tot_e, "of": tot_n, "pct": round(100 * tot_e / tot_n, 1), "rows": rows}


# ---------------------------------------------------------------- silence at the ends
def silences(voice):
    r = {}
    for kind, text in (("clause", "Nothing needs you right now,"), ("sentence", "Memory is two thirds full, and the graphics card is steady at sixty eight degrees.")):
        _, body, _, _ = speak(text, voice)
        x, sr = read_wav_bytes(body)
        lead, tail, dur = edges(x, sr)
        r[kind] = {"lead_s": round(lead, 3), "tail_s": round(tail, 3), "dur_s": round(dur, 2)}
    return r


# ---------------------------------------------------------------- the next reply's first sentence after an abandoned reply
OLD = ["Yarrow Panel is about halfway through its test run, and Stone Under Harbor finished twenty minutes ago without errors.",
       "Memory is two thirds full, and the graphics card is steady at sixty-eight degrees.",
       "The only warning is an unused import in the router file, which is harmless.",
       "I would recommend the second option, because it is considerably easier to reverse if the migration goes wrong."]
NEW = "Understood, stopping there."
_gen = {"n": 100}


def stale(voice, cancel, runs=3):
    """Four sentences of a reply are sent; 0.15 s later he is interrupted and the next reply's first sentence is asked for."""
    page = "t" + str(int(time.time() * 1000) % 10 ** 9)
    waits, dropped = [], 0
    for _ in range(runs):
        _gen["n"] += 1
        g = _gen["n"]
        res = {}

        def one(i, t):
            res[i] = speak(t, voice, page=page, gen=g) if MODE == "after" else speak(t, voice)
        ths = [threading.Thread(target=one, args=(i, t)) for i, t in enumerate(OLD)]
        for th in ths:
            th.start()
        time.sleep(0.15)
        if cancel:
            post("/speak_cancel", {"page": page, "gen": g + 1})
        code, body, _, dt = speak(NEW, voice, page=page, gen=g + 1) if MODE == "after" else speak(NEW, voice)
        assert code == 200 and len(body) > 1000, code
        waits.append(dt)
        for th in ths:
            th.join()
        dropped += sum(1 for v in res.values() if v[0] == 204)
        _gen["n"] += 1
        time.sleep(0.4)
    return {"median_s": round(st.median(waits), 2), "runs_s": [round(w, 2) for w in waits], "returned_204": dropped, "of": 4 * runs}


def alone(voice, runs=5):
    return round(st.median([speak(NEW, voice)[3] for _ in range(runs)]), 2)


# ================================================================ run
print("CPU load at start:", cpu(), "%")
if MODE == "after":
    v = get("/voices")
    out["voices"] = v
    check("/voices lists the two blends beside the stock voices", BLEND in v["voices"] and GEORGE in v["voices"] and ALAN in v["voices"], v["voices"])
    check("/voices reports the speech state", v.get("speech", {}).get("normaliser") is True and v["speech"].get("cancel") is True, v.get("speech"))
    # warm-up, before any Kokoro sentence has been asked for
    code, body, _, dt = post("/speak_warm", {"voice": GEORGE})
    w = json.loads(body)
    print("   /speak_warm ->", w, f"({dt * 1000:.0f} ms)")
    check("/speak_warm answers at once", code == 200 and w.get("ok") and dt < 1.0 and w.get("engine") == "kokoro", w)
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < 180:
        w = json.loads(post("/speak_warm", {"voice": GEORGE})[1])
        if w.get("ready"):
            break
        time.sleep(0.5)
    out["warm_s"] = round(time.perf_counter() - t0, 1)
    check("the Kokoro voice becomes ready in the background", w.get("ready") is True, f"{out['warm_s']} s after the first call; {w}")
    code, body, hd, dt = speak("Good evening, Mister Hale.", GEORGE)
    out["first_kokoro_sentence_after_warm_s"] = round(dt, 2)
    check("the first Kokoro sentence after warm-up does not pay a load", code == 200 and dt < 5, f"{dt:.2f} s")
    w = json.loads(post("/speak_warm", {"voice": ALAN})[1])
    check("/speak_warm for the preloaded Piper voice says ready", w.get("ready") is True and w.get("engine") == "piper", w)
    w = json.loads(post("/speak_warm", {"voice": "no such voice"})[1])
    check("/speak_warm with an unknown voice falls to the default", w.get("voice") == ALAN, w)
    v2 = get("/voices")["speech"]["kokoro"]
    check("Kokoro takes its sounds from misaki, 12 threads", v2.get("g2p") == "misaki" and v2.get("threads") == 12 and v2.get("last") == "misaki", v2)

for voice in (ALAN, GEORGE):
    speak("Warm up.", voice)
    print(f"-- {voice}: words wrong on numbers and names")
    out[f"words {voice}"] = words_wrong(voice)
    print(f"   total {out[f'words {voice}']['wrong']}/{out[f'words {voice}']['of']} = {out[f'words {voice}']['pct']}%")
    out[f"silence {voice}"] = silences(voice)
    print("   silence:", out[f"silence {voice}"])
    if MODE == "after":
        s = out[f"silence {voice}"]
        check(f"{voice}: a clause starts at once and ends with a short pause", s["clause"]["lead_s"] <= 0.05 and s["clause"]["tail_s"] <= 0.16, s["clause"])
        check(f"{voice}: a sentence ends with a sentence pause", s["sentence"]["lead_s"] <= 0.05 and 0.20 <= s["sentence"]["tail_s"] <= 0.38, s["sentence"])

for voice in (ALAN, GEORGE):
    a = alone(voice)
    r = {"alone_s": a, "cpu_pct": cpu(), "behind_4_uncancelled": stale(voice, False)}
    if MODE == "after":
        r["behind_4_cancelled"] = stale(voice, True)
        c, u = r["behind_4_cancelled"], r["behind_4_uncancelled"]
        check(f"{voice}: after a cancel the next first sentence does not wait for the abandoned ones", c["median_s"] < u["median_s"] and c["returned_204"] >= c["of"] // 2,
              f"alone {a} s | uncancelled {u['median_s']} s {u['runs_s']} | cancelled {c['median_s']} s {c['runs_s']} | {c['returned_204']}/{c['of']} abandoned requests answered 204")
    out[f"stale {voice}"] = r
    print(f"-- {voice}: next first sentence", json.dumps(r))

if MODE == "after":
    # the shapes of the answers
    code, body, hd, _ = speak("VRAM is at 2.4/15.9 GB.", ALAN)
    said = urllib.parse.unquote(hd.get("X-Luke-Spoken", ""))
    check("/speak without a window id is answered as before (200, audio/wav)", code == 200 and hd.get("Content-Type") == "audio/wav" and body[:4] == b"RIFF")
    check("X-Luke-Spoken carries the words given to the voice", said == "V ram is at two point four of fifteen point nine gigabytes.", said)
    code, body, hd, _ = speak("```\ncode only\n```", ALAN)
    check("nothing to say, no window id: a short silent WAV (an older page expects audio)", code == 200 and body[:4] == b"RIFF" and len(body) < 4000, (code, len(body)))
    code, body, hd, _ = speak("```\ncode only\n```", ALAN, page="shape", gen=1)
    check("nothing to say, with a window id: 204 and no body", code == 204 and body == b"", (code, len(body)))
    post("/speak_cancel", {"page": "shape", "gen": 5})
    code, body, _, dt = speak("This was asked for before he was interrupted.", ALAN, page="shape", gen=4)
    check("a request older than the cancel is answered 204 at once", code == 204 and dt < 0.5, (code, round(dt, 3)))
    code, body, _, _ = speak("This is the new reply.", ALAN, page="shape", gen=5)
    check("a request of the new generation is spoken", code == 200 and len(body) > 5000)
    code, body, _, _ = speak("Another window is not affected.", ALAN, page="other", gen=1)
    check("another window's speech is not affected by that cancel", code == 200 and len(body) > 5000)
    code, body, _, _ = post("/speak_cancel", b"not json", raw=True)
    check("/speak_cancel with a bad body does no harm", code == 200 and json.loads(body).get("ok") is True, body)
    code, body, _, _ = post("/speak_cancel", {"page": "shape", "gen": 2})
    check("/speak_cancel never moves a window's generation backwards", json.loads(body).get("gen") == 5, body)
    code, body, _, _ = speak("", ALAN)
    check("/speak with no text is still 400", code == 400)
    code, body, _, _ = speak("Good evening, Mister Hale. Nothing is waiting on you right now.", BLEND)
    x, sr = read_wav_bytes(body)
    h = hear(x, sr)
    e, n = errors("Good evening, Mister Hale. Nothing is waiting on you right now.", h)
    check("a blend voice speaks through /speak", code == 200 and e <= 1, f"{e}/{n} wrong | {h}")
    code, body, _, _ = speak("Good evening.", "kokoro-nobody (British)")
    x, sr = read_wav_bytes(body)
    check("an unknown voice is spoken by the default voice", code == 200 and sr == 22050, sr)

    # the repeated name, on the clips that produced it in-process (t_stt.py saved them)
    clips = json.loads((HERE / "stutter_clips" / "clips.json").read_text(encoding="utf-8"))
    lead_rep = re.compile(r"^\W*(luke\W+){2,}", re.I)
    any_rep = re.compile(r"\b(luke\W+){2,}", re.I)
    got, shape = [], None
    for c in clips:
        code, body, _, dt = post("/transcribe", (HERE / "stutter_clips" / c["file"]).read_bytes(), raw=True)
        d = json.loads(body)
        shape = sorted(d)
        got.append({"file": c["file"], "engine_wrote_in_process": c["raw"], "server": d.get("text"), "ms": d.get("ms")})
    out["transcribe"] = got
    lead_left = [g for g in got if lead_rep.search(g["server"] or "")]
    any_left = [g["server"] for g in got if any_rep.search(g["server"] or "")]
    for g in got[:6]:
        print(f"      {g['engine_wrote_in_process']!r}  ->  /transcribe: {g['server']!r}")
    check(f"/transcribe on the {len(got)} clips that produced the repeated name: none begins with it", not lead_left, [g["server"] for g in lead_left][:5])
    print("   repeats left elsewhere in the text (not covered by the measured repair):", any_left)
    check("/transcribe answers in the same shape as before", shape == ["audio_s", "engine", "ms", "text"] or set(["audio_s", "engine", "ms", "text"]) <= set(shape), shape)
    out["transcribe_ms_median"] = st.median([g["ms"] for g in got]) if got else None
    print("   /transcribe median", out["transcribe_ms_median"], "ms for", len(got), "clips")

    s = get("/stats")
    out["model"] = s.get("model")
    print("   model:", s.get("model"))

(HERE / f"t_server_{MODE}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
print("CPU load at end:", cpu(), "%")
if ok:
    print(f"\n{sum(ok)} of {len(ok)} pass")
sys.exit(0 if all(ok) else 1)
