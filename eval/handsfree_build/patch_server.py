"""Hands-free sessions: the server half. Run once; refuses to run twice."""
import sys
sys.path.insert(0, r"D:\LUKE\eval\handsfree_build")
from patchlib import Patch

F = Patch(r"D:\LUKE\interface\luke_server.py", "luke_sessions")
rep = F.rep


# --- imports and the page's capability flag
rep("import luke_projects\n", "import luke_projects\nimport luke_sessions\n")
rep('CONFIG["channelLauncher"] = str(HERE / "channel" / "claude_luke.ps1")\n',
    'CONFIG["channelLauncher"] = str(HERE / "channel" / "claude_luke.ps1")\n'
    'CONFIG["handsfree"] = 1          # /session_start reopens the right conversation and /session_started reports the link\n')

# --- docs at the top
rep("  POST /session_start {folder, resume} -> open a terminal in that folder running Claude Code linked to Luke\n",
    "  POST /session_start {folder, session, fresh, dry} -> open a terminal in that folder running Claude Code linked to\n"
    "                      Luke: the conversation the board row shows (by id), a linked copy when it is open in a window\n"
    "                      Luke cannot reach, a new one only when asked for or when there is none (luke_sessions.plan)\n"
    "  GET  /session_started?tag= -> has the session opened by that call linked yet, or has its window given up\n"
    "  POST /session_exit {tag, code, secs} -> the launcher, when Claude Code ends in a window Luke opened\n")

# --- channels remember the process, the start that opened them, and report the conversation they are in
rep('def channel_poll(cid, cwd, pid, acks=(), alive=lambda: True):',
    'def channel_poll(cid, cwd, pid, acks=(), alive=lambda: True, tag=""):')
rep('            ch = _CH[cid] = {"cwd": cwd, "name": Path(cwd).name or cwd, "pid": pid, "since": time.time(), "queue": []}',
    '            ch = _CH[cid] = {"cwd": cwd, "name": Path(cwd).name or cwd, "pid": pid, "since": time.time(), "queue": [],\n'
    '                             "tag": tag if re.match(r"^[0-9a-f]{8,32}$", str(tag or "")) else ""}')
rep('''        return [{"id": cid, "name": ch["name"], "cwd": ch["cwd"], "connected_s": round(now - ch["since"])}
                for cid, ch in sorted(_CH.items(), key=lambda kv: -kv[1]["since"])]''',
    '''        out = [{"id": cid, "name": ch["name"], "cwd": ch["cwd"], "connected_s": round(now - ch["since"]),
                "pid": ch.get("pid") or "", "tag": ch.get("tag") or ""}
               for cid, ch in sorted(_CH.items(), key=lambda kv: -kv[1]["since"])]
    if out:
        try:                                  # which conversation each linked window has open (Claude Code's own list)
            rows = luke_sessions.live()
            for c in out:
                c["session"] = luke_sessions.session_of_pid(c["pid"], rows or [])
        except Exception:  # noqa: BLE001
            pass
    return out''')

# --- session_start: the plan, the launch, and what became of it
new_start = r'''_STARTS = {}                       # tag -> {folder, name, t, mode, session, pid, exit}: sessions Luke has opened
_STARTS_LOCK = threading.Lock()
STARTS_KEEP_S = 1800


def session_plan(folder, want="", fresh=False):
    """What opening a session in `folder` would do (luke_sessions.plan), with what the server knows added: which
    Claude Code processes are already linked, and which conversations have told Luke they closed."""
    linked = [c.get("pid") for c in channels_live() if _same_folder(c["cwd"], folder)]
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


def session_start(folder, resume=False, session="", fresh=None, dry=False):
    """Open a terminal window in `folder` running Claude Code with Luke's channel. Returns (ok, detail).

    detail on success: {folder, name, mode, session, why, open, tag, pid}. mode is "resume" (that conversation,
    reopened by its id), "fork" (it is open in a window Luke cannot reach: a linked copy), "new", or "linked"
    (that conversation already has his channel: nothing is opened). `fresh` asks for a new conversation; left
    out, a call without `resume` is a new one too (the older pages). `dry` plans and opens nothing.
    """
    try:
        pth = Path(str(folder)).resolve(strict=True)
    except OSError:
        return False, "that folder does not exist"
    if not pth.is_dir():
        return False, "that is not a folder"
    if pth.parent == pth or (len(pth.parts) > 1 and pth.parts[1].lower() in NO_SESSION_IN):
        return False, "I will not start a session there"
    launcher = Path(os.environ.get("LUKE_LAUNCHER_FOR_TEST") or HERE / "channel" / "claude_luke.ps1")
    if not launcher.exists():
        return False, "my channel launcher is missing"
    fresh = (not resume and not session) if fresh is None else bool(fresh)
    try:
        p = session_plan(str(pth), str(session or "")[:40], fresh)
    except Exception as e:  # noqa: BLE001
        print(f"session: could not work out what to reopen in {pth} ({type(e).__name__}: {e})")
        return False, "I could not read that project's conversations"
    args = luke_sessions.launch_args(p)
    title = f"Claude - {pth.name} (linked to Luke)".replace("'", "")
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
    try:
        proc = subprocess.Popen(["powershell", "-NoExit", "-Command", command], cwd=str(pth), env=env,
                                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    except OSError as e:
        return False, f"the terminal would not open ({e.__class__.__name__})"
    with _STARTS_LOCK:
        now = time.time()
        for k in [k for k, v in _STARTS.items() if now - v["t"] > STARTS_KEEP_S]:
            del _STARTS[k]
        _STARTS[tag] = {"folder": str(pth), "name": detail["name"], "t": now, "mode": p["mode"], "session": p["session"],
                        "pid": proc.pid, "exit": None}
    how = {"resume": f" (reopening {p['session'][:8]})", "fork": f" (a linked copy of {p['session'][:8]}, which is open elsewhere)"}.get(p["mode"], " (a new conversation)")
    print(f"session: opened a terminal in {pth}{how}")
    return True, dict(detail, tag=tag, pid=proc.pid)


def session_started(tag):
    """What became of a session Luke opened: {known, linked: {id, name, cwd} | None, exited: {code, secs} | None, age_s}."""
    with _STARTS_LOCK:
        st = _STARTS.get(str(tag or ""))
        st = dict(st) if st else None
    if not st:
        return {"known": False, "linked": None, "exited": None, "age_s": None}
    live = channels_live()
    hit = next((c for c in live if c.get("tag") == tag), None)
    if not hit:                                # a channel program that did not pass the tag on: the one that linked there since
        hit = next((c for c in live if _same_folder(c["cwd"], st["folder"]) and not c.get("tag")
                    and time.time() - c["connected_s"] >= st["t"] - 2.5), None)
    return {"known": True, "linked": {"id": hit["id"], "name": hit["name"], "cwd": hit["cwd"]} if hit else None,
            "exited": st["exit"], "age_s": round(time.time() - st["t"], 1), "mode": st["mode"], "name": st["name"]}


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


'''
F.between("def session_start(folder, resume=False):", "# ---------------------------------------------------------------- the \"talk now\" key", new_start)

# --- routes
rep('''        if path == "/session_target": return self._json(session_target((q.get("q") or [""])[0][:400]))
''', '''        if path == "/session_target": return self._json(session_target((q.get("q") or [""])[0][:400]))
        if path == "/session_started": return self._json(session_started((q.get("tag") or [""])[0][:40]))
''')
rep('            got = channel_poll(cid, cwd, (q.get("pid") or [""])[0][:12], acks, alive)',
    '            got = channel_poll(cid, cwd, (q.get("pid") or [""])[0][:12], acks, alive, (q.get("tag") or [""])[0][:40])')
rep('''            ok, detail = session_start(data.get("folder") or "", bool(data.get("resume")))
            return self._json({"ok": ok, "folder": detail if ok else None, "message": None if ok else detail})
''', '''            ok, detail = session_start(data.get("folder") or "", bool(data.get("resume")), str(data.get("session") or ""),
                                       data.get("fresh") if isinstance(data.get("fresh"), bool) else None, bool(data.get("dry")))
            if not ok:
                return self._json({"ok": False, "folder": None, "message": detail})
            return self._json(dict(detail, ok=True, message=None))
''')
rep('''        if self.path.split("?", 1)[0] == "/session_event": return self._session_event()
''', '''        if self.path.split("?", 1)[0] == "/session_event": return self._session_event()
        if self.path.split("?", 1)[0] == "/session_exit": return self._session_exit()
''')
rep('''    def _session_event(self):
        """A Claude Code session saying''', '''    def _session_exit(self):
        """The launcher of a window Luke opened, saying Claude Code has ended there. This machine only, never a web
        page; the answer is always empty."""
        code = 204
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if not self._local() or self.client_address[0] not in ("127.0.0.1", "::1") or self.headers.get("Origin") is not None or n > 400:
                code = 403
                self.close_connection = True
            elif n > 0:
                data = json.loads(self.rfile.read(n) or b"{}")
                if isinstance(data, dict):
                    session_exit(str(data.get("tag") or "")[:40], data.get("code"), data.get("secs"))
        except Exception as e:  # noqa: BLE001
            print(f"session exit: {type(e).__name__}: {e}")
        try:
            self.send_response(code)
            self.send_header("Content-Length", "0")
            self.end_headers()
        except OSError:
            pass

    def _session_event(self):
        """A Claude Code session saying''')

F.save()
