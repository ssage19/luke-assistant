"""Shared helpers for the speech study. Nothing here writes outside this folder or changes Luke."""
import io
import re
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
IFACE = Path(r"D:\LUKE\interface")
sys.stdout.reconfigure(encoding="utf-8")

# The five sentences every candidate voice speaks (samples\<engine>__<voice>__s1..s5.wav and __all.wav).
FIVE = [
    "Good evening, Mister Hale. Nothing is waiting on you right now.",
    "Yarrow Panel is rebuilding the clock-in connection, and its test run is about halfway through.",
    "Memory is roughly two thirds full, and the graphics card is steady at sixty-eight degrees.",
    "I would recommend the second option, because it is considerably easier to reverse if the migration goes wrong.",
    "Shall I tell that session to proceed, or would you rather look at the results first?",
]

SUBS = {"mr": "mister", "mrs": "missus", "dr": "doctor", "st": "saint", "ok": "okay", "readme": "read me", "2": "two",
        "68": "sixty eight", "halfway": "half way"}


def _digits_to_words(text):
    """The recogniser writes '53' or '3 minutes'; the voice was asked to say 'fifty-three'. Count those as the same words."""
    from luke_say import number, ordinal
    text = re.sub(r"\b(\d+)(?:st|nd|rd|th)\b", lambda m: ordinal(m.group(1)), text)
    text = re.sub(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s?%", lambda m: number(m.group(1)) + " percent", text)
    text = re.sub(r"(\d+(?:\.\d+)?)\s?GB\b", lambda m: number(m.group(1)) + " gigabytes", text)
    return re.sub(r"\d+(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?", lambda m: number(m.group(0)), text)


def norm(text):
    text = _digits_to_words(text).replace("YarrowPanel", "Yarrow Panel").replace("Yarrowpanel", "Yarrow Panel")
    text = re.sub(r"[^a-z0-9' ]+", " ", text.lower().replace("’", "'"))
    out = []
    for w in text.replace("'", "").split():
        out.extend(SUBS.get(w, w).split())
    return out


def errors(ref, hyp):
    """(words wrong, words in the reference): word-level edit distance, as eval\\stt_bench does it."""
    r, h = norm(ref), norm(hyp)
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
    return d[len(h)], len(r)


_rng = np.random.default_rng(7)


def far_field(x):
    """As a laptop microphone across a room would get it (same recipe as eval\\stt_bench\\bench_stt.far_field)."""
    n = int(0.45 * 16000)
    ir = _rng.normal(0, 1, n) * np.exp(-np.arange(n) / (0.09 * 16000))
    ir[0] = 6.0
    y = np.convolve(x, ir / np.abs(ir).sum() * 3)[: len(x)]
    y = y / (np.abs(y).max() + 1e-9) * 0.12
    noise = _rng.normal(0, 1, len(y))
    noise = np.convolve(noise, np.ones(8) / 8, mode="same")
    return (y + noise * (np.sqrt(np.mean(y ** 2)) / np.sqrt(np.mean(noise ** 2))) * 10 ** (-12 / 20)).astype(np.float32)


def to16k(x, sr):
    if sr == 16000:
        return np.asarray(x, dtype=np.float32)
    n = int(len(x) * 16000 / sr)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def read_wav_bytes(b):
    with wave.open(io.BytesIO(b)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        if w.getnchannels() > 1:
            x = x.reshape(-1, w.getnchannels()).mean(axis=1)
        return x, w.getframerate()


def save_wav(path, x, sr):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(int(sr))
        w.writeframes((np.clip(np.asarray(x, dtype=np.float32), -1, 1) * 32767).astype(np.int16).tobytes())


def edges(x, sr, db=-40.0):
    """(leading silence s, trailing silence s, duration s): silence = below `db` relative to the clip's peak."""
    x = np.asarray(x, dtype=np.float32)
    if not len(x):
        return 0.0, 0.0, 0.0
    win = max(1, int(sr * 0.01))
    env = np.sqrt(np.convolve(x ** 2, np.ones(win) / win, mode="same"))
    thr = (np.abs(x).max() + 1e-9) * 10 ** (db / 20)
    loud = np.nonzero(env > thr)[0]
    if not len(loud):
        return len(x) / sr, 0.0, len(x) / sr
    return loud[0] / sr, (len(x) - 1 - loud[-1]) / sr, len(x) / sr


_STT = {}


def hear(x, sr, far=False):
    """Luke's own recogniser (interface\\luke_stt.py, Parakeet) loaded in this process: audio -> text."""
    if "m" not in _STT:
        sys.path.insert(0, str(IFACE))
        import luke_stt
        _STT["m"] = luke_stt
    y = to16k(x, sr)
    peak = np.abs(y).max() + 1e-9
    y = y / peak * 0.5
    y = np.concatenate([np.zeros(3200, np.float32), y, np.zeros(3200, np.float32)])
    if far:
        y = far_field(y)
    return _STT["m"].text(y)


# ---- the page's own text handling, ported line for line from ui\index.html (forSpeech, makeSpeaker) ----
TITLE_END = re.compile(r"(?:^|[\s(“\"])(?:Mr|Mrs|Ms|Dr|Prof|Sr|Jr|St|vs)\.\s*$")
FIRST_RE = re.compile(r"^[\s\S]*?(?:[.!?…:,;—][\"')\]]?(?=\s)|\n+)")
LATER_RE = re.compile(r"^[\s\S]*?(?:[.!?…:][\"')\]]?(?=\s)|\n+)")


def for_speech(t):
    t = re.sub(r"\bMr\.(?=\s)", "Mister", t)
    t = re.sub(r"\bMrs\.(?=\s)", "Missus", t)
    t = re.sub(r"\bDr\.(?=\s)", "Doctor", t)
    t = re.sub(r"\bProf\.(?=\s)", "Professor", t)
    t = re.sub(r"```[\s\S]*?```", " code block omitted. ", t)
    t = re.sub(r"`([^`]+)`", r"\1", t)
    t = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", t)
    t = re.sub(r"[#*_>|]", " ", t)
    t = re.sub(r"(^|\s)-+(\s|$)", r"\1\2", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:1200]


class Speaker:
    """makeSpeaker(): feed(acc, final) returns the pieces the page would send to /speak at this moment."""

    def __init__(self, first_min=16, later_min=24, first_re=FIRST_RE, later_re=LATER_RE):
        self.spoken, self.pend, self.first = 0, "", True
        self.first_min, self.later_min, self.first_re, self.later_re = first_min, later_min, first_re, later_re

    def feed(self, acc, final=False):
        out = []
        rest = acc[self.spoken:]
        while True:
            m = (self.first_re if self.first else self.later_re).match(rest)
            if not m:
                break
            piece = m.group(0)
            if acc[: self.spoken + len(piece)].count("```") % 2 == 1:
                break
            self.spoken += len(piece); rest = acc[self.spoken:]; self.pend += piece
            if TITLE_END.search(self.pend):
                continue
            t = for_speech(self.pend)
            if len(t) >= (self.first_min if self.first else self.later_min):
                out.append(t); self.pend = ""; self.first = False
        if final:
            self.pend += rest; self.spoken = len(acc)
            t = for_speech(self.pend)
            if t:
                out.append(t)
            self.pend = ""
        return out


def pitch_hz(x, sr):
    """Median speaking pitch (autocorrelation, voiced frames only): a rough, machine-made description of how deep a voice is."""
    y = to16k(x, sr)
    n, hop = 640, 320
    lo, hi = 16000 // 320, 16000 // 60          # 320 Hz .. 60 Hz
    out = []
    peak = np.abs(y).max() + 1e-9
    for i in range(0, len(y) - n, hop):
        f = y[i:i + n]
        if np.sqrt(np.mean(f ** 2)) < 0.08 * peak:
            continue
        f = f - f.mean()
        ac = np.correlate(f, f, mode="full")[n - 1:]
        if ac[0] <= 0:
            continue
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] / ac[0] > 0.45:
            out.append(16000 / k)
    return round(float(np.median(out)), 0) if out else None
