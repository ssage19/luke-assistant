"""Save real Claude Code screens for the screen reader's tests (2026-12-18). Run after every Claude Code update:

    interface\\server-venv\\Scripts\\python.exe tests\\screens\\capture.py

It needs the running Luke (his session host). It opens a SCRATCH project of its own (tests\\screens\\scratch\\Lark Probe,
git-ignored; its settings ask for every permission), drives one real session through the screens Luke must read —
ready for a message, working, a Bash permission prompt, a file-write permission prompt, a question from Claude's
question tool — and saves each as `tests/screens/<claude version>/<name>.txt` (the visible lines, nothing else),
then closes the session and removes the folder and its transcripts. Paths and anything that looks like an e-mail
address are replaced before saving; read the files before committing them.

`t_screens.py` then checks the reader against every saved version: what kind of screen, whether a prompt is read with
certainty, its options. A new version whose layout changed shows up as a failure there, not as a silent miss in use.
After a capture, write the new version's `expected.json` by running `t_screens.py --write <version>` and read it.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
import luke_term  # noqa: E402

L = "http://127.0.0.1:8750"
SCRATCH = HERE / "scratch" / "Lark Probe"


def req(path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(L + path, data=data, method="POST" if data else "GET")
    if data:
        r.add_header("Content-Type", "application/json")
    if KEY:
        r.add_header("X-Luke-Key", KEY)
    with urllib.request.urlopen(r, timeout=60) as x:
        b = x.read()
        return json.loads(b) if b else {}


def wait(cond, limit, step=0.7):
    end = time.time() + limit
    while time.time() < end:
        v = cond()
        if v:
            return v
        time.sleep(step)
    return cond()


def scrub(lines):
    home = str(Path.home())
    out = []
    for ln in lines:
        ln = ln.replace(str(SCRATCH), "<project>").replace(str(SCRATCH).replace("\\", "/"), "<project>")
        ln = ln.replace(str(IFACE.parent), "<repo>").replace(home, "<home>")
        ln = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "<email>", ln)
        ln = re.sub(r"· Claude (?:Free|Pro|Max|Ultra|Team|Enterprise)\b[\w ]*", "· <plan>", ln)     # the account's plan
        out.append(ln.rstrip())
    while out and not out[-1]:
        out.pop()
    return out


KEY = None
KEY = req("/term/key")["key"]
ver = subprocess.run(["claude", "--version"], capture_output=True, text=True, shell=(os.name == "nt")).stdout.split()[0]
DEST = HERE / ver
DEST.mkdir(exist_ok=True)
print("Claude Code", ver, "->", DEST)
hid = None


def screen():
    return luke_term.screen(hid)


def state():
    return screen()[1].get("state")


def save(name):
    lines, res = screen()
    (DEST / f"{name}.txt").write_text("\n".join(scrub(lines)) + "\n", encoding="utf-8")
    print(f"  saved {name}: {res.get('state')}" + (f" / {res['prompt'].get('kind')}" if res.get("prompt") else ""))
    return res


def answer(n=1):
    _l, res = screen()
    p = res.get("prompt") or {}
    return req("/term/answer", {"id": hid, "sig": p.get("sig"), "n": n})


try:
    (SCRATCH / ".claude").mkdir(parents=True, exist_ok=True)
    (SCRATCH / ".claude" / "settings.local.json").write_text(json.dumps({"permissions": {"defaultMode": "default"}}), encoding="utf-8")
    hid = req("/term/open", {"folder": str(SCRATCH), "fresh": True}).get("id")
    if not wait(lambda: state() == "input", 90):
        raise SystemExit("the session did not reach its input box")
    time.sleep(1.5)
    save("input")
    req("/term/send", {"id": hid, "text": "Use the Bash tool to run exactly: mkdir probe-dir   Do nothing else."})
    if wait(lambda: state() == "prompt", 90):
        time.sleep(0.8)
        save("bash_permission")
        answer(1)
    wait(lambda: state() == "input", 90)
    req("/term/send", {"id": hid, "text": "Use the Write tool to create probe.txt containing the word hi. Do nothing else."})
    if wait(lambda: state() == "prompt", 90):
        time.sleep(0.8)
        save("write_permission")
        answer(1)
    wait(lambda: state() == "input", 90)
    req("/term/send", {"id": hid, "text": "Use the AskUserQuestion tool to ask me which colour I prefer, with the options Red, "
                                          "Green and Blue. Do nothing else."})
    if wait(lambda: state() == "prompt", 90):
        time.sleep(0.8)
        save("ask_question")
        answer(1)
    wait(lambda: state() == "input", 90)
    req("/term/send", {"id": hid, "text": "Write a story of about 250 words about a lark, in chat only, using no tools."})
    if wait(lambda: state() == "working", 30, 0.3):
        save("working")
    wait(lambda: state() == "input", 120)
finally:
    if hid:
        req("/term/close", {"id": hid})
        time.sleep(7)
        req("/term/forget", {"id": hid})
    base = Path.home() / ".claude" / "projects"
    for d in base.iterdir():
        if d.name.lower().endswith("lark-probe"):
            shutil.rmtree(d, ignore_errors=True)
    shutil.rmtree(SCRATCH.parent, ignore_errors=True)
print("done; read the files in", DEST, "before committing them")
