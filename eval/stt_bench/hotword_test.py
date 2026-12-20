"""Does giving Parakeet a list of names to favour fix "Luke" and the project names, without hurting ordinary speech?"""
import statistics as st
import sys
import time
from pathlib import Path

import sherpa_onnx

import bench_stt as B

D = next(p for p in (B.STT / "parakeet-tdt-0.6b-v2-int8").rglob("tokens.txt")).parent
TOKENS = {line.rsplit(" ", 1)[0] for line in (D / "tokens.txt").read_text(encoding="utf-8").splitlines() if line.strip()}


def pieces(phrase):
    """Split a phrase into the model's own word pieces (longest piece first), e.g. 'Yarrow Panel' -> '▁Y arrow ▁Pan el'."""
    out = []
    for word in phrase.split():
        rest = "▁" + word
        while rest:
            for n in range(len(rest), 0, -1):
                if rest[:n] in TOKENS:
                    out.append(rest[:n]); rest = rest[n:]
                    break
            else:
                return None
    return " ".join(out)


NAMES = ["Luke", "Luke,", "Yarrow Panel", "Stone Under Harbor", "ORRIN", "VANTOR", "README", "wake up", "brief me", "deep mode", "fast mode"]
for n in NAMES:
    print(f"   {n!r:22} -> {pieces(n)}")


def engine(score):
    kw = {}
    if score:
        hw = D / "luke_hotwords.txt"
        hw.write_text("\n".join(p for p in (pieces(n) for n in NAMES) if p), encoding="utf-8")
        kw = dict(decoding_method="modified_beam_search", hotwords_file=str(hw), hotwords_score=score)
    rec = sherpa_onnx.OfflineRecognizer.from_transducer(encoder=str(D / "encoder.int8.onnx"), decoder=str(D / "decoder.int8.onnx"),
                                                        joiner=str(D / "joiner.int8.onnx"), tokens=str(D / "tokens.txt"),
                                                        model_type="nemo_transducer", num_threads=8, **kw)

    def run(x):
        s = rec.create_stream()
        s.accept_waveform(16000, x)
        rec.decode_stream(s)
        return s.result.text
    return run


real, luke = B.load_real(), B.load_luke()
sets = {"real far-field": [(k, B.far_field(x), t) for k, x, t in real], "luke clean": luke, "luke far-field": [(k, B.far_field(x), t) for k, x, t in luke]}
for score in (0, 1.5, 2.5, 4.0):
    try:
        eng = engine(score)
    except Exception as e:  # noqa: BLE001
        print(f"score {score}: failed: {e}"); continue
    eng(real[0][1])
    line = f"names favoured x{score}:" if score else "no name list:      "
    for label, items in sets.items():
        err = words = exact = name_ok = 0
        times = []
        for k, x, ref in items:
            t = time.time(); hyp = eng(x); times.append(time.time() - t)
            e, n = B.errors(ref, hyp)
            err += e; words += n; exact += e == 0
            name_ok += hyp.strip().lower().startswith("luke") if ref.startswith("Luke") else 0
        luke_n = sum(1 for _, _, r in items if r.startswith("Luke"))
        line += f"  | {label}: WER {100 * err / words:4.1f}% exact {exact}/{len(items)}" + (f" name {name_ok}/{luke_n}" if luke_n else "") + f" {st.median(times):.2f}s"
    print(line, flush=True)
