"""Part 2: one recogniser over the whole test set. usage: bench.py <engine> [--sub] [--threads N] [--tag name]

Writes results\\bench_<engine>.json: every clip, every room, what was written and how long it took.
--sub: every third clip and four rooms (for engines too slow to run everything).
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from common import CONDS, ROOT, SET, degrade, manifest, read_wav
import engines as E

M = E.M


def sherpa_dir(name):
    return M / name


def build(key, threads):
    P = lambda n: sherpa_dir("sherpa-onnx-nemo-parakeet-" + n)      # noqa: E731
    if key == "current":
        return E.transducer(E.CUR / "parakeet-tdt-0.6b-v2-int8", threads=threads)
    if key in ("v2-n20", "v2-n15"):
        return E.transducer(E.CUR / "parakeet-tdt-0.6b-v2-int8", threads=threads, score=2.0 if key == "v2-n20" else 1.5)
    if key == "v2-greedy-nonames":
        return E.transducer(E.CUR / "parakeet-tdt-0.6b-v2-int8", names=None, threads=threads)
    if key == "v2-fp16":
        return E.transducer(P("tdt-0.6b-v2-fp16"), threads=threads)
    if key in ("v3", "ultra", "redux"):
        return E.transducer(P(f"tdt-0.6b-{key}-int8"), threads=threads)
    if key in ("v3-nonames", "ultra-nonames", "redux-nonames"):
        return E.transducer(P(f"tdt-0.6b-{key.split('-')[0]}-int8"), names=None, threads=threads)
    if key == "unified":
        return E.transducer(P("unified-en-0.6b-int8-non-streaming"), threads=threads)
    if key == "unified-nonames":
        return E.transducer(P("unified-en-0.6b-int8-non-streaming"), names=None, threads=threads)
    if key == "tdt110m":
        return E.transducer(sherpa_dir("sherpa-onnx-nemo-parakeet_tdt_transducer_110m-en-36000-int8"), threads=threads)
    if key == "cohere-nano":
        import sherpa_onnx
        d = E._dir(M / "sherpa-onnx-cohere-transcribe-2.0-nano-int8")
        enc = next(d.glob("*encoder*.onnx")); dec = next(d.glob("*decoder*.onnx"))
        rec = sherpa_onnx.OfflineRecognizer.from_cohere_transcribe(encoder=str(enc), decoder=str(dec), tokens=str(d / "tokens.txt"),
                                                                   num_threads=threads, language="en")
        return lambda a: _sherpa(rec, a)
    if key == "moonshine-base":
        import sherpa_onnx
        d = E._dir(M / "sherpa-onnx-moonshine-base-en-quantized-2026-02-27")
        enc = next(d.glob("encoder*")); dec = next(d.glob("*decoder*"))
        rec = sherpa_onnx.OfflineRecognizer.from_moonshine_v2(encoder=str(enc), decoder=str(dec), tokens=str(d / "tokens.txt"), num_threads=threads)
        return lambda a: _sherpa(rec, a)
    if key.startswith("fw-"):
        # fw-<model>-<cpu|gpu>[-noprompt]
        parts = key.split("-")
        dev = "cuda" if "gpu" in parts else "cpu"
        name = key[3:].replace("-gpu", "").replace("-cpu", "").replace("-noprompt", "")
        path = E.CUR / name if (E.CUR / name / "model.bin").exists() else M / "fw" / name
        return E.whisper(path, device=dev, compute="float16" if dev == "cuda" else "int8", prompt="noprompt" not in parts)
    raise SystemExit("unknown engine " + key)


def _sherpa(rec, audio):
    s = rec.create_stream()
    s.accept_waveform(16000, audio)
    rec.decode_stream(s)
    return s.result.text.strip()


def main():
    key = sys.argv[1]
    sub = "--sub" in sys.argv
    threads = int(sys.argv[sys.argv.index("--threads") + 1]) if "--threads" in sys.argv else 4
    tag = sys.argv[sys.argv.index("--tag") + 1] if "--tag" in sys.argv else key
    t0 = time.perf_counter()
    f = build(key, threads)
    load = time.perf_counter() - t0
    rows = manifest()
    conds = CONDS
    if sub:
        rows, conds = rows[::3], ["clean", "room10", "fan5", "far"]
    f(np.zeros(16000, dtype=np.float32) + 1e-4)                   # warm up
    out = []
    for c in conds:
        for r in rows:
            x = degrade(read_wav(SET / "clean" / r["file"]), c, r["file"])
            a = time.perf_counter()
            hyp = f(x)
            out.append(dict(file=r["file"], cond=c, hyp=hyp, ms=round((time.perf_counter() - a) * 1000, 1), audio_s=round(len(x) / 16000, 2)))
        print(tag, c, "done", flush=True)
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / f"bench_{tag}.json").write_text(json.dumps(dict(engine=key, threads=threads, sub=sub, load_s=round(load, 2), rows=out), indent=0), encoding="utf-8")


if __name__ == "__main__":
    main()
