"""Snapshot the trial install: hashes of its data files and program files, plus the paired phones, project places and
connections (ids and names only). Usage: snap.py <label>  -> scratch/snap_<label>.json
          snap.py --diff <a> <b>                           -> what changed between two snapshots
"""
import json
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import SCRATCH, TIFACE, TRIAL, dump, out, sha  # noqa: E402

SKIP_PROG = ("interface/update/", "interface/logs/", "interface/server-venv/", "interface/host/", "interface/phone/",
             "interface/voice_check/", "interface/claude_work/", "interface/workspace/", "models/", "tools/", "imagelab/")


def protected(rel):
    sys.path.insert(0, str(TIFACE))
    import luke_update
    return luke_update.protected(rel)


def data_files():
    out_ = {}
    for p in sorted(TIFACE.glob("*")):
        if p.is_file() and p.suffix in (".json", ".key"):
            out_[p.relative_to(TRIAL).as_posix()] = sha(p)
    for p in sorted(TRIAL.glob("*Assistant Profile*.md")):
        out_[p.relative_to(TRIAL).as_posix()] = sha(p)
    for sub in ("phone", "host"):
        d = TIFACE / sub
        if d.is_dir():
            for p in sorted(d.rglob("*")):
                if p.is_file():
                    out_[p.relative_to(TRIAL).as_posix()] = sha(p)
    for p in sorted((TIFACE / "channel").glob("*.key")) if (TIFACE / "channel").is_dir() else []:
        out_[p.relative_to(TRIAL).as_posix()] = sha(p)
    return out_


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


def semantic():
    s = {}
    try:
        d = json.loads((TIFACE / "luke_phone.json").read_text(encoding="utf-8"))
        devs = d.get("devices") or []
        if isinstance(devs, dict):
            devs = list(devs.values())
        s["phones"] = sorted((str(x.get("id") or x.get("device_id")), str(x.get("name"))) for x in devs if isinstance(x, dict))
        s["phone_settings"] = d.get("settings")
        s["phone_aliases"] = d.get("aliases")
        # the token hashes themselves: hashed again, so a lost pairing shows without printing them
        s["phone_token_fingerprint"] = __import__("hashlib").sha256(json.dumps(
            sorted(str(x.get("token_sha") or x.get("token_hash") or x.get("hash") or "") for x in devs if isinstance(x, dict))
        ).encode()).hexdigest()
    except (OSError, ValueError) as e:
        s["phones_error"] = str(e)
    try:
        p = json.loads((TIFACE / "luke_prefs.json").read_text(encoding="utf-8"))
        s["project_roots"] = p.get("project_roots")
        s["provider"] = p.get("provider")
        s["setup"] = p.get("setup")
    except (OSError, ValueError) as e:
        s["prefs_error"] = str(e)
    f = TIFACE / "luke_connections.json"
    if f.exists():
        try:
            c = json.loads(f.read_text(encoding="utf-8"))
            items = c.get("connections", c) if isinstance(c, dict) else c
            s["connections"] = sorted((str(x.get("id")), str(x.get("kind")), str(x.get("name")))
                                      for x in (items if isinstance(items, list) else []) if isinstance(x, dict))
        except ValueError as e:
            s["connections_error"] = str(e)
    else:
        s["connections"] = []
    return s


def snap(label):
    d = {"version": (TRIAL / "VERSION").read_text(encoding="utf-8").strip(), "data": data_files(),
         "prog": prog_files(), "semantic": semantic(), "t": __import__("time").time()}
    dump(f"snap_{label}.json", d)
    out(f"snapshot {label}: version {d['version']}, {len(d['data'])} data files, {len(d['prog'])} program files, "
        f"{len(d['semantic'].get('phones', []))} phones, roots {d['semantic'].get('project_roots')}, "
        f"{len(d['semantic'].get('connections', []))} connections")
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
                out(f"{part} {k}: {len(v)}" + (": " + ", ".join(v[:40]) if v and (part == "data" or len(v) < 60) else ""))
        out("semantic equal:", r["semantic_equal"], r["semantic_diff"] or "")
        out("versions:", r["versions"])
    else:
        snap(sys.argv[1])
