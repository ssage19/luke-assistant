"""Checks for the review fixes made to interface\\luke_projects.py and luke_server.py on 2026-12-13.

    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe D:\\LUKE\\eval\\feature_build\\t_reviewfix.py

No Claude call is made (a stand-in answers), no server is started, the user's access list and board cache are not
touched. The hostile repository is built in a temp folder; the only "program" its config names is a script that
writes a marker file, and the controls that let it run use the OLD git command line on that temp folder only.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
IFACE = HERE.parent.parent / "interface"
sys.path.insert(0, str(IFACE))

import luke_files                      # noqa: E402
import luke_server as L                # noqa: E402
import luke_projects as P              # noqa: E402

RESULTS = []


def check(name, ok, evidence=""):
    RESULTS.append((name, bool(ok)))
    print(("PASS  " if ok else "FAIL  ") + name + ("  -- " + str(evidence)[:300] if evidence != "" else ""))
    return bool(ok)


TMP = HERE / ("tmp_reviewfix_%d" % os.getpid())
TMP.mkdir()
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def run(args, cwd, env=None, inp=None):
    if inp is not None:                          # bytes in: text mode would turn \n into \r\n and spoil a git object
        r = subprocess.run(args, cwd=str(cwd), capture_output=True, input=inp.encode("utf-8"), env=env, creationflags=NOWIN, timeout=30)
        r.stdout, r.stderr = r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
        return r
    return subprocess.run(args, cwd=str(cwd), capture_output=True, text=True, env=env, creationflags=NOWIN, timeout=30)


def touch_later(path, text):
    """Rewrite a tracked file with the SAME size and a different time: git must then compare contents, which is
    when it runs a content filter. (A different size is reported as modified without looking inside.)"""
    Path(path).write_text(text, encoding="utf-8", newline="\n")
    t = time.time() + 5 + touch_later.n
    touch_later.n += 5
    os.utime(path, (t, t))


touch_later.n = 0


# ------------------------------------------------------------------ false needs-you alerts
print("\n== asks_user ==")
NOT_ASKING = [
    "All done. Why did it fail before? Because the cache was stale. Everything passes now.",
    "Done. Let me know if you want anything else changed.",
    "Done. Note the server needs your API key in the environment before it will start.",
    "You gave the go-ahead earlier, so I merged it.",
    "I added the prompt text 'Are you sure?' to the dialog. Done.",
    "I added the prompt \"Delete this file?\" to the dialog. Done.",
    "Finished. Let me know if you'd like any other tweaks.",
]
ASKING = [
    "I found two ways to do this. Should I use the cache or the database?",
    "Which do you want?\n1. Keep the old name\n2. Rename it\n3. Remove it",
    "Want it in blue or red?\n\n- blue matches the theme\n- red stands out more",
    "The tests pass. Let me know if you want me to go ahead with the merge.",
    "Shall I remove them? They are unused. Nothing references them.",
    "I need your go-ahead before I delete the branch.",
    "This needs you to restart the server first.",
    "Waiting for your approval to push.",
    "Should I rename it to \"foo\"?",
]
for t in NOT_ASKING:
    check("not a question: " + t[:60], P.asks_user(t) is False)
for t in ASKING:
    check("still a question: " + t[:60].replace("\n", " / "), P.asks_user(t) is True)

# ------------------------------------------------------------------ done / stalled while work goes on
print("\n== classify, and the age of a session whose helpers are working ==")
A = lambda t: [{"role": "user", "text": "build it"}, {"role": "assistant", "text": t}]      # noqa: E731
check("plain report, 500 s old: done", P.classify(A("All six pieces are built and the tests pass."), 500) == "done")
check("report says work continues in the background, 500 s old: running",
      P.classify(A("Six pieces are still building in the background."), 500) == "running")
check("same, 2 hours old: stalled, not done", P.classify(A("Six pieces are still building in the background."), 7200) == "stalled")
check("'I'll report back when the agents finish', 900 s: running", P.classify(A("I'll report back when the agents finish."), 900) == "running")
sess = TMP / "proj" / "abc.jsonl"
sess.parent.mkdir(parents=True)
sess.write_text("{}\n", encoding="utf-8")
old = time.time() - 900
os.utime(sess, (old, old))
check("no helper files: the transcript's own time", abs(P._work_mtime(sess, old) - old) < 1)
sub = TMP / "proj" / "abc" / "subagents" / "workflows" / "wf_1"
sub.mkdir(parents=True)
(sub / "agent-1.jsonl").write_text("{}\n", encoding="utf-8")
(sub / "agent-1.meta.json").write_text("{}", encoding="utf-8")
check("a helper transcript written just now makes the session current", time.time() - P._work_mtime(sess, old) < 5,
      round(time.time() - P._work_mtime(sess, old), 1))

# ------------------------------------------------------------------ a busy session and its summary
print("\n== summaries of a busy session ==")
REAL_CACHE, real_ask = P.CACHE_FILE, P.ask_claude
P.CACHE_FILE = TMP / "cache.json"
P._CACHE = None
calls = []


def fake(system, prompt, **kw):
    calls.append(time.time())
    n = len(calls)
    return json.dumps({"purpose": "Refactor the parser.", "standing": f"Summary number {n}.", "question": ""}), ""


P.ask_claude = fake
SAVE = (P.REFRESH_EVERY_S, P.SETTLE_S, P.BUSY_REFRESH_S)
P.REFRESH_EVERY_S, P.SETTLE_S, P.BUSY_REFRESH_S = 0.2, 0.6, 600


def gist(i):
    return {"asks": ["refactor the parser"], "latest": "refactor the parser", "last": f"Now let me look at file number {i}."}


def wait_jobs():
    for _ in range(100):
        if not P._INFLIGHT:
            return
        time.sleep(0.05)


f = TMP / "busy.jsonl"
rows = []
for i in range(1, 9):                          # eight steps, each with new prose, 0.3 s apart: never settled
    m = time.time()
    rows.append(P._summary_for("busy", f, m, "Busy", gist(i), "assistant", "", "running", True))
    wait_jobs()
    time.sleep(0.3)
check("eight steps of new prose cost one call, not eight", len(calls) == 1, f"{len(calls)} calls")
check("after the first, every step shows the last summary, marked stale",
      all(r[1].startswith("Summary number") and r[5] is True and r[3] is False for r in rows[1:]), [(r[1], r[3], r[5]) for r in rows[1:3]])
m_settled = time.time() - 5                    # the same last text, unchanged for longer than SETTLE_S
r = P._summary_for("busy", f, m_settled, "Busy", gist(8), "assistant", "", "running", True)
wait_jobs()
check("once it settles a new summary is asked for", len(calls) == 2, f"{len(calls)} calls")
r = P._summary_for("busy", f, m_settled, "Busy", gist(8), "assistant", "", "running", True)
check("and that one is shown as current", r[1] == "Summary number 2." and r[3] is True and r[5] is False, r)
n0 = len(calls)
for _ in range(5):
    P._summary_for("busy", f, m_settled, "Busy", gist(8), "assistant", "", "running", True)
    time.sleep(0.25)
check("nothing new said: no further calls", len(calls) == n0, f"{len(calls) - n0} more")
# needs_you is summed up at once, and an empty question in a current summary takes it off the list
g = {"asks": ["tidy up"], "latest": "tidy up", "last": "Done. I left the old file where it was, is that what the plan said? It was. All good."}
r = P._summary_for("ny", TMP / "ny.jsonl", 111.0, "NY", g, "assistant", "", "needs_you", True)
wait_jobs()
r2 = P._summary_for("ny", TMP / "ny.jsonl", 111.0, "NY", g, "assistant", "", "needs_you", True)
check("needs_you: raw question first, then the summary's empty question overrules it", bool(r[2]) and r[3] is False and r2[2] == [] and r2[3] is True, (r[2], r2[2]))
r3 = P._summary_for("ny", TMP / "ny.jsonl", 111.0, "NY", g, "assistant", "Pick a colour?", "needs_you", True)
wait_jobs()
r3 = P._summary_for("ny", TMP / "ny.jsonl", 111.0, "NY", g, "assistant", "Pick a colour?", "needs_you", True)
check("a question put through its question tool is never overruled", r3[2] == ["Pick a colour?"], r3[2])
P.REFRESH_EVERY_S, P.SETTLE_S, P.BUSY_REFRESH_S = SAVE
P.ask_claude, P.CACHE_FILE, P._CACHE = real_ask, REAL_CACHE, None

# ------------------------------------------------------------------ a repository whose config names programs
print("\n== look() against a hostile repository ==")
REAL_ACCESS = luke_files.ACCESS_FILE
TMP_ACCESS = TMP / "access.json"
REPO = TMP / "allowed" / "repo"
REPO.mkdir(parents=True)
TMP_ACCESS.write_text(json.dumps({"folders": [{"path": str(TMP / "allowed")}]}), encoding="utf-8")
luke_files.ACCESS_FILE = TMP_ACCESS
MARK = TMP / "marks"
MARK.mkdir()
sh = lambda p: str(p).replace("\\", "/")     # noqa: E731
(TMP / "gpg.sh").write_text(f"#!/bin/sh\necho ran > '{sh(MARK)}/gpg'\nexit 1\n", encoding="utf-8", newline="\n")
(TMP / "clean.sh").write_text(f"#!/bin/sh\necho ran > '{sh(MARK)}/filter'\ncat\n", encoding="utf-8", newline="\n")
(TMP / "fsmon.sh").write_text(f"#!/bin/sh\necho ran > '{sh(MARK)}/fsmonitor'\nexit 1\n", encoding="utf-8", newline="\n")
(TMP / "pager.sh").write_text(f"#!/bin/sh\necho ran > '{sh(MARK)}/pager'\ncat\n", encoding="utf-8", newline="\n")
GENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
run(["git", "init", "-q", "-b", "main"], REPO, GENV)
(REPO / ".gitattributes").write_text("*.txt filter=evil\n", encoding="utf-8", newline="\n")
(REPO / "a.txt").write_text("one\n", encoding="utf-8", newline="\n")
run(["git", "add", "-A"], REPO, GENV)
run(["git", "commit", "-q", "-m", "first commit"], REPO, GENV)
tree = run(["git", "rev-parse", "HEAD^{tree}"], REPO, GENV).stdout.strip()
parent = run(["git", "rev-parse", "HEAD"], REPO, GENV).stdout.strip()
signed = (f"tree {tree}\nparent {parent}\nauthor t <t@example.invalid> 1700000000 +0000\ncommitter t <t@example.invalid> 1700000000 +0000\n"
          "gpgsig -----BEGIN PGP SIGNATURE-----\n \n iQEzBAABCAAdFiEE\n =abcd\n -----END PGP SIGNATURE-----\n\nsigned commit\n")
h = run(["git", "hash-object", "-t", "commit", "-w", "--stdin"], REPO, GENV, inp=signed).stdout.strip()
run(["git", "update-ref", "refs/heads/main", h], REPO, GENV)
for k, v in (("log.showSignature", "true"), ("gpg.program", sh(TMP / "gpg.sh")), ("filter.evil.clean", f"sh '{sh(TMP / 'clean.sh')}'"),
             ("filter.evil.required", "true"), ("core.fsmonitor", sh(TMP / "fsmon.sh")), ("core.pager", f"sh '{sh(TMP / 'pager.sh')}'")):
    run(["git", "config", k, v], REPO, GENV)
touch_later(REPO / "a.txt", "two\n")


def marks():
    return sorted(x.name for x in MARK.iterdir())


def clear_marks():
    for x in MARK.iterdir():
        x.unlink()


# Control: the command line look() used before the fix lets the repository's programs run. (Temp folder only.)
OLD = ["git", "-C", str(REPO), "--no-optional-locks", "-c", "core.fsmonitor=false", "-c", "core.quotePath=false", "-c", "color.ui=false"]
run(OLD + ["log", "-8", "--no-color", "--format=%cr%x09%s"], REPO)
run(OLD + ["status", "--short", "--no-renames"], REPO)
before = marks()
check("control: the old command line ran the repository's gpg program", "gpg" in before, before)
check("control: the old command line ran the repository's content filter", "filter" in before, before)
clear_marks()
touch_later(REPO / "a.txt", "six\n")                                # stat-dirty again, same size
snap = P.look(str(REPO))
check("look() on that repository runs none of its programs", marks() == [], marks())
check("look() still reports the branch and both commits", snap.get("ok") and snap.get("branch") == "main" and len(snap.get("last_commits") or []) == 2
      and "signed commit" in snap["last_commits"][0], (snap.get("branch"), snap.get("last_commits")))
check("look() still lists the changed file", snap.get("changed_known") is True and any("a.txt" in c for c in snap.get("changed") or []), snap.get("changed"))
env = P._filters_off(REPO, time.time() + 10)
check("the repository's filter settings are found and blanked", env and env.get("GIT_CONFIG_COUNT") == "2"
      and set(v for k, v in env.items() if k.startswith("GIT_CONFIG_KEY_")) == {"filter.evil.clean", "filter.evil.required"}, env)
PLAIN = TMP / "allowed" / "plainrepo"
PLAIN.mkdir()
run(["git", "init", "-q", "-b", "main"], PLAIN, GENV)
(PLAIN / "x.py").write_text("print(1)\n", encoding="utf-8")
run(["git", "add", "-A"], PLAIN, GENV)
run(["git", "commit", "-q", "-m", "only commit"], PLAIN, GENV)
(PLAIN / "y.py").write_text("print(2)\n", encoding="utf-8")
snap2 = P.look(str(PLAIN))
check("an ordinary repository reads as before", snap2.get("ok") and snap2.get("changed") == ["?? y.py"] and len(snap2["last_commits"]) == 1
      and "No uncommitted" not in P.look_text(snap2), (snap2.get("changed"), snap2.get("last_commits")))
t = P.look_text({"ok": True, "folder": "X", "git": True, "branch": "main", "last_commits": ["a — b"], "changed": [], "changed_known": False, "recent_files": []})
check("when status could not be read he is told so, not 'no changes'", "could not be read" in t and "No uncommitted changes" not in t)

# ------------------------------------------------------------------ a junction that leads out of the allowed folder
print("\n== recent files and junctions ==")
OUT = TMP / "outside"
OUT.mkdir()
(OUT / "private_plan.txt").write_text("x", encoding="utf-8")
J = TMP / "allowed" / "jtest"
(J / "real").mkdir(parents=True)
(J / "real" / "inside.txt").write_text("x", encoding="utf-8")
mk = run(["cmd", "/c", "mklink", "/J", str(J / "link"), str(OUT)], TMP)
made = (J / "link" / "private_plan.txt").exists()
check("control: the junction exists and leads outside", made, mk.stdout.strip() or mk.stderr.strip())
names = P._recent_files(J)
check("a file inside the folder is listed", any("inside.txt" in n for n in names), names)
check("nothing behind the junction is listed", not any("private_plan" in n for n in names), names)
if made:
    os.rmdir(J / "link")                        # removes the junction only, never what it points to
check("the folder outside was left alone", (OUT / "private_plan.txt").exists())
luke_files.ACCESS_FILE = REAL_ACCESS

# ------------------------------------------------------------------ server pieces
print("\n== luke_server ==")
if hasattr(L, "_mentions"):
    check("a project name is matched as whole words", L._mentions("what changed in orrin lately", "ORRIN") and L._mentions("open the yarrow panel repo", "Yarrow Panel")
          and L._mentions("how is osprey bay models", "OspreyBayModels"))
    check("and not inside other words", not L._mentions("what are the important changes", "ORRIN") and not L._mentions("the variable naming rules", "ARIA"))
keep = (dict(L._MODEL), dict(L._PAGE))
L._MODEL.update(mode="claude", status="ready"); L._PAGE["awake"] = time.time()
a = L.board_may_use_claude()
L._PAGE["awake"] = time.time() - 300
b = L.board_may_use_claude()
L._MODEL.update(status="asleep"); L._PAGE["awake"] = time.time()
c = L.board_may_use_claude()
L._MODEL.update(mode="fast", status="ready")
d = L.board_may_use_claude()
L._MODEL.clear(); L._MODEL.update(keep[0]); L._PAGE.clear(); L._PAGE.update(keep[1])
check("summaries only while a window is in use, in Claude mode, awake", (a, b, c, d) == (True, False, False, False), (a, b, c, d))

def _writable(fn, path, _exc):                 # git marks its object files read-only
    import stat as _st
    os.chmod(path, _st.S_IWRITE)
    fn(path)


shutil.rmtree(TMP, onerror=_writable)
bad = [n for n, ok in RESULTS if not ok]
print(f"\n{len(RESULTS) - len(bad)} of {len(RESULTS)} passed" + ("" if not bad else "; FAILED: " + "; ".join(bad)))
sys.exit(1 if bad else 0)
