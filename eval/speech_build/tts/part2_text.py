"""Part 2: what happens to the kinds of text Luke really produces when it is spoken.

For each line: (a) what the page sends to /speak today (its forSpeech()), (b) what the proposed normaliser would send.
Both are spoken by Piper Alan and Kokoro George in this process and written back down by Luke's recogniser.
"Words wrong" compares what was heard with the words a person would say (the normalised line), numbers written out on both sides.

  venv\\Scripts\\python.exe part2_text.py
"""
import io
import json
import sys
import wave

import numpy as np

from common import HERE, IFACE, errors, for_speech, hear, save_wav
from luke_say import spoken

CASES = {
    "numbers": [
        "VRAM is at 2.4/15.9 GB.",
        "The GPU is steady at 46°C.",
        "The first reply took 1.37s.",
        "That landed in v5.9.",
        "17 of 18 checks passed.",
        "Memory is 93% full, with roughly 5 GB free.",
        "It drew 24W and ran 3x faster.",
        "The model has 1,250 tokens left of 4096.",
        "Latency fell from 820 ms to 350 ms.",
        "It scored 17/18 on the bench.",
    ],
    "times and dates": [
        "The build finished at 19:34.",
        "It was last changed on 2026-12-13.",
        "The meeting is at 7:05 pm on Dec 13.",
        "That was back in 2019.",
        "It ran from 10-20 minutes each time.",
    ],
    "paths and file names": [
        "The fix is in luke_server.py.",
        "It lives in D:\\Stone Under Harbor.",
        "See D:\\LUKE\\interface\\ui\\index.html for the page.",
        "The notes are in luke_memory.json and system_prompt.md.",
        "I found yarrowrackpanel.svg inside D:\\Yarrow Panel.",
    ],
    "acronyms and names": [
        "The GPU and its VRAM are both busy.",
        "The PCB routes MIDI through a TRS jack.",
        "ATLAS and LUKE share the machine.",
        "The CPU is idle and RAM is two thirds full.",
        "OspreyBayModels is comparing Qwen3 with Claude.",
        "Yarrow-Panel is exporting the KiCad board for JLC.",
        "It streams JSON over the API from the UI.",
    ],
    "symbols and leftovers": [
        "**Done.** The `README` is ~3x longer -> easier to read.",
        "CPU 12% · RAM 23.6/68.1 GB · GPU 0% at 43°C",
        "It needs 5 > 3 to hold & the rest follows.",
        "Three things:\n1. Close the browser\n2. Restart the build\n- then tell me",
        "He said “go ahead” — then nothing…",
        "Stone Under Harbor is waiting (+2 more).",
    ],
    "long without commas": [
        "The plan is to clear the two bad ground vias after routing rather than before because the earlier attempt looped in the router and had "
        "to go back to the starting point that routed cleanly the first time around which cost about two and a half hours.",
    ],
}


def engines():
    from piper import PiperVoice, SynthesisConfig
    import sherpa_onnx
    v = PiperVoice.load(str(IFACE / "voice" / "models" / "en_GB-alan-medium.onnx"))
    sc = SynthesisConfig(length_scale=1.0, sentence_silence=0.25)

    def alan(text):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            v.synthesize_wav(text, wf, syn_config=sc)
        with wave.open(io.BytesIO(buf.getvalue())) as w:
            return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0, w.getframerate()
    d = IFACE / "voice" / "kokoro" / "kokoro-multi-lang-v1_0"
    k = sherpa_onnx.OfflineTtsKokoroModelConfig(model=str(d / "model.onnx"), voices=str(d / "voices.bin"), tokens=str(d / "tokens.txt"),
                                                lexicon=str(d / "lexicon-gb-en.txt"), data_dir=str(d / "espeak-ng-data"), dict_dir=str(d / "dict"), lang="en-gb")
    tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(kokoro=k, num_threads=8), max_num_sentences=1))

    def george(text):
        a = tts.generate(text, sid=26, speed=1.0)
        return np.asarray(a.samples, dtype=np.float32), a.sample_rate
    from misaki import en, espeak
    g2p = en.G2P(trf=False, british=True, fallback=espeak.EspeakFallback(british=True))

    def george_g2p(text):                 # the proposed fix: phonemes from misaki, so no word is dropped
        ph, _ = g2p(text)
        cfg = sherpa_onnx.GenerationConfig()
        cfg.sid, cfg.speed = 26, 1.0
        cfg.phoneme_codepoints = [[ord(c) for c in ph]]
        a = tts.generate(text, cfg)
        return np.asarray(a.samples, dtype=np.float32), a.sample_rate
    only = sys.argv[1] if len(sys.argv) > 1 else ""
    if only == "g2p":
        return {"kokoro-george+misaki": george_g2p}
    return {"piper-alan": alan, "kokoro-george": george}


def main():
    eng = engines()
    out = []
    tot = {(e, v): [0, 0] for e in eng for v in ("today", "normalised")}
    n = 0
    for group, lines in CASES.items():
        print(f"\n=== {group}")
        for raw in lines:
            n += 1
            today, new = for_speech(raw), spoken(for_speech(raw) if False else raw)
            want = spoken(raw)
            row = {"group": group, "raw": raw, "sent_today": today, "sent_normalised": new, "heard": {}}
            print(f"\nraw        : {raw!r}\nsent today : {today!r}\nnormalised : {new!r}")
            for name, speak in eng.items():
                for variant, text in (("today", today), ("normalised", new)):
                    x, sr = speak(text)
                    h = hear(x, sr)
                    e, w = errors(want, spoken(h))
                    tot[(name, variant)][0] += e; tot[(name, variant)][1] += w
                    row["heard"][f"{name} / {variant}"] = {"heard": h, "wrong": e, "of": w}
                    print(f"   {name:13} {variant:10} wrong {e:2}/{w:2}  heard: {h}")
                    if lines.index(raw) < 3:
                        save_wav(HERE / "samples" / "text" / f"{name}__{variant}__{n:02d}.wav", x, sr)
            out.append(row)
    print("\n=== totals (words wrong against the words a person would say)")
    summary = {}
    for (name, variant), (e, w) in tot.items():
        summary[f"{name} / {variant}"] = {"wrong": e, "of": w, "pct": round(100 * e / w, 1)}
        print(f"   {name:13} {variant:10} {e}/{w} = {100 * e / w:.1f}%")
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / ("part2_text_g2p.json" if len(sys.argv) > 1 else "part2_text.json")).write_text(json.dumps({"summary": summary, "rows": out}, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
