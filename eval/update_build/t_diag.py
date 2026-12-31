"""doctor.py --report (2026-12-19): a fake install with made-up personal details planted everywhere Luke keeps them
(home folder, user and computer name, the profile's name, allowed folders, project names and aliases, the server log
with emails, IP addresses and a tailnet name). The report must hold none of them, not even one Luke has no record of:
it keeps only his own wording, and of a log line only which part of him wrote it and the kind of error (1.3.1).
    python t_diag.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = next(p / "interface" for p in HERE.parents if (p / "interface" / "luke_server.py").exists())
sys.stdout.reconfigure(encoding="utf-8")
ok = bad = 0


def check(c, what, extra=""):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what + ("" if c else f"   [{str(extra)[-1500:]}]"), flush=True)


TMP = Path(tempfile.mkdtemp(prefix="luke-diag-"))
HOME = TMP / "Users" / "zquixley"
ROOT = HOME / "Apps" / "LUKE"
IF = ROOT / "interface"
IF.mkdir(parents=True)
for f in ("doctor.py", "setup.py", "luke_platform.py", "luke_update.py", "luke_archive.py", "luke_projects.py", "luke_term.py", "luke_launch.py"):
    shutil.copy2(IFACE / f, IF / f)
(ROOT / "VERSION").write_text("1.0.0\n")
(ROOT / "Vandermolen Assistant Profile.md").write_text("# Profile\nAddress the user as **Mr. Thaddeus Quixley**.\nName: Thaddeus Quixley\n",
                                              encoding="utf-8")
(IF / "luke_access.json").write_text(json.dumps({"folders": ["D:\\Work\\Project Marigold", str(HOME / "code" / "Kumquat Engine")]}))
(IF / "luke_brain.json").write_text(json.dumps({"aliases": {"the marigold game": "Project Marigold", "kq": "Kumquat Engine"}}))
# the shape the board really writes (1.3.1; it was a shape Luke never writes): entries by transcript file, no project named
(IF / "luke_board_cache.json").write_text(json.dumps({"entries": {str(HOME / ".claude" / "projects" / "D--Work-Lantern-Ridge" / "0f1e2d3c.jsonl"):
                                                                  {"sig": [1, 2], "purpose": "a game about lanterns", "standing": "x"}}}))
# hooks that run a copy of Luke in a folder with a space, on another drive and on a share
(HOME / ".claude").mkdir()
HOOK = "{} -I -S -B {} LUKE-session-events/2 http://127.0.0.1:8750/session_event"
(HOME / ".claude" / "settings.json").write_text(json.dumps({"hooks": {"Stop": [{"hooks": [
    {"type": "command", "command": HOOK.format("E:\\Saltmarsh Tools (x86)\\Fernway\\python.exe", "\"D:\\Client Work\\Stone Under Harbor\\luke_hook.py\"")}
    if os.name == "nt" else {"type": "command", "command": HOOK.format("/opt/fernway/python3", "'/srv/Client Work/Stone Under Harbor/luke_hook.py'")}]}]}}), encoding="utf-8")
(IF / "logs").mkdir()
(IF / "logs" / "luke-server.log").write_text(
    "--- started 2026-12-19 10:00:00\n"
    "ERROR sending to 100.101.102.103 for thaddeus.q@example.org via quixley-rig.tail1a2b3.ts.net\n"
    "WARNING phone fd7a:115c:a1e0:ab12:4843:cd96:6258:b240 in D:\\Work\\Project Marigold\\src\\main.py\n"
    "Traceback in C:\\Users\\zquixley\\AppData\\Local\\Thing\\x.py on QUIXLEY-RIG for zquixley\n"
    "error: /home/zquixley/secret-plans/kumquat.txt and Lantern Ridge failed at 192.168.1.42\n"
    "session: could not work out what to reopen in D:\\Client Work\\Stone Under Harbor (KeyError: 'Fernway')\n"
    "board: summary for Yarrow Panel failed (TimeoutExpired)\n"
    "notification: Heron Yard needs you — The Orrin contract test failed; delete the client's table\n"
    "session: the window opened in E:\\Saltmarsh was closed before it linked: failed\n"
    "session: error reading \\\\quixnas\\share\\Atlas\n"
    "Saltmarsh: OrrinError: the harbour gate failed\n"
    "Traceback (most recent call last):\n"
    f'  File "{IF / "luke_update.py"}", line 812, in tick\n'
    '  File "D:\\Client Work\\Stone Under Harbor\\orrin_gate.py", line 9, in open_gate\n'
    "ValueError: the harbour gate failed for Fernway\n", encoding="utf-8")
(IF / "logs" / "update.log").write_text("2026-12-19 10:00:01 check: error: I couldn't reach GitHub\n"
                                        "2026-12-19 10:00:02 apply failed: Fernway could not write 'E:\\Saltmarsh Tools\\x.py'\n", encoding="utf-8")
PLANTED = ["zquixley", "Quixley", "Thaddeus", "QUIXLEY-RIG", "Project Marigold", "Marigold", "Kumquat Engine", "Lantern Ridge",
           "Vandermolen", "Lantern", "Stone Under", "Harbor", "harbour", "Client Work", "Saltmarsh", "Fernway", "Yarrow", "Heron Yard", "Orrin",
           "contract", "delete the", "quixnas", "Atlas", "secret_plans", "0f1e2d3c", "open_gate", "kumquat",
           "thaddeus.q@example.org", "100.101.102.103", "tail1a2b3", "ts.net", "fd7a:115c", "192.168.1.42", "secret-plans",
           str(HOME), str(ROOT)]

SETUP_SAID = "interface\\setup.py" if os.name == "nt" else "interface/setup.py"
env = dict(os.environ, USERPROFILE=str(HOME), HOME=str(HOME), USERNAME="zquixley", USER="zquixley", LOGNAME="zquixley",
           COMPUTERNAME="QUIXLEY-RIG", PYTHONIOENCODING="utf-8")
p = subprocess.run([sys.executable, str(IF / "doctor.py"), "--report"], capture_output=True, text=True, encoding="utf-8",
                   errors="replace", env=env, timeout=300, cwd=str(TMP))
rep = p.stdout
check(p.returncode == 0 and rep.startswith("## LUKE diagnostics") and "| check | detail | fix |" in rep,
      "doctor.py --report: Markdown with the checks as a table", p.stdout[-800:] + p.stderr[-800:])
check("updates" in rep and "luke-server.log" in rep and "update.log" in rep, "  ... the update state and the last log lines", rep)
leaks = [s for s in PLANTED if s.lower() in rep.lower()]
check(not leaks, "no planted personal detail is in the report", (leaks, rep))
# changed on purpose (1.3.1 audit, D1): the free text of a log line is no longer hunted through, it is left out, so the
# markers for addresses that only ever stood in log lines are gone with it
check("<folder>" in rep and "<…>" in rep, "  ... what was left out is marked", rep)
log_part = rep.split("luke-server.log (last lines)")[1].split("```")[1]
for want in ("session: <…> KeyError", "board: <…> TimeoutExpired", "notification: <…>", "Traceback (most recent call last):",
             'File "luke_update.py", line 812, in tick', 'File "<…>", line 9', "<…> ValueError"):
    check(want in log_part, f"  ... a log line still says which part and what kind of error: {want}", log_part)
check("couldn't reach GitHub" in rep and "2026-12-19 10:00:02 apply failed: <…>" in rep, "  ... the updater's own sentences stay", rep)
row = next((ln for ln in rep.splitlines() if "| your profile |" in ln), "")
check("found" in row and ".md" not in row, "  ... the profile is found, its file name is not given", row)
row = next((ln for ln in rep.splitlines() if "session events" in ln), "")
check("gone" in row and "luke_hook.py" in row, "  ... a hook that points nowhere is still reported, without its folder", row)
check("server-venv" in rep and SETUP_SAID in rep, "  ... and Luke's own file names and commands stay readable", rep)
check("127.0.0.1:8750" in rep or "127.0.0.1" in rep or "Luke is" in rep, "  ... while Luke's own local address stays readable", rep)

sys.path.insert(0, str(IFACE))
import doctor  # noqa: E402
t = doctor.redact("at 10.0.0.5 and 127.0.0.1, mail a.b@c.io, box.tail9.ts.net, C:\\Users\\bob\\x\\y.txt, 12:30:45 ok",
                  paths=set(), words={"bob"})
# changed on purpose (1.3.1): the last part of a path is a name too, so it goes with the folder
check(t == "at <ip> and 127.0.0.1, mail <email>, <tailnet>, <folder>, 12:30:45 ok", "redact(): addresses, mail, tailnet, folders; times stay", t)
for raw in ("D:\\Client Work\\Stone Under Harbor", "E:\\Saltmarsh", "e:/Saltmarsh/plans", "\\\\quixnas\\share\\Atlas notes", "/home/robin/Client Work/Atlas",
            "/Volumes/Atlas", "D:\\\\Client Work\\\\Atlas"):
    t = doctor.redact(f'open "{raw}" now')
    check(t == 'open "<folder>" now', f"redact(): {raw} goes whole", t)
check(doctor.redact("see http://127.0.0.1:8750 and https://claude.ai/install.sh") == "see http://127.0.0.1:8750 and https://claude.ai/install.sh",
      "redact(): a web address is not a folder")
check(doctor.known_only("Luke is running on Zorblax 9, 3.11.4") == "Luke is running on <…> 9, 3.11.4", "known_only(): a word Luke never uses is left out",
      doctor.known_only("Luke is running on Zorblax 9, 3.11.4"))

print(rep) if os.environ.get("SHOW") else None
shutil.rmtree(TMP, ignore_errors=True)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
