"""Acceptance check, server side (items 2, 3, 4). Talks only to 127.0.0.1:8750; never POSTs /model.
   interface\\server-venv\\Scripts\\python.exe t_accept_server.py [stt] [say] [cancel]
Stock voices only. Results: t_accept_server.json beside this file."""
import difflib
import io
import json
import re
import statistics as st
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, r"D:\LUKE\interface")
sys.path.insert(0, r"D:\LUKE\eval\speech_build\tts")
sys.stdout.reconfigure(encoding="utf-8")
from common import edges, errors, hear, norm, read_wav_bytes, to16k

BASE = "http://127.0.0.1:8750"
ALAN, GEORGE = "en_GB-alan-medium", "kokoro-george (British)"
WHAT = set(sys.argv[1:]) or {"stt", "say", "cancel"}
out = {"at": time.strftime("%Y-%m-%d %H:%M:%S")}
rng = np.random.default_rng(11)


def post(path, body, ctype="application/json", timeout=300):
    data = body if isinstance(body, (bytes, bytearray)) else json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": ctype})
    t = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(), dict(r.headers), time.perf_counter() - t
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers), time.perf_counter() - t


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=30) as r:
        return json.loads(r.read())


def speak(text, voice, rate=0.95, **more):
    return post("/speak", dict(text=text, voice=voice, rate=rate, **more))


def wav16(x):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    return b.getvalue()


def plain(t):
    return re.sub(r"[^a-z0-9' ]+", " ", t.lower().replace("’", "'")).split()


def warm(voice):
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < 240:
        w = json.loads(post("/speak_warm", {"voice": voice})[1])
        if w.get("ready"):
            return round(time.perf_counter() - t0, 1)
        time.sleep(0.5)
    return None


print("mode:", get("/stats")["model"]["mode"], " cpu:", get("/stats")["cpu"])

# ------------------------------------------------------------------ 2. hearing
if "stt" in WHAT:
    CMDS = ["Luke, go to sleep.", "Luke, brief me.", "Luke, what time is it in Tokyo?", "Luke, send it.", "Luke, stop.",
            "Luke, where does Yarrow Panel stand?", "Luke, cancel that.", "Luke, remember to call the dentist.", "Luke, what needs me?",
            "Luke, how full is the disk?", "Luke, read the notes.", "Luke, never mind.", "Luke, start a session in Yarrow Panel.",
            "Luke, say that again.", "Luke, is anything waiting on me?", "Luke, how hot is the graphics card?", "Luke, shorter answers please.",
            "Luke, what did I ask you to remember?", "Luke, tell me a joke.", "Luke, good night."]
    VOICES = ["en_US-ryan-high", "en_US-joe-medium", "en_US-norman-medium", "en_GB-alan-medium", "kokoro-lewis (British)", "kokoro-michael (American)"]
    print("warming kokoro:", warm("kokoro-lewis (British)"), "s")
    rows, times, wall = [], [], []
    for i, cmd in enumerate(CMDS):
        voice = VOICES[i % len(VOICES)]
        code, body, _, _ = speak(cmd, voice)
        x, sr = read_wav_bytes(body)
        y = to16k(x, sr)
        lead, tail, dur = edges(y, 16000)
        y = y[int(lead * 16000):]
        y = y / (np.sqrt(np.mean(y ** 2)) + 1e-9) * 0.03            # speech at the level the study called normal
        # where the name ends: the first dip in loudness after 0.18 s, else 0.36 s
        win = 320
        env = np.array([np.sqrt(np.mean(y[k:k + win] ** 2)) for k in range(0, len(y) - win, win)])
        cut = int(0.36 * 16000)
        for k in range(9, min(len(env), 30)):
            if env[k] < 0.25 * env[:k].max():
                cut = k * win
                break
        for kind in ("normal", "soft"):
            z = y.copy()
            if kind == "soft":
                z[:cut] *= 10 ** (-12 / 20)                         # the name 12 dB down
            full = np.concatenate([np.zeros(int(0.67 * 16000), np.float32), z, np.zeros(int(0.77 * 16000), np.float32)])
            full = (full + rng.normal(0, 0.002, len(full))).astype(np.float32)   # the room
            code, body2, _, dt = post("/transcribe", wav16(full), ctype="audio/wav")
            d = json.loads(body2)
            raw = d.get("raw") or d["text"]
            exact = plain(d["text"]) == plain(cmd)
            name = bool(re.match(r"^\W*(?:hey\W+)?luke\b", d["text"], re.I))
            rep = bool(re.search(r"\bluke\W+luke\b", d["text"], re.I))
            rows.append(dict(kind=kind, voice=voice, said=cmd, heard=d["text"], exact=exact, name=name, repeat=rep, ms=d.get("ms"), wall_ms=round(dt * 1000), name_s=round(cut / 16000, 2)))
            times.append(d.get("ms") or 0); wall.append(dt * 1000)
            print(f"  {kind:6s} {'EXACT' if exact else '     '} {'name' if name else 'NONAME'} {'REPEAT' if rep else ''} {d.get('ms'):4} ms  {voice[:18]:18s} {cmd!r} -> {d['text']!r}", flush=True)
    for kind in ("normal", "soft"):
        r = [x for x in rows if x["kind"] == kind]
        print(f"  {kind}: exact {sum(x['exact'] for x in r)}/{len(r)}, name kept {sum(x['name'] for x in r)}/{len(r)}, repeated Luke {sum(x['repeat'] for x in r)}")
    print(f"  recognition median {st.median(times):.0f} ms (server's own figure), round trip median {st.median(wall):.0f} ms, worst {max(wall):.0f} ms")
    out["stt"] = dict(rows=rows, median_ms=st.median(times), median_wall_ms=round(st.median(wall)), worst_wall_ms=round(max(wall)))

# ------------------------------------------------------------------ 3. speaking
HARD = ("Memory is 93% full, with roughly 5 GB free; VRAM is 2.4/15.9 GB and the GPU is at 46°C. Luke saved luke_server.py in "
        "D:\\Stone Under Harbor at 19:34 on 2026-12-13, version 5.9, 17 of 18 checks.")
REPLIES = ["Nothing needs you right now, Mister Hale. Yarrow Panel is about halfway through its test run, and Stone Under Harbor finished without errors.",
           "Good evening. Luke is ready when you are. What's first?",
           "That's done. I've told the session to carry on, and I'll say when it reports back."]
FOLD = [(r"\bv[\s-]?ram\b", "vram"), (r"\bg\s?p\s?u\b", "gpu"), (r"\bp\s?y\b", "py"), (r"\bpie\b", "py"), (r"\.py\b", " dot py"),
        (r"\byarrowpanel\b", "yarrow panel"), (r"\b(\d\d?):(\d\d)\b", lambda m: m.group(1) + " " + m.group(2)), (r"\bd:", "d ")]


def fold(t):
    t = t.lower()
    for a, b in FOLD:
        t = re.sub(a, b, t)
    return t


def missing(ref, hyp):
    """reference words with nothing heard in their place (deleted), and words heard differently (replaced)"""
    r, h = norm(fold(ref)), norm(fold(hyp))
    dele, repl = [], []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, r, h, autojunk=False).get_opcodes():
        if tag == "delete":
            dele += r[i1:i2]
        elif tag == "replace":
            repl.append((" ".join(r[i1:i2]), " ".join(h[j1:j2])))
            if (i2 - i1) > (j2 - j1):
                pass
    return dele, repl


def inner_gaps(x, sr, floor_db=-40.0, least=0.08):
    win = max(1, int(sr * 0.01))
    env = np.sqrt(np.convolve(x ** 2, np.ones(win) / win, mode="same"))
    loud = np.nonzero(env > (np.abs(x).max() + 1e-9) * 10 ** (floor_db / 20))[0]
    g = np.diff(loud) / sr
    return [round(float(v), 2) for v in g if v >= least]


if "say" in WHAT:
    res = {}
    for voice in (ALAN, GEORGE):
        print("\n==", voice, " warm:", warm(voice), "s")
        speak("Ready.", voice)
        rows = []
        for text in [HARD] + REPLIES:
            code, body, hd, dt = speak(text, voice)
            said = urllib.parse.unquote(hd.get("X-Luke-Spoken", ""))
            x, sr = read_wav_bytes(body)
            h = hear(x, sr)
            e, n = errors(fold(said), fold(h))
            dele, repl = missing(said, h)
            lead, tail, dur = edges(x, sr)
            rows.append(dict(text=text, given_to_voice=said, heard=h, wrong=e, of=n, missing=dele, replaced=repl, s=round(dt, 2), audio_s=round(dur, 2),
                             lead_s=round(lead, 3), tail_s=round(tail, 3), gaps_inside=inner_gaps(x, sr)))
            print(f"  text : {text}\n  voice: {said}\n  heard: {h}\n  wrong {e}/{n}; missing {dele}; replaced {repl}; made in {dt:.2f} s, {dur:.1f} s of audio; quiet inside {inner_gaps(x, sr)}\n", flush=True)
        # "Luke" on its own and at the start of a sentence, without the name boost
        lk = []
        for t in ("Luke.", "Luke is listening.", "My name is Luke.", "What's that? That's Luke's server."):
            _, body, _, _ = speak(t, voice)
            x, sr = read_wav_bytes(body)
            lk.append((t, hear(x, sr)))
            print("  name check:", lk[-1], flush=True)
        # time to first audio: the first piece as the page sends it (first sentence), five times
        firsts = []
        for text in REPLIES + ["Certainly. The first thing to know is that the workshop bench is clear.", "Memory is 93% full, with roughly 5 GB free;"]:
            piece = re.match(r"^.*?[.!?;](?=\s|$)", text).group(0)
            code, body, hd, dt = speak(piece, voice, first=True)
            x, sr = read_wav_bytes(body)
            lead, tail, dur = edges(x, sr)
            firsts.append(dict(piece=piece, s=round(dt, 3), synth_ms=hd.get("X-Luke-Synth-Ms"), lead_s=round(lead, 3)))
            print(f"  first piece {dt:.3f} s (+{lead:.3f} s lead-in)  {piece!r}", flush=True)
        # pause between sentences: (a) two pieces as the page plays them back to back, (b) two sentences inside one piece
        pa = []
        for a, b in (("Good evening.", "Luke is ready when you are."), ("That's done.", "I've told the session to carry on."), ("What's first?", "Nothing needs you right now.")):
            xa, sra = read_wav_bytes(speak(a, voice, first=True)[1]); xb, srb = read_wav_bytes(speak(b, voice)[1])
            ta = edges(xa, sra)[1]; lb = edges(xb, srb)[0]
            xc, src = read_wav_bytes(speak(a + " " + b, voice)[1])
            pa.append(dict(a=a, b=b, pieces_tail_plus_lead_s=round(ta + lb, 3), tail_s=round(ta, 3), lead_s=round(lb, 3), one_piece_gaps=inner_gaps(xc, src)))
            print(f"  pause: {a!r} | {b!r}: as two pieces {ta + lb:.3f} s (tail {ta:.3f} + lead {lb:.3f}); as one piece {inner_gaps(xc, src)}", flush=True)
        tot_e = sum(r["wrong"] for r in rows); tot_n = sum(r["of"] for r in rows)
        res[voice] = dict(rows=rows, wrong=tot_e, of=tot_n, missing=sum(len(r["missing"]) for r in rows), name=lk, first=firsts,
                          first_median_s=round(st.median(f["s"] for f in firsts), 3), pauses=pa)
        print(f"  TOTAL {voice}: {tot_e}/{tot_n} words wrong, {res[voice]['missing']} missing; first audio median {res[voice]['first_median_s']} s")
    out["say"] = res

# ------------------------------------------------------------------ 4. cancel
OLD = ["Yarrow Panel is about halfway through its test run, and Stone Under Harbor finished twenty minutes ago without errors.",
       "Memory is two thirds full, and the graphics card is steady at sixty-eight degrees.",
       "The only warning is an unused import in the router file, which is harmless.",
       "I would recommend the second option, because it is considerably easier to reverse if the migration goes wrong."]
NEW = "Understood, stopping there."
_gen = {"n": int(time.time()) % 100000}


def stale(voice, cancel, runs=4):
    page = "acc" + str(int(time.time() * 1000) % 10 ** 9)
    waits, dropped = [], 0
    for _ in range(runs):
        _gen["n"] += 2
        g = _gen["n"]
        resd = {}

        def one(i, t):
            resd[i] = speak(t, voice, page=page, gen=g)
        ths = [threading.Thread(target=one, args=(i, t)) for i, t in enumerate(OLD)]
        for th in ths:
            th.start()
        time.sleep(0.15)
        if cancel:
            post("/speak_cancel", {"page": page, "gen": g + 1})
        code, body, _, dt = speak(NEW, voice, page=page, gen=g + 1, first=True)
        assert code == 200 and len(body) > 1000, code
        waits.append(dt)
        for th in ths:
            th.join()
        dropped += sum(1 for v in resd.values() if v[0] == 204)
        time.sleep(0.5)
    return {"median_s": round(st.median(waits), 2), "runs_s": [round(w, 2) for w in waits], "old_answered_204": dropped, "of": 4 * runs}


if "cancel" in WHAT:
    res = {}
    for voice in (ALAN, GEORGE):
        warm(voice); speak("Ready.", voice)
        alone = round(st.median([speak(NEW, voice, first=True)[3] for _ in range(5)]), 2)
        a = stale(voice, True); b = stale(voice, False)
        res[voice] = dict(alone_s=alone, with_cancel=a, without_cancel=b)
        print(f"\n== cancel {voice}: alone {alone} s | behind an abandoned reply WITH cancel {a} | WITHOUT cancel {b}", flush=True)
    out["cancel"] = res

print("cpu at end:", get("/stats")["cpu"], " mode:", get("/stats")["model"]["mode"])
p = HERE / "t_accept_server.json"
old = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
old.update(out)
p.write_text(json.dumps(old, indent=1, ensure_ascii=False), encoding="utf-8")
