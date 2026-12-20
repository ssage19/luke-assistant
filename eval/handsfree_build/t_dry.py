"""The server's plan for the scratch project, through the real route with dry=true (nothing is opened), and the
refusals of /session_start. Every call here is either dry or one the server must refuse."""
import sys

sys.path.insert(0, r"D:\LUKE\eval\handsfree_build")
from luke_http import post, get  # noqa: E402

F = r"D:\LUKE\eval\handsfree_build\scratch\Pelican Works"
expect = sys.argv[1] if len(sys.argv) > 1 else ""
ok = bad = 0


def check(name, cond, got=None):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("  ok   " if cond else "  FAIL ") + name + ("" if cond else f"   got: {got!r}"))


for body in ({}, {"folder": ""}, {"folder": "   ", "resume": True}, {"folder": "interface"}, {"folder": r"D:\no\such\folder\anywhere"},
             {"folder": "C:\\"}, {"folder": r"C:\Windows\Temp"}):
    r = post("/session_start", body)
    check(f"refused, nothing opened: {body}", r.get("ok") is False and not r.get("pid"), r)

r = post("/session_start", {"folder": F, "resume": True, "dry": True})
print("   plan:", {k: r.get(k) for k in ("mode", "session", "why", "open", "command")})
check("dry run opens nothing (no tag, no pid)", r.get("ok") and not r.get("tag") and not r.get("pid"), r)
if expect:
    check(f"mode is {expect}", r.get("mode") == expect, r.get("mode"))
if r.get("mode") in ("resume", "fork"):
    check("the command names the conversation by id", f"--resume {r['session']}" in r["command"] and "--continue" not in r["command"], r["command"])
    check("fork only when it is open", ("--fork-session" in r["command"]) == (r["mode"] == "fork"), r["command"])
row = next((p for p in get("/board?hours=2")["projects"] if p["name"] == "Pelican Works"), None)
print("   board row:", row and {k: row.get(k) for k in ("id", "sid", "open", "state", "linked")})
if row:
    r2 = post("/session_start", {"folder": F, "session": row["sid"], "dry": True})
    check("with the board row's id: that conversation", r2.get("session") == row["sid"] or r2.get("mode") == "new", r2)
    check("the board says whether its window is open", row["open"] == (r.get("mode") == "fork"), row["open"])
r = post("/session_start", {"folder": F, "fresh": True, "dry": True})
check("a new one asked for: no --resume", r.get("mode") == "new" and "--resume" not in r["command"], r)
r = post("/session_start", {"folder": F, "resume": False, "dry": True})
check("the older pages' {resume:false}: a new one, as before", r.get("mode") == "new", r)
print(f"\n{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
