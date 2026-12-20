"""Review 2: one REAL interactive Claude Code session of our own (scratch folder, pseudo-terminal, the hooks as now
installed in the user's settings) to see the two things the fix rests on:

  A. a permission answered after about 2 s, for a command that then runs 25 s: Claude Code sends NO "still waiting"
     notice, so Luke's row must go back to RUNNING (no wait) while the command runs, and nothing may be said;
  B. a permission left unanswered: the notice arrives after about 6 s and the wait becomes `wait_sure`;
  C. the idle notice a minute after the turn: finished.away.

    work\\ptyvenv\\Scripts\\python.exe t_real_interactive2.py <out folder>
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

OUT = Path(sys.argv[1])
ONLY_A = len(sys.argv) > 2 and sys.argv[2] == "A"      # the first run already showed B and C
OUT.mkdir(parents=True, exist_ok=True)
SCRATCH = r"D:\LUKE\eval\events_build\scratch"
CLAUDE = os.path.expandvars(r"%APPDATA%\npm\node_modules\@anthropic-ai\claude-code\bin\claude.exe")
COLS, ROWS = 140, 50
NOTE = f"note_{int(time.time())}.txt"

env = {k: v for k, v in os.environ.items() if not k.upper().startswith("CLAUDE")}       # a session of its own, not a child of this one
env["LUKE_NO_LINK"] = "1"
proc = PtyProcess.spawn([CLAUDE, "--model", "haiku", "--permission-mode", "default"], cwd=SCRATCH, env=env, dimensions=(ROWS, COLS))
screen = pyte.Screen(COLS, ROWS)
stream = pyte.Stream(screen)
raw = []
lock = threading.Lock()


def reader():
    while True:
        try:
            data = proc.read(4096)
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
SEEN = []


def shown():
    with lock:
        return "\n".join(line.rstrip() for line in screen.display).rstrip()


def get(url):
    with urllib.request.urlopen(url, timeout=20) as r:
        return json.loads(r.read())


def board_row():
    try:
        for p in get("http://127.0.0.1:8750/board?hours=1")["projects"]:
            if p["name"] == "scratch":
                return {k: p.get(k) for k in ("state", "live", "wait", "wait_sure", "wants", "wait_s", "question", "finished", "running")}
    except Exception as e:  # noqa: BLE001
        return {"error": repr(e)}
    return None


def events_row():
    try:
        rows = [s for s in get("http://127.0.0.1:8750/session_events")["sessions"] if (s.get("cwd") or "").endswith("scratch") and s.get("state") != "ended"]
        if rows:
            s = rows[0]
            return {k: s.get(k) for k in ("state", "event", "tool", "wants", "sure", "bg", "bg_other", "ran_s", "fin", "age_s")}
    except Exception as e:  # noqa: BLE001
        return {"error": repr(e)}
    return None


def step(name):
    (OUT / f"screen_{name}.txt").write_text(shown(), encoding="utf-8")
    e, b = events_row(), board_row()
    SEEN.append((name, e, b))
    line = f"[{time.time() - T0:6.1f}s] {name}\n    event table: {json.dumps(e)}\n    board row:   {json.dumps(b)}\n"
    LOG.write(line)
    LOG.flush()
    print(line, end="")
    return shown()


def wait_for(pattern, timeout, flags=re.I):
    end = time.time() + timeout
    while time.time() < end:
        if re.search(pattern, shown(), flags):
            return True
        time.sleep(0.2)
    return False


def keys(s, pause=0.04):
    for ch in s:
        proc.write(ch)
        time.sleep(pause)


PROMPT = r"Do you want to (?:create|make|write|proceed|run)|1\. Yes"
try:
    time.sleep(6)
    s = step("01_started")
    for _ in range(4):
        if re.search(r"trust|Yes, (?:I trust|proceed|continue)|Press Enter to continue", s, re.I) and not re.search(r"\? for shortcuts", s):
            keys("\r")
            time.sleep(4)
            s = step("01b_after_dialog")
        else:
            break
    wait_for(r"for shortcuts|^\s*[>❯]", 20, re.I | re.M)
    time.sleep(1)
    keys("Check that the loopback answers on this PC: run  ping -n 25 127.0.0.1  with the Bash tool (one call, nothing else first) and tell me in one word whether every reply came back.")
    time.sleep(0.4)
    keys("\r")
    got = wait_for(PROMPT, 60)
    tA = time.time()
    step("A0_prompt_shown" if got else "A0_NO_PROMPT")
    time.sleep(max(0.0, 2.0 - (time.time() - tA)))
    keys("\r")                                             # Yes, about 2 s after it appeared
    for at in (5, 9, 13, 20):
        time.sleep(max(0.0, at - (time.time() - tA)))
        step(f"A_{at:02d}s_after_request_command_running")
    wait_for(r"for shortcuts", 60)
    time.sleep(3)
    step("A_turn_over")
    if ONLY_A:
        raise KeyboardInterrupt('part A only')

    keys(f"Use the Write tool to create a file named {NOTE} in the current folder containing the single word hello. Then reply with one word: done.")
    time.sleep(0.4)
    keys("\r")
    got = wait_for(PROMPT, 60)
    tB = time.time()
    step("B0_prompt_shown" if got else "B0_NO_PROMPT")
    for at in (4, 9, 13):
        time.sleep(max(0.0, at - (time.time() - tB)))
        step(f"B_{at:02d}s_unanswered")
    keys("\r")
    wait_for(r"\bdone\b", 60)
    time.sleep(4)
    step("B_turn_over")
    time.sleep(66)
    step("C_after_idle_wait")
    keys("/exit")
    time.sleep(0.5)
    keys("\r")
    time.sleep(5)
    step("D_after_exit")
except KeyboardInterrupt:
    pass
finally:
    try:
        if proc.isalive():
            proc.terminate(force=True)
    except Exception:  # noqa: BLE001
        pass
    (OUT / "terminal_raw.txt").write_text("".join(raw), encoding="utf-8", errors="replace")
    try:
        (Path(SCRATCH) / NOTE).unlink()
    except OSError:
        pass

ok = bad = 0


def check(name, cond, ev=""):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    line = ("PASS  " if cond else "FAIL  ") + name + ("" if cond else f"   [{ev}]")
    print(line)
    LOG.write(line + "\n")


S = {n: (e, b) for n, e, b in SEEN}
a = [(n, e, b) for n, e, b in SEEN if n.startswith("A_") and "running" in n]
check("A: the prompt was seen and Luke had the request", "A0_prompt_shown" in S and (S["A0_prompt_shown"][0] or {}).get("state") == "permission", S.get("A0_prompt_shown"))
check("A: the row shows the program only", (S.get("A0_prompt_shown", ({}, {}))[0] or {}).get("wants") == "ping …", S.get("A0_prompt_shown"))
check("A: answered after 2 s, Claude Code sent no 'still waiting' notice during the 25 s command (sure stays false)",
      a and all((e or {}).get("sure") is False for _, e, _ in a), [(n, (e or {}).get("sure"), (e or {}).get("event")) for n, e, _ in a])
late = [(n, b) for n, _, b in a if int(n[2:4]) >= 13]
check("A: from 13 s on the row is RUNNING with no wait while the command runs", late and all((b or {}).get("state") == "running" and not (b or {}).get("wait") for _, b in late), late)
check("A: at no moment was the wait marked sure (so nothing would be said)", all(not (b or {}).get("wait_sure") for _, _, b in a), [(n, b) for n, _, b in a])
if ONLY_A:
    print(f"{ok} passed, {bad} failed")
    LOG.write(f"{ok} passed, {bad} failed" + chr(10))
    LOG.close()
    sys.exit(1 if bad else 0)
b4, b9, b13 = (S.get(f"B_{k}s_unanswered", (None, None)) for k in ("04", "09", "13"))
check("B: at 4 s the wait is on the row, unconfirmed", (b4[1] or {}).get("wait") == "permission" and (b4[1] or {}).get("wait_sure") is False, b4)
check("B: by 9 s Claude Code's notice has confirmed it", (b9[0] or {}).get("sure") is True and (b9[1] or {}).get("wait_sure") is True, b9)
check("B: at 13 s it is still PERMISSION, confirmed", (b13[1] or {}).get("wait") == "permission" and (b13[1] or {}).get("wait_sure") is True, b13)
check("B: a file is shown by name", (b4[0] or {}).get("wants") == NOTE, b4)
bt = S.get("B_turn_over", (None, None))
check("B: answered, turn over: DONE, finished, nobody shown to be away yet", (bt[1] or {}).get("state") == "done" and ((bt[1] or {}).get("finished") or {}).get("away") is False, bt)
c = S.get("C_after_idle_wait", (None, None))
check("C: the idle notice a minute later marks it away", (c[0] or {}).get("state") == "idle" and ((c[1] or {}).get("finished") or {}).get("away") is True, c)
print(f"\n{ok} passed, {bad} failed")
LOG.write(f"\n{ok} passed, {bad} failed\n")
LOG.close()
sys.exit(1 if bad else 0)
