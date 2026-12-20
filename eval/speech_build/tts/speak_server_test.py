"""Runs the proposed synth_wav() (proposed\\speak_server_parts.py) with the real Piper Alan and the proposed Kokoro module,
in this process, and times the things it is meant to change. Luke's server is not touched.

  venv\\Scripts\\python.exe speak_server_test.py
"""
import os
import statistics as st
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ["LUKE_KOKORO_DIR"] = r"D:\LUKE\interface\voice\kokoro\kokoro-multi-lang-v1_0"
os.environ["LUKE_KOKORO_BLENDS"] = str(HERE / "models" / "kokoro-blends" / "voices-luke.bin")
sys.path.insert(0, str(HERE / "proposed"))

from piper import PiperVoice, SynthesisConfig

import luke_say
import luke_voice
import speak_server_parts as P
from common import edges, errors, hear, read_wav_bytes

MODELS = Path(r"D:\LUKE\interface\voice\models")
_V = {}


def get_voice(name):
    if name not in _V:
        _V[name] = PiperVoice.load(str(MODELS / f"{name}.onnx"))
    return _V[name]


CONFIG = {"speech": {"length_scale": 1.0, "sentence_silence": 0.12}}
synth = P.make_synth_wav(luke_say, luke_voice, get_voice, lambda: {p.stem for p in MODELS.glob("*.onnx")}, SynthesisConfig, CONFIG, "en_GB-alan-medium")
ok = []


def check(name, cond, detail=""):
    ok.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (("  | " + str(detail)) if detail != "" else ""), flush=True)


A, G = "en_GB-alan-medium", "kokoro-george (British)"
synth("Warm up.", A); synth("Warm up.", G)
for v in (A, G):
    x, sr = read_wav_bytes(synth("Nothing needs you right now,", v, 0.909))
    lead, tail, _ = edges(x, sr)
    check(f"{v}: a clause starts at once and ends with a short pause", lead <= 0.05 and tail <= 0.16, f"lead {lead:.2f}s tail {tail:.2f}s")
    x, sr = read_wav_bytes(synth("Memory is two thirds full, and the graphics card is steady at sixty-eight degrees.", v, 0.909))
    lead, tail, _ = edges(x, sr)
    check(f"{v}: a sentence ends with a sentence pause", lead <= 0.05 and 0.22 <= tail <= 0.38, f"lead {lead:.2f}s tail {tail:.2f}s")
    raw = "VRAM is at 2.4/15.9 GB and the GPU is steady at 46°C in luke_server.py."
    x, sr = read_wav_bytes(synth(raw, v, 1.0))
    h = hear(x, sr)
    want = luke_say.spoken(raw).replace("V ram", "VRAM").replace("G P U", "GPU")
    e, n = errors(want, h.replace(".py", " dot pie").replace("Luke server", "luke server"))
    check(f"{v}: numbers, units and a file name are spoken", e <= 4, f"{e}/{n} wrong | heard: {h}")
check("nothing to say gives no audio", synth("```\ncode\n```", A) == b"")

# abandoned requests
LONG = ["Yarrow Panel is about halfway through its test run, and Stone Under Harbor finished twenty minutes ago without errors.",
        "Memory is two thirds full, and the graphics card is steady at sixty-eight degrees.",
        "The only warning is an unused import in the router file, which is harmless.",
        "I would recommend the second option, because it is considerably easier to reverse if the migration goes wrong."]
for v in (A, G):
    alone = st.median([(lambda t: (synth("Understood, stopping there.", v), time.perf_counter() - t)[1])(time.perf_counter()) for _ in range(3)])
    res = {}
    for cancel in (False, True):
        page = "w" + str(cancel) + v[:3]
        out = []
        ths = [threading.Thread(target=lambda s=s: out.append(len(synth(s, v, 0.909, P.speak_alive(page, 1))))) for s in LONG]
        for th in ths:
            th.start()
        time.sleep(0.15)
        if cancel:
            P.speak_cancel(page, 2)                         # the window was interrupted: generation 1 is no longer wanted
        t = time.perf_counter(); b = synth("Understood, stopping there.", v, 0.909, P.speak_alive(page, 2)); res[cancel] = time.perf_counter() - t
        for th in ths:
            th.join()
        if cancel:
            check(f"{v}: abandoned sentences return nothing", sum(1 for n in out if n == 0) >= 3 and len(b) > 1000, f"{sum(1 for n in out if n == 0)} of 4 dropped")
    print(f"   {v}: next sentence alone {alone:.2f}s | behind four old ones {res[False]:.2f}s | after they are abandoned {res[True]:.2f}s")
    check(f"{v}: the next reply is not held up by abandoned speech", res[True] < max(res[False] * 0.6, alone * 2.5), f"{res[False]:.2f}s -> {res[True]:.2f}s")
print(f"\n{sum(ok)} of {len(ok)} pass")
