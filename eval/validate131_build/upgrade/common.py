"""Shared helpers for the 1.3.1 upgrade check (trial install on the real 1.3.0 release -> 1.3.1 RC from D:\\LUKE 8a21452,
roll back, upgrade again). Adapted from eval/validate_build/check1/common.py (the 1.3.0 validation).

TRIAL = %LOCALAPPDATA%\\LUKE (a release install). Nothing here prints secrets: files are hashed, never shown.
Differences from check1: VER/SRC_COMMIT constants; no /stats polling anywhere (it marks a window in use, which can start
board summaries or the learning pass on the trial: doctor.py avoids it for the same reason).
"""
import hashlib
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRATCH = HERE / "scratch"
SCRATCH.mkdir(exist_ok=True)
REPO_SRC = HERE.parents[2]                       # D:\LUKE
TRIAL = Path(os.environ["LOCALAPPDATA"]) / "LUKE"
TIFACE = TRIAL / "interface"
BASE = "http://127.0.0.1:8750"
VER = "1.3.1"
OLD = "1.3.0"
SRC_COMMIT = "8a21452"


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def get(path, key=None, timeout=10, raw=False, headers=False):
    hdr = {"User-Agent": "validate131"}
    if key:
        hdr["X-Luke-Key"] = key
    req = urllib.request.Request(BASE + path, headers=hdr)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read()
        if headers:
            return r.status, body, dict(r.headers.items())
        return (r.status, body) if raw else (r.status, json.loads(body or b"{}"))


def post(path, data, key):
    req = urllib.request.Request(BASE + path, data=json.dumps(data).encode(), method="POST",
                                 headers={"User-Agent": "validate131", "X-Luke-Key": key,
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.status, json.loads(r.read() or b"{}")


def page_key():
    return get("/term/key")[1]["key"]


def up(timeout=2):
    try:
        s, _ = get("/", timeout=timeout, raw=True)
        return s == 200
    except Exception:  # noqa: BLE001
        return False


def trial_version():
    return (TRIAL / "VERSION").read_text(encoding="utf-8").strip()


def server_pid():
    import psutil
    for c in psutil.net_connections("tcp"):
        if c.laddr and c.laddr.port == 8750 and c.status == psutil.CONN_LISTEN and c.pid:
            return c.pid
    return None


LOGS = {"server": TIFACE / "logs" / "luke-server.log", "phone": TIFACE / "logs" / "phone.log",
        "update": TIFACE / "logs" / "update.log", "connect": TIFACE / "logs" / "connect.log"}


def log_sizes():
    return {k: (p.stat().st_size if p.exists() else 0) for k, p in LOGS.items()}


def dump(name, obj):
    (SCRATCH / name).write_text(json.dumps(obj, indent=1, default=str), encoding="utf-8")


def load(name):
    return json.loads((SCRATCH / name).read_text(encoding="utf-8"))


def out(*a):
    print(*a, flush=True)
    sys.stdout.flush()


def now():
    return time.time()
