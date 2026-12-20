"""A stand-in for Claude Code in a terminal, for testing Luke's session host on Linux and macOS (t_posix_host.py).
It is never Claude Code and talks to nothing: it draws screens shaped like Claude Code's (the input box, a working
line, a numbered permission prompt with its footer) so luke_screen.classify reads them as it reads the real ones.

    "please write"  -> a "Create file" permission prompt; 1 writes notes.txt in the folder, 3 declines
    "flood"         -> about 700 KB of numbered lines (the host keeps 512 KB of output to replay)
    "badbytes"      -> bytes that are not UTF-8 (the host must carry on)
    "/exit"         -> ends with exit code 0
    anything else   -> "You said: <text>" after a second of "esc to interrupt"
It writes ~/.claude/sessions/<pid>.json as Claude Code does (HOME is a test folder), and redraws on SIGWINCH with the
size it was given.
"""
import json
import os
import signal
import sys
import termios
import time
import tty
import uuid

RULE = "─" * 40
CONV = str(uuid.uuid4())
history = ["✻ Stand-in Code (not Claude Code)", "  args: " + " ".join(sys.argv[1:]), "  cwd: " + os.getcwd()]
state = {"prompt": False}


def out(s):
    os.write(1, s.encode("utf-8"))


def size():
    try:
        c, r = os.get_terminal_size(0)
        return f"size {c}x{r}"
    except OSError:
        return "size ?"


def paint(lines):
    """Clear and draw, the last line on the bottom row (as Claude Code's input box sits at the bottom)."""
    try:
        rows = os.get_terminal_size(0).lines
    except OSError:
        rows = 24
    lines = ([""] * max(0, rows - len(lines)) + lines)[-rows:]
    out("\x1b[2J\x1b[H" + "\r\n".join(lines))


def draw():
    lines = list(history[-12:]) + ["", "  " + size()]
    if state["prompt"]:
        lines += [RULE, " Create file", " " + "╌" * 30, "  notes.txt", " " + "╌" * 30,
                  " Do you want to create notes.txt?", " ❯ 1. Yes", "   2. Yes, allow all edits during this session",
                  "   3. No", "", " Esc to cancel · Tab to amend"]
    else:
        lines += [RULE, "❯ ", RULE, "  ? for shortcuts"]
    paint(lines)


def working(text):
    paint(history[-12:] + ["", "✻ Thinking… (esc to interrupt)"])
    time.sleep(1.0)
    history.append("⏺ You said: " + text)
    draw()


def main():
    d = os.path.join(os.path.expanduser("~"), ".claude", "sessions")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, f"{os.getpid()}.json"), "w", encoding="utf-8") as f:
        json.dump({"pid": os.getpid(), "sessionId": CONV, "cwd": os.getcwd()}, f)
    old = termios.tcgetattr(0)
    tty.setraw(0)
    signal.signal(signal.SIGWINCH, lambda *a: draw())
    draw()
    buf = b""
    try:
        while True:
            try:
                ch = os.read(0, 4096)
            except InterruptedError:
                continue
            if not ch:
                return 0
            if state["prompt"]:
                k = ch[:1]
                if k in (b"1", b"2"):
                    with open("notes.txt", "w", encoding="utf-8") as f:
                        f.write("written by the stand-in\n")
                    history.append("⏺ Wrote notes.txt")
                    state["prompt"] = False
                    draw()
                elif k in (b"3", b"\x1b"):
                    history.append("⏺ Declined")
                    state["prompt"] = False
                    draw()
                continue
            buf += ch
            while b"\r" in buf:
                line, buf = buf.split(b"\r", 1)
                text = line.replace(b"\x1b[200~", b"").replace(b"\x1b[201~", b"").decode("utf-8", "replace").strip()
                if text == "/exit":
                    out("\r\nBye\r\n")
                    return 0
                if text == "please write":
                    state["prompt"] = True
                    draw()
                elif text == "flood":
                    for i in range(9000):
                        out(f"flood line {i:05d} " + "x" * 64 + "\r\n")
                    history.append("⏺ flooded")
                    draw()
                elif text == "badbytes":
                    os.write(1, b"\xff\xfe\xc3(\r\n")
                    history.append("⏺ bad bytes sent")
                    draw()
                elif text:
                    working(text)
    finally:
        termios.tcsetattr(0, termios.TCSADRAIN, old)


if __name__ == "__main__":
    sys.exit(main())
