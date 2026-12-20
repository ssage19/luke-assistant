"""After the wording change in luke_channel.mjs: one real window in the scratch project Heron Yard, through the
server's own route. It must link and take a message. The test presses Enter at Claude Code's start-up prompt (standing
in for the user) and closes the window it opened, by process id."""
import subprocess
import sys
import time

sys.path.insert(0, r"D:\LUKE\eval\handsfree_build")
from luke_http import post, get  # noqa: E402

F = r"D:\LUKE\eval\handsfree_build\scratch\Heron Yard"
TOOL = r"D:\LUKE\eval\handsfree_build\console_tool.py"
r = post("/session_start", {"folder": F, "resume": True})
print("start:", {k: r.get(k) for k in ("ok", "mode", "session", "tag", "pid")})
pid, tag = r["pid"], r["tag"]
try:
    for _ in range(20):
        time.sleep(1)
        s = get("/session_started?tag=" + tag)
        if s.get("waiting"):
            break
    print("waiting at the start-up prompt:", s.get("waiting"))
    subprocess.run([sys.executable, TOOL, "enter", str(pid)], capture_output=True)
    linked = None
    for _ in range(40):
        time.sleep(1)
        s = get("/session_started?tag=" + tag)
        if s.get("linked"):
            linked = s["linked"]
            break
    print("linked:", bool(linked), (linked or {}).get("session", "")[:8])
    if linked:
        d = post("/session_send", {"to": linked["id"], "text": "Which varnish did we choose? One word, no tools."})
        print("send:", d)
        time.sleep(9)
        out = subprocess.run([sys.executable, TOOL, "read", str(pid)], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
        tail = [l for l in out.splitlines() if l.strip()][-9:]
        print("\n".join("   | " + l for l in tail))
        print("PASS" if "Marsh Amber" in out and "luke:" in out else "FAIL")
    else:
        print("FAIL: never linked")
finally:
    subprocess.run([sys.executable, r"D:\LUKE\eval\handsfree_build\accept\closewin.py", str(pid)], capture_output=True)
    print("window closed")
