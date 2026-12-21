"""Shared helpers for check 2b (live reminders and scheduled tells through the RUNNING trial Luke on 8750).

TRIAL = %LOCALAPPDATA%\\LUKE (the release install, now on the 1.3 RC). Nothing here prints secrets.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRATCH = HERE / "scratch"
SCRATCH.mkdir(exist_ok=True)
TRIAL = Path(os.environ["LOCALAPPDATA"]) / "LUKE"
TIFACE = TRIAL / "interface"
BASE = "http://127.0.0.1:8750"
WREN = SCRATCH / "Wren Mill"
UA = {"User-Agent": "validate-check2b"}


def get(path, key=None, timeout=15):
    hdr = dict(UA)
    if key:
        hdr["X-Luke-Key"] = key
    with urllib.request.urlopen(urllib.request.Request(BASE + path, headers=hdr), timeout=timeout) as r:
        return json.loads(r.read() or b"{}")


def post(path, data, key, timeout=30):
    req = urllib.request.Request(BASE + path, data=json.dumps(data).encode(), method="POST",
                                 headers=dict(UA, **{"X-Luke-Key": key, "Content-Type": "application/json"}))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return {"http_error": e.code, "body": e.read()[:300].decode("utf-8", "replace")}


def page_key():
    return get("/term/key")["key"]


def dump(name, obj):
    (SCRATCH / name).write_text(json.dumps(obj, indent=1, default=str, ensure_ascii=False), encoding="utf-8")


def out(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)
    sys.stdout.flush()


def unwhen_wren(key, said="drop the Wren Mill instruction"):
    """Drop every waiting instruction that names Wren Mill. -> list of dropped ids."""
    gone = []
    tr = get("/brain/triggers", key)
    for w in (tr.get("timed") or []) + (tr.get("waiting") or []):
        if "Wren Mill" in (w.get("line") or "") or w.get("name") == "Wren Mill":
            r = post("/brain/act", {"verb": "unwhen", "args": [w["id"]], "said": said, "yes": True}, key)
            gone.append((w["id"], r))
    return gone
