"""Fixes the doctor can make safely, each only after a yes (1.3.1, roadmap item 33). Nothing here runs by itself:
`find()` only looks, and `apply(id)` does one fix the user agreed to, after looking again.

    stale_server  Luke's port (8750) is held by an old copy of his server that does not answer: stopped by port
                  (luke_ctl.stop, the same rule as `luke_ctl.py stop`; never by name). Not one started in the last
                  START_S seconds: Luke holds his port from his first moment on, before he can answer. Only from the command line
                  (`doctor.py --fix`): when the page can ask, Luke answers.
    stale_model   the model port (8080) is held by a llama-server that does not answer, or that Luke does not use
                  (another provider is chosen): stopped by port.
    hooks         the session-event hooks are missing, run a file that is gone, or run another copy of Luke: the
                  installer (install_session_events.py) is run again; it proves its edit before writing and backs
                  the settings file up.
    away_guard    away mode's check (luke_guard.py) isn't in Claude Code's settings, or the entry there is no longer right:
                  its installer (install_away_guard.py) is run. Until then away mode holds nothing, and says so. When
                  hooks are switched off in Claude Code altogether, or its settings can't be read, only says so and how.
    github        the GitHub CLI is installed but not signed in, or its sign-in expired: only says how (gh auth login
                  opens a browser and needs the user).
    model         a model on this PC is chosen and Luke is running, but no model server is: started (the server's
                  own switch_model inside Luke; POST /model from the command line).

    find(in_server=False) -> [{id, what, detail, action, how}]   (action: a button's words, "" when only `how` applies)
    apply(id, in_server=False, start_model=None) -> {ok, text}

Routes: GET /setup/fixes, POST /setup/fix {id} (luke_setup.py, through luke_term.check). The CLI: doctor.py --fix.
Tests replace the small functions below (_listeners, _describe, _age, _answers, _model_answers, _stop_port, _run, _prefs,
SETTINGS, luke_newproj._run_gh / _gh_exe); nothing here is ever stopped by name.
"""
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
PORT, MODEL_PORT = 8750, 8080
SETTINGS = Path.home() / ".claude" / "settings.json"
SETTINGS_OVERRIDDEN = False                     # tests: the installer is then pointed at SETTINGS too
INSTALLER = HERE / "install_session_events.py"
GUARD_INSTALLER = HERE / "install_away_guard.py"
MARK = "LUKE-session-events"
START_S = 120                                   # a server younger than this may still be starting
START_WAIT_S = 30                               # its age can't be told: how long it is asked again before it counts as stuck


# ---------------------------------------------------------------- what the checks read (replaced in tests)
def _listeners(port):
    import luke_ctl
    return luke_ctl.listeners(port)


def _describe(pid):
    import luke_ctl
    return luke_ctl.describe(pid)


def _age(pid):
    """How many seconds ago a process started; None when that can't be told."""
    try:
        import psutil
    except ImportError:
        return None
    try:
        return max(0.0, time.time() - psutil.Process(pid).create_time())
    except psutil.NoSuchProcess:
        return float("inf")                         # ended meanwhile: not one that is starting
    except (psutil.Error, OSError):
        return None


def _answers():
    """Is it Luke on 8750? His page, never /stats (that would count as a window in use)."""
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{PORT}/", headers={"User-Agent": "luke-doctor/1"})
        with urllib.request.urlopen(req, timeout=3) as r:
            return "LUKE" in r.read(4096).decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        return False


def _model_answers():
    """Does anything answer HTTP on the model port? (llama-server's /health: 200 ready, 503 loading; both answer.)"""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{MODEL_PORT}/health", timeout=3):
            return True
    except urllib.error.HTTPError:
        return True
    except Exception:  # noqa: BLE001
        return False


def _stop_port(port):
    import luke_ctl
    return luke_ctl.stop(ports=(port,), quiet=True)


def _run(argv, timeout=60):
    try:
        import luke_platform
        flags = luke_platform.NO_WINDOW
    except Exception:  # noqa: BLE001
        flags = 0
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, creationflags=flags,
                           stdin=subprocess.DEVNULL, encoding="utf-8", errors="replace")
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as e:
        return -1, type(e).__name__


def _prefs():
    """Luke's settings; {"provider": ""} (nobody is chosen) when they can't be read."""
    try:
        d = json.loads((HERE / "luke_prefs.json").read_text(encoding="utf-8-sig"))
        return d if isinstance(d, dict) else {"provider": ""}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        return {"provider": ""}


def _provider(p):
    """Who answers for Luke, "" when nobody is chosen (luke_prefs reads it the same way)."""
    import luke_prefs
    prov = p.get("provider", "claude_code")
    return prov if prov in luke_prefs.PROVIDERS else ""


def _settings():
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- the checks
def _luke_server_pids(port):
    """Processes on `port` that are Luke's server: a Python whose command line names luke_server.py (stricter than
    luke_ctl's Windows rule, so only a copy of Luke is ever offered)."""
    out = []
    for pid in _listeners(port):
        name, cmd = _describe(pid)
        if (name or "").lower().startswith("python") and any(Path(str(a)).name == "luke_server.py" for a in cmd or []):
            out.append(pid)
    return out


def _stuck():
    """Is Luke's port held by a copy of him that doesn't answer and isn't just starting?"""
    ages = [_age(pid) for pid in _luke_server_pids(PORT)]
    if not ages or any(a is not None and a < START_S for a in ages):
        return False
    if None in ages:
        end = time.time() + START_WAIT_S
        while time.time() < end:
            time.sleep(min(2, START_WAIT_S / 4))
            if _answers():
                return False
    return True


def _llama_pids(port):
    return [pid for pid in _listeners(port) if (_describe(pid)[0] or "").lower().startswith("llama-server")]


def _hooks_problem():
    """-> "" when the session-event hooks are fine, else what is wrong; None when settings.json cannot be read."""
    st = _settings()
    if st is None:
        return None
    import doctor
    lines = doctor.hook_commands(st, MARK)
    if not lines:
        return "missing"
    paths = [p for ln in lines for p in doctor.paths_in(ln)]
    if any(not Path(p).exists() for p in paths):
        return "gone"
    if any(p.lower().endswith(".py") and Path(p).resolve().parent != HERE for p in paths):
        return "elsewhere"
    return ""


GUARD_WORDS = {
    "missing": "Away mode's check isn't in Claude Code's settings, so risky commands don't wait for you while you're away.",
    "gone": "Away mode's check runs a file that's gone, so risky commands don't wait for you while you're away.",
    "elsewhere": "Away mode's check runs a copy of Luke in another folder, so it doesn't follow this one's away mode.",
    "part": "Away mode's check doesn't cover every kind of command, so some risky ones don't wait for you."}


def _guard_problem():
    """-> "" when Claude Code runs this copy's away check, else luke_triggers.guard_state's word for what is wrong."""
    import luke_triggers
    return luke_triggers.guard_state(SETTINGS)


def _gh_problem():
    """-> "" (signed in, or the GitHub CLI is not installed: nothing to fix), "expired" or "signed_out"."""
    try:
        import luke_newproj
        if not luke_newproj._gh_exe():
            return ""
        code, out = luke_newproj._run_gh(["auth", "status", "--hostname", "github.com", "--active"], timeout=20)
    except Exception:  # noqa: BLE001
        return ""
    if code == 0 and "Logged in to github.com" in out:
        return ""
    if code == -1:
        return ""                                   # gh did not answer: not something a sign-in fixes
    low = out.lower()
    return "expired" if ("invalid" in low or "expired" in low or "failed to log in" in low) else "signed_out"


def _local_mode(p):
    if p.get("local_path"):
        return "local:path"
    if p.get("local_model"):
        return "local:" + str(p["local_model"])
    return ""


def find(in_server=False):
    out = []

    def offer(fid, what, detail, action="", how=""):
        out.append({"id": fid, "what": what, "detail": detail, "action": action, "how": how})

    up = True if in_server else _answers()
    if not in_server and not up and _stuck():
        offer("stale_server", "Luke's port is held by an old copy of him",
              "Something left from an earlier start holds port 8750 but doesn't answer, so Luke can't start.",
              "Stop It")
    prov = _provider(_prefs())
    if _llama_pids(MODEL_PORT):
        if not _model_answers():
            offer("stale_model", "The model server isn't answering",
                  "A model server on this PC holds its port but doesn't answer.", "Stop It",
                  "Luke starts it again when he needs it.")
        elif prov not in ("local", "") and up:
            offer("stale_model", "A model is still loaded on this PC",
                  "Luke answers with another provider now, but a model server here still holds the graphics card's memory.",
                  "Stop It")
    hp = _hooks_problem()
    if hp:
        offer("hooks", "Sessions can't tell Luke what they're doing",
              {"missing": "The session hooks aren't in Claude Code's settings, so the board learns late what sessions do.",
               "gone": "The session hooks run a file that's gone, so they fail without a word.",
               "elsewhere": "The session hooks run a copy of Luke in another folder."}[hp],
              "Install Them" if hp == "missing" else "Reinstall Them",
              "Sessions already open start reporting once they're opened again.")
    ap = _guard_problem()
    if ap == "off":
        offer("away_guard", "Away mode can't hold risky commands",
              "Hooks are switched off in Claude Code's settings, and away mode's check is one of them.", "",
              "Take \"disableAllHooks\" out of Claude Code's settings (.claude/settings.json in your home folder).")
    elif ap == "unreadable":
        offer("away_guard", "Away mode can't hold risky commands",
              "Claude Code's settings file can't be read, so away mode's check doesn't run.", "",
              "Something in .claude/settings.json in your home folder isn't valid. It has to be put right by hand first.")
    elif ap in GUARD_WORDS:
        offer("away_guard", "Away mode can't hold risky commands", GUARD_WORDS[ap],
              "Install It" if ap == "missing" else "Reinstall It",
              "It does nothing while away mode is off. Sessions already open may need opening again.")
    gp = _gh_problem()
    if gp:
        offer("github", "GitHub sign-in has expired" if gp == "expired" else "GitHub isn't signed in",
              "New projects can't get a private GitHub repository until the GitHub CLI is signed in.", "",
              "Open a terminal and run: gh auth login. It opens your browser to sign in.")
    p = _prefs()
    if prov == "local" and up and _local_mode(p) and not _listeners(MODEL_PORT):
        offer("model", "The model on this PC isn't running",
              "You chose a model on this PC, but its server isn't running.", "Start It",
              "Loading takes a minute or so.")
    return out


# ---------------------------------------------------------------- the fixes
def apply(fid, in_server=False, start_model=None):
    """One fix the user said yes to. The checks run again first: a fix no longer needed is not made."""
    now = {o["id"]: o for o in find(in_server)}
    if fid not in now:
        return {"ok": True, "text": "That's fine now; nothing to do."}
    o = now[fid]
    if not o["action"]:
        return {"ok": False, "text": o["how"] or "That one needs you."}
    if fid == "stale_server":
        n = _stop_port(PORT)
        return {"ok": bool(n), "text": "Stopped. Start Luke again." if n else "I couldn't stop it."}
    if fid == "stale_model":
        n = _stop_port(MODEL_PORT)
        return {"ok": bool(n), "text": "Stopped the model server." if n else "I couldn't stop it."}
    if fid == "hooks":
        argv = [sys.executable, str(INSTALLER)] + (["--settings-path", str(SETTINGS)] if SETTINGS_OVERRIDDEN else [])
        code, out = _run(argv, timeout=60)
        if code != 0:
            return {"ok": False, "text": "The installer stopped without changing anything: " + (out.strip().splitlines() or ["no reason given"])[-1][:200]}
        return {"ok": not _hooks_problem(), "text": "Installed. Sessions you open from now on report to Luke." if not _hooks_problem()
                else "The installer ran, but the hooks still don't look right."}
    if fid == "away_guard":
        argv = [sys.executable, str(GUARD_INSTALLER)] + (["--settings", str(SETTINGS)] if SETTINGS_OVERRIDDEN else [])
        code, out = _run(argv, timeout=60)
        if code != 0:
            return {"ok": False, "text": "The installer stopped without changing anything: " + (out.strip().splitlines() or ["no reason given"])[-1][:200]}
        ok = not _guard_problem()
        return {"ok": ok, "text": "Installed. While away mode is on, risky commands wait for your yes." if ok
                else "The installer ran, but the check still doesn't look right."}
    if fid == "model":
        mode = _local_mode(_prefs())
        if in_server and start_model:
            try:
                start_model(mode)
            except Exception as e:  # noqa: BLE001
                return {"ok": False, "text": f"I couldn't start it ({type(e).__name__})."}
            return {"ok": True, "text": "Starting the model. It takes a minute or so."}
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{PORT}/model", data=json.dumps({"mode": mode}).encode(),
                                         headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=10) as r:
                ok = r.status == 200
        except Exception:  # noqa: BLE001
            ok = False
        return {"ok": ok, "text": "Starting the model. It takes a minute or so." if ok else "Luke didn't take that; open his window and try again."}
    return {"ok": False, "text": "I don't know that fix."}


# ---------------------------------------------------------------- the page's routes (luke_setup.page_get / post)
def page_fixes():
    return {"ok": True, "fixes": find(in_server=True)}


def page_fix(d, srv=None):
    fid = str((d or {}).get("id") or "")[:40]

    def start(mode):
        import threading
        if srv is None:
            raise RuntimeError("no server")
        if srv._MODEL.get("status") == "loading":
            return
        threading.Thread(target=srv.switch_model, args=(mode if srv.is_local_mode(mode) else srv.local_mode(),), daemon=True).start()
    return apply(fid, in_server=True, start_model=start)


# ---------------------------------------------------------------- the command line (doctor.py --fix)
def cli(ask=input, say=print):
    offers = find(in_server=False)
    if not offers:
        say("Nothing the doctor can fix here.")
        return 0
    for o in offers:
        say(f"\n{o['what']}\n  {o['detail']}")
        if not o["action"]:
            say(f"  how: {o['how']}")
            continue
        try:
            yes = ask(f"  {o['action'].rstrip('.')}? [y/N] ").strip().lower() in ("y", "yes")
        except (EOFError, OSError):
            say("  skipped: this needs a yes typed in a terminal.")
            continue
        if not yes:
            say("  left as it is.")
            continue
        r = apply(o["id"], in_server=False)
        say("  " + r["text"])
        if r["ok"] and o["how"] and o["id"] != "github":
            say("  " + o["how"])
    return 0
