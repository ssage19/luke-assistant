"""Ask the running trial what a user's page would (read-only GETs only; adapted from check1/check_live.py, without /stats):
the page (status, CSP and frame headers), /health, /health?parts=1, /term/key, /update/state, /config, /connect/state,
/brain/today, /phonelink/state, /phonelink/roots, and on 1.3.1 /brain/care, /brain/wrapup, /setup/tailscale/state.
Nothing is started: /setup/tailscale/state only runs `tailscale version|status|serve status` (read-only).
Prints shapes and counts only. Usage: check_live.py <label>  -> scratch/live_<label>.json
"""
import json
import sys
import time
import urllib.error

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import dump, get, out, page_key, trial_version  # noqa: E402

PATHS = ("/update/state", "/config", "/connect/state", "/brain/today", "/phonelink/state", "/phonelink/roots",
         "/brain/care", "/brain/wrapup", "/setup/tailscale/state")


def shape(v):
    if isinstance(v, dict):
        return {k: shape(x) if isinstance(x, dict) else (f"list[{len(x)}]" if isinstance(x, list) else type(x).__name__)
                for k, x in list(v.items())[:40]}
    return type(v).__name__


def main(label):
    res = {"version": trial_version()}
    s, body, hd = get("/", raw=True, headers=True)
    csp = hd.get("Content-Security-Policy") or ""
    res["page"] = {"status": s, "bytes": len(body), "has_title": b"<title>" in body,
                   "x_frame_options": hd.get("X-Frame-Options"), "csp": csp,
                   "csp_has": {k: (k in csp) for k in ("frame-ancestors 'none'", "base-uri 'none'", "object-src 'none'",
                                                       "form-action 'none'", "script-src")}}
    try:
        s, b = get("/health", raw=True)
        res["/health"] = {"status": s, "body": b.decode()[:20]}
    except Exception as e:  # noqa: BLE001
        res["/health"] = {"error": f"{type(e).__name__}: {e}"}
    try:
        s, d = get("/health?parts=1")
        res["/health?parts=1"] = {"status": s, "body": d}
    except Exception as e:  # noqa: BLE001
        res["/health?parts=1"] = {"error": f"{type(e).__name__}: {e}"}
    key = page_key()
    for path in PATHS:
        t0 = time.time()
        try:
            s, d = get(path, key=key, timeout=60)
            r = {"status": s, "ms": int((time.time() - t0) * 1000), "shape": shape(d)}
            if isinstance(d, dict) and d.get("error"):
                r["error_field"] = str(d.get("error"))[:200]
            if path == "/update/state":
                r["v"] = {k: d.get(k) for k in ("version", "install", "auto", "available", "error", "skip", "failed")}
                r["just_updated"] = {k: (d.get("just_updated") or {}).get(k) for k in ("from", "to", "seen")}
            if path == "/phonelink/state":
                devs = d.get("devices") or []
                r["phones"] = len(devs)
            if path == "/phonelink/roots":
                r["roots"] = len(d.get("roots") or [])
            if path == "/connect/state":
                r["connections"] = len(d.get("connections") or d.get("conns") or d.get("items") or [])
            if path == "/brain/care":
                r["items"] = len(d.get("items") or [])
                r["kinds"] = sorted({str(i.get("kind")) for i in d.get("items") or []})
            if path == "/setup/tailscale/state":
                r["step"] = d.get("step")
            res[path] = r
        except urllib.error.HTTPError as e:
            res[path] = {"status": e.code}
        except Exception as e:  # noqa: BLE001
            res[path] = {"error": f"{type(e).__name__}: {e}"}
    dump(f"live_{label}.json", res)
    out(json.dumps({k: ({kk: vv for kk, vv in v.items() if kk != "shape"} if isinstance(v, dict) else v)
                    for k, v in res.items()}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
