"""Sessions inside Luke's window: the server's side of the session host (luke_host.py).

Luke's server never owns a terminal. It starts the session host once (a separate, long-lived process on 127.0.0.1),
keeps one "watch" connection to it for the state of every session, and relays each tab of the page to the host over
a WebSocket. Restarting the server only drops those connections; the page reconnects and the sessions carry on.

Routes (all under /term/, all only for Luke's own page; see check()):
  GET  /term/key       the per-launch key the page sends with every other /term request (a page on another site
                       cannot read it: no CORS headers are ever sent, and the Host must be 127.0.0.1/localhost)
  GET  /term/state     the host's sessions: state, prompt (see luke_screen), conversation id, exit
  GET  /term/since     ?id=&t=  one line: what the session did since t, what it waits on, what changed in files
  GET  /term/ws        WebSocket: the terminal of one session (first message {k, id, cols, rows})
  POST /term/open      {folder, session?, fresh?, fork_ok?, cols?, rows?}  open (or show) that project's session
  POST /term/answer    {id, sig, n}  press option n of the prompt on screen, only if it is still prompt `sig`
  POST /term/send      {id, text}    type a message into its input box and press Enter
  POST /term/close     {id}          end a session Luke's host started
  POST /term/forget    {id}          take an ended one off the list
  POST /term/notify    {key, title, body}  one quiet desktop notification per key, never repeated
  POST /term/host      {restart: true}  restart the host itself (only with no session running)
  GET  /term/presets   every project's session preset (luke_presets)      POST /term/preset {folder, model, effort, mode, prompt}
  GET  /term/timeline  ?folder=&hours=|today=1  what happened in a project (luke_timeline), with a line to say
  GET  /term/changes   ?folder=  changed files and recent commits (allowed folders only, read-only git)
  GET  /term/diff      ?folder=&path=&commit=  unified diff text (allowed folders only, read-only, no credential files)

Nothing here starts any program but luke_host.py; the host starts nothing but Claude Code.
"""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import luke_platform  # noqa: E402
import luke_presets  # noqa: E402
import luke_screen  # noqa: E402
import luke_timeline  # noqa: E402
HOST_DIR = HERE / "host"
SECRET_FILE = HOST_DIR / "host.secret"
HOST_PORT = int(os.environ.get("LUKE_HOST_PORT") or 8751)
PAGE_KEY = secrets.token_urlsafe(32)          # changes with every start of the server
WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
ID_RE = re.compile(r"^[0-9a-f]{12}$")
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
SRV = None                                    # the luke_server module (set by it)
PORT = 8750

_STATE = {"up": False, "seq": 0, "sessions": [], "host": None, "host_seq": -1, "seen_pid": None, "restarted": None,
          "error": ""}
_LOCK = threading.Lock()
_STARTING = threading.Lock()
_TOASTED = []
_SECRET = [b""]


def log(line):
    print("sessions: " + line)


# ------------------------------------------------------------------------------------------------ the shared secret
def _restrict(path):
    """Only this user may read the file (Windows: no inherited rights, full control for the user alone; elsewhere
    chmod 600). luke_platform.restrict does the work; the name stays for the modules that call it here."""
    return luke_platform.restrict(path)


def secret():
    if _SECRET[0]:
        return _SECRET[0]
    HOST_DIR.mkdir(exist_ok=True)
    if not luke_platform.WINDOWS:
        luke_platform.restrict(HOST_DIR)                  # chmod 700: the host's log and state are this user's too
    if not SECRET_FILE.exists():
        # private before the secret goes in (luke_platform.write_private: empty file, rights set, then the content)
        if not luke_platform.write_private(SECRET_FILE, secrets.token_hex(32), _restrict):
            log("could not limit who may read the session host's secret; it was not used")
            return b""
    _SECRET[0] = SECRET_FILE.read_text(encoding="ascii").strip().encode()
    return _SECRET[0]


# ------------------------------------------------------------------------------------------------ talking to the host
def _connect(timeout=4):
    s = socket.create_connection(("127.0.0.1", HOST_PORT), timeout=timeout)
    return s


def host_req(obj, timeout=8):
    """One request, one reply. None when the host is not there."""
    key = secret()
    if not key:
        return None
    try:
        s = _connect(min(timeout, 3))
    except OSError:
        return None
    try:
        s.settimeout(timeout)
        s.sendall((json.dumps(dict(obj, secret=key.decode())) + "\n").encode("utf-8"))
        f = s.makefile("rb")
        line = f.readline(4_000_000)
        return json.loads(line.decode("utf-8")) if line else None
    except (OSError, ValueError):
        return None
    finally:
        try:
            s.close()
        except OSError:
            pass


def screen(hid):
    """The lines a hosted session shows now, read with THIS process's luke_screen (the session host may be running an
    older copy that does not know every prompt; it loads the module once, when it starts). -> (lines, classify result)."""
    if not ID_RE.match(str(hid or "")):
        return [], {"state": "unknown", "prompt": None}
    r = host_req({"op": "screen", "id": hid}, timeout=5) or {}
    lines = r.get("lines") or []
    try:
        return lines, luke_screen.classify(lines)
    except Exception as e:  # noqa: BLE001
        log(f"screen: {type(e).__name__}")
        return lines, {"state": "unknown", "prompt": None}


def keys(hid, data):
    """Write keys into a hosted session the way a tab of Luke's window does (an attach connection with no size, so the
    session is not resized). Callers check the screen first; nothing here decides what to press."""
    key = secret()
    if not key or not ID_RE.match(str(hid or "")) or not isinstance(data, str) or not data:
        return False
    try:
        s = _connect(3)
    except OSError:
        return False
    try:
        s.settimeout(5)
        s.sendall((json.dumps({"secret": key.decode(), "op": "attach", "id": hid}) + "\n").encode("utf-8"))
        f = s.makefile("rb")
        first = json.loads((f.readline(8_000_000) or b"{}").decode("utf-8", "replace"))
        if first.get("t") != "snap":
            return False
        s.sendall((json.dumps({"t": "i", "d": data[:8000]}) + "\n").encode("utf-8"))
        time.sleep(0.25)
        return True
    except (OSError, ValueError):
        return False
    finally:
        try:
            s.close()
        except OSError:
            pass


def _pythonw():
    """The Python that runs the session host: the environment's pythonw.exe on Windows (no console), its python
    elsewhere; the running interpreter when there is no environment."""
    venv = luke_platform.venv_python(gui=True)
    if venv.exists():
        return str(venv)
    exe = Path(sys.executable)
    if luke_platform.WINDOWS:
        w = exe.with_name("pythonw.exe")
        return str(w if w.exists() else exe)
    return str(exe)


PTY_MODULE = "winpty" if luke_platform.WINDOWS else "ptyprocess"     # pywinpty (ConPTY) on Windows, ptyprocess elsewhere


def host_available():
    try:
        import importlib.util
        return importlib.util.find_spec(PTY_MODULE) is not None and importlib.util.find_spec("pyte") is not None \
            and (HERE / "luke_host.py").exists() and os.environ.get("LUKE_NO_HOST") != "1"
    except Exception:  # noqa: BLE001
        return False


def ensure_host(wait_s=8.0):
    """The host is running (started now if it was not). True when it answers."""
    if host_req({"op": "hello"}, timeout=2):
        return True
    if not host_available() or not secret():
        return False
    with _STARTING:
        if host_req({"op": "hello"}, timeout=2):
            return True
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("CLAUDECODE", "CLAUDE_CODE_"))}
        argv = [_pythonw(), str(HERE / "luke_host.py")]
        quiet = dict(cwd=str(HERE), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if luke_platform.WINDOWS:
            flags = 0x00000008 | 0x00000200 | getattr(subprocess, "CREATE_NO_WINDOW", 0)   # detached, own group
            for extra in (0x01000000, 0):                       # CREATE_BREAKAWAY_FROM_JOB when the job allows it
                try:
                    subprocess.Popen(argv, close_fds=True, creationflags=flags | extra, **quiet)
                    break
                except OSError:
                    continue
        else:
            try:                                                # a session of its own: a server restart never ends it
                subprocess.Popen(argv, close_fds=True, start_new_session=True, **quiet)
            except OSError as e:
                log(f"the session host could not be started ({type(e).__name__})")
        end = time.time() + wait_s
        while time.time() < end:
            time.sleep(0.25)
            if host_req({"op": "hello"}, timeout=2):
                log("the session host is up")
                _kick.set()
                return True
    log("the session host did not start")
    return False


_kick = threading.Event()


def _watch():
    """Keeps one connection to the host for the state of every session. Reconnects quietly; never starts the host."""
    while True:
        key = secret()
        s = None
        try:
            s = _connect(2)
            s.settimeout(None)
            s.sendall((json.dumps({"secret": key.decode(), "op": "watch"}) + "\n").encode())
            f = s.makefile("rb")
            while True:
                line = f.readline(8_000_000)
                if not line:
                    break
                try:
                    msg = json.loads(line.decode("utf-8"))
                except ValueError:
                    continue
                if msg.get("t") == "state":
                    _take(msg)
        except OSError:
            pass
        finally:
            if s:
                try:
                    s.close()
                except OSError:
                    pass
        had = False
        with _LOCK:
            if _STATE["up"]:
                _STATE["up"] = False
                _STATE["seq"] += 1
                had = any(r.get("alive") for r in _STATE["sessions"])
                log("lost the session host")
        if had:
            # it had sessions open: start it again at once, so the page can say what ended and offer each one again
            time.sleep(1)
            threading.Thread(target=ensure_host, name="luke-term-restart", daemon=True).start()
        _kick.wait(5)
        _kick.clear()


def _changes(old, new):
    """Timeline lines from one state of the host to the next: a session ended, a turn finished, the usage limit."""
    before = {r.get("id"): r for r in old or []}
    for r in new or []:
        o = before.get(r.get("id"))
        if not o:
            continue
        try:
            folder, name = r.get("folder"), r.get("name")
            if o.get("alive") and not r.get("alive"):
                luke_timeline.add(folder, "end", "Session ended when my session host restarted" if r.get("lost") else "Session ended", name)
            elif r.get("alive") and o.get("state") == "working" and r.get("state") == "input":
                luke_timeline.add(folder, "turn", "Finished a turn", name)
            u, ou = r.get("usage") or None, o.get("usage") or None
            if r.get("alive") and u and u != ou:
                luke_timeline.add(folder, "limit" if u.get("kind") == "hit" else "near", f"Claude Code says: {u.get('line')}", name)
        except Exception as e:  # noqa: BLE001
            log(f"timeline: skipped a change ({type(e).__name__})")


def _take(msg):
    host = msg.get("host") or {}
    _changes(_STATE["sessions"], msg.get("sessions") or [])
    with _LOCK:
        if _STATE["seen_pid"] and host.get("pid") != _STATE["seen_pid"]:
            _STATE["restarted"] = {"t": time.time(), "old": _STATE["seen_pid"], "new": host.get("pid")}
            log("the session host was restarted: sessions it had open are offered again by their ids")
        _STATE["seen_pid"] = host.get("pid")
        _STATE.update(up=True, sessions=msg.get("sessions") or [], host=host, host_seq=msg.get("seq"))
        _STATE["seq"] += 1


def start_watch():
    threading.Thread(target=_watch, name="luke-term-watch", daemon=True).start()


def state():
    with _LOCK:
        return {"up": _STATE["up"], "seq": _STATE["seq"], "host": _STATE["host"], "restarted": _STATE["restarted"],
                "available": host_available(), "sessions": [dict(r) for r in _STATE["sessions"]]}


def stats_part():
    with _LOCK:
        need = sum(1 for r in _STATE["sessions"] if r.get("alive") and r.get("state") == "prompt")
        return {"seq": _STATE["seq"], "up": _STATE["up"], "live": sum(1 for r in _STATE["sessions"] if r.get("alive")),
                "prompts": need}


def hosted_rows():
    with _LOCK:
        return [dict(r) for r in _STATE["sessions"] if r.get("alive")]


def _same(a, b):
    return bool(a and b) and os.path.normcase(os.path.normpath(str(a))) == os.path.normcase(os.path.normpath(str(b)))


def channels():
    """Hosted sessions as linked sessions for the rest of Luke (/channels, the board, "tell X …"): Luke can type
    into them directly, so they need no channel."""
    now = time.time()
    out = []
    for r in hosted_rows():
        out.append({"id": "host:" + r["id"], "name": r["name"], "cwd": r["folder"], "connected_s": round(now - r["started"]),
                    "pid": r["pid"], "tag": "", "session": (r.get("conv") or "").lower(), "hosted": True, "term": r["id"],
                    "state": r.get("state")})
    return out


def find_in(folder, conv=""):
    rows = [r for r in hosted_rows() if _same(r["folder"], folder)]
    if conv:
        c = str(conv).lower()
        rows = [r for r in rows if (r.get("conv") or "").lower().startswith(c)] or []
    return rows


# ------------------------------------------------------------------------------------------------ what the page asks for
def open_session(folder, session="", fresh=False, fork_ok=False, cols=120, rows=34, preset=None):
    """Open the project's session in Luke's host (or say which hosted one it already is).
    -> {ok, id, mode, session, name, folder, already?, needs_ok?, message?}"""
    L = SRV
    if not isinstance(folder, str) or not folder.strip() or not Path(folder.strip()).is_absolute():
        return {"ok": False, "message": "no folder was named"}
    try:
        pth = Path(folder.strip()).resolve(strict=True)
    except OSError:
        return {"ok": False, "message": "that folder does not exist"}
    if not pth.is_dir():
        return {"ok": False, "message": "that is not a folder"}
    if pth.parent == pth or (len(pth.parts) > 1 and pth.parts[1].lower() in L.NO_SESSION_IN):
        return {"ok": False, "message": "I will not start a session there"}
    name = pth.name or str(pth)
    if not fresh:
        mine = find_in(str(pth), session) or ([] if session else find_in(str(pth)))
        if mine:
            r = sorted(mine, key=lambda r: -r["started"])[0]
            return {"ok": True, "id": r["id"], "already": True, "mode": r["mode"], "session": r.get("conv") or "",
                    "name": name, "folder": str(pth)}
    try:
        p = L.session_plan(str(pth), str(session or "")[:40], bool(fresh))
    except Exception as e:  # noqa: BLE001
        log(f"could not work out what to reopen in {pth} ({type(e).__name__}: {e})")
        return {"ok": False, "message": "I could not read that project's conversations"}
    mode = p["mode"]
    if mode == "fork" and not p.get("sure") and p.get("session"):
        # "open" only because its transcript was written in the last half minute: when that was a session of this
        # host that has ended since (and Claude Code lists no window on it), it is closed, and is reopened by its id.
        with _LOCK:
            ended_here = any(not r.get("alive") and (r.get("conv") or "").lower() == p["session"].lower() for r in _STATE["sessions"])
        if ended_here:
            mode = "resume"
    if mode == "linked":
        mode = "fork"                    # open in a window of its own that has my channel: here it can only be a copy
    if mode == "fork" and not fork_ok:
        return {"ok": True, "needs_ok": True, "mode": "fork", "session": p["session"], "name": name, "folder": str(pth),
                "message": "that conversation is open in another window"}
    if not ensure_host():
        return {"ok": False, "message": "my session host would not start"}
    pre = luke_presets.get(str(pth))
    if isinstance(preset, dict):                             # a one-off preset (the phone's new-task sheet), same fixed lists
        pre = {"model": preset.get("model") or "", "effort": preset.get("effort") or "", "mode": preset.get("mode") or "",
               "prompt": preset.get("prompt") or ""}
    req = {"op": "start", "folder": str(pth), "mode": mode, "session": p["session"], "cols": cols, "rows": rows}
    if pre:                                                  # the project's preset: fixed-list values only (checked again by the host)
        req.update(model=pre.get("model") or None, effort=pre.get("effort") or None, permission_mode=pre.get("mode") or None)
        if mode == "new" and pre.get("prompt"):
            req["prompt"] = pre["prompt"]
    res = host_req(req, timeout=20)
    if not res or not res.get("ok"):
        return {"ok": False, "message": (res or {}).get("error") or "my session host did not answer"}
    _kick.set()
    _refresh()
    how = {"resume": f" (reopening {p['session'][:8]})", "fork": f" (a copy of {p['session'][:8]})"}.get(mode, " (a new conversation)")
    applied = bool(pre) and "preset" in (res.get("session") or {})      # an older session host ignores presets
    said = luke_presets.describe(dict(pre, prompt=pre.get("prompt") if mode == "new" else "")) if pre and applied else ""
    log(f"opened {name} in Luke's window{how}{' with its preset: ' + said if said else ''}")
    luke_timeline.add(str(pth), "start", {"resume": f"Opened here, reopening conversation {p['session'][:8]}",
                                         "fork": f"Opened here, a copy of conversation {p['session'][:8]}"}.get(mode, "Opened here, a new conversation")
                      + (f" · {said}" if said else ""), name)
    return {"ok": True, "id": res["id"], "pid": res.get("pid"), "mode": mode, "session": p["session"], "name": name,
            "folder": str(pth), "why": p.get("why"), "preset": said, "preset_skipped": bool(pre) and not applied}


def _refresh():
    res = host_req({"op": "list"}, timeout=3)
    if res and res.get("t") == "state":
        _take(res)


def send_text(hid, text, command_ok=False):
    """Type `text` into a hosted session. Control characters are taken out and a message that begins with "!" or a
    "/command" is refused unless command_ok (2026-12-19; luke_screen.command_like). Checked here as well as in the
    session host, because a host started before this change keeps its old code until it next starts."""
    if not ID_RE.match(str(hid or "")):
        return False, "no such session"
    text = luke_screen.clean_typed(text)[:8000]
    why = "" if command_ok else luke_screen.command_like(text)
    if why:
        return False, why
    res = host_req({"op": "send", "id": hid, "text": text, "command_ok": bool(command_ok)}, timeout=6)
    if not res:
        return False, "my session host did not answer"
    if res.get("ok"):
        r = row(hid) or {}
        if r.get("folder"):
            luke_timeline.add(r["folder"], "sent", "I passed in: “" + luke_timeline.clip(text, 90) + "”", r.get("name"), dedupe=False)
    return bool(res.get("ok")), res.get("error") or ""


def answer(hid, sig, n):
    if not ID_RE.match(str(hid or "")) or not re.match(r"^[0-9a-f]{16}$", str(sig or "")):
        return {"ok": False, "error": "that prompt is not known"}
    before = row(hid) or {}
    res = host_req({"op": "answer", "id": hid, "sig": sig, "n": n}, timeout=6) or {"ok": False, "error": "my session host did not answer"}
    if res.get("ok") and before.get("folder"):
        p = before.get("prompt") or {}
        title, detail = str(p.get("title") or ""), [str(d) for d in (p.get("detail") or [])]
        if p.get("command") and re.search(r"command|bash|powershell|run", title, re.I):
            what = p["command"]
        else:
            what = " ".join(x for x in (title, detail[0] if detail else "") if x) or p.get("question") or "its prompt"
        opt = (res.get("option") or {}).get("text") or str(n)
        luke_timeline.add(before["folder"], "perm", f"You answered “{luke_timeline.clip(opt, 40)}” to {luke_timeline.clip(what, 70)}",
                          before.get("name"), dedupe=False)
        try:                                                 # the always-allow count (luke_rules); the page hears of an
            import luke_rules                                # offer through /stats rules.seq
            res["offer"] = luke_rules.note(before["folder"], p, opt, before.get("name") or "")
        except Exception:  # noqa: BLE001
            pass
    _refresh()
    return res


def close(hid):
    if not ID_RE.match(str(hid or "")):
        return {"ok": False}
    res = host_req({"op": "stop", "id": hid}) or {"ok": False}
    _refresh()
    return res


def forget(hid):
    if not ID_RE.match(str(hid or "")):
        return {"ok": False}
    res = host_req({"op": "forget", "id": hid}) or {"ok": False}
    _refresh()
    return res


def row(hid):
    with _LOCK:
        return next((dict(r) for r in _STATE["sessions"] if r["id"] == hid), None)


# ------------------------------------------------------------------------------------------------ since you last looked
_TOOL_FILE = ("Edit", "Write", "MultiEdit", "NotebookEdit")


def _ts(v):
    try:
        from datetime import datetime
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except (ValueError, TypeError):
        return 0.0


def _transcript(folder, conv):
    import luke_sessions
    if not UUID_RE.match(str(conv or "")):
        return None
    root = Path.home() / ".claude" / "projects"
    f = root / luke_sessions.encode(folder) / f"{conv}.jsonl"
    return f if f.exists() else None


def since(hid, t):
    """One plain line for the strip: what it did since t, what it is waiting on, what changed in files."""
    r = row(hid)
    if not r:
        return {"ok": False}
    try:
        t = float(t or 0)
    except (TypeError, ValueError):
        t = 0.0
    did = {"prompts": 0, "commands": 0, "files": [], "tools": 0, "last": ""}
    f = _transcript(r["folder"], r.get("conv"))
    if f:
        try:
            size = f.stat().st_size
            with open(f, "rb") as fh:
                fh.seek(max(0, size - 3_000_000))
                tail = fh.read().decode("utf-8", "replace").splitlines()
            for ln in tail:
                if '"timestamp"' not in ln:
                    continue
                try:
                    e = json.loads(ln)
                except ValueError:
                    continue
                if _ts(e.get("timestamp")) <= t:
                    continue
                m = e.get("message") or {}
                content = m.get("content")
                if e.get("type") == "user":
                    if isinstance(content, str) or (isinstance(content, list) and any(isinstance(c, dict) and c.get("type") == "text" for c in content)):
                        did["prompts"] += 1
                elif e.get("type") == "assistant" and isinstance(content, list):
                    for c in content:
                        if not isinstance(c, dict):
                            continue
                        if c.get("type") == "tool_use":
                            did["tools"] += 1
                            nm, inp = c.get("name"), c.get("input") or {}
                            if nm == "Bash" or nm == "PowerShell":
                                did["commands"] += 1
                            if nm in _TOOL_FILE:
                                fp = str(inp.get("file_path") or inp.get("notebook_path") or "")
                                if fp:
                                    b = Path(fp).name
                                    if b not in did["files"]:
                                        did["files"].append(b)
                        elif c.get("type") == "text" and str(c.get("text") or "").strip():
                            did["last"] = str(c["text"]).strip()
        except OSError:
            pass
    parts = []
    acts = []
    if did["commands"]:
        acts.append(f"ran {did['commands']} command" + ("s" if did["commands"] != 1 else ""))
    if did["files"]:
        shown = ", ".join(did["files"][:3]) + (f" and {len(did['files']) - 3} more" if len(did["files"]) > 3 else "")
        acts.append("edited " + shown)
    other = did["tools"] - did["commands"] - len(did["files"])
    if not acts and other > 0:
        acts.append(f"used {other} tool" + ("s" if other != 1 else ""))
    if acts:
        parts.append(" and ".join(acts))
    elif t:
        parts.append("nothing new")
    wait = ""
    if r.get("state") == "prompt" and r.get("prompt"):
        import luke_screen
        p = r["prompt"]
        wait = ("waiting for your answer: " + (luke_screen.prompt_line(p) or p.get("question") or "")) if p.get("sure") else "waiting at a prompt"
    elif r.get("state") == "working":
        wait = "still working"
    elif r.get("state") == "input":
        wait = "waiting for your next message"
    git = ""
    try:
        import luke_files
        import luke_projects
        if luke_files.root_of(Path(r["folder"])) is not None:
            snap = luke_projects.look(r["folder"])
            if snap.get("ok") and snap.get("git") and snap.get("changed_known"):
                n = snap.get("changed_total") or 0
                git = f"{n} file{'s' if n != 1 else ''} changed and not committed" if n else "nothing uncommitted"
    except Exception:  # noqa: BLE001
        git = ""
    last = " ".join(did["last"].split())
    if len(last) > 160:
        last = last[:150].rsplit(" ", 1)[0] + "…"
    return {"ok": True, "did": parts[0] if parts else "", "wait": wait, "git": git, "last": last, "since": t,
            "name": r["name"], "counts": {k: v for k, v in did.items() if k != "last"}}


# ------------------------------------------------------------------------------------------------ a quiet notification
TOAST_PS = luke_platform.TOAST_PS          # the Windows toast script (it lives in luke_platform with the others)


def notify(key, title, body):
    """One quiet notification per key, never repeated (the page also keeps its own list)."""
    key = str(key or "")[:200]
    if not key or key in _TOASTED:
        return {"ok": True, "shown": False, "repeat": True}
    _TOASTED.append(key)
    del _TOASTED[:-500]
    title = " ".join(str(title or "LUKE").split())[:80]
    body = " ".join(str(body or "").split())[:240]
    if os.environ.get("LUKE_NO_TOAST") == "1":
        return {"ok": True, "shown": False}
    # Windows: a WinRT toast through PowerShell; Linux: notify-send; macOS: osascript. The text travels in the
    # environment or as one argument, never through a shell (luke_platform.notify_command).
    argv, extra = luke_platform.notify_command(title, body, hashlib.sha1(key.encode()).hexdigest()[:16],
                                               str(HERE / "ui" / "luke.ico"))
    if not argv:
        return {"ok": True, "shown": False, "why": "no notifier on this system"}
    try:
        subprocess.Popen(argv, env=dict(os.environ, **extra), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        return {"ok": False, "shown": False}
    log(f"notification: {title} — {body[:60]}")
    return {"ok": True, "shown": True}


# ------------------------------------------------------------------------------------------------ who may ask
def _origin_ok(h, required=False):
    origin = h.headers.get("Origin")
    if origin is None:
        return not required
    return origin in (f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}")


def _host_ok(h):
    host = (h.headers.get("Host") or "").lower()
    return host in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")


def check(h, path):
    """Luke's own page and nothing else: loopback client, Host and Origin of his page, a same-origin fetch, and the
    per-launch key (except for /term/key itself, which hands it out to a same-origin request only)."""
    if h.client_address[0] not in ("127.0.0.1", "::1") or not _host_ok(h) or not _origin_ok(h):
        return False
    site = h.headers.get("Sec-Fetch-Site")
    if site is not None and site not in ("same-origin", "none"):
        return False
    if path == "/term/key":
        return True
    return hmac.compare_digest(str(h.headers.get("X-Luke-Key") or "").encode(), PAGE_KEY.encode())


def _json(h, obj, code=200):
    body = json.dumps(obj).encode()
    h.send_response(code)
    h.send_header("Content-Type", "application/json")
    h.send_header("Content-Length", str(len(body)))
    h.send_header("Cache-Control", "no-store")
    h.end_headers()
    h.wfile.write(body)


def _deny(h):
    body = b"forbidden"
    h.send_response(403)
    h.send_header("Content-Type", "text/plain")
    h.send_header("Content-Length", str(len(body)))
    h.end_headers()
    h.wfile.write(body)
    h.close_connection = True


def handle_get(h, path, q):
    if path == "/term/ws":
        return websocket(h, q)
    if not check(h, path):
        return _deny(h)
    if path == "/term/key":
        return _json(h, {"key": PAGE_KEY, "available": host_available()})
    if path == "/term/state":
        return _json(h, state())
    if path == "/term/since":
        return _json(h, since((q.get("id") or [""])[0][:12], (q.get("t") or ["0"])[0][:20]))
    folder = (q.get("folder") or [""])[0][:400]
    if path == "/term/presets":
        return _json(h, {"ok": True, "presets": luke_presets.all_presets(), "models": list(luke_presets.MODELS),
                         "efforts": list(luke_presets.EFFORTS), "modes": list(luke_presets.MODES)})
    if path == "/term/timeline":
        if not _folder_known(folder):
            return _json(h, {"ok": False, "error": "no such folder"})
        try:
            hours = float((q.get("hours") or ["24"])[0])
        except ValueError:
            hours = 24.0
        res = luke_timeline.timeline(folder, hours, (q.get("today") or [""])[0] == "1")
        return _json(h, _access(res))
    if path == "/term/changes":
        import luke_projects
        return _json(h, _access(luke_projects.changes(folder)))
    if path == "/term/diff":
        import luke_projects
        return _json(h, _access(luke_projects.diff(folder, (q.get("path") or [""])[0][:400], (q.get("commit") or [""])[0][:40])))
    return _json(h, {"ok": False, "error": "not found"}, 404)


def _folder_known(folder):
    try:
        return bool(folder) and Path(folder).is_absolute() and Path(folder).is_dir()
    except (OSError, ValueError):
        return False


def _access(res):
    """A folder Luke may not read: `need_access` (he can ask, as for a project look) or off limits (asking would only fail)."""
    if not isinstance(res, dict):
        return res
    need = res.get("need_access") or (res.get("folder") if res.get("reason") == "not_allowed" else "")
    if not need:
        return res
    import luke_files
    pth = Path(need)
    res.pop("need_access", None)
    if luke_files.too_broad(pth) or luke_files.in_secret_dir(pth):
        res["off_limits"] = True
    else:
        res["need_access"] = str(pth)
    return res


def handle_post(h, path):
    if not check(h, path) or (h.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
        return _deny(h)
    try:
        n = int(h.headers.get("Content-Length") or 0)
    except ValueError:
        n = -1
    if n < 0 or n > 20000:
        return _deny(h)
    try:
        data = json.loads(h.rfile.read(n) or b"{}") if n else {}
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    if path == "/term/open":
        try:
            cols, rows = int(data.get("cols") or 120), int(data.get("rows") or 34)
        except (TypeError, ValueError):
            cols, rows = 120, 34
        return _json(h, open_session(str(data.get("folder") or ""), str(data.get("session") or "")[:40], data.get("fresh") is True,
                                     data.get("fork_ok") is True, cols, rows))
    if path == "/term/answer":
        return _json(h, answer(str(data.get("id") or ""), str(data.get("sig") or ""), data.get("n")))
    if path == "/term/send":
        ok, why = send_text(str(data.get("id") or ""), data.get("text"))
        return _json(h, {"ok": ok, "error": why})
    if path == "/term/close":
        return _json(h, close(str(data.get("id") or "")))
    if path == "/term/forget":
        return _json(h, forget(str(data.get("id") or "")))
    if path == "/term/notify":
        return _json(h, notify(data.get("key"), data.get("title"), data.get("body")))
    if path == "/term/preset":
        return _json(h, luke_presets.put(str(data.get("folder") or "")[:400], {k: data.get(k) for k in ("model", "effort", "mode", "prompt")}))
    if path == "/term/host":
        if data.get("restart") is True:
            res = host_req({"op": "shutdown"}) or {"ok": False, "error": "my session host did not answer"}
            if res.get("ok"):
                time.sleep(0.8)
                res["up"] = ensure_host()
            return _json(h, res)
        if data.get("start") is True:
            return _json(h, {"ok": ensure_host()})
        return _json(h, {"ok": False})
    return _json(h, {"ok": False, "error": "not found"}, 404)


# ------------------------------------------------------------------------------------------------ the terminal stream
def _ws_send(h, lock, payload, opcode=1):
    data = payload.encode("utf-8") if isinstance(payload, str) else payload
    n = len(data)
    head = bytes([0x80 | opcode])
    if n < 126:
        head += bytes([n])
    elif n < 65536:
        head += bytes([126]) + n.to_bytes(2, "big")
    else:
        head += bytes([127]) + n.to_bytes(8, "big")
    with lock:
        h.wfile.write(head + data)
        try:
            h.wfile.flush()
        except (OSError, ValueError):
            pass


def _ws_recv(h, limit=1_048_576):
    """One whole message: (opcode, bytes), or (None, b"") when the connection ended or broke the rules."""
    buf, op0 = b"", None
    while True:
        hdr = h.rfile.read(2)
        if len(hdr) < 2:
            return None, b""
        fin, op, masked, n = hdr[0] & 0x80, hdr[0] & 0x0F, hdr[1] & 0x80, hdr[1] & 0x7F
        if not masked:
            return None, b""                         # a browser always masks; anything else is not a browser
        if n == 126:
            n = int.from_bytes(h.rfile.read(2), "big")
        elif n == 127:
            n = int.from_bytes(h.rfile.read(8), "big")
        if n > limit or len(buf) + n > limit:
            return None, b""
        mask = h.rfile.read(4)
        data = h.rfile.read(n)
        if len(mask) < 4 or len(data) < n:
            return None, b""
        data = bytes(b ^ mask[i % 4] for i, b in enumerate(data)) if n < 4096 else _unmask(data, mask)
        if op >= 8:                                  # control frames come whole, even in the middle of a message
            return op, data
        if op != 0:
            op0 = op
        buf += data
        if fin:
            return op0, buf


def _unmask(data, mask):
    m = int.from_bytes((mask * (len(data) // 4 + 1))[:len(data)], "big")
    return (int.from_bytes(data, "big") ^ m).to_bytes(len(data), "big")


def websocket(h, q):
    """The terminal of one hosted session, relayed between the page and the session host."""
    if not (h.client_address[0] in ("127.0.0.1", "::1") and _host_ok(h) and _origin_ok(h, required=True)):
        return _deny(h)
    if (h.headers.get("Upgrade") or "").lower() != "websocket" or "upgrade" not in (h.headers.get("Connection") or "").lower() \
            or h.headers.get("Sec-WebSocket-Version") != "13" or not h.headers.get("Sec-WebSocket-Key"):
        return _deny(h)
    accept = base64.b64encode(hashlib.sha1((h.headers["Sec-WebSocket-Key"].strip() + WS_GUID).encode()).digest()).decode()
    h.send_response(101, "Switching Protocols")
    h.send_header("Upgrade", "websocket")
    h.send_header("Connection", "Upgrade")
    h.send_header("Sec-WebSocket-Accept", accept)
    h.end_headers()
    h.close_connection = True
    lock = threading.Lock()
    h.connection.settimeout(6)
    try:
        op, first = _ws_recv(h, 4096)
        hello = json.loads(first.decode("utf-8")) if op == 1 else {}
    except (OSError, ValueError, UnicodeDecodeError):
        hello = {}
    if not isinstance(hello, dict) or not hmac.compare_digest(str(hello.get("k") or "").encode(), PAGE_KEY.encode()) \
            or not ID_RE.match(str(hello.get("id") or "")):
        try:
            _ws_send(h, lock, json.dumps({"t": "err", "error": "key"}))
            _ws_send(h, lock, (4401).to_bytes(2, "big") + b"key", opcode=8)
        except OSError:
            pass
        return
    h.connection.settimeout(None)
    key = secret()
    try:
        hs = _connect(3)
        hs.settimeout(None)
        att = {"secret": key.decode(), "op": "attach", "id": hello["id"]}
        try:
            att.update(cols=int(hello.get("cols") or 0) or None, rows=int(hello.get("rows") or 0) or None)
        except (TypeError, ValueError):
            pass
        hs.sendall((json.dumps(att) + "\n").encode())
    except OSError:
        try:
            _ws_send(h, lock, json.dumps({"t": "err", "error": "host"}))
            _ws_send(h, lock, (4502).to_bytes(2, "big") + b"host", opcode=8)
        except OSError:
            pass
        return
    done = threading.Event()

    def from_host():
        f = hs.makefile("rb")
        try:
            while not done.is_set():
                line = f.readline(16_000_000)
                if not line:
                    break
                _ws_send(h, lock, line.rstrip(b"\n").decode("utf-8", "replace"))
        except OSError:
            pass
        done.set()
        try:
            _ws_send(h, lock, (1001).to_bytes(2, "big"), opcode=8)
        except OSError:
            pass
        try:
            h.connection.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    t = threading.Thread(target=from_host, name="luke-term-out", daemon=True)
    t.start()
    try:
        while not done.is_set():
            op, data = _ws_recv(h)
            if op is None or op == 8:
                break
            if op == 9:
                _ws_send(h, lock, data, opcode=10)
                continue
            if op != 1:
                continue
            try:
                m = json.loads(data.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                continue
            if not isinstance(m, dict):
                continue
            if m.get("t") == "i" and isinstance(m.get("d"), str):
                hs.sendall((json.dumps({"t": "i", "d": m["d"][:65536]}) + "\n").encode())
            elif m.get("t") == "r":
                try:
                    hs.sendall((json.dumps({"t": "r", "c": int(m.get("c")), "r": int(m.get("r"))}) + "\n").encode())
                except (TypeError, ValueError):
                    pass
    except OSError:
        pass
    done.set()
    try:
        hs.shutdown(socket.SHUT_RDWR)
        hs.close()
    except OSError:
        pass
