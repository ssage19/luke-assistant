"""Where Luke's first word goes (2026-12-18): time from the request to Claude's first word, by model, effort and
whether the process was started beforehand (Luke always starts the next one after a reply). Uses Luke's own system
prompt and the bench's realistic context; nothing is sent anywhere but Claude (through the signed-in `claude`).
    ..\\..\\interface\\server-venv\\Scripts\\python.exe probe_first_word.py [runs]
"""
import json
import statistics as st
import sys
import time
from pathlib import Path

IFACE = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.path.insert(0, str(IFACE.parent / "eval" / "brain_build"))
sys.stdout.reconfigure(encoding="utf-8")
import luke_claude  # noqa: E402
import bench  # noqa: E402

RUNS = int(sys.argv[1]) if len(sys.argv) > 1 else 3
SAID = ["what time is it?", "how's yarrow panel doing?", "tell yarrow panel to rerun the fit test"]


def one(model, effort, warm, said):
    msgs = [{"role": "system", "content": bench.SYSTEM},
            {"role": "user", "content": bench.CTX + "\n" + bench.LENGTH + "\n\n[The user says:]\n" + said}]
    system = luke_claude.render(msgs)[0] + luke_claude.ADDENDUM
    key = (model, effort, __import__("hashlib").sha256(system.encode("utf-8")).hexdigest())
    if warm:
        luke_claude.prepare(key, model, system, effort)
        time.sleep(4)                                   # as between two turns: the process has started and waits
    else:
        luke_claude.drop()
    t0, first, figs = time.time(), None, {}
    for k, v in luke_claude.reply(msgs, model, 200, {}, effort):
        if k == "text" and first is None:
            first = time.time() - t0
        elif k == "done":
            figs = v
        elif k == "error":
            return None, {"error": v}
    luke_claude.drop()
    return first, figs


rows = []
for model in ("sonnet", "haiku"):
    for effort in ("", "low"):
        for warm in (True, False):
            if not warm and effort:
                continue
            got = []
            for i in range(RUNS):
                f, figs = one(model, effort, warm, SAID[i % len(SAID)])
                got.append(f)
                print(f"  {model:6s} effort={effort or 'default':7s} {'warm' if warm else 'cold'}  first word {f if f is None else round(f, 2)} s  {figs.get('warm')}", flush=True)
            ok = [x for x in got if x is not None]
            rows.append({"model": model, "effort": effort or "default", "warm": warm, "median_s": round(st.median(ok), 2) if ok else None, "runs": got})
print("\nmedian seconds to the first word:")
for r in rows:
    print(f"  {r['model']:6s} {r['effort']:7s} {'warm' if r['warm'] else 'cold'}  {r['median_s']}")
(Path(__file__).with_name("first_word.json")).write_text(json.dumps(rows, indent=1), encoding="utf-8")
