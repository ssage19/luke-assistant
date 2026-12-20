"""Always-allow rules and chained instructions through the running Luke, with a real Claude Code session in his
window, in a SCRATCH project (eval\\rules_build\\scratch\\Wren Rules: inside D:\\LUKE, so no trust question; its own
settings ask for every permission). Nothing is spoken; no page is opened.
  1. three `mkdir` permission prompts allowed with option 1 (as a card click does: /term/answer) -> an offer;
  2. the offer taken (/brain/act rule add) -> the rule is in the project's .claude/settings.local.json;
  3. a fourth `mkdir` runs with no prompt at all;
  4. "when Wren Rules finishes, tell Wren Rules to reply with just the word chained" -> after its next turn the
     message is typed in by Luke and the session answers "chained".
Afterwards: the session closed, its transcripts and the folder removed, and every trace of the scratch folder taken out
of luke_rules.json / luke_triggers.json.
    python t_rules_live.py
"""
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
L = "http://127.0.0.1:8750"
HERE = Path(__file__).resolve().parent
IFACE = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists()) / "interface"
SCRATCH = HERE / "scratch" / "Wren Rules"
NAME = "Wren Rules"
ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


def req(path, m="GET", body=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(L + path, data=data, method=m)
    if data is not None:
        r.add_header("Content-Type", "application/json")
    if KEY:
        r.add_header("X-Luke-Key", KEY)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as x:
            b = x.read()
            return x.status, (json.loads(b) if b else {})
    except urllib.error.HTTPError as e:
        b = e.read()
        return e.code, (json.loads(b) if b else {})


def wait(cond, limit, step=1.0):
    end = time.time() + limit
    while time.time() < end:
        v = cond()
        if v:
            return v
        time.sleep(step)
    return cond()


KEY = None
KEY = req("/term/key")[1]["key"]


def row():
    return next((x for x in req("/term/state")[1].get("sessions", []) if x.get("folder", "").endswith(NAME) and x.get("alive")), None)


def state():
    return (row() or {}).get("state")


def at_prompt():
    r = row()
    return r if r and r.get("state") == "prompt" and (r.get("prompt") or {}).get("sig") else None


def transcript_text():
    base = Path(os.path.expanduser(r"~\.claude\projects"))
    out = ""
    for d in base.iterdir():
        if d.name.lower().endswith("wren-rules"):
            for f in d.glob("*.jsonl"):
                out += f.read_text(encoding="utf-8", errors="replace")
    return out


hid = None
try:
    (SCRATCH / ".claude").mkdir(parents=True, exist_ok=True)
    (SCRATCH / ".claude" / "settings.local.json").write_text(json.dumps({"permissions": {"defaultMode": "default"}}), encoding="utf-8")
    s, r = req("/term/open", "POST", {"folder": str(SCRATCH), "fresh": True})
    hid = r.get("id")
    check(s == 200 and hid, f"scratch session open in Luke's window ({r.get('mode')})")
    check(wait(lambda: state() == "input", 90), "at its input box")

    # 1. three approvals of the same command shape
    offer = None
    for i in (1, 2, 3):
        req("/term/send", "POST", {"id": hid, "text": f"Use the Bash tool to run exactly: mkdir rule-dir-{i}   Do nothing else."})
        p = wait(at_prompt, 90)
        check(p and "mkdir" in str((p.get("prompt") or {}).get("command")), f"approval {i}: at a mkdir permission prompt")
        if not p:
            break
        s, a = req("/term/answer", "POST", {"id": hid, "sig": p["prompt"]["sig"], "n": 1})
        check(s == 200 and a.get("ok"), f"approval {i}: option 1 pressed")
        if i == 3:
            offer = a.get("offer")
        check(wait(lambda: (SCRATCH / f"rule-dir-{i}").is_dir(), 60), f"approval {i}: rule-dir-{i} made")
        wait(lambda: state() == "input", 90)
    check(offer and offer.get("rule") == "Bash(mkdir *)" and offer.get("count") == 3, f"the third approval brought the offer ({offer})")
    rl = req("/brain/rules")[1]
    check(any(o["rule"] == "Bash(mkdir *)" and o["name"] == NAME for o in rl.get("offers", [])), "the offer is listed for the page")

    # 2. the offer taken
    s, a = req("/brain/act", "POST", {"verb": "rule", "args": [NAME, "add", "mkdir"]})
    allow = json.loads((SCRATCH / ".claude" / "settings.local.json").read_text(encoding="utf-8")).get("permissions", {}).get("allow")
    check(a.get("ok") and allow == ["Bash(mkdir *)"], f"rule written: {a.get('text')!r} {allow}")

    # 3. no prompt any more
    req("/term/send", "POST", {"id": hid, "text": "Use the Bash tool to run exactly: mkdir rule-dir-4   Do nothing else."})
    made = wait(lambda: (SCRATCH / "rule-dir-4").is_dir() or at_prompt(), 90)
    check((SCRATCH / "rule-dir-4").is_dir() and not at_prompt(), "a fourth mkdir ran with no permission prompt")
    if at_prompt():
        p = at_prompt()
        req("/term/answer", "POST", {"id": hid, "sig": p["prompt"]["sig"], "n": 1})
    wait(lambda: state() == "input", 90)

    # 4. a chained instruction
    s, a = req("/brain/act", "POST", {"verb": "when", "args": [NAME, "finished", "tell", NAME, "Reply with just the word chained."]})
    check(a.get("ok") and "When Wren Rules finishes" in (a.get("text") or ""), f"instruction set: {a.get('text')!r}")
    seq0 = req("/brain/triggers")[1]["seq"]
    req("/term/send", "POST", {"id": hid, "text": "Write a short poem of about twelve lines about a wren. Reply in chat only, use no tools."})
    fired = wait(lambda: [f for f in req(f"/brain/triggers?since={seq0}")[1].get("fired", [])], 180, 2)
    check(fired and fired[0]["line"].startswith("Wren Rules has finished, so I passed"), f"it fired: {fired and fired[0]['line']!r}")
    got = wait(lambda: '"chained' in transcript_text().lower() or "chained\"" in transcript_text().lower(), 120, 2)
    tx = transcript_text()
    check("Reply with just the word chained." in tx, "the message was typed into the session")
    check(got, "the session answered it")
    check(not req("/brain/triggers")[1].get("waiting"), "nothing left waiting (it ran once)")
finally:
    if hid:
        req("/term/close", "POST", {"id": hid})
        time.sleep(7)
        req("/term/forget", "POST", {"id": hid})
    base = Path(os.path.expanduser(r"~\.claude\projects"))
    for d in base.iterdir():
        if d.name.lower().endswith("wren-rules"):
            shutil.rmtree(d, ignore_errors=True)
    shutil.rmtree(SCRATCH.parent, ignore_errors=True)
    # every trace of the scratch project in Luke's own state
    for f, keys in ((IFACE / "luke_rules.json", ("approvals", "added")), (IFACE / "luke_triggers.json", ("waiting",))):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            for k in keys:
                d[k] = [x for x in d.get(k, []) if NAME not in str(x.get("folder", "")) + str(x.get("name", ""))]
            if "offers" in d:
                d["offers"] = {k: v for k, v in d["offers"].items() if NAME not in k}
                d["declined"] = {k: v for k, v in d.get("declined", {}).items() if NAME not in k}
            if "fired" in d:
                d["fired"] = [x for x in d["fired"] if NAME not in x.get("line", "")]
            f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        except FileNotFoundError:
            pass
    print("scratch removed:", not SCRATCH.exists())
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
