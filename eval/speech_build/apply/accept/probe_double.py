"""How often does the recogniser write a short named command twice ("Luke send it. Luke send it.")? Through the running server."""
import io, json, re, sys, time, urllib.request, wave
import numpy as np
sys.path.insert(0, r"D:\LUKE\eval\speech_build\tts")
sys.stdout.reconfigure(encoding="utf-8")
from common import edges, read_wav_bytes, to16k
BASE = "http://127.0.0.1:8750"
rng = np.random.default_rng(3)
import os
PAIRS = eval(os.environ.get("PAIRS", "((0.67, 0.77), (0.3, 0.77), (0.67, 1.0), (0.1, 0.3))"))
NOISE = float(os.environ.get("NOISE", "0.002"))


def post(path, data, ctype):
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": ctype})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def wav16(x):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    return b.getvalue()


CMDS = sys.argv[1:] or ["Luke, send it.", "Luke, stop.", "Luke, yes.", "Luke, go to sleep.", "Luke, brief me.", "Luke, cancel that.", "Luke, no.", "Luke, good night.", "Send it.", "Yes, send it."]
VOICES = ["en_GB-alan-medium", "en_US-ryan-high", "en_US-joe-medium", "en_US-norman-medium", "kokoro-george (British)", "kokoro-michael (American)"]
n = dup = 0
for cmd in CMDS:
    for voice in VOICES:
        body = post("/speak", json.dumps(dict(text=cmd, voice=voice, rate=0.95)).encode(), "application/json")
        x, sr = read_wav_bytes(body); y = to16k(x, sr); lead, tail, dur = edges(y, 16000); y = y[int(lead * 16000):len(y) - int(tail * 16000)]
        y = y / (np.sqrt(np.mean(y ** 2)) + 1e-9) * 0.03
        for lead_s, tail_s in PAIRS:
            full = np.concatenate([np.zeros(int(lead_s * 16000), np.float32), y, np.zeros(int(tail_s * 16000), np.float32)])
            full = (full + rng.normal(0, NOISE, len(full))).astype(np.float32)
            d = json.loads(post("/transcribe", wav16(full), "audio/wav"))
            t = d["text"]; w = re.sub(r"[^a-z' ]+", " ", t.lower()).split(); ref = re.sub(r"[^a-z' ]+", " ", cmd.lower()).split()
            n += 1
            twice = len(w) >= 2 * len(ref) and len(w) % 2 == 0 and w[:len(w) // 2] == w[len(w) // 2:]
            odd = len(w) > len(ref) + 1
            if twice or odd:
                dup += twice
                print(f"  {'TWICE' if twice else 'LONG '} lead {lead_s} tail {tail_s} {voice[:20]:20s} {cmd!r} -> {t!r}", flush=True)
print(f"{dup} of {n} written twice")
