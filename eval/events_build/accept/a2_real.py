"""Acceptance 2: one REAL interactive Claude Code session of our own in the scratch folder, with the hooks as they
stand in the user's settings. A watcher thread polls Luke's event table and board row five times a second and logs
every change, so the events are seen in the order Luke received them.

    ..\\work\\ptyvenv\\Scripts\\python.exe a2_real.py <out folder>
"""
import json, os, re, sys, threading, time, urllib.request
from pathlib import Path
import pyte
from winpty import PtyProcess

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
SCRATCH = r"D:\LUKE\eval\events_build\scratch"
CLAUDE = os.path.expandvars(r"%APPDATA%\npm\node_modules\@anthropic-ai\claude-code\bin\claude.exe")
COLS, ROWS = 140, 50
NOTE = "accept_%d.txt" % int(time.time())
HOLD = float(sys.argv[2]) if len(sys.argv) > 2 else 14
IDLE = float(sys.argv[3]) if len(sys.argv) > 3 else 68

def get(url):
    with urllib.request.urlopen(url, timeout=20) as r:
        return json.loads(r.read())

before_ids = {s["id"] for s in get("http://127.0.0.1:8750/session_events")["sessions"]}
env = {k: v for k, v in os.environ.items() if not k.upper().startswith("CLAUDE")}
env["LUKE_NO_LINK"] = "1"
proc = PtyProcess.spawn([CLAUDE, "--model", "haiku", "--permission-mode", "default"], cwd=SCRATCH, env=env, dimensions=(ROWS, COLS))
screen = pyte.Screen(COLS, ROWS); stream = pyte.Stream(screen); raw = []; lock = threading.Lock()

def reader():
    while True:
        try: data = proc.read(4096)
        except Exception: break
        if not data: continue
        with lock:
            raw.append(data)
            try: stream.feed(data)
            except Exception: pass
threading.Thread(target=reader, daemon=True).start()
T0 = time.time()
LOG = open(OUT / "timeline.txt", "w", encoding="utf-8")
def log(s):
    line = "[%6.1fs] %s" % (time.time() - T0, s)
    print(line, flush=True); LOG.write(line + "\n"); LOG.flush()

def shown():
    with lock:
        return "\n".join(l.rstrip() for l in screen.display).rstrip()

stop = False
MINE = {"id": None}
def watcher():
    last_e = last_b = None
    while not stop:
        try:
            t = get("http://127.0.0.1:8750/session_events")
            rows = [s for s in t["sessions"] if s["id"] not in before_ids]
            if rows:
                s = rows[0]; MINE["id"] = s["id"]
                e = {k: s.get(k) for k in ("event", "state", "tool", "wants", "sure", "reason", "failed", "bg", "bg_other")}
                if e != last_e:
                    log("LUKE GOT  " + json.dumps(e)); last_e = e
        except Exception as x:
            log("events read failed " + repr(x))
        try:
            for p in get("http://127.0.0.1:8750/board?hours=1")["projects"]:
                if p["name"] == "scratch":
                    b = {k: p.get(k) for k in ("state", "live", "wait", "wait_sure", "wants", "question")}
                    b["finished"] = bool(p.get("finished")); b["away"] = (p.get("finished") or {}).get("away")
                    if b != last_b:
                        log("BOARD ROW " + json.dumps(b)); last_b = b
        except Exception as x:
            log("board read failed " + repr(x))
        time.sleep(0.2)
threading.Thread(target=watcher, daemon=True).start()

def wait_for(pattern, timeout, flags=re.I):
    end = time.time() + timeout
    while time.time() < end:
        if re.search(pattern, shown(), flags): return True
        time.sleep(0.2)
    return False

def keys(s, pause=0.03):
    for ch in s:
        proc.write(ch); time.sleep(pause)

def snap(name):
    (OUT / ("screen_%s.txt" % name)).write_text(shown(), encoding="utf-8")

PROMPT = r"Do you want to (?:create|make|write|proceed|run)|1\. Yes"
try:
    time.sleep(6)
    s = shown(); snap("01_started")
    for _ in range(4):
        if re.search(r"trust|Yes, (?:I trust|proceed|continue)|Press Enter to continue", s, re.I) and not re.search(r"\? for shortcuts", s):
            log("ME: a start-up dialog was shown; pressed Enter"); keys("\r"); time.sleep(4); s = shown()
        else: break
    wait_for(r"for shortcuts|^\s*[>❯]", 20, re.I | re.M)
    time.sleep(1)
    log("ME: typed the request (Write a file)")
    keys("Use the Write tool to create a file named %s in the current folder containing the single word hello. Then reply with one word: done." % NOTE)
    time.sleep(0.4); keys("\r")
    got = wait_for(PROMPT, 90)
    log("ME: permission prompt %s on the session's screen; leaving it unanswered for %d s" % ("IS" if got else "is NOT", HOLD))
    snap("02_prompt")
    time.sleep(HOLD)
    log("ME: pressed Enter (Yes)")
    keys("\r")
    wait_for(r"\bdone\b", 60)
    time.sleep(4); snap("03_turn_over")
    log("ME: turn over; waiting %d s" % IDLE)
    time.sleep(IDLE)
    log("ME: typed /exit")
    keys("/exit"); time.sleep(0.5); keys("\r"); time.sleep(6)
    snap("04_after_exit")
finally:
    stop = True; time.sleep(0.5)
    try:
        if proc.isalive():
            log("session still alive: terminated our own child"); proc.terminate(force=True)
    except Exception: pass
    (OUT / "terminal_raw.txt").write_text("".join(raw), encoding="utf-8", errors="replace")
    f = Path(SCRATCH) / NOTE
    log("file written by the session exists: %s" % f.exists())
    try: f.unlink()
    except OSError: pass
    log("our session id: %s" % MINE["id"])
    LOG.close()
