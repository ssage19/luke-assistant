import sys
sys.path.insert(0, r"D:\LUKE\eval\handsfree_build")
from patchlib import Patch

G = Patch(r"D:\LUKE\interface\luke_server.py", "_at_startup_prompt")
G.rep('''def session_started(tag):
    """What became of a session Luke opened: {known, linked: {id, name, cwd} | None, exited: {code, secs} | None, age_s}."""''',
      '''def _at_startup_prompt(shell_pid):
    """Is Claude Code running in the window Luke opened but not yet listed among the open sessions? It lists itself
    only once its own start-up prompts are answered (seen with 2.1.322: the "Loading development channels" warning
    it shows for Luke's channel on every start, and folder trust), so this means the window is waiting for the user.
    Only Luke can answer nothing there: he says so and waits. False when it cannot be told."""
    try:
        import psutil
        kids = [c.pid for c in psutil.Process(int(shell_pid)).children(recursive=True) if (c.name() or "").lower().startswith("claude")]
        rows = luke_sessions.live()
        return bool(kids) and rows is not None and not any(r["pid"] in kids for r in rows)
    except Exception:  # noqa: BLE001
        return False


def session_started(tag):
    """What became of a session Luke opened: {known, linked: {id, name, cwd} | None, exited: {code, secs} | None, age_s,
    waiting (its window is sitting at one of Claude Code's own start-up prompts)}."""''')
G.rep('''    return {"known": True, "linked": {"id": hit["id"], "name": hit["name"], "cwd": hit["cwd"]} if hit else None,
            "exited": st["exit"], "age_s": round(time.time() - st["t"], 1), "mode": st["mode"], "name": st["name"]}''',
      '''    age = time.time() - st["t"]
    return {"known": True, "linked": {"id": hit["id"], "name": hit["name"], "cwd": hit["cwd"]} if hit else None,
            "exited": st["exit"], "age_s": round(age, 1), "mode": st["mode"], "name": st["name"],
            "waiting": bool(not hit and st["exit"] is None and age > 5 and _at_startup_prompt(st["pid"]))}''')
G.save()
