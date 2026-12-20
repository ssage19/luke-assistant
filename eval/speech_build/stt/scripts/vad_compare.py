"""The page's level-based cutter against a neural one (Silero VAD v5, from the sherpa-onnx release) on the same streams.

The neural cutter keeps the page's own logic (pre-roll, start run, end-of-speech wait) and only replaces the question
"is this block loud?" with "does this block contain speech?" (probability over 0.5).
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort

sys.path.insert(0, str(Path(__file__).parent))
from common import RATE, ROOT, _rng, fan_noise, room_noise
from vadport import BLOCK, PageVad
import capture_sim as C

SESS = ort.InferenceSession(str(ROOT / "models" / "silero_vad_v5.onnx"), providers=["CPUExecutionProvider"])
COST = []


def probs(x):
    """Speech probability for each 32 ms block (Silero v5: 512 samples plus the 64 before them)."""
    state = np.zeros((2, 1, 128), dtype=np.float32)
    ctx = np.zeros(64, dtype=np.float32)
    out = []
    for b in range(len(x) // BLOCK):
        blk = x[b * BLOCK:(b + 1) * BLOCK].astype(np.float32)
        a = time.perf_counter()
        p, state = SESS.run(None, {"input": np.concatenate([ctx, blk])[None, :], "state": state, "sr": np.array(16000, dtype=np.int64)})
        COST.append(time.perf_counter() - a)
        ctx = blk[-64:]
        out.append(float(p[0][0]))
    return out


class NeuralVad(PageVad):
    def __init__(self, thr=0.5, **kw):
        super().__init__(**kw)
        self.thr = thr
        self.pr = None

    def feed(self, block, speaking=False, busy=False):
        # same bookkeeping as the page, with the loudness test replaced
        i = self.n
        self.n += 1
        loud = self.pr[i] > self.thr
        p = self.p
        if self.utt is None:
            self.pre.append(i)
            if len(self.pre) > p["preroll"]:
                self.pre.pop(0)
            self.run = self.run + 1 if loud else 0
            if self.run >= p["start"]:
                self.barge = speaking or busy
                self.utt = self.pre[-p["bpre"]:] if self.barge else self.pre[:]
                self.pre, self.voiced, self.quiet, self.run = [], self.run, 0, 0
            return None
        self.utt.append(i)
        if loud:
            self.voiced += 1; self.quiet = 0
        else:
            self.quiet += 1
        if self.quiet >= p["end"] or len(self.utt) >= p["max"]:
            u = dict(first=self.utt[0], last=self.utt[-1], voiced=self.voiced, barge=self.barge, sent_at=i, kept=self.voiced >= p["minv"])
            self.utt, self.voiced, self.quiet, self.barge = None, 0, 0, False
            self.out.append(u)
            return u
        return None


def run_neural(x, **kw):
    v = NeuralVad(**kw)
    v.pr = probs(x)
    for b in range(len(x) // BLOCK):
        v.feed(x[b * BLOCK:(b + 1) * BLOCK])
    return v.out


def capture(r, how, vadkw, **skw):
    x, s0, s1 = C.stream(r, **skw)
    utts = (run_neural(x, **vadkw) if how == "neural" else C.run_page(x, **vadkw))
    kept = [u for u in utts if u["kept"] and u["last"] * BLOCK > s0 - RATE]
    if not kept:
        return dict(C.score(r, ""), heard=False, lost_start_ms=None, delay_ms=None, split=False)
    u = kept[0]
    text = C.REC(x[u["first"] * BLOCK:(u["last"] + 1) * BLOCK])
    rec = C.score(r, text)
    rec.update(heard=True, lost_start_ms=max(0.0, (u["first"] * BLOCK - s0) / 16.0), delay_ms=((u["sent_at"] + 1) * BLOCK - s1) / 16.0, split=len(kept) > 1)
    return rec


def false_starts(y, how, **kw):
    utts = run_neural(y, **kw) if how == "neural" else C.run_page(y, **kw)
    return dict(utterances=len(utts), sent_to_recogniser=sum(u["kept"] for u in utts), seconds_captured=round(sum(u["last"] - u["first"] + 1 for u in utts) * 0.032, 1))


def main():
    res = {}
    L = {"normal 0.03": dict(level=0.03, noise_rms=0.002),
         "across the room (echo) 0.02 + fan 0.004": dict(level=0.02, noise="fan", noise_rms=0.004, reverb=True),
         "quiet 0.015 + fan 0.006 (SNR 8 dB)": dict(level=0.015, noise="fan", noise_rms=0.006),
         "name -12 dB, normal 0.03": dict(level=0.03, noise_rms=0.002, name_db=-12)}
    HOW = {"level, as now": ("page", {}), "neural, preroll 12, end 32": ("neural", {}),
           "neural, preroll 20, end 32": ("neural", dict(preroll=20)), "neural, preroll 20, end 20 (640 ms)": ("neural", dict(preroll=20, end=20))}
    t = {}
    for ln, lk in L.items():
        for hn, (how, kw) in HOW.items():
            t[f"{ln} | {hn}"] = C.agg([capture(r, how, kw, **lk) for r in C.CMD[::2]])
    C.show("V1 commands with his name: level-based against neural cutting (64 clips each)", t); res["V1"] = t

    # sounds that are not speech
    t = {}
    n = 30 * RATE
    rng = _rng("nonspeech")
    quiet = room_noise(n, rng) * 0.002
    typing = quiet.copy()
    for k in range(120):                                   # key taps: 15 ms bursts, irregular, over 20 s
        at = int((4 + k * 0.17 + rng.uniform(-0.04, 0.04)) * RATE)
        m = int(0.015 * RATE)
        typing[at:at + m] += rng.normal(0, 1, m) * np.exp(-np.arange(m) / (m / 4)) * rng.uniform(0.08, 0.2)
    fan = quiet.copy(); fan[5 * RATE:] += fan_noise(n - 5 * RATE, rng) * 0.03
    thump = quiet.copy()
    for k in range(6):                                     # a door, a cup set down: 150 ms low thuds
        at = int((4 + k * 3.7) * RATE); m = int(0.15 * RATE)
        thump[at:at + m] += np.sin(2 * np.pi * 90 * np.arange(m) / RATE) * np.exp(-np.arange(m) / (m / 5)) * 0.3
    music = quiet.copy()
    tt = np.arange(n - 4 * RATE) / RATE                      # a tune from another room: notes with harmonics
    notes = [220, 247, 262, 294, 330, 294, 262, 247]
    f = np.array([notes[int(s * 2) % 8] for s in tt])
    ph = 2 * np.pi * np.cumsum(f) / RATE
    music[4 * RATE:] += (np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.3 * np.sin(3 * ph)) * 0.02 * (0.6 + 0.4 * np.sin(2 * np.pi * 4 * tt) ** 2)
    for nm, y in (("typing, 20 s", typing), ("fan starting (rms 0.03), 25 s", fan), ("six thuds", thump), ("tune from another room, 26 s", music)):
        y = y[: len(y) - len(y) % BLOCK].astype(np.float32)
        t[f"{nm} | level, as now"] = false_starts(y, "page")
        t[f"{nm} | neural"] = false_starts(y, "neural")
    C.show("V2 sounds that are not speech: what each cutter passes on", t); res["V2"] = t
    res["neural_cost_ms_per_32ms_block"] = dict(median=round(float(np.median(COST)) * 1000, 3), p99=round(float(np.percentile(COST, 99)) * 1000, 3))
    print("\nneural cost per 32 ms block (ms, one CPU thread pool, machine busy):", res["neural_cost_ms_per_32ms_block"])
    (ROOT / "results" / "vad_compare.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
