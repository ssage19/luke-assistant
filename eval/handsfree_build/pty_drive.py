"""Runs one program in a pseudo-terminal and does what a command file says, so a real interactive Claude Code session
of our own (scratch folders only) can be held without a visible window.

    ptyvenv\\python pty_drive.py <out folder> <cwd> <program> [args...]

Commands are lines appended to <out folder>\\cmd.txt:
    keys <text>          type the text            enter            press Enter
    wait <seconds> <re>  wait until the screen matches            screen <name>    save the screen to screen_<name>.txt
    sleep <seconds>      quit                     end the program (/exit is typed by the caller) and stop
The screen is also saved to screen_last.txt every second. pid.txt holds the process id of the program.
"""
import os
import re
import sys
import threading
import time
from pathlib import Path

import pyte
from winpty import PtyProcess

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
CWD = sys.argv[2]
CMD = sys.argv[3:]
COLS, ROWS = 150, 50
env = {k: v for k, v in os.environ.items() if not k.upper().startswith("CLAUDE")}      # a session of its own, not a child of this one
for kv in os.environ.get("PTY_ENV", "").split(";"):
    if "=" in kv:
        k, v = kv.split("=", 1)
        env[k] = v
proc = PtyProcess.spawn(CMD, cwd=CWD, env=env, dimensions=(ROWS, COLS))
(OUT / "pid.txt").write_text(str(proc.pid), encoding="utf-8")
screen = pyte.Screen(COLS, ROWS)
stream = pyte.Stream(screen)
lock = threading.Lock()
alive = True


def reader():
    global alive
    while True:
        try:
            data = proc.read(4096)
        except Exception:  # noqa: BLE001
            alive = False
            break
        if data:
            with lock:
                try:
                    stream.feed(data)
                except Exception:  # noqa: BLE001
                    pass


def shown():
    with lock:
        return "\n".join(line.rstrip() for line in screen.display).rstrip()


def saver():
    while True:
        try:
            (OUT / "screen_last.txt").write_text(shown(), encoding="utf-8")
        except OSError:
            pass
        time.sleep(1)


threading.Thread(target=reader, daemon=True).start()
threading.Thread(target=saver, daemon=True).start()
cmdfile = OUT / "cmd.txt"
cmdfile.touch()
log = open(OUT / "log.txt", "a", encoding="utf-8")
done = 0
T0 = time.time()
while True:
    lines = cmdfile.read_text(encoding="utf-8").splitlines()
    if done >= len(lines):
        if not alive and not proc.isalive():
            log.write(f"[{time.time() - T0:6.1f}] program ended\n")
            log.flush()
            (OUT / "ended.txt").write_text(str(proc.exitstatus), encoding="utf-8")
            break
        time.sleep(0.3)
        continue
    line = lines[done]
    done += 1
    verb, _, rest = line.partition(" ")
    log.write(f"[{time.time() - T0:6.1f}] {line}\n")
    log.flush()
    if verb == "keys":
        for ch in rest:
            proc.write(ch)
            time.sleep(0.02)
    elif verb == "enter":
        proc.write("\r")
    elif verb == "sleep":
        time.sleep(float(rest))
    elif verb == "wait":
        secs, _, pat = rest.partition(" ")
        end = time.time() + float(secs)
        ok = False
        while time.time() < end:
            if re.search(pat, shown(), re.I | re.M):
                ok = True
                break
            time.sleep(0.2)
        log.write(f"[{time.time() - T0:6.1f}]   -> {'matched' if ok else 'TIMED OUT'}\n")
        log.flush()
    elif verb == "screen":
        (OUT / f"screen_{rest.strip() or 'x'}.txt").write_text(shown(), encoding="utf-8")
    elif verb == "quit":
        try:
            proc.terminate(force=True)
        except Exception:  # noqa: BLE001
            pass
        (OUT / "ended.txt").write_text("quit", encoding="utf-8")
        break
