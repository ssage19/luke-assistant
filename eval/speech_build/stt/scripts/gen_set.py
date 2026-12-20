"""Render the test phrases with stock Piper and Kokoro voices (read from interface\\voice, never written there)."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

sys.path.insert(0, str(Path(__file__).parent))
from common import IFACE, KOKORO_VOICES, PHRASES, PIPER_VOICES, RATE, SET

PIPER = IFACE / "voice" / "piper" / "piper" / "piper.exe"
KDIR = IFACE / "voice" / "kokoro" / "kokoro-multi-lang-v1_0"
PV = {}
SPEED = 1.1                                   # a little quicker than the reading pace: conversational


def to16k(x, sr):
    x = signal.resample_poly(x.astype(np.float64), RATE, sr) if sr != RATE else x
    x = x / (np.abs(x).max() + 1e-9) * 0.5
    # trim leading/trailing digital silence so that every clip starts and ends on speech
    env = np.abs(x) > 0.004
    idx = np.flatnonzero(env)
    return x[max(0, idx[0] - 160): idx[-1] + 160].astype(np.float32)


def main():
    (SET / "clean").mkdir(parents=True, exist_ok=True)
    rows = []
    for v in PIPER_VOICES:
        for i, (kind, say, ref) in enumerate(PHRASES):
            out = SET / "clean" / f"{v}__{i:02d}.wav"
            if not out.exists():
                import io, wave
                from piper import PiperVoice, SynthesisConfig
                if v not in PV:
                    PV[v] = PiperVoice.load(str(IFACE / "voice" / "models" / f"{v}.onnx"))
                buf = io.BytesIO()
                with wave.open(buf, "wb") as wf:
                    PV[v].synthesize_wav(say, wf, syn_config=SynthesisConfig(length_scale=round(1 / SPEED, 3)))
                buf.seek(0)
                x, sr = sf.read(buf, dtype="float32")
                sf.write(str(out), to16k(x, sr), RATE, subtype="PCM_16")
            rows.append({"voice": v, "i": i, "kind": kind, "say": say, "ref": ref, "file": out.name})
        print("piper", v, flush=True)
    import sherpa_onnx
    eng = {}
    for v, (sid, accent) in KOKORO_VOICES.items():
        if accent not in eng:
            k = sherpa_onnx.OfflineTtsKokoroModelConfig(
                model=str(KDIR / "model.onnx"), voices=str(KDIR / "voices.bin"), tokens=str(KDIR / "tokens.txt"),
                lexicon=str(SET.parent / "kokoro_lex" / f"lexicon-{accent}-en.txt"), data_dir=str(KDIR / "espeak-ng-data"), dict_dir=str(KDIR / "dict"),
                lang="en-gb" if accent == "gb" else "en-us")
            eng[accent] = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(
                model=sherpa_onnx.OfflineTtsModelConfig(kokoro=k, num_threads=6, provider="cpu"), max_num_sentences=1))
        for i, (kind, say, ref) in enumerate(PHRASES):
            out = SET / "clean" / f"{v}__{i:02d}.wav"
            if not out.exists():
                a = eng[accent].generate(say, sid=sid, speed=SPEED)
                sf.write(str(out), to16k(np.asarray(a.samples, dtype=np.float32), a.sample_rate), RATE, subtype="PCM_16")
            rows.append({"voice": v, "i": i, "kind": kind, "say": say, "ref": ref, "file": out.name})
        print("kokoro", v, flush=True)
    for r in rows:
        r["dur"] = round(sf.info(str(SET / "clean" / r["file"])).duration, 2)
    (SET / "manifest.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    d = [r["dur"] for r in rows]
    print(len(rows), "clips; seconds min/median/max", min(d), sorted(d)[len(d) // 2], max(d))


if __name__ == "__main__":
    main()
