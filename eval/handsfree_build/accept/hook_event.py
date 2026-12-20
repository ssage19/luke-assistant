"""hook_event.py <event name> [notification type] : hands one made-up hook event for the SCRATCH project Heron Yard
to Luke's own hook program (interface\\luke_hook.py), run exactly as the installed hook entry runs it. The session id
is the scratch project's latest conversation. Nothing else is touched."""
import json
import subprocess
import sys
from pathlib import Path

SID = sys.argv[3] if len(sys.argv) > 3 else "edbb941b-05be-42e1-80a8-ce414b0d34d3"
CWD = r"D:\LUKE\eval\handsfree_build\scratch\Heron Yard"
ev = {"session_id": SID, "hook_event_name": sys.argv[1], "cwd": CWD,
      "transcript_path": rf"{Path.home()}\.claude\projects\D--LUKE-eval-handsfree-build-scratch-Heron-Yard\{SID}.jsonl"}
if sys.argv[1] == "PermissionRequest":
    ev.update(tool_name="Bash", tool_input={"command": "git push origin main --force", "description": "made-up"})
if sys.argv[1] == "Notification":
    ev.update(notification_type=sys.argv[2] if len(sys.argv) > 2 else "permission_prompt", message="Claude needs your permission")
if sys.argv[1] == "SessionEnd":
    ev.update(reason="prompt_input_exit")
r = subprocess.run([r"C:\Python311\python.exe", "-I", "-S", "-B", r"D:\LUKE\interface\luke_hook.py", "LUKE-session-events/2",
                    "http://127.0.0.1:8750/session_event"], input=json.dumps(ev).encode(), capture_output=True,
                   creationflags=subprocess.CREATE_NO_WINDOW)
print(sys.argv[1], "-> exit", r.returncode, r.stdout[:100], r.stderr[:200])
