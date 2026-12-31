"""1.3.1: the multi-part and list cases through real Claude, three runs each (bench.turn / bench.judge).
    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe multi_runs.py [model] [runs]
Nothing is sent anywhere but Claude; the result goes to multi_runs_<model>.json beside this file."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench  # noqa: E402

IDS = ["multi-remind-two", "multi-tell-two", "multi-task-three", "multi-task-four", "multi-mixed", "multi-not-split",
       "list-four", "list-two-plain"]


def main():
    model = sys.argv[1] if len(sys.argv) > 1 else "sonnet"
    runs = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    cases = {c["id"]: c for c in (json.loads(x) for x in (HERE / "cases.jsonl").read_text(encoding="utf-8").splitlines() if x.strip())}
    out, total, good = [], 0, 0
    for cid in IDS:
        c = cases[cid]
        for r in range(runs):
            acts, said, secs = bench.turn(c, model)
            ok, why = bench.judge(c, acts, said)
            total += 1
            good += ok
            print(f"{'ok  ' if ok else 'FAIL'} {cid:<18} run {r + 1}  {secs:4.1f}s  {[(a['verb'], *a['args']) for a in (acts or [])]}  {said[:90]!r}"
                  + (f"  <- {why}" if why else ""), flush=True)
            out.append({"id": cid, "run": r + 1, "ok": ok, "acts": acts, "said": said, "why": why})
    print(f"\n{good} of {total} right ({model}, {runs} runs each)")
    (HERE / f"multi_runs_{model}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
