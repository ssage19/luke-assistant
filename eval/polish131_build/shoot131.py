"""Screenshots of the 1.3 / 1.3.1 screens on the PC page (this checkout's interface\\ui\\index.html, or LUKE_PAGE_FILE)
with every request answered by stand-ins: Today (full, empty, failed), the reminder / result / care cards, the Record,
the Copy Back sheet, Settings › Reminders (scheduled), Settings › Connections' Add panel (email from the address),
Settings › Phones (the Tailscale steps), Settings › Advanced (Check This PC) and the hand-off draft toast. Made-up names
only; nothing reaches a running Luke (the page is opened on a port nobody listens on and every request is routed).

    python eval\\polish131_build\\shoot131.py <label> [--only=dark-1440] [--scene=today]   (the system Python)

Writes eval\\polish131_build\\shots\\<label>\\<scheme>-<width>-<scene>.png and prints page errors.
"""
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "eval" / "demo"))
UI = ROOT / "interface" / "ui"
PAGE = Path(os.environ.get("LUKE_PAGE_FILE") or UI / "index.html")
BASE = "http://127.0.0.1:18831"                          # nothing listens here: every request is answered by a route
import make_demo  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

SIZES = {"1440": (1440, 900), "390": (390, 844)}
NOW = time.time()


def hm(t):
    return time.strftime("%H:%M", time.localtime(t))


INIT = """
try{ delete window.BroadcastChannel; }catch(e){}
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: false, brain: true, appearance: '%SCHEME%' });
localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('luke.takeCharge', '1');
localStorage.setItem('luke.lastBrief', String(Date.now()));
window.open = () => null;
try { navigator.mediaDevices.getUserMedia = () => Promise.reject(new Error('no microphone here')); } catch (e) {}
"""

JOB = {"id": "w1a2b3c", "name": "Budget", "slug": "Budget", "folder": "C:\\Users\\Robin\\LUKE Workbench\\2026-12-21 Budget",
       "created": NOW - 600, "state": "done", "instruction": "Make a monthly budget", "term": "0123456789ab",
       "result": {"t": NOW - 60, "new": ["out/budget.xlsx"], "changed": ["in/statement-nov.csv"]}, "origin": "pc",
       "copied_t": None, "sources": [], "line": "1 new file, 1 changed; waiting for you to copy back", "summary": "1 new file, 1 changed"}
DL = "C:\\Users\\Robin\\Downloads"
PLAN = [{"from": "out/budget.xlsx", "to": DL + "\\budget.xlsx", "action": "new", "why": "", "size": 20480},
        {"from": "in/statement-nov.csv", "to": DL + "\\statement-nov.csv", "action": "overwrite", "why": "", "size": 312},
        {"from": "out/notes.txt", "to": DL + "\\notes.txt", "action": "skip", "why": "the original changed since it was copied", "size": 12}]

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
           "errors": []},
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
       "results": [{"kind": "workbench", "id": JOB["id"], "name": "Budget", "t": NOW - 60, "state": "done",
                    "line": "1 new file, 1 changed", "actions": ["copy_back", "open"]},
                   {"kind": "schedule", "id": "r00000001", "name": "Heron Yard", "t": NOW - 600, "state": "finished",
                    "state_word": "Finished", "line": "Heron Yard's 02:00 run finished: 3 commits; tests passed.",
                    "term": "h1", "alive": True, "actions": ["open"]},
                   {"kind": "schedule", "id": "r00000002", "name": "Wren Mill", "t": NOW - 900, "state": "missed",
                    "state_word": "Missed", "line": "I was off at 02:00, so Wren Mill's run didn't happen.", "term": "", "alive": False,
                    "actions": []}],
       "sources": [{"kind": "calendar", "name": "Work", "in_brief": True, "policy": "allowed", "ok": True}],
       "care": {"lines": ["Kestrel Forge has 12 unpushed commits, the oldest 5 days old.", "Your disk C: is 92% full, 38 GB free."]},
       "since": {"key": "1766293500.0", "left_t": NOW - 33000, "back_t": NOW, "left_hm": "23:05", "when": "last night",
                 "label": "Since you left last night", "acked": False,
                 "items": [{"id": "s:p:kf000001", "kind": "stalled", "name": "Kestrel Forge", "project_id": "kf000001",
                            "line": "Stopped partway at 01:10, stopped by the usage limit", "asked": "Run the nightly import",
                            "text": "", "t": NOW - 26000, "hm": "01:10", "must": True},
                           {"id": "s:p:hy000001", "kind": "finished", "name": "Heron Yard", "project_id": "hy000001",
                            "line": "Finished at 23:40 after 2 turns", "asked": "", "text": "", "t": NOW - 31000, "hm": "23:40", "must": False}]},
       "privacy": "For the spoken brief, subjects, senders and event titles go to Claude; message bodies never."}
EMPTY = {"v": 1, "t": NOW, "date": time.strftime("%Y-%m-%d"), "day_label": "Monday 21 December", "fresh_t": NOW, "next": None,
         "calendar": {"items": [], "errors": []}, "mail": {"items": [], "counts": {}, "errors": []},
         "tasks": {"overdue": [], "today": [], "later": 0, "done_today": 0}, "projects": {"needs_you": [], "overnight": [], "running": []},
         "results": [], "sources": [], "privacy": "Stays on this PC."}

ACTS = [{"id": "a0000000001", "t": NOW - 60, "t_hm": hm(NOW - 60), "t_label": "Today " + hm(NOW - 60), "kind": "act", "action": "rule",
         "line": "Always allowed now: npm test", "who": "pc", "said": "always allow npm test in heron yard", "folder": "x",
         "name": "Heron Yard", "result": "ok", "undo": {"kind": "rule", "ref": "x"}, "undone": False, "can_undo": True},
        {"id": "a0000000002", "t": NOW - 120, "t_hm": hm(NOW - 120), "t_label": "Today " + hm(NOW - 120), "kind": "act", "action": "away",
         "line": "Away mode on", "who": "phone", "said": "", "folder": "", "name": "", "result": "ok",
         "undo": {"kind": "away", "ref": "off"}, "undone": False, "can_undo": True},
        {"id": "a0000000003", "t": NOW - 300, "t_hm": hm(NOW - 300), "t_label": "Today " + hm(NOW - 300), "kind": "act", "action": "guard",
         "line": "Away mode held “git push” in Kestrel Forge for your yes", "who": "system", "said": "", "folder": "",
         "name": "Kestrel Forge", "result": "asked", "undo": None, "undone": False, "can_undo": False},
        {"id": "a0000000004", "t": NOW - 400, "t_hm": hm(NOW - 400), "t_label": "Today " + hm(NOW - 400), "kind": "act", "action": "tell",
         "line": "I passed in: “rebase on main”", "who": "pc", "said": "tell wren mill to rebase on main", "folder": "",
         "name": "Wren Mill", "result": "ok", "undo": None, "undone": True, "can_undo": False}]
SENT = [{"id": "x0000000001", "t": NOW - 30, "t_hm": hm(NOW - 30), "t_label": "Today " + hm(NOW - 30), "purpose": "reply",
         "provider": "claude_code", "model": "sonnet", "origin": "pc", "sources": ["Work mail", "memory"],
         "items": ["m:k1:0.12", "m:k1:0.13"], "chars": 4210, "profile": True, "withheld": ["Home mail"]}]

TASK = {"id": "t00000003", "text": "lock the shed", "kind": "reminder", "due": NOW, "due_hm": "17:00", "due_label": "Today 17:00", "every": None,
        "state": "open", "overdue": False, "snoozed_until": None, "created": NOW - 600, "done_t": None, "origin": "pc", "fired_t": NOW - 30}
TIMED = [{"id": "a1b2c3d4e5", "line": "Every day at 02:00 I'll start a new session in Heron Yard: “run the tests”, with away mode's checks on.",
          "then": "session", "name": "Heron Yard", "next": NOW + 50000, "next_label": "Tomorrow 02:00", "every": True},
         {"id": "f6e5d4c3b2", "line": "At 21:00 tonight I'll pass “pull the changes” to Kestrel Forge.", "then": "tell",
          "name": "Kestrel Forge", "next": NOW + 3000, "next_label": "Today 21:00", "every": False}]
CHECK = {"ok": True, "items": [{"id": "phone", "done": False}, {"id": "calendar", "done": True},
                               {"id": "email", "done": False}, {"id": "push", "done": False}], "done": 1, "total": 4, "all_done": False}
FIXES = [{"id": "hooks", "what": "Sessions can't tell Luke what they're doing", "detail": "The session hooks aren't in Claude Code's settings.",
          "action": "Install Them", "how": "Sessions already open start reporting once they're opened again."},
         {"id": "github", "what": "GitHub sign-in has expired", "detail": "New projects can't get a private GitHub repository.",
          "action": "", "how": "Open a terminal and run: gh auth login. It opens your browser to sign in."}]
DISCOVER = {"ok": True, "domain": "gmail.com", "host": "imap.gmail.com", "port": 993, "tls": "ssl", "user": "robin@gmail.com",
            "source": "known", "provider": "gmail", "name": "Gmail", "password_ok": True,
            "app_password_url": "https://myaccount.google.com/apppasswords",
            "help": ["Gmail needs an app password: turn on 2-Step Verification, then make one on the page that opens.",
                     "Paste it as the password below. Your usual Google password won't work here."], "note": ""}
TS = {"os": "Windows", "installed": True, "version": "1.80.0", "backend": "Running", "signed_in": True, "account": "robin@example.com",
      "dns_name": "heron-pc.tail0000.ts.net", "magicdns": True, "https": False, "serving": False, "address": "", "port_taken": False,
      "problem": "", "problem_text": "", "needs_operator": False, "operator_cmd": "", "auth_url": "", "step": "https", "jobs": {},
      "store": {"ios": "https://apps.apple.com/app/tailscale/id1470499037",
                "android": "https://play.google.com/store/apps/details?id=com.tailscale.ipn"},
      "install": {"how": "winget", "download": "https://tailscale.com/download/windows", "commands": []}}
CONN = {"ok": True, "leaves_pc": True, "builtins": [], "mode": "auto", "local_tools": False, "provider": "claude_code", "uses": "tools",
        "kinds": ["mail", "calendar", "notes", "mcp"],
        "connections": [{"id": "c2", "kind": "calendar", "name": "Work", "on": True, "in_today": True, "in_brief": True,
                         "policy": "allowed", "cfg": {}, "secret_set": False, "last": {"ok": True, "t": NOW - 300}}]}
MODE = {"today": "full"}


def js(rt, obj, status=200):
    rt.fulfill(status=status, content_type="application/json", body=json.dumps(obj))


def standin(rt):
    u = urlparse(rt.request.url)
    if u.scheme == "data":
        return rt.fallback()
    if f"{u.scheme}://{u.netloc}" != BASE:
        return rt.abort()
    path, q = u.path, parse_qs(u.query)
    if path in ("/", "/index.html"):
        return rt.fulfill(status=200, content_type="text/html; charset=utf-8", body=PAGE.read_bytes())
    f = UI / path.lstrip("/")
    if rt.request.method == "GET" and f.is_file() and UI in f.resolve().parents:
        return rt.fulfill(status=200, path=str(f))
    try:
        body = rt.request.post_data_json or {}
    except Exception:  # noqa: BLE001
        body = {}
    if not isinstance(body, dict):
        body = {}
    if path.startswith("/update/"):
        return js(rt, {"error": "not_found"}, 404)
    if path == "/stats":
        s = make_demo.stats()
        s["today"] = {"seq": 1, "brief_due": 0}
        s["tasks"] = {"seq": 1, "open": 1, "due": 1, "overdue": 0}
        s["phone"] = {"paired": 1, "seq": 0, "up": True, "handoff": 0}
        for k in os.environ.get("SHOOT_DROP", "").split(","):
            s.pop(k, None)
        return js(rt, s)
    if path == "/term/state" and os.environ.get("SHOOT_NOTERM"):
        return js(rt, {"ok": True, "seq": 0, "up": True, "sessions": []})
    if path == "/config":
        return js(rt, dict(make_demo.config(), profile={"file": "", "text": "", "address": "Robin"}))
    if path == "/brain/today":
        if MODE["today"] == "error":
            return js(rt, {"error": "boom"}, 500)
        if MODE["today"] == "slow":
            time.sleep(4)
        return js(rt, json.loads(json.dumps(DOC if MODE["today"] == "full" else EMPTY)))
    if path == "/brain/tasks":
        return js(rt, {"seq": 1, "tasks": [TASK], "fired": [], "unsaid": [], "last_ref": ""})
    if path == "/brain/quiet":
        return js(rt, {"speak": False, "why": "quiet hours"})
    if path == "/brain/workbench":
        return js(rt, {"seq": 3, "jobs": [JOB]})
    if path == "/brain/workbench/plan":
        return js(rt, {"ok": True, "plan": PLAN, "hash": "h" * 64})
    if path == "/brain/record":
        tab = (q.get("tab") or ["actions"])[0]
        return js(rt, {"tab": tab, "days": 1, "items": ACTS if tab == "actions" else SENT,
                       "today": {"actions": 4, "sent": 14, "left_pc": True, "since_hm": "08:12"}})
    if path == "/brain/triggers":
        return js(rt, {"seq": 3, "waiting": [], "timed": TIMED, "runs": [], "fired": [], "unsaid": []})
    if path == "/brain/prefs":
        return js(rt, {"ok": True, "prefs": {"brief_morning": "07:30", "brief_evening": "", "quiet_on": True, "quiet_from": "22:00",
                                             "quiet_to": "07:00", "speak_reminders": True, "wake_for_schedule": False, "provider": "claude_code"},
                       "loosens": {}, "applies": {}, "choices": {}})
    if path == "/brain/care/claim":
        return js(rt, {"card": {"day": "2026-12-21", "title": "2 things to look after",
                                "lines": ["Kestrel Forge has 12 unpushed commits, the oldest 5 days old.", "Your disk C: is 92% full, 38 GB free."]}})
    if path == "/connect/checklist":
        return js(rt, CHECK)
    if path == "/connect/state":
        return js(rt, CONN)
    if path == "/connect/discover":
        return js(rt, DISCOVER)
    if path.startswith("/connect/"):
        return js(rt, {"ok": True})
    if path == "/setup/fixes":
        return js(rt, {"ok": True, "fixes": FIXES})
    if path == "/setup/tailscale/state":
        return js(rt, TS)
    if path.startswith("/setup/"):
        return js(rt, {"error": "not_found"}, 404)
    if path in ("/phonelink/lines", "/phonelink/page", "/brain/turn", "/term/notify", "/brain/today/briefed"):
        return js(rt, {"ok": True})
    if path == "/phonelink/state":
        return js(rt, {"devices": [{"id": "d_robin", "name": "Robin's phone", "paired_t": NOW - 86400, "last_t": NOW - 600, "push": True}],
                       "code": "", "settings": {}})
    a = make_demo.answer(path, q, body)
    js(rt, a if a is not None else {})


def ws_route(ws):
    """The terminals' socket stays open and answers with make_demo's screen (closing it at once hangs the page in
    Playwright's mocked sockets)."""
    def on_msg(m):
        try:
            d = json.loads(m)
        except Exception:  # noqa: BLE001
            return
        if "k" in d and d.get("id") in make_demo.TERM:
            ws.send(json.dumps({"t": "snap", "d": make_demo.snap(d["id"])}))
    ws.on_message(on_msg)


def main():
    label = next((a for a in sys.argv[1:] if not a.startswith("--")), "after")
    only = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--only=")), "")
    scene_only = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--scene=")), "")
    out = HERE / "shots" / label
    out.mkdir(parents=True, exist_ok=True)
    errors_all = {}
    import threading
    tm = threading.Timer(900, lambda: (print("TIMEOUT", flush=True), os._exit(3)))
    tm.daemon = True
    tm.start()
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge", headless=True)
        for scheme in ("light", "dark"):
            for wk, (w, h) in SIZES.items():
                key = f"{scheme}-{wk}"
                if only and only != key:
                    continue
                narrow = w < 900
                MODE["today"] = "full"
                ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, color_scheme=scheme,
                                    service_workers="block")
                ctx.add_init_script(INIT.replace("%SCHEME%", scheme))
                ctx.route("**/*", standin)
                ctx.route_web_socket(re.compile(".*"), ws_route)
                page = ctx.new_page()
                errs = []
                page.on("pageerror", lambda e, errs=errs: errs.append(str(e)))
                page.on("console", lambda m, errs=errs: m.type == "error" and errs.append("console: " + m.text))
                print("open", key, flush=True)
                page.goto(BASE + "/", wait_until="domcontentloaded")
                page.wait_for_function("() => typeof deskView==='function' && typeof CFG!=='undefined' && CFG", timeout=40000)
                print("  loaded", flush=True)
                page.wait_for_timeout(2500)

                def shot(name, full=False):
                    if scene_only and scene_only not in name:
                        return
                    page.wait_for_timeout(500)
                    page.screenshot(path=str(out / f"{key}-{name}.png"), full_page=full)
                    print("  shot", key, name, flush=True)

                def today_view():
                    page.evaluate("v => { if(v) showView('today'); else deskView('today'); }", narrow)

                def scroll_today(y):
                    page.evaluate("y => { const c=document.getElementById('todayCard'); const s=c&&(c.querySelector('#todayBody')||c);"
                                  " [c, s, c&&c.parentElement].forEach(e=>{ if(e) e.scrollTop=y; }); }", y)

                # Today, full
                today_view()
                page.wait_for_function("() => document.getElementById('td-next')", timeout=8000)
                page.wait_for_timeout(1200)
                shot("01-today")
                scroll_today(700)
                shot("01b-today-lower")
                scroll_today(1400)
                shot("01c-today-bottom")
                scroll_today(0)
                # Today, empty and failed
                MODE["today"] = "empty"
                page.evaluate("() => { try{ localStorage.setItem('luke.setupHidden','1'); }catch(e){} todayLoad(false, true); }")
                page.wait_for_timeout(1200)
                shot("02-today-empty")
                MODE["today"] = "error"
                page.evaluate("() => { TODAY.doc=null; todayLoad(false, true); }")
                page.wait_for_timeout(1500)
                shot("03-today-error")
                MODE["today"] = "slow"
                page.evaluate("() => { TODAY.doc=null; const b=document.getElementById('todayBody'); if(b) b.textContent=''; todayLoad(false, true); }")
                page.wait_for_timeout(600)
                shot("03b-today-loading")
                page.wait_for_timeout(4000)
                MODE["today"] = "full"
                page.evaluate("() => { try{ localStorage.removeItem('luke.setupHidden'); }catch(e){} }")

                # Record
                if narrow:
                    page.evaluate("() => showView('today')")
                page.evaluate("() => deskView('record')")
                page.wait_for_timeout(1500)
                shot("04-record")
                if not narrow:
                    page.evaluate("() => deskView('work')")
                else:
                    page.evaluate("() => showView('luke')")

                # Cards: reminder, result, care
                page.evaluate("async () => { try{ await tasksLook(true); }catch(e){} try{ await wbLoad(); }catch(e){} try{ await careClaim(); }catch(e){} cardsRender(); }")
                page.wait_for_timeout(1200)
                shot("05-cards")

                # Copy back sheet
                page.evaluate("() => wbSheet(wbJob('w1a2b3c'))")
                page.wait_for_timeout(800)
                shot("06-copyback")
                page.evaluate("() => wbSheetClose()")

                # hand-off draft toast
                page.evaluate("() => hoDraftToast('Also check the migrations on the staging copy before you merge')")
                shot("07-handoff-toast")
                page.evaluate("() => { const t=document.getElementById('toast'); if(t) t.className='toast'; }")

                # Settings › Reminders (scheduled)
                page.evaluate("() => openDrawer(true)")
                page.wait_for_timeout(500)
                page.evaluate("() => document.querySelector('#setNav button[data-sec=secReminders]').click()")
                page.wait_for_timeout(1000)
                shot("08-reminders")
                # Connections: the Add panel, email from the address
                page.evaluate("() => connAddKind('mail')")
                page.wait_for_timeout(800)
                try:
                    page.fill("#cn-addr", "robin@gmail.com")
                    page.press("#cn-addr", "Tab")
                    page.wait_for_timeout(900)
                except Exception as e:  # noqa: BLE001
                    errs.append("addr: " + str(e)[:120])
                shot("09-connections-add")
                # Phones: the Tailscale steps
                page.evaluate("() => document.querySelector('#setNav button[data-sec=secPhones]').click()")
                page.wait_for_timeout(500)
                page.evaluate("() => { tsSettingsOpen(true); }")
                page.wait_for_timeout(1500)
                page.evaluate("() => { const r=document.getElementById('tsSet'); if(r) r.scrollIntoView({block:'start'}); }")
                shot("10-phone-connect")
                # Advanced: Check This PC
                page.evaluate("() => document.querySelector('#setNav button[data-sec=secAdvanced]').click()")
                page.wait_for_timeout(500)
                page.evaluate("() => pcFixLoad()")
                page.wait_for_timeout(1000)
                page.evaluate("() => { const r=document.getElementById('pcFixes'); if(r) r.scrollIntoView({block:'center'}); }")
                shot("11-pc-fixes")
                page.evaluate("() => openDrawer(false)")
                errors_all[key] = errs
                ctx.close()
        b.close()
    print("written to", out)
    for k, v in errors_all.items():
        print(k, "errors:", v[:6] or "none")


if __name__ == "__main__":
    main()
