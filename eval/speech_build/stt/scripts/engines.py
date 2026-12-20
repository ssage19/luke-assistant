"""Recognisers under test. Each returns a function: 16 kHz float32 audio -> text. All run in this process."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import IFACE, NAMES, RATE, ROOT

M = ROOT / "models"
CUR = IFACE / "voice" / "stt"


def _dir(p):
    hit = next(iter(Path(p).rglob("tokens.txt")), None)
    return hit.parent if hit else None


def _pieces(tokens, phrase):
    out = []
    for word in phrase.split():
        rest = "▁" + word
        while rest:
            for n in range(len(rest), 0, -1):
                if rest[:n] in tokens:
                    out.append(rest[:n]); rest = rest[n:]
                    break
            else:
                return None
    return " ".join(out) if out else None


def transducer(folder, names=NAMES, score=2.5, threads=8, method="modified_beam_search", provider="cpu"):
    """The way luke_stt.py builds Parakeet: modified beam search with favoured names. names=None: plain greedy."""
    import sherpa_onnx
    d = _dir(folder)
    q = ".int8" if (d / "encoder.int8.onnx").exists() else (".fp16" if (d / "encoder.fp16.onnx").exists() else "")
    kw = dict(encoder=str(d / f"encoder{q}.onnx"), decoder=str(d / f"decoder{q}.onnx"), joiner=str(d / f"joiner{q}.onnx"),
              tokens=str(d / "tokens.txt"), model_type="nemo_transducer", num_threads=threads, provider=provider)
    if names:
        rec = sherpa_onnx.OfflineRecognizer.from_transducer(decoding_method=method, hotwords_score=score, **kw)
        toks = {line.rsplit(" ", 1)[0] for line in (d / "tokens.txt").read_text(encoding="utf-8").splitlines() if line.strip()}
        fav = "/".join(p for p in (_pieces(toks, n) for n in names) if p)
    else:
        rec = sherpa_onnx.OfflineRecognizer.from_transducer(decoding_method="greedy_search", **kw)
        fav = ""

    def run(audio, stamps=False):
        s = rec.create_stream(hotwords=fav) if fav else rec.create_stream()
        s.accept_waveform(RATE, audio)
        rec.decode_stream(s)
        return (s.result.text.strip(), list(s.result.tokens), list(s.result.timestamps)) if stamps else s.result.text.strip()
    return run


def whisper(path, device="cpu", compute="int8", prompt=True, vad=True, beam=1):
    """The way luke_server.transcribe() calls faster-whisper."""
    if device == "cuda":                       # the CUDA libraries live in this study's own venv
        import os
        nv = Path(sys.prefix) / "Lib" / "site-packages" / "nvidia"
        for b in nv.glob("*/bin"):
            os.add_dll_directory(str(b)); os.environ["PATH"] = str(b) + os.pathsep + os.environ["PATH"]
    from faster_whisper import WhisperModel
    m = WhisperModel(str(path), device=device, compute_type=compute, cpu_threads=8)
    PROMPT = "Luke, what's the status? Hey Luke, open the report. Luke, stop. We were working on Yarrow Panel, Stone Under Harbor, OspreyBayModels, ATLAS."

    def run(audio):
        kw = dict(vad_filter=True, vad_parameters={"min_silence_duration_ms": 300}) if vad else {}
        segs, info = m.transcribe(audio, language="en", beam_size=beam, condition_on_previous_text=False, without_timestamps=True,
                                  initial_prompt=PROMPT if prompt else None, **kw)
        return " ".join(s.text.strip() for s in segs if s.no_speech_prob < 0.6).strip()
    return run


def current():
    return transducer(CUR / "parakeet-tdt-0.6b-v2-int8")
