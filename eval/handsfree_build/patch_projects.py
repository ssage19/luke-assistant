import sys
sys.path.insert(0, r"D:\LUKE\eval\handsfree_build")
from patchlib import Patch

F = Patch(r"D:\LUKE\interface\luke_projects.py", '"sid": f.stem')
F.rep('''    out, seen = [], set()
    for worked, mtime, f, d in found:''', '''    out, seen = [], set()
    try:                                                          # the conversations Claude Code says have a window open
        import luke_sessions
        open_now = {r["session"] for r in (luke_sessions.live() or [])}
    except Exception:  # noqa: BLE001
        open_now = set()
    for worked, mtime, f, d in found:''')
F.rep('''            out.append({"name": name, "folder": cwd, "id": f.stem[:8], "state": state, "age_s": round(age),''',
      '''            out.append({"name": name, "folder": cwd, "id": f.stem[:8], "sid": f.stem, "open": f.stem.lower() in open_now,
                        "state": state, "age_s": round(age),''')
F.rep('''    linked (a session with his channel is open in that folder), chan_id (its id when there is exactly one), chans,''',
      '''    linked (a session with his channel is open in that folder), chan_id (its id when there is exactly one), chans,
    sid (the whole id of the conversation the row shows: what Luke reopens), open (Claude Code lists a window on it),''')
F.save()
