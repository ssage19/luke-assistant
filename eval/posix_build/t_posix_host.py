"""Luke's session host on Linux and macOS (ptyprocess), for real, with a stand-in program in place of Claude Code.

    python t_posix_host.py

Everything runs in a temporary copy of interface/ with its own port, its own host/ folder and its own HOME, so a Luke
running on this machine is never touched, and nothing is installed or signed in. The stand-in (stand_in_claude.py) is
put on PATH as `claude`; it draws screens shaped like Claude Code's. Checked: the host starts detached (a session of its
own) through luke_term.ensure_host(), its secret is 600 and its folder 700, start / screen reading / send / answer
(wrong signature refused) / resize / ring replay / a flood beyond the ring / bytes that are not UTF-8 / preset flags /
refused folders / stop (graceful at the input box, forced at a prompt) / shutdown. Windows has its own (t_host.py).
"""
import json
import os
import shutil
import socket
import stat
import sys
import tempfile
import time
from pathlib import Path

if os.name == "nt":
    print("skipped: this suite is for Linux and macOS (the Windows host is ConPTY; see eval/sessions_build/tests/t_host.py)")
    print("0 passed, 0 failed")
    sys.exit(0)

HERE = Path(__file__).resolve().parent
IFACE = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists()) / "interface"
ok = bad = 0
T0 = time.time()


def check(c, what, extra=""):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what + ("" if c else f"   [{str(extra)[:600]}]"), flush=True)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


TMP = Path(tempfile.mkdtemp(prefix="luke-posix-host-"))
COPY = TMP / "interface"
COPY.mkdir()
for f in IFACE.glob("*.py"):
    shutil.copy(f, COPY / f.name)
BIN = TMP / "bin"
BIN.mkdir()
claude = BIN / "claude"
claude.write_text(f"#!{sys.executable}\n" + (HERE / "stand_in_claude.py").read_text(encoding="utf-8"), encoding="utf-8")
claude.chmod(0o755)
HOME = TMP / "home"
HOME.mkdir()
# The project lives beside this file (git ignores scratch/), not in the temporary folder: on macOS that is under
# /private/var, a system folder where no session is ever started.
SCRATCH = HERE / "scratch" / f"run-{os.getpid()}"
PROJ = SCRATCH / "Kestrel Forge"
PROJ.mkdir(parents=True)
PORT = free_port()
os.environ.update(LUKE_HOST_PORT=str(PORT), HOME=str(HOME), PATH=f"{BIN}{os.pathsep}{os.environ.get('PATH', '')}")
os.environ.pop("LUKE_NO_HOST", None)
sys.path.insert(0, str(COPY))
import luke_term  # noqa: E402  (the copy: HOST_DIR is TMP/interface/host)

host_pid = None
try:
    # ---------------------------------------------------------------- starting the host
    check(luke_term.HOST_PORT == PORT and str(luke_term.HOST_DIR).startswith(str(TMP)), "the copy uses its own port and folder")
    check(luke_term.host_available(), "the host is available (ptyprocess and pyte found)")
    t = time.time()
    up = luke_term.ensure_host(wait_s=15)
    check(up, f"ensure_host started it ({time.time() - t:.1f} s)")
    hello = luke_term.host_req({"op": "hello"}) or {}
    host_pid = hello.get("pid")
    check(hello.get("ok") and hello.get("claude") is True, "it answers and finds `claude` on PATH", hello)
    check(stat.S_IMODE(os.stat(luke_term.SECRET_FILE).st_mode) == 0o600, "host.secret is readable by this user only (600)",
          oct(os.stat(luke_term.SECRET_FILE).st_mode))
    check(stat.S_IMODE(os.stat(luke_term.HOST_DIR).st_mode) == 0o700, "the host folder is 700", oct(os.stat(luke_term.HOST_DIR).st_mode))
    if host_pid:
        check(os.getsid(host_pid) != os.getsid(0) and os.getsid(host_pid) == host_pid,
              "it runs in a session of its own (start_new_session): a server restart does not end it",
              (os.getsid(host_pid), os.getsid(0)))
    # wrong secret: closed without a word
    s = socket.create_connection(("127.0.0.1", PORT), timeout=3)
    s.sendall(b'{"secret": "nope", "op": "list"}\n')
    s.settimeout(3)
    try:
        got = s.recv(100)
    except OSError:
        got = b""
    s.close()
    check(got == b"", "a request without the secret gets no answer at all", got)

    def req(obj, timeout=10):
        return luke_term.host_req(obj, timeout=timeout) or {}

    def row(hid):
        return next((r for r in req({"op": "list"}).get("sessions", []) if r["id"] == hid), None)

    def wait_state(hid, want, limit=15.0):
        end = time.time() + limit
        r = None
        while time.time() < end:
            r = row(hid)
            if r and r["state"] in want:
                return r
            time.sleep(0.2)
        return r

    def screen_text(hid):
        return "\n".join(req({"op": "screen", "id": hid}).get("lines") or [])

    # ---------------------------------------------------------------- refused starts
    check(not req({"op": "start", "folder": "/etc"}).get("ok"), "a system folder is refused (/etc)")
    check(not req({"op": "start", "folder": "relative/x"}).get("ok"), "a relative folder is refused")
    check(not req({"op": "start", "folder": str(PROJ), "model": "evil; rm -rf"}).get("ok"), "a preset value not on the list is refused")
    check(not req({"op": "start", "folder": str(PROJ), "mode": "resume", "session": "not-an-id"}).get("ok"), "a bad conversation id is refused")

    # ---------------------------------------------------------------- one session, start to finish
    t = time.time()
    r = req({"op": "start", "folder": str(PROJ), "cols": 100, "rows": 30, "model": "haiku", "effort": "low"})
    hid = r.get("id")
    check(r.get("ok") and hid and r.get("pid"), "start: a session in a pseudo-terminal", r)
    st = wait_state(hid, ("input",))
    check(st and st["state"] == "input", f"its screen reads as the input box ({time.time() - t:.1f} s)", screen_text(hid))
    txt = screen_text(hid)
    check("args: --model haiku --effort low" in txt, "the preset's flags were passed, nothing else", txt[:400])
    check(f"cwd: {PROJ.resolve()}" in txt, "it runs in the project's folder")
    check("size 100x30" in txt, "it was given the size asked for (100x30)", txt[-300:])
    end = time.time() + 8
    while time.time() < end and not (row(hid) or {}).get("conv"):
        time.sleep(0.3)
    conv = (row(hid) or {}).get("conv") or ""
    check(len(conv) == 36, "the conversation id is read from ~/.claude/sessions/<pid>.json, as on Windows", row(hid))

    t = time.time()
    r = req({"op": "send", "id": hid, "text": "héllo there ✓"})
    check(r.get("ok"), "send: typed into the input box", r)
    st = wait_state(hid, ("working",), 5)
    check(st and st["state"] == "working", "while it answers, the screen reads as working")
    st = wait_state(hid, ("input",), 8)
    check("You said: héllo there ✓" in screen_text(hid), f"the text arrived whole, bracketed paste and all, non-ASCII intact ({time.time() - t:.1f} s)",
          screen_text(hid)[-400:])

    # a permission prompt
    req({"op": "send", "id": hid, "text": "please write"})
    st = wait_state(hid, ("prompt",), 6)
    p = (st or {}).get("prompt") or {}
    check(st and st["state"] == "prompt" and p.get("sure") and p.get("kind") == "permission" and p.get("command") == "notes.txt",
          "a permission prompt is read with certainty: kind, command and three options", p)
    check(not req({"op": "send", "id": hid, "text": "this must not be typed"}).get("ok"), "send is refused while a prompt is on screen")
    r = req({"op": "answer", "id": hid, "sig": "0000000000000000", "n": 1})
    check(not r.get("ok") and r.get("changed"), "answer with another prompt's signature: nothing is pressed", r)
    check(not (PROJ / "notes.txt").exists(), "... and no file was written")
    r = req({"op": "answer", "id": hid, "sig": p.get("sig"), "n": 1})
    check(r.get("ok") and r.get("cleared"), "answer 1 with the signature it showed: pressed, and the prompt cleared", r)
    check((PROJ / "notes.txt").exists(), "the stand-in wrote its file (the key reached the session)")
    req({"op": "send", "id": hid, "text": "please write"})
    st = wait_state(hid, ("prompt",), 6)
    (PROJ / "notes.txt").unlink(missing_ok=True)
    r = req({"op": "answer", "id": hid, "sig": (st or {}).get("prompt", {}).get("sig"), "n": 3})
    check(r.get("ok") and not (PROJ / "notes.txt").exists() and "Declined" in screen_text(hid), "answer 3 (No): declined, nothing written", r)

    # resize
    r = req({"op": "resize", "id": hid, "cols": 90, "rows": 25})
    time.sleep(0.8)
    lines = req({"op": "screen", "id": hid}).get("lines") or []
    check(r.get("ok") and len(lines) == 25 and "size 90x25" in "\n".join(lines),
          "resize: the program got SIGWINCH with 90x25 and the screen reader is 25 rows", (len(lines), "\n".join(lines)[-200:]))

    # attach: the ring replays what was shown, then output streams
    s = socket.create_connection(("127.0.0.1", PORT), timeout=5)
    s.sendall((json.dumps({"secret": luke_term.secret().decode(), "op": "attach", "id": hid}) + "\n").encode())
    f = s.makefile("rb")
    snap = json.loads(f.readline(8_000_000))
    check(snap.get("t") == "snap" and "You said: héllo there ✓" in snap.get("d", "") and snap.get("cols") == 90,
          "attach: the snapshot replays earlier output (the ring) with the current size", {k: v for k, v in snap.items() if k != "d"})
    req({"op": "send", "id": hid, "text": "streamed"})
    s.settimeout(6)
    seen, end = "", time.time() + 6
    while time.time() < end and "You said: streamed" not in seen:
        try:
            m = json.loads(f.readline(8_000_000) or b"{}")
        except (OSError, ValueError):
            break
        seen += m.get("d", "") if m.get("t") == "o" else ""
    check("You said: streamed" in seen, "attached: new output streams to the tab as it is written")
    s.sendall((json.dumps({"t": "i", "d": "typed by a tab"}) + "\n").encode())
    s.sendall((json.dumps({"t": "i", "d": "\r"}) + "\n").encode())
    s.close()
    wait_state(hid, ("input",), 8)
    time.sleep(1.5)
    check("You said: typed by a tab" in screen_text(hid), "keys from an attached tab reach the program")

    # a flood beyond the ring, and bytes that are not UTF-8
    t = time.time()
    req({"op": "send", "id": hid, "text": "flood"})
    end = time.time() + 30
    while time.time() < end and "flooded" not in screen_text(hid):
        time.sleep(0.3)
    snap = luke_term.host_req({"op": "attach", "id": hid}, timeout=10) or {}
    d = snap.get("d", "")
    check("flooded" in screen_text(hid) and 0 < len(d) <= 512 * 1024 and "flood line 08999" in d and "flood line 00000" not in d,
          f"about 750 KB of output: the ring keeps the last 512 KB, the screen keeps up ({time.time() - t:.1f} s)", (len(d), d[:80]))
    # (The replay may begin inside the first line it keeps; xterm.js and pyte take that as on Windows.)
    check(d.rstrip().endswith("? for shortcuts"), "the replay ends with what is on screen now", repr(d[-60:]))
    req({"op": "send", "id": hid, "text": "badbytes"})
    time.sleep(1.5)
    r = row(hid)
    check(r and r["alive"] and "bad bytes sent" in screen_text(hid), "bytes that are not UTF-8 are replaced, and the reader carries on", r)

    # stop at the input box: /exit, graceful
    wait_state(hid, ("input",), 5)
    pid = (row(hid) or {}).get("pid")
    r = req({"op": "stop", "id": hid}, timeout=15)
    check(r.get("ok") and r.get("graceful"), "stop at the input box: ended with /exit", r)
    r = row(hid)
    check(r and not r["alive"] and (r.get("exit") or {}).get("code") == 0, "its exit code 0 is reported", r)
    try:
        os.kill(pid, 0)
        gone = False
    except ProcessLookupError:
        gone = True
    except PermissionError:
        gone = False
    check(gone, "the process is gone")
    check(req({"op": "forget", "id": hid}).get("ok") and row(hid) is None, "an ended session can be taken off the list")

    # stop at a prompt: forced
    r = req({"op": "start", "folder": str(PROJ)})
    h2 = r.get("id")
    wait_state(h2, ("input",))
    req({"op": "send", "id": h2, "text": "please write"})
    wait_state(h2, ("prompt",), 6)
    pid2 = (row(h2) or {}).get("pid")
    t = time.time()
    r = req({"op": "stop", "id": h2}, timeout=15)
    time.sleep(0.5)
    try:
        os.kill(pid2, 0)
        gone = False
    except ProcessLookupError:
        gone = True
    check(r.get("ok") and not r.get("graceful") and gone, f"stop at a prompt: ended by force, nothing pressed ({time.time() - t:.1f} s)", r)
    check(not (PROJ / "notes.txt").exists(), "... and the prompt was not answered")

    # shutdown: refused with a live session, done with force
    r = req({"op": "start", "folder": str(PROJ)})
    h3 = r.get("id")
    wait_state(h3, ("input",))
    check(not req({"op": "shutdown"}).get("ok"), "shutdown is refused while a session runs")
    check(req({"op": "shutdown", "force": True}, timeout=15).get("ok"), "shutdown with force ends the sessions and the host")
    time.sleep(1.5)
    check(not luke_term.host_req({"op": "hello"}, timeout=2), "the host is gone")
    saved = json.loads((luke_term.HOST_DIR / "sessions.json").read_text(encoding="utf-8"))
    check(saved.get("sessions") is not None, "what was open is saved for the next host (sessions.json)")
    host_pid = None
finally:
    if host_pid:
        try:
            os.kill(host_pid, 9)
        except OSError:
            pass
    shutil.rmtree(TMP, ignore_errors=True)
    shutil.rmtree(SCRATCH, ignore_errors=True)
print(f"\n{ok} passed, {bad} failed  ({time.time() - T0:.1f} s)")
sys.exit(1 if bad else 0)
