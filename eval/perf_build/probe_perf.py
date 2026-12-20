"""Where LUKE spends time and machine (2026-12-18): a read-only probe of the running Luke. Nothing is sent to a session,
nothing is spoken aloud, no setting changes. Uses cached synthesized clips (eval/stt_names/wav, stock voices).
    ..\\..\\interface\\server-venv\\Scripts\\python.exe probe_perf.py
"""
import io
import json
import statistics as st
import sys
import time
import urllib.request
import wave
from pathlib import Path

import numpy as np
import psutil

sys.stdout.reconfigure(encoding="utf-8")
L = "http://127.0.0.1:8750"
HERE = Path(__file__).resolve().parent
CLIPS = sorted((HERE.parent / "stt_names" / "wav").glob("*.npy"))[:8]


def req(path, body=None, ctype="application/json", key=None, raw=False):
    data = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
    r = urllib.request.Request(L + path, data=data, method="POST" if data is not None else "GET")
    if data is not None:
        r.add_header("Content-Type", ctype)
    if key:
        r.add_header("X-Luke-Key", key)
    t0 = time.perf_counter()
    with urllib.request.urlopen(r, timeout=120) as x:
        first = x.read(1)
        t1 = time.perf_counter()
        rest = x.read()
        t2 = time.perf_counter()
    b = first + rest
    return (t1 - t0) * 1000, (t2 - t0) * 1000, (b if raw else (json.loads(b) if b else {}))


def times(f, n=5):
    out = [f() for _ in range(n)]
    return round(st.median(out)), round(max(out))


def pid_on(port):
    for c in psutil.net_connections("tcp"):
        if c.laddr and c.laddr.port == port and c.status == psutil.CONN_LISTEN:
            return c.pid
    return None


report = {}
KEY = req("/term/key")[2]["key"]

# 1. machine: idle CPU and memory of the server, the session host, and Claude's waiting processes
procs = {"server :8750": pid_on(8750), "session host :8751": pid_on(8751)}
ps = {k: psutil.Process(v) for k, v in procs.items() if v}
for p in ps.values():
    p.cpu_percent(None)
time.sleep(20)
for k, p in ps.items():
    kids = p.children(recursive=True)
    report[k] = {"cpu_%_of_one_core_idle_20s": round(p.cpu_percent(None), 1), "rss_mb": round(p.memory_info().rss / 2**20),
                 "threads": p.num_threads(), "children": len(kids),
                 "children_rss_mb": round(sum(c.memory_info().rss for c in kids if c.is_running()) / 2**20)}

# 2. routes the page calls often
report["GET /board (ms median, max)"] = times(lambda: req("/board?hours=24")[1])
report["GET /brain/context (ms)"] = times(lambda: req("/brain/context", key=KEY)[1])
ctx = req("/brain/context", key=KEY)[2]["text"]
report["context size (chars, ~tokens)"] = (len(ctx), len(ctx) // 4)
report["GET /term/state (ms)"] = times(lambda: req("/term/state", key=KEY)[1])
report["GET /channels (ms)"] = times(lambda: req("/channels")[1])
sysp = (HERE.parents[1] / "interface" / "system_prompt.md").read_text(encoding="utf-8")
report["system prompt size (chars, ~tokens)"] = (len(sysp), len(sysp) // 4)

# 3. hearing: cached synthesized clips posted as the page posts them
rows = []
for f in CLIPS:
    x = np.load(f).astype(np.float32)
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
    bio = io.BytesIO()
    with wave.open(bio, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(pcm)
    _f, total, _r = req("/transcribe", bio.getvalue(), "audio/wav")
    rows.append((len(x) / 16000, total))
report["POST /transcribe (clip s, ms)"] = [(round(a, 1), round(b)) for a, b in rows]
report["transcribe ms per second of audio (median)"] = round(st.median(b / a for a, b in rows))

# 4. speaking: time to the first byte of audio and to the whole sentence (nothing is played)
for text in ("Done. I've passed that to Heron Yard.", "Kestrel Forge has finished, and its tests passed. Heron Yard is waiting for your answer."):
    fb, tot = [], []
    for _ in range(3):
        a, b, _ = req("/speak", {"text": text}, raw=True)
        fb.append(a)
        tot.append(b)
    report[f"POST /speak {len(text)} chars (first byte ms, total ms)"] = (round(st.median(fb)), round(st.median(tot)))

print(json.dumps(report, indent=1, ensure_ascii=False))
(HERE / "perf_probe.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
