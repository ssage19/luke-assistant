"""1.3.1 validation cleanup, run while the trial Luke is STOPPED (luke_ctl stop, by port): take this run's lines out of
the trial's state files. Prints exactly what it removed (scratch/cleanup131_{dry,done}.json).

  python cleanup131.py --dry     (show only)     python cleanup131.py     (do it)

From live131.py (scratch/live131.json): the reminders t06419dba (check the oven) and t7d6fb4c2 (stretch) and their
changes; last_ref pointed at one of them. The wrap-up's three tasks were already removed by Undo (their changes went
with them). The record (logs/timeline.jsonl) had 151 lines before the run, logs/egress.jsonl 93; every line after those
belongs to this run (checked by eye: t >= 1797903867, the run's start). Also luke_since.json, which did not exist before
the browser suites: the "updates page" suite's real page posted /brain/today/briefed at 19:36:11, which acked the
"since you left" block. Not restorable: luke_today.json's last_brief_t (its earlier value was only hashed).
The phone feed's quiet "task" lines from the run are counted, not removed (the phone may already have read them).
"""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TIFACE = Path(os.environ["LOCALAPPDATA"]) / "LUKE" / "interface"
DRY = "--dry" in sys.argv
RUN_T0 = 1797903867.0
TASKS = {"t06419dba", "t7d6fb4c2"}
WRAP = {"finish the invoice draft", "water the ferns", "book the dentist"}
REPORT = {"dry": DRY}


def write(p, txt):
    if not DRY:
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(txt, encoding="utf-8")
        os.replace(tmp, p)


# luke_tasks.json (written by luke_persist as compact JSON)
p = TIFACE / "luke_tasks.json"
raw = p.read_text(encoding="utf-8")
d = json.loads(raw)
REPORT["tasks_removed"] = [t["id"] + " " + t["text"] for t in d["tasks"] if t["id"] in TASKS or t["text"] in WRAP]
REPORT["changes_removed"] = [c["id"] + " " + c["op"] + " " + c["task_id"] for c in d["changes"] if c.get("task_id") in TASKS]
REPORT["fired_removed"] = [f.get("id") for f in d["fired"] if f.get("id") in TASKS]
d["tasks"] = [t for t in d["tasks"] if not (t["id"] in TASKS or t["text"] in WRAP)]
d["changes"] = [c for c in d["changes"] if c.get("task_id") not in TASKS]
d["fired"] = [f for f in d["fired"] if f.get("id") not in TASKS]
if (d.get("last_ref") or {}).get("task_id") in TASKS:
    REPORT["last_ref_cleared"] = d["last_ref"]
    d["last_ref"] = {}
REPORT["tasks_seq_left"] = d.get("seq")
sep = (",", ":") if '":' in raw and '": ' not in raw else None
write(p, json.dumps(d, separators=sep, ensure_ascii=False))


def cut(path, base):
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    gone = lines[base:]
    bad = [g for g in gone if float(json.loads(g).get("t") or 0) < RUN_T0]
    if bad:
        raise SystemExit(f"{path.name}: a line after {base} is older than the run; nothing changed")
    write(path, "".join(lines[:base]))
    return [g.strip()[:160] for g in gone]


REPORT["timeline_removed"] = cut(TIFACE / "logs" / "timeline.jsonl", 151)
REPORT["egress_removed"] = cut(TIFACE / "logs" / "egress.jsonl", 93)

s = TIFACE / "luke_since.json"
if s.exists():
    REPORT["since_removed"] = s.read_text(encoding="utf-8")
    if not DRY:
        s.unlink()

f = TIFACE / "luke_phone_state.json"
feed = json.loads(f.read_text(encoding="utf-8")).get("feed") or []
REPORT["feed_items_from_run_left"] = [{"seq": x.get("seq"), "kind": x.get("kind"), "event": x.get("event"), "op": x.get("op"),
                                       "text": x.get("text")} for x in feed if float(x.get("t") or 0) >= RUN_T0 - 2000]
(HERE / "scratch" / ("cleanup131_dry.json" if DRY else "cleanup131_done.json")).write_text(
    json.dumps(REPORT, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps(REPORT, indent=1, ensure_ascii=False))
