"""The next Claude process is ready for the next turn (luke_claude, 1.3.1). Offline: the processes are stand-ins and
nothing is started or sent.

  1. After a reply that was stopped (STOP, or he spoke over Luke) a process is started for the next turn, as after a
     finished reply: his next words used to find nothing waiting (Sonnet's first word 2.0 s cold against 1.1 s).
  2. After an error nothing new is started (a new process would most likely fail the same way).
  3. When the page asked for other instructions while a reply ran (warm(), e.g. a note was added), the process started
     after the reply is for those newer instructions, not for the ones the reply used.
  4. drop() forgets what was asked for.

    python t_claude_next.py
"""
import hashlib
import io
import json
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
    print(("ok   " if c else "FAIL ") + what)


GOOD = [{"type": "system", "subtype": "init", "model": "claude-sonnet", "apiKeySource": "none"},
        {"type": "stream_event", "event": {"delta": {"type": "text_delta", "text": "Hello."}}},
        {"type": "result", "subtype": "success", "usage": {"output_tokens": 2}}]
ERROR = [{"type": "result", "subtype": "error_during_execution", "is_error": True, "result": "overloaded"}]


class Proc:
    n = 0

    def __init__(self, lines=()):
        Proc.n += 1
        self.id, self.dead = Proc.n, False
        self.stdin = io.StringIO()
        self.stdout = iter([json.dumps(x) + "\n" for x in lines])

    def poll(self):
        return 0 if self.dead else None

    def kill(self):
        self.dead = True


SCRIPT = {"lines": GOOD}
PREPARED = []
C._spawn = lambda model, system, effort="", prov=None, tools=None: Proc(SCRIPT["lines"])
C._kill = lambda p: p.kill() if p else None
C.provider = lambda: "claude_code"
real_prepare = C.prepare


def spy_prepare(key, model, system, effort=""):
    PREPARED.append((key, system))
    real_prepare(key, model, system, effort)


C.prepare = spy_prepare
C.threading = type("T", (), {"Thread": lambda target, args=(), daemon=None, **k: type("X", (), {"start": lambda self: target(*args)})()})
MSGS = [{"role": "system", "content": "PERSONA"}, {"role": "user", "content": "hello"}]


def key_for(system):
    return ("claude_code", "sonnet", "", hashlib.sha256((system + C.ADDENDUM).encode("utf-8")).hexdigest())


# 1. stopped before a word came: the next process is started all the same
C._STANDBY.clear(); PREPARED.clear()
SCRIPT["lines"] = []
holder = {}
gen = C.reply(MSGS, "sonnet", 100, holder)
C.stop(holder)
out = list(gen)
check(not any(k == "error" for k, _ in out), "a stopped reply reports no error")
check(len(PREPARED) == 1 and PREPARED[0][0] == key_for("PERSONA"), "after STOP a process for the same instructions is started")
check(bool(C._STANDBY.get("proc")) and C._STANDBY["proc"].poll() is None, "and it is waiting")
SCRIPT["lines"] = GOOD
proc, warm = C._take(key_for("PERSONA"), "sonnet", "PERSONA" + C.ADDENDUM, "")
check(warm, "the turn after he spoke over Luke takes the waiting process (warm)")

# 2. an error: nothing new
C._STANDBY.clear(); PREPARED.clear()
SCRIPT["lines"] = ERROR
out = list(C.reply(MSGS, "sonnet", 100, {}))
check(any(k == "error" for k, _ in out), "the error is reported")
check(not PREPARED and not C._STANDBY, "after an error no process is started")

# 3. a finished reply: same instructions as before, or the newer ones the page asked for meanwhile
C._STANDBY.clear(); PREPARED.clear(); C._WANT.clear()
SCRIPT["lines"] = GOOD
out = list(C.reply(MSGS, "sonnet", 100, {}))
check(any(k == "done" for k, _ in out) and len(PREPARED) == 1 and PREPARED[0][0] == key_for("PERSONA"),
      "a finished reply: a process for the same instructions")

C._STANDBY.clear(); PREPARED.clear()
gen = C.reply(MSGS, "sonnet", 100, {})
first = next(gen)                                         # the reply is running ...
C.warm("PERSONA plus a new note", "sonnet", "")           # ... and the page asks for the new instructions
n_warm = len(PREPARED)
rest = list(gen)
check(first[0] == "text" and any(k == "done" for k, _ in rest), "the reply finished")
check(n_warm == 1 and PREPARED[0][0] == key_for("PERSONA plus a new note"), "warm() started one for the new instructions")
check(len(PREPARED) == 2 and PREPARED[-1][0] == key_for("PERSONA plus a new note"),
      "the one started after the reply is for the newer instructions, not the reply's own")
check(C._STANDBY.get("key") == key_for("PERSONA plus a new note"), "so the process waiting is the one the next turn will use")

C._STANDBY.clear(); PREPARED.clear()
C._WANT.update(t=time.time() - 3600)                     # asked for long before this reply: the reply's own are newer
list(C.reply(MSGS, "sonnet", 100, {}))
check(PREPARED and PREPARED[-1][0] == key_for("PERSONA"), "instructions asked for before the reply began do not override it")

# 4. drop
C.warm("PERSONA", "sonnet", "")
C.drop()
check(not C._WANT and not C._STANDBY, "drop() forgets what was asked for and stops what waits")

print(f"\n{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
