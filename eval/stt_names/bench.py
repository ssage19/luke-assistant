"""Which way of favouring names catches the project names without inventing them in ordinary sentences?
    ..\\..\\interface\\server-venv\\Scripts\\python.exe bench.py
"""
import time
from collections import defaultdict

from common import *  # noqa: F401,F403
import luke_stt as S

S._load()
rec = S._REC["rec"]
# Pinned (the live board changes as sessions come and go): today's two projects and two from earlier in the week.
names = ["The Anchored", "Yarrow Panel", "Stone Under Harbor", "Heron Yard"]
print("project names:", names)


def hw(configs):
    """configs: list of (phrase pieces or None, score or None) -> the per-stream hotwords string."""
    return "/".join(p + (f" :{sc}" if sc else "") for p, sc in configs if p)


def cfg_now():
    return hw([(S.pieces(n), None) for n in COMMANDS + names])


def cfg_bpe():
    return hw([(bpe_phrase(n), None) for n in COMMANDS + names])


def cfg_case(score=None):
    out = [(bpe_phrase(v), None) for c in COMMANDS for v in variants(c)]
    out += [(bpe_phrase(v), score) for n in names for v in variants(n)]
    seen, uniq = set(), []
    for p, sc in out:
        if p and p not in seen:
            seen.add(p); uniq.append((p, sc))
    return hw(uniq)


def cfg_names_only():
    """Commands exactly as today; project names in the model's own spelling and case variants."""
    out = [(S.pieces(c), None) for c in COMMANDS] + [(bpe_phrase(v), None) for n in names for v in variants(n)]
    seen, uniq = set(), []
    for p, sc in out:
        if p and p not in seen:
            seen.add(p); uniq.append((p, sc))
    return hw(uniq)


CONFIGS = {"no names": "", "commands as today, names fixed": cfg_names_only(), "today (greedy pieces)": cfg_now(), "BPE pieces": cfg_bpe(), "BPE + case variants": cfg_case(),
           "BPE + case, names 3.5": cfg_case(3.5), "BPE + case, names 4.5": cfg_case(4.5)}
DATA = items(names)


def decode(x, h):
    s = rec.create_stream(hotwords=h) if h else rec.create_stream()
    s.accept_waveform(16000, x)
    rec.decode_stream(s)
    return s.result.text


def wer(ref, hyp):
    r, h = norm(ref).split(), norm(hyp).split()
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
    return d[len(h)], len(r)


report = []
for label, h in (CONFIGS.items() if __name__ == "__main__" else []):      # imported by the probes: decode() and CONFIGS only
    hit, tot, false_n, dec_err, dec_words, times = defaultdict(int), defaultdict(int), [], 0, 0, []
    misses = []
    for kind, text, n, v, cond, x in DATA:
        t = time.time(); out = decode(x, h); times.append(time.time() - t)
        if kind == "name":
            tot[cond] += 1
            if squash(n) in squash(out):
                hit[cond] += 1
            elif cond != "clean":
                misses.append(f"{cond} {v[:12]}: {out}")
        else:
            e, w = wer(text, out)
            dec_err += e; dec_words += w
            for m in names:
                if squash(m) in squash(out) and squash(m) not in squash(text):
                    false_n.append(f"{cond} {v[:12]}: {text} -> {out}")
    line = f"{label:24} names caught: " + "  ".join(f"{c} {hit[c]}/{tot[c]}" for c in ("clean", "far12", "far6")) + \
           f"  | decoys: {dec_err}/{dec_words} words wrong, {len(false_n)} false names | median {1000 * sorted(times)[len(times) // 2]:.0f} ms"
    print(line, flush=True)
    for f in false_n[:6]:
        print("      false:", f)
    for m in misses[:4]:
        print("      missed:", m)
    report.append(line)
if report:
    (HERE / "bench_result.txt").write_text("\n".join(report), encoding="utf-8")
