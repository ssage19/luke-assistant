"""Which made-up "soft name" does the recogniser still hear when the lead-in keeps it? Stock voice through Luke's own
/speak and /transcribe. Two ways of making it: the name as its own clip ("Luke." + pause + rest), or the first part of
the whole sentence turned down and a pause put after it."""
import io
import json
import sys
import urllib.request
import wave

import numpy as np

B = "http://127.0.0.1:8750"


def speak(text, voice="en_US-ryan-high"):
    req = urllib.request.Request(B + "/speak", data=json.dumps({"text": text, "voice": voice, "rate": 0.95}).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r, wave.open(io.BytesIO(r.read())) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
        sr = w.getframerate()
    n = int(len(x) * 16000 / sr)
    return np.interp(np.arange(n) * sr / 16000, np.arange(len(x)), x).astype(np.float32)


def hear(x):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    req = urllib.request.Request(B + "/transcribe", data=buf.getvalue(), headers={"Content-Type": "audio/wav"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["text"]


rng = np.random.default_rng(0)
sil = lambda s: np.zeros(int(s * 16000), np.float32)          # noqa: E731
voice = sys.argv[1] if len(sys.argv) > 1 else "en_US-ryan-high"
for sent in ("Luke, go to sleep.", "Luke, brief me.", "Luke, start a session in Yarrow Panel."):
    whole = speak(sent, voice)
    rest = speak(sent[6].upper() + sent[7:], voice)
    name = speak("Luke.", voice)
    lvl = np.sqrt(np.mean(whole[np.abs(whole) > 0.003] ** 2))
    on = int(np.argmax(np.abs(whole) > 0.02))
    print(f"\n{sent}  level {lvl:.3f}, first sound at {on / 16000:.2f} s, whole {len(whole) / 16000:.2f} s")
    for g, soft, pause in ((0.26, 1.0, 0.0), (0.26, 0.15, 0.3), (0.10, 0.33, 0.3), (0.07, 0.5, 0.3), (0.07, 0.5, 0.0), (0.05, 0.6, 0.3)):
        a = np.concatenate([sil(1.0), name * g * soft, sil(pause), rest * g, sil(0.8)])
        k = on + int(0.36 * 16000)
        b = np.concatenate([sil(1.0), whole[:k] * g * soft, sil(pause), whole[k:] * g, sil(0.8)])
        a = a + rng.normal(0, 0.0004, len(a)).astype(np.float32); b = b + rng.normal(0, 0.0004, len(b)).astype(np.float32)
        print(f"  voice {g * lvl:.3f} name x{soft} pause {pause}:  own clip -> {hear(a)!r:45}  turned down -> {hear(b)!r}")
