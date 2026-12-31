"""Is Luke healthy on this PC? One command that looks at everything he depends on and says what to do about anything
that is not right (2026-12-17).

    python interface/doctor.py            the report (python3 on Linux and macOS)
    python interface/doctor.py --verify   also compare every model file with its checksum (reads ~1.2 GB)
    python interface/doctor.py --json     the same as JSON (for scripts)
    python interface/doctor.py --report   Markdown for a bug report: the same checks, the update state and what is known
                                          to be safe of the last log lines (which part of Luke, the kind of error, his own
                                          file and line). Only Luke's own wording, versions and counts are kept; every
                                          other word, name, folder and address is left out and marked <…>
                                          (Settings > Advanced > Copy Diagnostics runs this)
    python interface/doctor.py --fix      offer the fixes it can make safely (luke_fix.py), each only after you type y:
                                          a port held by an old copy of Luke or a stuck model server (stopped by port),
                                          missing session hooks (the installer again), the model on this PC not running;
                                          for an expired GitHub sign-in it says what to type

Without --fix it is read-only: it starts nothing, changes nothing and sends nothing anywhere. It does not ask Luke's server for /stats (that
would count as a window in use); it only fetches his page to see that he answers. Standard library only, so it runs
with any Python 3.9+, including when the server's own environment is broken. Exit status 1 when anything FAILs.
"""
import argparse
import ast
import builtins
import functools
import json
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import luke_platform as P  # noqa: E402  (what differs between Windows, Linux and macOS)
import setup as S  # noqa: E402  (models, checksums, profile lookup: one list for setup and doctor)

PORTS = {8750: "Luke's page and server", 8751: "the session host", 8755: "the phone API"}
IMPORTS = ["numpy", "psutil", "sherpa_onnx", "faster_whisper", "piper", "soundfile", "winpty" if P.WINDOWS else "ptyprocess",
           "pyte", "cryptography", "misaki", "phonemizer", "espeakng_loader"]
NOWIN = P.NO_WINDOW                                  # CREATE_NO_WINDOW on Windows, 0 elsewhere
WIN = P.WINDOWS
SETUP = "py -3.11 interface\\setup.py" if WIN else "python3.11 interface/setup.py"
START = "interface\\luke.ps1 (or the desktop shortcut)" if WIN else "interface/luke.sh"
STOP = "interface\\stop_luke.ps1" if WIN else "interface/luke.sh stop"
EVENTS_INSTALLER = "interface\\install_session_events.ps1" if WIN else "python3 interface/install_session_events.py"
GUARD_INSTALLER = ("py interface\\install_away_guard.py" if WIN else
                   "interface/server-venv/bin/python interface/install_away_guard.py")


def ipath(*parts):
    """A path under interface/, written the way this system writes paths."""
    sep = "\\" if WIN else "/"
    return sep.join(("interface",) + parts)


def who_holds(port):
    return f"netstat -ano | findstr :{port}" if WIN else f"lsof -nP -iTCP:{port} -sTCP:LISTEN"


class Report:
    def __init__(self):
        self.rows = []

    def add(self, level, what, detail="", fix="", report=None):
        """report: what --report says instead of `detail`, for a detail that names something of the user's."""
        self.rows.append({"level": level, "what": what, "detail": detail, "fix": fix, **({} if report is None else {"report": report})})

    def ok(self, what, detail="", report=None):
        self.add("ok", what, detail, report=report)

    def warn(self, what, detail="", fix=""):
        self.add("warn", what, detail, fix)

    def fail(self, what, detail="", fix=""):
        self.add("FAIL", what, detail, fix)

    def info(self, what, detail="", fix=""):
        self.add("info", what, detail, fix)


def run(cmd, timeout=30):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, creationflags=NOWIN,
                           encoding="utf-8", errors="replace")
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as e:
        return -1, f"{type(e).__name__}: {e}"


# ---------------------------------------------------------------- the checks
def check_python(r):
    vpy = S.venv_python()
    if not vpy.exists():
        r.fail("Python environment", f"{vpy} is missing", SETUP)
        return False
    cfg = S.VENV / "pyvenv.cfg"
    home = ""
    try:
        m = re.search(r"(?m)^home\s*=\s*(.+)$", cfg.read_text(encoding="utf-8"))
        home = m.group(1).strip() if m else ""
    except OSError:
        pass
    if home and not Path(home).exists():
        r.fail("Python environment", f"it was made from {home}, which is gone (Python was moved or uninstalled)",
               f"delete {ipath('server-venv')}, then: {SETUP}")
        return False
    code, out = run([str(vpy), "-c", "import importlib,sys\n" + "".join(
        f"\ntry:\n importlib.import_module({m!r})\nexcept Exception as e:\n print('MISSING', {m!r}, type(e).__name__)" for m in IMPORTS)
        + "\nprint('PY', sys.version.split()[0])"], timeout=120)
    missing = re.findall(r"MISSING (\S+) (\S+)", out)
    ver = (re.search(r"PY (\S+)", out) or [None, "?"])[1]
    if code != 0 and not missing:
        r.fail("Python environment", f"its Python does not run ({out.strip()[-200:]})", SETUP)
        return False
    if missing:
        r.fail("Python packages", ", ".join(f"{m} ({e})" for m, e in missing), SETUP)
        return False
    r.ok("Python environment", f"server-venv, Python {ver}, {len(IMPORTS)} key packages load")
    return True


def check_models(r, deep):
    for m in S.MODELS:
        st = S.state_of(m, HERE, deep=deep)
        name = m["what"].split(":")[0]
        if st == "ok":
            r.ok(f"model: {name}", "checksums match" if deep else "present, sizes right")
        elif m.get("extra"):
            if st == "wrong":
                r.warn(f"model: {name}", "an optional voice's files are not the expected ones", SETUP + " --all-voices")
        else:
            r.fail(f"model: {name}", "missing" if st == "missing" else "files differ from the published ones",
                   SETUP)


def check_profile(r):
    p = S.find_profile()
    if not p:
        r.warn("your profile", "no '* Assistant Profile.md' found: Luke will call you \"sir\"", SETUP + " (it asks your name)")
        return
    try:
        text = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        why = f"cannot be read ({type(e).__name__})"
        r.add("FAIL", "your profile", f"{p.name} {why}", "save it as UTF-8 text", report=why)
        return
    more = "" if re.search(r"(?i)address", text) else " (it says nothing about how to address you)"
    r.ok("your profile", p.name + more, report="found" + more)          # its file name often holds a surname


def _provider():
    """Who answers, as luke_prefs reads it: "" when the settings file is damaged or names a provider this version lacks."""
    try:
        d = json.loads((HERE / "luke_prefs.json").read_text(encoding="utf-8-sig"))
        p = d.get("provider", "claude_code")
    except FileNotFoundError:
        return "claude_code"
    except (OSError, ValueError, AttributeError):
        return ""
    return p if isinstance(p, str) and p in LABEL else ""


CLAUDE_FIX = ("install it with Anthropic's installer (" + ("irm https://claude.ai/install.ps1 | iex" if WIN else
              "curl -fsSL https://claude.ai/install.sh | bash") + "), or from Luke's Settings > Model")


def check_tools(r):
    v = S.tool_version("claude")
    if not v and (Path.home() / ".local" / "bin" / ("claude.exe" if WIN else "claude")).is_file():
        v = "in ~/.local/bin (not on PATH)"
    if not v and _provider() not in ("claude_code", "anthropic_api"):
        r.warn("Claude Code", "not installed: Luke answers with another provider, but the sessions he manages are Claude Code's",
               CLAUDE_FIX)
    elif not v:
        r.fail("Claude Code", "the `claude` program is not on PATH: Luke cannot answer", CLAUDE_FIX)
    else:
        r.ok("Claude Code", v)
    n = S.tool_version("node")
    if not n:
        r.warn("Node.js", "not found: sessions opened in a window (not Luke's own pane) cannot link to him", "install Node.js 20 or newer")
    else:
        r.ok("Node.js", n)


def _listening(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            return True
    except OSError:
        return False


def luke_answers():
    """Fetch the page (never /stats). -> True when what answers on 8750 is Luke."""
    try:
        req = urllib.request.Request("http://127.0.0.1:8750/", headers={"User-Agent": "luke-doctor/1"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            head = resp.read(4096).decode("utf-8", "replace")
        return "LUKE" in head
    except Exception:  # noqa: BLE001
        return False


def check_running(r):
    up = luke_answers()
    if up:
        r.ok("Luke is running", "http://127.0.0.1:8750")
    elif _listening(8750):
        r.fail("port 8750", "Luke's port is held but nothing answers on it: Luke may still be starting (wait a minute and look "
               "again), or another program holds it", "close it, or find it with: " + who_holds(8750)
               + " (doctor.py --fix stops an old copy of Luke that holds it)")
    else:
        r.info("Luke is not running", "start him with " + START)
    for port, what in PORTS.items():
        if port == 8750:
            continue
        if _listening(port) and not up:
            r.warn(f"port {port}", f"{what}'s port is taken while Luke is down", who_holds(port))
    return up


def check_log(r):
    log = HERE / "logs" / "luke-server.log"
    try:
        text = log.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    last = text.rfind("--- started ")
    since = text[last:] if last >= 0 else text
    when = since[len("--- started "):len("--- started ") + 19] if last >= 0 else "the start of the log"
    tb = since.count("Traceback (most recent call last)")
    benign = len(re.findall(r"ConnectionAbortedError|ConnectionResetError|BrokenPipeError", since))
    if tb > benign:
        r.warn("server log", f"{tb} errors since {when} (of which {benign} were a window closing mid-reply)",
               f"look in {ipath('logs', 'luke-server.log')} (it can name your projects, so don't post it; --report keeps only the safe part)")
    else:
        r.ok("server log", f"no errors since {when}")


def _settings():
    p = Path.home() / ".claude" / "settings.json"
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        return None


def hook_commands(settings, mark):
    """Every command string of a hook entry whose command or arguments hold `mark`."""
    out = []
    for groups in ((settings or {}).get("hooks") or {}).values():
        for g in groups if isinstance(groups, list) else []:
            for h in (g or {}).get("hooks") or []:
                if not isinstance(h, dict):
                    continue
                line = " ".join([str(h.get("command") or "")] + [str(a) for a in h.get("args") or []])
                if mark in line:
                    out.append(line)
    return out


def paths_in(line):
    """Paths of programs and scripts named in a hook command line: Windows paths (C:\\...\\x.exe, ...\\x.py) and, for the
    entries written on Linux and macOS (/bin/sh -c "'/usr/bin/python3' -I -S -B '/.../luke_hook.py' ..."), every
    absolute POSIX path that is a word of its own (quoted or not; /dev/null and the URL's path are not)."""
    win = re.findall(r"[A-Za-z]:\\[^\"<>|*?\r\n]*?\.(?:exe|py)\b", line)
    if win:
        return win
    try:
        words = shlex.split(line)
    except ValueError:
        words = line.split()
    return [w for w in words if w.startswith("/") and not w.startswith("/dev/")]


def check_hooks(r):
    st = _settings()
    if st is None:
        r.fail("Claude Code settings", "~/.claude/settings.json is not valid JSON: Claude Code ignores it too", "fix the file by hand")
        return
    for mark, what, installer in (("LUKE-session-events", "session events (the board hears from sessions)", EVENTS_INSTALLER),
                                  ("luke_guard.py", "the away guard", GUARD_INSTALLER)):
        lines = hook_commands(st, mark)
        if not lines:
            r.info(f"hooks: {what}", f"not installed ({installer} installs them"
                   + ", or doctor.py --fix)")
            continue
        bad = sorted({p for ln in lines for p in paths_in(ln) if not Path(p).exists()})
        other = sorted({p for ln in lines for p in paths_in(ln) if p.lower().endswith(".py") and Path(p).resolve().parent != HERE})
        if bad:
            said = "they run something that is gone: {} (they fail silently)"
            r.add("FAIL", f"hooks: {what}", said.format(", ".join(bad)), f"run {installer} again", report=said.format(own_names(bad)))
        elif other:
            said = "they run a copy of Luke in another folder: "
            r.add("warn", f"hooks: {what}", said + ", ".join(other), f"run {installer} again from this folder", report=said + own_names(other))
        else:
            r.ok(f"hooks: {what}", f"{len(lines)} {'entry' if len(lines) == 1 else 'entries'}")
    key = HERE / "luke_events.key"
    if hook_commands(st, "LUKE-session-events") and luke_answers() and not key.exists():
        r.warn("session events key", "Luke was started before this version: the key on session events is not on yet",
               f"restart Luke ({STOP}, then start him)")


def check_page(r):
    try:
        sys.path.insert(0, str(HERE / "ui"))
        import build_page
        fresh = build_page.build()
        now = (HERE / "ui" / "index.html").read_bytes()
    except Exception as e:  # noqa: BLE001
        r.warn("page", f"could not be checked ({type(e).__name__})")
        return
    if fresh == now:
        r.ok("page", "index.html matches its sources")
    else:
        r.fail("page", f"index.html is out of date with {ipath('ui', 'src')}", "python " + ipath("ui", "build_page.py"))


def check_phone(r):
    try:
        d = json.loads((HERE / "luke_phone.json").read_text(encoding="utf-8-sig"))
        n = len([x for x in d.get("devices") or [] if isinstance(x, dict)])
    except (OSError, ValueError, AttributeError):
        n = 0
    if not n:
        r.info("phone", "none paired")
        return
    ts = shutil.which("tailscale") or next((c for c in TAILSCALE if Path(c).exists()), "")
    if not ts:
        r.fail("phone", f"{n} paired, but Tailscale is not installed: the phone cannot reach this PC", "install Tailscale (tailscale.com/download)")
        return
    code, out = run([ts, "serve", "status"], timeout=15)
    if "127.0.0.1:8755" in out:
        r.ok("phone", f"{n} paired; tailscale serve publishes the phone API")
    else:
        r.fail("phone", f"{n} paired, but tailscale serve is not publishing port 8755",
               "tailscale serve --bg --https=443 http://127.0.0.1:8755")
    push = (HERE / "phone" / "firebase-service-account.json").exists() or os.environ.get("LUKE_FCM_KEY")
    r.info("phone push", "configured" if push else "not configured: the app checks while open and every 15 minutes")
    web = len([x for x in d.get("devices") or [] if isinstance(x, dict) and x.get("webpush")])
    r.info("web app push", f"{web} browser(s) subscribed (Web Push, no setup needed)" if web
           else "no browser subscribed: the web app at /phone/app/ turns it on in its Settings")


TAILSCALE = ((os.path.join(os.environ.get("ProgramFiles") or r"C:\Program Files", "Tailscale", "tailscale.exe"),) if WIN else
             ("/Applications/Tailscale.app/Contents/MacOS/Tailscale", "/usr/local/bin/tailscale", "/usr/bin/tailscale"))


def check_platform(r):
    """What this system offers of the things that differ between Windows, Linux and macOS."""
    if WIN:
        r.ok("system", "Windows: every feature is available here (waking the PC for scheduled work needs wake timers "
             "allowed in Windows' power options)")
        return
    r.info("system", f"{P.SYSTEM}: Windows-only parts are off here: the global hotkeys (Ctrl+Alt+L, Ctrl+Alt+Space), "
           "terminal windows with Luke's channel and its Enter press (sessions run in Luke's own window instead), "
           "waking the PC for scheduled work, "
           "and the PowerShell auto-link (interface/channel/luke_autolink.sh is the bash/zsh one)")
    tool = "caffeinate" if P.MAC else "systemd-inhibit"
    if shutil.which(tool):
        r.ok("keeping the machine awake", tool)
    else:
        r.info("keeping the machine awake", f"{tool} is not here: the machine may sleep while a session works")
    if P.MAC or shutil.which("notify-send"):
        r.ok("desktop notifications", "osascript" if P.MAC else "notify-send")
    else:
        r.info("desktop notifications", "notify-send is not installed: none are shown", "install libnotify-bin (Debian, Ubuntu) or libnotify")


LABEL = {"claude_code": "your Claude account (Claude Code)", "anthropic_api": "an Anthropic API key",
         "openai_api": "an OpenAI API key", "gemini_api": "a Gemini API key", "openai_compatible": "an OpenAI-compatible server",
         "local": "a model on this PC (llama-server)", "openai_codex": "ChatGPT through Codex CLI", "gemini_cli": "Gemini CLI"}


def check_provider(r):
    """Who answers for Luke (luke_prefs "provider", 2026-12-18), and whether it can answer now. Read-only: keys are only
    looked up (never shown), and nothing is sent to any provider."""
    prov = _provider()
    if not prov:
        r.fail("provider", "nobody answers: Luke's settings file could not be read, or names a service this version doesn't know",
               "choose who answers in Luke's Settings > Model")
        return
    try:
        import luke_prefs
        import luke_secrets
        import luke_setup
        if (HERE / "luke_prefs.json").exists():
            luke_prefs.STORE = HERE / "luke_prefs.json"
            luke_prefs._MEM["on"] = True              # read the file; enable() would also write one when missing
        why = luke_setup.provider_ready(prov)
    except Exception as e:  # noqa: BLE001
        r.warn("provider", f"{LABEL.get(prov, prov)}; could not be checked ({type(e).__name__})")
        return
    if not why:
        r.ok("provider", LABEL.get(prov, prov) + " - ready")
    elif "key is stored" in why and luke_secrets.where() != "keyring" and os.environ.get("LUKE_NO_KEYRING") != "1":
        r.info("provider", f"{LABEL.get(prov, prov)}: this Python cannot read the credential store, so the key "
               f"cannot be checked here (run doctor with {ipath('server-venv')}'s Python)")
    else:
        r.fail("provider", f"{LABEL.get(prov, prov)}: {why}", "Luke's Settings > Model (or Run setup again)")


OTHERS_WRITE = re.compile(r"(Authenticated Users|BUILTIN\\Users|\\Users|Everyone|INTERACTIVE):\S*\((?:F|M|W|WD|AD)\)", re.I)


def install_writable_by_others(paths=None):
    """-> [(folder, what)] for Luke's folders that other users of this PC may change (Windows: icacls lists a write
    right for Users / Authenticated Users / Everyone; elsewhere group or other write bits). Read-only (2026-12-19)."""
    out = []
    for p in paths or (ROOT, HERE, HERE / "channel"):
        if not Path(p).is_dir():
            continue
        if WIN:
            code, text = run(["icacls", str(p)], 15)
            hits = sorted({m.group(1) for m in OTHERS_WRITE.finditer(text or "")}) if code == 0 else []
            if hits:
                out.append((str(p), ", ".join(hits)))
        else:
            try:
                mode = os.stat(p).st_mode
            except OSError:
                continue
            if mode & 0o022:
                out.append((str(p), "group or others"))
    return out


def check_install_rights(r):
    """Luke runs code from his folder (the server, the hook, the channel program): anyone who may change it may run code
    as this user. Only reported; nothing is changed."""
    hits = install_writable_by_others()
    if not hits:
        r.ok("install folder rights", "only you (and administrators) can change Luke's folder")
        return
    fix = ("move Luke under your own user folder, or remove the write right of Users / Authenticated Users on that folder "
           "(icacls <folder> /remove:g \"Authenticated Users\" after making sure your own account keeps full control)" if WIN
           else "chmod go-w on those folders")
    r.warn("install folder rights", "other users of this PC may change: " + "; ".join(f"{p} ({w})" for p, w in hits), fix)


def check_disk(r):
    try:
        free = shutil.disk_usage(HERE).free
    except OSError:
        return
    if free < 2e9:
        r.warn("disk space", f"{free / 1e9:.1f} GB free on Luke's drive: logs and session transcripts need room", "free some space")
    else:
        r.ok("disk space", f"{free / 1e9:.0f} GB free")


def check_timing(r):
    """How long he takes, from the record of turns (median of the last 50 timed ones), when there is one."""
    try:
        import luke_brain
        rows = []
        for ln in luke_brain.TURNS.read_text(encoding="utf-8").splitlines()[-400:]:
            try:
                rows.append(json.loads(ln))
            except ValueError:
                pass
        s = luke_brain.timing_summary([x for x in rows if isinstance(x.get("timing"), dict)][-50:])
    except Exception:  # noqa: BLE001
        return
    if "total" in s:
        parts = ", ".join(f"{k} {v['median'] / 1000:.1f}s" for k, v in s.items() if k != "total")
        r.info("reply time", f"median {s['total']['median'] / 1000:.1f}s from you stopping to his first sound ({parts}; {s['total']['n']} turns)")


def check_update(r):
    try:
        import luke_update
        line, p = luke_update.summary()
    except Exception as e:  # noqa: BLE001
        r.warn("updates", f"the updater could not be read ({type(e).__name__})")
        return
    if p["last"] and not p["last"].get("ok"):
        r.warn("updates", line, "Settings > Updates > Check Now, or run the installer again")
    elif p["error"] and "private" not in p["error"]:
        r.warn("updates", line + "; " + p["error"])
    else:
        r.info("updates", line + (f"; {p['error']}" if p["error"] else ""))


# ---------------------------------------------------------------- the report for a bug (2026-12-19): nothing personal
KEEP_WORDS = {"luke", "claude", "python", "interface", "models", "tools", "windows", "linux", "macos", "server",
              "users", "home", "local", "appdata", "desktop", "documents", "downloads", "program files"}
PERSONAL_KEYS = {"folder", "folders", "cwd", "path", "paths", "dir", "label", "name", "project", "projects", "alias",
                 "aliases", "title", "allowed", "address", "user"}


def _strings(obj, key="", out=None):
    """Strings from Luke's own state files that could name the user's projects or folders."""
    out = out if out is not None else set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str) and (re.match(r"^(?:[A-Za-z]:[\\/]|/|~)", k) or key in ("aliases", "alias")):
                out.add(k)
            _strings(v, str(k).lower(), out)
    elif isinstance(obj, list):
        for v in obj:
            _strings(v, key, out)
    elif isinstance(obj, str):
        if re.match(r"^(?:[A-Za-z]:[\\/]|/[^/\s]|~[\\/])", obj) or key in PERSONAL_KEYS:
            out.add(obj)
    return out


def personal(root=ROOT):
    """(path-like strings, words) that must not leave this PC in a report: home, Luke's folder, user and computer
    names, the name the profile gives, project folders and names from Luke's state files."""
    paths, words = set(), set()
    for p in (Path.home(), root, HERE):
        for s in (str(p), p.as_posix(), str(p).replace("\\", "\\\\")):
            paths.add(s)
    import getpass
    for v in (os.environ.get("USERNAME"), os.environ.get("USER"), os.environ.get("LOGNAME"), Path.home().name,
              os.environ.get("COMPUTERNAME"), P.computer_name()):
        if v:
            words.add(v)
    try:
        words.add(getpass.getuser())
    except Exception:  # noqa: BLE001
        pass
    try:
        prof = S.find_profile()
        if prof:
            text = prof.read_text(encoding="utf-8", errors="replace")
            for ln in text.splitlines():
                if re.search(r"(?i)address|name|call me", ln):
                    words.update(x.strip() for x in re.findall(r"\*\*([^*]{2,60})\*\*", ln))
                    m = re.search(r"(?i)\bname\s*[:=-]\s*(.{2,60})$", ln)
                    if m:
                        words.add(m.group(1).strip(" *._"))
    except Exception:  # noqa: BLE001
        pass
    for f in HERE.glob("*.json"):
        if f.name in ("luke_secrets.json",):
            continue
        try:
            found = _strings(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
        for s in found:
            s = s.strip()
            if len(s) > 300 or len(s) < 3:
                continue
            if re.match(r"^(?:[A-Za-z]:[\\/]|/|~)", s):
                paths.add(s)
                paths.add(s.replace("\\", "/"))
                base = re.split(r"[\\/]", s.rstrip("\\/"))[-1]
                if len(base) >= 3:
                    words.add(base)
            elif len(s) <= 60:
                words.add(s)
    words = {w for w in words if w and len(w) >= 3 and w.lower() not in KEEP_WORDS}
    return paths, words


# --report is pasted into a public issue. Looking for what must not be in it always misses something (a project Luke has no
# record of, a session's own words in a log line), so it works the other way round: it keeps the words Luke himself uses,
# numbers and versions, and leaves the rest out (1.3.1 audit, D1). redact() below still runs, as a second look.
MARK = "<…>"
OWN_SOURCES = ("doctor.py", "setup.py", "luke_platform.py", "luke_update.py", "luke_providers.py", "luke_setup.py", "luke_prefs.py",
               "luke_claude.py", "luke_egress.py", "luke_record.py", "luke_connect.py")
OWN_WORDS = ("folder", "name", "email", "ip", "tailnet", "ok", "fail", "warn", "info", "luke", "claude", "code", "windows", "linux",
             "darwin", "macos", "python", "prep", "amd64", "arm64", "x86", "aarch64")
MORE_ERRORS = ("HTTPError", "URLError", "JSONDecodeError", "TimeoutExpired", "CalledProcessError", "ParseError", "NoSuchProcess",
               "AccessDenied", "SSLError", "SSLCertVerificationError", "gaierror", "IncompleteRead", "RemoteDisconnected",
               "BadStatusLine", "InvalidToken", "UpdateError", "BadZipFile", "WebSocketException", "HTTPException")


@functools.lru_cache(maxsize=1)
def _own():
    """What Luke's own code says: (words in its texts, the names its log lines start with, its file names, error types)."""
    words, prefixes, files = set(OWN_WORDS), {"error", "warning"}, {"python.exe", "pythonw.exe", "python3", "python", "luke_hook.py", "luke_guard.py"}
    errors = {n for n in dir(builtins) if isinstance(getattr(builtins, n), type) and issubclass(getattr(builtins, n), BaseException)}
    errors.update(MORE_ERRORS)
    for f in HERE.glob("*.py"):
        files.add(f.name)
        try:
            src = f.read_text(encoding="utf-8")
        except (OSError, ValueError):
            continue
        prefixes.update(m.lower() for m in re.findall(r"""(?:print|log)\(\s*f?["']([A-Za-z][A-Za-z ']{1,40}):""", src))
        if f.name not in OWN_SOURCES:
            continue
        try:
            tree = ast.parse(src)
        except (SyntaxError, ValueError):
            continue
        docs = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}          # explanations, not what he says
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
                words.update(w.lower() for w in re.findall(r"[^\W_]+", n.value))
    words.update(w.lower() for w in errors)
    words.update(w.lower() for f in files for w in re.findall(r"[^\W_]+", f))
    return words, prefixes, files, errors


def known_only(text):
    """`text` with every word that is not one of Luke's own, nor a short number, replaced by <…>."""
    words = _own()[0]

    def keep(m):
        w = m.group(0)
        return w if w.lower() in words or re.fullmatch(r"v?\d{1,6}[a-zA-Z]{0,2}", w) else MARK
    out = re.sub(r"[^\W_]+", keep, text)
    return re.sub(re.escape(MARK) + r"(?:[\s\\/_.,'’&+-]*" + re.escape(MARK) + ")+", MARK, out)


def log_line(ln):
    """One line of the server's log for the report: when, which part of Luke wrote it and the kind of error; for a
    traceback his own file, line and function. What the line says is left out: it can quote a session, a folder, a name."""
    _, prefixes, files, errors = _own()
    m = re.match(r'\s*File "([^"]*)", line (\d{1,6})(?:, in ([\w.<>]+))?\s*$', ln)
    if m:
        f = re.split(r"[\\/]", m.group(1))[-1]
        mine = f in files
        std = f.endswith(".py") and f[:-3] in getattr(sys, "stdlib_module_names", ())
        return f'  File "{f if mine or std else MARK}", line {m.group(2)}' + (f", in {m.group(3)}" if mine and m.group(3) else "")
    if ln.startswith("Traceback (most recent call last):"):
        return "Traceback (most recent call last):"
    m = re.match(r"(?:\d{4}-\d\d-\d\d[ T])?\d\d:\d\d:\d\d\s+", ln)
    when, rest = (m.group(0), ln[m.end():]) if m else ("", ln)
    m = re.match(r"([A-Za-z][A-Za-z ']{1,40}):\s", rest) or re.match(r"(ERROR|WARNING)\b", rest)
    part = m.group(1) + ": " if m and m.group(1).lower() in prefixes else ""
    kinds = list(dict.fromkeys(e for e in re.findall(r"\b[A-Za-z]\w+\b", rest) if e in errors))
    return " ".join([when + part + MARK, *kinds])


_PATH_END = r"(?:[^|\"'<>*?\r\n,;(]|\([^()\r\n:]*\)(?=[\\/]))*"              # "Tools (x86)\\…" is one folder; " (KeyError…)" is not
_WIN_PATH = r"(?i)(?<![a-z0-9])(?:[a-z]:[\\/]|\\\\[^\s\\|\"'<>]+\\)" + _PATH_END
_POSIX_PATH = r"(?<![\w.<:/~])/(?:home|Users|root|mnt|media|Volumes|srv|opt|data)/" + _PATH_END


def own_names(paths):
    """The file names of Luke's own among `paths`; <…> for any other."""
    names = {re.split(r"[\\/]", p)[-1] for p in paths}
    return ", ".join(sorted(n if n in _own()[2] else MARK for n in names))


def _path_mark(m):
    """A path goes whole, spaces and last part included; only a file name of Luke's own is kept."""
    parts = re.split(r"[\\/]+", m.group(0).strip())
    return "<folder>" + (("\\" if "\\" in m.group(0) else "/") + parts[-1] if parts[-1] in _own()[2] else "")


def redact(text, paths=(), words=()):
    for root in sorted({v for p in (HERE, ROOT) for v in (str(p), p.as_posix(), str(p).replace("\\", "\\\\"))}, key=len, reverse=True):
        text = re.sub(re.escape(root) + r"(?=[\\/\s\"'),;]|$)", "<folder>", text, flags=re.I)      # Luke's own folder: what is in it is his
    for p in sorted(paths, key=len, reverse=True):
        if len(p) >= 3:
            text = re.sub(re.escape(p) + r"(?:[\\/]" + _PATH_END + ")?", "<folder>", text, flags=re.I)
    text = re.sub(_WIN_PATH, _path_mark, text)
    text = re.sub(_POSIX_PATH, _path_mark, text)
    text = re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "<email>", text)
    text = re.sub(r"\b[\w-]+(?:\.[\w-]+)*\.ts\.net\b", "<tailnet>", text, flags=re.I)
    text = re.sub(r"\b(?!127\.0\.0\.1\b)(?!0\.0\.0\.0\b)(?:\d{1,3}\.){3}\d{1,3}\b", "<ip>", text)
    text = re.sub(r"(?i)\b(?:[0-9a-f]{1,4}:){4,7}[0-9a-f]{1,4}\b", "<ip>", text)
    text = re.sub(r"(?i)\b(?:[0-9a-f]{0,4}:){2,6}:[0-9a-f]{1,4}\b", lambda m: m.group(0) if m.group(0) == "::1" else "<ip>", text)
    for w in sorted(words, key=len, reverse=True):
        text = re.sub(r"(?<![\w])" + re.escape(w) + r"(?![\w])", "<name>", text, flags=re.I)
    return text


def report_md(r):
    import platform
    try:
        ver = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        ver = "?"
    lines = ["## LUKE diagnostics", "",
             f"- LUKE {ver}, {'git checkout' if (ROOT / '.git').exists() else 'release install'}",
             f"- {P.SYSTEM} {platform.release()} ({platform.machine()}), Python {platform.python_version()}",
             f"- made {time.strftime('%Y-%m-%d %H:%M')} by `doctor.py --report`; it keeps only Luke's own wording, versions and "
             "counts: what a log line says, names, folders and addresses are left out (<…>)", "",
             "| | check | detail | fix |", "|---|---|---|---|"]
    paths, words = personal()

    def safe(s):
        return known_only(redact(str(s), paths, words))
    for x in r.rows:
        cell = [x["level"], safe(x["what"]), safe(x.get("report", x["detail"])), safe(x["fix"])]
        lines.append("| " + " | ".join(str(c).replace("|", "\\|").replace("\n", " ") for c in cell) + " |")
    for name, n in (("update.log", 12), ("luke-server.log", 60)):
        try:
            tail = (HERE / "logs" / name).read_text(encoding="utf-8", errors="replace").splitlines()[-n:]
        except OSError:
            continue
        if name == "luke-server.log":
            tail = [log_line(ln) for ln in tail if re.search(r"(?i)error|warn|traceback|fail|exception|^\s*File \"", ln)][-20:]
        else:
            tail = [safe(ln) for ln in tail]
        if tail:
            lines += ["", f"<details><summary>{name} (last lines)</summary>", "", "```", *[ln[:300] for ln in tail], "```", "</details>"]
    lines += [safe(ln) for ln in record_md()]
    return redact("\n".join(lines), paths, words) + "\n"


def record_md():
    """The record (1.3): counts only, never a line of it. Actions today / 7 days; requests that left this PC by purpose."""
    try:
        sys.path.insert(0, str(HERE))
        import luke_egress
        import luke_record
        import luke_timeline
        luke_timeline.enable(HERE / "logs" / "timeline.jsonl")       # read only here: nothing is written
        luke_egress.enable(HERE / "logs" / "egress.jsonl")
        c = luke_record.report_counts()
    except Exception as e:  # noqa: BLE001
        return ["", f"Record: couldn't be read ({type(e).__name__})."]

    def by(d):
        return ", ".join(f"{k} {v}" for k, v in sorted(d.items())) or "none"
    return ["", "Record (counts only):", "",
            f"- actions: {c['actions']['today']} today, {c['actions']['7d']} in 7 days",
            f"- requests that left this PC today: {sum(c['sent']['today'].values())} ({by(c['sent']['today'])})",
            f"- in 7 days: {sum(c['sent']['7d'].values())} ({by(c['sent']['7d'])})"]


def main():
    ap = argparse.ArgumentParser(description="Check Luke's health on this PC (read-only).")
    ap.add_argument("--verify", action="store_true", help="compare every model file with its checksum (slow)")
    ap.add_argument("--json", action="store_true", help="print JSON")
    ap.add_argument("--report", action="store_true", help="a Markdown report for a bug report, with personal details taken out")
    ap.add_argument("--fix", action="store_true", help="offer the fixes it can make safely, each only after you type y")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    if a.fix:
        import luke_fix
        sys.exit(luke_fix.cli())
    r = Report()
    t0 = time.time()
    check_python(r)
    check_models(r, a.verify)
    check_profile(r)
    check_tools(r)
    check_provider(r)
    check_platform(r)
    check_running(r)
    check_log(r)
    check_hooks(r)
    check_page(r)
    check_phone(r)
    check_disk(r)
    check_install_rights(r)
    check_timing(r)
    check_update(r)
    fails = sum(x["level"] == "FAIL" for x in r.rows)
    warns = sum(x["level"] == "warn" for x in r.rows)
    if a.report:
        print(report_md(r))
        sys.exit(0)
    if a.json:
        print(json.dumps({"rows": r.rows, "fails": fails, "warnings": warns, "root": str(ROOT)}, indent=1))
    else:
        print(f"Luke doctor — {ROOT}\n")
        for x in r.rows:
            print(f"{x['level']:5} {x['what']}" + (f" — {x['detail']}" if x["detail"] else ""))
            if x["fix"]:
                print(f"      fix: {x['fix']}")
        print(f"\n{'Healthy.' if not fails and not warns else f'{fails} to fix, {warns} to look at.'}  ({time.time() - t0:.1f} s)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
