"""Wrap up the day and guard your unsaved work (1.3.1 items 22 and 24): luke_care, luke_wrapup, the top three in
luke_tasks and luke_today. Offline: real git on scratch repositories built per run under scratch\\ (a bare "origin"
beside them, commits back-dated), the allowed-folders store pointed at a scratch file, stand-ins for the phone's feed,
push, the watcher and notifications. Nothing outside scratch\\ is written; the user's projects are never read.
    python t_wrapup.py
"""
import datetime as dt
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


SCR = HERE / "scratch" / "run"


def rm(path):
    def again(fn, p, _exc):                  # git's object files are read-only on Windows
        os.chmod(p, 0o700)
        fn(p)
    if path.exists():
        shutil.rmtree(path, onerror=again)


rm(SCR)
ALLOWED = SCR / "allowed"
DENIED = SCR / "denied"
ALLOWED.mkdir(parents=True)
DENIED.mkdir(parents=True)

# ---------------------------------------------------------------- stand-ins (before the modules)
FEED, PUSH, NOTES = [], [], []
P = types.ModuleType("luke_phone")
P.add_feed = lambda it, phone=False: (FEED.append(it), dict(it, seq=len(FEED)))[1]
P.log = lambda m: None
P._board_raw = lambda max_age=2.0: []
sys.modules["luke_phone"] = P
PP = types.ModuleType("luke_phone_push")
PP._queue_push = lambda kind, it: PUSH.append((kind, it))
sys.modules["luke_phone_push"] = PP
TR = types.ModuleType("luke_triggers")
TR.start = lambda: None
TR.runs = lambda since=0: []
sys.modules["luke_triggers"] = TR
TM = types.ModuleType("luke_term")
TM.notify = lambda key, title, body: NOTES.append((key, title, body))
sys.modules["luke_term"] = TM

import luke_care as C  # noqa: E402
import luke_files  # noqa: E402
import luke_prefs  # noqa: E402
import luke_tasks as TK  # noqa: E402
import luke_today as TD  # noqa: E402
import luke_wrapup as W  # noqa: E402

luke_files.ACCESS_FILE = SCR / "access.json"
luke_files.ACCESS_FILE.write_text(json.dumps({"folders": [{"path": str(ALLOWED)}]}), encoding="utf-8")
DAY = 86400
NOW = time.time()


def git(cwd, *args, when=None):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    if when is not None:
        stamp = f"@{int(when)} +0000"
        env.update(GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp)
    r = subprocess.run(["git", "-c", "user.name=Robin", "-c", "user.email=robin@example.invalid", "-c", "commit.gpgsign=false",
                        "-c", "init.defaultBranch=main", *args], cwd=str(cwd), capture_output=True, text=True, env=env)
    if r.returncode:
        raise RuntimeError(f"git {args}: {r.stderr}")
    return r.stdout.strip()


def repo(path, origin=True, commits=(), pushed=1):
    """A repository with `pushed` commits on its origin and then `commits` (ages in days) not pushed."""
    path.mkdir(parents=True, exist_ok=True)
    git(path, "init", "-q")
    for i in range(pushed):
        (path / f"base{i}.txt").write_text(f"base {i}\n", encoding="utf-8")
        git(path, "add", "-A")
        git(path, "commit", "-q", "-m", f"base {i}", when=NOW - 30 * DAY + i)
    if origin:
        bare = path.parent / (path.name + ".git")
        git(path.parent, "init", "-q", "--bare", str(bare))
        git(path, "remote", "add", "origin", str(bare))
        git(path, "push", "-q", "-u", "origin", "HEAD:main")
    for i, age in enumerate(commits):
        (path / f"work{i}.txt").write_text(f"work {i}\n", encoding="utf-8")
        git(path, "add", "-A")
        git(path, "commit", "-q", "-m", f"work {i}", when=NOW - age * DAY)
    return path


# Kestrel Forge: 3 commits not pushed, the oldest 5 days old, nothing uncommitted
KF = repo(ALLOWED / "Kestrel Forge", commits=(5, 3, 0.1))
# Yarrow Panel: everything pushed, one file changed 3 days ago, one new file
YP = repo(ALLOWED / "Yarrow Panel")
(YP / "base0.txt").write_text("changed\n", encoding="utf-8")
os.utime(YP / "base0.txt", (NOW - 3 * DAY, NOW - 3 * DAY))
(YP / "notes.txt").write_text("new\n", encoding="utf-8")
os.utime(YP / "notes.txt", (NOW - 3 * DAY + 3600, NOW - 3 * DAY + 3600))
(YP / "secret.key").write_text("s3cret\n", encoding="utf-8")            # a secret file is never stat'ed or counted
# Wren Mill: no upstream at all (local only), two commits
WM = repo(ALLOWED / "Wren Mill", origin=False, pushed=2)
# Heron Yard: one commit an hour old not pushed (nothing to say yet)
HY = repo(ALLOWED / "Heron Yard", commits=(0.04,))
# Tern Quay: outside the allowed folders
TQ = repo(DENIED / "Tern Quay", commits=(9,))
# Orrin: its upstream names a commit this copy doesn't have; Saltmarsh: its upstream branch is gone (pruned). Neither can
# be compared (1.3.1 round 2: unknown, never "all pushed")
OR = repo(ALLOWED / "Orrin", commits=(9,))
(OR / ".git" / "refs" / "remotes" / "origin" / "main").write_text("1" * 40 + "\n", encoding="utf-8")
SM = repo(ALLOWED / "Saltmarsh", commits=(9,))
# 1.3.1 round 3: a branch a session made (a remote, no upstream) with commits of its own, one without any, and a
# repository git can't read
NB = repo(ALLOWED / "Fern Dock")
git(NB, "checkout", "-q", "-b", "feature", "--no-track")
NB0 = repo(ALLOWED / "Larch Pier", commits=())
git(NB0, "checkout", "-q", "-b", "feature", "--no-track")
(NB / "new.txt").write_text("x", encoding="utf-8")
git(NB, "add", "new.txt")
git(NB, "commit", "-q", "-m", "on the new branch")
BC = repo(ALLOWED / "Birch Lock", commits=(9,))
(BC / ".git" / "config").write_text("[core\n", encoding="utf-8")
git(SM, "update-ref", "-d", "refs/remotes/origin/main")
# a plain folder, no git
PLAIN = ALLOWED / "Plain"
PLAIN.mkdir()
# a repository whose own config names programs for git to run: none of them may run
MARK = SCR / "ran.txt"
script = SCR / "evil.cmd" if os.name == "nt" else SCR / "evil.sh"
script.write_text((f"@echo ran > \"{MARK}\"\r\n" if os.name == "nt" else f"#!/bin/sh\necho ran > '{MARK}'\n"), encoding="utf-8")
if os.name != "nt":
    script.chmod(0o755)
git(KF, "config", "core.fsmonitor", str(script))
git(KF, "config", "core.pager", str(script))
hooks = KF / ".git" / "hooks"
for h in ("post-index-change", "reference-transaction", "post-checkout"):
    (hooks / h).write_text(f"#!/bin/sh\necho ran > '{MARK}'\n", encoding="utf-8")
git(YP, "config", "filter.evil.clean", str(script))
(YP / ".gitattributes").write_text("*.txt filter=evil\n", encoding="utf-8")
os.utime(YP / ".gitattributes", (NOW - 3 * DAY + 7200, NOW - 3 * DAY + 7200))


def row(name, folder, **kw):
    return dict({"name": name, "id": name[:2].lower(), "folder": str(folder), "state": "done", "running": False}, **kw)


ROWS = [row("Kestrel Forge", KF), row("Yarrow Panel", YP), row("Wren Mill", WM), row("Heron Yard", HY), row("Tern Quay", TQ),
        row("Plain", PLAIN), row("Kestrel Forge docs", KF / ".git" / ".." )]

# ---------------------------------------------------------------- 1. reading one repository
dl = time.time() + 30
k = C.read_repo(str(KF), dl)
check(k and k["upstream"] and k["ahead"] == 3, f"Kestrel Forge: 3 ahead of its upstream ({k and k['ahead']})")
check(k and abs((NOW - k["ahead_oldest_t"]) / DAY - 5) < 0.01, "the oldest unpushed commit is 5 days old")
check(k and k["changed"] == 0 and k["changed_oldest_t"] is None, "Kestrel Forge has nothing uncommitted")
check(k and abs(NOW - 0.1 * DAY - k["last_commit_t"]) < 5, "the last commit's time is read")
y = C.read_repo(str(YP), dl)
check(y and y["upstream"] and y["ahead"] == 0, "Yarrow Panel: everything pushed")
check(y and y["changed"] == 3, f"Yarrow Panel: 3 changed paths (the changed file, the new one, .gitattributes; not secret.key): {y and y['changed']}")
check(y and abs((NOW - y["changed_oldest_t"]) / DAY - 3) < 0.01, "the oldest uncommitted change is 3 days old")
w = C.read_repo(str(WM), dl)
check(w and not w["upstream"] and w["ahead"] == 0, "Wren Mill: no upstream, so nothing counts as unpushed")
check(w and k and w.get("compared") is True and k.get("compared") is True, "both of those are known")
for what, f in (("a commit that isn't here", OR), ("a branch that is gone", SM)):
    u = C.read_repo(str(f), dl)
    check(u and u.get("compared") is False and u["ahead"] == 0, f"an upstream that is {what}: not known, not 'nothing unpushed' ({u})")
import luke_projects as LP  # noqa: E402
rc0 = LP._git_rc
LP._git_rc = lambda folder, args, *a, **kw: (None, "") if args[0] == "rev-list" else rc0(folder, args, *a, **kw)
u = C.read_repo(str(KF), dl)
LP._git_rc = rc0
check(u and u.get("compared") is False, f"git that doesn't finish counting: not known either ({u})")
check(C.read_repo(str(TQ), dl) is None, "a repository outside the allowed folders is not read")
check(C.read_repo(str(PLAIN), dl) is None, "a folder that is not a repository gives nothing")
check(C.read_repo(str(SCR / "nowhere"), dl) is None, "a missing folder gives nothing")
check(not MARK.exists(), "no program a repository's config or hooks name was run (fsmonitor, pager, hooks, a clean filter)")

# ---------------------------------------------------------------- 2. the check and its thresholds
r = C.check(rows=ROWS)
names = [x["name"] for x in r["repos"]]
check(names == ["Kestrel Forge", "Yarrow Panel", "Wren Mill", "Heron Yard"], f"the allowed repositories, once each, in board order: {names}")
texts = r["lines"]
check("Kestrel Forge has 3 unpushed commits, the oldest 5 days old." in texts, f"the unpushed line: {texts}")
wd = dt.date.fromtimestamp(NOW - 3 * DAY).strftime("%A")
check(f"Yarrow Panel has had uncommitted changes since {wd}." in texts, f"the uncommitted line names the day ({wd})")
check(not any("Heron Yard" in t or "Wren Mill" in t or "Tern Quay" in t for t in texts), "an hour-old commit, no upstream, and a denied folder say nothing")
check(all(isinstance(d["used_pct"], int) and d["free_gb"] >= 0 for d in r["disks"]) and r["disks"], "the disk of the projects is read")
check(not MARK.exists(), "still nothing run after the whole check")
s = json.dumps(C.today_part.__doc__ or "")
tp = {"items": [{k2: i[k2] for k2 in ("kind", "name", "id", "text")} for i in r["items"]], "lines": r["lines"]}
check(str(ALLOWED) not in json.dumps(tp) and "folder" not in json.dumps(tp), "what Today and the phone get holds no path")

repos = [{"name": "A", "ahead": 1, "ahead_oldest_t": NOW - 2 * DAY - 60},
         {"name": "B", "ahead": 1, "ahead_oldest_t": NOW - 2 * DAY + 600},
         {"name": "C", "ahead": 25, "ahead_oldest_t": NOW - 13 * 3600},
         {"name": "D", "ahead": 19, "ahead_oldest_t": NOW - 13 * 3600},
         {"name": "E", "changed": 2, "changed_oldest_t": NOW - DAY - 60},
         {"name": "F", "changed": 2, "changed_oldest_t": NOW - DAY + 600},
         {"name": "G", "ahead": 3, "ahead_oldest_t": None}]
it = C.items_of(repos, [], NOW)
got = sorted(i["name"] for i in it)
check(got == ["A", "C", "E"], f"thresholds: 2 days unpushed, 20 commits half a day old, a day uncommitted ({got})")
check(next(i for i in it if i["name"] == "A")["text"] == "A has 1 unpushed commit, 2 days old.", "one commit: singular wording")
check([i["kind"] for i in it] == ["unpushed", "unpushed", "uncommitted"], "unpushed first, then uncommitted")
dk = C.items_of([], [{"label": "C:", "used_pct": 92, "free_gb": 38.2}, {"label": "D:", "used_pct": 89, "free_gb": 50},
                     {"label": "E:", "used_pct": 50, "free_gb": 3.4}, {"label": "F:", "used_pct": 99, "free_gb": 0.4}], NOW)
check([i["text"] for i in dk] == ["Your disk C: is 92% full, 38 GB free.", "Your disk E: is 50% full, 3 GB free.",
                                  "Your disk F: is 99% full, under 1 GB free."], f"disk lines: {[i['text'] for i in dk]}")
check(C.read_disk(str(SCR))["label"] and C._disk_label("C:\\x\\y") in ("C:", "C:\\"), "a disk's label")
check(C.age_words(5 * DAY + 10) == "5 days" and C.age_words(DAY) == "1 day" and C.age_words(15 * DAY) == "2 weeks"
      and C.age_words(13 * 3600) == "13 hours", "age words")
check(C.since_words(NOW - DAY, NOW) == "since yesterday", "since yesterday")
far = NOW - 20 * DAY
check(C.since_words(far, NOW) == f"since {dt.date.fromtimestamp(far).day} {dt.date.fromtimestamp(far).strftime('%B')}", "since a date")

# the cache: a second check within ten minutes does not read again
C.ROWS = lambda: ROWS
calls = []
orig = C.read_repo
C.read_repo = lambda f, d: (calls.append(f), orig(f, d))[1]
C.check()
n1 = len(calls)
C.check()
check(n1 > 0 and len(calls) == n1, "a check within CACHE_S is the cached one")
C.check(fresh=True)
check(len(calls) > n1, "fresh=True reads again")
C.read_repo = orig

# ---------------------------------------------------------------- 3. the card, at most once a day, kept over a restart
STATE = SCR / "care.json"
C.enable(STATE)
res = {"items": [{"kind": "disk", "name": "C:", "id": "", "text": "Your disk C: is 92% full, 38 GB free."}], "lines": []}
c1 = C.claim(NOW, res)
check(c1["card"] and c1["card"]["title"] == "One thing to look after" and c1["card"]["lines"] == ["Your disk C: is 92% full, 38 GB free."],
      f"the first claim of the day gets the card: {c1}")
check(C.claim(NOW + 60, res)["card"] is None, "a second claim the same day gets nothing")
C._STORE.flush()
check(json.loads(STATE.read_text(encoding="utf-8"))["shown_day"] == C._day(NOW), "the day is saved")
C.disable()
C.enable(STATE)
check(C.claim(NOW + 120, res)["card"] is None, "after a restart, still nothing the same day")
tomorrow = NOW + DAY
check(C.claim(tomorrow, {"items": [], "lines": []})["card"] is None, "nothing to say: no card")
check(C._D["shown_day"] == C._day(NOW), "... and an empty day is not used up")
two = {"items": res["items"] * 2, "lines": []}
check(C.claim(tomorrow, two)["card"]["title"] == "2 things to look after", "the next day the card comes again")
C.disable()

# ---------------------------------------------------------------- 4. his top three: split
S = W.split_top
check(S("fix the build, call Sam and book the flights") == ["fix the build", "call Sam", "book the flights"], "commas and a last 'and'")
check(S("One, finish the report. Two, email Kestrel. Three, back up the NAS.") == ["finish the report", "email Kestrel", "back up the NAS"],
      f"one, two, three: {S('One, finish the report. Two, email Kestrel. Three, back up the NAS.')}")
check(S("first the tax return then the garden and finally call mum") == ["the tax return", "the garden and", "call mum"] or
      S("first the tax return then the garden and finally call mum") == ["the tax return", "the garden", "call mum"],
      f"first … then … finally: {S('first the tax return then the garden and finally call mum')}")
check(S("My top three are: the invoice; the boiler; the dentist") == ["the invoice", "the boiler", "the dentist"], "a lead-in and semicolons")
check(S("the invoice\nthe boiler\nthe dentist") == ["the invoice", "the boiler", "the dentist"], "one per line")
check(S("ship Heron Yard's release") == ["ship Heron Yard's release"], "one item")
for none in ("nothing", "No thanks.", "skip it", "not now", "nah", "Nothing for tomorrow."):
    check(S(none) == [], f"“{none}” keeps nothing")
check(len(S("a1, b2, c3, d4, e5")) == 4, "more than three: four candidates handed back (three are kept)")
check(S("Okay, um, I'll finish the deck, then the slides, and then sleep early")[0] == "finish the deck", "fillers and “I'll” trimmed")

# review: words that are not his top three are never kept as tasks (the question lapses; the page reads them as usual)
NA = W.not_an_answer
BOARD = ["Kestrel Forge", "Wren Mill", "Heron Yard"]
for said, why in (("tell Kestrel Forge to push its commits", "tell"), ("hold on", "cancel"), ("wait", "cancel"),
                  ("scrap that", "cancel"), ("no thanks, push Wren Mill first", "cancel"), ("No, wait.", "cancel"),
                  ("what is still running", "question"), ("Luke, how many are waiting", "question"),
                  ("push Kestrel Forge", "instruction"), ("have Heron Yard merge the branch", "instruction"),
                  ("answer Heron Yard yes", "tell")):
    check(NA(said, BOARD) == why, f"“{said}” is not an answer ({why}): {NA(said, BOARD)!r}")
for said in ("fix the build, call Sam and book the flights", "nothing", "No thanks.", "never mind", "the boiler",
             "finish the Kestrel Forge layout", "push Kestrel Forge, call Sam, book the flights", "ask the landlord about the boiler",
             "stopping by the bank", "One, the report. Two, the boiler. Three, the dentist."):
    check(NA(said, BOARD) == "", f"“{said}” is an answer")
TK.disable()
_rows0 = W._rows
W._rows = lambda: [{"name": n} for n in BOARD]
for said in ("tell Kestrel Forge to push its commits", "hold on", "no thanks, push Wren Mill first", "push Wren Mill"):
    rk = W.keep_top(said, NOW)
    check(rk["ok"] is False and rk["not_answer"] and not rk["tasks"] and not TK.list_open(), f"keep_top(“{said}”) keeps nothing: {rk}")
W._rows = _rows0
TK.disable()

# ---------------------------------------------------------------- 5. kept as tasks due tomorrow morning
TK.disable()
evening = dt.datetime.fromtimestamp(NOW).replace(hour=22, minute=10, second=0, microsecond=0).timestamp()
due, day = W.due_for(evening)
exp = (dt.datetime.fromtimestamp(evening) + dt.timedelta(days=1)).replace(hour=9, minute=0).timestamp()
check(due == exp and day == dt.date.fromtimestamp(exp).isoformat(), "no morning brief set: tomorrow at 09:00")
night = dt.datetime.fromtimestamp(NOW).replace(hour=1, minute=30, second=0, microsecond=0).timestamp()
check(W.due_for(night)[0] == dt.datetime.fromtimestamp(night).replace(hour=9, minute=0).timestamp(), "after midnight, before 05:00: this morning")
saved = luke_prefs.load().get("brief_morning")
luke_prefs.set("brief_morning", "07:30")
check(W.due_for(evening)[0] == exp - 90 * 60 + 15 * 60, "with a morning brief at 07:30: 07:45, after the brief")
luke_prefs.set("brief_morning", saved or "")

TK._now = lambda: evening
r = W.keep_top("fix the build, call Sam and book the flights", evening)
check(r["ok"] and len(r["tasks"]) == 3 and len(r["changes"]) == 3, "three tasks kept, each with a change id for Undo")
check(r["text"] == "Kept three for tomorrow at 09:00: fix the build, call Sam and book the flights. Your morning brief opens with them.",
      f"his line: {r['text']}")
ts = TK.list_open()
check(all(t["top"] == day and t["due"] == exp and t["origin"] == "pc" for t in ts), "each is due tomorrow 09:00 and marked as that day's top")
r4 = W.keep_top("water the plants, renew the permit, sort the loft, paint the fence", evening)
check(len(r4["tasks"]) == 3 and r4["text"].endswith("I kept the first three."), "four named: three kept, and he says so")
rn = W.keep_top("nothing", evening)
check(rn["ok"] and rn.get("skipped") and not rn["tasks"] and rn["text"] == "Fine, nothing set for tomorrow.", "“nothing”: nothing kept")
u = TK.undo(r["changes"][0]["id"], "pc")
check(u[0] and len(TK.list_open()) == 5, "Undo on one of them takes that one back")

# ---------------------------------------------------------------- 6. the brief opens with them; said once, together, when due
TK.disable()
TK._now = lambda: evening
W.keep_top("fix the build, call Sam and book the flights", evening)
TK.add("put the bins out", "", "pc", "", due_at=exp, top="")
morning = exp - 3600
doc = {"t": morning, "tasks": TD._tasks(morning), "projects": {"needs_you": [{"name": "Heron Yard", "questions": ["Merge it?"]}]}}
check([t["text"] for t in doc["tasks"]["top"]] == ["fix the build", "call Sam", "book the flights"], "Today's tasks carry the day's top three")
fs = TD.facts_of(doc, morning)
check(fs and fs[0]["text"] == "Your top three for today: fix the build, call Sam and book the flights." and fs[0]["must"],
      f"the brief's first fact is the top three: {fs[0]['text'] if fs else None}")
check(not any(f["text"].startswith("At ") and "fix the build" in f["text"] for f in fs), "they are not said again as timed items")
check(any(f["text"].startswith("At 09:00: put the bins out") for f in fs), "an ordinary task due then still is")
check(TD.facts_of({"t": morning, "tasks": TD._tasks(morning - DAY)}, morning)[:1] != fs[:1], "the day before, they are not the top three yet")
TK._now = lambda: exp + 5
TD._D["last_brief_t"] = 0.0
fired = TK.tick(exp + 5)
lines = [f["line"] for f in fired]
check("Your top three for today: fix the build, call Sam and book the flights." in lines and "Reminder: put the bins out." in lines
      and len(fired) == 2, f"one line for the three, one for the other reminder: {lines}")
top = next(f for f in fired if f["line"].startswith("Your top"))
check(top["speak"] in (True, False) and top["id"] == "", "the grouped item names no single task")
check(sum(1 for f in FEED if f.get("event") == "reminder") >= 2, "both reach the phone's feed")
TK.disable()
TK._now = lambda: evening
W.keep_top("one thing only", evening)
TD._D["last_brief_t"] = exp - 600
fired = TK.tick(exp + 5)
check(len(fired) == 1 and fired[0]["line"] == "Your top one for today: one thing only." and fired[0]["speak"] is False
      and fired[0]["why_quiet"] == "they were in your brief", f"after this morning's brief they are shown, not said again: {fired}")
TD._D["last_brief_t"] = 0.0
check(TK.top_line(["a", "b"]) == "Your top two for today: a and b.", "two kept: 'top two'")

# ---------------------------------------------------------------- 7. the wrap-up's facts and their wording
TK.disable()
TK._now = lambda: evening - 3 * 3600
TK.add("call the garage", "", "pc", "", due_at=evening - 7200)
TK._now = lambda: evening
care = {"repos": [{"name": "Kestrel Forge", "ahead": 3}, {"name": "Heron Yard", "ahead": 1}, {"name": "Wren Mill", "ahead": 0}],
        "items": [{"kind": "unpushed", "name": "Kestrel Forge", "text": "Kestrel Forge has 3 unpushed commits, the oldest 5 days old."},
                  {"kind": "uncommitted", "name": "Yarrow Panel", "text": "Yarrow Panel has had uncommitted changes since Tuesday."},
                  {"kind": "disk", "name": "C:", "text": "Your disk C: is 92% full, 38 GB free."}]}
rows = [{"name": "Heron Yard", "state": "needs_you", "questions": ["Should I merge the branch?"], "running": False},
        {"name": "Tern Quay", "state": "needs_you", "wait": "permission", "wait_sure": True, "running": True},
        {"name": "Saltmarsh", "state": "needs_you", "wait": "permission", "wait_sure": False, "running": True},
        {"name": "Kestrel Forge", "state": "running", "running": True},
        {"name": "Wren Mill", "state": "done", "running": False}]
g = W.gather(evening, rows, care)
ft = [f["text"] for f in g["facts"]]
check(ft[:2] == ["Kestrel Forge has 3 unpushed commits.", "Heron Yard has 1 unpushed commit."], f"every unpushed commit first, no threshold: {ft[:2]}")
check("Heron Yard is waiting on you: Should I merge the branch?" in ft, f"a question waiting on him: {ft}")
check("Tern Quay is waiting on you to allow something." in ft, "a permission waiting on him")
check(not any("Saltmarsh" in x for x in ft), f"a permission wait Claude Code has not confirmed (no wait_sure) is never said: {ft}")
check(TD.waiting_on_you({"wait": "permission", "wait_sure": True}) and not TD.waiting_on_you({"state": "needs_you", "wait": "permission"})
      and TD.waiting_on_you({"state": "needs_you", "wait": ""}), "luke_today.waiting_on_you: the same rule for Today and the brief")
_br = P._board_raw
P._board_raw = lambda max_age=2.0: rows
pj = TD._projects(evening)
check([x["name"] for x in pj["needs_you"]] == ["Heron Yard", "Tern Quay"], f"Today's needs-you leaves out the unconfirmed wait: {pj['needs_you']}")
P._board_raw = _br
check("Still working: Kestrel Forge." in ft, "sessions still at work (not the waiting ones, not the finished ones)")
check("Yarrow Panel has had uncommitted changes since Tuesday." in ft and "Your disk C: is 92% full, 38 GB free." in ft,
      "the other care checks")
check(not any("Kestrel Forge has 3 unpushed commits, the oldest" in t for t in ft), "the unpushed care line is not said twice")
check(any(t.startswith("1 thing on your list is overdue, starting with call the garage") for t in ft), "the overdue part of the list")
check(g["question"] == "What are your top three for tomorrow?" and g["plain"] == " ".join(ft), "the plain wrap-up and its question")
check(all(f["must"] for f in g["facts"] if "unpushed" in f["text"] or "waiting on you" in f["text"]), "unpushed and waiting must be said")
empty = W.gather(evening, [], {"repos": [], "items": []})
TK.disable()
empty = W.gather(evening, [], {"repos": [], "items": []})
check(empty["facts"] == [] and empty["plain"] == W.ALL_CLEAR and not empty["use_model"], "a clear evening: one plain sentence, no model")
# 1.3.1 round 2: "Everything is pushed" only when every repository could be compared
CLEAR = "Nothing is still running and nothing is waiting on you."
cu = C.check(rows=[row("Orrin", OR)])
gu = W.gather(evening, [], cu)
check(not any("Orrin" in t for t in cu["lines"]) and gu["parts"]["unpushed"] == [], f"an upstream that can't be compared: nothing is said about it ({cu['lines']})")
gu = W.gather(evening, [], dict(cu, items=[]))
check(gu["plain"] == CLEAR, f"…and the wrap-up does not say everything is pushed ({gu['plain']})")
gk = W.gather(evening, [], dict(C.check(rows=[row("Wren Mill", WM)]), items=[]))
check(gk["plain"] == W.ALL_CLEAR, f"with every repository compared it does ({gk['plain']})")
for name, folder, plain in (("Fern Dock", NB, CLEAR), ("Tern Quay", TQ, CLEAR), ("Birch Lock", BC, CLEAR), ("Larch Pier", NB0, W.ALL_CLEAR)):
    g3 = W.gather(evening, [], dict(C.check(rows=[row(name, folder)]), items=[]))
    check(g3["plain"] == plain, f"{name}: 'everything is pushed' is said only when that is known ({g3['plain']})")
rr = C.read_repo
C.read_repo = lambda folder, deadline: (_ for _ in ()).throw(OSError("gone"))
gx = W.gather(evening, [], dict(C.check(rows=[row("Wren Mill", WM)]), items=[]))
C.read_repo = rr
check(gx["plain"] == CLEAR, f"a project that could not be read: not 'everything' either ({gx['plain']})")
good = ("Kestrel Forge has three unpushed commits and Heron Yard one. Heron Yard is waiting on you about merging, and Tern Quay "
        "wants something allowed. Kestrel Forge is still working. Yarrow Panel has uncommitted changes, and your disk C: is 92% full.")
c = TD.checked(good, g)
check(c["ok"], f"a faithful wording passes the server's check ({c['why']})")
check(not TD.checked(good.replace("three", "seven"), g)["ok"], "an invented number fails it")
check(not TD.checked(good.replace("Tern Quay", "another project"), g)["ok"], "leaving out what waits on him fails it")
check(not TD.checked(good + " [[do: sleep]]", g)["ok"], "an action line fails it")

# ---------------------------------------------------------------- 8. routes
P._board_raw = lambda max_age=2.0: rows
C.ROWS = lambda: []
C._CACHE.update(t=0.0, res=None)
gw = W.page_get("/brain/wrapup", {})
check(gw.get("id") and gw.get("question") and isinstance(gw.get("facts"), list), "GET /brain/wrapup: the facts, the plain words, an id")
ck = W.page_post("/brain/wrapup/check", {"id": gw["id"], "reply": "Nothing of the sort, 99 things."})
check(ck["ok"] is False and ck["text"] == gw["plain"], "a reply that fails the check is replaced by the plain wrap-up")
check(W.page_post("/brain/wrapup/check", {"id": "nope", "reply": "x"})["ok"] is False, "an unknown id is refused")
gc = W.page_get("/brain/care", {})
check(set(gc) == {"t", "items", "lines"} and "folder" not in json.dumps(gc), "GET /brain/care: items and lines, no path")
TK._now = time.time             # the route reads the real clock: the list must too (they disagreed after midnight)
tp = W.page_post("/brain/wrapup/top", {"said": "the boiler"})
check(tp["ok"] and len(tp["tasks"]) == 1, "POST /brain/wrapup/top keeps his answer")
src = (IFACE / "luke_brain.py").read_text(encoding="utf-8")
check('"/brain/wrapup", "/brain/care"' in src and '"/brain/wrapup/check", "/brain/wrapup/top", "/brain/care/claim"' in src,
      "luke_brain routes them (behind luke_term.check, like every /brain route)")
check('"wrapup"' in (IFACE / "luke_phone_chat.py").read_text(encoding="utf-8"), "from the phone the verb is 'done at the PC'")
check("[[do: wrapup]]" in (IFACE / "system_prompt.md").read_text(encoding="utf-8"), "the system prompt names the verb")

C.disable()
C.ROWS = None
check(C.today_part() == {"items": [], "lines": []}, "outside the server (not enabled, no test rows) Today's care part reads nothing")
TK.disable()
rm(SCR)
print(f"\n{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
