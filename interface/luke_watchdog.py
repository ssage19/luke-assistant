"""Luke's watchdog (1.3.1): the parts of his server that can stop without anyone noticing are looked at every few
seconds, and one that has stopped is started again, with a growing wait between tries and one log line each time.

Watched (registered by standard(), called from luke_server.main()):
  wake            the "Luke, wake up" listener thread (luke_wake), when a microphone library is there
  triggers        the watcher for reminders, timed and chained instructions (luke_triggers), while anything waits
  session_watch   the server's connection to the session host (luke_term._watch). Only the connection is made again:
                  the host itself is never restarted here, because that would end every session in it.
  local_model     the local model server (llama-server on 8080), only one this server started and only while a local
                  model is chosen; it is loaded again only while a window is in use (otherwise it stays down, as before)
  phone_listener, phone_watch, phone_push   the phone API on 8755 and its two helpers (luke_phone), once started
  kokoro          the Kokoro voice engine: a failure reported by luke_speak drops the engine, Piper speaks meanwhile,
                  and the engine is loaded again (and tried on one word) after the wait

GET /health still answers "ok"; GET /health?parts=1 gives health() as JSON: each part's state, how many times it was
started again, when, and the last error's type (never its text: it can hold a path).

Waits between tries: 0 s for the first restart, then 5, 10, 20 ... up to 300 s while a part keeps stopping again within
STABLE_S of its last restart; a part that has stayed up for STABLE_S starts again from no wait. stdlib only.
"""
import sys
import threading
import time

CHECK_S = 5.0
STABLE_S = 600.0
WAITS = (0, 5, 10, 20, 40, 80, 160, 300)

_LOCK = threading.Lock()
PIECES = {}                      # name -> dict (see register)
_THREAD = [None]


def log(msg):
    try:
        print(time.strftime("%H:%M:%S"), "watchdog:", msg, file=sys.stderr, flush=True)
    except Exception:  # noqa: BLE001
        pass


def register(name, label, alive, restart, enabled=None, hold=None):
    """alive() -> bool; restart() -> True/None when it was started again (False or an exception: it was not);
    enabled() -> bool (False: not watched now, shown as "off"); hold(wait_s): told when a restart is put off (the local
    model uses it so the page does not load it again during the wait)."""
    with _LOCK:
        PIECES[name] = {"name": name, "label": label, "alive": alive, "restart": restart, "enabled": enabled or (lambda: True),
                        "hold": hold, "restarts": 0, "streak": 0, "last_restart": 0.0, "next_try": 0.0, "down_since": 0.0,
                        "error": "", "state": "unknown", "reported": False}


def report(name, err=None):
    """A part says it has failed (Kokoro: an exception while speaking). It is then down until the watchdog's next look
    starts it again (never in the caller's thread: loading Kokoro takes seconds, and the caller is a reply being spoken)."""
    p = PIECES.get(name)
    if not p:
        return
    with _LOCK:
        first = not p["reported"]
        p["reported"] = True
        if err is not None:
            p["error"] = type(err).__name__
    if first:
        log(f"{p['label']} failed ({p['error'] or 'no reason given'}); it is set aside until it is started again")


def usable(name):
    """False while a reported failure waits for its restart (the caller then uses its fallback at once)."""
    p = PIECES.get(name)
    return not (p and p["reported"])


def _alive(p):
    if p["reported"]:
        return False
    try:
        return bool(p["alive"]())
    except Exception as e:  # noqa: BLE001
        p["error"] = type(e).__name__
        return False


def check_one(name, now=None):
    """Look at one part; start it again if it is down and its wait is over. -> its state."""
    p = PIECES.get(name)
    if not p:
        return "unknown"
    now = now or time.time()
    try:
        on = bool(p["enabled"]())
    except Exception:  # noqa: BLE001
        on = False
    if not on:
        p["state"] = "off"
        return "off"
    if _alive(p):
        if p["state"] != "up" and p["down_since"]:
            p["down_since"] = 0.0
        if p["streak"] and now - p["last_restart"] > STABLE_S:
            p["streak"] = 0
        p["state"] = "up"
        return "up"
    if not p["down_since"]:
        p["down_since"] = now
        if now - p["last_restart"] > STABLE_S:
            p["streak"] = 0
        wait = WAITS[min(p["streak"], len(WAITS) - 1)]
        p["next_try"] = now + wait
        if wait and p["hold"]:
            try:
                p["hold"](wait)
            except Exception:  # noqa: BLE001
                pass
        if wait:
            log(f"{p['label']} stopped again; the next try is in {wait} s")
    if now < p["next_try"]:
        p["state"] = "waiting"
        return "waiting"
    p["streak"] += 1
    p["last_restart"] = now
    p["restarts"] += 1
    try:
        ok = p["restart"]()
    except Exception as e:  # noqa: BLE001
        ok = False
        p["error"] = type(e).__name__
    if ok is False:
        wait = WAITS[min(p["streak"], len(WAITS) - 1)] or WAITS[1]
        p["next_try"] = now + wait
        p["state"] = "waiting"
        log(f"{p['label']} could not be started again ({p['error'] or 'no reason given'}); the next try is in {wait} s")
        if p["hold"]:
            try:
                p["hold"](wait)
            except Exception:  # noqa: BLE001
                pass
        return "waiting"
    p["reported"] = False
    p["down_since"] = 0.0
    p["state"] = "up"
    log(f"{p['label']} had stopped; started again (time {p['restarts']})")
    return "up"


def check_all(now=None):
    for name in list(PIECES):
        try:
            check_one(name, now)
        except Exception as e:  # noqa: BLE001
            log(f"{name}: the check failed ({type(e).__name__})")


def _loop():
    while True:
        time.sleep(CHECK_S)
        check_all()


def start():
    if _THREAD[0] and _THREAD[0].is_alive():
        return
    th = threading.Thread(target=_loop, name="luke-watchdog", daemon=True)
    _THREAD[0] = th
    th.start()


def health():
    out = {}
    for name, p in list(PIECES.items()):
        out[name] = {"state": p["state"], "label": p["label"], "restarts": p["restarts"],
                     "last_restart": round(p["last_restart"]) or None, "error": p["error"] or None}
        if p["state"] == "waiting":
            out[name]["next_try_s"] = max(0, round(p["next_try"] - time.time()))
    return {"ok": all(v["state"] in ("up", "off", "unknown") for v in out.values()),
            "watching": bool(_THREAD[0] and _THREAD[0].is_alive()), "parts": out}


# ------------------------------------------------------------------------------------------------ what is watched
def thread_alive(name):
    return any(t.name == name and t.is_alive() for t in threading.enumerate())


def _thread(target, name, *args):
    threading.Thread(target=target, args=args, name=name, daemon=True).start()
    return True


def standard(SRV):
    """Register the usual parts. SRV is the luke_server module. Each part's checks only read state; nothing here
    starts anything that was not running before."""
    import luke_wake
    register("wake", "the wake-phrase listener", lambda: thread_alive("luke-wake"),
             lambda: luke_wake.start(SRV.wake_transcribe, SRV.wake_should_listen, SRV.on_wake),
             enabled=lambda: bool(luke_wake.STATE.get("available")))

    import luke_triggers

    def trig_alive():
        th = luke_triggers._STATE.get("thread")
        if th is not None:
            return th.is_alive()
        try:
            return not luke_triggers._busy()          # nothing waits: no watcher is needed
        except Exception:  # noqa: BLE001
            return True

    def trig_restart():
        with luke_triggers._LOCK:
            th = luke_triggers._STATE.get("thread")
            if th is not None and not th.is_alive():
                luke_triggers._STATE["thread"] = None    # a dead watcher left behind: start() would never replace it
        luke_triggers.start()
        th = luke_triggers._STATE.get("thread")
        return th is None or th.is_alive()
    register("triggers", "the reminders and instructions watcher", trig_alive, trig_restart)

    import luke_term
    register("session_watch", "the connection to the session host", lambda: thread_alive("luke-term-watch"),
             lambda: _thread(luke_term._watch, "luke-term-watch"))       # the connection only: the host is never restarted

    strikes, dead = [0], [False]

    def model_on():
        M = SRV._MODEL
        on = M.get("mode") not in (None, "claude", "api") and bool(M.get("own")) and SRV.is_local_mode(M.get("mode"))
        if not on:
            dead[0] = False
        return on

    def model_alive():
        if dead[0]:
            return False                                  # found stopped; waiting for its restart
        M = SRV._MODEL
        if M.get("status") != "ready" or SRV._SWITCH_LOCK.locked():
            strikes[0] = 0
            return True                                   # loading, stopping, asleep or in error: not ours to judge
        if SRV.port_open() and SRV.model_health():
            strikes[0] = 0
            return True
        strikes[0] += 1
        dead[0] = strikes[0] >= 2                         # twice in a row (10 s): one slow answer is not a crash
        return not dead[0]

    def model_hold(wait):
        SRV._MODEL.update(status="error", error="The model stopped. Trying again shortly.", since=time.time())

    def model_restart():
        strikes[0], dead[0] = 0, False
        mode = SRV._MODEL.get("mode")
        if time.time() - SRV._PAGE.get("awake", 0) > 60:
            SRV._MODEL.update(status="down", since=time.time())     # no window in use: loaded when one opens, as before
            return True
        SRV._MODEL.update(status="loading", error="", since=time.time())
        return _thread(SRV.switch_model, "luke-model-restart", mode)
    register("local_model", "the local model server", model_alive, model_restart, enabled=model_on, hold=model_hold)

    import luke_phone

    def phone_on():
        return luke_phone._STATE.get("srv") is not None

    def listener_restart():
        s = luke_phone._STATE["srv"]
        try:
            gone = s.socket.fileno() < 0
        except (OSError, ValueError):
            gone = True
        if gone:                                          # its socket was closed: bind 127.0.0.1 again
            s = luke_phone._Server((luke_phone.BIND, luke_phone.PORT), luke_phone.Handler)
            luke_phone._STATE["srv"] = s
        return _thread(s.serve_forever, "phone-listener")
    register("phone_listener", "the phone listener", lambda: thread_alive("phone-listener"), listener_restart, enabled=phone_on)
    register("phone_watch", "the phone's board watcher", lambda: thread_alive("phone-watch"),
             lambda: _thread(luke_phone._watch, "phone-watch"), enabled=phone_on)
    register("phone_push", "the phone's notification sender", lambda: thread_alive("phone-push"),
             lambda: _thread(luke_phone._pusher, "phone-push"), enabled=phone_on)

    import luke_voice

    def kokoro_restart():
        with luke_voice._LOCK:
            luke_voice._TTS.clear()                       # a broken engine is let go; the next one is loaded fresh
        voice = next(iter(luke_voice.VOICES))
        return bool(luke_voice.warm(voice))               # one word through it before Kokoro speaks again
    register("kokoro", "the Kokoro voice", lambda: True, kokoro_restart, enabled=luke_voice.available)
