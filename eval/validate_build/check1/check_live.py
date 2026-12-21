"""Ask the running trial what a user's page would: the page itself, /term/key, /update/state, /stats, /connect/state,
/brain/today, /phonelink/state (paired phones) and /phonelink/roots (project places). Prints shapes and counts only.
Usage: check_live.py <label>  -> scratch/live_<label>.json
"""
import json
import sys
import urllib.error

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import dump, get, out, page_key, trial_version  # noqa: E402


def shape(v):
    if isinstance(v, dict):
        return {k: shape(x) if isinstance(x, dict) else (f"list[{len(x)}]" if isinstance(x, list) else type(x).__name__)
                for k, x in list(v.items())[:40]}
    return type(v).__name__


def main(label):
    res = {"version": trial_version()}
    s, body = get("/", raw=True)
    res["page"] = {"status": s, "bytes": len(body), "has_title": b"<title>" in body}
    key = page_key()
    for path in ("/update/state", "/stats", "/connect/state", "/brain/today", "/phonelink/state", "/phonelink/roots",
                 "/config"):
        try:
            s, d = get(path, key=key, timeout=30)
            res[path] = {"status": s, "shape": shape(d)}
            if path == "/update/state":
                res[path]["v"] = {k: d.get(k) for k in ("version", "install", "auto", "available", "error", "skip", "failed")}
                res[path]["just_updated"] = {k: (d.get("just_updated") or {}).get(k) for k in ("from", "to", "seen")}
            if path == "/phonelink/state":
                devs = d.get("devices") or []
                res[path]["phones"] = len(devs)
                res[path]["phone_names"] = sorted(str(x.get("name")) for x in devs if isinstance(x, dict))
            if path == "/phonelink/roots":
                res[path]["roots"] = len(d.get("roots") or [])
            if path == "/connect/state":
                res[path]["connections"] = len(d.get("connections") or d.get("items") or [])
        except urllib.error.HTTPError as e:
            res[path] = {"status": e.code}
        except Exception as e:  # noqa: BLE001
            res[path] = {"error": f"{type(e).__name__}: {e}"}
    dump(f"live_{label}.json", res)
    out(json.dumps({k: ({kk: vv for kk, vv in v.items() if kk != "shape"} if isinstance(v, dict) else v)
                    for k, v in res.items()}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
