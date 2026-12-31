"""Settings by voice, wider (1.3.1): every 1.3 setting (Reminders, the workbench folder, Connections and each
connection's switches, the care card, Getting set up, updates) and several settings in one request. The page in a
headless browser against the running Luke, with every setting, connection and update route stubbed (nothing on this PC
changes), spoken replies off. Runs the page's own functions (brainVerb, runActions, doNow) as a Claude reply would.
    python t_settings_more_page.py          (system Python, which has Playwright; LUKE_PAGE_FILE for a built page)
"""
import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from page_file import use_page_file  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
L = "http://127.0.0.1:8750"
ok = bad = 0
HM = re.compile(r"^(?:|([01]\d|2[0-3]):[0-5]\d)$")
BASE = {"channelEnter": False, "ruleOffers": True, "learn": True, "quiet_on": True, "quiet_from": "22:00", "quiet_to": "07:00",
        "speak_reminders": True, "brief_morning": "", "brief_evening": "", "workbench_root": "", "wake_for_schedule": False,
        "connect_mode": "auto", "connect_local_tools": False}
PREFS = {"prefs": dict(BASE), "loosens": {}, "applies": {k: True for k in BASE}}
SAVED, CHECKED, FLAGS, UPDATES = [], [], [], []
CONNS = [{"id": "c1", "kind": "calendar", "name": "Work calendar", "on": True, "in_today": True, "in_brief": True, "policy": "allowed", "cfg": {}, "last": {}},
         {"id": "c2", "kind": "notes", "name": "Saltmarsh notes", "on": True, "in_today": True, "in_brief": True, "policy": "allowed", "cfg": {}, "last": {}}]
UPD = {"version": "1.3.1", "auto": True, "available": False}


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


STUB = """
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
window.WebSocket = class { constructor() { this.readyState = 3; } send() {} close() {} addEventListener() {} };
// no opening rundown: its (stand-in, empty) reply landed as the newest line in the middle of the checks now and then
try { localStorage.removeItem('luke.setupHidden'); localStorage.setItem('luke.settings', JSON.stringify({greeting: 'none', takeCharge: false})); } catch (e) {}
"""


def js(rt, body, status=200):
    return rt.fulfill(status=status, content_type="application/json", body=json.dumps(body))


def route(rt):
    u, m = rt.request.url, rt.request.method
    path = u.split("?")[0]
    d = json.loads(rt.request.post_data or "{}") if m == "POST" else {}
    if path.endswith("/brain/prefs"):
        if m == "POST":
            k, v = d.get("key"), d.get("value")
            good = k in BASE and isinstance(v, type(BASE[k]))
            why = "" if good else "not a setting"
            if good and k in ("quiet_from", "quiet_to", "brief_morning", "brief_evening") and not HM.match(v):
                good, why = False, "A time is written as HH:MM, for example 22:00."
            if good and k == "workbench_root" and v in ("C:\\", "C:\\Windows"):
                good, why = False, "that folder is off limits"
            if d.get("check") is True:
                CHECKED.append(d)
                return js(rt, {"ok": good, "error": why})
            if good:
                SAVED.append({"key": k, "value": v})
                PREFS["prefs"][k] = v
            return js(rt, {"ok": good, "error": why, **PREFS})
        return js(rt, PREFS)
    if path.endswith("/connect/state"):
        return js(rt, {"connections": CONNS, "builtins": [], "mode": PREFS["prefs"]["connect_mode"], "provider": "local",
                       "local_tools": PREFS["prefs"]["connect_local_tools"], "leaves_pc": False})
    if path.endswith("/connect/flags"):
        FLAGS.append(d)
        for c in CONNS:
            if c["id"] == d.get("id"):
                c.update({k: v for k, v in d.items() if k != "id"})
                return js(rt, {"ok": True, "conn": c})
        return js(rt, {"ok": False, "error": "No such connection."})
    if path.endswith("/connect/checklist"):
        return js(rt, {"items": [], "all_done": True, "done": 0, "total": 0})
    if path.endswith("/update/auto"):
        UPDATES.append(d)
        UPD["auto"] = bool(d.get("on"))
        return js(rt, dict(UPD))
    if path.endswith("/update/state"):
        return js(rt, dict(UPD))
    if path.endswith("/brain/care/claim"):
        return js(rt, {"card": None})
    if path.endswith("/brain/act"):
        return js(rt, {"ok": True, "text": "Done."})
    if path.endswith("/channels"):
        return js(rt, {"channels": []})
    if any(x in u for x in ("/chat/completions", "/speak", "/term/open", "/term/answer", "/term/send", "/term/close", "/brain/turn",
                            "/session_start", "/session_send", "/term/notify", "/wake_listen", "/phonelink/", "/brain/today")):
        return rt.fulfill(status=200, content_type="application/json", body="{}")
    return rt.continue_()


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    ctx = b.new_context(viewport={"width": 1400, "height": 900})
    ctx.route("**/*", route)
    use_page_file(ctx)
    ctx.add_init_script(STUB)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(L + "/", wait_until="load")
    page.wait_for_function("() => typeof brainVerb === 'function' && typeof settingsMany === 'function' && !!document.getElementById('t-carecard')", timeout=60000)
    page.evaluate("() => { S.voiceOn = false; S.length = 'brief'; S.appearance = 'dark'; applySettingsUI(); }")
    page.wait_for_function("() => PREFS && PREFS.prefs && PREFS.prefs.quiet_from === '22:00'", timeout=10000)
    page.evaluate("async () => { await connLoad(); UPD.st = {version: '1.3.1', auto: true}; }")

    def last():
        return page.evaluate("() => { const m = [...document.querySelectorAll('#log .msg')].slice(-1)[0]; return m ? (m.dataset.raw || m.querySelector('.body').textContent) : ''; }")

    def verb(args, said="", barge=False):
        page.evaluate("async ([a, s, b]) => { pendingDo = null; await brainVerb({verb: 'set', args: a}, s, {barge: b}, false); }", [args, said, barge])
        return last()

    def pend():
        return page.evaluate("() => pendingDo ? {verb: pendingDo.verb, args: pendingDo.args} : null")

    def yes():
        page.evaluate("async () => { const pd = pendingDo; pendingDo = null; await doNow(pd, 'Yes.'); }")
        return last()

    # 1. what Claude is shown
    c = page.evaluate("() => settingsCtx()")
    for k in ("quiet_on = on", "quiet_from = 22:00", "quiet_to = 07:00", "speak_reminders = on", "brief_morning = off",
              "wake_for_schedule = off", "workbench_root = the default", "connect_mode = auto", "connect_local_tools = off",
              "careCard = on", "setupCard = on", "autoUpdate = on", "in_today:Work calendar = on", "in_brief:Work calendar = on",
              "on:Saltmarsh notes = on", "key=value; key=value"):
        check(k in c, f"the context lists {k}")
    check("in_today:Saltmarsh notes" not in c, "a notes folder has no Today switches")

    # 2. one setting at a time: what loosens is read back, the rest is done at once
    n = len(SAVED)
    out = verb(["quiet_on", "off"], "turn off quiet hours")
    check(len(SAVED) == n and (pend() or {}).get("verb") == "set" and "Turn quiet hours off" in out, f"quiet hours off: read back ({out[-70:]!r})")
    out = yes()
    check(SAVED[-1] == {"key": "quiet_on", "value": False} and "Done" in out, "…after the yes it is off")
    PREFS["prefs"]["quiet_on"] = True
    page.evaluate("() => prefsLoad()")
    out = verb(["quiet_from", "23:00"], "quiet hours from eleven")
    check(len(SAVED) == n + 1 and "fewer quiet hours" in out, f"narrower quiet hours: read back ({out[-80:]!r})")
    out = verb(["quiet_from", "9 pm"], "quiet hours from nine pm")
    check(SAVED[-1] == {"key": "quiet_from", "value": "21:00"} and not pend(), f"wider quiet hours: at once, 9 pm as 21:00 ({out[-60:]!r})")
    out = verb(["quiet_to", "6am"], "quiet until six")
    check(SAVED[-1]["value"] == "21:00" and (pend() or {}).get("args") == ["quiet_to", "06:00"] and "fewer quiet hours" in out,
          "quiet until 6am (earlier than 07:00): read back as 06:00")
    out = verb(["quiet_to", "08:00"], "quiet until eight")
    check(SAVED[-1] == {"key": "quiet_to", "value": "08:00"} and not pend(), "quiet until 08:00 (wider): at once")
    out = verb(["quiet_to", "05:00"], "quiet until five")
    check(SAVED[-1]["value"] == "08:00" and "fewer quiet hours" in out, "quiet until 05:00 (narrower): read back")
    out = verb(["quiet_to", "25:00"], "")
    check("Which?" in out and "HH:MM" in out, f"a time it cannot take: said what it can be ({out[-70:]!r})")
    out = verb(["brief_morning", "7:30am"], "morning brief at half seven")
    check(SAVED[-1] == {"key": "brief_morning", "value": "07:30"}, f"morning brief at 07:30 ({out[-60:]!r})")
    out = verb(["brief_morning", "off"], "no morning brief")
    check(SAVED[-1] == {"key": "brief_morning", "value": ""} and "off" in out, "morning brief off")
    out = verb(["speak_reminders", "off"], "don't say reminders aloud")
    check(SAVED[-1] == {"key": "speak_reminders", "value": False}, "reminders not spoken: at once")
    out = verb(["wake_for_schedule", "on"], "wake the pc for scheduled work")
    check(SAVED[-1]["key"] != "wake_for_schedule" and "wake the PC" in out, f"waking the PC: read back ({out[-70:]!r})")
    # the workbench folder: the server's checks first, then always read back
    nc = len(CHECKED)
    out = verb(["workbench_root", "C:\\"], "put the workbench in C")
    check(len(CHECKED) == nc + 1 and not pend() and "off limits" in out, f"a refused folder is never read back ({out[-70:]!r})")
    out = verb(["workbench_root", "D:\\Heron Yard Bench"], "use D Heron Yard Bench for the workbench")
    check(CHECKED[-1].get("check") is True and (pend() or {}).get("args") == ["workbench_root", "D:\\Heron Yard Bench"]
          and "Make workbench jobs in D:\\Heron Yard Bench?" in out, "a good folder: checked, then read back")
    yes()
    check(SAVED[-1] == {"key": "workbench_root", "value": "D:\\Heron Yard Bench"}, "…and kept after the yes")
    out = verb(["connect_mode", "tools"], "let the model use tools for my connections")
    check(SAVED[-1] == {"key": "connect_mode", "value": "tools"}, "connections mode: at once")
    out = verb(["connect_local_tools", "on"], "let this pc's model call tools")
    check(SAVED[-1]["key"] != "connect_local_tools" and "call your connections" in out, "local tools: read back")
    # a connection's switches, by its name
    out = verb(["in_brief:Work calendar", "off"], "leave the work calendar out of the brief")
    check(FLAGS[-1:] == [{"id": "c1", "in_brief": False}] and not pend(), f"a connection out of the brief: /connect/flags ({FLAGS[-1:]})")
    out = verb(["on:work", "off"], "stop using the work calendar")
    check(FLAGS[-1] == {"id": "c1", "on": False}, "named in part: switched off at once")
    out = verb(["on:Work calendar", "on"], "use the work calendar again")
    check(FLAGS[-1] == {"id": "c1", "on": False} and "Switch the connection Work calendar back on" in out, "switching one back on: read back")
    # the care card, Getting set up, updates
    verb(["careCard", "off"], "no more look after card")
    check(page.evaluate("() => [S.careCard, document.getElementById('t-carecard').classList.contains('on')]") == [False, False], "care card off, its row too")
    verb(["setupCard", "off"], "hide getting set up")
    check(page.evaluate("() => localStorage.getItem('luke.setupHidden')") == "1"
          and not page.evaluate("() => document.getElementById('t-setupcard').classList.contains('on')"), "Getting set up hidden")
    verb(["setupCard", "on"], "show getting set up again")
    check(page.evaluate("() => localStorage.getItem('luke.setupHidden')") is None, "…and shown again")
    out = verb(["autoUpdate", "off"], "stop updating yourself")
    check(not UPDATES and "Stop updating automatically" in out, "updates off: read back")
    yes()
    check(UPDATES[-1:] == [{"on": False}], f"…after the yes, through Settings' own switch ({UPDATES})")

    # 3. several in one request
    page.evaluate("() => { S.length = 'brief'; S.appearance = 'dark'; applySettingsUI(); }")
    PREFS["prefs"].update(quiet_on=True, quiet_from="22:00", quiet_to="07:00")
    page.evaluate("() => prefsLoad()")
    n = len(SAVED)
    out = verb(["length=detailed; appearance=light; quiet_from=21:30"], "give me detailed answers, use the light theme and keep quiet from half nine")
    st = page.evaluate("() => [S.length, S.appearance]")
    check(st == ["detailed", "light"] and SAVED[n:] == [{"key": "quiet_from", "value": "21:30"}] and not pend(),
          f"nothing loosening, all his words: done at once ({st}, {SAVED[n:]})")
    check(out.startswith("Done:") and "reply length detailed" in out and "quiet hours start 21:30" in out, f"one summary line ({out[:120]!r})")
    nmsg = page.evaluate("() => document.querySelectorAll('#log .msg').length")
    page.evaluate("async () => { const m = [...document.querySelectorAll('#log .msg')].slice(-1)[0]; const u = [...m.querySelectorAll('button')].find(x => x.textContent === 'Undo'); u.click(); }")
    page.wait_for_function("() => { const m = [...document.querySelectorAll('#log .msg')].slice(-1)[0]; return [...m.querySelectorAll('button')].some(x => /Undone/.test(x.textContent)); }", timeout=5000)
    st = page.evaluate("() => [S.length, S.appearance]")
    check(st == ["brief", "dark"] and SAVED[-1] == {"key": "quiet_from", "value": "22:00"}, f"one Undo puts every one back ({st}, {SAVED[-1]})")
    check(page.evaluate("() => document.querySelectorAll('#log .msg').length") == nmsg, "…without another message")
    n = len(SAVED)
    out = verb(["length=normal", "quiet_on=off"], "normal answers and no quiet hours")
    p = pend() or {}
    check(p.get("verb") == "set" and p.get("args", [None])[0] == "*" and len(SAVED) == n and page.evaluate("() => S.length") == "brief",
          "one loosening item: the whole list is read back, nothing changed")
    check(out.startswith("I’ll keep replies normal and turn quiet hours off (reminders may be said aloud at any hour). Go ahead?"),
          f"…in one sentence, the loosening one marked ({out[:140]!r})")
    out = yes()
    check(page.evaluate("() => S.length") == "normal" and SAVED[-1] == {"key": "quiet_on", "value": False} and out.count("Done:") == 1,
          f"one yes applies them all, one line ({out[:100]!r})")
    PREFS["prefs"]["quiet_on"] = True
    page.evaluate("() => prefsLoad()")
    out = verb(["length=brief; appearance=light"], "brief answers and the light theme", barge=True)
    check((pend() or {}).get("args", [None])[0] == "*" and page.evaluate("() => S.length") == "normal", "said over his voice: read back")
    out = verb(["length=brief; appearance=light"], "what's on my list today")
    check((pend() or {}).get("args", [None])[0] == "*", "not in his own words: read back")
    out = verb(["length=brief; warp drive=on; quiet_to=99:00"], "brief answers please")
    check(page.evaluate("() => S.length") == "brief" and "warp drive" in out and "isn’t done" in out and "quiet hours end" in out,
          f"unknown or impossible items are said as not done; the rest is done ({out[-150:]!r})")
    out = verb(["quiet_on=on; length=detailed"], "detailed answers and keep the quiet hours")
    check(page.evaluate("() => S.length") == "detailed" and "already" not in out and out == "Done: reply length detailed.",
          f"a setting already so is not said beside real changes ({out!r})")
    # several set lines in one reply are one action
    m = page.evaluate("() => setsAsOne([{verb:'set',args:['length','normal']},{verb:'remember',args:['x']},{verb:'set',args:['appearance=dark; quiet_to=08:00']}])")
    check(m == [{"verb": "set", "args": ["length=normal", "appearance=dark", "quiet_to=08:00"]}, {"verb": "remember", "args": ["x"]}],
          f"setsAsOne: one set action where the first was ({m})")
    page.evaluate("async () => { pendingDo = null; S.appearance = 'dark'; applySettingsUI(); await runActions([{verb:'set',args:['length','normal']},{verb:'set',args:['appearance','light']}], "
                  "'normal length answers and the light theme', false, '', {barge:false}); }")
    st = page.evaluate("() => [S.length, S.appearance]")
    check(st == ["normal", "light"] and last() == "Done: reply length normal, appearance light.", f"two set lines: one summary ({st}, {last()[:80]!r})")
    n0 = page.evaluate("() => document.querySelectorAll('#log .msg').length")
    page.evaluate("async () => { pendingDo = null; S.length = 'brief'; await runActions([{verb:'set',args:['length','detailed']},{verb:'set',args:['appearance','light']},"
                  "{verb:'set',args:['rate','1.2']}], 'detailed answers, light theme and speak faster', false, '', {barge:false}); }")
    check(page.evaluate("() => [S.length, S.appearance]") == ["detailed", "light"] and "more than" not in last() and "first two" not in last(),
          "three set lines are not three actions")
    check(not errs, f"no page errors ({errs[:2]})")
    b.close()
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
