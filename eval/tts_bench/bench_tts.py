"""How clearly does each of Luke's voices speak, and how long does it take to make a sentence?

Clarity is measured, not judged by ear: each sentence is spoken by the voice, then written back down by Luke's own
speech recogniser (Parakeet), clean and as heard across a room. Fewer words wrong = better enunciated.
Samples are saved in samples\\ so a person can listen and choose.

  python bench_tts.py
"""
import io
import json
import re
import statistics as st
import sys
import time
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, r"D:\LUKE\interface")
sys.path.insert(0, str(HERE.parent / "stt_bench"))
sys.stdout.reconfigure(encoding="utf-8")
import bench_stt as S      # noqa: E402  (far_field, errors)
import luke_server as L    # noqa: E402
import luke_stt            # noqa: E402
import luke_voice as V     # noqa: E402

SENTENCES = [
    "Nothing is waiting on you right now, Mister Hale.",
    "Yarrow Panel is rebuilding the clock-in connection, and its test run is about halfway through.",
    "The particularly intricate architecture requires thorough, deliberate verification.",
    "Stone Under Harbor finished thirty minutes ago and reported no errors.",
    "Memory is roughly two thirds full, and the graphics card is steady at sixty-eight degrees.",
    "I would recommend the second option, because it is easier to reverse.",
    "Shall I tell that session to proceed with the migration?",
    "Statistically, the sixth schedule should be the most straightforward.",
    "I cannot tell from here whether the build succeeded.",
    "Good evening. Three sessions are running, and one of them needs your decision.",
]
SAMPLE = "Good evening, Mister Hale. Nothing is waiting on you right now. Yarrow Panel is rebuilding the clock-in connection, and its test run is about halfway through."


def to16k(x, sr):
    n = int(len(x) * 16000 / sr)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def piper(text, voice):
    with wave.open(io.BytesIO(L.synth_wav(text, voice, 1.0))) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0, w.getframerate()


def save(path, x, sr):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


voices = {"piper alan (now)": lambda t: piper(t, "en_GB-alan-medium")}
for name in V.names():
    voices[name] = (lambda t, name=name: V.samples(t, name))
(HERE / "samples").mkdir(exist_ok=True)
results = {}
for name, speak in voices.items():
    speak("Warm up.")
    err = {"clean": 0, "far": 0}
    words = 0
    rtf, wait, wpm = [], [], []
    for text in SENTENCES:
        t = time.time(); x, sr = speak(text); took = time.time() - t
        dur = len(x) / sr
        rtf.append(took / dur); wait.append(took); wpm.append(len(text.split()) / dur * 60)
        y = to16k(x, sr) * 0.5
        y = np.concatenate([np.zeros(3200, np.float32), y, np.zeros(3200, np.float32)])
        for kind, audio in (("clean", y), ("far", S.far_field(y))):
            e, n = S.errors(text, luke_stt.text(audio))
            err[kind] += e
        words += n
    x, sr = speak(SAMPLE)
    save(HERE / "samples" / (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") + ".wav"), x, sr)
    results[name] = {"wrong_clean_pct": round(100 * err["clean"] / words, 1), "wrong_far_pct": round(100 * err["far"] / words, 1),
                     "median_wait_s": round(st.median(wait), 2), "times_faster_than_speech": round(1 / st.median(rtf), 1), "words_per_min": round(st.median(wpm))}
    r = results[name]
    print(f"{name:28} words wrong: clean {r['wrong_clean_pct']:4}%  across a room {r['wrong_far_pct']:4}%   wait per sentence {r['median_wait_s']}s "
          f"({r['times_faster_than_speech']}x faster than speech)   pace {r['words_per_min']} words/min", flush=True)
(HERE / "results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
