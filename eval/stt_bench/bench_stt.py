"""Which speech-to-text engine should Luke use? Accuracy on real human recordings and on Luke's own vocabulary,
clean and as a laptop microphone across a room would hear it, plus speed on this CPU.

  python bench_stt.py fetch              # download 60 real recordings with their transcripts (LibriSpeech dev-clean)
  python bench_stt.py run [engine ...]   # -> results.json and a table
"""
import io
import json
import re
import statistics as st
import sys
import time
import urllib.request
import wave
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).parent
REAL = HERE / "librispeech"
IFACE = HERE.parent.parent / "interface"
STT = IFACE / "voice" / "stt"
sys.path.insert(0, str(IFACE))
rng = np.random.default_rng(11)

# ---------------------------------------------------------------- test material
LUKE_PHRASES = [
    "Luke, wake up.", "Luke, go to sleep.", "Luke, what's the status of Yarrow Panel?", "Luke, tell Yarrow Panel to go ahead with option two.",
    "Luke, brief me.", "Luke, start a session in Stone Under Harbor.", "Luke, remember that the review is on Thursday.",
    "Luke, read the README in Yarrow Panel.", "Luke, deep mode.", "Luke, how is the machine holding up?", "Luke, what is ORRIN?",
    "Luke, does anything need me right now?", "Luke, resume the Yarrow Panel session.", "Luke, stop.", "Send it.", "Yes, go ahead.",
    "Luke, which session needs me most?", "Luke, open the vision document.", "Luke, switch back to fast mode.",
    "Luke, tell Stone Under Harbor to merge the chain lane.", "Luke, forget about the review.", "Luke, what did Yarrow Panel say?",
    "Luke, summarize the tech direction file.", "Never mind.",
]
VOICES = ["en_GB-alan-medium", "en_US-ryan-high", "en_US-joe-medium", "en_US-norman-medium"]


def fetch():
    REAL.mkdir(exist_ok=True)
    url = "https://datasets-server.huggingface.co/rows?dataset=hf-internal-testing%2Flibrispeech_asr_dummy&config=clean&split=validation&offset=0&length=73"
    rows = json.load(urllib.request.urlopen(url, timeout=60))["rows"]
    refs = {}
    for r in rows[:60]:
        row = r["row"]
        f = REAL / (row["id"] + ".flac")
        if not f.exists():
            f.write_bytes(urllib.request.urlopen(row["audio"][0]["src"], timeout=60).read())
        refs[row["id"]] = row["text"]
    (REAL / "refs.json").write_text(json.dumps(refs, indent=1), encoding="utf-8")
    print("recordings:", len(refs), "| speakers:", len({k.split('-')[0] for k in refs}))


def far_field(x):
    """The same speech as a laptop microphone a couple of metres away would get it: room echo, background noise, low level."""
    n = int(0.45 * 16000)
    ir = rng.normal(0, 1, n) * np.exp(-np.arange(n) / (0.09 * 16000))
    ir[0] = 6.0                                           # direct sound, then a decaying tail
    y = np.convolve(x, ir / np.abs(ir).sum() * 3)[: len(x)]
    y = y / (np.abs(y).max() + 1e-9) * 0.12
    noise = rng.normal(0, 1, len(y))
    noise = np.convolve(noise, np.ones(8) / 8, mode="same")   # more low-frequency, like a fan
    return (y + noise * (np.sqrt(np.mean(y ** 2)) / np.sqrt(np.mean(noise ** 2))) * 10 ** (-12 / 20)).astype(np.float32)   # 12 dB above the noise


def load_real():
    refs = json.loads((REAL / "refs.json").read_text(encoding="utf-8"))
    out = []
    for k, text in refs.items():
        x, sr = sf.read(REAL / (k + ".flac"), dtype="float32")
        assert sr == 16000
        out.append((k, x, text))
    return out


def load_luke():
    import luke_server as L
    out = []
    for i, text in enumerate(LUKE_PHRASES):
        v = VOICES[i % 4]
        with wave.open(io.BytesIO(L.synth_wav(text, v, 1.0))) as w:
            sr = w.getframerate()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        n = int(len(x) * 16000 / sr)
        x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
        out.append((f"luke{i}", np.concatenate([np.zeros(3200, np.float32), x * 0.5, np.zeros(3200, np.float32)]), text))
    return out


# ---------------------------------------------------------------- scoring
SUBS = {"mr": "mister", "mrs": "missus", "dr": "doctor", "st": "saint", "ok": "okay", "readme": "read me", "2": "two"}


def norm(text):
    text = re.sub(r"[^a-z0-9' ]+", " ", text.lower().replace("’", "'"))
    return [SUBS.get(w, w) for w in text.replace("'", "").split()]


def errors(ref, hyp):
    r, h = norm(ref), norm(hyp)
    r, h = " ".join(r).split(), " ".join(h).split()
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
    return d[len(h)], len(r)


# ---------------------------------------------------------------- engines
def whisper(name, prompt=None):
    from faster_whisper import WhisperModel
    m = WhisperModel(str(STT / name), device="cpu", compute_type="int8", cpu_threads=8)

    def run(x, luke=False):
        segs, info = m.transcribe(x, language="en", beam_size=1, vad_filter=True, vad_parameters={"min_silence_duration_ms": 300},
                                  condition_on_previous_text=False, without_timestamps=True,
                                  initial_prompt="Luke, what's the status? Hey Luke, open the report. Luke, stop. Yarrow Panel, Stone Under Harbor, ORRIN." if luke else None)
        return " ".join(s.text.strip() for s in segs)
    return run


def parakeet(folder, hotwords=False):
    import sherpa_onnx
    d = next(p for p in (STT / folder).rglob("tokens.txt")).parent
    kw = {}
    if hotwords:
        hw = d / "luke_hotwords.txt"
        hw.write_text("\n".join(["Luke", "Yarrow Panel", "Stone Under Harbor", "ORRIN", "VANTOR", "wake up", "go to sleep"]), encoding="utf-8")
        kw = dict(decoding_method="modified_beam_search", hotwords_file=str(hw), hotwords_score=2.0)
    rec = sherpa_onnx.OfflineRecognizer.from_transducer(encoder=str(d / "encoder.int8.onnx"), decoder=str(d / "decoder.int8.onnx"),
                                                        joiner=str(d / "joiner.int8.onnx"), tokens=str(d / "tokens.txt"),
                                                        model_type="nemo_transducer", num_threads=8, **kw)

    def run(x, luke=False):
        s = rec.create_stream()
        s.accept_waveform(16000, x)
        rec.decode_stream(s)
        return s.result.text
    return run


ENGINES = {
    "whisper base.en (now)": lambda: whisper("base.en"),
    "whisper small.en": lambda: whisper("small.en"),
    "whisper large-v3-turbo": lambda: whisper("large-v3-turbo"),
    "parakeet-tdt-0.6b-v2": lambda: parakeet("parakeet-tdt-0.6b-v2-int8"),
}


def main():
    if sys.argv[1] == "fetch":
        return fetch()
    real, luke = load_real(), load_luke()
    sets = {"real clean": real, "real far-field": [(k, far_field(x), t) for k, x, t in real],
            "luke clean": luke, "luke far-field": [(k, far_field(x), t) for k, x, t in luke]}
    names = sys.argv[2:] or list(ENGINES)
    out_file = HERE / "results.json"
    results = json.loads(out_file.read_text(encoding="utf-8")) if out_file.exists() else {}
    for name in names:
        try:
            eng = ENGINES[name]()
        except Exception as e:  # noqa: BLE001
            print(f"{name}: not available ({e})")
            continue
        eng(real[0][1])                                    # warm up
        res = {}
        for label, items in sets.items():
            err = words = exact = 0
            times, wrong = [], []
            for k, x, ref in items:
                t = time.time()
                hyp = eng(x, luke=label.startswith("luke"))
                times.append((time.time() - t, len(x) / 16000))
                e, n = errors(ref, hyp)
                err += e; words += n; exact += e == 0
                if e and len(wrong) < 6:
                    wrong.append({"said": ref, "heard": hyp})
            short = [t for t, dur in times if dur <= 6]
            res[label] = {"wer": round(100 * err / words, 1), "exact": f"{exact}/{len(items)}", "median_s": round(st.median(short or [t for t, _ in times]), 2),
                          "slowest_s": round(max(t for t, _ in times), 2), "speedup": round(sum(d for _, d in times) / sum(t for t, _ in times), 1), "wrong": wrong}
            print(f"{name:26} {label:15} WER {res[label]['wer']:5}%  exact {res[label]['exact']:>6}  median {res[label]['median_s']}s  slowest {res[label]['slowest_s']}s  {res[label]['speedup']}x real time", flush=True)
        results[name] = res
        out_file.write_text(json.dumps(results, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
