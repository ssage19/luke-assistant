"""Small state files that let Luke pick up where he was after a restart (2026-12-17).

Each user is a `Store`: it reads one JSON file once at start, and after a change writes a fresh snapshot at most every
`every` seconds (one timer per burst of changes, so a busy minute costs a few writes, not hundreds). Writes are atomic
(a temporary file, then a rename: a crash leaves the old file or the new one, never half of one); a new file is made
readable by this Windows user only. Nothing here raises: a store that cannot be read starts empty, one that cannot be
written says so once in the server log and keeps trying on later changes.

A store is off until `enable()`: the test suites import the modules that use it without touching any file.
"""
import json
import os
import threading
import time
from pathlib import Path


class Store:
    def __init__(self, name, snapshot, every=3.0):
        self.name = name                    # for log lines only
        self.snapshot = snapshot            # () -> a JSON-able object, called under no lock of ours
        self.every = every
        self.path = None
        self._lock = threading.Lock()
        self._wlock = threading.Lock()      # one write at a time (the timer's and a caller's own flush used to collide)
        self._gen = 0                       # taken before each snapshot: an older snapshot never overwrites a newer one
        self._written = 0
        self._timer = None
        self._warned = False
        self.writes = 0

    def enable(self, path):
        """Start saving to `path`. Returns what it holds (None when there is no file, or it cannot be read)."""
        self.path = Path(path)
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as e:
            print(f"state: {self.path.name} could not be read ({type(e).__name__}); starting without it")
            return None
        return data

    def disable(self):
        with self._lock:
            self.path = None
            if self._timer:
                self._timer.cancel()
                self._timer = None

    def changed(self):
        """Something changed: write within `every` seconds."""
        if self.path is None:
            return
        with self._lock:
            if self._timer is not None:
                return
            self._timer = threading.Timer(self.every, self.flush)
            self._timer.daemon = True
            self._timer.start()

    def flush(self):
        with self._lock:
            self._timer = None
            path = self.path
            self._gen += 1
            gen = self._gen
        if path is None:
            return False
        try:
            body = json.dumps(self.snapshot(), ensure_ascii=False, separators=(",", ":"))
        except Exception as e:  # noqa: BLE001
            self._warn(f"could not be made ({type(e).__name__})")
            return False
        # The snapshot is taken outside our locks (it takes its owner's lock, and owners flush while holding it);
        # the write itself is serialised, and a snapshot older than the one already on disk is not written.
        with self._wlock:
            if gen < self._written:
                return True
            new = not path.exists()
            tmp = path.with_name(path.name + ".tmp")
            try:
                tmp.write_text(body, encoding="utf-8")
                if os.name != "nt":
                    restrict(tmp)        # a rename carries the new file's mode: limit it before, or each save undoes it
                os.replace(tmp, path)
            except OSError as e:
                self._warn(f"could not be written ({type(e).__name__})")
                return False
            self._written = gen
            self.writes += 1
            self._warned = False
            if new:
                restrict(path)
            return True

    def remove(self):
        """Delete the file (for example when nobody is left to read what it keeps)."""
        if self.path is None:
            return
        try:
            self.path.unlink()
        except OSError:
            pass

    def _warn(self, what):
        if not self._warned:
            self._warned = True
            print(f"state: {self.name} {what}")


def write_json(path, data, indent=1, ascii=True, private=False):
    """Write `data` to `path` as JSON in one step: a temporary file beside it, then a rename, so a crash leaves the old
    file or the new one, never half of one. The one copy of what each small store used to do by hand. private: this
    user only, set before the rename (a rename carries the file's mode). Raises OSError like the code it replaced."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=indent, ensure_ascii=ascii), encoding="utf-8")
    if private:
        restrict(tmp)
    os.replace(tmp, path)


def restrict(path):
    """This user only (as luke_phone.json and the host secret): icacls on Windows, chmod 600 elsewhere."""
    try:
        import luke_platform
        return luke_platform.restrict(Path(path))
    except Exception:  # noqa: BLE001
        return False


def fresh(t, max_age, now=None):
    """True when a saved time `t` is a number no older than `max_age` seconds (and not in the future by more than a minute)."""
    now = time.time() if now is None else now
    return isinstance(t, (int, float)) and -60 < now - t < max_age
