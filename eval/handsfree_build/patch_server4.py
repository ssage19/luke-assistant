"""Review fixes to hands-free sessions: the server half.

- a copy of an open conversation (fork) is opened only when the caller says the user agreed (fork_ok)
- a window Luke opened that is still coming up is never opened a second time (same folder, same conversation)
- nothing from the folder's name is put into the PowerShell command line (title and launcher go by environment)
- a link is matched to the window by its tag only
- a window that was closed before it linked is reported at once; node/bun count as Claude Code at the start-up prompt
"""
import sys
sys.path.insert(0, r"D:\LUKE\eval\handsfree_build")
from patchlib import Patch

F = Patch(r"D:\LUKE\interface\luke_server.py", "fork_ok")
rep = F.rep

rep('''def session_start(folder, resume=False, session="", fresh=None, dry=False, context=False):''',
    '''def _shell_alive(pid):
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
                if _same_folder(v["folder"], folder) and v["exit"] is None and v["mode"] == mode
                and str(v["session"]).lower() == str(session).lower()]
    if not mine:
        return ""
    tags = {c.get("tag") for c in channels_live()}
    for k, v in sorted(mine, key=lambda kv: -kv[1]["t"]):
        if k not in tags and _shell_alive(v["pid"]):
            return k
    return ""


def session_start(folder, resume=False, session="", fresh=None, dry=False, context=False, fork_ok=False):''')

rep('''    the caller has an answer for the conversation that asked, so a folder with nothing to reopen is refused.
    """''',
    '''    the caller has an answer for the conversation that asked, so a folder with nothing to reopen is refused.
    A copy ("fork") is opened only with `fork_ok` (the user said yes to it); without it the answer carries
    needs_ok and nothing is opened. A window of Luke's that is still coming up for the same conversation is
    answered with its own tag (already: True) and nothing is opened.
    """''')

rep('''    title = f"Claude - {pth.name} (linked to Luke)".replace("'", "")
    command = (f"$Host.UI.RawUI.WindowTitle = '{title}'; "
               f"& '{launcher}'" + "".join(" " + a for a in args))     # args are an id checked against UUID_RE and fixed words
    tag = uuid.uuid4().hex[:16]
    detail = {"folder": str(pth), "name": pth.name or str(pth), "mode": p["mode"], "session": p["session"], "why": p["why"],
              "open": p["open"], "tag": "", "pid": 0}
    if dry:
        return True, dict(detail, command=command, args=args)
    if p["mode"] == "linked":
        return True, detail
    env = {k: v for k, v in os.environ.items() if k.upper() not in INHERITED_FROM_CLAUDE}
    env["LUKE_START_TAG"] = tag
''',
    '''    # Nothing that comes from a folder's name is written into the command: PowerShell reads the typographic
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
    env = {k: v for k, v in os.environ.items() if k.upper() not in INHERITED_FROM_CLAUDE}
    env["LUKE_START_TAG"] = tag
    env["LUKE_WINDOW_TITLE"] = title
    env["LUKE_LAUNCHER"] = str(launcher)
''')

rep('''        kids = [c.pid for c in psutil.Process(int(shell_pid)).children(recursive=True) if (c.name() or "").lower().startswith("claude")]''',
    '''        kids = [c.pid for c in psutil.Process(int(shell_pid)).children(recursive=True)
                if (c.name() or "").lower().startswith(("claude", "node", "bun"))]      # claude.exe, or claude.cmd run by node''')

rep('''    hit = next((c for c in live if c.get("tag") == tag), None)
    if not hit:                                # a channel program that did not pass the tag on: the one that linked there since
        hit = next((c for c in live if _same_folder(c["cwd"], st["folder"]) and not c.get("tag")
                    and time.time() - c["connected_s"] >= st["t"] - 2.5), None)
    age = time.time() - st["t"]
    return {"known": True, "linked": {"id": hit["id"], "name": hit["name"], "cwd": hit["cwd"]} if hit else None,
            "exited": st["exit"], "age_s": round(age, 1), "mode": st["mode"], "name": st["name"],''',
    '''    # By the tag only. A session with no tag is one Luke did not open (the channel program always passes the tag on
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
            "exited": gone, "age_s": round(age, 1), "mode": st["mode"], "name": st["name"], "session": st["session"],''')

rep('''            "waiting": bool(not hit and st["exit"] is None and age > 5 and _at_startup_prompt(st["pid"]))}''',
    '''            "waiting": bool(not hit and gone is None and age > 5 and _at_startup_prompt(st["pid"]))}''')

rep('''                                       bool(data.get("context")))''',
    '''                                       bool(data.get("context")), data.get("fork_ok") is True)''')

rep('''  POST /session_start {folder, session, fresh, dry} ->''', '''  POST /session_start {folder, session, fresh, fork_ok, dry} ->''')
F.save()
