"""ux8 (2026-12-14): Luke presses Enter at Claude Code's channel warning in a window he opened (the user allowed it),
and the window opens without taking the keyboard. Also: /session_detail can carry a session's latest reply in full
(head and tail) for "what did it say?".

Applied to D:\\LUKE\\interface\\luke_server.py (backup in D:\\LUKE\\eval\\ux8_build\\backups\\luke_server.py.before-ux8).
"""
import sys
sys.path.insert(0, r"D:\LUKE\eval\ux8_build")
from patchlib import Patch

F = Patch(sys.argv[1], "CHANNEL_ENTER")
rep = F.rep

rep('''CONFIG["handsfree"] = 1          # /session_start reopens the right conversation and /session_started reports the link
''', '''CONFIG["handsfree"] = 1          # /session_start reopens the right conversation and /session_started reports the link
# Luke confirms Claude Code's "Loading development channels" warning in a window he opened himself (the user allowed
# it on 2026-12-14). luke_console.py decides from that console's own screen and types into that console only.
# LUKE_NO_CHANNEL_ENTER=1 switches it off; the page then says the window is waiting, as before.
CHANNEL_ENTER = os.name == "nt" and not os.environ.get("LUKE_NO_CHANNEL_ENTER")
CONFIG["channelEnter"] = 1 if CHANNEL_ENTER else 0
''')

rep('''    env = {k: v for k, v in os.environ.items() if k.upper() not in INHERITED_FROM_CLAUDE}
    env["LUKE_START_TAG"] = tag
    env["LUKE_WINDOW_TITLE"] = title
    env["LUKE_LAUNCHER"] = str(launcher)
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
''', '''    env = {k: v for k, v in os.environ.items() if k.upper() not in INHERITED_FROM_CLAUDE}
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
''')

rep('''def _at_startup_prompt(shell_pid):''', '''def _created_at(pid):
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
        LOG_DIR.mkdir(exist_ok=True)
        with open(LOG_DIR / "channel_enter.log", "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + line + "\\n")
    except OSError:
        pass


def _watch_console(tag, pid, created, folder):
    """Runs luke_console.py watch for the window Luke has just opened: it presses Enter once at Claude Code's channel
    warning, and only there, then shows the window without activating it. What it saw is kept in _STARTS[tag]."""
    if not CHANNEL_ENTER or not created:
        return
    helper = HERE / "luke_console.py"
    if not helper.exists():
        return

    def run():
        try:
            p = subprocess.Popen([_console_python(), "-I", "-B", str(helper), "watch", str(pid), repr(created), "150"],
                                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                                 creationflags=0x00000008)   # DETACHED_PROCESS: no console of its own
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
            if ev.get("ev") == "pressed":
                line = (f"pressed Enter at Claude Code's channel warning in {folder} (window {pid}, "
                        f"{ev.get('t')} s after it opened); the warning " + ("cleared" if ev.get("cleared") else "did NOT clear"))
                print("session: " + line)
                _console_log(line)
            elif ev.get("ev") in ("refused", "shown") or (ev.get("ev") == "seen" and ev.get("screen") == "other"):
                _console_log(f"{folder} (window {pid}): {json.dumps(ev)}")
        p.wait()

    threading.Thread(target=run, name="luke-console-" + tag, daemon=True).start()


def _at_startup_prompt(shell_pid):''')

rep('''            "exited": gone, "age_s": round(age, 1), "mode": st["mode"], "name": st["name"], "session": st["session"],
            "waiting": bool(not hit and gone is None and age > 5 and _at_startup_prompt(st["pid"]))}''',
    '''            "exited": gone, "age_s": round(age, 1), "mode": st["mode"], "name": st["name"], "session": st["session"],
            "waiting": bool(not hit and gone is None and age > 5 and _at_startup_prompt(st["pid"])),
            # what Luke's console helper last saw on that window's screen ("warning", "other", "empty" or "") and the
            # one Enter he pressed at the channel warning ({t, cleared, sent} or None)
            "auto_enter": bool(CHANNEL_ENTER and st.get("created")), "screen": st.get("screen") or "",
            "entered": dict(st["enter"]) if st.get("enter") else None}''')

# "What did it say?": the session's latest reply, not clipped to 600 characters (its head and its tail).
rep('''    f = max(cands, key=lambda x: x.stat().st_mtime)
    return {"age_s": round(time.time() - f.stat().st_mtime),
            "messages": [{"role": m["role"], "text": m["text"][:600]} for m in tail_messages(f)[-n:]]}''',
    '''    f = max(cands, key=lambda x: x.stat().st_mtime)
    msgs = tail_messages(f)
    out = {"age_s": round(time.time() - f.stat().st_mtime),
           "messages": [{"role": m["role"], "text": m["text"][:600]} for m in msgs[-n:]]}
    last = next((m for m in reversed(msgs) if m["role"] == "assistant"), None)
    if last:
        t = last["text"]
        out["reply"] = t if len(t) <= 2400 else t[:700].rstrip() + " [...] " + t[-1600:].lstrip()
    return out''')
F.save()
