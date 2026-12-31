"""Snapshot the trial install (adapted from eval/validate_build/check1/snap.py): hashes of its data files (interface\\*.json,
*.key, the profile, phone\\, host\\, channel keys) and program files, plus paired phones, project places, connections,
tasks, triggers and the names (never values) of stored secrets. Also the log sizes, so later scans read only new lines.
Usage: snap.py <label>              -> scratch/snap_<label>.json
       snap.py --diff <a> <b>       -> scratch/diff_<a>_<b>.json
"""
import hashlib
import json
import sys
import time

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import SCRATCH, TIFACE, TRIAL, dump, log_sizes, out, sha  # noqa: E402

SKIP_PROG = ("interface/update/", "interface/logs/", "interface/server-venv/", "interface/host/", "interface/phone/",
             "interface/voice_check/", "interface/claude_work/", "interface/workspace/", "models/", "tools/", "imagelab/")


def protected(rel):
    sys.path.insert(0, str(TIFACE))
    import luke_update
    return luke_update.protected(rel)


def data_files():
    res = {}
    for p in sorted(TIFACE.glob("*")):
        if p.is_file() and p.suffix in (".json", ".key"):
            res[p.relative_to(TRIAL).as_posix()] = sha(p)
    for i, p in enumerate(sorted(TRIAL.glob("*Assistant Profile*.md"))):
        res[f"PROFILE#{i}"] = sha(p)                    # its real file name is never written out
    for sub in ("phone", "host"):
        d = TIFACE / sub
        if d.is_dir():
            for p in sorted(d.rglob("*")):
                if p.is_file() and p.suffix != ".log":
                    res[p.relative_to(TRIAL).as_posix()] = sha(p)
    if (TIFACE / "channel").is_dir():
        for p in sorted((TIFACE / "channel").glob("*.key")):
            res[p.relative_to(TRIAL).as_posix()] = sha(p)
    return res


def prog_files():
    res = {}
    for p in TRIAL.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(TRIAL).as_posix()
        if "__pycache__" in rel or any(rel.startswith(s) for s in SKIP_PROG) or protected(rel):
            continue
        res[rel] = sha(p)
    return dict(sorted(res.items()))


def _j(name):
    return json.loads((TIFACE / name).read_text(encoding="utf-8"))


def fp(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]


def semantic():
    s = {}
    try:
        d = _j("luke_phone.json")
        devs = d.get("devices") or []
        if isinstance(devs, dict):
            devs = list(devs.values())
        devs = [x for x in devs if isinstance(x, dict)]
        s["phones"] = sorted(str(x.get("id") or x.get("device_id")) for x in devs)
        s["phone_count"] = len(devs)
        s["phone_settings"] = d.get("settings")
        s["phone_aliases"] = d.get("aliases")
        # token hashes and push registrations, hashed again: a lost pairing shows without printing them
        s["phone_token_fingerprint"] = fp(sorted(str(x.get("token_sha") or x.get("token_hash") or x.get("hash") or "")
                                                 for x in devs))
        s["phone_push_fingerprint"] = fp(sorted([str(x.get("fcm")), str(x.get("webpush"))] for x in devs))
    except (OSError, ValueError) as e:
        s["phones_error"] = str(e)
    try:
        p = _j("luke_prefs.json")
        s["project_places"] = fp(p.get("project_roots"))
        s["project_places_count"] = len(p.get("project_roots") or [])
        s["provider"] = p.get("provider")
        s["setup"] = p.get("setup")
        s["prefs_keys"] = sorted(p)
    except (OSError, ValueError) as e:
        s["prefs_error"] = str(e)
    f = TIFACE / "luke_connections.json"
    if f.exists():
        try:
            c = _j("luke_connections.json")
            items = c.get("conns") or c.get("connections") or []
            s["connections"] = sorted((str(x.get("id")), str(x.get("kind")), str(x.get("name"))) for x in items
                                      if isinstance(x, dict))
            s["ical_links_in_json"] = sum(1 for x in items if isinstance(x, dict) and x.get("kind") == "calendar"
                                          and (x.get("cfg") or {}).get("url"))
        except ValueError as e:
            s["connections_error"] = str(e)
    else:
        s["connections"] = []
        s["ical_links_in_json"] = 0
    f = TIFACE / "luke_secrets.json"
    if f.exists():
        try:
            sd = _j("luke_secrets.json")
            s["secret_names"] = sorted(sd) if isinstance(sd, dict) else "?"
        except ValueError:
            s["secret_names"] = "unreadable"
    else:
        s["secret_names"] = []
    try:
        t = _j("luke_tasks.json")
        s["tasks"] = {"open": len(t.get("tasks") or []), "fingerprint": fp(t.get("tasks"))}
    except (OSError, ValueError) as e:
        s["tasks_error"] = str(e)
    try:
        t = _j("luke_triggers.json")
        s["triggers"] = {k: len(v) for k, v in t.items() if isinstance(v, list)}
        s["triggers_fingerprint"] = fp(t.get("waiting"))
    except (OSError, ValueError) as e:
        s["triggers_error"] = str(e)
    return s


def snap(label):
    d = {"version": (TRIAL / "VERSION").read_text(encoding="utf-8").strip(), "data": data_files(),
         "prog": prog_files(), "semantic": semantic(), "logs": log_sizes(), "t": time.time()}
    dump(f"snap_{label}.json", d)
    sm = d["semantic"]
    out(f"snapshot {label}: version {d['version']}, {len(d['data'])} data files, {len(d['prog'])} program files, "
        f"{sm.get('phone_count')} phones, {sm.get('project_places_count')} places, {len(sm.get('connections', []))} "
        f"connections, tasks {sm.get('tasks')}, triggers {sm.get('triggers')}, secrets {len(sm.get('secret_names') or [])}")
    return d


def diff(a, b):
    A = json.loads((SCRATCH / f"snap_{a}.json").read_text(encoding="utf-8"))
    B = json.loads((SCRATCH / f"snap_{b}.json").read_text(encoding="utf-8"))
    res = {}
    for part in ("data", "prog"):
        x, y = A[part], B[part]
        res[part] = {"changed": sorted(k for k in x if k in y and x[k] != y[k]),
                     "removed": sorted(k for k in x if k not in y), "added": sorted(k for k in y if k not in x)}
    res["semantic_equal"] = A["semantic"] == B["semantic"]
    res["semantic_diff"] = {k: [A["semantic"].get(k), B["semantic"].get(k)] for k in set(A["semantic"]) | set(B["semantic"])
                            if A["semantic"].get(k) != B["semantic"].get(k) and k != "phones"}
    if A["semantic"].get("phones") != B["semantic"].get("phones"):
        res["semantic_diff"]["phones"] = "DIFFERENT"
    res["versions"] = [A["version"], B["version"]]
    return res


if __name__ == "__main__":
    if sys.argv[1] == "--diff":
        r = diff(sys.argv[2], sys.argv[3])
        dump(f"diff_{sys.argv[2]}_{sys.argv[3]}.json", r)
        for part in ("data", "prog"):
            for k in ("changed", "removed", "added"):
                v = r[part][k]
                out(f"{part} {k}: {len(v)}" + (": " + ", ".join(v[:60]) if v and (part == "data" or len(v) < 80) else ""))
        out("semantic equal:", r["semantic_equal"], r["semantic_diff"] or "")
        out("versions:", r["versions"])
    else:
        snap(sys.argv[1])
