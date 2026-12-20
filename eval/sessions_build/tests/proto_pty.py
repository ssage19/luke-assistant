"""Prototype: run claude in ConPTY in a scratch folder, feed pyte, dump screens. Usage: proto_pty.py <folder> [keys...]
keys: "wait:N", "type:text", "enter", "key:1", "dump", "esc" """
import os, sys, time, threading, shutil
from pathlib import Path
from winpty import PtyProcess
import pyte

folder = sys.argv[1]
exe = str(Path(shutil.which("claude.cmd")).parent / "node_modules/@anthropic-ai/claude-code/bin/claude.exe")
env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("CLAUDECODE", "CLAUDE_CODE_", "CLAUDE_PID", "CLAUDE_EFFORT"))}
env["TERM"] = "xterm-256color"
env["COLORTERM"] = "truecolor"
rows, cols = 40, 120
p = PtyProcess.spawn([exe, "--model", "haiku"], cwd=folder, env=env, dimensions=(rows, cols))
print("pid", p.pid, flush=True)
scr = pyte.Screen(cols, rows)
st = pyte.ByteStream(scr) if False else pyte.Stream(scr)
lock = threading.Lock()
raw = []


def reader():
    while True:
        try:
            d = p.read(65536)
        except EOFError:
            break
        with lock:
            raw.append(d)
            st.feed(d)


threading.Thread(target=reader, daemon=True).start()


def dump(tag):
    with lock:
        lines = [l.rstrip() for l in scr.display]
    while lines and not lines[-1]:
        lines.pop()
    print(f"===== {tag} (cursor {scr.cursor.y},{scr.cursor.x})")
    print("\n".join(lines), flush=True)


for k in sys.argv[2:]:
    if k.startswith("wait:"):
        time.sleep(float(k[5:]))
    elif k.startswith("type:"):
        p.write(k[5:])
    elif k == "enter":
        p.write("\r")
    elif k.startswith("key:"):
        p.write(k[4:])
    elif k == "esc":
        p.write("\x1b")
    elif k == "down":
        p.write("\x1b[B")
    elif k == "dump":
        dump(k)
dump("final")
Path(folder, "_raw.txt").write_text("".join(raw), encoding="utf-8")
p.terminate(force=True)
print("alive", p.isalive())
