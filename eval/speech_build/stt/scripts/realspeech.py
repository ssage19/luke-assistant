"""Cross-check on real human recordings (the public LibriSpeech clips already in eval\\stt_bench: read speech, not the
user's voice), clean and as the earlier bench's far-field simulation hears them. usage: realspeech.py <engine> ..."""
import json
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, edits, norm
import bench as B

REAL = ROOT.parent.parent / "stt_bench" / "librispeech"
rng = np.random.default_rng(11)


def far_field(x):
    """Copied from eval\\stt_bench\\bench_stt.py so the numbers are comparable with that study."""
    n = int(0.45 * 16000)
    ir = rng.normal(0, 1, n) * np.exp(-np.arange(n) / (0.09 * 16000))
    ir[0] = 6.0
    y = np.convolve(x, ir / np.abs(ir).sum() * 3)[: len(x)]
    y = y / (np.abs(y).max() + 1e-9) * 0.12
    noise = rng.normal(0, 1, len(y))
    noise = np.convolve(noise, np.ones(8) / 8, mode="same")
    return (y + noise * (np.sqrt(np.mean(y ** 2)) / np.sqrt(np.mean(noise ** 2))) * 10 ** (-12 / 20)).astype(np.float32)


def main():
    refs = json.loads((REAL / "refs.json").read_text(encoding="utf-8"))
    clips = []
    for k, text in refs.items():
        f = REAL / (k + ".flac")
        if f.exists():
            x, sr = sf.read(str(f), dtype="float32")
            clips.append((k, x, text, far_field(x)))
    out = {}
    for key in sys.argv[1:]:
        f = B.build(key, 4)
        f(clips[0][1])
        for cond, idx in (("clean", 1), ("far", 3)):
            e = n = 0
            ts = []
            for c in clips:
                a = time.perf_counter(); hyp = f(c[idx]); ts.append((time.perf_counter() - a) * 1000 / (len(c[1]) / 16000))
                p, q = edits(norm(c[2]), norm(hyp)); e += p; n += q
            out[f"{key} | {cond}"] = dict(clips=len(clips), wer=round(100 * e / n, 1), ms_per_audio_second=round(float(np.median(ts))))
            print(f"{key:28s} {cond:6s} {len(clips)} real recordings  WER {100*e/n:5.1f}%   {np.median(ts):5.0f} ms per second of audio", flush=True)
        del f
    p = ROOT / "results" / "realspeech.json"
    old = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    old.update(out)
    p.write_text(json.dumps(old, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
