"""Exercises proposed\\luke_voice.py in this process (Luke's server is not touched):
no dropped words, abandon mid-queue and mid-sentence, blends, trimmed silence, the graphics-card helper and its fall-back.

  venv\\Scripts\\python.exe proposed_test.py [nogpu]
"""
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ["LUKE_KOKORO_DIR"] = r"D:\LUKE\interface\voice\kokoro\kokoro-multi-lang-v1_0"
os.environ["LUKE_KOKORO_BLENDS"] = str(HERE / "models" / "kokoro-blends" / "voices-luke.bin")
os.environ["LUKE_VOICE_GPU_PYTHON"] = str(HERE / "venv" / "Scripts" / "python.exe")
os.environ["LUKE_VOICE_GPU_WORKER"] = str(HERE / "proposed" / "luke_voice_gpu_worker.py")
os.environ["LUKE_VOICE_GPU_ARGS"] = "--hf-home " + str(HERE / "models" / "hf")
sys.path.insert(0, str(HERE / "proposed"))

import numpy as np

import luke_voice as V
from common import edges, errors, hear
from luke_say import spoken

ok = []


def check(name, cond, detail=""):
    ok.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + name + (("  | " + str(detail)) if detail != "" else ""), flush=True)


def gpu_mb():
    out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout
    return int(out.strip().splitlines()[0])


G = "kokoro-george (British)"
t = time.perf_counter(); V.warm(G); print("cpu engine + misaki ready in", round(time.perf_counter() - t, 1), "s;", V.STATE)

# 1 no dropped words
for text in ["Luke passed seventeen tokens in three seconds, using two gigabytes.",
             "Three sessions are running; two questions and fifty-three items are waiting.",
             spoken("VRAM is at 2.4/15.9 GB and the GPU is steady at 46°C.")]:
    x, sr = V.samples(text, G)
    h = hear(x, sr)
    e, n = errors(text.replace("V ram", "VRAM").replace("G P U", "GPU"), h)
    check("every word is spoken", e <= 1, f"{e}/{n} wrong | heard: {h}")

# 2 blends
for name in V.BLENDS:
    x, sr = V.samples("Good evening, Mister Hale. Nothing is waiting on you right now.", name)
    h = hear(x, sr)
    check(f"blend speaks: {name}", errors("Good evening, Mister Hale. Nothing is waiting on you right now.", h)[0] <= 1, h)

# 3 silence at the ends
b = V.wav("Nothing needs you right now,", G)
import io, wave
with wave.open(io.BytesIO(b)) as w:
    y = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    lead, tail, dur = edges(y, w.getframerate())
check("starts at once, fixed pause after", lead <= 0.04 and 0.08 <= tail <= 0.16, f"lead {lead:.2f}s tail {tail:.2f}s")

# 4 abandon: four sentences queued, then cancelled; a new one must not wait for them
LONG = ["Yarrow Panel is about halfway through its test run, and Stone Under Harbor finished twenty minutes ago without errors.",
        "Memory is two thirds full, and the graphics card is steady at sixty-eight degrees.",
        "The only warning is an unused import in the router file, which is harmless.",
        "I would recommend the second option, because it is considerably easier to reverse if the migration goes wrong."]
t = time.perf_counter(); V.samples("Understood, stopping there.", G); alone = time.perf_counter() - t
for cancel in (False, True):
    gen = {"n": 1}
    alive = (lambda: gen["n"] == 1) if cancel else None
    ths = [threading.Thread(target=V.samples, args=(s, G, 1.0, alive)) for s in LONG]
    for th in ths:
        th.start()
    time.sleep(0.15)
    gen["n"] = 2
    t = time.perf_counter(); x, sr = V.samples("Understood, stopping there.", G); waited = time.perf_counter() - t
    for th in ths:
        th.join()
    print(f"   new sentence alone {alone:.2f}s; behind four {'abandoned' if cancel else 'uncancelled'} sentences {waited:.2f}s")
    if cancel:
        check("an interrupted reply no longer delays the next one", waited < before * 0.5, f"{before:.2f}s -> {waited:.2f}s")
    else:
        before = waited

# 5 the helper on the graphics card, and falling back
if "nogpu" not in sys.argv:
    g0 = gpu_mb()
    t = time.perf_counter(); started = V.GPU.start(); took = time.perf_counter() - t
    check("graphics-card helper starts", started, f"{took:.0f}s to load; {V.STATE}; nvidia-smi +{gpu_mb() - g0} MB")
    if started:
        ts = []
        for s in LONG + LONG:
            t = time.perf_counter(); x, sr = V.samples(s, G); ts.append(time.perf_counter() - t)
        h = hear(x, sr)
        check("helper speaks", V.STATE["last"] == "gpu" and errors(LONG[-1], h)[0] <= 1, f"median {sorted(ts)[len(ts) // 2]:.2f}s a sentence, max {max(ts):.2f}s | {h}")
        x, sr = V.samples("Good evening, Mister Hale.", "kokoro-george+daniel (British blend)")
        check("helper speaks a blend", V.STATE["last"] == "gpu" and len(x) > 10000)
        V.GPU.p.kill(); time.sleep(0.5)                     # the helper dies (as it would if the card ran out of memory)
        t = time.perf_counter(); x, sr = V.samples(LONG[1], G); dt = time.perf_counter() - t
        h = hear(x, sr)
        check("falls back to the CPU when the helper is gone", V.STATE["last"] == "cpu" and V.STATE["gpu"] is False and errors(LONG[1], h)[0] <= 1, f"{dt:.2f}s | {V.STATE['gpu_why']}")
        time.sleep(1)
        check("graphics memory is released when the helper stops", gpu_mb() - g0 < 200, f"+{gpu_mb() - g0} MB")
    # a card with no room: the helper must refuse and the CPU must answer
    V.GPU.down_until = 0; V.GPU.min_free = "999999"
    check("helper refuses when the card has no room", V.GPU.start() is False, V.STATE["gpu_why"])
    x, sr = V.samples("Still here.", G)
    check("and the CPU voice still answers", V.STATE["last"] == "cpu" and len(x) > 5000)
print(f"\n{sum(ok)} of {len(ok)} pass")
