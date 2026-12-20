"""Part 3: one voice per run, in its own process. Speaks the five sample sentences (saved in samples\\) and ten more,
has Luke's own recogniser write them back down (clean, and as heard across a room), and reports speed and memory.

  venv\\Scripts\\python.exe bench_engines.py <label> <kind> [args...]
kinds:  piper <onnx path> [speaker]      kokoro <sid> [threads] [voices.bin]     kitten <sid>      supertonic <sid>
        pocket <reference wav>           kokoro-torch <voice|a+b|a*0.7+b*0.3> <cuda|cpu>           kitten2 <voice>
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

from common import FIVE, IFACE, edges, errors, hear, pitch_hz, save_wav   # noqa: E402

MORE = [
    "Nothing is waiting on you right now, Mister Hale.",
    "The particularly intricate architecture requires thorough, deliberate verification.",
    "Stone Under Harbor finished thirty minutes ago and reported no errors.",
    "Statistically, the sixth schedule should be the most straightforward.",
    "I cannot tell from here whether the build succeeded.",
    "Good evening. Three sessions are running, and one of them needs your decision.",
    "The router looped twice, so it went back to the starting point that routed cleanly before.",
    "Each new token can route to different experts, which is far slower than memory.",
    "Close anything you are not using, but leave the board rebuild alone.",
    "It was last changed about three minutes ago, and it holds fifty-three items.",
]
M = HERE / "models"
KOKORO = IFACE / "voice" / "kokoro" / "kokoro-multi-lang-v1_0"


def gpu_used_mb():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout
        return int(out.strip().splitlines()[0])
    except Exception:  # noqa: BLE001
        return None


def make(kind, a):
    import sherpa_onnx
    if kind == "piper":
        import io
        import wave
        from piper import PiperVoice, SynthesisConfig
        v = PiperVoice.load(a[0])
        sc = SynthesisConfig(speaker_id=int(a[1]) if len(a) > 1 else None, length_scale=1.0, sentence_silence=0.25)

        def speak(text):
            buf = io.BytesIO()
            with wave.open(buf, "wb") as wf:
                v.synthesize_wav(text, wf, syn_config=sc)
            with wave.open(io.BytesIO(buf.getvalue())) as w:
                return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0, w.getframerate()
        return speak
    if kind in ("kokoro", "kokoro-g2p"):
        threads = int(a[1]) if len(a) > 1 else 8
        voices = a[2] if len(a) > 2 else str(KOKORO / "voices.bin")
        k = sherpa_onnx.OfflineTtsKokoroModelConfig(
            model=str(KOKORO / "model.onnx"), voices=voices, tokens=str(KOKORO / "tokens.txt"), lexicon=str(KOKORO / "lexicon-gb-en.txt"),
            data_dir=str(KOKORO / "espeak-ng-data"), dict_dir=str(KOKORO / "dict"), lang="en-gb")
        tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(kokoro=k, num_threads=threads), max_num_sentences=1))
        if kind == "kokoro-g2p":           # phonemes from misaki (the G2P Kokoro was trained with) instead of sherpa-onnx's lexicon lookup
            from misaki import en, espeak
            g2p = en.G2P(trf=False, british=True, fallback=espeak.EspeakFallback(british=True))
            sid = int(a[0])

            def speak(text):
                ph, _ = g2p(text)
                g = sherpa_onnx.GenerationConfig()
                g.sid = sid; g.speed = 1.0; g.phoneme_codepoints = [[ord(c) for c in ph]]
                au = tts.generate(text, g)
                return np.asarray(au.samples, dtype=np.float32), au.sample_rate
            return speak
    elif kind == "kitten":
        d = M / "kitten-mini-en-v0_8" / "kitten-mini-en-v0_8"
        k = sherpa_onnx.OfflineTtsKittenModelConfig(model=str(d / "model.onnx"), voices=str(d / "voices.bin"), tokens=str(d / "tokens.txt"), data_dir=str(d / "espeak-ng-data"))
        tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(kitten=k, num_threads=8), max_num_sentences=1))
    elif kind == "supertonic":
        d = M / "sherpa-onnx-supertonic-3-tts-int8-2026-05-11" / "sherpa-onnx-supertonic-3-tts-int8-2026-05-11"
        k = sherpa_onnx.OfflineTtsSupertonicModelConfig(
            duration_predictor=str(d / "duration_predictor.int8.onnx"), text_encoder=str(d / "text_encoder.int8.onnx"),
            vector_estimator=str(d / "vector_estimator.int8.onnx"), vocoder=str(d / "vocoder.int8.onnx"), tts_json=str(d / "tts.json"),
            unicode_indexer=str(d / "unicode_indexer.bin"), voice_style=str(d / "voice.bin"))
        tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(supertonic=k, num_threads=8), max_num_sentences=1))
        print("supertonic speakers:", tts.num_speakers, "rate", tts.sample_rate, flush=True)
        sid = int(a[0])

        def speak(text):
            g = sherpa_onnx.GenerationConfig()
            g.sid = sid; g.speed = 1.0; g.num_steps = int(a[1]) if len(a) > 1 else 5
            g.extra = {"lang": "en"}
            au = tts.generate(text, g)
            return np.asarray(au.samples, dtype=np.float32), au.sample_rate
        return speak
    elif kind == "pocket":
        import soundfile as sf
        d = M / "sherpa-onnx-pocket-tts-int8-2026-01-26" / "sherpa-onnx-pocket-tts-int8-2026-01-26"
        k = sherpa_onnx.OfflineTtsPocketModelConfig(
            lm_flow=str(d / "lm_flow.int8.onnx"), lm_main=str(d / "lm_main.int8.onnx"), encoder=str(d / "encoder.onnx"), decoder=str(d / "decoder.int8.onnx"),
            text_conditioner=str(d / "text_conditioner.onnx"), vocab_json=str(d / "vocab.json"), token_scores_json=str(d / "token_scores.json"))
        tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(pocket=k, num_threads=8), max_num_sentences=1))
        ref, rsr = sf.read(a[0], dtype="float32", always_2d=True)
        ref = ref.mean(axis=1)

        def speak(text):
            g = sherpa_onnx.GenerationConfig()
            g.reference_audio = ref; g.reference_sample_rate = rsr; g.speed = 1.0; g.num_steps = 5
            au = tts.generate(text, g)
            return np.asarray(au.samples, dtype=np.float32), au.sample_rate
        return speak
    elif kind == "kokoro-torch":
        import torch
        from kokoro import KPipeline
        pipe = KPipeline(lang_code="b", repo_id="hexgrad/Kokoro-82M", device=a[1])
        parts = []
        for term in a[0].split("+"):
            name, _, w = term.partition("*")
            parts.append((pipe.load_voice(name), float(w or 1.0)))
        tot = sum(w for _, w in parts)
        voice = sum(v * (w / tot) for v, w in parts)

        def speak(text):
            out = [r.audio.cpu().numpy() for r in pipe(text, voice=voice, speed=1.0, split_pattern=None)]
            return np.concatenate(out).astype(np.float32), 24000
        return speak
    elif kind == "kitten2":
        from kittenml import KittenTTS
        m = KittenTTS("KittenML/kitten-tts-2-mini")

        def speak(text):
            return np.asarray(m.generate(text, voice=a[0]), dtype=np.float32).reshape(-1), 24000
        return speak
    else:
        raise SystemExit("unknown kind " + kind)
    sid = int(a[0])

    def speak(text):
        au = tts.generate(text, sid=sid, speed=1.0)
        return np.asarray(au.samples, dtype=np.float32), au.sample_rate
    return speak


def main():
    label, kind, a = sys.argv[1], sys.argv[2], sys.argv[3:]
    me = psutil.Process()
    g0 = gpu_used_mb()
    other0 = psutil.cpu_percent(interval=1.0)             # how busy the rest of the machine is before we start
    t = time.perf_counter()
    speak = make(kind, a)
    speak("Hello there.")
    load = time.perf_counter() - t
    speak("A second warm up sentence, a little longer than the first.")
    rss_engine = round(me.memory_info().rss / 1e6)        # before the recogniser is loaded into this process
    took, rtf, wpm, wrong = [], [], [], {"clean": 0, "far": 0}
    words = 0
    heard = []
    joined = []
    sr = 0
    for i, s in enumerate(FIVE + MORE):
        t = time.perf_counter(); x, sr = speak(s); dt = time.perf_counter() - t
        lead, tail, dur = edges(x, sr)
        took.append(dt); rtf.append(dt / dur); wpm.append(len(s.split()) / max(0.1, dur - lead - tail) * 60)
        if i < len(FIVE):
            save_wav(HERE / "samples" / f"{label}__s{i + 1}.wav", x, sr)
            joined += [x, np.zeros(int(sr * 0.25), np.float32)]
        for kind_, far in (("clean", False), ("far", True)):
            h = hear(x, sr, far)
            e, n = errors(s, h)
            wrong[kind_] += e
            if e:
                heard.append({"said": s, "heard_" + kind_: h, "wrong": e})
        words += n
    save_wav(HERE / "samples" / f"{label}__all.wav", np.concatenate(joined), sr)
    pitch = pitch_hz(np.concatenate(joined), sr)
    cl = []
    for _ in range(5):
        t = time.perf_counter(); speak("Nothing needs you right now,"); cl.append(time.perf_counter() - t)
    lead, tail, dur = edges(*speak(FIVE[1]))
    r = {"label": label, "kind": kind, "args": a, "words": words, "wrong_clean": wrong["clean"], "wrong_far": wrong["far"],
         "wrong_clean_pct": round(100 * wrong["clean"] / words, 1), "wrong_far_pct": round(100 * wrong["far"] / words, 1),
         "sentence_s_median": round(st.median(took), 2), "sentence_s_max": round(max(took), 2), "rtf_median": round(st.median(rtf), 3),
         "first_clause_s": round(st.median(cl), 2), "words_per_min": round(st.median(wpm)), "sample_rate": sr, "pitch_hz": pitch,
         "lead_silence_s": round(lead, 2), "tail_silence_s": round(tail, 2), "load_s": round(load, 2), "rss_mb": rss_engine,
         "peak_rss_mb": round(getattr(me.memory_info(), "peak_wset", 0) / 1e6), "other_cpu_pct_before": other0, "mistakes": heard}
    if "cuda" in a:
        import torch
        r["torch_gpu_peak_mb"] = round(torch.cuda.max_memory_allocated() / 1e6)
        g1 = gpu_used_mb()
        r["nvidia_smi_delta_mb"] = None if g0 is None or g1 is None else g1 - g0
    (HERE / "results" / "engines").mkdir(parents=True, exist_ok=True)
    (HERE / "results" / "engines" / f"{label}.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    print(f"{label:34} wrong clean {r['wrong_clean_pct']:4}% far {r['wrong_far_pct']:4}%  sentence {r['sentence_s_median']}s (max {r['sentence_s_max']})  "
          f"clause {r['first_clause_s']}s  rtf {r['rtf_median']}  {r['words_per_min']} wpm  pitch {pitch} Hz  engine rss {r['rss_mb']} MB  load {r['load_s']}s  other cpu {other0}%", flush=True)


if __name__ == "__main__":
    main()
