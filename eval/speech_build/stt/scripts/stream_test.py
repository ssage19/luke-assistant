"""Could Luke show words while they are being said? Streaming recognisers fed 32 ms at a time, as a microphone would.

For each model: how soon after speech starts the first word shows, how soon after speech ends the text stops changing,
how much computing each second of audio costs, and how good the final text is against the offline engine.
usage: stream_test.py <key> [threads]
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from common import NAMES, RATE, ROOT, SET, WAKE, degrade, edits, first_word, manifest, norm, read_wav
import engines as E

MODELS = {
    "nemotron3.5-160ms": "sherpa-onnx-nemotron-3.5-asr-streaming-0.6b-160ms-int8-2026-06-11",
    "unified-240ms": "sherpa-onnx-nemo-parakeet-unified-en-0.6b-int8-streaming-240ms",
    "zipformer-en-2023-06-26": "sherpa-onnx-streaming-zipformer-en-2023-06-26",
    "kroko-en": "sherpa-onnx-streaming-zipformer-en-kroko-2025-08-06",
}


def build(key, threads):
    import sherpa_onnx
    d = E._dir(E.M / MODELS[key])
    pick = lambda stem: str(next(iter(sorted(d.glob(f"{stem}*int8*.onnx")) or sorted(d.glob(f"{stem}*.onnx")))))   # noqa: E731
    return sherpa_onnx.OnlineRecognizer.from_transducer(tokens=str(d / "tokens.txt"), encoder=pick("encoder"), decoder=pick("decoder"),
                                                        joiner=pick("joiner"), num_threads=threads, decoding_method="greedy_search")


def main():
    key = sys.argv[1]
    threads = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    rec = build(key, threads)
    rows = manifest()[::3]
    out = []
    for cond in ("clean", "room10", "far"):
        for r in rows:
            x = degrade(read_wav(SET / "clean" / r["file"]), cond, r["file"], lead=1.0, tail=1.5)
            s0, s1 = 1.0, 1.0 + r["dur"]
            s = rec.create_stream()
            first = stable = None
            last = ""
            cpu = 0.0
            worst = 0.0
            for i in range(0, len(x), 512):
                a = time.perf_counter()
                s.accept_waveform(RATE, x[i:i + 512])
                while rec.is_ready(s):
                    rec.decode_stream(s)
                txt = rec.get_result(s).strip()
                dt = time.perf_counter() - a
                cpu += dt; worst = max(worst, dt)
                now = (i + 512) / RATE
                if txt and first is None:
                    first = now
                if txt != last:
                    last, stable = txt, now
            a = time.perf_counter()
            s.accept_waveform(RATE, np.zeros(int(0.6 * RATE), dtype=np.float32)); s.input_finished()
            while rec.is_ready(s):
                rec.decode_stream(s)
            final = rec.get_result(s).strip()
            out.append(dict(file=r["file"], cond=cond, hyp=final, live=last, first_s=None if first is None else round(first - s0, 2),
                            stable_s=None if stable is None else round(stable - s1, 2), rtf=round(cpu / (len(x) / RATE), 3), worst_ms=round(worst * 1000, 1)))
        print(key, cond, "done", flush=True)
    man = {r["file"]: r for r in manifest()}
    res = {}
    for cond in ("clean", "room10", "far", "all"):
        sel = [o for o in out if cond in (o["cond"], "all")]
        e = n = cmd = ok = named = nok = same = 0
        for o in sel:
            r = man[o["file"]]
            a, b = edits(norm(r["ref"]), norm(o["hyp"]))
            e += a; n += b
            if r["kind"] in ("cmd", "follow"):
                cmd += 1; ok += norm(r["ref"]) == norm(o["hyp"])
            if r["ref"].startswith("luke"):
                named += 1; nok += first_word(o["hyp"]) in WAKE
            same += norm(o["live"]) == norm(o["hyp"])
        f = [o["first_s"] for o in sel if o["first_s"] is not None]
        st = [o["stable_s"] for o in sel if o["stable_s"] is not None]
        res[cond] = dict(n=len(sel), wer=round(100 * e / n, 1), cmd=round(100 * ok / cmd, 1), name=round(100 * nok / named, 1),
                         first_word_after_speech_start_s=dict(med=round(float(np.median(f)), 2), max=round(max(f), 2)),
                         text_settled_after_speech_end_s=dict(med=round(float(np.median(st)), 2), max=round(max(st), 2)),
                         live_text_equals_final_pct=round(100 * same / len(sel), 1),
                         cpu_per_audio_second=round(float(np.mean([o["rtf"] for o in sel])), 3), worst_32ms_step_ms=max(o["worst_ms"] for o in sel))
        print(key, cond, json.dumps(res[cond]), flush=True)
    (ROOT / "results" / f"stream_{key}.json").write_text(json.dumps(dict(key=key, threads=threads, summary=res, rows=out), indent=0), encoding="utf-8")


if __name__ == "__main__":
    main()
