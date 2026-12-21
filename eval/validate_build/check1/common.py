"""Shared helpers for check 1 (upgrade the trial install 1.2.2 -> 1.3.0 RC, run it, roll back, upgrade again).

TRIAL = %LOCALAPPDATA%\\LUKE (a release install). Nothing here prints secrets: files are hashed, never shown.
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


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def get(path, key=None, timeout=10, raw=False):
    hdr = {"User-Agent": "validate-check1"}
    if key:
        hdr["X-Luke-Key"] = key
    req = urllib.request.Request(BASE + path, headers=hdr)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read()
        return (r.status, body) if raw else (r.status, json.loads(body or b"{}"))


def post(path, data, key):
    req = urllib.request.Request(BASE + path, data=json.dumps(data).encode(), method="POST",
                                 headers={"User-Agent": "validate-check1", "X-Luke-Key": key,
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


def wait_up(limit=120):
    end = time.time() + limit
    while time.time() < end:
        if up():
            return True
        time.sleep(1)
    return False


def trial_version():
    return (TRIAL / "VERSION").read_text(encoding="utf-8").strip()


def server_pid():
    import psutil
    for c in psutil.net_connections("tcp"):
        if c.laddr and c.laddr.port == 8750 and c.status == psutil.CONN_LISTEN and c.pid:
            return c.pid
    return None


def dump(name, obj):
    (SCRATCH / name).write_text(json.dumps(obj, indent=1, default=str), encoding="utf-8")


def out(*a):
    print(*a, flush=True)
    sys.stdout.flush()
