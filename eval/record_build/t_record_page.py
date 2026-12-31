"""The Record on the PC page (1.3, item 4), in a real browser. The page is this checkout's built index.html
(LUKE_PAGE_FILE, else interface/ui/index.html), opened on a port nobody listens on: every request is answered here
(the page's own files from interface/ui; /brain/record, /brain/record/undo and /connect/* by scripted stand-ins; the
rest from eval/demo/make_demo.py's stand-in answers). Nothing reaches a running Luke.

    python t_record_page.py        (the system Python, which has Playwright)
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
BASE = "http://127.0.0.1:18802"                          # nothing listens here: every request is answered by a route
import make_demo  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

ok, fails, errors = 0, [], []
INIT = """
try{ delete window.BroadcastChannel; }catch(e){}
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: false, brain: true });
localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('luke.takeCharge', '1');
localStorage.setItem('luke.lastBrief', String(Date.now()));
"""


def check(c, what):
    global ok
    if c:
        ok += 1
        print("ok   " + what, flush=True)
    else:
        fails.append(what)
        print("FAIL " + what, flush=True)


PG = {"page": None}


def until(fn, t=6.0):
    end = time.time() + t
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:  # noqa: BLE001
            pass
        if PG["page"]:
            PG["page"].wait_for_timeout(100)
        else:
            time.sleep(0.1)
    return False


NOW = time.time()


def hm(t):
    return time.strftime("%H:%M", time.localtime(t))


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
         "name": "Wren Mill", "result": "ok", "undo": None, "undone": True, "can_undo": False}]
SENT = [{"id": "x0000000001", "t": NOW - 30, "t_hm": hm(NOW - 30), "t_label": "Today " + hm(NOW - 30), "purpose": "reply",
         "provider": "claude_code", "model": "sonnet", "origin": "pc", "sources": ["Work mail", "memory"],
         "items": ["m:k1:0.12", "m:k1:0.13"], "chars": 4210, "profile": True, "withheld": ["Home mail"]},
        {"id": "x0000000002", "t": NOW - 90, "t_hm": hm(NOW - 90), "t_label": "Today " + hm(NOW - 90), "purpose": "brief",
         "provider": "claude_code", "model": "", "origin": "pc", "sources": [], "items": [], "chars": 900, "profile": False, "withheld": []}]
ST = {"gets": [], "undo": [], "flags": [], "sent_today": 14, "since": "08:12", "undo_ok": True}


def record_route(rt):
    q = parse_qs(urlparse(rt.request.url).query)
    ST["gets"].append({k: v[0] for k, v in q.items()})
    tab = (q.get("tab") or ["actions"])[0]
    items = [dict(a) for a in (ACTS if tab == "actions" else SENT)]
    if ST.get("many"):                                    # a full day, with lines as long as real ones
        items = [dict(items[n % len(items)], id="m%010d" % n, can_undo=n % 3 == 0) for n in range(30)]
        if tab == "actions":
            for a in items:
                a.update(line="I passed in: “Use the Write tool to create a file named two.txt containing the word two. Do nothing else…”",
                         said="tell kestrel forge to write the word two in a new file, whatever it is asking for")
    for a in items:
        if a["id"] in [u for u, okk in ST.get("done", [])]:
            a.update(undone=True, can_undo=False)
    today = {"actions": len(ACTS), "sent": ST["sent_today"], "left_pc": bool(ST["sent_today"]), "since_hm": ST["since"] if ST["sent_today"] else ""}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps({"tab": tab, "days": int((q.get("days") or ["1"])[0]),
                                                                              "items": items, "today": today}))


def undo_route(rt):
    d = rt.request.post_data_json or {}
    ST["undo"].append(d.get("id"))
    time.sleep(0.3)
    if ST["undo_ok"]:
        ST.setdefault("done", []).append((d.get("id"), True))
        rt.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "text": "Undid: Always allowed now: npm test"}))
    else:
        rt.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": False, "text": "That's too long ago to undo."}))


CONN_STATE = {"ok": True, "leaves_pc": True, "builtins": [], "mode": "auto", "local_tools": False, "provider": "claude_code", "uses": "tools",
              "kinds": ["mail", "calendar", "notes", "mcp"],
              "connections": [{"id": "k1", "kind": "mail", "name": "Work mail", "on": True, "in_today": True, "in_brief": True,
                               "policy": "allowed", "cfg": {}, "secret_set": True, "last": {}},
                              {"id": "n1", "kind": "notes", "name": "Notes", "on": True, "in_today": True, "in_brief": True,
                               "policy": "never", "cfg": {}, "secret_set": False, "last": {}}]}


def connect_route(rt):
    path = urlparse(rt.request.url).path
    if path == "/connect/flags":
        ST["flags"].append(rt.request.post_data_json or {})
        return rt.fulfill(status=200, content_type="application/json", body='{"ok":true}')
    if path == "/connect/state":
        return rt.fulfill(status=200, content_type="application/json", body=json.dumps(CONN_STATE))
    rt.fulfill(status=200, content_type="application/json", body='{"ok":true}')


def stats_route(rt):
    s = make_demo.stats()
    s["today"] = {"seq": 1, "brief_due": 0}
    s["tasks"] = {"seq": 1, "open": 0, "due": 0, "overdue": 0}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(s))


TODAY = {"v": 1, "t": NOW, "date": time.strftime("%Y-%m-%d"), "day_label": "Monday 21 December", "fresh_t": NOW, "next": None,
         "calendar": {"items": [], "errors": []}, "mail": {"items": [], "counts": {}, "errors": []},
         "tasks": {"overdue": [], "today": [], "later": 0, "done_today": 0}, "projects": {"needs_you": [], "overnight": [], "running": []},
         "results": [], "sources": [], "privacy": "Stays on this PC."}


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
        return rt.fulfill(status=404, content_type="application/json", body='{"error":"not_found"}')
    own = {"/board": {"projects": [], "hours": 24}, "/term/state": {"ok": True, "seq": 0, "up": True, "sessions": []},
           "/phonelink/state": {"devices": [], "code": "", "settings": {}}, "/channels": {"channels": []},
           "/config": dict(make_demo.config(), profile={"file": "", "text": "", "address": "Robin"})}
    if path in own:
        a = own[path]
    else:
        try:
            body = rt.request.post_data_json or {}
        except Exception:  # noqa: BLE001
            body = {}
        a = make_demo.answer(path, parse_qs(u.query), body if isinstance(body, dict) else {})
        if a is None:
            a = {}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(a))


def setup(ctx):
    ctx.add_init_script(INIT)
    ctx.route("**/*", standin)
    ctx.route_web_socket(re.compile(".*"), lambda ws: ws.close())
    ctx.route("**/stats*", stats_route)
    ctx.route("**/brain/record?*", record_route)
    ctx.route("**/brain/record/undo", undo_route)
    ctx.route("**/brain/today*", lambda r: r.fulfill(content_type="application/json", body=json.dumps(TODAY)))
    ctx.route("**/brain/tasks*", lambda r: r.fulfill(content_type="application/json", body=json.dumps({"seq": 1, "tasks": [], "fired": [], "unsaid": []})))
    ctx.route("**/connect/*", connect_route)
    for p in ("**/session_send", "**/session_start", "**/term/send", "**/term/answer", "**/term/open", "**/term/close",
              "**/term/notify", "**/phonelink/interrupt", "**/phonelink/lines", "**/brain/turn", "**/v1/chat/completions"):
        ctx.route(p, lambda r: r.fulfill(content_type="application/json", body='{"ok":true}'))


def rows(page):
    return page.evaluate("[...document.querySelectorAll('#recList .recrow')].map(r=>r.textContent)")


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)

    # ================================================================ wide
    ctx = br.new_context(viewport={"width": 1400, "height": 900})
    setup(ctx)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    PG["page"] = page
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof recordOpen === 'function' && CFG && document.getElementById('deskSeg')._on && document.getElementById('recTabs')._on",
                           timeout=40000)
    tabs = page.evaluate("[...document.querySelectorAll('#deskSeg [role=tab]')].map(b=>[b.textContent,b.getAttribute('aria-selected'),b.getBoundingClientRect().height])")
    check([t[0] for t in tabs] == ["Today", "Work in progress", "Record"], f"the side panel's segments end with Record ({tabs})")
    check(all(t[2] >= 44 for t in tabs), "segments are 44 px high")
    check(page.is_hidden("#recordCard") and not ST["gets"], "the Record is hidden, and not read, until chosen")
    page.click("#deskTabRecord")
    check(until(lambda: page.is_visible("#recordCard") and len(page.query_selector_all("#recList .recrow")) == 4, 6), "Record shows the actions")
    check(page.is_hidden("#workCard") and page.is_hidden("#todayCard"), "the other cards hide")
    check(ST["gets"][0] == {"tab": "actions", "days": "1", "limit": "300"}, f"GET /brain/record?tab=actions&days=1 ({ST['gets'][:1]})")
    check(page.text_content("#recSum") == "14 requests left this PC today, the first at 08:12.", f"header sentence ({page.text_content('#recSum')})")
    check(page.evaluate("localStorage.getItem('luke.deskView')") == "record", "the choice is remembered")
    r = rows(page)
    # (changed on purpose 1.3.1 polish: "Your words:" in sentence case, as the web app writes it)
    check(hm(NOW - 60) in r[0] and "Always allowed now: npm test" in r[0] and "Your words: “always allow npm test in heron yard”" in r[0],
          f"time · line · your words ({r[0]})")
    check("From the phone" in r[1] and "Waited for your yes" in r[2] and "Undone" in r[3], "who, result and undone are said")
    sc = page.evaluate("getComputedStyle(document.querySelector('#recList .recsaid')).color")
    l2 = page.evaluate("(()=>{const e=document.createElement('span'); e.style.color='var(--label-2)'; document.body.append(e); const c=getComputedStyle(e).color; e.remove(); return c;})()")
    check(sc == l2, "your words in --label-2")
    btns = page.evaluate("[...document.querySelectorAll('#recList .recundo')].map(b=>[b.closest('.recrow').dataset.id, b.getBoundingClientRect().height])")
    check([b[0] for b in btns] == ["a0000000001", "a0000000002"] and all(b[1] >= 44 for b in btns), f"Undo only where it can be undone, 44 px ({btns})")
    check(page.evaluate("document.getElementById('recTabs').getAttribute('role')") == "tablist", "two tabs in a tablist")

    # Undo: optimistic, then kept
    page.click("#recList .recrow[data-id=a0000000001] .recundo")
    check(until(lambda: "Undone" in page.text_content("#recList .recrow[data-id=a0000000001]"), 0.25) and
          page.evaluate("document.querySelector('#recList .recrow[data-id=a0000000001]').classList.contains('undone')"),
          "Undo turns into “Undone” at once")
    check(until(lambda: ST["undo"] == ["a0000000001"], 4), "Undo posts the entry's id")
    page.wait_for_timeout(1200)
    check("Undone" in page.text_content("#recList .recrow[data-id=a0000000001]"), "and stays undone")
    # Undo refused: put back, with a toast
    ST["undo_ok"] = False
    page.click("#recList .recrow[data-id=a0000000002] .recundo")
    check(until(lambda: "That's too long ago to undo." in page.text_content("#toast"), 4), "a refusal shows a toast")
    check(until(lambda: page.query_selector("#recList .recrow[data-id=a0000000002] .recundo") is not None and
                not page.evaluate("document.querySelector('#recList .recrow[data-id=a0000000002]').classList.contains('undone')"), 3),
          "and the row goes back to Undo")

    # Sent out
    page.click("#recTabSent")
    check(until(lambda: len(page.query_selector_all("#recList .recrow.sent")) == 2, 5), "Sent out lists the requests")
    check(ST["gets"][-1]["tab"] == "sent", "GET with tab=sent")
    r = rows(page)
    check("Reply" in r[0] and "claude_code · sonnet" in r[0] and "4,210 characters" in r[0] and "From Work mail, memory" in r[0],
          f"purpose, provider/model, sources, characters ({r[0]})")
    check("Profile shared" in r[0] and "Profile shared" not in r[1] and "Briefing" in r[1], "the profile chip, the briefing word")
    check("Not read: Home mail" in r[0], "a withheld connection is named")
    page.click("#recList .recrow.sent .recitems")
    check(until(lambda: page.is_visible("#recIds-x0000000001") and "m:k1:0.12" in page.text_content("#recIds-x0000000001"), 3),
          "“2 items” opens the list of ids")
    check(page.get_attribute("#recList .recitems", "aria-expanded") == "true", "aria-expanded follows")

    # the days
    page.click("#recDays [data-days='7']")
    check(until(lambda: ST["gets"][-1].get("days") == "7", 4), "7 days asks for days=7")
    check(page.get_attribute("#recDays [data-days='7']", "aria-checked") == "true", "the days are radios")

    # nothing left
    ST["sent_today"] = 0
    page.evaluate("recLoad(false)")
    check(until(lambda: page.text_content("#recSum") == "Nothing left this PC today.", 4), "header for 0")

    # Settings › Connections: the policy switch and the link
    page.evaluate("openDrawer(true)")
    page.evaluate("connLoad()")
    check(until(lambda: page.is_visible("#secConnections .cnconn[data-id=k1] .cnflag[data-flag=policy]"), 6), "every connection has the policy switch")
    lab = page.evaluate("[document.querySelector('.cnconn[data-id=k1] .cnpolicy span').textContent, document.querySelector('.cnconn[data-id=k1] .cnpolicy .foot').textContent,"
                        " document.querySelector('.cnconn[data-id=n1] .cnpolicy .toggle').getAttribute('aria-checked')]")
    check(lab == ["Never leaves this PC", "Read only when the model runs on this PC.", "true"], f"label, footnote, state ({lab})")
    page.click("#secConnections .cnconn[data-id=k1] .cnpolicy .toggle")
    check(until(lambda: {"id": "k1", "policy": "never"} in ST["flags"], 4), "the switch posts {id, policy: never}")
    page.click("#secConnections .cnconn[data-id=n1] .cnpolicy .toggle")
    check(until(lambda: {"id": "n1", "policy": "allowed"} in ST["flags"], 4), "and back to allowed")
    check(page.is_visible("#cnRecord") and page.text_content("#cnRecord") == "See what left this PC", "the link to the record")
    n0 = len(ST["gets"])
    page.click("#cnRecord")
    check(until(lambda: page.is_visible("#recordCard") and not page.evaluate("document.getElementById('drawer').classList.contains('open')")
                and page.get_attribute("#recTabSent", "aria-selected") == "true" and len(ST["gets"]) > n0, 5),
          "it closes Settings and opens Sent out")
    page.emulate_media(reduced_motion="reduce")
    check(page.evaluate("getComputedStyle(document.querySelector('#recTabs button')).transitionDuration") in ("0s", "0s, 0s"), "reduced motion")
    check(not errors, f"no page errors ({errors[:3]})")
    ctx.close()

    # ================================================================ narrow (390 px): a view of its own, with Back
    # ---------------------------------------------------------------- a full day: more rows than the panel holds
    # The user's own day (2026-12-21): .reclist is a height-limited flex column, and each row's min-height let it shrink
    # to 44 px, so the longer rows were drawn over the ones below. Four short rows never filled the panel.
    for shape in ({"width": 1400, "height": 900}, {"width": 390, "height": 844}):
        ST["many"] = True
        ctx = br.new_context(viewport=shape)
        page = PG["page"] = ctx.new_page()
        setup(ctx)
        page.goto(BASE + "/", wait_until="load")
        until(lambda: page.evaluate("typeof recordOpen==='function'"))
        page.wait_for_timeout(1500)
        page.evaluate("recordOpen('actions')")
        for tab, sel in (("actions", ".recrow"), ("sent", ".recrow.sent")):
            page.evaluate("t => recTab(t)", tab)
            check(until(lambda: page.evaluate("s => document.querySelectorAll('#recList '+s).length", sel) == 30, 6),
                  f"{shape['width']} px, {tab}: thirty rows are drawn")
            bad = page.evaluate("""() => { const rows=[...document.querySelectorAll('#recList .recrow')], out=[];
              rows.forEach((r,i) => { const b=r.getBoundingClientRect(), n=rows[i+1];
                [...r.children].forEach(c => { if (c.getBoundingClientRect().bottom > b.bottom + 8) out.push([i, 'spills', c.className]); });
                if (n && n.getBoundingClientRect().top < b.bottom - 1) out.push([i, 'overlaps the next']); });
              return out; }""")
            check(not bad, f"  ... no row runs over the next ({len(bad)}: {bad[:3]})")
        ctx.close()
    ST["many"] = False

    ctx = br.new_context(viewport={"width": 390, "height": 844})
    setup(ctx)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    PG["page"] = page
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof recordOpen === 'function' && CFG && document.getElementById('recTabs')._on", timeout=40000)
    names = page.evaluate("[...document.querySelectorAll('#tabBar .tab')].map(t=>t.textContent.trim())")
    check("Record" not in names, f"no Record tab in the tab bar ({names})")
    page.click("#tabBar .tab[data-view=today]")
    check(until(lambda: page.is_visible("#todayFoot .tdrec"), 6), "Today's footer links to the Record")
    page.click("#todayFoot .tdrec")
    check(until(lambda: page.evaluate("app.dataset.view") == "record" and page.is_visible("#recordCard") and page.is_hidden(".conv")
                and page.is_hidden("#todayCard"), 5), "the Record is a view of its own")
    check(until(lambda: len(page.query_selector_all("#recList .recrow")) == 4, 5), "with its rows")
    check(page.is_visible("#recBack") and page.evaluate("document.getElementById('recBack').getBoundingClientRect().height") >= 44, "a Back button, 44 px")
    check(page.evaluate("document.documentElement.scrollWidth") <= 390, "no sideways scroll")
    page.click("#recBack")
    check(until(lambda: page.evaluate("app.dataset.view") == "today" and page.is_visible("#todayCard") and page.is_hidden("#recordCard"), 4),
          "Back returns to Today")
    page.evaluate("showView('settings')")
    page.evaluate("connLoad()")
    check(until(lambda: page.evaluate("!!document.getElementById('cnRecord')"), 6), "the Settings link exists on narrow too")
    page.evaluate("document.getElementById('cnRecord').click()")
    check(until(lambda: page.evaluate("app.dataset.view") == "record" and page.is_visible("#recordCard"), 5), "and opens the Record view")
    check(not errors, f"no page errors ({errors[:3]})")
    ctx.close()
    br.close()

print(f"{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
