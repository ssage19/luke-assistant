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
    finally:
        D.HERE = real_here
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
