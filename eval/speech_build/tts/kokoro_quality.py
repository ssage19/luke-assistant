"""Part 3b: Kokoro's speed setting and how it treats punctuation (run on the graphics card so a busy CPU does not matter).

  venv\\Scripts\\python.exe kokoro_quality.py
"""
import json
import os
import statistics as st
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ.setdefault("HF_HOME", str(HERE / "models" / "hf"))
import numpy as np
import torch
from kokoro import KPipeline

from bench_engines import MORE
from common import FIVE, edges, errors, hear, save_wav, to16k

pipe = KPipeline(lang_code="b", repo_id="hexgrad/Kokoro-82M", device="cuda" if torch.cuda.is_available() else "cpu")
VOICES = {"george": pipe.load_voice("bm_george"), "george60-daniel40": pipe.load_voice("bm_george") * 0.6 + pipe.load_voice("bm_daniel") * 0.4}


def speak(text, voice, speed=1.0):
    out = [r.audio.cpu().numpy() for r in pipe(text, voice=VOICES[voice], speed=speed, split_pattern=None)]
    return np.concatenate(out).astype(np.float32), 24000


def longest_pause(x, sr):
    """Longest stretch of silence inside the clip (not at its ends), in seconds."""
    y = to16k(x, sr)
    win = 160
    env = np.sqrt(np.convolve(y ** 2, np.ones(win) / win, mode="same"))
    quiet = env < (np.abs(y).max() * 10 ** (-35 / 20))
    idx = np.nonzero(~quiet)[0]
    if not len(idx):
        return 0.0
    q = quiet[idx[0]: idx[-1]]
    best = run = 0
    for v in q:
        run = run + 1 if v else 0
        best = max(best, run)
    return best / 16000


out = {"speed": {}, "punctuation": {}, "long": {}}
print("--- speed setting (15 sentences each; words wrong clean / across a room; pace)")
for voice in VOICES:
    for speed in (0.85, 0.92, 1.0, 1.1, 1.2):
        wrong = [0, 0]; words = 0; wpm = []
        for s in FIVE + MORE:
            x, sr = speak(s, voice, speed)
            lead, tail, dur = edges(x, sr)
            wpm.append(len(s.split()) / max(0.1, dur - lead - tail) * 60)
            for i, far in enumerate((False, True)):
                wrong[i] += errors(s, hear(x, sr, far))[0]
            words += len(s.split())
        r = {"wrong_clean_pct": round(100 * wrong[0] / words, 1), "wrong_far_pct": round(100 * wrong[1] / words, 1), "wpm": round(st.median(wpm))}
        out["speed"][f"{voice} @ {speed}"] = r
        print(f"   {voice:18} speed {speed:4}: {r}", flush=True)
        if voice == "george" and speed in (0.92, 1.0, 1.1):
            x, sr = speak(" ".join(FIVE[:2]), voice, speed)
            save_wav(HERE / "samples" / "speed" / f"kokoro-george__speed-{speed}.wav", x, sr)

print("--- punctuation: the pause it makes inside 'Nothing is waiting<mark> and Yarrow Panel is halfway through.'")
for mark in ["", ",", ";", ":", " —", " -", "…", "...", ".", " (for now)", "!"]:
    text = f"Nothing is waiting{mark} and Yarrow Panel is halfway through." if mark not in (".", "!") else f"Nothing is waiting{mark} And Yarrow Panel is halfway through."
    ps = [longest_pause(*speak(text, "george")) for _ in range(2)]
    x, sr = speak(text, "george")
    h = hear(x, sr)
    out["punctuation"][mark or "(none)"] = {"pause_s": round(st.median(ps), 2), "heard": h}
    print(f"   {mark or '(none)':10} pause {st.median(ps):.2f}s   heard: {h}", flush=True)

print("--- one long sentence without commas, and the same with commas")
A = ("The plan is to clear the two bad ground vias after routing rather than before because the earlier attempt looped in the router and had to go "
     "back to the starting point that routed cleanly the first time around which cost about two and a half hours.")
B = ("The plan is to clear the two bad ground vias after routing, rather than before, because the earlier attempt looped in the router, and had to go "
     "back to the starting point that routed cleanly the first time around, which cost about two and a half hours.")
for name, text in (("no commas", A), ("with commas", B)):
    x, sr = speak(text, "george")
    lead, tail, dur = edges(x, sr)
    h = hear(x, sr)
    r = {"seconds": round(dur - lead - tail, 1), "wpm": round(len(text.split()) / (dur - lead - tail) * 60), "longest_pause_s": round(longest_pause(x, sr), 2), "wrong": errors(text, h)[0]}
    out["long"][name] = r
    save_wav(HERE / "samples" / "speed" / f"kokoro-george__long-{name.replace(' ', '-')}.wav", x, sr)
    print(f"   {name:12} {r}", flush=True)
(HERE / "results" / "kokoro_quality.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
