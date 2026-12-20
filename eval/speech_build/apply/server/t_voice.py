"""In-process checks of the installed interface\\luke_voice.py and luke_say.py (Luke's server is not involved).

  interface\\server-venv\\Scripts\\python.exe t_voice.py [nomisaki]

`nomisaki` hides misaki, to show the fall-back to the lexicon and what it logs.
"""
import importlib.abc
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, r"D:\LUKE\interface")
sys.path.insert(0, r"D:\LUKE\eval\speech_build\tts")
sys.stdout.reconfigure(encoding="utf-8")

if "nomisaki" in sys.argv:
    class Block(importlib.abc.MetaPathFinder):
        def find_spec(self, name, path, target=None):
            if name.split(".")[0] == "misaki":
                raise ImportError("misaki is hidden for this test")
            return None
    sys.meta_path.insert(0, Block())

import numpy as np

import luke_say
import luke_voice as V
from common import edges, errors, hear

ok = []


def check(name, cond, detail=""):
    ok.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + name + (("  | " + str(detail)) if detail != "" else ""), flush=True)


G = "kokoro-george (British)"
B = "kokoro-george+daniel (British blend)"
print("threads", V.THREADS, "| voices", V.names())
check("the graphics card is not involved (no torch, no cuda provider)", "torch" not in sys.modules)
check("12 threads", V.THREADS == 12)
check("both blends are offered", all(b in V.names() for b in V.BLENDS), V.STATE)
t = time.perf_counter(); V.prepare(); print("misaki step:", round(time.perf_counter() - t, 1), "s", V.STATE)
t = time.perf_counter(); V.warm(G); print("engine + first sentence:", round(time.perf_counter() - t, 1), "s")
if "nomisaki" in sys.argv:
    check("without misaki the lexicon path is used and said so", V.STATE["g2p"].startswith("lexicon only") and V.STATE["last"] == "lexicon", V.STATE)
else:
    check("misaki is in use", V.STATE["g2p"] == "misaki" and V.STATE["last"] == "misaki", V.STATE)
check("ready() after warm", V.ready(G) and not V.ready("nobody"))

worst = 0
heards = []
for text in ["Luke passed seventeen tokens in three seconds, using two gigabytes.",
             "Three sessions are running; two questions and fifty-three items are waiting.",
             "What's next, Mister Hale? That's the last of it.",
             luke_say.spoken("VRAM is at 2.4/15.9 GB and the GPU is steady at 46°C.")]:
    t = time.perf_counter()
    x, sr = V.samples(text, G)
    dt = time.perf_counter() - t
    h = hear(x, sr)
    e, n = errors(text.replace("V ram", "VRAM"), h)
    worst = max(worst, e)
    print(f"   {e}/{n} wrong in {dt:.2f} s | heard: {h}")
    heards.append(h.lower())
if "nomisaki" in sys.argv:
    check("lexicon only: 'Luke', \"what's\" and \"that's\" are spoken (the six added lines)", "luke" in heards[0] and "what's" in heards[2] and "that's" in heards[2], "plurals and other missing words are still skipped, and logged")
else:
    check("every word is spoken (at most 1 wrong a sentence)", worst <= 1, f"worst {worst}")

# a long text in one request: nothing may be cut off (the model takes 510 sounds at a time)
long = ("Good evening, Mister Hale. Yarrow Panel is rebuilding the clock-in connection, and its test run is about halfway through. "
        "Stone Under Harbor finished twenty minutes ago without errors, and the only warning is an unused import in the router file, which is harmless. "
        "Memory is roughly two thirds full, and the graphics card is steady at sixty eight degrees. "
        "I would recommend the second option, because it is considerably easier to reverse if the migration goes wrong, and it leaves the old table in place until you are satisfied. "
        "Shall I tell that session to proceed, or would you rather look at the results first?")
x, sr = V.samples(long, G, 1.1)
h = hear(x, sr)
e, n = errors(long, h)
check("a long text in one request is spoken to the end", e <= max(3, n // 20) and "first" in h.lower()[-40:], f"{e}/{n} wrong, {len(x) / sr:.1f} s | ...{h[-60:]}")
one = "This single sentence has no stop at all and simply keeps going " + ", and then it goes on a little further" * 9 + " until it ends here"
x, sr = V.samples(one, G, 1.1)
h = hear(x, sr)
e, n = errors(one, h)
check("one very long sentence is cut at commas, not dropped", e <= max(3, n // 10) and "ends here" in h.lower(), f"{e}/{n} wrong, {len(one)} characters | ...{h[-50:]}")

# blends
x, sr = V.samples("Good evening, Mister Hale. Nothing is waiting on you right now.", B)
h = hear(x, sr)
e, n = errors("Good evening, Mister Hale. Nothing is waiting on you right now.", h)
xg, _ = V.samples("Good evening, Mister Hale. Nothing is waiting on you right now.", G)
check("a blend speaks, and is not simply George", e <= 1 and (len(x) != len(xg) or float(np.abs(x - xg).max()) > 0.01), f"{e}/{n} wrong | heard: {h}")

# abandoning
alive = {"v": True}
x, _ = V.samples("This will not be said.", G, 1.0, lambda: False)
check("a request abandoned before it starts returns nothing", len(x) == 0)
res = {}
def go():
    t0 = time.perf_counter()
    res["x"], _ = V.samples(long, G, 1.0, lambda: alive["v"])
    res["dt"] = time.perf_counter() - t0
th = threading.Thread(target=go); th.start()
time.sleep(0.4); alive["v"] = False; th.join()
t = time.perf_counter(); full, _ = V.samples(long, G, 1.0); full_dt = time.perf_counter() - t
check("a request abandoned part-way stops early and returns nothing", len(res["x"]) == 0 and res["dt"] < full_dt * 0.7, f"stopped after {res['dt']:.2f} s; the whole text takes {full_dt:.2f} s")
check("wav() gives no bytes when abandoned", V.wav("Not said.", G, 1.0, lambda: False) == b"")
check("an unknown stock voice still raises (the server falls back)", not V.known("kokoro-nobody"))
print(V.STATE)
print(f"\n{sum(ok)} of {len(ok)} pass")
sys.exit(0 if all(ok) else 1)
