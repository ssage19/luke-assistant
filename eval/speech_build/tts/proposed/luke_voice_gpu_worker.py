"""Luke's Kokoro voices on the graphics card, in a process of their own (PyTorch Kokoro, hexgrad/Kokoro-82M, Apache 2.0).

Started by luke_voice.py when a Kokoro voice is in use and the card has room; if it cannot start, or stops, Luke
carries on with the CPU voice. Stock voices only (and weighted mixes of stock voices): nothing here copies a person.

Protocol (stdin/stdout, binary): the parent writes one JSON line {"id", "text", "voice", "speed"}; this process answers
with one JSON line {"id", "sr", "n", "ms"} followed by n little-endian 16-bit samples, or {"id", "error"}.
The first line it prints is {"ready": true, "device": ..., "free_mb": ...} or {"ready": false, "why": ...}.

Run with the Python that has torch + kokoro installed:   python luke_voice_gpu_worker.py [--min-free-mb 3000] [--device cuda]
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def say(obj, pcm=b""):
    sys.stdout.buffer.write(json.dumps(obj).encode("utf-8") + b"\n" + pcm)
    sys.stdout.buffer.flush()


def main():
    a = sys.argv[1:]
    min_free = int(a[a.index("--min-free-mb") + 1]) if "--min-free-mb" in a else 3000
    device = a[a.index("--device") + 1] if "--device" in a else "cuda"
    if "--hf-home" in a:
        os.environ["HF_HOME"] = a[a.index("--hf-home") + 1]
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    try:
        import numpy as np
        import torch
        if device == "cuda":
            if not torch.cuda.is_available():
                return say({"ready": False, "why": "no CUDA device"})
            free, _total = torch.cuda.mem_get_info()
            if free / 1e6 < min_free:
                return say({"ready": False, "why": f"only {free / 1e6:.0f} MB of graphics memory free"})
        from kokoro import KPipeline
        pipe = KPipeline(lang_code="b", repo_id="hexgrad/Kokoro-82M", device=device)
        voices = {}

        def voice(spec):                      # "bm_george" or "bm_george*0.6+bm_daniel*0.4"
            if spec not in voices:
                parts = []
                for term in spec.split("+"):
                    name, _, w = term.partition("*")
                    parts.append((pipe.load_voice(name.strip()), float(w or 1.0)))
                tot = sum(w for _, w in parts)
                voices[spec] = sum(v * (w / tot) for v, w in parts)
            return voices[spec]

        def synth(text, spec, speed):
            out = [r.audio.cpu().numpy() for r in pipe(text, voice=voice(spec), speed=speed, split_pattern=None)]
            return np.concatenate(out) if out else np.zeros(0, dtype=np.float32)
        synth("Ready.", "bm_george", 1.0)
        free = torch.cuda.mem_get_info()[0] / 1e6 if device == "cuda" else None
        say({"ready": True, "device": device, "free_mb": None if free is None else round(free),
             "used_mb": round(torch.cuda.max_memory_allocated() / 1e6) if device == "cuda" else 0})
    except Exception as e:  # noqa: BLE001
        return say({"ready": False, "why": f"{type(e).__name__}: {e}"[:300]})
    for line in sys.stdin.buffer:
        try:
            req = json.loads(line)
        except ValueError:
            continue
        if req.get("quit"):
            break
        t = time.perf_counter()
        try:
            x = synth(str(req["text"])[:2000], str(req.get("voice") or "bm_george"), float(req.get("speed") or 1.0))
            pcm = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
            say({"id": req.get("id"), "sr": 24000, "n": len(pcm) // 2, "ms": round((time.perf_counter() - t) * 1000)}, pcm)
        except Exception as e:  # noqa: BLE001  (out of memory on a shared card lands here: the parent falls back to the CPU)
            say({"id": req.get("id"), "error": f"{type(e).__name__}: {e}"[:300]})
            if "out of memory" in str(e).lower():
                break


if __name__ == "__main__":
    main()
