"""Why does Kokoro (through sherpa-onnx) drop words? Try the settings that could change it and listen to each by machine.

  venv\\Scripts\\python.exe kokoro_oov.py
"""
import sys

import numpy as np
import sherpa_onnx

from common import IFACE, errors, hear

D = IFACE / "voice" / "kokoro" / "kokoro-multi-lang-v1_0"
TEXTS = ["Luke passed seventeen tokens in three seconds, using two gigabytes.",
         "Seventeen of eighteen checks passed.",
         "The GPU is steady at 46 degrees."]


def build(lang, lexicon, data_dir=True, dict_dir=True):
    k = sherpa_onnx.OfflineTtsKokoroModelConfig(
        model=str(D / "model.onnx"), voices=str(D / "voices.bin"), tokens=str(D / "tokens.txt"), lexicon=lexicon,
        data_dir=str(D / "espeak-ng-data") if data_dir else "", dict_dir=str(D / "dict") if dict_dir else "", lang=lang)
    cfg = sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(kokoro=k, num_threads=8, debug=False), max_num_sentences=1)
    if not cfg.validate():
        return None
    return sherpa_onnx.OfflineTts(cfg)


def main():
    gb, us = str(D / "lexicon-gb-en.txt"), str(D / "lexicon-us-en.txt")
    trials = {
        "as Luke runs it: lang=en-gb, GB lexicon": ("en-gb", gb),
        "lang=en-us, US lexicon": ("en-us", us),
        "lang=en-gb, GB then US lexicon": ("en-gb", gb + "," + us),
        "lang empty, GB then US lexicon": ("", gb + "," + us),
        "lang=en, GB lexicon": ("en", gb),
        "lang=en-gb, no lexicon (espeak only)": ("en-gb", ""),
    }
    for name, (lang, lex) in trials.items():
        print(f"\n--- {name}", flush=True)
        try:
            tts = build(lang, lex)
        except Exception as e:  # noqa: BLE001
            print("   could not build:", e); continue
        if tts is None:
            print("   config rejected"); continue
        for t in TEXTS:
            a = tts.generate(t, sid=26, speed=1.0)
            x = np.asarray(a.samples, dtype=np.float32)
            h = hear(x, a.sample_rate) if len(x) else "(no audio)"
            print(f"   said : {t}\n   heard: {h}   [{errors(t, h)[0]} wrong]", flush=True)


if __name__ == "__main__":
    sys.exit(main())
