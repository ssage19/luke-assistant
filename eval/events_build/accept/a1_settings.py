"""Acceptance 1: the user's Claude Code settings against the installer's backups. Reads only; prints no values
other than Luke's own hook entries."""
import json, copy, sys, hashlib, os
H = os.path.expanduser(r"~\.claude")
cur = os.path.join(H, "settings.json")
baks = [os.path.join(H, "settings.json.luke-backup-20261214-071918"),
        os.path.join(H, "settings.json.luke-backup-20261214-084226"),
        r"D:\LUKE\eval\events_build\backups\claude_settings.json.before-events"]
MARK = "LUKE-session-events"

def load(p):
    raw = open(p, "rb").read()
    return raw, json.loads(raw.decode("utf-8-sig"))

def is_luke(entry):
    return MARK in json.dumps(entry)

def strip(d):
    d = copy.deepcopy(d)
    hooks = d.get("hooks")
    if isinstance(hooks, dict):
        for ev in list(hooks):
            hooks[ev] = [e for e in hooks[ev] if not is_luke(e)]
            if not hooks[ev]:
                del hooks[ev]
        if not hooks:
            del d["hooks"]
    return d

raw, s = load(cur)
print("settings.json: %d bytes, parses: yes, sha256 %s" % (len(raw), hashlib.sha256(raw).hexdigest()[:16]))
print("top-level keys (%d): %s" % (len(s), ", ".join(s.keys())))
hooks = s.get("hooks", {})
print("hook events:", {k: len(v) for k, v in hooks.items()})
n = 0
for ev, lst in hooks.items():
    for e in lst:
        if is_luke(e):
            n += 1
            print("  LUKE", ev, json.dumps(e))
        else:
            print("  other", ev, "(%d hook(s), matcher=%r)" % (len(e.get("hooks", [])), e.get("matcher")))
print("Luke entries:", n, "| 'curl' anywhere in Luke entries:",
      any("curl" in json.dumps(e) for l in hooks.values() for e in l if is_luke(e)))
for b in baks:
    if not os.path.exists(b):
        print("missing", b); continue
    braw, bs = load(b)
    same = strip(s) == strip(bs)
    nb = sum(1 for l in bs.get("hooks", {}).values() for e in l if is_luke(e))
    print("vs %s (%d bytes, %d Luke entries): everything else identical: %s" % (os.path.basename(b), len(braw), nb, same))
    if not same:
        a, c = strip(s), strip(bs)
        for k in sorted(set(a) | set(c)):
            if a.get(k) != c.get(k):
                print("   differs at key:", k)
    # key order too
    print("   top-level key order same:", [k for k in s if k != "hooks"] == [k for k in bs if k != "hooks"])
