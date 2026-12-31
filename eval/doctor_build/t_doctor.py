"""interface\\doctor.py's judgements, offline, on made-up settings and folders (no Luke, no models, no network).
    python t_doctor.py
"""
import json
import os
import shlex
import shutil
import sys
import tempfile
from pathlib import Path

IFACE = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
import doctor as D  # noqa: E402

ok = bad = 0


def check(c, what, extra=""):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what + ("" if c else f"   [{extra}]"), flush=True)


TMP = Path(tempfile.mkdtemp(prefix="luke-doctor-"))
try:
    # The entry as each installer writes it: cmd.exe on Windows, /bin/sh on Linux and macOS (install_session_events.py).
    if os.name == "nt":
        SHELL, PY = r"C:\Windows\System32\cmd.exe", r"C:\Python311\python.exe"
        hook = {"type": "command", "command": SHELL,
                "args": ["/d", "/c", rf'"{PY} -I -S -B {IFACE}\luke_hook.py LUKE-session-events/2 http://127.0.0.1:8750/session_event >NUL 2>&1 & exit /b 0"']}
    else:
        SHELL, PY = "/bin/sh", "/usr/bin/python3"
        hook = {"type": "command", "command": SHELL,
                "args": ["-c", f"{shlex.quote(PY)} -I -S -B {shlex.quote(str(IFACE / 'luke_hook.py'))} LUKE-session-events/2 "
                               "http://127.0.0.1:8750/session_event >/dev/null 2>&1; exit 0"]}
    other = {"type": "command", "command": "npx something"}
    st = {"hooks": {"Stop": [{"hooks": [hook, other]}], "SessionStart": [{"hooks": [hook]}], "Weird": "not a list"}}
    lines = D.hook_commands(st, "LUKE-session-events")
    check(len(lines) == 2, "Luke's hook entries are found by their mark, others and odd shapes are passed over", lines)
    ps = D.paths_in(lines[0])
    check(ps == [SHELL, PY, str(IFACE / "luke_hook.py")],
          "the programs and the script a hook runs are read from its command line", ps)
    check(D.hook_commands(None, "x") == [] and D.hook_commands({}, "x") == [], "no settings: no entries")

    def rows_for(settings):
        r = D.Report()
        real, real_up = D._settings, D.luke_answers
        D._settings, D.luke_answers = (lambda: settings), (lambda: False)      # never the real Luke in an offline test
        try:
            D.check_hooks(r)
        finally:
            D._settings, D.luke_answers = real, real_up
        return {x["what"].split(":")[-1].split("(")[0].strip(): x for x in r.rows}

    gone = json.loads(json.dumps(st).replace("luke_hook.py", "luke_hook_gone.py"))
    rr = rows_for(gone)
    check(rr["session events"]["level"] == "FAIL" and "luke_hook_gone.py" in rr["session events"]["detail"],
          "a hook that runs a file that is gone is a FAIL, with the installer as the fix", rr["session events"])
    elsewhere = TMP / "OldLuke" / "interface"
    elsewhere.mkdir(parents=True)
    (elsewhere / "luke_hook.py").write_text("", encoding="utf-8")
    moved = json.loads(json.dumps(st).replace(json.dumps(str(IFACE))[1:-1], json.dumps(str(elsewhere))[1:-1]))
    rr = rows_for(moved)
    lvl = rr["session events"]["level"]
    if Path(PY).exists():
        check(lvl == "warn" and "another folder" in rr["session events"]["detail"], "hooks that run a copy of Luke elsewhere: a warning", rr)
    else:
        check(lvl == "FAIL", "hooks that name a Python this machine lacks: a FAIL", rr)
    rr = rows_for({})
    check(rr["session events"]["level"] == "info" and rr["the away guard"]["level"] == "info", "no hooks at all: only noted")
    rr = rows_for(None)
    check(any(x["level"] == "FAIL" and "not valid JSON" in x["detail"] for x in rr.values()), "unreadable settings: a FAIL")

    log = TMP / "logs" / "luke-server.log"
    log.parent.mkdir()
    real_here = D.HERE
    D.HERE = TMP
    try:
        log.write_text("--- started 2026-01-01 10:00:00\nTraceback (most recent call last)\nKeyError: x\n"
                       "--- started 2026-01-02 09:00:00\nTraceback (most recent call last)\nConnectionAbortedError: closed\n", encoding="utf-8")
        r = D.Report()
        D.check_log(r)
        check(r.rows[0]["level"] == "ok" and "2026-01-02 09:00:00" in r.rows[0]["detail"],
              "only errors since the last start count, and a window closing mid-reply is not one", r.rows)
        log.write_text(log.read_text(encoding="utf-8") + "Traceback (most recent call last)\nValueError: y\n", encoding="utf-8")
        r = D.Report()
        D.check_log(r)
        check(r.rows[0]["level"] == "warn" and r.rows[0]["detail"].startswith("2 errors"), "a real error since the start: a warning", r.rows)
        # 1.3.1: the log can name projects and quote sessions, so nobody is told to attach it anywhere
        check("attach" not in r.rows[0]["fix"] and "don't post it" in r.rows[0]["fix"], "the log is to be read here, not posted", r.rows[0]["fix"])
        # a settings file Luke cannot read: nobody answers until one is chosen (luke_prefs), never "Claude"
        P = TMP / "luke_prefs.json"
        for raw, want in ((None, "claude_code"), ("{}", "claude_code"), ('{"provider": "local"}', "local"), ('{"provider": "local"', ""), ("[]", ""),
                          ('{"provider": "somebody_new"}', "")):
            P.unlink(missing_ok=True)
            if raw is not None:
                P.write_text(raw, encoding="utf-8")
            check(D._provider() == want, f"settings {raw!r}: who answers is {want or 'nobody'!r}", D._provider())
        P.write_text("{", encoding="utf-8")
        r = D.Report()
        D.check_provider(r)
        check(r.rows[0]["level"] == "FAIL" and "nobody answers" in r.rows[0]["detail"] and "Settings" in r.rows[0]["fix"], "…and the check says so", r.rows)
        # the port is held from Luke's first moment on, before he can answer
        keep = D.luke_answers, D._listening
        D.luke_answers, D._listening = (lambda: False), (lambda port: port == 8750)
        try:
            r = D.Report()
            D.check_running(r)
            check("may still be starting" in r.rows[0]["detail"], "a held port that does not answer may be Luke starting", r.rows)
        finally:
            D.luke_answers, D._listening = keep
    finally:
        D.HERE = real_here

    # 1.3.1 round 2 (B5, C5): --fix never offers to stop a Luke that is only starting. Stand-ins; nothing is stopped.
    import luke_fix as F
    STOPS, ASKED = [], []
    F._listeners = lambda port: [4242] if port == 8750 else []
    F._describe = lambda pid: ("python.exe", ["python.exe", str(IFACE / "luke_server.py")])
    F._hooks_problem = F._guard_problem = F._gh_problem = lambda: ""
    F._prefs = lambda: {"provider": "claude_code"}
    F._stop_port = lambda port: STOPS.append(port) or 1
    F._answers = lambda: ASKED.append(1) and False
    F.START_WAIT_S = 0.4
    for age, offered in ((5, False), (100, False), (125, True), (86400, True)):
        F._age = lambda pid, a=age: a
        got = [o["id"] for o in F.find()]
        check((got == ["stale_server"]) is offered, f"8750 held without an answer, by a Luke started {age} s ago: " + ("offered" if offered else "left to start"), got)
        r = F.apply("stale_server")
        check(bool(STOPS) is offered, f"…and a yes {'stops it' if offered else 'stops nothing'}", (r, STOPS))
        STOPS.clear()
    F._age = lambda pid: None
    ASKED.clear()
    check([o["id"] for o in F.find()] == ["stale_server"] and len(ASKED) > 1, "its age can't be told: asked again for a while, then offered", len(ASKED))
    F._answers = lambda: len(ASKED) > 2 or bool(ASKED.append(1))
    ASKED.clear()
    check(F.find() == [], "…and not offered when it answers in that time")
    import luke_fix
    import subprocess
    import time
    from importlib import reload
    F = reload(luke_fix)
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)"], creationflags=0x08000000 if os.name == "nt" else 0)
    try:
        time.sleep(0.3)
        a = F._age(p.pid)
        check(a is None or 0 <= a < 15, "a process's real age is read (or not known)", a)
    finally:
        p.kill()
        p.wait()
    # every kind of row takes what the checks give it: a row with a fix crashed the whole doctor on Linux without notify-send
    import ast
    import inspect
    calls = [n for n in ast.walk(ast.parse((IFACE / "doctor.py").read_text(encoding="utf-8"))) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and n.func.value.id == "r" and n.func.attr in ("ok", "warn", "fail", "info")]
    wrong = []
    for n in calls:
        try:
            inspect.signature(getattr(D.Report, n.func.attr)).bind(None, *n.args, **{k.arg: 0 for k in n.keywords})
        except TypeError as e:
            wrong.append(f"line {n.lineno}: {e}")
    check(len(calls) > 30 and not wrong, "every row the doctor writes is one it can write", (len(calls), wrong))
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
