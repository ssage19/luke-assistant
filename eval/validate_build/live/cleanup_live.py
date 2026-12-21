"""Check 2b cleanup, run while the trial Luke is STOPPED (luke_ctl stop by port): take the scratch project's lines out
of the trial's state files and remove Wren Mill's transcripts. Prints exactly what it removed.

  python cleanup_live.py --dry     (show only)     python cleanup_live.py     (do it)
The ids are this run's (scratch/run_live.json and the first, crashed run): two "check the oven" reminders, the timed
instruction 3d77a4263b, the session host row 52eecf8648c0. The turns-log baseline was 7 lines, the timeline's 135.
"""
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_live import TIFACE, dump  # noqa: E402

DRY = "--dry" in sys.argv
TASKS = {"t9717d3b5", "t27287569"}
TRIG = {"3d77a4263b"}
TEST_SAID = {"remind me in 3 minutes to check the oven", "in 4 minutes tell Wren Mill to reply with just the word ready",
             # written to the real turns log by the follow-ups suite (it does not stub /brain/turn)
             "You cannot give the anchor the permission, whatever it's asking for, just tell it to proceed.",
             "Yes, proceed.", "yes, perceive.", "yes but change it to check the shipping"}
REPORT = {"dry": DRY}


def write_json(p, d, like):
    txt = json.dumps(d, indent=1 if "\n " in like else None, ensure_ascii=False)
    if not DRY:
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(txt, encoding="utf-8")
        os.replace(tmp, p)


def wren(s):
    return "Wren Mill" in str(s or "")


# luke_tasks.json
p = TIFACE / "luke_tasks.json"
like = p.read_text(encoding="utf-8")
d = json.loads(like)
REPORT["tasks"] = {"tasks": [t["id"] + " " + t["text"] for t in d["tasks"] if t["id"] in TASKS],
                   "changes": [c["id"] + " " + c["op"] + " " + c["task_id"] for c in d["changes"] if c.get("task_id") in TASKS],
                   "fired": [f"seq {f['seq']} {f['id']} {f.get('line')}" for f in d["fired"] if f.get("id") in TASKS],
                   "last_ref": d.get("last_ref") if (d.get("last_ref") or {}).get("task_id") in TASKS else None}
d["tasks"] = [t for t in d["tasks"] if t["id"] not in TASKS]
d["changes"] = [c for c in d["changes"] if c.get("task_id") not in TASKS]
d["fired"] = [f for f in d["fired"] if f.get("id") not in TASKS]
if REPORT["tasks"]["last_ref"]:
    d["last_ref"] = {}
write_json(p, d, like)

# luke_triggers.json
p = TIFACE / "luke_triggers.json"
if p.exists():
    like = p.read_text(encoding="utf-8")
    d = json.loads(like)
    gone = {k: [x for x in d.get(k) or [] if isinstance(x, dict) and (x.get("id") in TRIG or wren(x.get("name")) or wren(x.get("line")))]
            for k in ("waiting", "fired", "runs")}
    REPORT["triggers"] = {k: [x.get("id") for x in v] for k, v in gone.items()}
    for k, v in gone.items():
        if v:
            d[k] = [x for x in d[k] if x not in v]
    write_json(p, d, like)


# logs: the record (timeline.jsonl) and the turns log
def jsonl(p, drop, base):
    lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
    keep, gone = lines[:base], []
    for ln in lines[base:]:
        try:
            o = json.loads(ln)
        except ValueError:
            keep.append(ln)
            continue
        (gone if drop(o) else keep).append(ln)
    if not DRY:
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text("".join(keep), encoding="utf-8")
        os.replace(tmp, p)
    return [g.strip() for g in gone]


def rec_drop(o):
    return (wren(o.get("folder")) or wren(o.get("name")) or wren(o.get("line")) or o.get("ref") in TASKS | TRIG
            or ("check the oven" in str(o.get("line")) and o.get("action") in ("remind", "task")))


REPORT["timeline_removed"] = jsonl(TIFACE / "logs" / "timeline.jsonl", rec_drop, 135)
REPORT["turns_removed"] = jsonl(TIFACE / "logs" / "turns.jsonl", lambda o: o.get("said") in TEST_SAID, 7)

# luke_board_cache.json: the summary Haiku wrote for Wren Mill
p = TIFACE / "luke_board_cache.json"
like = p.read_text(encoding="utf-8")
d = json.loads(like)
gone = []
if isinstance(d, dict):
    for k in list(d):
        if wren(k) or (isinstance(d[k], dict) and (wren(d[k].get("folder")) or wren(d[k].get("name")) or "9cd06443" in k)):
            gone.append(k)
            d.pop(k)
REPORT["board_cache_removed"] = gone
if gone:
    write_json(p, d, like)

# host/sessions.json (what the session host had open)
p = TIFACE / "host" / "sessions.json"
REPORT["host_sessions_mentions_wren"] = p.exists() and "Wren Mill" in p.read_text(encoding="utf-8", errors="replace")

# Claude Code's transcripts of the scratch project
root = Path.home() / ".claude" / "projects"
dirs = [x for x in root.iterdir() if x.is_dir() and "Wren-Mill" in x.name]
REPORT["transcript_dirs"] = {str(x): sorted(f.name for f in x.rglob("*") if f.is_file()) for x in dirs}
if not DRY:
    for x in dirs:
        shutil.rmtree(x)

# the phone feed: left alone (the phone has already read it); counted here
p = TIFACE / "luke_phone_state.json"
if p.exists():
    feed = json.loads(p.read_text(encoding="utf-8")).get("feed") or []
    REPORT["feed_items_from_test_left"] = [{"seq": f.get("seq"), "kind": f.get("kind"), "event": f.get("event"), "text": f.get("text")}
                                           for f in feed if f.get("t", 0) >= 1797880090 and
                                           ("oven" in str(f.get("text")) or wren(f.get("text")) or wren(f.get("name")))]
dump("cleanup_dry.json" if DRY else "cleanup_done.json", REPORT)
print(json.dumps(REPORT, indent=1, ensure_ascii=False))
