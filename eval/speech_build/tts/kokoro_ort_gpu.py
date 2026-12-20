"""Kokoro's ONNX file (the one Luke already has) run directly on onnxruntime, on the GPU and on the CPU, with phonemes from misaki.

  venv\\Scripts\\python.exe kokoro_ort_gpu.py cuda|cpu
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
import numpy as np
import psutil

from common import FIVE, IFACE, errors, hear

D = IFACE / "voice" / "kokoro" / "kokoro-multi-lang-v1_0"


def gpu_used_mb():
    out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout
    return int(out.strip().splitlines()[0])


def main():
    dev = sys.argv[1]
    g0 = gpu_used_mb()
    import onnxruntime as ort
    if dev == "cuda":
        import torch  # noqa: F401  (its bundled CUDA and cuDNN libraries are what onnxruntime-gpu needs)
        if hasattr(ort, "preload_dlls"):
            ort.preload_dlls()
    so = ort.SessionOptions()
    so.intra_op_num_threads = 8
    prov = [("CUDAExecutionProvider", {"gpu_mem_limit": 2 * 1024 ** 3, "arena_extend_strategy": "kSameAsRequested"}), "CPUExecutionProvider"] if dev == "cuda" else ["CPUExecutionProvider"]
    t = time.perf_counter()
    sess = ort.InferenceSession(str(D / "model.onnx"), so, providers=prov)
    print("providers in use:", sess.get_providers())
    print("inputs:", [(i.name, i.shape, i.type) for i in sess.get_inputs()])
    meta = sess.get_modelmeta().custom_metadata_map
    print("metadata:", {k: v[:60] for k, v in meta.items()})
    tok = {}
    for line in (D / "tokens.txt").read_text(encoding="utf-8").splitlines():
        if line.strip():
            s, i = line.rsplit(" ", 1)
            tok[s] = int(i)
    tok.setdefault(" ", tok.get(" ", 16))
    voices = np.fromfile(D / "voices.bin", dtype=np.float32).reshape(-1, 510, 256)
    from misaki import en, espeak
    g2p = en.G2P(trf=False, british=True, fallback=espeak.EspeakFallback(british=True))
    names = [i.name for i in sess.get_inputs()]

    def speak(text, sid=26):
        ph, _ = g2p(text)
        ids = [tok[c] for c in ph if c in tok][:509]
        feed = {names[0]: np.array([[0] + ids + [0]], dtype=np.int64), names[1]: voices[sid, len(ids)][None, :].astype(np.float32),
                names[2]: np.array([1.0], dtype=np.float32)}
        return sess.run(None, feed)[0].reshape(-1), 24000
    x, sr = speak("Hello there.")
    load = time.perf_counter() - t
    for _ in range(3):
        speak("A second warm up sentence, a little longer than the first.")
    took, rtf = [], []
    for _ in range(3):
        for s in FIVE:
            t = time.perf_counter(); x, sr = speak(s); dt = time.perf_counter() - t
            took.append(dt); rtf.append(dt / (len(x) / sr))
    cl = []
    for _ in range(5):
        t = time.perf_counter(); speak("Nothing needs you right now,"); cl.append(time.perf_counter() - t)
    x, sr = speak(FIVE[1])
    h = hear(x, sr)
    r = {"device": dev, "providers": sess.get_providers(), "sentence_s_median": round(st.median(took), 3), "sentence_s_max": round(max(took), 3),
         "first_three_runs_s": [round(v, 2) for v in took[:5]], "rtf_median": round(st.median(rtf), 3), "first_clause_s": round(st.median(cl), 3),
         "load_s": round(load, 2), "rss_mb": round(psutil.Process().memory_info().rss / 1e6), "nvidia_smi_delta_mb": gpu_used_mb() - g0,
         "check_heard": h, "check_wrong": errors(FIVE[1], h)[0]}
    print(json.dumps(r))
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / f"kokoro_ort_{dev}.json").write_text(json.dumps(r, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
