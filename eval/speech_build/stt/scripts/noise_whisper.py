"""The same 60 short noises as short_rule_fix.py, and 3 s of fan and room sound, through Whisper on the GPU and
through today's engine: what does each write when nobody spoke?"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from common import RATE, ROOT, _rng, fan_noise, room_noise
import bench as B

rng = _rng("bursts")
clips = []
for k in range(60):
    n = int(rng.uniform(0.25, 0.8) * RATE)
    kind = k % 4
    t = np.arange(n) / RATE
    if kind == 0:
        b = rng.normal(0, 1, n) * np.exp(-t / 0.08)
    elif kind == 1:
        b = np.sin(2 * np.pi * rng.uniform(80, 200) * t) * np.exp(-t / 0.15)
    elif kind == 2:
        b = rng.normal(0, 1, n) * np.hanning(n)
    else:
        f = rng.uniform(300, 900)
        b = (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(4 * np.pi * f * t)) * np.hanning(n)
    b = b / (np.sqrt(np.mean(b ** 2)) + 1e-9) * rng.uniform(0.03, 0.15)
    x = room_noise(n + int(1.3 * RATE), rng) * 0.002
    x[int(0.3 * RATE):int(0.3 * RATE) + n] += b
    clips.append(x.astype(np.float32))
steady = [(fan_noise(3 * RATE, rng) * a).astype(np.float32) for a in (0.01, 0.03, 0.06)] + [(room_noise(3 * RATE, rng) * a).astype(np.float32) for a in (0.005, 0.02)]
res = {}
for key in sys.argv[1:]:
    f = B.build(key, 4)
    a = [f(x) for x in clips]
    b = [f(x) for x in steady]
    res[key] = dict(bursts_with_text=sum(bool(t) for t in a), bursts_starting_luke=sum(t.lower().startswith(("luke", "hey luke")) for t in a),
                    examples=sorted(set(t for t in a if t))[:12], steady_noise_with_text=sum(bool(t) for t in b), steady_examples=[t for t in b if t])
    print(key, json.dumps(res[key]), flush=True)
(ROOT / "results" / "noise_text.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
