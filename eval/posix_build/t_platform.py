"""What differs between Windows, Linux and macOS, checked on whichever of them runs this (offline; nothing real is
installed, started or stopped: every settings file, server and program here is a stand-in in a temporary folder).

    python t_platform.py

  1. luke_platform: owner-only files and folders, notification commands (text never through a shell), system folders
  2. install_session_events.py: entries per system, round trip, refusals, backup, and the entry really runs the hook
     (Windows: the same entries as install_session_events.ps1, and each recognises what the other wrote)
  3. install_away_guard.py: the entry, and the guard it runs
  4. luke_power: what keeps the machine awake on Linux and macOS, and Wake-on-LAN info without a crash
  5. luke_ctl: stopping by port (only Luke's own program), status
  6. luke_files: whole homes, system folders and a home's private folders on Linux and macOS
  7. luke_autolink.sh in bash (and zsh, when installed)
"""
import http.server
import json
import os
import shlex
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass
import luke_platform as P  # noqa: E402

WIN = os.name == "nt"
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
ok = bad = 0


def check(c, what, extra=""):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what + ("" if c else f"   [{str(extra)[:700]}]"), flush=True)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


TMP = Path(tempfile.mkdtemp(prefix="luke-platform-"))
try:
    # ------------------------------------------------------------------------------------------ 1. luke_platform
    print(f"== 1. luke_platform ({P.SYSTEM})")
    f = TMP / "secret.txt"
    f.write_text("x", encoding="ascii")
    d = TMP / "private"
    d.mkdir()
    check(P.restrict(f) and P.restrict(d), "restrict() reports success on a file and a folder")
    if not WIN:
        check(stat.S_IMODE(f.stat().st_mode) == 0o600 and stat.S_IMODE(d.stat().st_mode) == 0o700, "file 600, folder 700",
              (oct(f.stat().st_mode), oct(d.stat().st_mode)))
    vp = P.venv_python(TMP / "venv")
    check(vp == (TMP / "venv" / "Scripts" / "python.exe" if WIN else TMP / "venv" / "bin" / "python"), "venv_python() per system", vp)
    (TMP / "venv").mkdir()
    (TMP / "venv" / "pyvenv.cfg").write_text(f"home = {Path(sys.executable).parent}\nversion = 3.11\n", encoding="utf-8")
    bp = P.base_python(TMP / "venv")
    check(bp and Path(bp).is_file() and Path(bp).parent == Path(sys.executable).parent, "base_python() reads pyvenv.cfg's home", bp)
    check(P.base_python(TMP / "no-venv") == "", "no environment: no base Python")
    roots = (["C:\\", "C:\\Windows\\System32", "C:\\Program Files\\x"] if WIN else ["/", "/usr/lib", "/etc/x", "/System/Library"])
    check(all(P.refuse_session_in(r) for r in roots), "roots and system folders refuse a session", roots)
    check(not P.refuse_session_in(TMP) and not P.refuse_session_in(Path.home() / "projects" / "Kestrel Forge"), "a project folder does not")

    nasty = "-x'; rm -rf ~ \"$(whoami)\" `id` & | > ; \\ \n%PATH%"
    real_which, real_mac, real_win = shutil.which, P.MAC, P.WINDOWS
    try:
        P.WINDOWS, P.MAC = False, False
        shutil.which = lambda n, *a, **k: "/usr/bin/notify-send" if n == "notify-send" else None
        argv, env = P.notify_command("LUKE", nasty, "t1")
        check(argv and argv[0] == "/usr/bin/notify-send" and argv[-3] == "--" and argv[-1] == nasty and env == {},
              "Linux: notify-send, the text as one argument after --, no shell", argv)
        shutil.which = lambda n, *a, **k: None
        check(P.notify_command("LUKE", "x") == (None, None), "Linux without notify-send: nothing, quietly")
        P.MAC = True
        shutil.which = lambda n, *a, **k: "/usr/bin/osascript" if n == "osascript" else None
        argv, env = P.notify_command(nasty, nasty, "t1")
        check(argv == ["/usr/bin/osascript", "-e", P.OSA_SCRIPT] and env["LUKE_TOAST_BODY"] == nasty and env["LUKE_TOAST_TITLE"] == nasty
              and "rm" not in P.OSA_SCRIPT, "macOS: osascript with a fixed script; the text only in the environment", argv)
        P.MAC, P.WINDOWS = False, True
        argv, env = P.notify_command("T", nasty, "tag")
        check(argv[0] == "powershell" and argv[-1] == P.TOAST_PS and env["LUKE_TOAST_BODY"] == nasty, "Windows: the toast script, text in the environment")
    finally:
        shutil.which, P.MAC, P.WINDOWS = real_which, real_mac, real_win
    if not WIN and not P.MAC:
        # the real call, with a stand-in notify-send on PATH that records what it was given
        nb = TMP / "nbin"
        nb.mkdir()
        rec = TMP / "notify-argv.json"
        ns = nb / "notify-send"
        ns.write_text(f"#!{sys.executable}\nimport json, sys\njson.dump(sys.argv[1:], open({str(rec)!r}, 'w'))\n", encoding="utf-8")
        ns.chmod(0o755)
        old = os.environ["PATH"]
        os.environ["PATH"] = f"{nb}{os.pathsep}{old}"
        try:
            import luke_term
            r = luke_term.notify("k-" + str(time.time()), "Kestrel Forge", nasty)
            end = time.time() + 5
            while time.time() < end and not rec.exists():
                time.sleep(0.1)
            got = json.loads(rec.read_text()) if rec.exists() else None
            check(r.get("shown") and got and got[-2] == "Kestrel Forge" and got[-1] == " ".join(nasty.split()),
                  "luke_term.notify() on Linux: notify-send got the title and text as plain arguments", (r, got))
        finally:
            os.environ["PATH"] = old

    # ------------------------------------------------------------------------------------------ 2. session events installer
    print("== 2. install_session_events.py")
    import install_session_events as I
    PY = sys.executable
    port = free_port()

    def run_installer(*args, settings=None):
        cmd = [sys.executable, str(IFACE / "install_session_events.py"), "--python", PY, "--port", str(port)]
        if settings is not None:
            cmd += ["--settings-path", str(settings)]
        r = subprocess.run(cmd + list(args), capture_output=True, text=True, encoding="utf-8", creationflags=NOWIN)
        return r.returncode, r.stdout + r.stderr

    s1 = TMP / "s1" / "settings.json"
    code, out = run_installer(settings=s1)
    data = json.loads(s1.read_text(encoding="utf-8")) if s1.exists() else {}
    hooks = data.get("hooks") or {}
    check(code == 0 and sorted(hooks) == sorted(I.EVENTS), "a new settings file gets the seven entries", (code, out))
    h = (hooks.get("Stop") or [{}])[0].get("hooks", [{}])[0]
    if WIN:
        check(h.get("command", "").lower().endswith("cmd.exe") and h["args"][:2] == ["/d", "/c"] and h["args"][2].endswith(">NUL 2>&1 & exit /b 0"),
              "Windows: cmd.exe /d /c \"... >NUL 2>&1 & exit /b 0\"", h)
    else:
        line = h.get("args", ["", ""])[1]
        words = shlex.split(line)
        check(h.get("command") == "/bin/sh" and h["args"][0] == "-c" and words[:4] == [PY, "-I", "-S", "-B"]
              and words[4] == str(IFACE / "luke_hook.py") and words[5] == "LUKE-session-events/2"
              and line.endswith(">/dev/null 2>&1; exit 0"), "Linux/macOS: /bin/sh -c '<python> -I -S -B <luke_hook.py> ...; exit 0'", h)
    end_h = hooks["SessionEnd"][0]["hooks"][0]
    check(h.get("async") is True and h.get("timeout") == 2 and end_h.get("timeout") == 1 and "async" not in end_h
          and hooks["Notification"][0].get("matcher") == I.NOTICES, "async with 2 s, SessionEnd waited for 1 s, notices matched")
    before = s1.read_bytes()
    code, out = run_installer(settings=s1)
    check(code == 0 and "already installed" in out and s1.read_bytes() == before, "run again: already installed, not a byte changed", out)

    # a file of the user's own, with CRLF, four-space indents, a BOM, hooks of his own and other settings
    own = {"model": "opus", "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "say done"}]}],
                                      "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "check.sh"}]}]},
           "permissions": {"allow": ["Read"]}, "note": "naïve ✓"}
    s2 = TMP / "s2" / "settings.json"
    s2.parent.mkdir()
    raw = b"\xef\xbb\xbf" + json.dumps(own, indent=4, ensure_ascii=False).replace("\n", "\r\n").encode("utf-8") + b"\r\n"
    s2.write_bytes(raw)
    code, out = run_installer(settings=s2)
    got = s2.read_bytes()
    back = list(s2.parent.glob("settings.json.luke-backup-*"))
    check(code == 0 and got.startswith(b"\xef\xbb\xbf") and b"\r\n" in got and b"\n    \"hooks\"" in got.replace(b"\r", b""),
          "the user's own file: BOM, line ends and indent kept", out)
    g = json.loads(got[3:].decode("utf-8"))
    check(g["model"] == "opus" and g["note"] == "naïve ✓" and g["hooks"]["Stop"][0]["hooks"][0]["command"] == "say done"
          and len(g["hooks"]["Stop"]) == 2 and g["hooks"]["PreToolUse"] == own["hooks"]["PreToolUse"], "his settings and hooks are untouched")
    check(len(back) == 1 and back[0].read_bytes() == raw, "a backup of the file as it was is kept beside it")
    code, out = run_installer("--remove", settings=s2)
    check(code == 0 and s2.read_bytes() == raw, "--remove gives the file back byte for byte", (out, s2.read_bytes()[:200]))
    code, out = run_installer("--what-if", settings=s2)
    check(code == 0 and "Would add" in out and s2.read_bytes() == raw, "--what-if says what it would do and changes nothing", out)
    code, out = run_installer("--print")
    check(code == 0 and sorted(json.loads(out)["hooks"]) == sorted(I.EVENTS), "--print gives the entries as JSON", out[:200])
    s3 = TMP / "s3" / "settings.json"
    s3.parent.mkdir()
    s3.write_text('{"hooks": {"Stop": [ oops ]}}', encoding="utf-8")
    code, out = run_installer(settings=s3)
    check(code == 1 and "Nothing was changed" in out and s3.read_text(encoding="utf-8") == '{"hooks": {"Stop": [ oops ]}}'
          and not list(s3.parent.glob("*backup*")), "a file that is not JSON is refused and left alone", out)
    s4 = TMP / "s4" / "settings.json"
    s4.parent.mkdir()
    s4.write_text('{"hooks": {"Stop": "not a list"}}', encoding="utf-8")
    code, out = run_installer(settings=s4)
    check(code == 1 and "Nothing was changed" in out, "hooks in a shape it cannot add to: refused", out)
    if not WIN:
        os.chmod(s2, 0o600)
        run_installer(settings=s2)
        check(stat.S_IMODE(s2.stat().st_mode) == 0o600, "the settings file keeps its own permissions (600 stays 600)", oct(s2.stat().st_mode))
        code, out = run_installer("--remove", settings=s2)
        check(s2.read_bytes() == raw, "... and comes back byte for byte again")
        weird = TMP / "it's a \"dir\" $(x)"
        weird.mkdir()
        c, a = I.command_for(8750, str(weird / "python3"), str(weird / "luke_hook.py"), windows=False)
        check(shlex.split(a[1])[:1] == [str(weird / "python3")] and shlex.split(a[1])[4] == str(weird / "luke_hook.py"),
              "paths with quotes, spaces and $( ) are quoted for sh, never run", a[1])
    else:
        try:
            I.command_for(8750, r"C:\Program Files\Python\python.exe", str(IFACE / "luke_hook.py"), windows=True)
            refused = False
        except I.Refused:
            refused = True
        check(refused, "Windows: a path cmd.exe could misread is refused, as the .ps1 does")

    # the entry really runs: an event in, the cut-down event out to a stand-in listener, nothing printed, exit 0
    posted = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            posted.append((self.path, self.headers.get("User-Agent"), json.loads(self.rfile.read(n))))
            self.send_response(204)
            self.end_headers()

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ev = {"session_id": "11111111-2222-3333-4444-555555555555", "hook_event_name": "PermissionRequest", "cwd": str(TMP),
          "tool_name": "Bash", "tool_input": {"command": "git push --force origin main SECRET-ARG"}, "prompt": "SECRET-PROMPT"}
    hk = hooks["PermissionRequest"][0]["hooks"][0]
    t = time.time()
    r = subprocess.run([hk["command"]] + hk["args"], input=json.dumps(ev).encode(), capture_output=True, timeout=20, creationflags=NOWIN)
    took = time.time() - t
    srv.shutdown()
    p = posted[0][2] if posted else {}
    check(r.returncode == 0 and r.stdout == b"" and r.stderr == b"", f"the entry as written runs: exit 0, prints nothing ({took * 1000:.0f} ms)",
          (r.returncode, r.stdout[:200], r.stderr[:200]))
    check(posted and posted[0][0] == "/session_event" and posted[0][1] == "LUKE-session-events/2" and p.get("luke_wants") == "git push …"
          and "SECRET" not in json.dumps(p), "it posted the cut-down event (no prompt, no arguments) to the port it was given", posted)
    t = time.time()
    r = subprocess.run([hk["command"]] + hk["args"], input=json.dumps(ev).encode(), capture_output=True, timeout=20, creationflags=NOWIN)
    check(r.returncode == 0 and r.stdout == b"" and time.time() - t < 5, f"with nobody listening: still exit 0, silent ({(time.time() - t) * 1000:.0f} ms)")

    if WIN and shutil.which("powershell"):
        ps = IFACE / "install_session_events.ps1"
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps), "-Print", "-Port", str(port)],
                           capture_output=True, text=True, encoding="utf-8", creationflags=NOWIN)
        venv_ok = P.base_python() or P.venv_python().exists()
        if r.returncode == 0 and venv_ok:
            ps_entries = json.loads(r.stdout)
            py_entries = json.loads(subprocess.run([sys.executable, str(IFACE / "install_session_events.py"), "--print", "--port", str(port)],
                                                   capture_output=True, text=True, encoding="utf-8", creationflags=NOWIN).stdout)
            check(ps_entries == py_entries, "Windows: the Python installer writes exactly the .ps1's entries", (ps_entries, py_entries))
            s5 = TMP / "s5" / "settings.json"
            s5.parent.mkdir()
            s5.write_text('{\n  "model": "opus"\n}\n', encoding="utf-8")
            subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps), "-SettingsPath", str(s5),
                            "-Port", str(port)], capture_output=True, creationflags=NOWIN)
            r2 = subprocess.run([sys.executable, str(IFACE / "install_session_events.py"), "--settings-path", str(s5), "--port", str(port)],
                                capture_output=True, text=True, encoding="utf-8", creationflags=NOWIN)
            check("already installed" in r2.stdout, "... and recognises what the .ps1 installed as current", r2.stdout + r2.stderr)
            r3 = subprocess.run([sys.executable, str(IFACE / "install_session_events.py"), "--settings-path", str(s5), "--remove"],
                                capture_output=True, text=True, encoding="utf-8", creationflags=NOWIN)
            check(r3.returncode == 0 and s5.read_text(encoding="utf-8") == '{\n  "model": "opus"\n}\n', "... and takes them out again", r3.stdout)
        else:
            print("      (skipped the .ps1 comparison: no server-venv here, which the .ps1 needs)")

    # ------------------------------------------------------------------------------------------ 3. away guard
    print("== 3. install_away_guard.py and luke_guard.py")
    import install_away_guard as G
    real_bp = G.base_python
    G.base_python = lambda: PY
    s6 = TMP / "s6.json"
    orig6 = '{\n  "model": "opus"\n}\n'
    s6.write_text(orig6, encoding="utf-8")
    argv0 = sys.argv
    try:
        sys.argv = ["install_away_guard.py", "--settings", str(s6)]
        G.main()
        e = json.loads(s6.read_text(encoding="utf-8"))["hooks"]["PreToolUse"][0]
        sys.argv = ["install_away_guard.py", "--settings", str(s6), "--remove"]
        G.main()
    finally:
        sys.argv, G.base_python = argv0, real_bp
    check(e["matcher"] == "Bash|PowerShell" and e["hooks"][0]["command"] == PY and e["hooks"][0]["args"] == ["-I", "-S", "-B", str(IFACE / "luke_guard.py")],
          "the guard's entry: exec form, the base Python, -I -S -B luke_guard.py (the same on every system)", e)
    check(s6.read_text(encoding="utf-8") == orig6, "installed into settings with no hooks, then removed: the file as it was",
          s6.read_text(encoding="utf-8"))
    gd = TMP / "guard"
    gd.mkdir()
    shutil.copy(IFACE / "luke_guard.py", gd / "luke_guard.py")
    risky = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git push --force origin main"}})
    r = subprocess.run([PY, "-I", "-S", "-B", str(gd / "luke_guard.py")], input=risky, capture_output=True, text=True, creationflags=NOWIN)
    check(r.returncode == 0 and r.stdout == "", "away mode off: the guard says nothing")
    (gd / "luke_away.json").write_text('{"on": true}', encoding="utf-8")
    r = subprocess.run([PY, "-I", "-S", "-B", str(gd / "luke_guard.py")], input=risky, capture_output=True, text=True, creationflags=NOWIN)
    check(r.returncode == 0 and '"permissionDecision": "ask"' in r.stdout, "away mode on: a force push is sent to the prompt", r.stdout)

    # ------------------------------------------------------------------------------------------ 4. power
    print("== 4. luke_power")
    import luke_power as W
    real_plat = sys.platform
    try:
        sys.platform = "darwin"
        shutil.which = lambda n, *a, **k: "/usr/bin/caffeinate" if n == "caffeinate" else None
        check(W.inhibit_command() == ["/usr/bin/caffeinate", "-i", "-w", str(os.getpid())], "macOS: caffeinate -i -w <Luke's pid>")
        sys.platform = "linux"
        shutil.which = lambda n, *a, **k: {"systemd-inhibit": "/usr/bin/systemd-inhibit", "cat": "/usr/bin/cat"}.get(n)
        c = W.inhibit_command("Luke: x") if not WIN else None
        check(WIN or (c[0] == "/usr/bin/systemd-inhibit" and "--what=idle:sleep" in c and c[-1] == "/usr/bin/cat"),
              "Linux: systemd-inhibit --what=idle:sleep ... cat", c)
        shutil.which = lambda n, *a, **k: None
        check(WIN or W.inhibit_command() is None, "Linux without systemd-inhibit: nothing (one log line, no crash)")
    finally:
        sys.platform, shutil.which = real_plat, real_which
    if not WIN:
        # the real hold, with a stand-in inhibitor on PATH that runs what follows its options (here: cat)
        ib = TMP / "ibin"
        ib.mkdir()
        stand = ib / ("caffeinate" if P.MAC else "systemd-inhibit")
        stand.write_text("#!/bin/sh\nwhile [ $# -gt 1 ]; do shift; done\nexec \"$1\"\n" if not P.MAC else "#!/bin/sh\nexec sleep 600\n",
                         encoding="utf-8")
        stand.chmod(0o755)
        old = os.environ["PATH"]
        os.environ["PATH"] = f"{ib}{os.pathsep}{old}"
        try:
            check(W._hold_posix(True, "a test") and W._CHILD["p"].poll() is None, "keeping awake: the inhibitor runs while wanted")
            child = W._CHILD["p"]
            check(W._hold_posix(False, "") and child.wait(5) is not None and W._CHILD["p"] is None, "... and is ended when no longer wanted")
            if not P.MAC:
                code = ("import sys, time; sys.path.insert(0, %r); import luke_power as W; W._hold_posix(True, 'x'); "
                        "print(W._CHILD['p'].pid, flush=True); import os; os._exit(0)") % str(IFACE)
                r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=20)
                pid = int(r.stdout.split()[0]) if r.stdout.split() else 0
                gone, end = False, time.time() + 5
                while time.time() < end and not gone:
                    try:
                        os.kill(pid, 0)
                        with open(f"/proc/{pid}/stat") as fh:
                            gone = fh.read().split()[2] == "Z"
                    except (ProcessLookupError, FileNotFoundError):
                        gone = True
                    time.sleep(0.2)
                check(pid and gone, "if Luke dies, the inhibitor's pipe closes and it ends too (nothing left holding the machine awake)", pid)
        finally:
            os.environ["PATH"] = old
    w = W.wol_info()
    check(isinstance(w, list) and all(a["adapter"] != "lo" and not a["ip"].startswith("127.") for a in w),
          f"Wake-on-LAN info: {len(w)} adapters, no loopback, no crash", w)

    # ------------------------------------------------------------------------------------------ 5. luke_ctl
    print("== 5. luke_ctl")
    import luke_ctl as C
    sd = TMP / "stand-in"
    sd.mkdir()
    body = ("import http.server, sys\n"
            "class H(http.server.BaseHTTPRequestHandler):\n"
            "    def do_GET(self):\n        self.send_response(200); self.end_headers(); self.wfile.write(b'ok')\n"
            "    def log_message(self, *a): pass\n"
            "http.server.HTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()\n")
    (sd / "luke_server.py").write_text(body, encoding="utf-8")
    (sd / "other_server.py").write_text(body, encoding="utf-8")
    p1, p2 = free_port(), free_port()
    # the base interpreter: a Windows venv's python.exe is a launcher whose child would be the one listening
    base = getattr(sys, "_base_executable", "") or sys.executable
    a = subprocess.Popen([base, str(sd / "luke_server.py"), str(p1)], creationflags=NOWIN)
    b = subprocess.Popen([base, str(sd / "other_server.py"), str(p2)], creationflags=NOWIN)
    try:
        end = time.time() + 10
        while time.time() < end and not (C.up(f"http://127.0.0.1:{p1}", 0.5) and C.up(f"http://127.0.0.1:{p2}", 0.5)):
            time.sleep(0.2)
        check(a.pid in C.listeners(p1), "listeners() finds the process on a port", C.listeners(p1))
        n = C.stop(ports=(p1,), quiet=True)
        check(n == 1 and a.wait(10) is not None, "stop: the program on Luke's port is stopped (found by port)")
        if not WIN:
            n = C.stop(ports=(p2,), quiet=True)
            check(n == 0 and b.poll() is None, "a Python on that port that is not luke_server.py is left alone")
        check(not C.belongs(8080, "python3", ["x"]) and C.belongs(8080, "llama-server", []), "8080: only llama-server")
    finally:
        for x in (a, b):
            if x.poll() is None:
                x.kill()
    if WIN and shutil.which("powershell"):
        # the console luke.ps1 opens: the same command line, run here without -NoExit and without a console of its own
        odd = TMP / "it's ‘odd’ $HOME `x"
        odd.mkdir()
        (odd / "s.py").write_text("import sys; open(sys.argv[0] + '.ran', 'w').write('yes')", encoding="utf-8")
        argv = C.console_argv(base, odd / "s.py")
        r = subprocess.run([argv[0]] + argv[2:], capture_output=True, text=True, timeout=60, creationflags=NOWIN)
        check(argv[1] == "-NoExit" and (odd / "s.py.ran").exists(), "Windows: the PowerShell command that starts the server runs "
              "the right script, whatever quotes or $ its path holds", (argv, r.stdout, r.stderr))
    r = subprocess.run([sys.executable, str(IFACE / "luke_ctl.py"), "status"], capture_output=True, text=True, timeout=60, creationflags=NOWIN)
    check(r.returncode in (0, 3) and ":8750" in r.stdout and "Luke's server" in r.stdout, "luke_ctl.py status runs (it starts and stops nothing)", r.stdout + r.stderr)

    # ------------------------------------------------------------------------------------------ 6. luke_files
    print("== 6. luke_files: what may never be allowed or read")
    import luke_files as F
    if WIN:
        check(F.too_broad("C:\\") and F.too_broad("C:\\Users\\someone") and F.too_broad("C:\\Windows\\x") and not F.too_broad("D:\\Work\\Heron Yard"),
              "Windows: a drive, a whole home, Windows' folders; not a project")
        check(F.in_secret_dir("C:\\Users\\x\\AppData\\Roaming") and not F.in_secret_dir("D:\\Work\\Heron Yard\\.config"), "AppData is private")
    else:
        home = Path.home()
        check(F.too_broad("/") and F.too_broad("/home/someone") and F.too_broad("/Users/someone") and F.too_broad("/etc/ssh")
              and F.too_broad("/usr/local/x") and not F.too_broad(str(home / "work" / "Heron Yard")) and not F.too_broad("/mnt/d/Work/Heron Yard"),
              "Linux/macOS: the root, a whole home, system folders; not a project")
        check(F.in_secret_dir(home / ".config" / "gh") and F.in_secret_dir(home / ".local" / "share") and F.in_secret_dir(home / "Library" / "Keychains")
              and F.in_secret_dir(home / ".ssh") and not F.in_secret_dir(home / "work" / "Heron Yard" / ".config"),
              "a home's .config, .local and Library are private; a project's own .config is not")
        ok_, msg = F.allow(str(home))
        check(not ok_, "allowing the whole home is refused", msg)

    import luke_folders as FO
    hy = TMP / "Heron Yard"
    hy.mkdir()
    (hy / "README.md").write_text("x", encoding="utf-8")
    r = FO.fs_check(f"what is in {hy} please")
    check([p["path"] for p in r["paths"]] == [str(hy)] and r["paths"][0]["exists"] and r["paths"][0]["count"] == 1,
          "a full path with a space in it is found and checked on disk (" + ("a drive path" if WIN else "/…") + ")", r["paths"])
    if not WIN:
        r = FO.fs_check("check http://example.com/a and the read/write folder")
        check(r["paths"] == [], "web addresses and words like read/write are not taken for paths", r["paths"])
        r = FO.fs_check("look in ~/ please")
        check(r["paths"] == [], "a bare ~/ is no folder name")

    # ------------------------------------------------------------------------------------------ 7. luke_autolink.sh
    if not WIN:
        print("== 7. luke_autolink.sh")
        ch = TMP / "chan dir"
        ch.mkdir()
        shutil.copy(IFACE / "channel" / "luke_autolink.sh", ch / "luke_autolink.sh")
        (ch / "luke.mcp.json").write_text("{}", encoding="utf-8")
        (ch / "luke_channel.mjs").write_text("", encoding="utf-8")
        env = dict(os.environ, LUKE_LINK_DRYRUN="1", LUKE_LINK_ASSUME_TTY="1")
        for sh in ("bash", "zsh"):
            if not shutil.which(sh):
                print(f"      ({sh} is not installed here)")
                continue
            r = subprocess.run([sh, "-c", f". {shlex.quote(str(ch / 'luke_autolink.sh'))}; claude 'fix it'; claude -p hi"],
                               capture_output=True, text=True, env=env, timeout=20)
            lines = r.stdout.splitlines()
            check(len(lines) == 2 and lines[0] == f'LUKE-DRYRUN linked: claude "fix it" "--mcp-config" "{ch}/luke.mcp.json" '
                  '"--dangerously-load-development-channels" "server:luke"' and lines[1].startswith("LUKE-DRYRUN plain (argument -p)"),
                  f"{sh}: claude is linked with a POSIX path to luke.mcp.json; -p runs plain", r.stdout + r.stderr)
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
