"""LUKE's session host: the long-lived process that owns the terminals of the Claude Code sessions shown in Luke's window.

Luke's server (luke_server.py, port 8750) starts this once and then only talks to it, so restarting or updating the
server, or closing Luke's window, never ends a session. Each session runs in a pseudo-terminal (on Windows a
ConPTY through pywinpty; on Linux and macOS a pty through ptyprocess: pty_class()); its screen is kept as text (pyte)
so the server can tell when Claude Code is asking something.

Locked down:
  * listens on 127.0.0.1 only (LUKE_HOST_PORT, default 8751) and answers only connections from 127.0.0.1;
  * the first line of every connection must carry the secret in interface\\host\\host.secret (a file only this
    Windows user can read); anything else is closed without a word;
  * it starts one program only: Claude Code's own claude.exe, with no arguments but `--resume <id>` and
    `--fork-session` (ids checked) and a project's preset: `--model`, `--effort`, `--permission-mode`, each only with a
    value from a fixed list (PRESET_FLAGS), in a folder that exists. There is no way to start a shell or anything else.
    A preset's starting prompt is never an argument: it is typed into the input box of a new conversation once that
    box is on screen (as `send` would), and only within START_PROMPT_S of the start.
  * it never answers a prompt by itself: `answer` presses an option's number only when asked, and only when the
    prompt on screen still has the signature the caller saw.

Protocol: newline-delimited JSON. First line {"secret", "op", ...}.
  op "hello" | "list" | "start" | "send" | "answer" | "resize" | "stop" | "forget" | "shutdown" -> one reply line.
  op "attach" {id, cols, rows}: replies {"t":"snap"...}, then streams {"t":"o","d"} lines and reads {"t":"i","d"} /
     {"t":"r","c","r"} lines until either side closes.
  op "watch": replies {"t":"state", ...} now and on every change of any session's state.
"""
import hmac
import json
import os
import re
import shutil
import socketserver
import sys
import threading
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import luke_platform  # noqa: E402
import luke_screen  # noqa: E402

HOST_DIR = HERE / "host"
SECRET_FILE = HOST_DIR / "host.secret"
STATE_FILE = HOST_DIR / "sessions.json"
INFO_FILE = HOST_DIR / "host.json"
LOG_FILE = HOST_DIR / "host.log"
PORT = int(os.environ.get("LUKE_HOST_PORT") or 8751)
VERSION = 2
RING_BYTES = 512 * 1024           # what a tab that (re)connects is shown again; older output is gone
MAX_LINE = 1_000_000
IDLE_EXIT_S = 1800                # no session alive and nobody connected for this long: the host ends itself
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
ID_RE = re.compile(r"^[0-9a-f]{12}$")
NO_SESSION_IN = luke_platform.NO_SESSION_IN_WINDOWS if luke_platform.WINDOWS else luke_platform.NO_SESSION_IN_POSIX
# The only flags a preset can add, each with the only values it may take (see luke_presets.py; `claude --help`, 2.1.322).
PRESET_FLAGS = (("model", "--model", ("haiku", "sonnet", "opus", "fable")),
                ("effort", "--effort", ("low", "medium", "high", "xhigh", "max")),
                ("permission_mode", "--permission-mode", ("default", "auto", "plan", "acceptEdits")))
START_PROMPT_S = 300
START_PROMPT_MAX = 1500
INHERITED_FROM_CLAUDE = {"CLAUDECODE", "CLAUDE_CODE_CHILD_SESSION", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_EXECPATH",
                         "CLAUDE_CODE_MESSAGING_SOCKET", "CLAUDE_CODE_MESSAGING_TOKEN", "CLAUDE_CODE_SESSION_ATTENDED",
                         "CLAUDE_CODE_SESSION_ID", "CLAUDE_EFFORT", "CLAUDE_PID", "LUKE_START_TAG", "LUKE_LAUNCHER",
                         "LUKE_WINDOW_TITLE", "LUKE_HOST_PORT", "LUKE_NO_LINK"}

T0 = time.time()
_LOCK = threading.RLock()
_SESS = {}                         # id -> Session
_WATCH = []                        # watcher connections (wfile, lock)
_SEQ = [0]
_WAKE = threading.Event()
_LAST_CLIENT = [time.time()]


def log(line):
    try:
        HOST_DIR.mkdir(exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + line + "\n")
    except OSError:
        pass


def claude_exe():
    """Claude Code's own program, and nothing else. Windows: claude.exe, found beside the npm `claude` launcher or on
    PATH. Linux and macOS: the `claude` on PATH (the native installer's binary, or npm's launcher script)."""
    if not luke_platform.WINDOWS:
        w = shutil.which("claude")
        if w and Path(w).name == "claude" and os.path.isfile(w) and os.access(w, os.X_OK):
            return os.path.abspath(w)
        return ""
    cands = []
    w = shutil.which("claude.exe")
    if w:
        cands.append(Path(w))
    for name in ("claude.cmd", "claude"):
        w = shutil.which(name)
        if w:
            cands.append(Path(w).parent / "node_modules" / "@anthropic-ai" / "claude-code" / "bin" / "claude.exe")
    for c in cands:
        try:
            if c.name.lower() == "claude.exe" and c.is_file():
                return str(c.resolve())
        except OSError:
            continue
    return ""


def folder_ok(folder):
    """(ok, resolved path or why not). Absolute, existing, a folder, not a drive root, not Windows' own folders."""
    if not isinstance(folder, str) or not folder.strip() or not Path(folder.strip()).is_absolute():
        return False, "no folder was named"
    try:
        p = Path(folder.strip()).resolve(strict=True)
    except OSError:
        return False, "that folder does not exist"
    if not p.is_dir():
        return False, "that is not a folder"
    if luke_platform.refuse_session_in(p):
        return False, "no session is started there"
    return True, str(p)


def pty_class():
    """The pseudo-terminal class: pywinpty's PtyProcess (a Windows ConPTY) or, on Linux and macOS, ptyprocess's
    PtyProcessUnicode. Both offer spawn(argv, cwd, env, dimensions=(rows, cols)), read(n) -> str (EOFError at the
    end), write(str), setwinsize(rows, cols), isalive(), exitstatus, terminate(force), pid."""
    if luke_platform.WINDOWS:
        from winpty import PtyProcess
        return PtyProcess
    from ptyprocess import PtyProcessUnicode

    class PosixPty(PtyProcessUnicode):
        # ptyprocess decodes strictly by default: one stray byte from the program would end the reader. Replace it.
        def __init__(self, pid, fd, encoding="utf-8", codec_errors="replace"):
            super().__init__(pid, fd, encoding=encoding, codec_errors=codec_errors)
    return PosixPty


def new_screen(cols, rows):
    """The text screen a session's output is drawn on. pyte stops drawing at a character that takes no room (a Hindi or
    Thai vowel sign, an emoji's selector) and drops the rest of that piece of text: here such a mark joins the character
    before it and any other one is left out, so what follows it in a command is still there to be read."""
    import unicodedata

    import pyte
    from wcwidth import wcwidth

    class Screen(pyte.Screen):
        def draw(self, data):
            if data.isascii():
                return super().draw(data)
            run = ""
            for ch in data:
                if wcwidth(ch) > 0 or unicodedata.combining(ch):
                    run += ch
                    continue
                if run:
                    super().draw(run)
                    run = ""
                x, line = self.cursor.x - 1, self.buffer[self.cursor.y]
                if x > 0 and not line[x].data:            # the second half of a wide character
                    x -= 1
                if x >= 0 and wcwidth(ch) == 0 and unicodedata.category(ch).startswith("M"):
                    line[x] = line[x]._replace(data=line[x].data + ch)
            if run:
                super().draw(run)
    return Screen(cols, rows)


class Session:
    def __init__(self, sid, folder, mode, conv, cols, rows):
        import pyte
        self.id, self.folder, self.mode = sid, folder, mode
        self.name = Path(folder).name or folder
        self.conv = conv                          # the conversation id, when known
        self.cols, self.rows = cols, rows
        self.started = time.time()
        self.exit = None
        self.proc = None
        self.pid = 0
        self.ring = []                            # output chunks (str), at most RING_BYTES in all
        self.ring_n = 0
        self.screen = new_screen(cols, rows)
        self.stream = pyte.Stream(self.screen)
        self.lock = threading.RLock()
        self.clients = []                         # attached connections: Client
        self.last_out = 0.0
        self.dirty = False
        self.state, self.prompt = "starting", None
        self.conv_checked = 0.0
        self.lost = False
        self.preset = {}                          # the flags it was started with (from PRESET_FLAGS only)
        self.first = ""                           # a starting prompt still to be typed (a new conversation only)
        self.first_done = False
        self.usage = None                         # what its screen says about the usage limit (luke_screen.usage)

    # -- what the server is told
    def row(self):
        return {"id": self.id, "folder": self.folder, "name": self.name, "mode": self.mode, "conv": self.conv,
                "pid": self.pid, "started": round(self.started, 1), "exit": self.exit, "alive": self.exit is None,
                "state": self.state if self.exit is None else "exited", "prompt": self.prompt if self.exit is None else None,
                "last_out": round(self.last_out, 1), "cols": self.cols, "rows": self.rows, "attached": len(self.clients),
                "lost": self.lost, "preset": dict(self.preset, prompt=bool(self.first or self.first_done)),
                "first_typed": self.first_done, "usage": self.usage if self.exit is None else None}

    def snapshot(self):
        with self.lock:
            text = "".join(self.ring)
        if self.ring_n >= RING_BYTES:
            cut = text.find("\n")
            text = text[cut + 1:] if 0 <= cut < 4096 else text
        return text

    def feed(self, data):
        with self.lock:
            self.ring.append(data)
            self.ring_n += len(data)
            while self.ring_n > RING_BYTES and len(self.ring) > 1:
                self.ring_n -= len(self.ring[0])
                self.ring.pop(0)
            try:
                self.stream.feed(data)
            except Exception as e:  # noqa: BLE001
                log(f"{self.name}: the screen reader skipped some output ({type(e).__name__})")
            self.last_out = time.time()
            self.dirty = True
            clients = list(self.clients)
        for c in clients:
            c.put(data)
        _WAKE.set()

    def look(self):
        with self.lock:
            if not self.dirty:
                return False
            self.dirty = False
            lines = list(self.screen.display)
        res = luke_screen.classify(lines)
        st, pr = res["state"], res["prompt"]
        changed = st != self.state or (pr or {}).get("sig") != (self.prompt or {}).get("sig") or bool((pr or {}).get("sure")) != bool((self.prompt or {}).get("sure"))
        self.state, self.prompt = st, pr
        try:
            u = luke_screen.usage(lines)
        except Exception:  # noqa: BLE001
            u = None
        if u != self.usage:
            self.usage = u
            changed = True
        return changed

    def type_first(self):
        """The preset's starting prompt, typed once the input box shows (never at a prompt, never after START_PROMPT_S)."""
        if not self.first or self.exit is not None:
            return False
        if time.time() - self.started > START_PROMPT_S:
            log(f"{self.name}: the starting prompt was not typed (the input box did not come up in time)")
            self.first = ""
            return True
        if self.state != "input":
            return False
        text, self.first = luke_screen.clean_typed(self.first).strip(), ""
        if not text or luke_screen.command_like(text):
            log(f"{self.name}: the starting prompt was not typed (empty, or it begins with ! or a command)")
            return True
        ok = self.write("\x1b[200~" + text + "\x1b[201~")
        time.sleep(0.15)
        ok = ok and self.write("\r")
        self.first_done = bool(ok)
        log(f"{self.name}: typed the preset's starting prompt ({len(text)} characters)")
        return True

    def lines(self):
        with self.lock:
            return list(self.screen.display)

    def write(self, data):
        if self.exit is not None or not self.proc:
            return False
        try:
            self.proc.write(data)
            return True
        except Exception as e:  # noqa: BLE001
            log(f"{self.name}: could not write ({type(e).__name__})")
            return False

    def resize(self, cols, rows):
        cols, rows = max(20, min(int(cols), 400)), max(5, min(int(rows), 200))
        if (cols, rows) == (self.cols, self.rows):
            return
        with self.lock:
            self.cols, self.rows = cols, rows
            try:
                self.screen.resize(rows, cols)
            except Exception:  # noqa: BLE001
                pass
            self.dirty = True
        try:
            if self.proc and self.exit is None:
                self.proc.setwinsize(rows, cols)
        except Exception as e:  # noqa: BLE001
            log(f"{self.name}: resize failed ({type(e).__name__})")

    def check_conv(self, force=False):
        """Which conversation the process has open, from Claude Code's own ~/.claude/sessions/<pid>.json."""
        now = time.time()
        young = now - self.started < 120
        if not self.pid or self.exit is not None or (not force and now - self.conv_checked < (3 if (young or not self.conv) else 20)):
            return False
        self.conv_checked = now
        f = Path.home() / ".claude" / "sessions" / f"{int(self.pid)}.json"
        try:
            if f.stat().st_size > 65536:
                return False
            row = json.loads(f.read_text(encoding="utf-8", errors="ignore"))
        except (OSError, ValueError):
            return False
        sid = str((row or {}).get("sessionId") or "").lower()
        if UUID_RE.match(sid) and sid != (self.conv or "").lower():
            self.conv = sid
            return True
        return False


class Client:
    """One attached tab: a queue of output, written by its own thread."""
    def __init__(self, wfile):
        self.wfile = wfile
        self.q = []
        self.cv = threading.Condition()
        self.closed = False

    def put(self, data):
        with self.cv:
            self.q.append(data)
            self.cv.notify()

    def close(self):
        with self.cv:
            self.closed = True
            self.cv.notify()

    def pump(self):
        while True:
            with self.cv:
                while not self.q and not self.closed:
                    self.cv.wait(5)
                if self.closed and not self.q:
                    return
                items, self.q = self.q, []
            text = []
            for it in items + [None]:
                if isinstance(it, str):
                    text.append(it)
                    continue
                if text and not send_line(self.wfile, {"t": "o", "d": "".join(text)}):
                    self.closed = True
                    return
                text = []
                if isinstance(it, dict) and not send_line(self.wfile, it):
                    self.closed = True
                    return


def send_line(wfile, obj, lock=None):
    data = (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")
    try:
        if lock:
            with lock:
                wfile.write(data); wfile.flush()
        else:
            wfile.write(data); wfile.flush()
        return True
    except (OSError, ValueError):
        return False


def bump():
    with _LOCK:
        _SEQ[0] += 1
    save_state()
    state = state_msg()
    dead = []
    for w in list(_WATCH):
        if not send_line(w[0], state, w[1]):
            dead.append(w)
    for w in dead:
        try:
            _WATCH.remove(w)
        except ValueError:
            pass


def state_msg():
    with _LOCK:
        rows = [s.row() for s in _SESS.values()]
    return {"t": "state", "seq": _SEQ[0], "host": {"pid": os.getpid(), "started": round(T0, 1), "version": VERSION},
            "sessions": sorted(rows, key=lambda r: r["started"])}


def save_state():
    """What was open, so that after a restart of the host each conversation can be offered again by its id."""
    try:
        HOST_DIR.mkdir(exist_ok=True)
        with _LOCK:
            rows = [{"id": s.id, "folder": s.folder, "name": s.name, "conv": s.conv, "mode": s.mode, "pid": s.pid,
                     "started": s.started, "alive": s.exit is None and not s.lost} for s in _SESS.values()]
        tmp = STATE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"host_pid": os.getpid(), "sessions": rows}, indent=1), encoding="utf-8")
        os.replace(tmp, STATE_FILE)
    except OSError:
        pass


def load_lost():
    """Sessions the previous host had open when it ended: shown as ended, with their conversation id to resume."""
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    for r in (data or {}).get("sessions") or []:
        try:
            if not r.get("alive") or not ID_RE.match(str(r.get("id"))):
                continue
            s = Session(r["id"], str(r["folder"]), str(r.get("mode") or "new"), str(r.get("conv") or ""), 100, 30)
            s.started = float(r.get("started") or time.time())
            s.pid = int(r.get("pid") or 0)
            s.exit = {"code": None, "t": round(time.time(), 1), "lost": True}
            s.lost = True
            _SESS[s.id] = s
            log(f"{s.name}: was open when the previous session host ended; offered again by id {s.conv[:8] or '(unknown)'}")
        except (TypeError, ValueError, KeyError):
            continue


def kill_tree(pid):
    try:
        import psutil
        p = psutil.Process(int(pid))
        kids = p.children(recursive=True)
        for k in kids:
            try:
                k.kill()
            except Exception:  # noqa: BLE001
                pass
        p.kill()
    except Exception:  # noqa: BLE001
        pass


def start(req):
    PtyProcess = pty_class()
    ok, folder = folder_ok(req.get("folder"))
    if not ok:
        return {"ok": False, "error": folder}
    mode = str(req.get("mode") or "new")
    conv = str(req.get("session") or "").lower()
    args = []
    if mode in ("resume", "fork"):
        if not UUID_RE.match(conv):
            return {"ok": False, "error": "that conversation id is not valid"}
        args = ["--resume", conv] + (["--fork-session"] if mode == "fork" else [])
    elif mode != "new":
        return {"ok": False, "error": "unknown mode"}
    preset = {}
    for field, flag, allowed in PRESET_FLAGS:
        v = req.get(field)
        if v in (None, ""):
            continue
        if not isinstance(v, str) or v not in allowed:
            return {"ok": False, "error": f"{field} is not one Luke may pass"}
        preset[field] = v
        args += [flag, v]
    first = req.get("prompt")
    if first is not None and not isinstance(first, str):
        return {"ok": False, "error": "the starting prompt must be text"}
    first = "".join(ch for ch in (first or "").replace("\r\n", "\n").replace("\r", "\n") if ch in "\n\t" or ord(ch) >= 32 and ord(ch) != 127).strip()[:START_PROMPT_MAX]
    exe = claude_exe()
    if not exe:
        return {"ok": False, "error": "Claude Code is not installed where I can find it"}
    try:
        cols, rows = max(40, min(int(req.get("cols") or 120), 400)), max(10, min(int(req.get("rows") or 34), 200))
    except (TypeError, ValueError):
        cols, rows = 120, 34
    env = {k: v for k, v in os.environ.items() if k.upper() not in INHERITED_FROM_CLAUDE}
    env["TERM"] = "xterm-256color"
    env["COLORTERM"] = "truecolor"
    sid = uuid.uuid4().hex[:12]
    s = Session(sid, folder, mode, conv if mode == "resume" else "", cols, rows)
    s.preset = preset
    s.first = first if mode == "new" else ""
    try:
        s.proc = PtyProcess.spawn([exe] + args, cwd=folder, env=env, dimensions=(rows, cols))
    except Exception as e:  # noqa: BLE001
        log(f"could not start Claude Code in {folder}: {type(e).__name__}: {e}")
        return {"ok": False, "error": "Claude Code would not start"}
    s.pid = int(s.proc.pid or 0)
    with _LOCK:
        _SESS[sid] = s
    threading.Thread(target=reader, args=(s,), name="luke-host-read-" + sid, daemon=True).start()
    how = {"resume": f"reopening {conv[:8]}", "fork": f"a copy of {conv[:8]}"}.get(mode, "a new conversation")
    pre = " ".join(args[2 if mode == "resume" else 3 if mode == "fork" else 0:])
    log(f"{s.name}: started Claude Code ({how}){' with ' + pre if pre else ''}{', a starting prompt to type' if s.first else ''}, pid {s.pid}, in {folder}")
    bump()
    return {"ok": True, "id": sid, "pid": s.pid, "session": s.row()}


def reader(s):
    while True:
        try:
            data = s.proc.read(65536)
        except EOFError:
            break
        except Exception as e:  # noqa: BLE001
            log(f"{s.name}: read stopped ({type(e).__name__})")
            break
        if data:
            s.feed(data)
        elif not s.proc.isalive():
            break
    code = None
    for _ in range(20):
        try:
            if not s.proc.isalive():
                code = s.proc.exitstatus
                break
        except Exception:  # noqa: BLE001
            break
        time.sleep(0.1)
    s.exit = {"code": code, "t": round(time.time(), 1)}
    log(f"{s.name}: Claude Code ended (exit {code}) after {round(time.time() - s.started)} s")
    for c in list(s.clients):
        c.put({"t": "x", "code": code})
    bump()


def looker():
    """Reads the screens that changed, at most five times a second, and tells the watchers when a state changed.
    Waits on an event: nothing runs while no terminal writes anything."""
    while True:
        _WAKE.wait(20)
        _WAKE.clear()
        time.sleep(0.2)
        changed = False
        with _LOCK:
            items = list(_SESS.values())
        for s in items:
            if s.exit is None:
                try:
                    changed = s.look() or changed
                    changed = s.check_conv() or changed
                    changed = s.type_first() or changed
                except Exception as e:  # noqa: BLE001
                    log(f"{s.name}: screen check failed ({type(e).__name__}: {e})")
        if changed:
            bump()
        alive = any(s.exit is None for s in items)
        if not alive and not _WATCH and time.time() - _LAST_CLIENT[0] > IDLE_EXIT_S:
            log("no sessions and nobody connected for 30 minutes: the session host ends")
            os._exit(0)


def find(sid):
    with _LOCK:
        return _SESS.get(str(sid or ""))


def send_text(req):
    """Type a message into a session's input box and press Enter. Refused while a prompt is on screen (a key press
    there could answer it) or when the screen is not one this module recognises."""
    s = find(req.get("id"))
    text = luke_screen.clean_typed(req.get("text")).strip()     # no ESC: it could end the paste below (2026-12-19)
    if not s or s.exit is not None:
        return {"ok": False, "error": "that session is not running"}
    if not text:
        return {"ok": False, "error": "there is nothing to send"}
    why = "" if req.get("command_ok") is True else luke_screen.command_like(text)
    if why:
        return {"ok": False, "error": why}
    s.dirty = True
    s.look()
    if s.state == "prompt":
        return {"ok": False, "error": "it is showing a prompt that needs your answer first", "state": s.state}
    if s.state not in ("input", "working"):
        return {"ok": False, "error": "its screen is not at the input box", "state": s.state}
    text = text.replace("\r\n", "\n").replace("\r", "\n")[:8000]
    ok = s.write("\x1b[200~" + text + "\x1b[201~")
    time.sleep(0.15)
    ok = ok and s.write("\r")
    log(f"{s.name}: typed a message ({len(text)} characters)")
    return {"ok": bool(ok)}


def answer(req):
    """Press the number of one option of the prompt on screen, only if it is still the prompt the caller saw."""
    s = find(req.get("id"))
    if not s or s.exit is not None:
        return {"ok": False, "error": "that session is not running"}
    s.dirty = True
    s.look()
    p = s.prompt
    if s.state != "prompt" or not p:
        return {"ok": False, "error": "there is no prompt on its screen now", "gone": True}
    if not p.get("sure"):
        return {"ok": False, "error": "I can't read that prompt with certainty"}
    if str(req.get("sig") or "") != p.get("sig"):
        return {"ok": False, "error": "the prompt on its screen has changed", "changed": True}
    try:
        n = int(req.get("n"))
    except (TypeError, ValueError):
        return {"ok": False, "error": "no option was chosen"}
    opt = next((o for o in p["options"] if o["n"] == n), None)
    if not opt:
        return {"ok": False, "error": "that option is not on the prompt"}
    s.write(str(n))
    log(f"{s.name}: pressed {n} ({opt['text'][:60]}) at its prompt, as asked")
    end = time.time() + 2.5
    while time.time() < end:
        time.sleep(0.15)
        s.dirty = True
        s.look()
        if s.state != "prompt" or (s.prompt or {}).get("sig") != p["sig"]:
            bump()
            return {"ok": True, "cleared": True, "option": opt}
    return {"ok": True, "cleared": False, "option": opt}


def stop(req):
    s = find(req.get("id"))
    if not s:
        return {"ok": False, "error": "no such session"}
    if s.exit is None and s.pid:
        # At the input box Claude Code is asked to end itself (/exit), so it closes its conversation and reports
        # SessionEnd like any window would; anything else, or no exit within six seconds, is ended by force.
        s.dirty = True
        s.look()
        if s.state == "input" and s.write("/exit") and (time.sleep(0.2) or True) and s.write("\r"):
            end = time.time() + 6
            while s.exit is None and time.time() < end:
                time.sleep(0.2)
            if s.exit is not None:
                log(f"{s.name}: ended with /exit on request (pid {s.pid})")
                return {"ok": True, "graceful": True}
        kill_tree(s.pid)
        try:
            s.proc.terminate(force=True)
        except Exception:  # noqa: BLE001
            pass
        log(f"{s.name}: closed on request (pid {s.pid})")
    return {"ok": True}


def forget(req):
    with _LOCK:
        s = _SESS.get(str(req.get("id") or ""))
        if not s or s.exit is None:
            return {"ok": False, "error": "only an ended session can be taken off the list"}
        del _SESS[s.id]
    bump()
    return {"ok": True}


def screen(req):
    s = find(req.get("id"))
    if not s:
        return {"ok": False, "error": "no such session"}
    return {"ok": True, "lines": [ln.rstrip() for ln in s.lines()], "state": s.state, "prompt": s.prompt}


class Handler(socketserver.StreamRequestHandler):
    timeout = None

    def handle(self):
        if self.client_address[0] != "127.0.0.1":
            return
        self.connection.settimeout(5)
        try:
            first = self.rfile.readline(MAX_LINE)
            req = json.loads(first.decode("utf-8"))
        except (OSError, ValueError, UnicodeDecodeError):
            return
        if not isinstance(req, dict) or not hmac.compare_digest(str(req.get("secret") or "").encode(), SECRET):
            log(f"refused a connection without the secret from {self.client_address[0]}")
            return
        self.connection.settimeout(None)
        _LAST_CLIENT[0] = time.time()
        op = req.get("op")
        if op == "attach":
            return self.attach(req)
        if op == "watch":
            lock = threading.Lock()
            w = (self.wfile, lock)
            _WATCH.append(w)
            send_line(self.wfile, state_msg(), lock)
            try:
                while self.rfile.readline(1024):     # the server never writes here; EOF when it goes
                    pass
            except OSError:
                pass
            try:
                _WATCH.remove(w)
            except ValueError:
                pass
            _LAST_CLIENT[0] = time.time()
            return
        fn = {"hello": lambda r: {"ok": True, "version": VERSION, "pid": os.getpid(), "started": round(T0, 1),
                                  "claude": bool(claude_exe())},
              "list": lambda r: dict(state_msg(), ok=True), "start": start, "send": send_text, "answer": answer,
              "resize": lambda r: self.resize(r), "stop": stop, "forget": forget, "screen": screen,
              "shutdown": self.shutdown}.get(op)
        if not fn:
            send_line(self.wfile, {"ok": False, "error": "unknown request"})
            return
        try:
            res = fn(req)
        except Exception as e:  # noqa: BLE001
            log(f"{op}: {type(e).__name__}: {e}")
            res = {"ok": False, "error": "the session host could not do that"}
        send_line(self.wfile, res)

    def resize(self, r):
        s = find(r.get("id"))
        if not s:
            return {"ok": False}
        s.resize(r.get("cols") or s.cols, r.get("rows") or s.rows)
        return {"ok": True}

    def shutdown(self, r):
        alive = [s for s in _SESS.values() if s.exit is None]
        if alive and not r.get("force"):
            return {"ok": False, "error": f"{len(alive)} sessions are running"}
        for s in alive:
            stop({"id": s.id})
        save_state()
        log("ended on request")
        threading.Timer(0.3, lambda: os._exit(0)).start()
        return {"ok": True}

    def attach(self, req):
        s = find(req.get("id"))
        if not s:
            send_line(self.wfile, {"t": "err", "error": "no such session"})
            return
        try:
            if req.get("cols") and req.get("rows"):
                s.resize(req["cols"], req["rows"])
        except (TypeError, ValueError):
            pass
        c = Client(self.wfile)
        snap = s.snapshot()
        send_line(self.wfile, {"t": "snap", "d": snap, "cols": s.cols, "rows": s.rows, "exit": s.exit, "name": s.name})
        with s.lock:
            s.clients.append(c)
        pump = threading.Thread(target=c.pump, daemon=True)
        pump.start()
        try:
            while True:
                line = self.rfile.readline(MAX_LINE)
                if not line:
                    break
                try:
                    m = json.loads(line.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    continue
                if m.get("t") == "i" and isinstance(m.get("d"), str):
                    s.write(m["d"][:65536])
                elif m.get("t") == "r":
                    try:
                        s.resize(m.get("c"), m.get("r"))
                    except (TypeError, ValueError):
                        pass
        except OSError:
            pass
        with s.lock:
            if c in s.clients:
                s.clients.remove(c)
        c.close()
        _LAST_CLIENT[0] = time.time()


class Server(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = False


def main():
    global SECRET
    if sys.stdout is None or sys.stderr is None:
        HOST_DIR.mkdir(exist_ok=True)
        sys.stdout = sys.stderr = open(HOST_DIR / "host-stderr.log", "a", encoding="utf-8", buffering=1)
    try:
        SECRET = SECRET_FILE.read_text(encoding="ascii").strip().encode()
    except OSError:
        log("no secret file: the session host does not start")
        return 2
    if len(SECRET) < 32:
        log("the secret is too short: the session host does not start")
        return 2
    try:
        srv = Server(("127.0.0.1", PORT), Handler)
    except OSError as e:
        log(f"port {PORT} is taken ({e}); another session host is probably running")
        return 3
    load_lost()
    try:
        INFO_FILE.write_text(json.dumps({"pid": os.getpid(), "port": PORT, "started": T0, "version": VERSION}), encoding="utf-8")
    except OSError:
        pass
    log(f"--- session host started, pid {os.getpid()}, 127.0.0.1:{PORT}, claude at {claude_exe() or '(not found)'}")
    threading.Thread(target=looker, name="luke-host-look", daemon=True).start()
    srv.serve_forever()
    return 0


SECRET = b""

if __name__ == "__main__":
    sys.exit(main() or 0)
