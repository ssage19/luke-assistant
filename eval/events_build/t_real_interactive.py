"""One REAL interactive Claude Code session of our own, in the scratch folder, driven through a pseudo-terminal, with
Luke's hooks handed to it by --settings (the user's settings file is not involved). It asks for one file to be
written, leaves the permission prompt unanswered for a while, answers it, waits for the idle notice, and exits.
At each step it saves what the terminal shows and what Luke's board says about the scratch project.

    work\\ptyvenv\\Scripts\\python.exe t_real_interactive.py <hooks.json> <out folder> [idle seconds]
"""
import json
import os
import re
import sys
import threading
import time
import urllib.request
from pathlib import Path

import pyte
from winpty import PtyProcess

HOOKS, OUT = sys.argv[1], Path(sys.argv[2])
IDLE = float(sys.argv[3]) if len(sys.argv) > 3 else 75
OUT.mkdir(parents=True, exist_ok=True)
SCRATCH = r"D:\LUKE\eval\events_build\scratch"
CLAUDE = os.path.expandvars(r"%APPDATA%\npm\node_modules\@anthropic-ai\claude-code\bin\claude.exe")
COLS, ROWS = 140, 50

env = {k: v for k, v in os.environ.items() if not k.upper().startswith("CLAUDE")}       # a session of its own, not a child of this one
env["LUKE_NO_LINK"] = "1"
proc = PtyProcess.spawn([CLAUDE, "--settings", HOOKS, "--model", "haiku", "--permission-mode", "default"], cwd=SCRATCH, env=env, dimensions=(ROWS, COLS))
screen = pyte.Screen(COLS, ROWS)
stream = pyte.Stream(screen)
raw = []
lock = threading.Lock()


def reader():
    while True:
        try:
            data = proc.read(4096)
        except EOFError:
            break
        except Exception:  # noqa: BLE001
            break
        if not data:
            continue
        with lock:
            raw.append(data)
            try:
                stream.feed(data)
            except Exception:  # noqa: BLE001
                pass


threading.Thread(target=reader, daemon=True).start()
T0 = time.time()
LOG = open(OUT / "steps.txt", "w", encoding="utf-8")


def shown():
    with lock:
        return "\n".join(line.rstrip() for line in screen.display).rstrip()


def board_row():
    try:
        with urllib.request.urlopen("http://127.0.0.1:8750/board?hours=1", timeout=20) as r:
            for p in json.loads(r.read())["projects"]:
                if p["name"] == "scratch":
                    return {k: p[k] for k in ("state", "live", "wait", "wants", "wait_s", "question", "finished", "running", "age_s", "standing")}
    except Exception as e:  # noqa: BLE001
        return {"error": repr(e)}
    return None


def events_row():
    try:
        with urllib.request.urlopen("http://127.0.0.1:8750/session_events", timeout=10) as r:
            for s in json.loads(r.read())["sessions"]:
                if "events_build" in (s.get("cwd") or "") and "scratch" in (s.get("cwd") or ""):
                    return {k: s.get(k) for k in ("state", "event", "tool", "wants", "said", "bg", "ran_s", "age_s", "reason")}
    except Exception as e:  # noqa: BLE001
        return {"error": repr(e)}
    return None


def step(name):
    s = shown()
    (OUT / f"screen_{name}.txt").write_text(s, encoding="utf-8")
    line = f"[{time.time() - T0:6.1f}s] {name}\n    event table: {json.dumps(events_row())}\n    board row:   {json.dumps(board_row())}\n"
    LOG.write(line)
    LOG.flush()
    print(line, end="")
    return s


def wait_for(pattern, timeout, flags=re.I):
    end = time.time() + timeout
    while time.time() < end:
        if re.search(pattern, shown(), flags):
            return True
        time.sleep(0.3)
    return False


def keys(s, pause=0.05):
    for ch in s:
        proc.write(ch)
        time.sleep(pause)


try:
    time.sleep(6)
    s = step("01_started")
    for _ in range(4):                                     # the dialogs a new folder gets (trust, and the like): accept for this scratch folder
        if re.search(r"trust|Yes, (?:I trust|proceed|continue)|Press Enter to continue", s, re.I) and not re.search(r"\? for shortcuts", s):
            keys("\r")
            time.sleep(4)
            s = step("01b_after_dialog")
        else:
            break
    wait_for(r"for shortcuts|^\s*[>❯]", 20, re.I | re.M)
    time.sleep(1)
    step("02_ready")
    keys("Use the Write tool to create a file named note.txt in the current folder containing the single word hello. Then reply with one word: done.")
    time.sleep(0.5)
    keys("\r")
    got = wait_for(r"Do you want to (?:create|make|write|proceed)|1\. Yes", 60)
    time.sleep(1.0)
    step("03_permission_prompt_just_shown" if got else "03_NO_permission_prompt_seen")
    time.sleep(3)
    step("04_prompt_waiting_4s")
    time.sleep(8)                                          # nothing typed: Claude Code's own "needs your permission" notice is due after about six seconds
    step("05_prompt_waiting_12s")
    keys("\r")                                             # our own answer, in our own session's window: Yes
    wait_for(r"\bdone\b", 60)
    time.sleep(1.5)
    step("06_after_answer_turn_over")
    time.sleep(4)
    step("07_settled")
    time.sleep(IDLE)                                       # the idle notice is due about a minute after the turn ended
    step("08_after_idle_wait")
    keys("/exit")
    time.sleep(0.5)
    keys("\r")
    time.sleep(5)
    step("09_after_exit")
finally:
    try:
        if proc.isalive():
            proc.terminate(force=True)
    except Exception:  # noqa: BLE001
        pass
    (OUT / "terminal_raw.txt").write_text("".join(raw), encoding="utf-8", errors="replace")
    LOG.close()
