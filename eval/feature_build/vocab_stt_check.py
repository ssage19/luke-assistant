"""Does putting new names on Luke's vocabulary list change how the recogniser hears them?
Three made-up names (Vantor, Oathfield, Orrin) spoken by four Piper voices, clean and far-field, transcribed by
luke_stt (Parakeet) with the usual favoured list and with the usual list plus luke_vocab.hotwords().
Also sentences that only SOUND like the names, to see whether favouring them makes him hear a name that was not said.
   D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe vocab_stt_check.py   -> vocab_stt_results.json
Does not import luke_server (no profile read, no server touched); CPU only.
"""
import io
import json
import re
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
IFACE = HERE.parents[1] / "interface"
sys.path.insert(0, str(IFACE))
import luke_stt  # noqa: E402
import luke_vocab  # noqa: E402

try:
    from piper import PiperVoice, SynthesisConfig
except Exception:  # noqa: BLE001
    from piper_tts import PiperVoice, SynthesisConfig

VOICES = ["en_GB-alan-medium", "en_US-ryan-high", "en_US-joe-medium", "en_US-norman-medium"]
NAMED = [("Luke, what is Vantor doing", "vantor"), ("Luke, open Oathfield", "oathfield"), ("Luke, tell Orrin to wait", "orrin")]
CONTROL = [("Luke, what is still leaking", "vantor"), ("Luke, open both fields", "oathfield"), ("Luke, tell him to wait", "orrin"),
           ("Luke, give me more time", "orrin"), ("Luke, he took an oath in the field", "oathfield")]
# What stt_names() in luke_server.py gives without the profile: his name and commands, plus two project names.
BASE = ["Luke", "wake up", "go to sleep", "brief me", "deep mode", "fast mode", "README", "send it", "Yarrow Panel", "Stone Under Harbor"]


def far_field(x, seed):
    """bench_stt.far_field with a fixed seed per clip, so both conditions hear exactly the same audio."""
    rng = np.random.default_rng(seed)
    n = int(0.45 * 16000)
    ir = rng.normal(0, 1, n) * np.exp(-np.arange(n) / (0.09 * 16000))
    ir[0] = 6.0
    y = np.convolve(x, ir / np.abs(ir).sum() * 3)[: len(x)]
    y = y / (np.abs(y).max() + 1e-9) * 0.12
    noise = rng.normal(0, 1, len(y))
    noise = np.convolve(noise, np.ones(8) / 8, mode="same")
    return (y + noise * (np.sqrt(np.mean(y ** 2)) / np.sqrt(np.mean(noise ** 2))) * 10 ** (-12 / 20)).astype(np.float32)


_V = {}


def say(text, voice):
    if voice not in _V:
        _V[voice] = PiperVoice.load(str(IFACE / "voice" / "models" / (voice + ".onnx")))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        _V[voice].synthesize_wav(text, wf, syn_config=SynthesisConfig(length_scale=1.0, sentence_silence=0.25))
    with wave.open(io.BytesIO(buf.getvalue())) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    n = int(len(x) * 16000 / sr)
    x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    return np.concatenate([np.zeros(3200, np.float32), x * 0.5, np.zeros(3200, np.float32)])


def has(text, name):
    return name in re.sub(r"[^a-z]", "", text.lower())


def main():
    vocab = luke_vocab.Vocab(Path(tempfile.mkdtemp(prefix="luke_vocab_stt_")) / "vocab.json")     # never the real list
    for w in ("Vantor", "Oathfield", "Orrin"):
        assert vocab.add_word(w)["ok"]
    with_names = BASE + vocab.hotwords()
    luke_stt.text(np.zeros(16000, np.float32), BASE)                                               # load once
    print("pieces:", {w: luke_stt.pieces(w) for w in vocab.hotwords()})
    rows, tally = [], {}
    for kind, items in (("named", NAMED), ("control", CONTROL)):
        for si, (sentence, name) in enumerate(items):
            for vi, voice in enumerate(VOICES):
                clean = say(sentence, voice)
                for cond, audio in (("clean", clean), ("far", far_field(clean, 1000 + si * 10 + vi))):
                    a, b = luke_stt.text(audio, BASE), luke_stt.text(audio, with_names)
                    rows.append({"kind": kind, "said": sentence, "voice": voice, "cond": cond, "without": a, "with": b,
                                 "name_without": has(a, name), "name_with": has(b, name), "luke_without": a.lower().startswith("luke"), "luke_with": b.lower().startswith("luke")})
                    for k, hit in (("without", has(a, name)), ("with", has(b, name))):
                        t = tally.setdefault((kind, cond, k), [0, 0])
                        t[0] += hit; t[1] += 1
                    print(f"{kind:7} {cond:5} {voice:20} said: {sentence!r}\n      without: {a!r}\n      with:    {b!r}")
    print()
    for (kind, cond, k), (hit, n) in sorted(tally.items()):
        print(f"{kind:7} {cond:5} names {k:7}: name written {hit}/{n}" + ("   (should be 0: the name was not said)" if kind == "control" else ""))
    same = sum(r["without"] == r["with"] for r in rows if r["kind"] == "control")
    print("control sentences unchanged by the longer list:", same, "/", sum(r["kind"] == "control" for r in rows))
    print("starts with Luke: without", sum(r["luke_without"] for r in rows), "with", sum(r["luke_with"] for r in rows), "of", len(rows))
    (HERE / "vocab_stt_results.json").write_text(json.dumps({"base": BASE, "added": vocab.hotwords(), "rows": rows}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
