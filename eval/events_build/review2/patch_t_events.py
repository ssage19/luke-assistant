"""Review 2: the expectations in t_events.py that changed on purpose."""
import sys
sys.path.insert(0, r"D:\LUKE\eval\events_build\review2")
from patchlib import patch

P = r"D:\LUKE\eval\events_build\t_events.py"
patch(P, [
    ("""check("Claude Code's own notice six seconds later is the same wait, with its words kept",
      r["state"] == "permission" and r["since"] == T0 + 20 and r["said"] == "Claude needs your permission to use Bash" and r["tool"] == "Bash", r)
check("... and does not ask the page to look again", E.seq_state()["seq"] == s1)
""",
     """check("Claude Code's own notice six seconds later is the same wait, now confirmed; its words are not kept",
      r["state"] == "permission" and r["since"] == T0 + 20 and r["sure"] is True and "said" not in r and r["tool"] == "Bash", r)
check("... and the page is told, because only a confirmed wait may be said aloud", E.seq_state()["seq"] > s1)
s1 = E.seq_state()["seq"]
"""),
    ("""r["tool"] == "Write" and r["wants"] == "D:\\\\Fake\\\\a.txt" and E.seq_state()["seq"] > s1, r)""",
     """r["tool"] == "Write" and r["wants"] == "a.txt" and r["sure"] is False and E.seq_state()["seq"] > s1, r)"""),
    ("""E.note(ev("Stop", background_tasks=[{"id": "t1", "type": "shell", "status": "running"}]), T0 + 30)
r = E.get(SID, T0 + 31)
check("Stop with its own jobs still going is not 'finished'", r["state"] == "stopped" and r["bg"] == 1 and not r["fin"], r)
E.note(ev("UserPromptSubmit"), T0 + 200)          # the background job reports back
E.note(ev("Stop", background_tasks=[]), T0 + 260)
check("... and the work is timed from the user's word, not from the job's report", E.get(SID, T0 + 261)["ran_s"] == 260, E.get(SID, T0 + 261))
""",
     """E.note(ev("Stop", background_tasks=[{"id": "t1", "type": "subagent", "status": "running"}]), T0 + 30)
r = E.get(SID, T0 + 31)
check("Stop with a helper of its own still going is not 'finished'", r["state"] == "stopped" and r["bg"] == 1 and not r["fin"], r)
E.note(ev("Stop", background_tasks=[]), T0 + 260)   # the helper reported back, it carried on by itself and stopped again
check("... and the work is timed from the user's word, not from the helper's report", E.get(SID, T0 + 261)["ran_s"] == 260, E.get(SID, T0 + 261))
"""),
    ("""len(r["wants"]) <= 121 and len(r["said"]) <= 161 and len(r["tool"]) <= 61""",
     """len(r["wants"]) <= 61 and "said" not in r and len(r["tool"]) <= 61"""),
    ("""st, info = P.merge_event("stalled", R("permission", NOW - 4000), NOW - 4001, NOW - 4001, "tool_use", "assistant", NOW)
""",
     """st, info = P.merge_event("stalled", R("permission", NOW - 4000, sure=True), NOW - 4001, NOW - 4001, "tool_use", "assistant", NOW)
"""),
    ("""st, info = P.merge_event("stalled", R("permission", NOW - 13 * 3600), NOW - 13 * 3600 - 1, NOW - 13 * 3600 - 1, "tool_use", "assistant", NOW)
""",
     """st, info = P.merge_event("stalled", R("permission", NOW - 13 * 3600, sure=True), NOW - 13 * 3600 - 1, NOW - 13 * 3600 - 1, "tool_use", "assistant", NOW, None, 1)
"""),
    ("""check("... for an hour, then STALLED", st == "stalled", st)
""",
     """check("... for an hour, then DONE (never STALLED on that ground)", st == "done" and "finished" not in info, (st, info))
"""),
    ("""P.PROJECTS_DIR = TMP_PROJ
P.CACHE_FILE = TMP_CACHE
""",
     """P.PROJECTS_DIR = TMP_PROJ
P.CACHE_FILE = TMP_CACHE
REAL_ALIVE = P._session_alive
P._session_alive = lambda *a: None          # the stand-in folders do not exist: "cannot be told" (t_review2.py covers the rest)
"""),
    ("""    said(f2, "PermissionRequest", 880, tool_name="Bash", tool_input={"command": "make release"})
""",
     """    said(f2, "PermissionRequest", 880, tool_name="Bash", tool_input={"command": "make release"})
    said(f2, "Notification", 874, notification_type="permission_prompt", message="Claude needs your permission to use Bash")
"""),
    ("""    said(f6, "PermissionRequest", 2990, tool_name="Bash", tool_input={"command": "x"})
""",
     """    said(f6, "PermissionRequest", 2990, tool_name="Bash", tool_input={"command": "x"})
    said(f6, "Notification", 2984, notification_type="permission_prompt", message="Claude needs your permission to use Bash")
"""),
    ("""    said(f8, "PermissionRequest", 29, agent_id="a1b2c3d4e5f60718", tool_name="Bash", tool_input={"command": "x"})
""",
     """    said(f8, "PermissionRequest", 29, agent_id="a1b2c3d4e5f60718", tool_name="Bash", tool_input={"command": "x"})
    said(f8, "Notification", 23, agent_id="a1b2c3d4e5f60718", notification_type="permission_prompt", message="Claude needs your permission to use Bash")
"""),
    ("""finally:
    P.PROJECTS_DIR, P.CACHE_FILE, P._CACHE = None, REAL_CACHE, None
""",
     """finally:
    P._session_alive = REAL_ALIVE
    P.PROJECTS_DIR, P.CACHE_FILE, P._CACHE = None, REAL_CACHE, None
"""),
])
