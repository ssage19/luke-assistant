"""Opens (or closes) a scratch session that asks a question with Claude Code's question tool, for checking the phone.
    python demo_ask.py open     -> opens scratch\\Kite Ask, makes it ask, waits for the question
    python demo_ask.py close    -> closes it and removes the scratch folder and its transcript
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
SCRATCH = r"D:\LUKE\eval\takecharge_build\scratch\Kite Ask"


def rq(path, body=None, key=None):
    r = urllib.request.Request(L + path, data=json.dumps(body).encode() if body is not None else None,
                               method="POST" if body is not None else "GET")
    if body is not None:
        r.add_header("Content-Type", "application/json")
    if key:
        r.add_header("X-Luke-Key", key)
    return json.loads(urllib.request.urlopen(r, timeout=60).read() or b"{}")


K = rq("/term/key")["key"]
mine = [x for x in rq("/term/state", key=K)["sessions"] if x["folder"].endswith("Kite Ask")]
if sys.argv[1] == "open":
    os.makedirs(os.path.join(SCRATCH, ".claude"), exist_ok=True)
    with open(os.path.join(SCRATCH, ".claude", "settings.local.json"), "w") as fh:
        json.dump({"permissions": {"defaultMode": "default"}, "model": "haiku"}, fh)
    hid = mine[0]["id"] if mine else rq("/term/open", {"folder": SCRATCH, "fresh": True}, K)["id"]
    end = time.time() + 90
    while time.time() < end and luke_term.screen(hid)[1]["state"] != "input":
        time.sleep(1)
    rq("/term/send", {"id": hid, "text": "Use the AskUserQuestion tool now to ask me one question, 'Which colour should the "
                                         "test banner be?', with the options Red, Green and Blue, each with a one-line "
                                         "description. After I answer, reply with only the colour, in capitals."}, K)
    end = time.time() + 120
    while time.time() < end:
        res = luke_term.screen(hid)[1]
        if res["state"] == "prompt" and (res.get("prompt") or {}).get("kind") == "ask":
            print("asking:", hid, res["prompt"]["question"])
            break
        time.sleep(1)
else:
    for x in mine:
        print("close:", rq("/term/close", {"id": x["id"]}, K))
        time.sleep(8)
        print("forget:", rq("/term/forget", {"id": x["id"]}, K))
    base = os.path.expanduser(r"~\.claude\projects")
    for d in os.listdir(base):
        if d.lower().endswith("kite-ask"):
            shutil.rmtree(os.path.join(base, d), ignore_errors=True)
    shutil.rmtree(os.path.dirname(SCRATCH), ignore_errors=True)
    print("removed:", not os.path.exists(SCRATCH))
