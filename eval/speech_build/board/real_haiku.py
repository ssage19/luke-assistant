"""One or two real Haiku summaries on real transcripts, through the same path the board uses (luke_claude, no tools).
Nothing is written to the real board cache: this calls ask_claude() and parse_summary() directly.

For each transcript named on the command line (default: the ones in luke_board_cache.json), it takes the most recent
report in which the session asked several things, shows the fallback list and the summary's list.
"""
import json
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
INTERFACE = HERE.parent.parent.parent / "interface"
sys.path.insert(0, str(INTERFACE))

import luke_server as L                # noqa: E402
import luke_projects as P              # noqa: E402

want = [a for a in sys.argv[1:] if not a.startswith("--")]
limit = 2
paths = [Path(k) for k in json.loads((INTERFACE / "luke_board_cache.json").read_text(encoding="utf-8"))["entries"]]
out = []
done = 0
for f in paths:
    if want and not any(w.lower() in str(f).lower() for w in want):
        continue
    if not f.exists() or done >= limit:
        continue
    msgs = L.tail_messages(f)
    pick = None
    for i in range(len(msgs) - 1, -1, -1):
        m = msgs[i]
        if m["role"] == "assistant" and P.asks_user(m["text"]) and len(P.raw_questions(m["text"].replace("**", "").replace("`", ""))) >= 2:
            pick = i
            break
    name = Path(L.session_cwd(f) or f.parent.name).name
    if pick is None:
        print(f"\n== {name}: no report with several questions in its recent transcript ==")
        continue
    upto = msgs[:pick + 1]
    gist = L.session_gist(upto)
    fb = P._fallback(gist, "needs_you", [])
    material = P._material(name, gist, "assistant", [])
    print(f"\n== {name}: report {pick + 1} of {len(msgs)} messages, {len(gist['last'])} characters; material {len(material)} characters ==")
    print("close of the report (last 900 characters):")
    print("   " + gist["last"][-900:])
    print("fallback questions:")
    for n, q in enumerate(fb["questions"], 1):
        print(f"   {n}. {q}")
    t0 = time.time()
    text, err = P.ask_claude(P.SUMMARY_SYSTEM, material)
    dt = time.time() - t0
    s = P.parse_summary(text) if text else None
    print(f"Haiku answered in {dt:.1f} s, {len(text)} characters{', error: ' + err if err else ''}")
    print("raw answer: " + text)
    if s:
        print("purpose:  " + s["purpose"])
        print("standing: " + s["standing"])
        print(f"questions ({len(s['questions'])}):")
        for n, q in enumerate(s["questions"], 1):
            print(f"   {n}. {q}   [{len(q.split())} words]")
    out.append({"project": name, "seconds": round(dt, 1), "fallback": fb["questions"], "summary": s, "error": err})
    done += 1
(HERE / "real_haiku.out.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
try:
    import luke_claude as C
    with C._LOCK:
        left = dict(C._STANDBY)
        C._STANDBY.clear()
    if left.get("proc"):
        C._kill(left["proc"])
except Exception as e:  # noqa: BLE001
    print("cleanup:", type(e).__name__, e)
