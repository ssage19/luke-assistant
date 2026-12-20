"""The waiting Claude process is renewed before it ages out (luke_claude.refresh, 2026-12-18), so the first reply after a
quiet spell starts from a waiting process (first word 1.1 s) instead of a cold start (2.0 s). Offline: the process is a
stand-in; nothing is started.
    python t_standby.py
"""
import sys
import time
from pathlib import Path

IFACE = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
import luke_claude as C  # noqa: E402

ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    if not c:
        print("FAIL", what)


class Proc:
    n = 0

    def __init__(self):
        Proc.n += 1
        self.id, self.dead = Proc.n, False

    def poll(self):
        return 0 if self.dead else None

    def kill(self):
        self.dead = True

    terminate = kill

    def wait(self, timeout=None):
        return 0


C._spawn = lambda model, system, effort="", prov=None: Proc()          # 2026-12-18: _spawn also takes the provider
C._kill = lambda p: p.kill() if p else None
KEY = ("claude_code", "sonnet", "", "h1")     # 2026-12-18 (changed on purpose): the provider leads the key

check(C.refresh() is False, "nothing waiting: nothing renewed")
C.prepare(KEY, "sonnet", "SYSTEM", "")
first = C._STANDBY["proc"]
check(C._STANDBY.get("args") == ("sonnet", "SYSTEM", ""), "the waiting process remembers how it was started")
check(C.refresh() is False and C._STANDBY["proc"] is first, "a young one is kept")
C._STANDBY["t"] -= C.STANDBY_MAX_S - 60
check(C.refresh() is True and C._STANDBY["proc"] is not first and first.dead, "an ageing one is replaced, the old one stopped")
check(C._STANDBY["key"] == KEY and time.time() - C._STANDBY["t"] < 5, "same instructions, fresh start time")
proc, warm = C._take(KEY, "sonnet", "SYSTEM", "")
check(warm and proc.id == Proc.n, "the next reply takes the renewed process (warm)")
C.prepare(KEY, "sonnet", "SYSTEM", "")
C._STANDBY["proc"].dead = True
C._STANDBY["t"] -= C.STANDBY_MAX_S
check(C.refresh() is False, "a process that already ended is not renewed (the next reply starts one)")
C.drop()
check(C.refresh() is False and not C._STANDBY, "after drop (no window): nothing waits, nothing is renewed")

# warm(): a process waiting for exactly the instructions the next reply will use (the key reply() makes)
import hashlib  # noqa: E402
import threading  # noqa: E402
started = []
C.prepare = lambda key, model, system, effort="": (started.append(key), C._STANDBY.update(key=key, proc=Proc(), t=time.time(), args=(model, system, effort)))
real_thread = threading.Thread
C.threading.Thread = lambda target, args=(), daemon=None: type("T", (), {"start": lambda self: target(*args)})()
msgs = [{"role": "system", "content": "PERSONA"}, {"role": "user", "content": "hello"}]
reply_key = ("claude_code", "opus", "low", hashlib.sha256((C.render(msgs)[0] + C.ADDENDUM).encode("utf-8")).hexdigest())
check(C.warm("PERSONA", "opus", "low") is True and started[-1] == reply_key, "warm starts one with the very key reply() will look for")
check(C.warm("PERSONA", "opus", "low") is False and len(started) == 1, "a matching one already waits: nothing more is started")
check(C.warm("PERSONA", "sonnet", "") is True and started[-1][1] == "sonnet", "another model: a new one")
n0 = len(started)
check(C.DEFAULT_MODEL == "sonnet" and C.warm("PERSONA", "nonsense", "extreme") is False and len(started) == n0,
      "unknown model and effort fall back as reply() does (to the default, which is already waiting)")
C.threading.Thread = real_thread
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
