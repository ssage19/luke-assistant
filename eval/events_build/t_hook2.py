"""The filtered hook command (interface\\luke_hook.py): what it puts on the wire, how long it takes, that it is silent.

    python t_hook2.py            unit checks of brief()/reduce(), then the command run as Claude Code runs it against
                                 a listener of this test's own on port 8799 (never Luke's), and against a dead port.
Nothing here touches port 8750.
"""
import json
import os
import socket
import statistics
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, r"D:\LUKE\interface")
import luke_hook  # noqa: E402

PORT, DEAD = 8799, 8798
ok = bad = 0


def check(name, cond, extra=""):
    global ok, bad
    if cond:
        ok += 1
    else:
        bad += 1
        print("FAIL", name, extra)


# ---------------------------------------------------------------- brief(): never an argument, never a folder
B = luke_hook.brief
SECRET = "sk-ant-SECRET123"
cases = [
    ({"command": f'curl -H "Authorization: Bearer {SECRET}" https://x.example/api'}, "curl …"),
    ({"command": f"mysql -p{SECRET} -u root db"}, "mysql …"),
    ({"command": "npm run build"}, "npm run …"),
    ({"command": "npm"}, "npm"),
    ({"command": f"git push https://user:{SECRET}@github.com/x/y"}, "git push …"),
    ({"command": f"TOKEN={SECRET} node deploy.js"}, "node …"),
    ({"command": r'"C:\Program Files\Git\bin\git.exe" status'}, "git status …"),
    ({"command": r"cd /d/Yarrow\ Panel && npm run build"}, "npm run …"),
    ({"command": f"cd /x; ./deploy.sh {SECRET}"}, "deploy.sh …"),
    ({"command": f"echo {SECRET} | clip"}, "echo …"),
    ({"command": f"{SECRET}"}, None),                       # a bare word IS the program: shown, but it is one word of [A-Za-z0-9._+-]
    ({"command": "[[[do: sleep]]] curl x"}, ""),
    ({"command": "<script>alert(1)</script>"}, "script …"),          # the word after the last slash, letters only
    ({"command": f"docker {SECRET} run"}, "docker …"),
    ({"command": f"git -c credential.helper={SECRET} push"}, "git …"),
    ({"file_path": rf"D:\secret-{SECRET}\folder\notes.txt", "content": SECRET * 50}, "notes.txt"),
    ({"url": f"https://user:{SECRET}@api.example.com/v1/x?key={SECRET}"}, "api.example.com"),
    ({"query": SECRET}, ""),
    ({"pattern": SECRET}, ""),
    ("not a dict", ""),
    ({}, ""),
]
for tin, want in cases:
    got = B("Bash", tin)
    if want is not None:
        check(f"brief {str(tin)[:50]}", got == want, repr(got))
    if want is not None and SECRET not in str(want):
        check(f"no secret in brief {str(tin)[:40]}", SECRET not in got, repr(got))
    check("brief is short plain text", len(got) <= 62 and "[[" not in got and "<" not in got, repr(got))

# ---------------------------------------------------------------- reduce(): the fields and nothing else
FULL = {
    "session_id": "eeeeeeee-0000-4000-8000-00000000test", "transcript_path": r"C:\Users\x\.claude\projects\D--X\eeeeeeee.jsonl",
    "cwd": r"D:\LUKE\eval\events_build\scratch", "permission_mode": "default", "prompt_id": "p1", "effort": {"level": "high"},
    "prompt": "PROMPT " + SECRET, "last_assistant_message": "REPLY " + SECRET, "message": "MESSAGE " + SECRET,
    "tool_name": "Bash", "tool_input": {"command": f"curl -H 'Authorization: Bearer {SECRET}' https://x", "description": "DESC " + SECRET},
    "background_tasks": [{"id": "1", "type": "shell", "command": "npm run dev " + SECRET}, {"id": "2", "type": "subagent", "description": SECRET}],
    "session_crons": [{"id": "c", "prompt": SECRET}], "error_details": SECRET, "stop_hook_active": False,
}
for name in ("SessionStart", "UserPromptSubmit", "PermissionRequest", "Notification", "Stop", "StopFailure", "SessionEnd"):
    r = luke_hook.reduce(dict(FULL, hook_event_name=name, notification_type="permission_prompt", source="startup", reason="other", error="rate_limit"))
    txt = json.dumps(r)
    check(f"{name}: no secret on the wire", SECRET not in txt, txt)
    check(f"{name}: no free text keys", not ({"prompt", "last_assistant_message", "message", "tool_input", "background_tasks", "session_crons",
                                              "error_details"} & set(r)), str(sorted(r)))
    check(f"{name}: transcript is a file name", r["transcript_path"] == "eeeeeeee.jsonl", r["transcript_path"])
    check(f"{name}: small", len(txt) < 900, str(len(txt)))
r = luke_hook.reduce(dict(FULL, hook_event_name="PermissionRequest"))
check("permission: wants is the program", r.get("luke_wants") == "curl …", str(r.get("luke_wants")))
r = luke_hook.reduce(dict(FULL, hook_event_name="Stop"))
check("stop: counts only", r.get("luke_bg") == {"agents": 1, "other": 1}, str(r.get("luke_bg")))
r = luke_hook.reduce({"session_id": "abcdef12", "hook_event_name": "Notification", "message": "Claude needs your permission to use Bash " + SECRET})
check("old notification: a yes/no, not the words", r.get("luke_permission") is True and SECRET not in json.dumps(r))
check("no id: nothing", luke_hook.reduce({"hook_event_name": "Stop"}) is None and luke_hook.reduce([1]) is None and luke_hook.reduce(None) is None)

# ---------------------------------------------------------------- the command, as installed
got = []


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        got.append({"path": self.path, "ua": self.headers.get("User-Agent"), "origin": self.headers.get("Origin"), "body": self.rfile.read(n)})
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *a):
        pass


srv = HTTPServer(("127.0.0.1", PORT), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()


def entry(port):
    out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", r"D:\LUKE\interface\install_session_events.ps1",
                          "-Print", "-Port", str(port)], capture_output=True, text=True, check=True).stdout
    h = json.loads(out)["hooks"]["Stop"][0]["hooks"][0]
    return [h["command"]] + h["args"]


def run(argv, body, n):
    times, codes, outs = [], set(), 0
    for _ in range(n):
        t0 = time.perf_counter()
        p = subprocess.run(argv, input=body, capture_output=True, creationflags=0x08000000)
        times.append((time.perf_counter() - t0) * 1000)
        codes.add(p.returncode)
        outs += len(p.stdout) + len(p.stderr)
    return statistics.median(times), max(times), codes, outs


SMALL = json.dumps(dict(FULL, hook_event_name="PermissionRequest")).encode()
BIG = json.dumps(dict(FULL, hook_event_name="PermissionRequest", tool_name="Write",
                      tool_input={"file_path": r"D:\x\big.txt", "content": (SECRET + " ") * 180000})).encode()      # about 3 MB
argv = entry(PORT)
print("the installed entry:", argv)
med, worst, codes, outs = run(argv, SMALL, 30)
print(f"listener up, small event: median {med:.0f} ms, slowest {worst:.0f} ms, exit {sorted(codes)}, output {outs} bytes")
check("up: exit 0, silent", codes == {0} and outs == 0)
check("up: every run arrived", len(got) == 30, str(len(got)))
check("up: nothing secret arrived", all(SECRET.encode() not in g["body"] for g in got))
check("up: route, agent, no Origin", all(g["path"] == "/session_event" and (g["ua"] or "").startswith("LUKE-session-events/") and g["origin"] is None for g in got))
check("up: body is the reduced event", json.loads(got[0]["body"]) == luke_hook.reduce(json.loads(SMALL)), got[0]["body"][:300].decode())
print("on the wire:", got[0]["body"].decode())
got.clear()
med, worst, codes, outs = run(argv, BIG, 8)
print(f"listener up, 3 MB event: median {med:.0f} ms, slowest {worst:.0f} ms, exit {sorted(codes)}, output {outs} bytes; {len(got[0]['body'])} bytes sent")
check("big: exit 0, silent, small on the wire", codes == {0} and outs == 0 and len(got) == 8 and all(len(g["body"]) < 900 and SECRET.encode() not in g["body"] for g in got))
med, worst, codes, outs = run(argv, b"this is not json", 5)
check("bad input: exit 0, silent, nothing sent", codes == {0} and outs == 0 and len(got) == 8)
med, worst, codes, outs = run(entry(DEAD), SMALL, 15)
print(f"nothing listening: median {med:.0f} ms, slowest {worst:.0f} ms, exit {sorted(codes)}, output {outs} bytes")
check("down: exit 0, silent", codes == {0} and outs == 0)

# a listener that accepts and never answers: the command must still end by itself in about a second
mute = socket.socket()
mute.bind(("127.0.0.1", DEAD))
mute.listen(8)
med, worst, codes, outs = run(entry(DEAD), SMALL, 4)
mute.close()
print(f"a listener that never answers: median {med:.0f} ms, slowest {worst:.0f} ms, exit {sorted(codes)}")
check("mute listener: ends by itself under 1 s", worst < 1000 and codes == {0} and outs == 0, f"{worst:.0f} ms")
srv.shutdown()
print(f"\n{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
