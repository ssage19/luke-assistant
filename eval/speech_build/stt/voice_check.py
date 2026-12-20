"""LUKE voice check: how well Luke hears ONE person, measured on recordings that never leave this PC.

Two ways to get the recordings:
  1. python voice_check.py record            reads a dozen lines to you one at a time and records each from the default
                                             microphone (needs `pip install sounddevice` in the venv that runs this).
                                             This is the raw microphone: the browser's echo cancelling, noise
                                             suppression and automatic gain are NOT applied, so levels differ from
                                             what Luke's page gets.
  2. the page saves them (the better way, see the report's change plan): each line recorded through the page's own
     microphone path and stored as 16 kHz mono WAV files NN.wav beside a lines.json.
Then:
  python voice_check.py analyse <folder>     prints, per line and in total: speech level against the page's bar,
                                             what the page's cutter would have kept, whether the name survived,
                                             whether the order would have been dropped as "too short" when said
                                             over Luke, the delay to the request, and what each recogniser wrote.

Recordings are written under voice_check_data\\<date-time>\\ next to this file and nowhere else. Nothing is sent
anywhere. Delete the folder to delete the recordings.
"""
import json
import re
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "scripts"))

LINES = [
    "Luke, go to sleep.",
    "Luke, brief me.",
    "Luke, start a session in Yarrow Panel.",
    "Luke, what does Stone Under Harbor need from me?",
    "Luke, tell Atlas to go ahead with option two.",
    "Luke, what's the status of Osprey Bay Models?",
    "Luke, stop.",
    "Send it.",
    "Yes, go ahead.",
    "Luke, how much memory is the machine using right now?",
    "Luke, set a reminder for seven forty five tomorrow morning.",
    "Luke, remember the port number is eight seven five zero.",
]
RATE = 16000


def record():
    import sounddevice as sd
    import soundfile as sf
    out = HERE / "voice_check_data" / time.strftime("%Y-%m-%d_%H%M%S")
    out.mkdir(parents=True)
    print("Twelve lines. For each: press Enter, wait a moment, say it the way you would to Luke, then press Enter again.")
    print("Everything stays in", out, "\n")
    for i, line in enumerate(LINES):
        input(f"[{i + 1}/12]  {line}\n        Enter to start...")
        buf = []
        with sd.InputStream(samplerate=RATE, channels=1, dtype="float32", blocksize=512, callback=lambda d, f, t, s: buf.append(d[:, 0].copy())):
            input("        recording - Enter when done")
        sf.write(str(out / f"{i:02d}.wav"), np.concatenate(buf), RATE, subtype="PCM_16")
    (out / "lines.json").write_text(json.dumps(LINES, indent=1), encoding="utf-8")
    print("\nSaved. Now run:  python voice_check.py analyse", out)


def analyse(folder, gpu=False):
    import soundfile as sf
    from common import WAKE, edits, first_word, norm
    from vadport import BLOCK, run_page
    import engines as E
    folder = Path(folder)
    lines = json.loads((folder / "lines.json").read_text(encoding="utf-8"))
    V2 = E.CUR / "parakeet-tdt-0.6b-v2-int8"
    dedupe = lambda t: re.sub(r"^\W*((?:hey\W+)?luke)(?:\W+luke)+\b", r"\1", t, flags=re.I)      # noqa: E731
    r20 = E.transducer(V2, threads=4, score=2.0)
    eng = {"as Luke is now (Parakeet v2, names 2.5)": E.transducer(V2, threads=4),
           "proposed (names 2.0 + repeated-name repair)": lambda a: dedupe(r20(a))}
    if gpu:
        eng["Whisper large-v3-turbo on the GPU"] = E.whisper(E.M / "fw" / "large-v3-turbo", device="cuda", compute="float16")
    tot = {k: dict(e=0, n=0, exact=0, name=0, named=0) for k in eng}
    cut = dict(lost=[], short=0, delay=[], heard=0, soft=0)
    for i, line in enumerate(lines):
        f = folder / f"{i:02d}.wav"
        if not f.exists():
            continue
        x, sr = sf.read(str(f), dtype="float32")
        if x.ndim > 1:
            x = x[:, 0]
        assert sr == RATE, "recordings must be 16 kHz"
        x = x[: len(x) - len(x) % BLOCK]
        fr = np.sqrt(np.mean(x.reshape(-1, BLOCK) ** 2, axis=1))
        floor = float(np.percentile(fr, 10)); peak = float(np.percentile(fr, 95))
        act = fr > max(floor * 3, peak * 0.1)
        level = float(np.sqrt(np.mean(fr[act] ** 2))) if act.any() else 0.0
        on = int(np.argmax(act)) if act.any() else 0
        off = len(act) - int(np.argmax(act[::-1])) if act.any() else 0
        first_word_level = float(np.sqrt(np.mean(fr[on:on + 8] ** 2)))
        ref = norm(line)
        print(f"\n[{i + 1}] {line}")
        print(f"    level while speaking {level:.4f} (the page's bar is 0.012), first quarter-second {first_word_level:.4f}, room {floor:.4f}, speech {(off - on) * 0.032:.2f} s")
        utts = [u for u in run_page(x) if u["kept"]]
        if utts:
            u = utts[0]
            lost = max(0, (u["first"] - on)) * 32
            cut["heard"] += 1; cut["lost"].append(lost); cut["delay"].append((u["sent_at"] + 1 - off) * 32); cut["short"] += u["voiced"] < 25
            print(f"    the page's cutter: start lost {lost} ms, {u['voiced']} loud blocks{' (under 25: dropped if said while Luke talks or thinks)' if u['voiced'] < 25 else ''}, "
                  f"request leaves {(u['sent_at'] + 1 - off) * 32} ms after you stop" + (f", cut into {len(utts)} pieces" if len(utts) > 1 else ""))
            audio = x[u["first"] * BLOCK:(u["last"] + 1) * BLOCK]
        else:
            print("    the page's cutter: heard nothing it would pass on")
            audio = x
        cut["soft"] += first_word_level < 0.012
        for k, fn in eng.items():
            t = fn(audio)
            a, b = edits(ref, norm(t))
            d = tot[k]; d["e"] += a; d["n"] += b; d["exact"] += ref == norm(t)
            if ref.startswith("luke"):
                d["named"] += 1; d["name"] += first_word(t) in WAKE
            print(f"    {k:45s} -> {t}")
    n = len(lines)
    print("\n==== summary ====")
    print(f"cutter: passed on {cut['heard']}/{n}; start lost: median {np.median(cut['lost']) if cut['lost'] else '-'} ms, worst {max(cut['lost']) if cut['lost'] else '-'} ms; "
          f"first word under the bar in {cut['soft']}/{n}; would be dropped as too short over Luke: {cut['short']}/{n}; "
          f"request leaves a median of {np.median(cut['delay']) if cut['delay'] else '-'} ms after speech ends")
    for k, d in tot.items():
        print(f"{k:45s} words wrong {100 * d['e'] / max(1, d['n']):5.1f}%   lines exactly right {d['exact']}/{n}   name kept {d['name']}/{d['named']}")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "record":
        record()
    elif len(sys.argv) >= 3 and sys.argv[1] == "analyse":
        analyse(sys.argv[2], gpu="--gpu" in sys.argv)
    else:
        print(__doc__)
