"""Runs bench.py's real path (luke_claude.reply -> claude -p, Luke's real system prompt) for chosen cases N times each
and prints per-case pass rates. Results go to results_<model>_<tag>.json beside this file.
    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe repeat.py [model] [--n 3] [--prefix v13-] [--tag new] [ids...]
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parents[1] / "brain_build"
sys.path.insert(0, str(BENCH))
import bench  # noqa: E402  (sets up interface/ on sys.path)

sys.stdout.reconfigure(encoding="utf-8")


def main():
    args = sys.argv[1:]
    model = args.pop(0) if args and args[0] in bench.luke_claude.MODELS else "sonnet"
    n, prefix, tag, ids = 3, "", "run", []
    while args:
        a = args.pop(0)
        if a == "--n":
            n = int(args.pop(0))
        elif a == "--prefix":
            prefix = args.pop(0)
        elif a == "--tag":
            tag = args.pop(0)
        else:
            ids.append(a)
    cases = [json.loads(x) for x in (BENCH / "cases.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    cases = [c for c in cases if (not ids or c["id"] in ids) and c["id"].startswith(prefix)]
    out, t0 = [], time.time()
    for c in cases:
        runs = []
        for i in range(n):
            acts, said, secs = bench.turn(c, model)
            good, why = bench.judge(c, acts, said)
            runs.append({"ok": good, "acts": acts, "said": said, "why": why, "s": round(secs, 1)})
            print(f"{'ok  ' if good else 'FAIL'} {c['id']:<22} #{i + 1} {secs:4.1f}s  "
                  f"{[(a['verb'], *a['args']) for a in (acts or [])]}  {said[:80]!r}" + (f"  <- {why}" if why else ""), flush=True)
        out.append({"id": c["id"], "said": c["said"], "pass": sum(r["ok"] for r in runs), "n": n, "runs": runs})
    print("\nPer case:")
    for r in out:
        print(f"  {r['id']:<22} {r['pass']}/{r['n']}")
    tot = sum(r["pass"] for r in out)
    print(f"\n{tot} of {sum(r['n'] for r in out)} runs right ({model}, {time.time() - t0:.0f}s)")
    (HERE / f"results_{model}_{tag}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
