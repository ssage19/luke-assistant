"""What does misaki (Kokoro's own text-to-phoneme step) really need at run time? Hide torch and see if it still works,
and report its memory and start-up time on its own.

  venv\\Scripts\\python.exe misaki_deps_try.py [hide]
"""
import importlib.abc
import sys
import time

import psutil
sys.stdout.reconfigure(encoding="utf-8")

HIDE = ("torch", "spacy_curated_transformers", "curated_transformers", "transformers", "torchaudio")


class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path, target=None):
        if name.split(".")[0] in HIDE:
            raise ImportError(name + " is hidden for this test")
        return None


if "hide" in sys.argv:
    sys.meta_path.insert(0, Block())
me = psutil.Process()
r0 = me.memory_info().rss
t = time.perf_counter()
from misaki import en, espeak
g2p = en.G2P(trf=False, british=True, fallback=espeak.EspeakFallback(british=True))
ph, _ = g2p("Luke passed seventeen tokens in 3 seconds, Mister Hale; the GPU is at 46 degrees and Oathfield's playtest is waiting.")
print("ready in", round(time.perf_counter() - t, 2), "s; memory added", round((me.memory_info().rss - r0) / 1e6), "MB")
print(ph)
print("torch loaded:", "torch" in sys.modules, "| spacy loaded:", "spacy" in sys.modules)
ts = []
for s in ["Nothing needs you right now,", "Yarrow Panel is rebuilding the clock-in connection, and its test run is about halfway through.",
          "I would recommend the second option, because it is considerably easier to reverse if the migration goes wrong."] * 5:
    t = time.perf_counter(); g2p(s); ts.append(time.perf_counter() - t)
print("per sentence ms: median", round(sorted(ts)[len(ts) // 2] * 1000, 1), "max", round(max(ts) * 1000, 1))
