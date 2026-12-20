"""Can sherpa-onnx's Kokoro be given phonemes made outside it (misaki, the G2P Kokoro was trained with), so no word is dropped?"""
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ.setdefault("HF_HOME", str(HERE / "models" / "hf"))
import numpy as np
import sherpa_onnx

from common import IFACE, errors, hear, save_wav

D = IFACE / "voice" / "kokoro" / "kokoro-multi-lang-v1_0"
TEXTS = ["Luke passed seventeen tokens in three seconds, using two gigabytes.",
         "Seventeen of eighteen checks passed.",
         "The GPU is steady at 46 degrees.",
         "What's waiting? Nothing that's urgent, Mister Hale: three sessions, two questions."]

t = time.perf_counter()
from misaki import en, espeak
g2p = en.G2P(trf=False, british=True, fallback=espeak.EspeakFallback(british=True))
print("misaki ready in", round(time.perf_counter() - t, 2), "s")
k = sherpa_onnx.OfflineTtsKokoroModelConfig(model=str(D / "model.onnx"), voices=str(D / "voices.bin"), tokens=str(D / "tokens.txt"), lexicon=str(D / "lexicon-gb-en.txt"))
tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(kokoro=k, num_threads=8), max_num_sentences=1))
vocab = {line.rsplit(" ", 1)[0] for line in (D / "tokens.txt").read_text(encoding="utf-8").splitlines() if line.strip()}
for text in TEXTS:
    t = time.perf_counter(); ph, _ = g2p(text); g = time.perf_counter() - t
    bad = sorted({c for c in ph if c not in vocab and c != " "})
    print(f"\ntext    : {text}\nphonemes: {ph}   (g2p {g * 1000:.0f} ms; symbols not in the model's table: {bad})")
    for how in ("phoneme_codepoints",):
        try:
            cfg = sherpa_onnx.GenerationConfig()
            cfg.sid = 26; cfg.speed = 1.0
            cfg.phoneme_codepoints = [[ord(c) for c in ph]]
            a = tts.generate(text, cfg)
            x = np.asarray(a.samples, dtype=np.float32)
            h = hear(x, a.sample_rate)
            print(f"   via {how}: heard: {h}   [{errors(text, h)[0]} wrong]")
            save_wav(HERE / "samples" / "text" / f"kokoro-george__misaki__{TEXTS.index(text)}.wav", x, a.sample_rate)
        except Exception as e:  # noqa: BLE001
            print(f"   via {how}: failed: {type(e).__name__}: {e}")
