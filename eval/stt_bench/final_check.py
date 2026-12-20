"""The configuration Luke now runs: Parakeet with his real name list, as luke_server.transcribe uses it."""
import io
import re
import statistics as st
import sys
import time
import wave

import numpy as np

import bench_stt as B

sys.stdout.reconfigure(encoding="utf-8")
import luke_server as L   # noqa: E402

names = L.stt_names()
print("names favoured:", ", ".join(names))


def wav_bytes(x):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    return b.getvalue()


real, luke = B.load_real(), B.load_luke()
sets = {"real clean": real, "real far-field": [(k, B.far_field(x), t) for k, x, t in real],
        "luke clean": luke, "luke far-field": [(k, B.far_field(x), t) for k, x, t in luke]}
for engine in ("parakeet", "base.en"):
    for label, items in sets.items():
        err = words = exact = name_ok = rep = 0
        times = []
        for k, x, ref in items:
            t = time.time()
            hyp = L.transcribe(wav_bytes(x), engine)["text"]
            times.append(time.time() - t)
            e, n = B.errors(ref, hyp)
            err += e; words += n; exact += e == 0
            name_ok += bool(re.match(r"\W*luke\b", hyp, re.I)) if ref.startswith("Luke") else 0
            rep += bool(re.search(r"\b(\w+)(?:\W+\1){2,}", hyp, re.I))
        ln = sum(1 for _, _, r in items if r.startswith("Luke"))
        print(f"{engine:9} {label:15} words wrong {100 * err / words:5.1f}%  sentences exact {exact:2}/{len(items)}" + (f"  'Luke' heard {name_ok}/{ln}" if ln else "") + f"  stutters {rep}  median {st.median(times):.2f}s")

rng = np.random.default_rng(5)
noises = {"silence": np.zeros(32000), "white noise": rng.normal(0, 0.1, 32000), "a knock": np.concatenate([np.zeros(8000), rng.normal(0, 0.5, 1200), np.zeros(16000)]),
          "a hum": 0.05 * np.sin(2 * np.pi * 120 * np.arange(48000) / 16000), "a tone": 0.3 * np.sin(2 * np.pi * 440 * np.arange(24000) / 16000),
          "keyboard-like clicks": np.concatenate([np.concatenate([rng.normal(0, 0.3, 300), np.zeros(2500)]) for _ in range(10)])}
print("what Parakeet writes for sounds that are not speech:")
for name, x in noises.items():
    print(f"   {name:22} -> {L.transcribe(wav_bytes(x.astype(np.float32) + rng.normal(0, 0.002, len(x)).astype(np.float32)), 'parakeet')['text']!r}")
