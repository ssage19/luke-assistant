"""What Luke reopens in a project: luke_sessions.plan() on made-up transcripts. No Claude call, nothing outside a temp folder."""
import json
import os
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

IFACE = next(p for p in __import__("pathlib").Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
import luke_sessions as LS  # noqa: E402

OK = BAD = 0


def check(name, cond, got=None):
    global OK, BAD
    if cond:
        OK += 1
        print(f"  ok   {name}")
    else:
        BAD += 1
        print(f"  FAIL {name}   got: {got!r}")


def line(kind, sid, cwd, entry="cli", text="hello"):
    base = {"type": kind, "sessionId": sid, "cwd": cwd, "entrypoint": entry, "isSidechain": False, "userType": "external",
            "version": "2.1.322", "message": {"role": kind, "content": text}}
    if entry.startswith("sdk") and kind == "user":
        base["promptSource"] = "sdk"
    return json.dumps(base, separators=(",", ":"))


def make(root, folder, kind="talk", age=100.0, entry="cli", sid=None, big=False):
    """kind: talk (a real conversation), empty (a window opened and closed), agent (a helper's file)."""
    sid = sid or str(uuid.uuid4())
    d = Path(root) / LS.encode(folder)
    d.mkdir(parents=True, exist_ok=True)
    f = d / ((("agent-" + sid[:8]) if kind == "agent" else sid) + ".jsonl")
    rows = [json.dumps({"type": "session-owner", "sessionId": sid}),
            json.dumps({"type": "attachment", "sessionId": sid, "cwd": folder, "entrypoint": entry, "isSidechain": False}, separators=(",", ":"))]
    if kind != "empty":
        rows.append(line("user", sid, folder, entry, "The launch code word is PELICAN."))
        if big:
            rows.append(json.dumps({"type": "attachment", "pad": "x" * (LS.HEAD_BYTES * 2 + 1000)}))
        rows.append(line("assistant", sid, folder, entry, "Noted."))
    f.write_text("\n".join(rows) + "\n", encoding="utf-8")
    t = time.time() - age
    os.utime(f, (t, t))
    return sid


def live_file(live, pid, sid, cwd, status="idle"):
    Path(live).mkdir(parents=True, exist_ok=True)
    (Path(live) / f"{pid}.json").write_text(json.dumps({"pid": pid, "sessionId": sid, "cwd": cwd, "kind": "interactive", "status": status}), encoding="utf-8")
    (Path(live) / f"{pid}.{'ab' * 32}.key").write_text("never read", encoding="utf-8")


with tempfile.TemporaryDirectory() as tmp:
    proj, livedir = Path(tmp) / "projects", Path(tmp) / "sessions"
    proj.mkdir()
    livedir.mkdir()
    LS.PROJECTS_DIR, LS.LIVE_DIR = str(proj), str(livedir)
    alive = {4242}
    LS._pid_alive = lambda pid: int(pid) in alive

    print("1. several conversations in one folder: an older real one, a newer headless run, a newest empty window")
    F1 = r"D:\Work\Alpha Project"
    a_old = make(proj, F1, age=9000)
    a = make(proj, F1, age=3600)
    b = make(proj, F1, age=600, entry="sdk-cli")
    c = make(proj, F1, kind="empty", age=60)
    make(proj, F1, kind="agent", age=30)
    (proj / LS.encode(F1) / "notes.jsonl").write_text("{}\n", encoding="utf-8")
    cv = LS.conversations(F1)
    check("four conversations, helper and stray files left out", len(cv) == 4, [x["id"][:8] for x in cv])
    check("the headless one is known as headless", next(x for x in cv if x["id"] == b)["headless"] is True)
    check("the empty one is known as empty", next(x for x in cv if x["id"] == c)["said"] is False)
    p = LS.plan(F1)
    check("no row named: the newest real conversation held in a window", (p["mode"], p["session"], p["why"]) == ("resume", a, "latest"), p)
    p = LS.plan(F1, want=c)
    check("the row shows the empty window: not that, the real one", (p["mode"], p["session"]) == ("resume", a), p)
    p = LS.plan(F1, want=b[:8])
    check("the row shows a headless run: the conversation held in a window instead", (p["mode"], p["session"]) == ("resume", a), p)
    p = LS.plan(F1, want=a_old)
    check("the row names the older conversation: exactly that one, by id", (p["mode"], p["session"], p["why"]) == ("resume", a_old, "row"), p)
    p = LS.plan(F1, want=a_old[:8])
    check("... also by the first eight characters the board shows", (p["mode"], p["session"]) == ("resume", a_old), p)
    p = LS.plan(F1, want="zzzzzzzz")
    check("an id that is not one: ignored, never passed on", (p["mode"], p["session"]) == ("resume", a), p)
    p = LS.plan(F1, want="../../x")
    check("a path instead of an id: ignored", p["session"] == a, p)
    check("launch: --resume <id>, no --continue, no fork", LS.launch_args(LS.plan(F1)) == ["--resume", a])
    p = LS.plan(F1, fresh=True)
    check("a new one was asked for: new, nothing reopened", (p["mode"], p["session"], p["why"], LS.launch_args(p)) == ("new", "", "asked", []), p)

    print("2. the conversation is open in a window")
    live_file(livedir, 4242, a, F1)
    p = LS.plan(F1)
    check("open and not linked: a linked copy", (p["mode"], p["session"], p["open"], p["sure"], p["pid"]) == ("fork", a, True, True, 4242), p)
    check("launch: --resume <id> --fork-session", LS.launch_args(p) == ["--resume", a, "--fork-session"])
    p = LS.plan(F1, linked_pids=["4242"])
    check("open and already linked to Luke: nothing is opened", p["mode"] == "linked" and LS.launch_args(p) == [], p)
    p = LS.plan(F1, want=a_old)
    check("another conversation of the folder is closed: reopened as itself", (p["mode"], p["session"]) == ("resume", a_old), p)
    alive.clear()
    p = LS.plan(F1)
    check("its process has gone (a stale entry): reopened as itself", (p["mode"], p["open"]) == ("resume", False), p)
    alive.add(4242)
    rows = LS.live()
    check("only <pid>.json is read from the list of open sessions", rows == [{"pid": 4242, "session": a, "cwd": F1, "kind": "interactive", "status": "idle"}], rows)
    check("the conversation of a linked window is found by its process", LS.session_of_pid("4242") == a and LS.session_of_pid("7") == "")
    (livedir / "4242.json").unlink()

    print("3. nothing to reopen")
    F2 = r"D:\Work\Empty Place"
    p = LS.plan(F2)
    check("no transcripts at all: a new conversation", (p["mode"], p["why"], p["count"]) == ("new", "none", 0), p)
    make(proj, F2, kind="empty", age=50)
    p = LS.plan(F2)
    check("only a window that was opened and closed: a new conversation", (p["mode"], p["session"], p["count"]) == ("new", "", 1), p)
    F3 = r"D:\Work\Scripted"
    h = make(proj, F3, age=500, entry="sdk-cli")
    p = LS.plan(F3)
    check("only a headless run: that one, said to be headless", (p["mode"], p["session"], p["why"], p["headless"]) == ("resume", h, "headless", True), p)

    print("4. signs of an open window without Claude Code's list")
    F4 = r"D:\Work\Busy"
    w = make(proj, F4, age=3)
    p = LS.plan(F4)
    check("being written this moment: treated as open, a copy", (p["mode"], p["sure"]) == ("fork", False), p)
    p = LS.plan(F4, ended=[w])
    check("... unless its window has just told Luke it closed", p["mode"] == "resume", p)
    q = make(proj, F4, age=4000, sid=str(uuid.uuid4()))
    LS.LIVE_DIR = str(Path(tmp) / "no_such_dir")
    check("the list cannot be read: live() says so", LS.live() is None)
    p = LS.plan(F4, want=q, reported=[q])
    check("list unreadable, its window has reported and not closed: a copy", p["mode"] == "fork", p)
    p = LS.plan(F4, want=q, reported=[q], ended=[q])
    check("list unreadable, its window reported closing: reopened", p["mode"] == "resume", p)
    p = LS.plan(F4, want=q)
    check("list unreadable, nothing known, quiet for an hour: reopened", p["mode"] == "resume", p)
    LS.LIVE_DIR = str(livedir)

    print("5. folders and files that must not be mixed up")
    F5a, F5b = r"D:\Work\a b", r"D:\Work\a-b"
    x = make(proj, F5a, age=100)
    y = make(proj, F5b, age=50)
    check("two folders with one encoded name: each sees only its own", [c_["id"] for c_ in LS.conversations(F5a)] == [x] and [c_["id"] for c_ in LS.conversations(F5b)] == [y])
    if os.name == "nt":
        check("folder names differ only in case and a trailing slash: the same", LS.plan(r"d:\work\A B" + "\\")["session"] == x)
    else:                                       # Linux and macOS spell a folder one way: only the trailing slash may differ
        check("a folder name with a trailing slash: the same", LS.plan(F5a + "/")["session"] == x)
    F6 = r"D:\Work\Huge"
    g = make(proj, F6, age=100, big=True)
    d = LS.describe(proj / LS.encode(F6) / (g + ".jsonl"))
    check("a transcript larger than what is read: its end is looked at too", d["said"] and d["size"] > LS.HEAD_BYTES * 2 and LS.plan(F6)["session"] == g, d)
    check("launch arguments refuse anything that is not an id", LS.launch_args({"mode": "resume", "session": "abc; rm"}) == [] and LS.launch_args({"mode": "fork", "session": ""}) == [])
    check("encode: D:\\The Anchored -> D--The-Anchored", LS.encode(r"D:\The Anchored") == "D--The-Anchored")

    print("6. the launcher's command line for each case (dry run, nothing started)")
    launcher = str(IFACE / "channel" / "claude_luke.ps1")

    def dry(args):
        env = dict(os.environ, LUKE_LINK_DRYRUN="1")
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", launcher, *args], capture_output=True, text=True, env=env, timeout=60,
                           cwd=tmp, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.stdout.strip()

    tail = f'"--mcp-config" "{IFACE / "channel" / "luke.mcp.json"}" "--dangerously-load-development-channels" "server:luke"'
    import shutil
    if os.name != "nt" or shutil.which("claude") is None:    # the launcher looks for Claude Code itself; CI has none
        print("      skipped: " + ("the channel launcher (claude_luke.ps1) opens Windows consoles only" if os.name != "nt"
                                   else "Claude Code is not installed here"))
        print(f"\n{OK} passed, {BAD} failed")
        sys.exit(1 if BAD else 0)
    out = dry(LS.launch_args(LS.plan(F1)))
    print("     ", out)
    check("reopen: claude.exe --resume <id> + the channel", out.endswith(f'claude.exe" "--resume" "{a}" {tail}') and "--continue" not in out and "--fork" not in out, out)
    live_file(livedir, 4242, a, F1)
    out = dry(LS.launch_args(LS.plan(F1)))
    print("     ", out)
    check("open elsewhere: --resume <id> --fork-session + the channel", out.endswith(f'"--resume" "{a}" "--fork-session" {tail}'), out)
    out = dry(LS.launch_args(LS.plan(F2)))
    print("     ", out)
    check("none exists: claude.exe + the channel only", out.endswith(f'claude.exe" {tail}') and "--resume" not in out, out)
    out = dry(LS.launch_args(LS.plan(F1, fresh=True)))
    check("a new one asked for: claude.exe + the channel only", out.endswith(f'claude.exe" {tail}') and "--resume" not in out, out)

print(f"\n{OK} passed, {BAD} failed")
sys.exit(1 if BAD else 0)
