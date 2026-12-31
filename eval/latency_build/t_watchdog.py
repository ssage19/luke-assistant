"""Self-recovery (luke_watchdog, 1.3.1): each part that can stop silently is stopped here, in this process, and must
come back by itself, with one log line, a growing wait when it keeps stopping, and its state in health().

Offline. Nothing real is touched: the server is a stand-in module, the wake listener never opens a microphone (its
"should I listen?" answer is scripted), the session host is never reached (its connection is scripted and it is never
started), the phone listener binds a free port on 127.0.0.1 with its log silenced, the phone helpers are stand-ins,
and Kokoro's warm-up is a stand-in.

    interface\\server-venv\\Scripts\\python.exe t_watchdog.py
"""
import contextlib
import http.client
import io
import sys
import threading
import time
import types
from pathlib import Path

IFACE = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
import luke_phone  # noqa: E402
import luke_term  # noqa: E402
import luke_triggers  # noqa: E402
import luke_voice  # noqa: E402
import luke_wake  # noqa: E402
import luke_watchdog as W  # noqa: E402

ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


def until(fn, t=5.0):
    end = time.time() + t
    while time.time() < end:
        if fn():
            return True
        time.sleep(0.05)
    return False


class Die(BaseException):
    """Ends a thread the way nothing in its own `except Exception` can catch (as a crash would)."""


_hook = threading.excepthook
threading.excepthook = lambda a: None if a.exc_type is Die else _hook(a)       # the threads this test ends on purpose


LOG = io.StringIO()
real_log = W.log
W.log = lambda msg: (LOG.write(msg + "\n"), real_log(msg))
KILL = set()


def killer(name, then):
    def f(*a, **k):
        if name in KILL:
            KILL.discard(name)
            raise Die()
        return then(*a, **k)
    return f


# ---------------------------------------------------------------- a stand-in server module
MOD = {"healthy": True, "switches": 0}


def switch_model(mode):
    MOD["switches"] += 1
    MOD["healthy"] = True
    SRV._MODEL.update(status="ready", own=True, error="")


SRV = types.SimpleNamespace(
    wake_transcribe=lambda a: ("", 1.0, -9.0), on_wake=lambda: None,
    wake_should_listen=killer("wake", lambda: False),
    _MODEL={"mode": "local:heron", "status": "ready", "own": True, "error": ""}, _SWITCH_LOCK=threading.Lock(),
    _PAGE={"awake": time.time(), "seen": time.time()}, port_open=lambda: MOD["healthy"], model_health=lambda: MOD["healthy"],
    is_local_mode=lambda m: str(m).startswith("local"), switch_model=switch_model)

# the wake listener: no microphone is ever opened (should_listen says no, or dies)
if luke_wake.sd is None:
    luke_wake.sd = object()
luke_wake.STATE["available"] = True

# the reminders watcher: something waits, and each look does nothing (or dies)
luke_triggers.POLL_S = 0.05
luke_triggers._busy = lambda: True
luke_triggers._tick_all = killer("triggers", lambda now=None: [])

# the session host: never reached, never started
HOST_STARTS = []
luke_term.secret = lambda: b"stand-in"
luke_term.ensure_host = lambda *a, **k: HOST_STARTS.append(1)


def no_host(*a, **k):
    raise OSError("no host here")


luke_term._connect = killer("session_watch", no_host)

# the phone: a free port, its log silenced, its helpers stand-ins
luke_phone.log = lambda line: None
STOP = {"phone_watch": threading.Event(), "phone_push": threading.Event()}


def helper(name):
    def run():
        STOP[name].wait()
        STOP[name].clear()
    return run


luke_phone._watch, luke_phone._pusher = helper("phone_watch"), helper("phone_push")
srv = luke_phone._Server(("127.0.0.1", 0), luke_phone.Handler)
luke_phone.PORT = srv.server_address[1]
luke_phone._STATE["srv"] = srv

# Kokoro: available, its warm-up a stand-in
WARMS = []
luke_voice.available = lambda: True
luke_voice.warm = lambda voice="": (WARMS.append(voice), True)[1]

# ---------------------------------------------------------------- start everything as the server would
luke_wake.start(SRV.wake_transcribe, SRV.wake_should_listen, SRV.on_wake)
luke_triggers.start()
luke_term.start_watch()
threading.Thread(target=srv.serve_forever, name="phone-listener", daemon=True).start()
threading.Thread(target=luke_phone._watch, name="phone-watch", daemon=True).start()
threading.Thread(target=luke_phone._pusher, name="phone-push", daemon=True).start()
W.standard(SRV)
W.check_all()
h = W.health()
check(set(h["parts"]) == {"wake", "triggers", "session_watch", "local_model", "phone_listener", "phone_watch", "phone_push", "kokoro"},
      f"every part is watched: {sorted(h['parts'])}")
check(h["ok"] and all(p["state"] == "up" for p in h["parts"].values()), "all up at the start: " +
      ", ".join(f"{k}={v['state']}" for k, v in h["parts"].items()))


def phone_answers():
    try:
        c = http.client.HTTPConnection("127.0.0.1", luke_phone.PORT, timeout=2)
        c.request("GET", "/phone/hello")
        s = c.getresponse().status
        c.close()
        return s > 0
    except OSError:
        return False


check(phone_answers(), "the phone listener answers on its port")


def kill_thread(name, how):
    """Stop the part in this process and wait until its thread is really gone."""
    how()
    return until(lambda: not W.thread_alive({"wake": "luke-wake", "session_watch": "luke-term-watch",
                                              "phone_listener": "phone-listener", "phone_watch": "phone-watch",
                                              "phone_push": "phone-push"}.get(name, name)))


# ---------------------------------------------------------------- each one: stopped, then back
for name, how in (("wake", lambda: KILL.add("wake")),
                  ("session_watch", lambda: (KILL.add("session_watch"), luke_term._kick.set())),   # its 5 s wait cut short
                  ("phone_listener", lambda: srv.shutdown()),
                  ("phone_watch", lambda: STOP["phone_watch"].set()),
                  ("phone_push", lambda: STOP["phone_push"].set())):
    check(kill_thread(name, how), f"{name}: stopped in this process")
    n = W.PIECES[name]["restarts"]
    W.check_all()
    check(W.PIECES[name]["restarts"] == n + 1 and W.PIECES[name]["state"] == "up", f"{name}: started again at the next look")
    check(until(lambda: W._alive(W.PIECES[name])), f"{name}: running again")
    check(f"{W.PIECES[name]['label']} had stopped; started again" in LOG.getvalue(), f"{name}: one log line")

check(phone_answers(), "the phone listener answers again after it was stopped")
check(not HOST_STARTS, "the session host itself was never started (only the connection is made again)")

# the reminders watcher: its dead thread used to stay in place for ever (start() then never replaced it)
KILL.add("triggers")
check(until(lambda: not luke_triggers._STATE["thread"].is_alive()), "triggers: the watcher thread died")
luke_triggers.start()
check(not luke_triggers._STATE["thread"].is_alive(), "triggers: without the watchdog, start() leaves the dead one in place")
W.check_all()
check(luke_triggers._STATE["thread"] is not None and luke_triggers._STATE["thread"].is_alive(), "triggers: running again")

# a closed listening socket: bound again on 127.0.0.1
srv.shutdown()
srv.server_close()
check(until(lambda: not W.thread_alive("phone-listener")), "phone listener: stopped and its socket closed")
check(W.check_one("phone_listener") == "waiting", "phone listener: stopped twice in a short time: the next try waits")
W.check_one("phone_listener", W.PIECES["phone_listener"]["next_try"] + 0.01)
check(luke_phone._STATE["srv"] is not srv and luke_phone._STATE["srv"].server_address[0] == "127.0.0.1",
      "phone listener: bound again, on 127.0.0.1 only")
check(until(phone_answers), "phone listener: answers again")

# ---------------------------------------------------------------- back-off: a part that keeps stopping waits longer
LOG.truncate(0); LOG.seek(0)
p = W.PIECES["wake"]
p["streak"] = 0
t0 = time.time()
waits = []
for i in range(4):
    KILL.add("wake")
    until(lambda: not W.thread_alive("luke-wake"))
    st = W.check_one("wake", t0 + i)                      # found down
    waits.append(round(p["next_try"] - (t0 + i)))
    if st == "waiting":
        check(W.health()["parts"]["wake"]["state"] == "waiting" and not W.health()["ok"], "health says it is waiting")
        W.check_one("wake", p["next_try"] + 0.01)         # its wait is over
    until(lambda: W.thread_alive("luke-wake"))
check(waits == [0, 5, 10, 20], f"waits between tries grow: {waits}")
check(LOG.getvalue().count("stopped again; the next try is in") == 3, "one line for each put-off try")
W.check_one("wake", p["last_restart"] + W.STABLE_S + 1)
check(p["streak"] == 0, "after a long quiet spell the waits start again from none")

# ---------------------------------------------------------------- the local model server
MOD["healthy"] = False
W.check_one("local_model")
check(SRV._MODEL["status"] == "ready" and MOD["switches"] == 0, "model: one missed answer is not a crash")
W.check_one("local_model")
check(until(lambda: MOD["switches"] == 1 and SRV._MODEL["status"] == "ready"), "model: two in a row, loaded again while a window is in use")
MOD["healthy"] = False
now = time.time()
W.check_one("local_model", now)
W.check_one("local_model", now + 0.1)
check(SRV._MODEL["status"] == "error" and MOD["switches"] == 1, "model: stopped again soon: put off, shown as an error so the page does not reload it meanwhile")
W.check_one("local_model", W.PIECES["local_model"]["next_try"] + 0.1)
check(until(lambda: MOD["switches"] == 2 and SRV._MODEL["status"] == "ready"), "model: loaded again once the wait is over")
SRV._PAGE["awake"] = 0
MOD["healthy"] = False
W.PIECES["local_model"]["last_restart"] = 0
W.check_one("local_model"); W.check_one("local_model")
check(SRV._MODEL["status"] == "down" and MOD["switches"] == 2, "model: with no window in use it is left down (loaded when one opens, as before)")
SRV._MODEL.update(mode="claude", status="ready")
check(W.check_one("local_model") == "off", "model: not watched while Claude answers")

# ---------------------------------------------------------------- Kokoro
import luke_speak  # noqa: E402
import numpy as np  # noqa: E402


class Piper:
    def synthesize_wav(self, said, wf, syn_config=None):
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(22050)
        wf.writeframes((np.sin(np.arange(4410) / 5.0) * 8000).astype(np.int16).tobytes())


TRIES = []


def broken(said, voice, scale, alive):
    TRIES.append(said)
    raise RuntimeError("stand-in engine failure")


luke_voice.wav = broken
luke_speak.SRV = types.SimpleNamespace(PiperVoice=Piper, np=np, CONFIG={"speech": {"length_scale": 1.0, "sentence_silence": 0.1}},
                                       DEFAULT_VOICE="en_GB-alan-medium", _SYNTH_LOCK=threading.Lock(), SynthesisConfig=None,
                                       luke_say=None, MODELS=IFACE / "voice" / "models", _VOICES={})
luke_speak.get_voice = lambda name: Piper()
luke_speak.piper_names = lambda: {"en_GB-alan-medium"}
with contextlib.redirect_stderr(io.StringIO()):
    a = luke_speak.synth_wav("Heron Yard is ready.", "kokoro-george (British)")
    b = luke_speak.synth_wav("Kestrel Forge is done.", "kokoro-george (British)")
check(bool(a) and bool(b), "kokoro: Piper speaks when Kokoro fails")
check(len(TRIES) == 1, f"kokoro: after one failure it is not tried again on every sentence ({len(TRIES)} tries)")
check(W.health()["parts"]["kokoro"]["error"] == "RuntimeError", "kokoro: health names the error's type, never its text")
luke_voice.wav = lambda said, voice, scale, alive: luke_speak._silent_wav(0.3, 24000)
W.check_one("kokoro")
check(WARMS and W.usable("kokoro") and W.PIECES["kokoro"]["restarts"] >= 1, "kokoro: loaded again (one word through it) and in use again")
luke_speak.synth_wav("Wren Mill is quiet.", "kokoro-george (British)")
check(len(TRIES) == 1, "kokoro: speaks with Kokoro again")

# ---------------------------------------------------------------- the watchdog's own loop
W.CHECK_S = 0.1
W.PIECES["wake"].update(streak=0, last_restart=0)
n = W.PIECES["wake"]["restarts"]
W.start()
KILL.add("wake")
check(until(lambda: W.PIECES["wake"]["restarts"] == n + 1, 4) and until(lambda: W.thread_alive("luke-wake"), 3),
      "the watchdog's own thread brings a part back by itself")
check(W.health()["watching"], "health says the watchdog is running")

print(f"\n{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
