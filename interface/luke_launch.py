"""Starting a Claude Code session for luke_server.py: which folder a spoken name means, which conversation to
open (luke_sessions.plan), opening it in Luke's own window (luke_term) or in a terminal window with his channel, the
channel warning's Enter (luke_console.py), and whether it has linked yet.

Moved out of luke_server.py on 2026-12-17 without change; luke_server re-exports every name here. Values that stay in
luke_server (CONFIG, CHANNEL_ENTER, CLAUDE_PROJECTS...) are read through SRV, which luke_server sets when it imports
this module."""
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import luke_events
import luke_platform
import luke_sessions
import luke_term
import luke_presets

SRV = None                                   # the luke_server module (set by it when it imports this one)


# ---------------------------------------------------------------- starting a linked Claude Code session
# Variables a Claude Code session hands to the programs it starts. If Luke's own server was started from inside such
# a session, they must not leak into sessions Luke opens (one of them switches transcript saving off).
INHERITED_FROM_CLAUDE = {"CLAUDECODE", "CLAUDE_CODE_CHILD_SESSION", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_EXECPATH",
                         "CLAUDE_CODE_MESSAGING_SOCKET", "CLAUDE_CODE_MESSAGING_TOKEN", "CLAUDE_CODE_SESSION_ATTENDED",
                         "CLAUDE_CODE_SESSION_ID", "CLAUDE_EFFORT", "CLAUDE_PID"}
NO_SESSION_IN = luke_platform.NO_SESSION_IN_WINDOWS if luke_platform.WINDOWS else luke_platform.NO_SESSION_IN_POSIX


def project_activity(name):
    """Seconds since the named project's Claude session last wrote to its transcript (None if it has none)."""
    best, want = None, SRV._norm(name)
    if SRV.CLAUDE_PROJECTS.exists():
        for d in SRV.CLAUDE_PROJECTS.iterdir():
            try:
                files = [f for f in d.glob("*.jsonl") if not f.stem.startswith("agent-")] if d.is_dir() else []
                if not files:
                    continue
                f = max(files, key=lambda x: x.stat().st_mtime)
                cwd = SRV.session_cwd(f)
                if SRV._norm(Path(cwd).name if cwd else d.name.split("--", 1)[-1]) == want:
                    age = time.time() - f.stat().st_mtime
                    best = age if best is None else min(best, age)
            except OSError:
                continue
    return {"age_s": None if best is None else round(best, 1)}


def session_target(q):
    """Which real folder does this wording mean? Never guesses: an inexact match comes back as a suggestion only."""
    res = {"folder": None, "name": None, "suggest": [], "running": False, "linked": False}
    fs = SRV.fs_check(q)
    pick = next((x["path"] for x in fs["paths"] if x.get("exists") and Path(x["path"]).is_dir()), None)
    if not pick:
        for pr in sorted(SRV.list_projects(), key=lambda x: -len(x["name"])):        # a project Claude has worked in before
            if len(SRV._norm(pr["name"])) >= 4 and SRV._mentions(q, pr["name"]) and pr.get("cwd") and Path(pr["cwd"]).is_dir():
                pick = pr["cwd"]
                break
    if not pick:
        exact = [m["path"] for m in fs["matches"] if m.get("exact")]
        if len(exact) == 1:
            pick = exact[0]
        else:
            res["suggest"] = [m["path"] for m in fs["matches"]][:3]
    if pick:
        pth = Path(pick)
        res.update(folder=str(pth), name=pth.name or str(pth))
        # by folder, not by name: two folders can share a name, and a message must never reach the other one
        res["running"] = any(SRV._same_folder(x["project"], pth)       # (a transcript that does not give its folder is matched by name)
                             or (not Path(x["project"]).is_dir() and SRV._norm(Path(x["project"]).name) == SRV._norm(pth.name))
                             for x in SRV.read_sessions()["sessions"] if not x.get("subagent"))
        res["linked"] = any(SRV._same_folder(c["cwd"], pth) for c in SRV.channels_live())
    return res


_STARTS = {}                       # tag -> {folder, name, t, mode, session, pid, exit}: sessions Luke has opened
_STARTS_LOCK = threading.Lock()
STARTS_KEEP_S = 1800


def session_plan(folder, want="", fresh=False):
    """What opening a session in `folder` would do (luke_sessions.plan), with what the server knows added: which
    Claude Code processes are already linked, and which conversations have told Luke they closed."""
    linked = [c.get("pid") for c in SRV.channels_live() if SRV._same_folder(c["cwd"], folder)]
    ended, reported = [], []
    try:
        for r in luke_events.table_state()["sessions"]:
            sid = str(r.get("id") or "")
            reported.append(sid)
            if r.get("state") == "ended":
                ended.append(sid)
    except Exception:  # noqa: BLE001
        pass
    return luke_sessions.plan(folder, want, fresh, linked_pids=linked, ended=ended, reported=reported)


def _shell_alive(pid):
    """Is the terminal shell Luke started still there? None when it cannot be told."""
    try:
        import psutil
        if not psutil.pid_exists(int(pid)):
            return False
        return (psutil.Process(int(pid)).name() or "").lower().startswith(("powershell", "pwsh"))
    except Exception:  # noqa: BLE001
        return None


def _start_in_progress(folder, mode, session):
    """The tag of a window Luke opened for this very thing that is still coming up (its shell is alive, Claude Code
    has not ended in it, and it has not linked), or "". Claude Code does not list itself as open until its start-up
    prompt is answered, so without this the same conversation could be opened in a second window."""
    with _STARTS_LOCK:
        mine = [(k, dict(v)) for k, v in _STARTS.items()
                if SRV._same_folder(v["folder"], folder) and v["exit"] is None and v["mode"] == mode
                and str(v["session"]).lower() == str(session).lower()]
    if not mine:
        return ""
    tags = {c.get("tag") for c in SRV.channels_live()}
    for k, v in sorted(mine, key=lambda kv: -kv[1]["t"]):
        if k not in tags and _shell_alive(v["pid"]):
            return k
    return ""


def session_start(folder, resume=False, session="", fresh=None, dry=False, context=False, fork_ok=False):
    """Open a terminal window in `folder` running Claude Code with Luke's channel. Returns (ok, detail).

    detail on success: {folder, name, mode, session, why, open, tag, pid}. mode is "resume" (that conversation,
    reopened by its id), "fork" (it is open in a window Luke cannot reach: a linked copy), "new", or "linked"
    (that conversation already has his channel: nothing is opened). `fresh` asks for a new conversation; left
    out, a call without `resume` is a new one too (the older pages). `dry` plans and opens nothing. `context`:
    the caller has an answer for the conversation that asked, so a folder with nothing to reopen is refused.
    A copy ("fork") is opened only with `fork_ok` (the user said yes to it); without it the answer carries
    needs_ok and nothing is opened. A window of Luke's that is still coming up for the same conversation is
    answered with its own tag (already: True) and nothing is opened.
    """
    if not isinstance(folder, str) or not folder.strip() or not Path(folder.strip()).is_absolute():
        return False, "no folder was named"          # an empty name would otherwise mean the server's own folder
    try:
        pth = Path(str(folder)).resolve(strict=True)
    except OSError:
        return False, "that folder does not exist"
    if not pth.is_dir():
        return False, "that is not a folder"
    if luke_platform.refuse_session_in(pth):
        return False, "I will not start a session there"
    launcher = Path(os.environ.get("LUKE_LAUNCHER_FOR_TEST") or SRV.HERE / "channel" / "claude_luke.ps1")
    if not launcher.exists() and luke_platform.WINDOWS:
        return False, "my channel launcher is missing"
    fresh = (not resume and not session) if fresh is None else bool(fresh)
    try:
        p = session_plan(str(pth), str(session or "")[:40], fresh)
    except Exception as e:  # noqa: BLE001
        print(f"session: could not work out what to reopen in {pth} ({type(e).__name__}: {e})")
        return False, "I could not read that project's conversations"
    if context and p["mode"] == "new":
        return False, "it has no earlier conversation to reopen"
    args = luke_sessions.launch_args(p, luke_presets.get(str(pth)))      # the preset's flags (fixed words only); its starting prompt is for Luke's window
    # Nothing that comes from a folder's name is written into the command: PowerShell reads the typographic
    # apostrophes (U+2018..U+201B) as quotes too, so a name could end the string and run as a command. The title
    # and the launcher's path travel in the environment; args are an id checked against UUID_RE and fixed words.
    title = f"Claude - {pth.name} (linked to Luke)"
    command = ("$Host.UI.RawUI.WindowTitle = $env:LUKE_WINDOW_TITLE; "
               "& $env:LUKE_LAUNCHER" + "".join(" " + a for a in args))
    tag = uuid.uuid4().hex[:16]
    detail = {"folder": str(pth), "name": pth.name or str(pth), "mode": p["mode"], "session": p["session"], "why": p["why"],
              "open": p["open"], "tag": "", "pid": 0, "linked_pid": p["pid"] if p["mode"] == "linked" else 0}
    going = "" if p["mode"] == "linked" else _start_in_progress(str(pth), p["mode"], p["session"])
    if going:
        detail.update(already=True, tag=going)
    elif p["mode"] == "fork" and not fork_ok:
        detail["needs_ok"] = True
    if dry:
        return True, dict(detail, command=command, args=args, title=title)
    if p["mode"] == "linked" or going or detail.get("needs_ok"):
        return True, detail
    if SRV.CONFIG.get("sessionsHosted"):
        # In Luke's own window (the session host): no terminal window, no channel, no warning to press Enter at.
        res = luke_term.open_session(str(pth), p["session"] if p["mode"] in ("resume", "fork") else "", p["mode"] == "new",
                                     p["mode"] == "fork" and fork_ok)
        if res.get("ok") and res.get("id"):
            with _STARTS_LOCK:
                now = time.time()
                for k in [k for k, v in _STARTS.items() if now - v["t"] > STARTS_KEEP_S]:
                    del _STARTS[k]
                _STARTS[tag] = {"folder": str(pth), "name": detail["name"], "t": now, "mode": res.get("mode") or p["mode"],
                                "session": p["session"], "pid": res.get("pid") or 0, "exit": None, "created": None,
                                "enter": None, "screen": "", "host": res["id"]}
            return True, dict(detail, tag=tag, pid=res.get("pid") or 0, hosted=True, term=res["id"],
                              already=bool(res.get("already")), preset=res.get("preset") or "")
        if res.get("needs_ok"):
            return True, dict(detail, needs_ok=True)
        if not luke_platform.WINDOWS:
            print(f"session: Luke's session host could not open {pth} ({res.get('message')})")
            return False, "my session host could not open it"
        print(f"session: Luke's session host could not open {pth} ({res.get('message')}); opening a window instead")
    if not luke_platform.WINDOWS:
        # The window fallback is a PowerShell console with Luke's channel (channel/claude_luke.ps1): Windows only. On
        # Linux and macOS sessions open in Luke's own window, which needs ptyprocess and pyte in server-venv.
        print(f"session: not opened in {pth}: the session host is off (ptyprocess or pyte missing, or LUKE_NO_HOST=1), "
              "and terminal windows with Luke's channel are Windows only")
        return False, "sessions open only in my own window here, and it is not available (see doctor.py)"
    env = {k: v for k, v in os.environ.items() if k.upper() not in INHERITED_FROM_CLAUDE}
    env["LUKE_START_TAG"] = tag
    env["LUKE_WINDOW_TITLE"] = title
    env["LUKE_LAUNCHER"] = str(launcher)
    # The window must not take the keyboard from whatever he is typing in. It starts minimised and not activated
    # (SW_SHOWMINNOACTIVE; Windows then keeps it in the classic console host, whose screen luke_console.py can read),
    # and luke_console.py brings it up afterwards without activating it, just below the window in front.
    si = None
    if os.name == "nt":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 7                                    # SW_SHOWMINNOACTIVE
    try:
        proc = subprocess.Popen(["powershell", "-NoExit", "-Command", command], cwd=str(pth), env=env,
                                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0), startupinfo=si)
    except OSError as e:
        return False, f"the terminal would not open ({e.__class__.__name__})"
    created = _created_at(proc.pid)
    with _STARTS_LOCK:
        now = time.time()
        for k in [k for k, v in _STARTS.items() if now - v["t"] > STARTS_KEEP_S]:
            del _STARTS[k]
        _STARTS[tag] = {"folder": str(pth), "name": detail["name"], "t": now, "mode": p["mode"], "session": p["session"],
                        "pid": proc.pid, "exit": None, "created": created, "enter": None, "screen": ""}
    _watch_console(tag, proc.pid, created, str(pth))
    how = {"resume": f" (reopening {p['session'][:8]})", "fork": f" (a linked copy of {p['session'][:8]}, which is open elsewhere)"}.get(p["mode"], " (a new conversation)")
    print(f"session: opened a terminal in {pth}{how}")
    return True, dict(detail, tag=tag, pid=proc.pid)


def _created_at(pid):
    try:
        import psutil
        return psutil.Process(int(pid)).create_time()
    except Exception:  # noqa: BLE001
        return None


def _console_python():
    """The base Python, without a console of its own (a venv's python.exe is a launcher that would open one)."""
    base = Path(getattr(sys, "_base_executable", "") or sys.executable)
    for cand in (base.with_name("python.exe"), base):
        if cand.exists():
            return str(cand)
    return sys.executable


def _console_log(line):
    try:
        SRV.LOG_DIR.mkdir(exist_ok=True)
        with open(SRV.LOG_DIR / "channel_enter.log", "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + line + "\n")
    except OSError:
        pass


def _watch_console(tag, pid, created, folder):
    """Runs luke_console.py watch for the window Luke has just opened: it presses Enter once at Claude Code's channel
    warning, and only there, then shows the window without activating it. What it saw is kept in _STARTS[tag]."""
    if not SRV.CHANNEL_ENTER or not created:
        return
    helper = SRV.HERE / "luke_console.py"
    if not helper.exists():
        return

    def run():
        try:
            p = subprocess.Popen([_console_python(), "-I", "-B", str(helper), "watch", str(pid), repr(created), "150"],
                                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                                 creationflags=0x00000008 if os.name == "nt" else 0)   # DETACHED_PROCESS: no console of its own
        except OSError as e:
            print(f"session: could not watch the window in {folder} ({type(e).__name__})")
            return
        for raw in p.stdout:
            try:
                ev = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                continue
            with _STARTS_LOCK:
                st = _STARTS.get(tag)
                if st is not None:
                    if ev.get("ev") == "seen" and ev.get("screen"):
                        st["screen"] = ev["screen"]
                    if ev.get("ev") == "pressed":
                        st["enter"] = {"t": time.time(), "cleared": bool(ev.get("cleared")), "sent": bool(ev.get("sent"))}
                        st["screen"] = "" if ev.get("cleared") else "warning"      # the helper stops looking after its one press
            if ev.get("ev") == "pressed":
                line = (f"pressed Enter at Claude Code's channel warning in {folder} (window {pid}, "
                        f"{ev.get('t')} s after it opened); the warning " + ("cleared" if ev.get("cleared") else "did NOT clear"))
                print("session: " + line)
                _console_log(line)
            elif ev.get("ev") in ("refused", "shown") or (ev.get("ev") == "seen" and ev.get("screen") == "other"):
                _console_log(f"{folder} (window {pid}): {json.dumps(ev)}")
        p.wait()

    threading.Thread(target=run, name="luke-console-" + tag, daemon=True).start()


def _at_startup_prompt(shell_pid):
    """Is Claude Code running in the window Luke opened but not yet listed among the open sessions? It lists itself
    only once its own start-up prompts are answered (seen with 2.1.322: the "Loading development channels" warning
    it shows for Luke's channel on every start, and folder trust), so this means the window is waiting for the user.
    Only Luke can answer nothing there: he says so and waits. False when it cannot be told."""
    try:
        import psutil
        kids = [c.pid for c in psutil.Process(int(shell_pid)).children(recursive=True)
                if (c.name() or "").lower().startswith(("claude", "node", "bun"))]      # claude.exe, or claude.cmd run by node
        rows = luke_sessions.live()
        return bool(kids) and rows is not None and not any(r["pid"] in kids for r in rows)
    except Exception:  # noqa: BLE001
        return False


def session_started(tag):
    """What became of a session Luke opened: {known, linked: {id, name, cwd} | None, exited: {code, secs} | None, age_s,
    waiting (its window is sitting at one of Claude Code's own start-up prompts)}."""
    with _STARTS_LOCK:
        st = _STARTS.get(str(tag or ""))
        st = dict(st) if st else None
    if not st:
        return {"known": False, "linked": None, "exited": None, "age_s": None}
    if st.get("host"):
        return _hosted_started(st)
    live = SRV.channels_live()
    # By the tag only. A session with no tag is one Luke did not open (the channel program always passes the tag on
    # when it has one): it is never taken for the window he opened, whatever folder it is in.
    hit = next((c for c in live if c.get("tag") == tag), None)
    age = time.time() - st["t"]
    gone = st["exit"]
    if not hit and gone is None and age > 3 and _shell_alive(st["pid"]) is False:
        gone = {"code": -1, "secs": round(age, 1), "closed": True}          # its window was closed: no report will come
        with _STARTS_LOCK:
            if tag in _STARTS and _STARTS[tag]["exit"] is None:
                _STARTS[tag]["exit"] = gone
                print(f"session: the window opened in {st['folder']} was closed before it linked")
    return {"known": True, "linked": {"id": hit["id"], "name": hit["name"], "cwd": hit["cwd"],
                                      "session": hit.get("session") or ""} if hit else None,
            "exited": gone, "age_s": round(age, 1), "mode": st["mode"], "name": st["name"], "session": st["session"],
            "waiting": bool(not hit and gone is None and age > 5 and _at_startup_prompt(st["pid"])),
            # what Luke's console helper last saw on that window's screen ("warning", "other", "empty" or "") and the
            # one Enter he pressed at the channel warning ({t, cleared, sent} or None)
            "auto_enter": bool(SRV.CHANNEL_ENTER and st.get("created")), "screen": st.get("screen") or "",
            "entered": dict(st["enter"]) if st.get("enter") else None}


def _hosted_started(st):
    """session_started() for a session in Luke's own window: linked once its screen is at the input box (or working),
    waiting while one of Claude Code's own prompts is on screen, exited when it ended."""
    r = luke_term.row(st["host"])
    age = time.time() - st["t"]
    base = {"known": True, "age_s": round(age, 1), "mode": st["mode"], "name": st["name"], "session": st["session"],
            "auto_enter": False, "entered": None, "hosted": True, "term": st["host"]}
    if not r:
        gone = {"code": -1, "secs": round(age, 1), "closed": True} if age > 6 else None
        return dict(base, linked=None, exited=gone, waiting=False, screen="")
    if not r.get("alive"):
        return dict(base, linked=None, exited={"code": (r.get("exit") or {}).get("code"), "secs": round(age, 1)},
                    waiting=False, screen="")
    up = r.get("state") in ("input", "working")
    return dict(base, linked={"id": "host:" + r["id"], "name": r["name"], "cwd": r["folder"], "session": r.get("conv") or ""} if up else None,
                exited=None, waiting=r.get("state") == "prompt", screen="other" if r.get("state") == "prompt" else "")


def session_exit(tag, code, secs):
    """The launcher says Claude Code has ended in a window Luke opened (or never started)."""
    with _STARTS_LOCK:
        st = _STARTS.get(str(tag or ""))
        if not st or st["exit"] is not None:
            return False
        try:
            st["exit"] = {"code": int(code), "secs": round(float(secs), 1)}
        except (TypeError, ValueError):
            st["exit"] = {"code": -1, "secs": 0.0}
        print(f"session: Claude Code ended in {st['folder']} after {st['exit']['secs']} s (exit {st['exit']['code']})")
    return True
