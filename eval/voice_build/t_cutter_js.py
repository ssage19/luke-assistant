"""Is luke_tune.Cutter the same as the page's vadFeed? Runs the page's own function (cut out of ui\\index.html, in Node)
and the port on the same streams, under the same settings, and compares every utterance: length, loud blocks, whether it
began over his voice, and the block at which it was handed on.

Streams: stock-voice clips from the hearing study's test set at several levels with room or fan noise, a soft name, a
pause after it, pauses mid-sentence; plus made-up bursts. Settings: every bar, lead-in, end wait and talk bar at least once.
"""
import itertools
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, r"D:\LUKE\interface")
import luke_tune as T

HERE = Path(__file__).resolve().parent
HTML = Path(r"D:\LUKE\interface\ui\index.html")
SET = Path(r"D:\LUKE\eval\speech_build\stt\testset")
rows = json.loads((SET / "manifest.json").read_text(encoding="utf-8"))
rng = np.random.default_rng(7)


def noise(n, kind, level):
    w = rng.normal(0, 1, n)
    if kind == "fan":
        t = np.arange(n) / 16000
        w = np.convolve(w, np.ones(24) / 24, "same") * 4 + 0.6 * np.sin(2 * np.pi * 310 * t) + 0.3 * w
    return (w / np.sqrt(np.mean(w * w)) * level).astype(np.float32)


def stream(j):
    r = rows[(j * 37) % len(rows)]
    x, sr = sf.read(str(SET / "clean" / r["file"]), dtype="float32")
    assert sr == 16000
    x = x / (np.sqrt(np.mean(x * x)) + 1e-9) * (0.08, 0.03, 0.02, 0.012, 0.05)[j % 5]
    k = int(0.35 * 16000)
    if j % 3 == 1:                                        # soft name, then a pause
        x = np.concatenate([x[:k] * 0.25, np.zeros(int((0.3, 0.7, 1.0)[(j // 3) % 3] * 16000), np.float32), x[k:]])
    if j % 5 == 2:                                        # a pause in the middle
        h = len(x) // 2
        x = np.concatenate([x[:h], np.zeros(int((0.6, 0.85, 1.2)[j % 3] * 16000), np.float32), x[h:]])
    if j % 7 == 3:                                        # two sentences
        x = np.concatenate([x, np.zeros(int(1.6 * 16000), np.float32), x])
    x = np.concatenate([np.zeros(int((0.5, 1.5, 2.5)[j % 3] * 16000), np.float32), x, np.zeros(int(2.2 * 16000), np.float32)])
    if j % 6 == 5:                                        # a click and a thud
        x[4000:4030] += 0.3
        x[9000:9000 + 1600] += noise(1600, "room", 0.02)
    return (x + noise(len(x), ("room", "fan")[j % 2], (0.0006, 0.0015, 0.003)[j % 3])).astype(np.float32)


settings = [dict(micBar=b, leadIn=l, endWait=e, talkBar=t) for b, l, e, t in
            itertools.islice(itertools.cycle(itertools.product(T.BARS, T.LEADS, T.ENDS, T.TALKS)), 0, 144, 3)]
same = total = utts = 0
for j, st in enumerate(settings):
    x = stream(j)
    spk = j % 4 == 3
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "a.f32"
        f.write_bytes(x.astype("<f4").tobytes())
        js = json.loads(subprocess.run(["node", str(HERE / "t_cutter.js"), str(HTML), str(f), json.dumps(st), "1" if spk else "0"],
                                       capture_output=True, text=True, check=True).stdout)
    py = [u for u in T.run_cutter(T.block_rms(x), his=(lambda i: True) if spk else None, bar=st["micBar"], lead=st["leadIn"],
                                  end=T.ENDS[st["endWait"]], talk_bar=st["talkBar"]) if u["kept"]]
    a = [(u["len"], u["voiced"], bool(u["barge"]), u["sent_at"]) for u in js]
    b = [(u["len"], u["voiced"], bool(u["barge"]), u["sent_at"]) for u in py]
    total += 1; same += a == b; utts += len(a); barges = globals().get("barges", 0) + sum(u[2] for u in a)
    if a != b:
        print("DIFFERENT", j, st, spk, a, b)
# defaults: a page that never ran the check must cut as before (0.008, 24 blocks, quick, 0.03), also with junk stored
for junk in ({}, {"micBar": "0.004", "leadIn": 999, "endWait": "never", "talkBar": None}):
    x = stream(5)
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "a.f32"
        f.write_bytes(x.astype("<f4").tobytes())
        js = json.loads(subprocess.run(["node", str(HERE / "t_cutter.js"), str(HTML), str(f), json.dumps(junk), "0"], capture_output=True, text=True, check=True).stdout)
    py = [u for u in T.run_cutter(T.block_rms(x)) if u["kept"]]
    ok = [(u["len"], u["voiced"], u["sent_at"]) for u in js] == [(u["len"], u["voiced"], u["sent_at"]) for u in py]
    total += 1; same += ok
    print("defaults with stored", junk, "->", "same as 0.008 / 24 / quick" if ok else "DIFFERENT")
print(f"port against the page's own vadFeed: {same} of {total} streams give identical utterances ({utts} utterances compared, {barges} of them begun over his voice)")
(HERE / "t_cutter_js.json").write_text(json.dumps({"identical": same, "streams": total, "utterances": utts}), encoding="utf-8")
sys.exit(0 if same == total else 1)
