"""Acceptance: dry plans for the scratch project (nothing is opened)."""
import sys
sys.path.insert(0, r"D:\LUKE\eval\handsfree_build")
from luke_http import post, get  # noqa: E402

F = r"D:\LUKE\eval\handsfree_build\scratch\Heron Yard"
KEYS = ("ok", "mode", "session", "why", "open", "needs_ok", "already", "tag", "pid", "args", "message")
for body in ({"folder": F, "dry": True, "session": ""}, {"folder": F, "dry": True, "session": "8b9ed6cc"},
             {"folder": F, "dry": True, "session": "8b9ed6cc", "context": True}, {"folder": F, "dry": True, "fresh": True},
             {"folder": F, "dry": True, "resume": True}):
    if len(sys.argv) > 1 and sys.argv[1] == "one" and body is not None and body.get("session") != "":
        continue
    r = post("/session_start", body)
    print({k: body[k] for k in body if k != "folder"}, "->", {k: r.get(k) for k in KEYS if k in r})
print("channels:", [(c["name"], c.get("tag"), (c.get("session") or "")[:8], c.get("pid")) for c in get("/channels")["channels"]])
