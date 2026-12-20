"""Tables from results\\bench_*.json. usage: summarize.py [--sub] [--errors engine]"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from common import CONDS, ROOT, WAKE, edits, first_word, manifest, norm

MAN = {r["file"]: r for r in manifest()}
SUBFILES = {r["file"] for r in manifest()[::3]}
SUBCONDS = ["clean", "room10", "fan5", "far"]


def stats(rows):
    e = n = 0
    cmd = cmd_ok = named = name_ok = luke_ok = num = num_ok = 0
    for x in rows:
        r = MAN[x["file"]]
        ref, hyp = norm(r["ref"]), norm(x["hyp"])
        a, b = edits(ref, hyp)
        e += a; n += b
        if r["kind"] in ("cmd", "follow"):
            cmd += 1; cmd_ok += ref == hyp
        if r["kind"] == "num":
            num += 1; num_ok += ref == hyp
        if r["ref"].startswith("luke"):
            named += 1
            fw = first_word(x["hyp"])
            name_ok += fw in WAKE; luke_ok += fw == "luke"
    ms = [x["ms"] for x in rows]
    return dict(n=len(rows), wer=round(100 * e / max(1, n), 1), cmd=round(100 * cmd_ok / max(1, cmd), 1), name=round(100 * name_ok / max(1, named), 1),
                luke=round(100 * luke_ok / max(1, named), 1), num=round(100 * num_ok / max(1, num), 1),
                ms_med=round(float(np.median(ms))), ms_p95=round(float(np.percentile(ms, 95))), ms_max=round(max(ms)))


def main():
    sub = "--sub" in sys.argv
    res = {}
    for f in sorted((ROOT / "results").glob("bench_*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        rows = d["rows"]
        if sub:
            rows = [x for x in rows if x["file"] in SUBFILES and x["cond"] in SUBCONDS]
        elif d["sub"]:
            continue
        tag = f.stem[6:]
        by = defaultdict(list)
        for x in rows:
            by[x["cond"]].append(x)
        res[tag] = dict(all=stats(rows), threads=d["threads"], load_s=d["load_s"], **{c: stats(v) for c, v in by.items()})
        if tag in ("current", "v2-n20", "v2-n15"):                 # the same output with the one-line repair of a repeated name
            fixed = [dict(x, hyp=re.sub(r"^\W*((?:hey\W+)?luke)(?:\W+luke)+\b", r"\1", x["hyp"], flags=re.I)) for x in rows]
            by2 = defaultdict(list)
            for x in fixed:
                by2[x["cond"]].append(x)
            res[tag + " + repair"] = dict(all=stats(fixed), threads=d["threads"], load_s=d["load_s"], **{c: stats(v) for c, v in by2.items()})
    conds = SUBCONDS if sub else CONDS
    print(("SUBSET (96 clips x 4 rooms)" if sub else "FULL SET (288 clips x 6 rooms)"))
    print(f"{'engine':28s} {'WER%':>5s} {'cmd%':>5s} {'name%':>5s} {'Luke%':>5s} {'num%':>5s} {'med':>5s} {'p95':>5s} {'max':>5s} | WER by room: " + " ".join(f"{c:>6s}" for c in conds) + " | cmd-exact by room")
    for tag, r in sorted(res.items(), key=lambda kv: kv[1]["all"]["wer"]):
        a = r["all"]
        print(f"{tag:28s} {a['wer']:5.1f} {a['cmd']:5.1f} {a['name']:5.1f} {a['luke']:5.1f} {a['num']:5.1f} {a['ms_med']:5d} {a['ms_p95']:5d} {a['ms_max']:5d} |              "
              + " ".join(f"{r[c]['wer']:6.1f}" for c in conds) + " | " + " ".join(f"{r[c]['cmd']:5.1f}" for c in conds))
    (ROOT / "results" / ("summary_sub.json" if sub else "summary.json")).write_text(json.dumps(res, indent=1), encoding="utf-8")
    if "--errors" in sys.argv:
        tag = sys.argv[sys.argv.index("--errors") + 1]
        d = json.loads((ROOT / "results" / f"bench_{tag}.json").read_text(encoding="utf-8"))
        seen = defaultdict(int)
        for x in d["rows"]:
            r = MAN[x["file"]]
            if norm(r["ref"]) != norm(x["hyp"]):
                seen[(r["ref"], norm(x["hyp"]))] += 1
        for (ref, hyp), k in sorted(seen.items(), key=lambda kv: -kv[1])[:60]:
            print(f"{k:3d}  {ref}  ->  {hyp}")


if __name__ == "__main__":
    main()
