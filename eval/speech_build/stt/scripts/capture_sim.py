"""Part 1: what the page's utterance cutter does to speech, measured on synthetic streams.

Each test builds a stream (room sound, then a phrase, then room sound), feeds it block by block to the Python port of
vadFeed, hands whatever the cutter kept to the recogniser exactly as Luke is configured today, and counts what was lost.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from common import (IFACE, RATE, ROOT, SET, WAKE, _rms, edits, fan_noise, first_word, manifest, norm, read_wav, rir, room_noise,
                    speech_rms, _rng)
from engines import current, transducer, CUR
from vadport import BLOCK, MS, PageVad, WakeDetector, run_page
from scipy import signal

OUT = ROOT / "results"
OUT.mkdir(exist_ok=True)
REC = transducer(CUR / "parakeet-tdt-0.6b-v2-int8", threads=4)     # as Luke is configured; 4 threads only for speed, the text is the same
PLAIN = transducer(CUR / "parakeet-tdt-0.6b-v2-int8", names=None, threads=4)
ROWS = manifest()
CMD = [r for r in ROWS if r["kind"] == "cmd"]
ASK = [r for r in ROWS if r["kind"] in ("ask", "num")]
FOLLOW = [r for r in ROWS if r["kind"] == "follow"]
_CLIP, _B = {}, {}


def clip(r):
    if r["file"] not in _CLIP:
        _CLIP[r["file"]] = read_wav(SET / "clean" / r["file"]).astype(np.float64)
    return _CLIP[r["file"]]


def name_end(r):
    """Sample where the second word begins (from the recogniser's own token times, then the nearest dip in level)."""
    if r["file"] not in _B:
        x = clip(r)
        text, toks, ts = PLAIN(np.concatenate([np.zeros(3200), x]).astype(np.float32), stamps=True)
        starts = [t for tok, t in zip(toks, ts) if tok.startswith(" ") or tok.startswith("▁")]
        t = (starts[1] - 0.2) if len(starts) > 1 else 0.3
        lo, hi = max(0, int((t - 0.12) * RATE)), min(len(x) - 320, int((t + 0.08) * RATE))
        best = min(range(lo, max(lo + 1, hi), 80), key=lambda i: np.mean(x[i:i + 320] ** 2))
        _B[r["file"]] = best + 160
    return _B[r["file"]]


def word_bounds(r):
    """Starts of words (samples) for mid-sentence pauses."""
    x = clip(r)
    text, toks, ts = PLAIN(np.concatenate([np.zeros(3200), x]).astype(np.float32), stamps=True)
    return [int((t - 0.2) * RATE) for tok, t in zip(toks, ts) if (tok.startswith(" ") or tok.startswith("▁")) and t - 0.2 > 0.25]


def stream(r, level=0.03, noise="room", noise_rms=0.002, lead=4.0, tail=3.0, name_db=0.0, gap=0.0, reverb=False, pause=None, key=""):
    """-> signal, sample where speech starts, sample where it ends"""
    rng = _rng(r["file"] + key + noise)
    x = clip(r).copy()
    g = level / speech_rms(x)
    if name_db or gap:
        b = name_end(r)
        head, rest = x[:b] * 10 ** (name_db / 20), x[b:]
        x = np.concatenate([head, np.zeros(int(gap * RATE)), rest])
    if pause:
        at, dur = pause
        x = np.concatenate([x[:at], np.zeros(int(dur * RATE)), x[at:]])
    x = x * g
    if reverb:
        x = signal.fftconvolve(x, rir(rng), mode="full")[: len(x) + int(0.2 * RATE)]
    a = int(lead * RATE)
    n = a + len(x) + int(tail * RATE)
    n -= n % BLOCK
    y = (room_noise(n, rng) if noise == "room" else fan_noise(n, rng)) * noise_rms
    y[a:a + len(x)] += x
    return y.astype(np.float32), a, a + len(clip(r)) + int(gap * RATE) + (int(pause[1] * RATE) if pause else 0)


def score(r, text):
    ref, hyp = norm(r["ref"]), norm(text)
    e, n = edits(ref, hyp)
    fw = first_word(text)
    return dict(exact=ref == hyp, e=e, n=n, name=fw in WAKE, luke=fw == "luke", last=bool(hyp.split()) and hyp.split()[-1] == ref.split()[-1])


def agg(rows):
    k = len(rows)
    if not k:
        return {}
    out = {"n": k}
    for f in ("exact", "name", "luke", "last", "heard", "dropped", "split"):
        if f in rows[0]:
            out[f] = round(100 * sum(bool(x[f]) for x in rows) / k, 1)
    if "e" in rows[0]:
        out["wer"] = round(100 * sum(x["e"] for x in rows) / max(1, sum(x["n"] for x in rows)), 1)
    for f in ("lost_start_ms", "delay_ms", "voiced"):
        v = [x[f] for x in rows if x.get(f) is not None]
        if v:
            out[f + "_med"] = round(float(np.median(v)), 1); out[f + "_max"] = round(float(np.max(v)), 1)
            if f == "lost_start_ms":
                out["lost_start_mean"] = round(float(np.mean(v)), 1)
    return out


def capture(r, vadkw, speaking=False, busy=False, nostt=False, **skw):
    """One phrase through the cutter and the recogniser. Returns the per-clip record."""
    x, s0, s1 = stream(r, **skw)
    sp = (lambda b, v: True) if speaking else None
    bz = (lambda b, v: True) if busy else None
    utts = [u for u in run_page(x, speaking=sp, busy=bz, **vadkw) if u["last"] * BLOCK > s0 - RATE]
    kept = [u for u in utts if u["kept"]]
    if not kept:
        return dict(score(r, ""), heard=False, lost_start_ms=None, delay_ms=None, voiced=0, split=False, dropped=True, text="")
    u = kept[0]
    audio = x[u["first"] * BLOCK:(u["last"] + 1) * BLOCK]
    if nostt:
        return dict(heard=True, split=len(kept) > 1)
    text = REC(audio)
    rec = score(r, text)
    # the page: over his voice or his thinking, under 25 voiced blocks and not a stop word means "be quiet and listen", the words are dropped
    dropped = bool(u["barge"]) and u["voiced"] < 25
    rec.update(heard=True, lost_start_ms=max(0.0, (u["first"] * BLOCK - s0) / 16.0), delay_ms=((u["sent_at"] + 1) * BLOCK - s1) / 16.0,
               voiced=u["voiced"], split=len(kept) > 1, dropped=dropped, text=text)
    return rec


def uncut(r, **skw):
    x, s0, s1 = stream(r, **skw)
    text = REC(x[s0 - int(0.4 * RATE): s1 + int(1.0 * RATE)])
    return dict(score(r, text), text=text)


def show(title, table):
    print("\n== " + title)
    for k, v in table.items():
        print(f"  {k:58s} {json.dumps(v)}")
    sys.stdout.flush()


def js_check():
    """The port against the page's own function (run in Node), on six streams."""
    html = IFACE / "ui" / "index.html"
    bad = 0
    for j, r in enumerate(CMD[::22][:6]):
        x, _, _ = stream(r, level=(0.08, 0.03, 0.015)[j % 3], noise=("room", "fan")[j % 2], noise_rms=(0.002, 0.006)[j % 2], gap=(0, 0.6)[j % 2])
        for spk in (0, 1):
            with tempfile.TemporaryDirectory() as td:
                f = Path(td) / "a.f32"
                f.write_bytes(x.astype("<f4").tobytes())
                js = json.loads(subprocess.run(["node", str(Path(__file__).parent / "vad_js_check.js"), str(html), str(f), str(spk)],
                                               capture_output=True, text=True, check=True).stdout)
            py = [u for u in run_page(x, speaking=(lambda b, v: True) if spk else None) if u["kept"]]
            a = [(u["len"], u["voiced"], u["sent_at"]) for u in js]
            b = [(u["last"] - u["first"] + 1, u["voiced"], u["sent_at"]) for u in py]
            if a != b:
                bad += 1
                print("  MISMATCH", r["file"], spk, a, b)
    print(f"\n== port check against the page's own vadFeed in Node: {12 - bad} of 12 streams identical")
    return bad


def main():
    res = {}
    res["js_check_mismatches"] = js_check()
    CUR_KW = {}
    LEVELS = {"close 0.08": dict(level=0.08, noise_rms=0.002), "normal 0.03": dict(level=0.03, noise_rms=0.002),
              "quiet 0.015": dict(level=0.015, noise_rms=0.002), "normal 0.03 + fan 0.006": dict(level=0.03, noise="fan", noise_rms=0.006),
              "across the room (echo) 0.02 + fan 0.004": dict(level=0.02, noise="fan", noise_rms=0.004, reverb=True)}
    SETS = {"now (preroll 12, floor 0.012)": {}, "preroll 20": dict(preroll=20), "preroll 30": dict(preroll=30),
            "preroll 30 + floor 0.006": dict(preroll=30, abs_floor=0.006)}

    # E1: ordinary "Luke, ..." commands while he is silent
    t = {}
    for ln, lk in LEVELS.items():
        t[f"{ln} | not cut at all (reference)"] = agg([uncut(r, **lk) for r in CMD])
        for sn, sk in SETS.items():
            t[f"{ln} | {sn}"] = agg([capture(r, sk, **lk) for r in CMD])
    show("E1 commands with his name, Luke silent (128 clips each)", t); res["E1"] = t

    # E2: the name said softly
    t = {}
    for db in (-12,):
        for ln in ("normal 0.03", "close 0.08"):
            lk = LEVELS[ln]
            t[f"name {db} dB, {ln} | not cut (reference)"] = agg([uncut(r, name_db=db, **lk) for r in CMD])
            for sn, sk in SETS.items():
                t[f"name {db} dB, {ln} | {sn}"] = agg([capture(r, sk, name_db=db, **lk) for r in CMD])
    show("E2 name said softly", t); res["E2"] = t

    # E3: a pause after the name
    t = {}
    for gap in (0.4, 0.8):
        for db in (0, -10):
            for sn in ("now (preroll 12, floor 0.012)", "preroll 30 + floor 0.006"):
                t[f"pause {gap}s, name {db} dB | {sn}"] = agg([capture(r, SETS[sn], name_db=db, gap=gap, **LEVELS["normal 0.03"]) for r in CMD])
    show("E3 pause after the name (speech 0.03)", t); res["E3"] = t

    # E4: speaking over him, or while he is thinking
    t = {}
    BARGE = {"now (keeps 5 blocks)": {}, "keeps 12": dict(barge_pre=12), "keeps 20": dict(barge_pre=20),
             "keeps 12, bar 0.02/1.6x": dict(barge_pre=12, his_abs=0.02, his_mult=1.6)}
    for ln in ("close 0.08", "normal 0.03"):
        for mode in ("speaking", "busy"):
            for bn, bk in BARGE.items():
                if mode == "busy" and "bar" in bn:
                    continue
                rows = [capture(r, bk, speaking=mode == "speaking", busy=mode == "busy", **LEVELS[ln]) for r in CMD]
                t[f"{ln} | over his {'voice' if mode == 'speaking' else 'thinking'} | {bn}"] = agg(rows)
    show("E4 a command given while he talks or thinks (his own sound assumed fully cancelled)", t); res["E4"] = t
    short = {}
    for ln in ("close 0.08", "normal 0.03"):
        for r in CMD:
            c = capture(r, {}, speaking=True, **LEVELS[ln])
            short.setdefault(r["say"], []).append(c["dropped"])
    res["E4_dropped_by_phrase"] = {k: f"{sum(v)}/{len(v)}" for k, v in short.items()}
    show("E4 dropped as 'too short to be an order' (under 25 loud blocks), by phrase", res["E4_dropped_by_phrase"])

    # E5: the end. Delay from the last sound to the request, and pauses in mid-sentence.
    t = {}
    for end in (32, 24, 20, 16):
        rows = [capture(r, dict(end=end), **LEVELS["normal 0.03"]) for r in CMD + FOLLOW]
        t[f"end after {end} quiet blocks ({end * 32} ms)"] = agg(rows)
    show("E5a delay between the end of speech and the request leaving (192 clips, speech 0.03)", t); res["E5a"] = t
    t = {}
    for p in (0.4, 0.6, 0.8, 1.0, 1.2, 1.5):
        for end in (32, 24, 20, 16):
            rows = []
            for r in ASK:
                wb = word_bounds(r)
                if len(wb) < 3:
                    continue
                rows.append(capture(r, dict(end=end), pause=(wb[len(wb) // 2], p), nostt=True, **LEVELS["normal 0.03"]))
            t[f"pause {p}s in mid-sentence | end {end * 32} ms"] = agg(rows)
    show("E5b a pause in the middle of a question: 'split' = cut into two requests", t); res["E5b"] = t

    # E6: a noise that starts suddenly (fan spins up)
    t = {}
    for nr in (0.015, 0.03, 0.06):
        rng = _rng(f"step{nr}")
        n = 40 * RATE
        y = room_noise(n, rng) * 0.002
        y[5 * RATE:] += fan_noise(n - 5 * RATE, rng) * nr
        v = PageVad()
        opened = closed = None
        for b in range(n // BLOCK):
            u = v.feed(y[b * BLOCK:(b + 1) * BLOCK].astype(np.float32))
            if v.utt is not None and opened is None:
                opened = b
            if u and closed is None:
                closed = b
        t[f"fan starts at rms {nr}"] = dict(false_utterance=opened is not None, held_open_s=None if opened is None else round(((closed or n // BLOCK) - opened) * 0.032, 1),
                                           sent_to_recogniser=bool(v.out and v.out[0]["kept"]))
    show("E6 a steady noise that starts suddenly", t); res["E6"] = t

    # E7: the wake listener's cutter on "Luke, wake up"
    t = {}
    wk = [r for r in ROWS if r["say"] == "Luke, wake up."]
    for ln, lk in LEVELS.items():
        got, lost = 0, []
        for r in wk:
            x, s0, s1 = stream(r, **lk)
            d = WakeDetector()
            for b in range(len(x) // BLOCK):
                d.feed(x[b * BLOCK:(b + 1) * BLOCK])
            k = [u for u in d.out if u["kept"]]
            got += bool(k)
            if k:
                lost.append(max(0.0, (k[0]["first"] * BLOCK - s0) / 16.0))
        t[ln] = dict(cut_out=f"{got}/{len(wk)}", lost_start_ms_max=round(max(lost), 1) if lost else None)
    show("E7 wake listener's cutter on 'Luke, wake up' (8 voices)", t); res["E7"] = t

    (OUT / "capture.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
