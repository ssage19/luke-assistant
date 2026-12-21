"""Check 6 (1.3 validation): accessibility and contrast of every new 1.3 screen on the PC page, in a real browser.

The page is this checkout's built interface/ui/index.html (LUKE_PAGE_FILE overrides), opened on a port nobody listens
on: every request is answered here (the page's own files; /brain/today, /brain/tasks, /brain/record, /brain/workbench,
/brain/triggers, /connect/*, /phonelink/handoff by scripted stand-ins with made-up names; the rest from
eval/demo/make_demo.py). Nothing reaches a running Luke, nothing real is read.

Screens: Today (with Results: a workbench job and a scheduled run), the Record (Actions and Sent out), reminder cards
(with Later… open) and a list change's quiet line with Undo, the workbench result card and its Copy back… sheet,
Settings › Reminders › Scheduled, Settings › Connections (the scope form, Test Read with a result, the Today and
"Never leaves this PC" switches, "See what left this PC"), hand-off ("Take This With Me" on the session line and the
draft toast). Each in light and dark, at 1400 and 390 px:
  names on every control; 44 px targets at 390 (and the house's 44 px rule wherever a11y_check.py applies it);
  a visible focus ring on every Tab stop (and the ring's own contrast, 3:1); every visible text >= 4.5:1, computed
  from the real colours and every background behind it (opacity included); reduced motion: no running animation and
  no transition left in the new screens.

    python pc_a11y13.py            (the system Python, which has Playwright)   -> pc_a11y13.json beside it
"""
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "eval" / "demo"))
UI = ROOT / "interface" / "ui"
PAGE = Path(os.environ.get("LUKE_PAGE_FILE") or UI / "index.html")
BASE = "http://127.0.0.1:18861"                          # nothing listens here: every request is answered by a route
import make_demo  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
AUDIT = (HERE / "audit.js").read_text(encoding="utf-8")
INIT = """
try{ delete window.BroadcastChannel; }catch(e){}
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: false, brain: true, appearance: '%SCHEME%' });
localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('luke.takeCharge', '1');
localStorage.setItem('luke.lastBrief', String(Date.now()));
try { navigator.mediaDevices.getUserMedia = () => Promise.reject(new Error('no microphone here')); } catch (e) {}
"""
NOW = time.time()


def hm(t):
    return time.strftime("%H:%M", time.localtime(t))


# ------------------------------------------------------------------ stand-in data (made-up names only)
DOC = {"v": 1, "t": NOW, "date": time.strftime("%Y-%m-%d"), "day_label": "Monday 21 December", "fresh_t": NOW,
       "next": {"id": "e:c2:1", "title": "Stand-up", "start": NOW + 1500, "start_hm": hm(NOW + 1500), "end": NOW + 3300,
                "end_hm": hm(NOW + 3300), "in_s": 1500, "where": "Room 2", "conn": "Work", "now": False},
       "calendar": {"items": [
           {"id": "e:c2:0", "conn": "Work", "title": "Early sync", "start": NOW - 7200, "start_hm": hm(NOW - 7200), "end": NOW - 3600,
            "end_hm": hm(NOW - 3600), "all_day": False, "where": "", "overlaps": [], "now": False, "past": True},
           {"id": "e:c2:1", "conn": "Work", "title": "Stand-up", "start": NOW + 1500, "start_hm": hm(NOW + 1500), "end": NOW + 3300,
            "end_hm": hm(NOW + 3300), "all_day": False, "where": "Room 2", "overlaps": [], "now": False, "past": False},
           {"id": "e:c2:3", "conn": "Work", "title": "Design review", "start": NOW + 18000, "start_hm": hm(NOW + 18000), "end": NOW + 21600,
            "end_hm": hm(NOW + 21600), "all_day": False, "where": "", "overlaps": ["e:c1:1"], "now": False, "past": False},
           {"id": "e:c1:1", "conn": "Home", "title": "Dentist", "start": NOW + 19800, "start_hm": hm(NOW + 19800), "end": NOW + 23400,
            "end_hm": hm(NOW + 23400), "all_day": False, "where": "High Street", "overlaps": ["e:c2:3"], "now": False, "past": False}],
           "errors": ["Family calendar"]},
       "mail": {"items": [{"id": "m:m1:0.1", "conn": "Personal mail", "from_name": "Sam Ortiz", "from_addr": "sam@friends.example",
                           "subject": "Dinner on Friday?", "t": NOW - 600, "date_hm": hm(NOW - 600), "unread": True, "tier": "person",
                           "why": "you've written to them"}],
                "counts": {"person": 1, "direct": 0, "cc": 3, "fyi": 12}, "errors": ["Work mail"]},
       "tasks": {"overdue": [{"id": "t00000001", "text": "call the garage", "due_hm": "06:30", "due_label": "Today 06:30", "state": "open"}],
                 "today": [{"id": "t00000002", "text": "post the parcel", "due_hm": "17:00", "due_label": "Today 17:00", "state": "open"}],
                 "later": 2, "done_today": 1},
       "projects": {"needs_you": [{"id": "p1", "name": "Heron Yard", "questions": ["Should I merge the branch?"], "wait": ""}],
                    "overnight": [{"id": "p3", "name": "Wren Mill", "did": "3 turns finished", "standing": "tests pass", "last_t": NOW - 3600}],
                    "running": []},
       "results": [{"kind": "workbench", "id": "w1a2b3c", "name": "Budget", "t": NOW - 60, "state": "done",
                    "line": "1 new file, 1 changed", "actions": ["copy_back", "open"]},
                   {"kind": "schedule", "id": "r00000001", "name": "Heron Yard", "t": NOW - 600, "state": "finished",
                    "state_word": "Finished", "line": "Heron Yard's 02:00 run finished: 3 commits; tests passed.",
                    "term": "hy", "alive": True, "actions": ["open"]},
                   {"kind": "schedule", "id": "r00000002", "name": "Wren Mill", "t": NOW - 900, "state": "missed",
                    "state_word": "Missed", "line": "I was off at 02:00, so Wren Mill's run didn't happen.", "term": "", "alive": False, "actions": []},
                   {"kind": "schedule", "id": "r00000003", "name": "Kestrel Forge", "t": NOW - 1200, "state": "needs_you",
                    "state_word": "Needs you", "line": "Kestrel Forge's run is waiting for a permission.", "term": "kf", "alive": True, "actions": ["open"]},
                   {"kind": "schedule", "id": "r00000004", "name": "Larch Point", "t": NOW - 1500, "state": "failed",
                    "state_word": "Failed", "line": "Larch Point's run stopped: usage limit.", "term": "", "alive": False, "actions": []}],
       "sources": [{"kind": "calendar", "name": "Work", "in_brief": True, "policy": "allowed", "ok": True},
                   {"kind": "calendar", "name": "Family calendar", "in_brief": True, "policy": "never", "ok": False}],
       "privacy": "For the spoken brief, subjects, senders and event titles go to Claude; message bodies never."}


def task(tid, text, fired=True, overdue=False):
    return {"id": tid, "text": text, "kind": "reminder", "due": NOW, "due_hm": "17:00", "due_label": "Today 17:00", "every": None,
            "state": "open", "overdue": overdue, "snoozed_until": None, "created": NOW - 600, "done_t": None, "origin": "pc",
            "fired_t": NOW if fired else None}


TASKS = {"seq": 3, "tasks": [task("t00000011", "lock the shed"), task("t00000012", "water the plants", overdue=True),
                             task("t00000013", "buy stamps", fired=False)],
         "fired": [{"seq": 2, "t": NOW - 30, "id": "t00000011", "text": "lock the shed", "line": "Reminder: lock the shed.",
                    "speak": False, "why_quiet": "quiet hours", "missed": False, "said": True}],
         "unsaid": [], "last_ref": ""}
ACTS = [{"id": "a0000000001", "t": NOW - 60, "t_hm": hm(NOW - 60), "t_label": "Today " + hm(NOW - 60), "kind": "act", "action": "rule",
         "line": "Always allowed now: npm test", "who": "pc", "said": "always allow npm test in heron yard", "folder": "x",
         "name": "Heron Yard", "result": "ok", "undo": {"kind": "rule", "ref": "x|Bash(npm test *)"}, "undone": False, "can_undo": True},
        {"id": "a0000000002", "t": NOW - 120, "t_hm": hm(NOW - 120), "t_label": "Today " + hm(NOW - 120), "kind": "act", "action": "away",
         "line": "Away mode on", "who": "phone", "said": "", "folder": "", "name": "", "result": "ok",
         "undo": {"kind": "away", "ref": "off"}, "undone": False, "can_undo": True},
        {"id": "a0000000003", "t": NOW - 300, "t_hm": hm(NOW - 300), "t_label": "Today " + hm(NOW - 300), "kind": "act", "action": "guard",
         "line": "Away mode held “git push” in Kestrel Forge for your yes", "who": "system", "said": "", "folder": "",
         "name": "Kestrel Forge", "result": "asked", "undo": None, "undone": False, "can_undo": False},
        {"id": "a0000000004", "t": NOW - 400, "t_hm": hm(NOW - 400), "t_label": "Today " + hm(NOW - 400), "kind": "act", "action": "tell",
         "line": "I passed in: “rebase on main”", "who": "pc", "said": "tell wren mill to rebase on main", "folder": "",
         "name": "Wren Mill", "result": "ok", "undo": None, "undone": True, "can_undo": False},
        {"id": "a0000000005", "t": NOW - 500, "t_hm": hm(NOW - 500), "t_label": "Today " + hm(NOW - 500), "kind": "act", "action": "tell",
         "line": "Couldn't pass in: “deploy it”", "who": "schedule", "said": "", "folder": "",
         "name": "Larch Point", "result": "failed", "undo": None, "undone": False, "can_undo": False}]
SENT = [{"id": "x0000000001", "t": NOW - 30, "t_hm": hm(NOW - 30), "t_label": "Today " + hm(NOW - 30), "purpose": "reply",
         "provider": "claude_code", "model": "sonnet", "origin": "pc", "sources": ["Work mail", "memory"],
         "items": ["m:k1:0.12", "m:k1:0.13"], "chars": 4210, "profile": True, "withheld": ["Home mail"]},
        {"id": "x0000000002", "t": NOW - 90, "t_hm": hm(NOW - 90), "t_label": "Today " + hm(NOW - 90), "purpose": "brief",
         "provider": "claude_code", "model": "", "origin": "pc", "sources": [], "items": [], "chars": 900, "profile": False, "withheld": []}]
DL = "C:\\Users\\Robin\\Downloads"
JOB = {"id": "w1a2b3c", "name": "Budget", "slug": "Budget", "folder": "C:\\Users\\Robin\\LUKE Workbench\\2026-12-21 Budget",
       "created": NOW - 600, "state": "done", "instruction": "Make a monthly budget", "term": "0123456789ab",
       "result": {"t": NOW - 60, "new": ["out/budget.xlsx"], "changed": ["in/statement-nov.csv"]}, "origin": "pc",
       "copied_t": None, "sources": [], "line": "1 new file, 1 changed; waiting for you to copy back", "summary": "1 new file, 1 changed"}
PLAN = [{"from": "out/budget.xlsx", "to": DL + "\\budget.xlsx", "action": "new", "why": "", "size": 20480},
        {"from": "in/statement-nov.csv", "to": DL + "\\statement-nov.csv", "action": "overwrite", "why": "", "size": 312},
        {"from": "out/notes.txt", "to": DL + "\\notes.txt", "action": "skip", "why": "the original changed since it was copied", "size": 12}]
TIMED = [{"id": "a1b2c3d4e5", "line": "Every day at 02:00 I'll start a new session in Heron Yard: “run the tests”, with away mode's checks on.",
          "then": "session", "name": "Heron Yard", "next": NOW + 50000, "next_label": "Tomorrow 02:00", "every": True},
         {"id": "f6e5d4c3b2", "line": "At 21:00 tonight I'll pass “pull the changes” to Kestrel Forge.", "then": "tell", "name": "Kestrel Forge",
          "next": NOW + 3000, "next_label": "Today 21:00", "every": False}]
PREFS = {"brief_morning": "07:30", "brief_evening": "", "quiet_on": True, "quiet_from": "22:00", "quiet_to": "07:00",
         "speak_reminders": True, "wake_for_schedule": False, "learn": True}
CONN_STATE = {"ok": True, "leaves_pc": True, "builtins": [], "mode": "auto", "local_tools": False, "provider": "claude_code", "uses": "tools",
              "kinds": ["mail", "calendar", "notes", "mcp"],
              "connections": [{"id": "k1", "kind": "mail", "name": "Work mail", "on": True, "in_today": True, "in_brief": True, "policy": "allowed",
                               "cfg": {"host": "imap.example.com", "port": "993", "user": "robin@example.com", "tls": "ssl", "folders": ["INBOX", "Archive"],
                                       "sent": "Sent", "block": ["@spam.example"], "max_age_days": 30},
                               "secret_set": True, "last": {"ok": True, "t": NOW - 300, "text": "Connected: 12 messages"}},
                              {"id": "c2", "kind": "calendar", "name": "Work", "on": True, "in_today": True, "in_brief": False, "policy": "allowed",
                               "cfg": {"how": "ics", "url": "webcal://calendar.example.com/x"}, "secret_set": False, "last": {}},
                              {"id": "n1", "kind": "notes", "name": "Notes", "on": True, "in_today": True, "in_brief": True, "policy": "never",
                               "cfg": {"path": "D:\\Notes", "include": ["*.md"], "exclude": ["Private/**"]}, "secret_set": False, "last": {}}]}
PREVIEW = {"ok": True, "block": "[Work mail — 2 messages, newest first]\n1. Sam Ortiz · Dinner on Friday? · 08:41\n2. Billing · Your invoice · 07:12",
           "chars": 96, "items": 2, "sample": "any new emails?", "note": "This would go to Claude with your question.", "leaves_pc": True}
HANDOFF = {"handoff": None}


def js(rt, obj, status=200):
    rt.fulfill(status=status, content_type="application/json", body=json.dumps(obj))


def standin(rt):
    u = urlparse(rt.request.url)
    if u.scheme == "data":
        return rt.fallback()
    if f"{u.scheme}://{u.netloc}" != BASE:
        return rt.abort()
    path = u.path
    if path in ("/", "/index.html"):
        return rt.fulfill(status=200, content_type="text/html; charset=utf-8", body=PAGE.read_bytes())
    f = UI / path.lstrip("/")
    if rt.request.method == "GET" and f.is_file() and UI in f.resolve().parents:
        return rt.fulfill(status=200, path=str(f))
    if path.startswith(("/setup/", "/update/")):
        return js(rt, {"error": "not_found"}, 404)
    try:
        body = rt.request.post_data_json or {}
    except Exception:  # noqa: BLE001
        body = {}
    body = body if isinstance(body, dict) else {}
    q = parse_qs(u.query)
    if path == "/stats":
        s = make_demo.stats()
        s["today"] = {"seq": 1, "brief_due": 0}
        s["tasks"] = {"seq": TASKS["seq"], "open": 3, "due": 2, "overdue": 1}
        s["triggers"] = {"seq": 3, "waiting": 0, "timed": len(TIMED), "running": 0}
        s["phone"] = {"paired": 1, "seq": 0, "up": True, "handoff": 0}
        return js(rt, s)
    if path == "/term/presets":                       # make_demo's answer has no ok:true, which sends fillRowPreset() into a loop
        return js(rt, {"ok": True, "presets": [], "models": [], "efforts": [], "modes": []})
    if path == "/brain/today":
        return js(rt, DOC)
    if path in ("/brain/today/check", "/brain/today/briefed"):
        return js(rt, {"ok": True})
    if path == "/brain/tasks":
        return js(rt, TASKS)
    if path == "/brain/task":
        return js(rt, {"ok": True, "text": "Done.", "change": "c00000001"})
    if path == "/brain/quiet":
        return js(rt, {"speak": False, "why": "quiet hours"})
    if path == "/brain/prefs":
        return js(rt, {"ok": True, "prefs": PREFS, "loosens": {}, "applies": {}, "choices": {}})
    if path == "/brain/record":
        tab = (q.get("tab") or ["actions"])[0]
        return js(rt, {"tab": tab, "days": int((q.get("days") or ["1"])[0]), "items": ACTS if tab == "actions" else SENT,
                       "today": {"actions": len(ACTS), "sent": 14, "left_pc": True, "since_hm": "08:12"}})
    if path == "/brain/record/undo":
        return js(rt, {"ok": True, "text": "Undid: Always allowed now: npm test"})
    if path == "/brain/workbench":
        return js(rt, {"seq": 3, "jobs": [JOB]})
    if path == "/brain/workbench/plan":
        return js(rt, {"ok": True, "plan": PLAN, "hash": "h" * 64})
    if path.startswith("/brain/workbench/"):
        return js(rt, {"ok": True, "text": "Done."})
    if path == "/brain/triggers":
        return js(rt, {"seq": 3, "waiting": [{"id": w["id"], "line": w["line"]} for w in TIMED], "timed": TIMED, "runs": [], "fired": [], "unsaid": []})
    if path.startswith("/brain/triggers/"):
        return js(rt, {"ok": True})
    if path == "/brain/context":
        return js(rt, {"text": "[LIVE SYSTEM CONTEXT]\n"})
    if path == "/connect/state":
        return js(rt, CONN_STATE)
    if path == "/connect/preview":
        return js(rt, PREVIEW)
    if path.startswith("/connect/"):
        return js(rt, {"ok": True})
    if path == "/phonelink/handoff":
        return js(rt, HANDOFF if rt.request.method == "GET" else {"ok": True, "seq": 9, "text": "Sent to your phone."})
    if path == "/phonelink/state":
        return js(rt, {"devices": [{"device_id": "d_robin", "name": "Robin's phone", "last_seen": time.time(), "push": True}],
                       "up": True, "pair": {"active": False}, "push": {"configured": True, "content": "full"}})
    if path in ("/session_send", "/session_start", "/term/send", "/term/answer", "/term/open", "/term/close", "/term/notify",
                "/phonelink/interrupt", "/phonelink/lines", "/brain/turn", "/brain/act", "/v1/chat/completions", "/speak"):
        return js(rt, {"ok": True})
    a = make_demo.answer(path, q, body)
    js(rt, a if a is not None else {})


# ------------------------------------------------------------------ results
RES = {"page": str(PAGE), "screens": {}, "errors": {}}
FAILS = []


def note(scr, key, val):
    RES["screens"].setdefault(scr, {})[key] = val


def fail(scr, what):
    FAILS.append(f"{scr}: {what}")
    print("FAIL " + scr + ": " + what, flush=True)


def ok(scr, what):
    print("ok   " + scr + ": " + what, flush=True)


def audit(page, scr, sel, narrow, reduced):
    page.evaluate("s => { const e=document.querySelector(s); if(e) e.scrollIntoView({block:'nearest'}); }", sel)
    page.wait_for_timeout(250)
    ctr = page.evaluate("s => __a11y.controls(s)", sel)
    if not ctr and not page.evaluate("s => !!document.querySelector(s) && __a11y.visible(document.querySelector(s))", sel):
        fail(scr, f"the screen did not show ({sel})")
        return
    unnamed = [c for c in ctr if not c["named"]]
    (fail if unnamed else ok)(scr, f"{len(ctr)} controls, every one named" + (f" — unnamed: {unnamed[:5]}" if unnamed else ""))
    note(scr, "controls", len(ctr))
    if unnamed:
        note(scr, "unnamed", unnamed)
    if narrow:
        small = [c for c in ctr if (c["w"] < 44 or c["h"] < 44) and c["tag"] != "textarea"]
        (fail if small else ok)(scr, "every target at least 44 x 44" + (f" — small: {small[:8]}" if small else ""))
        if small:
            note(scr, "small", small)
    # contrast of every visible text, composited over what is really behind it
    txt = page.evaluate("s => __a11y.contrast(s)", sel)
    low = [t for t in txt if t["ratio"] < 4.5 and not t["disabled"] and not t["unknown"]]
    unk = [t for t in txt if t["unknown"]]
    dis = [t for t in txt if t["ratio"] < 4.5 and t["disabled"]]
    worst = min([t["ratio"] for t in txt if not t["disabled"] and not t["unknown"]] or [99])
    (fail if low else ok)(scr, f"{len(txt)} texts, every one >= 4.5:1 (lowest {worst})" + (f" — under: {low[:8]}" if low else ""))
    note(scr, "texts", len(txt))
    note(scr, "lowest_text", worst)
    if low:
        note(scr, "low_text", low)
    if unk:
        note(scr, "contrast_unknown", unk[:10])
        print(f"note {scr}: {len(unk)} texts over a background that could not be computed: {unk[:3]}")
    if dis:
        note(scr, "disabled_under_4.5", dis[:10])
    # Tab through the screen: a visible ring on every stop, and its contrast
    n = page.evaluate("s => __a11y.baseline(s)", sel)
    stops = page.evaluate("s => __a11y.focusables(s).length", sel)
    if stops:
        page.keyboard.press("Shift")                          # keyboard modality, so script focus counts as :focus-visible
        page.evaluate("s => __a11y.focusables(s)[0].focus()", sel)
        seen, noring, lowring, hops = [], [], [], 0
        while hops < 80:
            info = page.evaluate("s => __a11y.focusInfo(s)", sel)
            if not info or not info["inside"]:
                break
            if info["what"] in seen:
                break
            seen.append(info["what"])
            if not info["ring"]:
                noring.append(info["what"])
            elif info["ringRatio"] is not None and info["ringRatio"] < 3:
                lowring.append((info["what"], info["ringRatio"]))
            page.keyboard.press("Tab")
            hops += 1
        (fail if noring else ok)(scr, f"{len(seen)} Tab stops (of {stops} focusable), each with a visible ring" + (f" — none on: {noring[:6]}" if noring else ""))
        (fail if lowring else ok)(scr, "every ring >= 3:1 against what is behind it" + (f" — low: {lowring[:6]}" if lowring else ""))
        note(scr, "tab_stops", len(seen))
        if len(seen) < stops:
            note(scr, "tab_stops_note", f"{stops - len(seen)} focusable controls not reached by Tab in sequence from the first")
        if noring:
            note(scr, "no_ring", noring)
        if lowring:
            note(scr, "low_ring", lowring)
        # any focusable control the Tab walk did not reach from the first: focused by keyboard modality, one by one
        rest = page.evaluate("s => __a11y.focusables(s).filter(e => !e.dataset.a11yVisited).length", sel)
        for i in range(rest):
            page.keyboard.press("Shift")
            page.evaluate("([s,i]) => __a11y.focusables(s).filter(e => !e.dataset.a11yVisited)[0].focus()", [sel, 0])
            info = page.evaluate("s => __a11y.focusInfo(s)", sel)
            if info and not info["ring"]:
                noring.append(info["what"] + " (not in the Tab walk)")
            elif info and info["ringRatio"] is not None and info["ringRatio"] < 3:
                lowring.append((info["what"], info["ringRatio"]))
        if rest:
            (fail if noring else ok)(scr, f"the other {rest} focusable controls also show a ring" + (f" — none on: {noring[-6:]}" if noring else ""))
            note(scr, "no_ring", noring)
        page.evaluate("() => { document.activeElement && document.activeElement.blur(); document.querySelectorAll('[data-a11y-visited]').forEach(e => delete e.dataset.a11yVisited); }")
    cl = page.evaluate("s => __a11y.clickables(s)", sel)
    (fail if cl else ok)(scr, "nothing clickable that is not a control" + (f" — clickable without a role or Tab stop: {cl[:6]}" if cl else ""))
    if cl:
        note(scr, "clickable_not_control", cl)
    if reduced:
        page.wait_for_timeout(500)
        m = page.evaluate("s => __a11y.motion(s)", sel)
        moving = m["anims"]
        (fail if moving else ok)(scr, "reduced motion: nothing animating" + (f" — running: {moving[:5]}" if moving else ""))
        if m["trans"]:
            note(scr, "reduced_transitions_left", m["trans"][:12])
            print(f"note {scr}: reduced motion leaves {len(m['trans'])} transitions/animations declared: {m['trans'][:4]}")


def new_page(br, scheme, w, h, reduced):
    ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, color_scheme=scheme,
                         reduced_motion="reduce" if reduced else "no-preference")
    ctx.add_init_script(INIT.replace("%SCHEME%", scheme))
    ctx.add_init_script(AUDIT)
    ctx.route("**/*", standin)
    ctx.route_web_socket(re.compile(".*"), lambda ws: None)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof deskView==='function' && typeof CFG!=='undefined' && CFG && typeof wbLoad==='function' && document.getElementById('deskSeg')._on", timeout=40000)
    page.wait_for_timeout(2500)
    return ctx, page, errs


def run(br, scheme, wide, reduced):
    w, h = (1400, 900) if wide else (390, 844)
    tag = f"{scheme}-{w}" + ("-reduced" if reduced else "")
    narrow = not wide
    ctx, page, errs = new_page(br, scheme, w, h, reduced)

    def scr(name):
        return f"{tag} {name}"

    # ---- Today (with Results)
    if wide:
        page.evaluate("deskView('today')")
    else:
        page.evaluate("showView('today')")
    page.wait_for_function("() => document.getElementById('td-next') && document.getElementById('td-res')", timeout=10000)
    page.wait_for_timeout(600)
    audit(page, scr("Today"), "#todayCard" if not wide else "#deskSeg, #todayCard", narrow, reduced)
    page.screenshot(path=str(HERE / "shots" / f"{tag}-today.png"), full_page=False)

    # ---- the Record: Actions, then Sent out
    page.evaluate("recordOpen('actions')")
    page.wait_for_function("() => document.querySelectorAll('#recList .recrow').length >= 3", timeout=10000)
    page.wait_for_timeout(400)
    audit(page, scr("Record (actions)"), "#recordCard" if not wide else "#deskSeg, #recordCard", narrow, reduced)
    page.screenshot(path=str(HERE / "shots" / f"{tag}-record.png"))
    page.evaluate("recTab('sent')")
    page.wait_for_function("() => (document.getElementById('recList').textContent||'').includes('4,210') || (document.getElementById('recList').textContent||'').includes('4210')", timeout=10000)
    page.evaluate("() => { const b=document.querySelector('#recList .recitems'); if(b) b.click(); }")
    page.wait_for_timeout(400)
    audit(page, scr("Record (sent out)"), "#recordCard", narrow, reduced)
    if wide:
        page.evaluate("deskView('work')")
    else:
        page.evaluate("showView('luke')")
    page.wait_for_timeout(500)

    # ---- reminder cards (Later… open), the workbench result card, a list change's quiet line with Undo
    page.wait_for_function("() => document.querySelectorAll('#cards .lcard.k-reminder').length >= 1 && document.querySelector('#cards .lcard.k-result')", timeout=12000)
    page.evaluate("() => { const m=document.getElementById('cardsMore'); if(m && m.getAttribute('aria-expanded')==='false') m.click(); }")
    page.wait_for_timeout(500)
    page.evaluate("() => { const b=[...document.querySelectorAll('#cards .lcard.k-reminder button')].find(x=>x.textContent==='Later…'); if(b) b.click(); }")
    page.evaluate("() => addQuiet('Reminder set: Today 18:00 — call the vet.', Date.now(), 'task:c00000077')")
    page.wait_for_timeout(500)
    page.evaluate("() => document.activeElement && document.activeElement.blur()")
    audit(page, scr("reminder cards"), "#cards .lcard.k-reminder", narrow, reduced)
    audit(page, scr("workbench result card"), "#cards .lcard.k-result", narrow, reduced)
    audit(page, scr("list change line (Undo)"), "#log .qline.qtask", narrow, reduced)
    page.screenshot(path=str(HERE / "shots" / f"{tag}-cards.png"))
    # the Copy back… sheet
    page.evaluate("() => { const b=[...document.querySelectorAll('#cards .lcard.k-result button')].find(x=>/Copy Back/i.test(x.textContent)); if(b) b.click(); }")
    page.wait_for_function("() => document.getElementById('wbSheet') && document.querySelectorAll('#wbSheet .wbitem').length===3", timeout=10000)
    page.wait_for_timeout(500)
    audit(page, scr("Copy back sheet"), "#wbSheet", narrow, reduced)
    page.screenshot(path=str(HERE / "shots" / f"{tag}-copyback.png"))
    page.keyboard.press("Escape")
    page.evaluate("() => { try{ wbSheetClose(); }catch(e){} }")
    page.wait_for_timeout(400)

    # ---- hand-off: "Take This With Me" on the session line, and the draft toast
    page.evaluate("() => { try{ if(innerWidth<900) showView('sessions'); termFold(false); termActivate('hy',{quiet:true}); }catch(e){} }")
    page.wait_for_timeout(2500)
    if page.evaluate("() => !!document.getElementById('termTake') && __a11y.visible(document.getElementById('termTake'))"):
        audit(page, scr("hand-off button (session line)"), "#termSum", narrow, reduced)
    else:
        fail(scr("hand-off button (session line)"), "Take This With Me did not show for a live session with a paired phone")
    page.evaluate("() => { if(innerWidth<900) showView('luke'); const b=document.getElementById('in'); if(b) b.value='something already typed'; hoDraftToast('Please merge the branch and tell me when the tests pass.'); }")
    page.wait_for_timeout(500)
    audit(page, scr("hand-off draft toast"), "#toast", narrow, reduced)
    page.evaluate("() => { const t=document.getElementById('toast'); if(t) t.className='toast'; const b=document.getElementById('in'); if(b) b.value=''; }")

    # ---- Settings › Reminders (Scheduled)
    page.evaluate("openDrawer(true)")
    page.wait_for_timeout(600)
    page.evaluate("() => { const b=document.querySelector('#setNav button[data-sec=secReminders]'); if(b) b.click(); }")
    page.evaluate("() => { try{ schedLoad(); }catch(e){} }")
    page.wait_for_function("() => document.querySelectorAll('#schedList .schedrow').length === 2", timeout=10000)
    page.wait_for_timeout(400)
    audit(page, scr("Settings › Reminders (Scheduled)"), "#secReminders", narrow, reduced)
    page.screenshot(path=str(HERE / "shots" / f"{tag}-reminders.png"))

    # ---- Settings › Connections: the switches, Test Read with a result, the scope form
    page.evaluate("() => { const b=document.querySelector('#setNav button[data-sec=secConnections]'); if(b) b.click(); connLoad(); }")
    page.wait_for_function("() => document.querySelector('#secConnections .cnconn[data-id=k1] .cnrb')", timeout=10000)
    page.evaluate("() => document.querySelector('#secConnections .cnconn[data-id=k1] .cnrb').click()")
    page.wait_for_timeout(500)
    page.evaluate("() => { const i=document.getElementById('cnReadQ-k1'); if(i){ i.value='any new emails?'; } const g=document.querySelector('#cnRead-k1 .cnreadgo'); if(g) g.click(); }")
    page.wait_for_function("() => { const p=document.querySelector('#cnRead-k1 .cnblock'); return p && !p.hidden; }", timeout=10000)
    page.wait_for_timeout(500)
    audit(page, scr("Settings › Connections (switches, Test Read)"), "#secConnections", narrow, reduced)
    page.screenshot(path=str(HERE / "shots" / f"{tag}-connections.png"))
    page.evaluate("() => { const c=CONN.st && CONN.st.connections.find(c=>c.id==='k1'); if(c) connEdit(c); }")
    if not page.evaluate("() => !!document.querySelector('#cnForm #cn-folders')"):
        page.evaluate("() => { const b=[...document.querySelectorAll('#secConnections .cnconn[data-id=k1] button')].find(x=>x.textContent==='Edit'); if(b) b.click(); }")
    page.wait_for_function("() => document.querySelector('#cnForm #cn-folders')", timeout=10000)
    page.wait_for_timeout(500)
    audit(page, scr("Settings › Connections (scope form)"), "#cnPanel", narrow, reduced)
    page.screenshot(path=str(HERE / "shots" / f"{tag}-scope.png"))
    page.evaluate("() => { try{ openDrawer(false); }catch(e){} }")
    RES["errors"][tag] = errs[:6]
    if errs:
        fail(tag, f"page errors: {errs[:3]}")
    ctx.close()


def main():
    (HERE / "shots").mkdir(exist_ok=True)
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge", headless=True)
        for scheme in ("light", "dark"):
            for wide in (True, False):
                try:
                    run(br, scheme, wide, False)
                except Exception as e:  # noqa: BLE001
                    fail(f"{scheme}-{'1400' if wide else '390'}", f"run stopped: {str(e)[:300]}")
        for wide in (True, False):
            try:
                run(br, "dark", wide, True)
            except Exception as e:  # noqa: BLE001
                fail(f"dark-{'1400' if wide else '390'}-reduced", f"run stopped: {str(e)[:300]}")
        br.close()
    RES["fails"] = FAILS
    (HERE / "pc_a11y13.json").write_text(json.dumps(RES, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\n{len(FAILS)} failures")
    for f in FAILS:
        print("  - " + f[:400])
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
