"""The capture changes proposed in the report, measured as packages against today's settings on the same streams."""
import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, RATE, WAKE, edits, first_word, norm
from vadport import BLOCK
import capture_sim as C
import engines as E

V2 = E.CUR / "parakeet-tdt-0.6b-v2-int8"
R25 = C.REC
R20 = E.transducer(V2, threads=4, score=2.0)
R15 = E.transducer(V2, threads=4, score=1.5)


def dedupe(t):
    return re.sub(r"^\W*((?:hey\W+)?luke)(?:\W+luke)+\b", r"\1", t, flags=re.I)


PACK = {
    "A  today (keeps 0.29 s before, bar 0.012, names 2.5)": (dict(), R25, False),
    "B  today + repeated-name repair": (dict(), R25, True),
    "C  keeps 0.67 s before, names 2.0, repair": (dict(preroll=24), R20, True),
    "D  keeps 0.67 s before, bar 0.008, names 2.0, repair": (dict(preroll=24, abs_floor=0.008), R20, True),
    "E  keeps 0.67 s before, bar 0.008, names 1.5, repair": (dict(preroll=24, abs_floor=0.008), R15, True),
}
SCEN = {
    "normal 0.03": dict(level=0.03, noise_rms=0.002),
    "normal 0.03 + fan 0.006": dict(level=0.03, noise="fan", noise_rms=0.006),
    "across the room (echo) 0.02 + fan 0.004": dict(level=0.02, noise="fan", noise_rms=0.004, reverb=True),
    "name said softly (-12 dB), normal 0.03": dict(level=0.03, noise_rms=0.002, name_db=-12),
    "soft name (-10 dB) then 0.4 s pause": dict(level=0.03, noise_rms=0.002, name_db=-10, gap=0.4),
}


def one(r, vadkw, rec, fix, **skw):
    x, s0, s1 = C.stream(r, **skw)
    kept = [u for u in C.run_page(x, **vadkw) if u["kept"] and u["last"] * BLOCK > s0 - RATE]
    if not kept:
        return dict(C.score(r, ""), heard=False, stutter=False, lost_start_ms=None)
    u = kept[0]
    t = rec(x[u["first"] * BLOCK:(u["last"] + 1) * BLOCK])
    st = bool(re.search(r"\b(luke\W+){2,}", t, re.I))
    if fix:
        t = dedupe(t)
    d = C.score(r, t)
    d.update(heard=True, stutter=st, lost_start_ms=max(0.0, (u["first"] * BLOCK - s0) / 16.0))
    return d


def main():
    res = {}
    for sn, sk in SCEN.items():
        for pn, (vk, rec, fix) in PACK.items():
            rows = [one(r, vk, rec, fix, **sk) for r in C.CMD]
            a = C.agg(rows)
            a["stutter"] = round(100 * sum(x["stutter"] for x in rows) / len(rows), 1)
            res[f"{sn} | {pn}"] = a
            print(f"{sn:42s} | {pn:55s} name {a['name']:5.1f}%  exact {a['exact']:5.1f}%  WER {a['wer']:5.1f}%  repeated name {a['stutter']:4.1f}%  start lost (mean) {a.get('lost_start_mean', 0):6.1f} ms", flush=True)
    # phrases without his name: nothing may be added
    for pn, (vk, rec, fix) in PACK.items():
        rows = [one(r, vk, rec, fix, level=0.03, noise="fan", noise_rms=0.006) for r in C.FOLLOW]
        ghost = sum(x["name"] for x in rows)
        res[f"no-name phrases, fan | {pn}"] = dict(n=len(rows), exact=round(100 * sum(x["exact"] for x in rows) / len(rows), 1), name_invented=ghost,
                                                  heard=round(100 * sum(x["heard"] for x in rows) / len(rows), 1))
        print(f"no-name phrases + fan | {pn:55s} {json.dumps(res[f'no-name phrases, fan | {pn}'])}", flush=True)
    (ROOT / "results" / "proposal_check.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
