"""Part 3a: how fast can Kokoro be made on this machine? Each configuration runs in its own process.

  venv\\Scripts\\python.exe kokoro_speed.py sherpa <threads> [int8] [cuda]
  venv\\Scripts\\python.exe kokoro_speed.py torch <cuda|cpu>
  venv\\Scripts\\python.exe kokoro_speed.py all          (runs every configuration and writes results\\kokoro_speed.json)
"""
import json
import os
import statistics as st
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ.setdefault("HF_HOME", str(HERE / "models" / "hf"))
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

import numpy as np   # noqa: E402
import psutil        # noqa: E402

from common import FIVE, IFACE, edges   # noqa: E402

F32 = IFACE / "voice" / "kokoro" / "kokoro-multi-lang-v1_0"
INT8 = HERE / "models" / "kokoro-int8-multi-lang-v1_0" / "kokoro-int8-multi-lang-v1_0"
CLAUSE = "Nothing needs you right now,"
LONG = " ".join(FIVE[1:4])          # three sentences in one request, to time the first chunk of a streamed reply


def gpu_used_mb():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout
        return int(out.strip().splitlines()[0])
    except Exception:  # noqa: BLE001
        return None


def measure(speak, stream=None):
    me = psutil.Process()
    speak("Warm up."); speak("A second warm up sentence, a little longer than the first.")
    per, rtf = [], []
    for _ in range(2):
        for s in FIVE:
            t = time.perf_counter(); x, sr = speak(s); took = time.perf_counter() - t
            per.append(took); rtf.append(took / (len(x) / sr))
    cl = []
    for _ in range(5):
        t = time.perf_counter(); speak(CLAUSE); cl.append(time.perf_counter() - t)
    r = {"sentence_s_median": round(st.median(per), 3), "sentence_s_max": round(max(per), 3), "rtf_median": round(st.median(rtf), 3),
         "first_clause_s": round(st.median(cl), 3), "rss_mb": round(me.memory_info().rss / 1e6)}
    if stream:
        firsts = []
        for _ in range(3):
            firsts.append(stream(LONG))
        r["three_sentences_first_chunk_s"] = round(st.median([f[0] for f in firsts]), 3)
        r["three_sentences_total_s"] = round(st.median([f[1] for f in firsts]), 3)
    return r


def sherpa(threads, int8=False, provider="cpu"):
    import sherpa_onnx
    d = INT8 if int8 else F32
    t = time.perf_counter()
    k = sherpa_onnx.OfflineTtsKokoroModelConfig(
        model=str(d / ("model.int8.onnx" if int8 else "model.onnx")), voices=str(d / "voices.bin"), tokens=str(d / "tokens.txt"),
        lexicon=str(d / "lexicon-gb-en.txt"), data_dir=str(d / "espeak-ng-data"), dict_dir=str(d / "dict"), lang="en-gb")
    cfg = sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(kokoro=k, num_threads=threads, provider=provider), max_num_sentences=1)
    tts = sherpa_onnx.OfflineTts(cfg)
    tts.generate("Hello.", sid=26, speed=1.0)
    load = time.perf_counter() - t

    def speak(text):
        a = tts.generate(text, sid=26, speed=1.0)
        return np.asarray(a.samples, dtype=np.float32), a.sample_rate

    def stream(text):
        t0 = time.perf_counter(); first = []

        def cb(samples, progress):
            if not first:
                first.append(time.perf_counter() - t0)
            return 1
        tts.generate(text, sid=26, speed=1.0, callback=cb)
        return first[0], time.perf_counter() - t0
    r = measure(speak, stream)
    r["load_and_first_s"] = round(load, 2)
    return r


def torch_kokoro(device):
    import torch
    from kokoro import KPipeline
    g0 = gpu_used_mb()
    t = time.perf_counter()
    pipe = KPipeline(lang_code="b", repo_id="hexgrad/Kokoro-82M", device=device)
    voice = pipe.load_voice("bm_george")

    def speak(text):
        parts = [r.audio.cpu().numpy() for r in pipe(text, voice=voice, speed=1.0, split_pattern=None)]
        return np.concatenate(parts).astype(np.float32), 24000
    speak("Hello.")
    load = time.perf_counter() - t

    def stream(text):
        t0 = time.perf_counter(); first = None
        for r in pipe(text, voice=voice, speed=1.0, split_pattern=r"(?<=[.!?])\s+"):
            r.audio.cpu()
            if first is None:
                first = time.perf_counter() - t0
        return first, time.perf_counter() - t0
    r = measure(speak, stream)
    r["load_and_first_s"] = round(load, 2)
    if device == "cuda":
        r["torch_gpu_peak_mb"] = round(torch.cuda.max_memory_allocated() / 1e6)
        r["torch_gpu_reserved_mb"] = round(torch.cuda.memory_reserved() / 1e6)
        g1 = gpu_used_mb()
        r["nvidia_smi_delta_mb"] = None if g0 is None or g1 is None else g1 - g0
    return r


def main():
    a = sys.argv[1:]
    if a[0] == "sherpa":
        r = sherpa(int(a[1]), "int8" in a, "cuda" if "cuda" in a else "cpu")
    elif a[0] == "torch":
        r = torch_kokoro(a[1])
    else:
        configs = [["sherpa", str(n)] for n in (1, 2, 4, 6, 8, 12, 16, 24)] + [["sherpa", str(n), "int8"] for n in (4, 8, 16)] + \
                  [["sherpa", "8", "cuda"], ["torch", "cuda"], ["torch", "cpu"]]
        out = {}
        for c in configs:
            p = subprocess.run([sys.executable, __file__] + c, capture_output=True, text=True)
            line = [ln for ln in p.stdout.splitlines() if ln.startswith("{")]
            out[" ".join(c)] = json.loads(line[-1]) if line else {"error": (p.stderr or p.stdout)[-600:]}
            print(" ".join(c), out[" ".join(c)], flush=True)
            (HERE / "results").mkdir(exist_ok=True)
            (HERE / "results" / "kokoro_speed.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
        return
    r["cpu_percent_other"] = psutil.cpu_percent(interval=0.5)
    print(json.dumps(r))


if __name__ == "__main__":
    main()
