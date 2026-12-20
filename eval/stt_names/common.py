"""Shared parts of the project-name hearing bench (2026-12-16, after "the anger" was written for The Anchored).

Stock voices only (Luke's own /speak), never the user's voice. Audio is cached in wav\\ so each idea re-runs fast.
"""
import hashlib
import io
import json
import re
import sys
import urllib.request
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
IFACE = HERE.parents[1] / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
WAV = HERE / "wav"
WAV.mkdir(exist_ok=True)
L = "http://127.0.0.1:8750"

VOICES = ["en_GB-alan-medium", "en_US-ryan-high", "en_US-joe-medium", "en_US-norman-medium",
          "kokoro-george (British)", "kokoro-michael (American)", "kokoro-lewis (British)"]
COMMANDS = ["Luke", "wake up", "go to sleep", "brief me", "README", "send it", "proceed"]


def board_names():
    rows = json.load(urllib.request.urlopen(L + "/board", timeout=30)).get("projects", [])
    return [r["name"] for r in rows if re.fullmatch(r"[A-Za-z][A-Za-z ]{2,30}", r.get("name") or "")][:12]


def spoken_name(n):
    """How a name sits in the middle of a sentence: 'The Anchored' -> 'the Anchored'."""
    w = n.split()
    return " ".join([w[0].lower()] + w[1:]) if len(w) > 1 and w[0].lower() in ("the", "a", "an") else n


TEMPLATES = ["Is there anything I need to do for {n}?", "Tell {n} to proceed.", "What is {n} working on right now?",
             "Can you check on {n} for me?", "Luke, how is {n} doing?", "Let {n} carry on with the plan."]
DECOYS = ["Insert a new row into the table.", "I answered all the emails this morning.", "The answer is forty two.",
          "Put the yarrow tea on the panel.", "What's the weather like today?", "Remember to buy milk on the way home.",
          "Read me the last message.", "How is the machine holding up?", "Is there anything I need to do for the anger?",
          "The answers were wrong in the test.", "Turn on the confirm production file for both boards."]


def synth(text, voice):
    key = hashlib.sha1(f"{voice}|{text}".encode()).hexdigest()[:16]
    f = WAV / f"{key}.npy"
    if f.exists():
        return np.load(f)
    rq = urllib.request.Request(L + "/speak", data=json.dumps({"text": text, "voice": voice}).encode(), method="POST")
    rq.add_header("Content-Type", "application/json")
    b = urllib.request.urlopen(rq, timeout=120).read()
    with wave.open(io.BytesIO(b)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    n = int(len(x) * 16000 / sr)
    x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    x = np.concatenate([np.zeros(3200, np.float32), x * 0.5, np.zeros(3200, np.float32)])
    np.save(f, x)
    return x


_rng = np.random.default_rng(11)


def far(x, snr_db=12, seed=0):
    """Room echo and fan noise, as eval\\stt_bench\\bench_stt.far_field, with a chosen distance to the noise."""
    rng = np.random.default_rng(seed)
    n = int(0.45 * 16000)
    ir = rng.normal(0, 1, n) * np.exp(-np.arange(n) / (0.09 * 16000))
    ir[0] = 6.0
    y = np.convolve(x, ir / np.abs(ir).sum() * 3)[: len(x)]
    y = y / (np.abs(y).max() + 1e-9) * 0.12
    noise = np.convolve(rng.normal(0, 1, len(y)), np.ones(8) / 8, mode="same")
    return (y + noise * (np.sqrt(np.mean(y ** 2)) / np.sqrt(np.mean(noise ** 2))) * 10 ** (-snr_db / 20)).astype(np.float32)


_ID = {}


def bpe(word):
    """The model's own pieces for one word: SentencePiece BPE merges in vocabulary order (609 of 609 words matched)."""
    if not _ID:
        import luke_stt as S
        d = S.model_folder()
        for line in (d / "tokens.txt").read_text(encoding="utf-8").splitlines():
            if line.strip():
                p, i = line.rsplit(" ", 1)
                _ID[p] = int(i)
    parts = list("▁" + word)
    if any(c not in _ID for c in parts):
        return None
    while True:
        best = None
        for k in range(len(parts) - 1):
            m = parts[k] + parts[k + 1]
            if m in _ID and (best is None or _ID[m] < _ID[best[1]]):
                best = (k, m)
        if not best:
            return parts
        parts[best[0]:best[0] + 2] = [best[1]]


def bpe_phrase(phrase):
    out = []
    for w in phrase.split():
        p = bpe(w)
        if p is None:
            return None
        out += p
    return " ".join(out)


def variants(name):
    """The ways the model may write a name mid-sentence: as listed, article lowercased, all lowercase, words capitalised."""
    w = name.split()
    vs = [name, " ".join(x.capitalize() for x in w), name.lower()]
    if len(w) > 1 and w[0].lower() in ("the", "a", "an"):
        vs.append(" ".join([w[0].lower()] + w[1:]))
        vs.append(" ".join([w[0].lower()] + [x.capitalize() for x in w[1:]]))
    if len(w) > 1:
        vs.append(" ".join([w[0]] + [x.lower() for x in w[1:]]))
    seen, out = set(), []
    for v in vs:
        if v not in seen:
            seen.add(v); out.append(v)
    return out


def squash(t):
    return re.sub(r"[^a-z0-9]", "", t.lower())


def norm(t):
    return " ".join(re.sub(r"[^a-z0-9' ]+", " ", t.lower().replace("’", "'")).split())


def items(names):
    """(kind, text, name or None, voice, condition, audio) for every sentence x voice x condition."""
    out = []
    sents = [("name", t.format(n=spoken_name(n)), n) for n in names for t in TEMPLATES] + [("decoy", d, None) for d in DECOYS]
    for i, (kind, text, n) in enumerate(sents):
        for j, v in enumerate(VOICES):
            if (i + j) % 2:                      # half the voices per sentence keeps the run short and still mixes them
                continue
            x = synth(text, v)
            for cond, snr in (("clean", None), ("far12", 12), ("far6", 6)):
                out.append((kind, text, n, v, cond, x if snr is None else far(x, snr, seed=i * 31 + j)))
    return out
