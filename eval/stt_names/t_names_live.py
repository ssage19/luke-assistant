"""Through the running Luke: sentences naming the board's projects (stock voices, with room echo and fan noise) posted to
/transcribe as the page posts them; how many come back with the name? And /brain/context for tonight's sentence.
Run before and after a change to compare.    ..\\..\\interface\\server-venv\\Scripts\\python.exe t_names_live.py
"""
import io
import json
import urllib.request
import wave

import numpy as np

from common import *  # noqa: F401,F403


def wav_bytes(x):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes((np.clip(x * 2.0, -1, 1) * 32767).astype(np.int16).tobytes())
    return b.getvalue()


def transcribe(x):
    rq = urllib.request.Request(L + "/transcribe", data=wav_bytes(x), method="POST")
    rq.add_header("Content-Type", "audio/wav")
    return json.load(urllib.request.urlopen(rq, timeout=60)).get("text", "")


names = [n for n in board_names() if n.upper() != "LUKE"]
print("board:", names)
hit = tot = 0
for i, n in enumerate(names):
    for j, t in enumerate(TEMPLATES):
        v = VOICES[(i + j) % len(VOICES)]
        x = synth(t.format(n=spoken_name(n)), v)
        for cond, y in (("clean", x), ("far12", far(x, 12, seed=i * 7 + j))):
            out = transcribe(y)
            ok = squash(n) in squash(out)
            hit += ok; tot += 1
            if not ok:
                print(f"   missed {cond} {v[:14]}: {out!r}")
print(f"names heard through /transcribe: {hit} of {tot}")
key = json.load(urllib.request.urlopen(L + "/term/key"))["key"]
rq = urllib.request.Request(L + "/brain/context?said=" + urllib.parse.quote("is there anything I need to do for the anger?"))
rq.add_header("X-Luke-Key", key)
ctx = json.load(urllib.request.urlopen(rq, timeout=30))["text"]
print("context line:", next((ln for ln in ctx.splitlines() if ln.startswith("SOUNDS LIKE")), "(none)"))
