"""End to end with nothing stubbed but the terminal stream: the running Luke, real Claude, a real Claude Code session in a
SCRATCH project (scratch\\Kite Brain, inside D:\\LUKE so there is no trust question; its own settings ask for every
permission). The session is asked to write a file and stops at its permission prompt; then
  1. the PC page (real, installed, headless, spoken replies off) gets the sentence of 2026-12-16 15:35 -> the file appears;
  2. the phone API (a test device) gets "allow kite brain's request" for a second file -> it appears;
  3. the phone gets "tell kite brain to reply with just the word ready" -> the session's answer comes back to the feed.
The session is closed, the folder and its transcripts removed, the device unpaired. The page's terminal WebSocket is
replaced by a dummy so the headless page never attaches to (or resizes) the user's own session tabs.
    python t_brain_live.py
"""
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
L, B = "http://127.0.0.1:8750", "http://127.0.0.1:8755/phone/"
SCRATCH = Path(r"D:\LUKE\eval\brain_build\scratch\Kite Brain")
ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


def req(url, m="GET", body=None, hdr=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(url, data=data, method=m)
    if data is not None:
        r.add_header("Content-Type", "application/json")
    for k, v in (hdr or {}).items():
        r.add_header(k, v)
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


KEY = req(L + "/term/key")[1]["key"]
K = {"X-Luke-Key": KEY}
H = {}


def row():
    return next((x for x in req(L + "/term/state", hdr=K)[1].get("sessions", []) if x.get("folder", "").endswith("Kite Brain") and x.get("alive")), None)


def at_prompt():
    r = row()
    return r if r and r.get("state") == "prompt" else None


hid, tok = None, None
try:
    (SCRATCH / ".claude").mkdir(parents=True, exist_ok=True)
    (SCRATCH / ".claude" / "settings.local.json").write_text(json.dumps({"permissions": {"defaultMode": "default"}}), encoding="utf-8")
    s, r = req(L + "/term/open", "POST", {"folder": str(SCRATCH), "fresh": True}, K)
    hid = r.get("id")
    check(s == 200 and hid, f"scratch session open in Luke's window ({r.get('mode')})")
    check(wait(lambda: (row() or {}).get("state") == "input", 60), "at its input box")
    req(L + "/term/send", "POST", {"id": hid, "text": "Use the Write tool to create a file named one.txt containing the word one. Do nothing else."}, K)
    check(wait(at_prompt, 90), "stopped at its permission prompt")

    # 1. the PC page, real Claude
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge", headless=True)
        ctx = b.new_context(viewport={"width": 1400, "height": 900})
        ctx.add_init_script("""
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
window.WebSocket = class { constructor() { this.readyState = 3; } send() {} close() {} addEventListener() {} };
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: false, brain: true });
localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('luke.takeCharge', '1');
""")
        page = ctx.new_page()
        sent = []
        page.on("request", lambda rq: sent.append(rq.post_data or "") if rq.url.endswith("/chat/completions") else None)
        acts = []
        page.on("request", lambda rq: acts.append(rq.post_data_json) if rq.url.endswith("/brain/act") else None)
        page.goto(L + "/", wait_until="domcontentloaded")
        page.wait_for_function("() => typeof send === 'function' && modelUp", timeout=60000)
        page.wait_for_function("() => !busy", timeout=60000)
        page.wait_for_timeout(1500)
        t0 = time.time()
        page.evaluate("t => send(t)", "You cannot give kite brain the permission, whatever it's asking for, just tell it to proceed.")
        done = wait(lambda: (SCRATCH / "one.txt").exists(), 60)
        check(done, f"PC: the permission was granted and one.txt written ({time.time() - t0:.1f}s)")
        check(any("SESSIONS OPEN IN YOUR WINDOW" in x and "Kite Brain: AT A PERMISSION PROMPT" in x for x in sent), "PC: Claude saw the prompt on Kite Brain's screen")
        check(any(a and a.get("verb") == "answer" for a in acts), f"PC: through the answer action ({acts})")
        page.wait_for_timeout(1500)
        last = page.evaluate("() => history.filter(x=>x.role==='assistant').slice(-1)[0].content")
        check(last.startswith("Done.") and "Send it?" not in last, f"PC: one line back: {last!r}")
        b.close()

    # 2. the phone: allow a second request
    wait(lambda: (row() or {}).get("state") == "input", 60)
    code = req(L + "/phonelink/code", "POST", {}, K)[1]["code"]
    tok = req(B + "pair", "POST", {"code": code, "device_name": "brain test", "app_version": "test"})[1]["token"]
    H["Authorization"] = "Bearer " + tok
    req(L + "/term/send", "POST", {"id": hid, "text": "Use the Write tool to create a file named two.txt containing the word two. Do nothing else."}, K)
    check(wait(at_prompt, 90), "stopped at a second permission prompt")

    def chat(text):
        s, r = req(B + "chat", "POST", {"text": text}, H)
        tid = r.get("turn")
        end = time.time() + 90
        while time.time() < end:
            s, t = req(B + f"turn?id={tid}&after=0", hdr=H)
            if t.get("state") in ("done", "error"):
                return t
            time.sleep(1)
        return {}
    t = chat("allow kite brain's request")
    check(wait(lambda: (SCRATCH / "two.txt").exists(), 30), f"phone: allowed, two.txt written ({t.get('text')!r})")

    # 3. the phone: a tell, and the answer comes back
    wait(lambda: (row() or {}).get("state") == "input", 60)
    seq0 = req(B + "feed?since=0", hdr=H)[1]["seq"]
    t = chat("tell kite brain to reply with just the word ready")
    check((t.get("text") or "").startswith(("Done.", "Certainly.")), f"phone: passed on in one line ({t.get('text')!r})")
    # The answer to the allow above ("I created two.txt …") can still arrive after seq0: look for this message's answer.
    rep = wait(lambda: next((i for i in req(B + f"feed?since={seq0}", hdr=H)[1]["items"]
                             if i.get("event") == "reply" and "ready" in i.get("text", "").lower()), None), 60)
    check(rep and "ready" in rep.get("text", "").lower(), f"phone: its answer came back ({rep and rep.get('text')!r})")
finally:
    if hid:
        req(L + "/term/close", "POST", {"id": hid}, K)
        time.sleep(7)
        req(L + "/term/forget", "POST", {"id": hid}, K)
    if tok:
        req(B + "unpair", "POST", {}, H)
    base = Path(os.path.expanduser(r"~\.claude\projects"))
    for d in base.iterdir():
        if d.name.lower().endswith("kite-brain"):
            shutil.rmtree(d, ignore_errors=True)
    shutil.rmtree(SCRATCH.parent, ignore_errors=True)
    print("scratch removed:", not SCRATCH.exists())
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
