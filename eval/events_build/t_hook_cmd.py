"""Runs Luke's hook command by hand, the way Claude Code runs it (the program and its argument list, no shell), with a
sample event on stdin. Shows for each run: exit code, bytes on stdout and stderr, time taken.

    python t_hook_cmd.py              the installed form, against the running Luke (port 8750)
    python t_hook_cmd.py --port 8751  against a port where nothing listens (the same as Luke being down)
    python t_hook_cmd.py --compare    also time the alternatives that were considered
"""
import json
import os
import statistics
import subprocess
import sys
import time

N = 30
port = 8750
if "--port" in sys.argv:
    port = int(sys.argv[sys.argv.index("--port") + 1])
URL = f"http://127.0.0.1:{port}/session_event"
SYS = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
CURL = os.path.join(SYS, "curl.exe")
CMD = os.path.join(SYS, "cmd.exe")
CURL_ARGS = ["-s", "-m", "1", "--connect-timeout", "0.4", "-o", "NUL", "-A", "LUKE-session-events/1", "-H", "Content-Type:application/json",
             "-H", "Expect:", "--data-binary", "@-", URL]
# The exact entry install_session_events.ps1 writes (its -Print output), run as Claude Code runs it: program + argument list.
PRINTED = json.loads(subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", r"D:\LUKE\interface\install_session_events.ps1",
                                     "-Print", "-Port", str(port)], capture_output=True, text=True, check=True).stdout)
H = PRINTED["hooks"]["Stop"][0]["hooks"][0]
print("the installed entry:", H["command"], H["args"])
print()
FORMS = {"installed (cmd.exe /d /c curl.exe ... & exit /b 0)": [H["command"]] + H["args"]}
if "--compare" in sys.argv:
    FORMS["curl.exe alone"] = [CURL] + CURL_ARGS
    FORMS["powershell -NoProfile (Invoke-RestMethod)"] = [
        os.path.join(SYS, "WindowsPowerShell", "v1.0", "powershell.exe"), "-NoProfile", "-NonInteractive", "-Command",
        f"try {{ Invoke-RestMethod -Uri {URL} -Method Post -Body ([Console]::In.ReadToEnd()) -ContentType application/json -TimeoutSec 1 | Out-Null }} catch {{}}; exit 0"]
    bash = r"C:\Program Files\Git\bin\bash.exe"
    if os.path.exists(bash):
        FORMS["Git Bash (shell form)"] = [bash, "-c", "curl -s -m 1 --connect-timeout 0.4 -o /dev/null -H Content-Type:application/json --data-binary @- " + URL + " ; exit 0"]

SAMPLE = json.dumps({
    "session_id": "eeeeeeee-0000-4000-8000-00000000test", "transcript_path": r"C:\Users\x\.claude\projects\D--LUKE-eval-events-build-scratch\eeeeeeee.jsonl",
    "cwd": r"D:\LUKE\eval\events_build\scratch", "permission_mode": "default", "hook_event_name": "PermissionRequest",
    "tool_name": "Bash", "tool_input": {"command": "echo hello", "description": "Say hello"}}).encode()

for name, argv in FORMS.items():
    times, codes, outs, errs = [], set(), 0, 0
    n = N if "powershell" not in name else 8
    for _ in range(n):
        t0 = time.perf_counter()
        p = subprocess.run(argv, input=SAMPLE, capture_output=True, creationflags=0x08000000)
        times.append((time.perf_counter() - t0) * 1000)
        codes.add(p.returncode)
        outs += len(p.stdout)
        errs += len(p.stderr)
    times.sort()
    print(f"{name}\n   port {port}, {n} runs: exit codes {sorted(codes)}, stdout {outs} bytes, stderr {errs} bytes, "
          f"median {statistics.median(times):.0f} ms, slowest {times[-1]:.0f} ms, fastest {times[0]:.0f} ms")
