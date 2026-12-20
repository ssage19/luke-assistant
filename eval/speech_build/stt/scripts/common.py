"""Shared pieces for the LUKE hearing study: phrases, degradations, text normalising, scoring.

Everything here runs on this PC. Voices are stock Piper and Kokoro voices; nobody's own voice is used.
"""
import json
import re
import zlib
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parent.parent          # D:\LUKE\eval\speech_build\stt
IFACE = ROOT.parent.parent.parent / "interface"        # read only
SET = ROOT / "testset"
RATE = 16000

# (kind, what is said, what should be written)   kind: cmd = starts with his name, follow = no name, ask, num
PHRASES = [
    ("cmd", "Luke, go to sleep.", "luke go to sleep"),
    ("cmd", "Luke, brief me.", "luke brief me"),
    ("cmd", "Luke, start a session in Yarrow Panel.", "luke start a session in yarrow panel"),
    ("cmd", "Luke, start a session in Stone Under Harbor.", "luke start a session in stone under harbor"),
    ("cmd", "Luke, what's the status of Osprey Bay Models?", "luke what's the status of osprey bay models"),
    ("cmd", "Luke, tell Atlas to go ahead with option two.", "luke tell atlas to go ahead with option two"),
    ("cmd", "Luke, resume the Yarrow Panel session.", "luke resume the yarrow panel session"),
    ("cmd", "Luke, stop.", "luke stop"),
    ("cmd", "Luke, deep mode.", "luke deep mode"),
    ("cmd", "Luke, switch to fast mode.", "luke switch to fast mode"),
    ("cmd", "Luke, remember that the review is on Thursday.", "luke remember that the review is on thursday"),
    ("cmd", "Luke, what does Stone Under Harbor need from me?", "luke what does stone under harbor need from me"),
    ("cmd", "Luke, read the read me in Atlas.", "luke read the readme in atlas"),
    ("cmd", "Luke, does anything need me right now?", "luke does anything need me right now"),
    ("cmd", "Luke, wake up.", "luke wake up"),
    ("cmd", "Luke, look at Yarrow Panel.", "luke look at yarrow panel"),
    ("follow", "Send it.", "send it"),
    ("follow", "Yes, go ahead.", "yes go ahead"),
    ("follow", "Never mind.", "never mind"),
    ("follow", "Go to sleep.", "go to sleep"),
    ("follow", "Brief me.", "brief me"),
    ("follow", "Stop.", "stop"),
    ("follow", "Tell them to use the second option.", "tell them to use the second option"),
    ("follow", "Answer it: use the staging database.", "answer it use the staging database"),
    ("ask", "Luke, what's the weather like in Lisbon tomorrow?", "luke what's the weather like in lisbon tomorrow"),
    ("ask", "Luke, how much memory is the machine using right now?", "luke how much memory is the machine using right now"),
    ("ask", "Luke, can you explain how a transformer attention head works?", "luke can you explain how a transformer attention head works"),
    ("ask", "What time is my first meeting on Monday?", "what time is my first meeting on monday"),
    ("ask", "Luke, why did the build fail last night?", "luke why did the build fail last night"),
    ("ask", "How long would it take to drive from Boston to New York?", "how long would it take to drive from boston to new york"),
    ("num", "Luke, set a reminder for seven forty five tomorrow morning.", "luke set a reminder for 7:45 tomorrow morning"),
    ("num", "Luke, what is three hundred and twelve times nineteen?", "luke what is 312 times 19"),
    ("num", "Luke, the budget is twenty four thousand five hundred dollars.", "luke the budget is $24500"),
    ("num", "Luke, remember the port number is eight seven five zero.", "luke remember the port number is 8750"),
    ("num", "Luke, tell Yarrow Panel to ship version two point three on the fourteenth.", "luke tell yarrow panel to ship version 2.3 on the 14th"),
    ("num", "It was fifteen percent last quarter and twenty two percent this quarter.", "it was 15% last quarter and 22% this quarter"),
]
PIPER_VOICES = ["en_GB-alan-medium", "en_US-ryan-high", "en_US-joe-medium", "en_US-norman-medium"]
KOKORO_VOICES = {"kokoro-george": (26, "gb"), "kokoro-lewis": (27, "gb"), "kokoro-michael": (16, "us"), "kokoro-onyx": (17, "us")}
VOICES = PIPER_VOICES + list(KOKORO_VOICES)
CONDS = ["clean", "room20", "room10", "fan15", "fan5", "far"]
WAKE = ['luke', 'look', 'luc', 'lukes', 'lucas', 'lube', 'duke', 'dook', 'kook', 'looke']     # the page's list (ui/index.html)

# names Luke's server would favour today for these projects (stt_names(): commands + project names)
NAMES = ["Luke", "wake up", "go to sleep", "brief me", "deep mode", "fast mode", "README", "send it",
         "Yarrow Panel", "Stone Under Harbor", "OspreyBayModels", "ATLAS"]


def manifest():
    return json.loads((SET / "manifest.json").read_text(encoding="utf-8"))


def read_wav(path):
    import soundfile as sf
    x, sr = sf.read(str(path), dtype="float32")
    assert sr == RATE and x.ndim == 1
    return x


def _rng(key):
    return np.random.default_rng(zlib.crc32(key.encode()))


def _rms(x):
    return float(np.sqrt(np.mean(x * x)) + 1e-12)


def speech_rms(x):
    """Level of the spoken part only (frames within 25 dB of the loudest)."""
    n = len(x) // 320
    f = np.sqrt(np.mean(x[: n * 320].reshape(n, 320) ** 2, axis=1) + 1e-12)
    return float(np.sqrt(np.mean(f[f > f.max() * 10 ** (-25 / 20)] ** 2)))


def room_noise(n, rng):
    """Pink-ish broadband noise: a quiet room with distant traffic and electronics."""
    w = rng.normal(0, 1, n + 4096)
    b, a = signal.butter(1, 400 / (RATE / 2))            # -6 dB/oct above 400 Hz
    y = signal.lfilter(b, a, w)[4096:] + 0.15 * w[4096:]
    return y / _rms(y)


def fan_noise(n, rng):
    """Laptop fan: low-frequency rumble, a blade tone with harmonics that wobbles, and hiss."""
    w = rng.normal(0, 1, n + 4096)
    b, a = signal.butter(2, 900 / (RATE / 2))
    rumble = signal.lfilter(b, a, w)[4096:]
    t = np.arange(n) / RATE
    f0 = 310 + 6 * np.sin(2 * np.pi * 0.3 * t)
    ph = 2 * np.pi * np.cumsum(f0) / RATE
    tone = sum(np.sin(k * ph) / k for k in (1, 2, 3, 4))
    hiss = signal.lfilter(*signal.butter(2, [2500 / (RATE / 2), 6000 / (RATE / 2)], "band"), w)[4096:]
    y = rumble / _rms(rumble) + 0.35 * tone / _rms(tone) + 0.5 * hiss / _rms(hiss)
    return y / _rms(y)


def rir(rng, rt60=0.45, direct=1.0, reverb=0.9):
    """A synthetic room: direct sound, a few early reflections, an exponentially decaying tail."""
    n = int(rt60 * RATE)
    tail = rng.normal(0, 1, n) * np.exp(-6.9 * np.arange(n) / n)
    tail[: int(0.004 * RATE)] = 0
    tail = tail / np.sqrt(np.sum(tail ** 2)) * reverb
    h = tail.copy()
    h[0] += direct
    for d, g in ((0.007, 0.5), (0.013, -0.4), (0.021, 0.3)):
        h[int(d * RATE)] += g
    return h


def degrade(x, cond, key, lead=0.4, tail=1.0):
    """The clean clip as the page would hand it to the recogniser in a given room: `lead` seconds of room before the
    first word (the pre-roll) and `tail` seconds after the last (the silence that ends an utterance)."""
    rng = _rng(key + "|" + cond)
    x = x.astype(np.float64)
    pad = np.concatenate([np.zeros(int(lead * RATE)), x, np.zeros(int(tail * RATE))])
    if cond == "clean":
        return (pad + rng.normal(0, 1e-4, len(pad))).astype(np.float32)
    if cond == "far":
        y = signal.fftconvolve(pad, rir(rng), mode="full")[: len(pad)]
        y = y / speech_rms(y) * 0.02                                           # quiet: two or three metres from the laptop
        noise = 0.5 * room_noise(len(y), rng) + 0.5 * fan_noise(len(y), rng)
        return (y + noise / _rms(noise) * speech_rms(y) * 10 ** (-15 / 20)).astype(np.float32)
    kind, snr = ("room", int(cond[4:])) if cond.startswith("room") else ("fan", int(cond[3:]))
    noise = room_noise(len(pad), rng) if kind == "room" else fan_noise(len(pad), rng)
    y = pad / speech_rms(pad) * 0.08
    y = y + noise * 0.08 * 10 ** (-snr / 20)
    return np.clip(y, -1, 1).astype(np.float32)


# ---------------------------------------------------------------- text
_NORM = None
FOLD = [(r"\bopen\s*weight\s*models?\b", "osprey bay models"), (r"\bread\s*me\b", "readme"), (r"\beuro\s*panel\b", "yarrow panel"),
        (r"\bokay\b", "ok"), (r"\bnevermind\b", "never mind"), (r"\bper\s*cent\b", "percent"), (r"\bto\s+morrow\b", "tomorrow")]


def norm(text):
    """Whisper's English normaliser (numbers to digits, spelling, punctuation) plus the project names written one way."""
    global _NORM
    if _NORM is None:
        from whisper_normalizer.english import EnglishTextNormalizer
        _NORM = EnglishTextNormalizer()
    t = _NORM(text or "")
    for a, b in FOLD:
        t = re.sub(a, b, t)
    t = re.sub(r"[$\u00a3]", " ", t)                       # "$24500", "24500 dollars" and "7:45", "7.45", "745" count as the same
    t = re.sub(r"\bdollars?\b|\bpercent\b|%", " ", t)
    t = re.sub(r"(?<=\d)[:.,](?=\d)", "", t)
    t = re.sub(r"(\d+)(st|nd|rd|th)\b", r"\1", t)
    t = re.sub(r"(?<=\d) (?=\d)", "", t)                  # "7 45" and "8 7 5 0" as one number
    return re.sub(r"\s+", " ", t).strip()


def edits(ref, hyp):
    r, h = ref.split(), hyp.split()
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
    return d[len(h)], len(r)


def first_word(text):
    w = re.sub(r"[^a-z ]", "", (text or "").lower()).split()
    if w and w[0] == "hey":
        w = w[1:]
    return w[0] if w else ""
