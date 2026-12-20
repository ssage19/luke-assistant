"""Letting go of speech models nobody is using (2026-12-18). The server holds about 1.7 GB, most of it speech models
loaded on first use and never released: Piper voices, Whisper models (the wake phrase, and the larger ones the voice
check or the accurate setting load), one Kokoro engine per accent. Parakeet, which hears every turn, is not managed.

Each cache reports a use with `touch(kind, name)`. Every minute, an entry unused for IDLE_S is dropped from its cache,
except the most recently used entry of each kind (the voice in use, the wake model, the accent in use), so nothing
the user relies on has to reload. Dropping only removes the cache's reference: a sentence being spoken or heard keeps
its own, so a model is never pulled out from under it; it is freed when that use ends, and loaded again on next use.
"""
import threading
import time

IDLE_S = 15 * 60
CHECK_S = 60
_LOCK = threading.Lock()
_USED = {}            # (kind, name) -> last use
_CACHES = {}          # kind -> the dict that holds that kind's models
_STATE = {"thread": None, "released": 0}


def log(msg):
    import sys
    srv = sys.modules.get("luke_server") or sys.modules.get("__main__")
    try:
        srv.log("memory: " + msg)
    except Exception:  # noqa: BLE001
        pass


def touch(kind, name):
    with _LOCK:
        _USED[(kind, name)] = time.time()


def manage(kind, cache):
    """Register a cache (a dict name -> model). Entries already in it count as used now."""
    with _LOCK:
        _CACHES[kind] = cache
        for name in list(cache):
            _USED.setdefault((kind, name), time.time())


def sweep(now=None):
    """Drop what has been idle too long. -> [(kind, name)] dropped."""
    now = now or time.time()
    out = []
    with _LOCK:
        for kind, cache in _CACHES.items():
            names = list(cache)
            if len(names) < 2:
                continue                              # the only one of its kind is the one in use: keep it
            newest = max(names, key=lambda n: _USED.get((kind, n), 0))
            for n in names:
                if n != newest and now - _USED.get((kind, n), now) > IDLE_S:
                    cache.pop(n, None)
                    _USED.pop((kind, n), None)
                    out.append((kind, n))
    if out:
        _STATE["released"] += len(out)
        try:
            import gc
            gc.collect()
        except Exception:  # noqa: BLE001
            pass
        log("released " + ", ".join(f"{k} {n}" for k, n in out) + f" (unused for {IDLE_S // 60} minutes)")
    return out


def _loop():
    while True:
        time.sleep(CHECK_S)
        try:
            sweep()
        except Exception as e:  # noqa: BLE001
            log(f"sweep: {type(e).__name__}: {e}")


def start():
    with _LOCK:
        if _STATE["thread"] is None:
            _STATE["thread"] = threading.Thread(target=_loop, name="luke-memory", daemon=True)
            _STATE["thread"].start()


def status():
    with _LOCK:
        return {"loaded": {k: sorted(map(str, c)) for k, c in _CACHES.items()}, "released": _STATE["released"]}
