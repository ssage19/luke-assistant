"""Kokoro's cost by piece length, and how much of it is misaki (text to sounds) against the model itself. Offline, stock
voice. -> one line per length.
    interface\\server-venv\\Scripts\\python.exe probe_kokoro.py
"""
import statistics
import sys
import time
from pathlib import Path

IFACE = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
import luke_voice as V  # noqa: E402

VOICE = "kokoro-george (British)"
V.samples("Ready.", VOICE)
g2p = V._g2p("gb")
for text in ("Yes.", "Heron Yard is running.", "Heron Yard is running its tests right now.",
             "Heron Yard is running its tests right now, and the last run passed without a single failure."):
    xs, gs, secs = [], [], 0.0
    for _ in range(3):
        t = time.perf_counter(); g2p(text); gs.append(time.perf_counter() - t)
        t = time.perf_counter(); x, sr = V.samples(text, VOICE); xs.append(time.perf_counter() - t)
        secs = len(x) / sr
    print(f"{len(text):3d} chars  {statistics.median(xs) * 1000:6.0f} ms total  {statistics.median(gs) * 1000:5.0f} ms misaki  "
          f"{secs:4.1f} s of sound  threads={V.THREADS}")
