"""What Claude Code's question tool (AskUserQuestion) looks like on a hosted session's screen, and what each key does.
Scratch only: opens a session in scratch\\Heron Ask, makes it ask, answers by number, by "Type something", and a
two-question form; prints every screen and what luke_screen makes of it; closes it and removes the scratch folder.
    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe probe_ask.py
"""
import json
import os
import shutil
import sys
import time
import urllib.request

sys.path.insert(0, r"D:\LUKE\interface")
sys.stdout.reconfigure(encoding="utf-8")
import luke_term  # noqa: E402

L = "http://127.0.0.1:8750"
SCRATCH = r"D:\LUKE\eval\takecharge_build\scratch\Heron Ask"
OUT = r"D:\LUKE\eval\takecharge_build\probe_screens"
os.makedirs(OUT, exist_ok=True)


def rq(path, body=None, key=None):
    r = urllib.request.Request(L + path, data=json.dumps(body).encode() if body is not None else None,
                               method="POST" if body is not None else "GET")
    if body is not None:
        r.add_header("Content-Type", "application/json")
    if key:
        r.add_header("X-Luke-Key", key)
    return json.loads(urllib.request.urlopen(r, timeout=60).read() or b"{}")


K = rq("/term/key")["key"]
n_shot = [0]


def shot(hid, why):
    lines, res = luke_term.screen(hid)
    n_shot[0] += 1
    name = f"{n_shot[0]:02d}_{why}"
    with open(os.path.join(OUT, name + ".json"), "w", encoding="utf-8") as fh:
        json.dump({"lines": lines, "classify": res}, fh, ensure_ascii=False, indent=1)
    print(f"\n===== {name}: state={res['state']}")
    for ln in [x for x in lines if x.strip()][-22:]:
        print("   |" + ln.rstrip()[:150])
    p = res.get("prompt")
    if p:
        print("   -> kind", p["kind"], "sure", p["sure"], "title", repr(p["title"]), "q", repr(p["question"][:90]))
        print("   -> options", [(o["n"], o["label"], o.get("free"), o.get("chat"), o["selected"]) for o in p["options"]])
    return res


def wait_state(hid, want, limit=120, kind=None):
    end = time.time() + limit
    res = None
    while time.time() < end:
        _, res = luke_term.screen(hid)
        if res["state"] in want and (not kind or (res.get("prompt") or {}).get("kind") == kind):
            return res
        time.sleep(1)
    return res


hid = None
try:
    os.makedirs(os.path.join(SCRATCH, ".claude"), exist_ok=True)
    with open(os.path.join(SCRATCH, ".claude", "settings.local.json"), "w") as fh:
        json.dump({"permissions": {"defaultMode": "default"}, "model": "haiku"}, fh)
    o = rq("/term/open", {"folder": SCRATCH, "fresh": True}, K)
    hid = o["id"]
    print("opened", o.get("mode"), hid)
    print("input:", wait_state(hid, ("input",), 90)["state"])

    # 1. one question, answered by number
    rq("/term/send", {"id": hid, "text": "Use the AskUserQuestion tool now to ask me exactly one question, 'Which colour?', "
                                          "with the options Red, Green and Blue, each with a one-line description. After I "
                                          "answer, reply with only the colour I chose, in capitals, and nothing else."}, K)
    res = wait_state(hid, ("prompt",), 120, "ask")
    res = shot(hid, "ask_one")
    p = res.get("prompt") or {}
    green = next((x for x in p.get("options", []) if x["label"].lower().startswith("green")), None)
    if green:
        print("\npressing", green["n"], "(Green)")
        luke_term.keys(hid, str(green["n"]))
        time.sleep(1.5)
        shot(hid, "after_number")
        wait_state(hid, ("input",), 90)
        shot(hid, "answered_number")

    # 2. one question, answered with "Type something"
    rq("/term/send", {"id": hid, "text": "Do the same again: AskUserQuestion with one question 'Which colour?' and options Red, "
                                          "Green, Blue. Then reply with only my answer in capitals."}, K)
    res = wait_state(hid, ("prompt",), 120, "ask")
    res = shot(hid, "ask_two")
    p = res.get("prompt") or {}
    free = next((x for x in p.get("options", []) if x.get("free")), None)
    if free:
        print("\npressing", free["n"], "(Type something)")
        luke_term.keys(hid, str(free["n"]))
        time.sleep(1.2)
        shot(hid, "after_free_number")
        luke_term.keys(hid, "purple")
        time.sleep(0.8)
        shot(hid, "after_typing")
        luke_term.keys(hid, "\r")
        time.sleep(1.5)
        shot(hid, "after_enter")
        wait_state(hid, ("input",), 90)
        shot(hid, "answered_free")

    # 3. two questions in one form
    rq("/term/send", {"id": hid, "text": "Now use AskUserQuestion once with TWO questions in the same call: 'Which colour?' "
                                          "(Red, Green, Blue) and 'Which size?' (Small, Large). Then reply with only my two "
                                          "answers, in capitals, separated by a space."}, K)
    res = wait_state(hid, ("prompt",), 120, "ask")
    shot(hid, "form_q1")
    for step in range(4):
        _, res = luke_term.screen(hid)
        p = res.get("prompt")
        if res["state"] != "prompt" or not p:
            break
        first = p["options"][0]
        print(f"\nform step {step}: pressing {first['n']} ({first['label']})")
        luke_term.keys(hid, str(first["n"]))
        time.sleep(1.5)
        shot(hid, f"form_after_{step}")
    wait_state(hid, ("input",), 90)
    shot(hid, "form_done")
finally:
    if hid:
        print("\nclose:", rq("/term/close", {"id": hid}, K))
        time.sleep(8)
        print("forget:", rq("/term/forget", {"id": hid}, K))
    base = os.path.expanduser(r"~\.claude\projects")
    for d in os.listdir(base):
        if d.lower().endswith("heron-ask"):
            shutil.rmtree(os.path.join(base, d), ignore_errors=True)
    shutil.rmtree(os.path.dirname(SCRATCH), ignore_errors=True)
    print("scratch removed:", not os.path.exists(SCRATCH))
