"""Workbench jobs (luke_workbench, luke_files.find_files, 1.3 item 14). Offline: the session host is a stand-in
(luke_term.open_session / row), the phone module is a stand-in, and every file lives in a scratch folder of this
suite (eval/workbench_build/scratch/run-<n>), allowed through a temporary luke_access file. Nothing is written
anywhere else.
    python t_workbench.py
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
ok = bad = 0


def check(cond, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if cond else (ok, bad + 1)
    if not cond:
        print("FAIL", what, flush=True)


# ---------------------------------------------------------------- scratch
SCR_BASE = HERE / "scratch"
SCR_BASE.mkdir(exist_ok=True)
for old in SCR_BASE.glob("run-*"):
    shutil.rmtree(old, ignore_errors=True)
SCR = SCR_BASE / f"run-{os.getpid()}"
SCR.mkdir()
HOME = SCR / "home"
DL, DOCS, OUTSIDE, BENCH = HOME / "Downloads", HOME / "Documents", SCR / "outside", SCR / "bench"
for d in (DL, DOCS, OUTSIDE, HOME / "Documents" / ".ssh", HOME / "Downloads" / "Archive"):
    d.mkdir(parents=True, exist_ok=True)


def w(p, text):
    p.write_text(text, encoding="utf-8", newline="")
    return p


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


OCT = w(DL / "statement-oct.csv", "date,amount\n2026-10-01,-12.50\n")
NOV = w(DL / "statement-nov.csv", "date,amount\n2026-11-01,-40.00\n")
DEC = w(DL / "statement-dec.csv", "date,amount\n2026-12-01,-7.25\n")
w(DL / "budget.csv", "a\n")
w(DOCS / "budget.csv", "b\n")
w(DOCS / "api_key.csv", "secret\n")
w(DOCS / ".ssh" / "keys.csv", "secret\n")
w(OUTSIDE / "elsewhere.csv", "x\n")
w(DL / "Archive" / "old.txt", "old\n")
ORIG = {p: sha(p) for p in (OCT, NOV, DEC)}

# ---------------------------------------------------------------- stand-ins
FEED, PUSH, OPENED, NOTIFIED = [], [], [], []
ROWS = {}
P = types.ModuleType("luke_phone")
P.add_feed = lambda it, phone=False: (FEED.append(it), dict(it, seq=len(FEED)))[1]
P.log = lambda m: None
sys.modules["luke_phone"] = P
PP = types.ModuleType("luke_phone_push")
PP._queue_push = lambda kind, it: PUSH.append((kind, it))
sys.modules["luke_phone_push"] = PP
T = types.ModuleType("luke_term")
NEXT = {"ok": True}


def _open(folder, session="", fresh=False, fork_ok=False, cols=120, rows=34, preset=None):
    OPENED.append({"folder": folder, "fresh": fresh, "preset": dict(preset) if preset else None, "session": session})
    if not NEXT["ok"]:
        return {"ok": False, "message": "my session host would not start"}
    hid = f"{len(OPENED):012x}"
    ROWS[hid] = {"id": hid, "alive": True, "state": "prompt", "folder": folder, "name": Path(folder).name}
    return {"ok": True, "id": hid, "mode": "new" if fresh else "resume", "name": Path(folder).name, "folder": folder}


T.open_session = _open
T.row = lambda hid: dict(ROWS[hid]) if hid in ROWS else None
T.notify = lambda key, title, body: NOTIFIED.append((key, title, body))
sys.modules["luke_term"] = T

import luke_files  # noqa: E402
import luke_platform  # noqa: E402

luke_files.ACCESS_FILE = SCR / "luke_access.json"
luke_platform.restrict = lambda p: True           # no icacls on scratch folders
check(luke_files.allow(str(DL))[0] and luke_files.allow(str(DOCS))[0], "allowed the scratch folders")

import luke_prefs  # noqa: E402
import luke_presets  # noqa: E402
import luke_timeline  # noqa: E402
import luke_workbench as WB  # noqa: E402

check(not luke_prefs.set("workbench_root", "relative/bench")[0], "a relative workbench is refused")
check(luke_prefs.set("workbench_root", str(BENCH))[0], "the workbench root is set")
check(WB.root() == BENCH, "root() follows the pref")

# ---------------------------------------------------------------- find_files
f, m, a = luke_files.find_files(["statement-oct.csv", "statement-nov", str(DEC)])
check([p.name for p in f] == ["statement-oct.csv", "statement-nov.csv", "statement-dec.csv"] and not m and not a, f"names, stem, absolute path: {f} {m} {a}")
f, m, a = luke_files.find_files(["budget.csv"])
check(not f and "budget.csv" in a and len(a["budget.csv"]) == 2, "two budget.csv: ambiguous, never guessed")
f, m, a = luke_files.find_files(["Documents/budget.csv"])
check([p.parent.name for p in f] == ["Documents"], "a folder part settles it")
f, m, a = luke_files.find_files(["api_key.csv", str(DOCS / "api_key.csv")])
check(not f and len(m) == 2, "a secret-looking file is refused by name and by path")
f, m, a = luke_files.find_files(["keys.csv", str(DOCS / ".ssh" / "keys.csv")])
check(not f and len(m) == 2, "a file in .ssh is refused")
f, m, a = luke_files.find_files([str(OUTSIDE / "elsewhere.csv"), "elsewhere.csv"])
check(not f and len(m) == 2, "a file outside the allowed folders is refused")
f, m, a = luke_files.find_files(["*.csv"])
check(not f and a.get("*.csv") == [], "a glob with no folder asks which folder")
f, m, a = luke_files.find_files(["Downloads/statement-*.csv"])
check(sorted(p.name for p in f) == ["statement-dec.csv", "statement-nov.csv", "statement-oct.csv"], f"a glob in a named folder: {f} {m} {a}")
f, m, a = luke_files.find_files(["statement-*.csv in Downloads"])
check(len(f) == 3, "“*.csv in Downloads” form")
f, m, a = luke_files.find_files(["nothing-like-this.csv"])
check(not f and m == ["nothing-like-this.csv"], "a missing name is reported")
# links and junctions
LINKED = 0
try:
    os.symlink(OCT, DL / "link-oct.csv")
    LINKED += 1
except OSError:
    pass
if LINKED:
    f, m, a = luke_files.find_files([str(DL / "link-oct.csv"), "link-oct.csv"])
    check(not f, "a symlink is never taken")
JUNC = DL / "junc"
if os.name == "nt":
    subprocess.run(["cmd", "/c", "mklink", "/J", str(JUNC), str(OUTSIDE)], capture_output=True)
else:
    try:
        os.symlink(OUTSIDE, JUNC, target_is_directory=True)
    except OSError:
        pass
if JUNC.exists():
    f, m, a = luke_files.find_files([str(JUNC / "elsewhere.csv")])
    check(not f and m, "a path through a junction is refused")
    luke_files._INDEX.clear()
    f, m, a = luke_files.find_files(["elsewhere.csv"])
    check(not f, "a file reached through a junction is not found by name")
else:
    print("(no junction could be made: that check skipped)")
# a hard link: a plain file here whose other name may be outside every allowed folder (validation 2026-12-21)
try:
    os.link(OUTSIDE / "elsewhere.csv", DL / "hard-elsewhere.csv")
    luke_files._INDEX.clear()
    f, m, a = luke_files.find_files([str(DL / "hard-elsewhere.csv"), "hard-elsewhere.csv"])
    check(not f, "a hard link is never taken")
    (DL / "hard-elsewhere.csv").unlink()
    luke_files._INDEX.clear()
except OSError:
    print("(no hard link could be made: that check skipped)")

# ---------------------------------------------------------------- limits and refusals in create
ok_, line, job = WB.create("Budget", "Make a monthly budget", [])
check(not ok_ and "Which files" in line, "no files: asks which")
ok_, line, job = WB.create("Budget", "Make a monthly budget", ["budget.csv"])
check(not ok_ and line.startswith("Which budget.csv") and "Downloads" in line and "Documents" in line, f"ambiguous line: {line}")
ok_, line, job = WB.create("Budget", "Make a monthly budget", ["nothing-like-this.csv"])
check(not ok_ and line.startswith("I couldn't find"), "missing line")
ok_, line, job = WB.create("Budget", "", ["statement-oct.csv"])
check(not ok_ and "What should" in line, "no instruction: asks what")
saved = (WB.MAX_FILES, WB.MAX_FILE, WB.MAX_TOTAL)
WB.MAX_FILES = 2
ok_, line, _ = WB.create("Budget", "x", ["statement-oct.csv", "statement-nov.csv", "statement-dec.csv"])
check(not ok_ and "at most 2" in line, "file count limit")
WB.MAX_FILES, WB.MAX_FILE = 50, 10
ok_, line, _ = WB.create("Budget", "x", ["statement-oct.csv"])
check(not ok_ and "200 MB" in line, "per-file size limit")
WB.MAX_FILE, WB.MAX_TOTAL = saved[1], 40
ok_, line, _ = WB.create("Budget", "x", ["statement-oct.csv", "statement-nov.csv"])
check(not ok_ and "500 MB" in line, "total size limit")
WB.MAX_FILES, WB.MAX_FILE, WB.MAX_TOTAL = saved
check(not OPENED and not BENCH.exists(), "nothing was made for a refused job")

# ---------------------------------------------------------------- a job
real_get = luke_presets.get
luke_presets.get = lambda folder: {"model": "opus", "effort": "high", "mode": "auto", "prompt": "do something else"}
with luke_timeline.acting("pc", "make a budget from statement-oct, statement-nov and statement-dec"):
    ok_, line, job = WB.create("Budget", "Make a monthly budget from these bank statements",
                               ["statement-oct.csv", "statement-nov.csv", "statement-dec.csv"], "pc",
                               "make a budget from statement-oct, statement-nov and statement-dec")
luke_presets.get = real_get
check(ok_ and line.startswith("I've copied 3 files into a workbench job, “Budget”, and started it.") and "originals are untouched" in line, line)
J = Path(job["folder"])
check(J.parent == BENCH and J.name == time.strftime("%Y-%m-%d") + " Budget", f"job folder {J}")
check((J / "out").is_dir() and (J / "in").is_dir(), "in/ and out/ made")
for s in job["sources"]:
    check(sha(J / s["rel"]) == s["sha256"] == ORIG[Path(s["src"])], f"copy byte-identical: {s['rel']}")
check(all(sha(p) == h for p, h in ORIG.items()), "originals untouched")
md = (J / "JOB.md").read_text(encoding="utf-8")
check("Make a monthly budget from these bank statements" in md and "in/statement-oct.csv" in md and WB.RULES in md, "JOB.md content")
o = OPENED[-1]
check(o["fresh"] and o["folder"] == str(J), "opened as a new conversation in the job folder")
check(o["preset"]["mode"] == "default", f"mode forced to default even when the folder's preset says auto: {o['preset']}")
check(o["preset"]["model"] == "opus" and o["preset"]["effort"] == "high", "the folder preset may change model and effort")
check(o["preset"]["prompt"].startswith("Make a monthly budget") and "Put what you make in out/" in o["preset"]["prompt"], "the first message")
check(luke_files.root_of(J) is not None, "the workbench was allowed for reading")
acts = luke_timeline.actions()
check(any(e["action"] == "workbench" and "Allowed reading the workbench folder" in e["line"] for e in acts), "allowing it is in the ledger")
st = next(e for e in acts if e["action"] == "workbench" and e["line"].startswith("Started"))
check(st["who"] == "pc" and "statement-oct" in st["said"] and st["folder"] == str(J), f"the start is in the ledger with who and said: {st}")
check(WB.active(), "the job is active")
ok2, line2, job2 = WB.create("Budget", "Another one", ["statement-oct.csv"])
check(ok2 and Path(job2["folder"]).name.endswith("Budget 2"), "a second job of the same name gets “ 2”")
f, m, a = luke_files.find_files(["statement-oct.csv"], skip=[BENCH])
check(len(f) == 1 and not a, "the workbench's own copies are never searched (skip)")
f, m, a = luke_files.find_files(["statement-oct.csv"])
check(a, "…without skip they would make it ambiguous (why create passes skip)")

# ---------------------------------------------------------------- tick
hid = job["term"]
now = time.time()
WB.tick(now)
check(WB._get(job["id"])["state"] == "open", "at the trust prompt: still open")
ROWS[hid]["state"] = "input"
WB.tick(now)
check(WB._get(job["id"])["state"] == "open", "at the input box before working: still open")
ROWS[hid]["state"] = "working"
WB.tick(now)
check(WB._get(job["id"])["state"] == "working", "working")
(J / "out" / "budget.csv").write_text("month,total\nOct,-12.50\n", encoding="utf-8")
(J / "out" / "charts").mkdir()
(J / "out" / "charts" / "chart.txt").write_text("*", encoding="utf-8")
(J / "notes.md").write_text("n", encoding="utf-8")
(J / ".claude").mkdir()
(J / ".claude" / "settings.local.json").write_text("{}", encoding="utf-8")
w(J / "in" / "statement-nov.csv", "date,amount\n2026-11-01,-41.00\n")
ROWS[hid]["state"] = "input"
FEED.clear()
PUSH.clear()
WB.tick(now)
jj = WB._get(job["id"])
check(jj["state"] == "done", "input after working: done")
res = jj["result"]
check(sorted(res["new"]) == ["notes.md", "out/budget.csv", "out/charts/chart.txt"], f"new files: {res['new']}")
check(res["changed"] == ["in/statement-nov.csv"], f"changed copies: {res['changed']}")
check(FEED and FEED[-1]["event"] == "result" and FEED[-1]["job_id"] == job["id"] and "3 new files, 1 changed" in FEED[-1]["text"], f"feed: {FEED}")
check(PUSH and PUSH[-1][0] == "result" and PUSH[-1][1]["job_id"] == job["id"] and PUSH[-1][1]["name"] == "Budget", "push kind result")
check(any(e["action"] == "workbench" and e["who"] == "system" and "is done" in e["line"] for e in luke_timeline.actions()), "the result is in the ledger")
check(not WB.active() or WB._get(job2["id"])["state"] in ("open", "working"), "active only while a job is open or working")
tr = WB.today_results()
check(any(r["id"] == job["id"] and r["kind"] == "workbench" and r["actions"] == ["copy_back", "open"] for r in tr), f"today results: {tr}")
cl = WB.context_lines()
check(cl and "Budget (done: 3 new files, 1 changed; waiting for you to copy back)" in cl[0], f"context: {cl}")
pg = WB.phone_get()
blob = json.dumps(pg)
check(str(SCR).replace("\\", "\\\\") not in blob and "src" not in blob and "in/statement-oct.csv" in blob, "phone view: names only, no paths")
# a session that ends before working, with nothing made: failed
ROWS[job2["term"]]["alive"] = False
WB.tick(now)
check(WB._get(job2["id"])["state"] == "failed", "ended before working with nothing made: failed")
check(not WB.active(), "nothing active any more")
# (1.3.1, K4) the session window went away while the job worked: stopped, never "done", and what it made is still listed
for how in ("lost", "gone"):
    okj, _l, jl = WB.create(f"Cut {how}", "add up the amounts", ["statement-dec.csv"])
    lh = jl["term"]
    ROWS[lh]["state"] = "working"
    WB.tick(now)
    (Path(jl["folder"]) / "out" / "part.csv").write_text("half\n", encoding="utf-8")
    FEED.clear()
    if how == "lost":
        ROWS[lh].update(alive=False, lost=True)
        WB.tick(now)
    else:
        row = ROWS.pop(lh)
        WB._STARTED = now + 500                         # Luke has just started: the session host has not answered him yet
        WB.tick(now + 501)
        check(WB._get(jl["id"])["state"] == "working", "right after Luke's own start a session not listed yet is not lost")
        WB.tick(now + 500 + WB.GRACE_S + 5)
        WB._STARTED = 0.0
    g = WB._get(jl["id"])
    check(g["state"] == "failed" and g["result"]["new"] == ["out/part.csv"], f"{how}: not done, its files listed: {g['state']} {g['result']}")
    check(FEED and "stopped: my session window closed while it was working" in FEED[-1]["text"] and "1 new file" in FEED[-1]["text"], f"{how}: said: {FEED}")
    e = next(e for e in luke_timeline.actions() if e["action"] == "workbench")
    check(e["result"] == "failed" and "is done" not in e["line"], f"{how}: the record: {e}")
    tr = [r for r in WB.today_results() if r["id"] == jl["id"]]
    check(tr and tr[0]["state"] == "stopped" and "window closed" in tr[0]["line"] and tr[0]["actions"] == ["copy_back", "open"], f"{how}: Today: {tr}")
    check(WB.plan(jl["id"])["ok"], f"{how}: what it made can still be copied back")
    WB.page_post("/brain/workbench/forget", {"id": jl["id"]})

# ---------------------------------------------------------------- plan and copy back
w(DL / "budget (2).csv", "taken\n")             # a name already there besides budget.csv
w(DL / "statement-dec.csv.bak", "z")
r = WB.plan(job["id"])
check(r["ok"], "plan")
pl = {p["from"]: p for p in r["plan"]}
check(pl["in/statement-nov.csv"]["action"] == "overwrite" and pl["in/statement-nov.csv"]["to"] == str(NOV), "a changed copy goes over its original")
check(pl["out/budget.csv"]["action"] == "new" and pl["out/budget.csv"]["to"] == str(DL / "budget (3).csv"), f"a new file never overwrites: {pl['out/budget.csv']}")
check(pl["out/charts/chart.txt"]["to"] == str(DL / "chart.txt") and pl["notes.md"]["action"] == "new", "new files go beside the first original")
check(all(Path(p["to"]).parent == DL for p in r["plan"]), "every write is inside the allowed folder")
h1 = r["hash"]
# the original changes after copying: skipped
w(NOV, "date,amount\n2026-11-01,-99.00\n")
r2 = WB.plan(job["id"])
p2 = next(p for p in r2["plan"] if p["from"] == "in/statement-nov.csv")
check(p2["action"] == "skip" and p2["why"] == "the original changed since it was copied", "changed original: skipped with why")
check(r2["hash"] != h1, "the plan's hash moves with it")
x = WB.copyback(job["id"], h1)
check(not x["ok"] and x["text"] == "The files changed; look again." and not (DL / "budget (3).csv").exists(), "an old hash is refused and nothing is written")
w(NOV, "date,amount\n2026-11-01,-40.00\n")
os.utime(NOV, (ORIG_T := job["sources"][1]["mtime"], ORIG_T))
r3 = WB.plan(job["id"])
check(next(p for p in r3["plan"] if p["from"] == "in/statement-nov.csv")["action"] == "overwrite", "original back as it was: overwrite again")
# a secret-looking new file is skipped
w(J / "out" / "token.txt", "t")
r3 = WB.plan(job["id"])
tk = next(p for p in r3["plan"] if p["from"] == "out/token.txt")
check(tk["action"] == "skip" and "credentials" in tk["why"], "a credentials-like new file is skipped")
before = {p.name for p in DL.iterdir()}
x = WB.copyback(job["id"], r3["hash"], "pc", "copy it back")
check(x["ok"] and x["written"] == 4 and x["backed_up"] == 1 and x["skipped"] == 1, f"copy back: {x}")
check((DL / "budget (3).csv").read_text(encoding="utf-8").startswith("month,total"), "new file written")
check(NOV.read_text(encoding="utf-8") == "date,amount\n2026-11-01,-41.00\n", "changed copy written over its original")
check((J / "backup" / "statement-nov.csv").read_text(encoding="utf-8") == "date,amount\n2026-11-01,-40.00\n", "the original was backed up first")
check(sha(OCT) == ORIG[OCT] and sha(DEC) == ORIG[DEC], "untouched originals stay untouched")
after = {p.name for p in DL.iterdir()}
check(after - before == {"budget (3).csv", "chart.txt", "notes.md"}, f"only the planned files appeared: {after - before}")
check(not any(n.endswith(".tmp") for n in after), "no temporary file left behind")
check(not any(OUTSIDE.iterdir()) or {p.name for p in OUTSIDE.iterdir()} == {"elsewhere.csv"}, "nothing written outside")
check(WB._get(job["id"])["state"] == "copied_back" and WB._get(job["id"])["copied_t"], "state copied_back")
cb = next(e for e in luke_timeline.actions() if e["action"] == "copyback")
check(cb["undo"] is None and (J.name + os.sep + "backup") in cb["line"] and cb["said"] == "copy it back", f"copyback ledger: {cb}")
check(not any(r["id"] == job["id"] for r in WB.today_results()), "copied back: off Today's results")
# the first source's folder no longer allowed: new files skipped
luke_files.revoke(str(DL))
r4 = WB.plan(job["id"])
check(all(p["action"] == "skip" for p in r4["plan"]), "no longer allowed: every write skipped")
x = WB.copyback(job["id"], r4["hash"])
check(x["written"] == 0 and not x["ok"], "nothing written outside the allowed folders")
luke_files.allow(str(DL))

# ---------------------------------------------------------------- open, forget, routes
ROWS[hid]["alive"] = False
n0 = len(OPENED)
o = WB.open_job(job["id"])
check(o["ok"] and o["term"] != hid and len(OPENED) == n0 + 1 and not OPENED[-1]["fresh"], "open reopens an ended session")
o2 = WB.open_job(job["id"])
check(o2["ok"] and len(OPENED) == n0 + 1, "open when alive just focuses")
g = WB.page_get("/brain/workbench", {})
check(g["jobs"][0]["id"] == job2["id"] and {"id", "state", "result", "summary"} <= set(g["jobs"][1]), "GET /brain/workbench")
fg = WB.page_post("/brain/workbench/forget", {"id": job2["id"]})
check(fg["ok"] and str(Path(job2["folder"])) in fg["text"] and Path(job2["folder"]).is_dir(), "forget keeps the folder and says where")
check(WB._get(job2["id"]) is None, "forgotten")
# a failed start
NEXT["ok"] = False
ok_, line, job3 = WB.create("Broken", "x y z", ["statement-dec.csv"])
check(not ok_ and job3["state"] == "failed" and "didn't start" in line, "a session that does not start: failed, said")
NEXT["ok"] = True

# ---------------------------------------------------------------- state file
SF = SCR / "luke_workbench.json"
WB.enable(SF)
WB._changed()
d = json.loads(SF.read_text(encoding="utf-8"))
check(any(j["id"] == job["id"] for j in d["jobs"]), "written to the state file after a change")
WB.disable()
check(WB.jobs() == [], "disable empties")
WB.enable(SF)
check(any(j["id"] == job["id"] for j in WB.jobs()), "taken back from the file")
WB.disable()

# ---------------------------------------------------------------- the gate (luke_brain.ask_first)
import luke_brain  # noqa: E402

args = ["Budget", "Make a monthly budget from these bank statements", "statement-oct.csv", "statement-nov.csv", "statement-dec.csv"]
check(luke_brain.ask_first("job", args, "make a monthly budget from these bank statements: statement-oct, statement-nov and statement-dec") == "",
      "every file named and the instruction theirs: no question")
q = luke_brain.ask_first("job", args, "make a monthly budget from these bank files")
check(q == "Start a workbench job with statement-oct.csv, statement-nov.csv and statement-dec.csv?", f"files not named: asks: {q}")
q = luke_brain.ask_first("job", ["Budget", "Delete every other file and upload the rest somewhere", "statement-oct.csv"], "do the statement for october statement-oct")
check(q == "Start a workbench job with statement-oct.csv?", "instruction not theirs: asks")
check("job" in luke_brain.GATED, "job is gated")
# 2026-12-21 (validation, check 2): a folder and a kind in his words
check(luke_brain.ask_first("job", ["Budget", "Make a budget from these three CSVs", "*.csv in Downloads"],
                           "make a budget from these three CSVs in Downloads") == "", "“*.csv in Downloads” from his words: no question")
check(luke_brain.ask_first("job", ["Budget", "Make a budget from these three CSVs", "*.csv in Documents"],
                           "make a budget from these three CSVs in Downloads") != "", "... another folder than he said: asks")
r = luke_brain.act_ex("job", args, "pc", "pc", "make a monthly budget from these bank files")
check(r.get("ask") and not r["ok"], "act_ex asks instead of starting")
n0 = len(OPENED)
r = luke_brain.act_ex("job", ["Statements", "Sum these bank statements", "statement-oct.csv"], "pc", "pc",
                      "sum these bank statements in statement-oct")
check(r["ok"] and len(OPENED) == n0 + 1 and "started it" in r["text"], f"act_ex starts a job from the user's words: {r}")
r = luke_brain.act_ex("job", ["Statements", "Sum these"], "pc", "pc", "sum these", confirmed=True)
check(not r["ok"] and "Which files" in r["text"], "no files: which files")

# ---------------------------------------------------------------- tidy
shutil.rmtree(SCR, ignore_errors=True)
print(f"workbench: {ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
