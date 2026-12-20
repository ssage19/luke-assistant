"""The boost once wrote "Luke Luke Luke" over the quiet around short phrases. Does favouring the project names properly
write them over quiet or noise? Short phrases with the page's real lead-in (0.67 s) and a 1.0 s tail, and noise alone."""
import numpy as np

from common import *  # noqa: F401,F403
import bench as B

SHORT = ["Yes.", "No.", "Send it.", "Luke, yes.", "Go ahead.", "Thanks.", "Proceed.", "Okay.", "Luke, go to sleep.", "Hmm."]
rng = np.random.default_rng(5)
clips = []
for i, t in enumerate(SHORT):
    for v in VOICES:
        x = synth(t, v)[3200:-3200]
        y = np.concatenate([np.zeros(10720, np.float32), x, np.zeros(16000, np.float32)])
        clips.append((t, v, "quiet", y))
        clips.append((t, v, "far12", far(y, 12, seed=i)))
for k in range(12):
    n = np.convolve(rng.normal(0, 1, 32000), np.ones(8) / 8, mode="same").astype(np.float32) * 0.01 * (1 + k % 3)
    clips.append(("", "-", "noise", n))

import luke_stt as S
for label in ("today (greedy pieces)", "BPE + case variants", "commands as today, names fixed"):
    h = B.CONFIGS[label]
    named, grew = [], []
    for t, v, cond, x in clips:
        out = S._repair(B.decode(x, h))           # as the server hands it on
        if any(squash(n) in squash(out) for n in B.names):
            named.append(f"{cond} {v[:12]}: {t!r} -> {out!r}")
        if len(norm(out).split()) > len(norm(t).split()) + 1:
            grew.append(f"{cond} {v[:12]}: {t!r} -> {out!r}")
    print(f"{label}: {len(clips)} clips, a project name written {len(named)} times, text grew {len(grew)} times")
    for line in named[:8] + grew[:8]:
        print("    ", line)
