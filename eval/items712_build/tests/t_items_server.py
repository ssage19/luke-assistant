"""Unit checks of the server side of items 8-11: presets, timeline, changes/diffs, usage lines. No live server needed.
Run with the server's Python:  interface\\server-venv\\Scripts\\python.exe eval\\items712_build\\tests\\t_items_server.py"""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "interface"))
sys.stdout.reconfigure(encoding="utf-8")
import luke_files  # noqa: E402
import luke_presets  # noqa: E402
import luke_projects  # noqa: E402
import luke_screen  # noqa: E402
import luke_timeline  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="luke712_"))
luke_files.ACCESS_FILE = TMP / "access.json"            # never the real luke_access.json
luke_presets.FILE = TMP / "presets.json"
luke_timeline.LOG = TMP / "timeline.jsonl"
SCRATCH = Path(__file__).resolve().parents[1] / "scratch"             # not under AppData: Luke never reads there
SCRATCH.mkdir(exist_ok=True)
S = Path(tempfile.mkdtemp(prefix="run-", dir=SCRATCH))
REPO = S / "Wren Ledger"


def make_fixture():
    """Two plain project folders and one git project, built fresh each run so its commits are always today's
    (the earlier copy lived in a scratch folder on one PC and its commits aged out of "today")."""
    import subprocess
    (S / "Kestrel Forge").mkdir(parents=True)
    (S / "Heron Pass").mkdir()
    (REPO / "sub").mkdir(parents=True)
    (REPO / ".claude").mkdir()

    def git(*a):
        subprocess.run(["git", "-c", "user.name=Luke test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false",
                        "-c", "core.autocrlf=false", *a], cwd=REPO, check=True, capture_output=True)

    def put(name, text):
        (REPO / name).write_bytes(text.encode("utf-8"))
    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "init")
    put("notes.txt", "line one\nline two\n")
    put(".env", "API=xyz\n")
    put("my_password.txt", "pw\n")
    git("add", "-A")
    git("commit", "-q", "-m", "Add notes and settings")
    put("notes.txt", "line one\nline 2 changed\nline three\n")              # changed, not committed
    put(".env", "API=abc\n")
    put("new_file.py", "print(1)\n")                                          # untracked
    put("sub/a b.txt", "x\n")
    put(".claude/settings.local.json", '{\n  "permissions": {"defaultMode": "default"}\n}\n')


make_fixture()
ok = fail = 0


def check(name, cond, extra=""):
    global ok, fail
    if cond:
        ok += 1
        print("ok  ", name)
    else:
        fail += 1
        print("FAIL", name, extra)


# ---- presets
r = luke_presets.put(str(S / "Kestrel Forge"), {"model": "opus", "effort": "high", "mode": "plan", "prompt": "Say hi\x1b[201~ now"})
check("preset saved", r["ok"] and r["preset"]["model"] == "opus", r)
check("escape stripped from prompt", "\x1b" not in r["preset"]["prompt"], r)
check("flags", luke_presets.flag_args(r["preset"]) == ["--model", "opus", "--effort", "high", "--permission-mode", "plan"])
check("bypass refused", not luke_presets.put(str(S / "Kestrel Forge"), {"mode": "bypassPermissions"})["ok"])
check("dontAsk refused", not luke_presets.put(str(S / "Kestrel Forge"), {"mode": "dontAsk"})["ok"])
check("odd model refused", not luke_presets.put(str(S / "Kestrel Forge"), {"model": "opus --dangerously-skip-permissions"})["ok"])
check("manual means default", luke_presets.put(str(S / "Heron Pass"), {"mode": "manual"})["preset"]["mode"] == "default")
check("system folder refused", not luke_presets.put(r"C:\Windows" if os.name == "nt" else "/etc", {"model": "opus"})["ok"])
check("missing folder refused", not luke_presets.put(r"D:\no\such\folder" if os.name == "nt" else "/no/such/folder", {"model": "opus"})["ok"])
if os.name == "nt":                        # folder names are case-insensitive on Windows only (Linux: two folders)
    check("get is case-insensitive", luke_presets.get(str(S / "kestrel forge"))["effort"] == "high")
else:
    check("get keeps case apart off Windows", luke_presets.get(str(S / "kestrel forge")) == {}
          and luke_presets.get(str(S / "Kestrel Forge"))["effort"] == "high")
check("describe", luke_presets.describe(luke_presets.get(str(S / "Kestrel Forge"))) == "Opus · high effort · plan mode · a starting prompt")
check("clear removes", luke_presets.put(str(S / "Heron Pass"), {})["ok"] and luke_presets.get(str(S / "Heron Pass")) == {})
check("file written", "kestrel" in luke_presets.FILE.read_text(encoding="utf-8").lower())
import luke_sessions  # noqa: E402
check("launch_args adds preset", luke_sessions.launch_args({"mode": "new", "session": ""}, {"model": "sonnet"}) == ["--model", "sonnet"])
check("launch_args drops bad", luke_sessions.launch_args({"mode": "new", "session": ""}, {"model": "evil; rm"}) == [])

# ---- timeline
f = str(S / "Kestrel Forge")
luke_timeline.add(f, "start", "Opened here, a new conversation")
check("start deduped", luke_timeline.add(f, "start", "Session started") is None)
luke_timeline.add(f, "turn", "Finished a turn")
luke_timeline.add(f, "sent", "I passed in: “" + luke_timeline.clip("x " * 300, 90) + "”", dedupe=False)
luke_timeline.add(f, "perm", "You answered “Yes” to npm test", dedupe=False)
e = luke_timeline.entries(f)
check("entries", [x["kind"] for x in e] == ["start", "turn", "sent", "perm"], e)
check("clipped", all(len(x["line"]) <= luke_timeline.LINE_MAX for x in e))
check("log file capped lines", len(luke_timeline.LOG.read_text(encoding="utf-8").splitlines()) == 4)
t = luke_timeline.timeline(f, today=True)
check("not allowed: commits not read", t["commits_read"] is False and t.get("need_access"), t)
check("said", t["said"].startswith("Kestrel Forge today: 1 session opened, 1 turn finished, I passed it 1 message and you answered 1 prompt"), t["said"])
luke_timeline.from_event({"hook_event_name": "StopFailure", "cwd": f, "session_id": "abcdef123456", "error": "rate_limit"}, "stopped")
check("usage limit from event", luke_timeline.entries(f)[-1]["kind"] == "limit")
luke_timeline._ITEMS.clear(); luke_timeline._LOADED[0] = False
check("reloaded from file", len(luke_timeline.entries(f)) == 5)
check("nothing said", luke_timeline.spoken("X", [], True) == "Nothing I saw happened in X today.")

# ---- changes and diffs
c = luke_projects.changes(str(REPO))
check("changes refused when not allowed", not c["ok"] and c["reason"] == "not_allowed", c)
luke_files.ACCESS_FILE.write_text(json.dumps({"folders": [{"path": str(S)}]}), encoding="utf-8")
c = luke_projects.changes(str(REPO))
paths = [x["path"] for x in c.get("files", [])]
check("changes ok", c["ok"] and c["git"], c)
check("secret .env hidden", ".env" not in paths, paths)
check(".claude hidden", not any(".claude" in p for p in paths), paths)
check("notes and new files listed", "notes.txt" in paths and "new_file.py" in paths and "sub/a b.txt" in paths, paths)
check("commits listed", any(x["subject"] == "Add notes and settings" for x in c["commits"]), c["commits"])
d = luke_projects.diff(str(REPO))
check("diff ok", d["ok"] and "+line three" in d["text"], d.get("message"))
check("diff hides .env", "API=" not in d["text"] and ".env" not in d["text"], d["text"][:400])
check("diff shows untracked", "+print(1)" in d["text"])
check("diff path with space", "+x" in luke_projects.diff(str(REPO), "sub/a b.txt")["text"])
check("diff refuses secret path", not luke_projects.diff(str(REPO), ".env")["ok"])
check("diff refuses ..", not luke_projects.diff(str(REPO), "../Kestrel Forge/x")["ok"])
check("diff refuses absolute", not luke_projects.diff(str(REPO), r"C:\Windows\win.ini")["ok"])
sha = next(x["sha"] for x in c["commits"] if x["subject"] == "Add notes and settings")
dc = luke_projects.diff(str(REPO), commit=sha)
check("commit diff", dc["ok"] and "+line one" in dc["text"] and "password" not in dc["text"] and "API=" not in dc["text"], dc["text"][:500])
check("commit diff dropped 2 secrets", dc["dropped"] == 2, dc["dropped"])
check("bad sha refused", not luke_projects.diff(str(REPO), commit="HEAD; rm -rf")["ok"])
check("option-like sha refused", not luke_projects.diff(str(REPO), commit="--output=x")["ok"])
check("section path", luke_projects._section_path("diff --git a/sub/a b.txt b/sub/a b.txt") == "sub/a b.txt")
tl = luke_timeline.timeline(str(REPO), today=True)
check("timeline commits read when allowed", tl["commits_read"] and any(x["kind"] == "commit" for x in tl["items"]), tl)
check("nothing written in repo", not (REPO / "x").exists())

# ---- usage lines
U = luke_screen.usage
check("usage hit", (U(["", "  ⎿  Claude usage limit reached. Your limit will reset at 5pm (Europe/London).", "", "─" * 40, "❯ "]) or {}).get("kind") == "hit")
check("5-hour hit", (U(["5-hour limit reached ∙ resets 3pm"]) or {}).get("kind") == "hit")
check("near", (U(["Approaching usage limit · resets at 3pm"]) or {}).get("kind") == "near")
check("percent near", (U(["You've used 91% of your weekly limit · resets Mon 9am"]) or {}).get("kind") == "near")
check("ordinary text", U(["We should handle rate limiting in the API", "the usage of limits is fine"]) is None)
check("only the bottom", U(["Claude usage limit reached."] + ["x"] * 20) is None)

import os, shutil, stat  # noqa: E401,E402
shutil.rmtree(S, onerror=lambda f, p, e: (os.chmod(p, stat.S_IWRITE), f(p)))     # git marks its objects read-only
print(f"\n{ok} ok, {fail} failed")
sys.exit(1 if fail else 0)
