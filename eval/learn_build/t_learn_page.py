"""Luke learns from what you say, the page half (2026-12-19): the "Noted: …" line with Undo, Settings > Memory (source
tags, ✕, the Learn automatically switch) and the project names in "Names he should always get right". The real page
(LUKE_PAGE_FILE, or the running Luke's), headless Edge; /stats is passed through with a stand-in `learn` part, and every
route that reads or changes memories, names or prefs is stubbed: nothing of the user's own is read or changed.
    python t_learn_page.py          (system Python, which has Playwright)
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from page_file import use_page_file  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
L = "http://127.0.0.1:8750"
ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


NOTES = [{"id": "you00001", "text": "Prefers metric units", "kind": "", "source": "you", "from": "", "t": 1, "used": 0},
         {"id": "lrn00001", "text": "Dan reviews the KiCad boards", "kind": "person", "source": "learned", "from": "Dan reviews", "t": 2, "used": 0}]
STATE = {"seq": 0, "items": [], "learn": True}
POSTS = []

INIT = """
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
window.WebSocket = class { constructor() { this.readyState = 3; } send() {} close() {} addEventListener() {} };
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, brain: true });
localStorage.setItem('luke.settings', JSON.stringify(s));
"""


def j(rt, body, status=200):
    return rt.fulfill(status=status, content_type="application/json", body=json.dumps(body))


def prefs():
    return {"prefs": {"learn": STATE["learn"], "ruleOffers": True, "channelEnter": False, "provider": "claude_code"},
            "loosens": {"channelEnter": True}, "applies": {"learn": True, "ruleOffers": True, "channelEnter": True}, "choices": {}}


def route(rt):
    u, m = rt.request.url, rt.request.method
    path = u.split("?")[0][len(L):]
    if path == "/stats":
        try:
            r = rt.fetch()
            d = r.json()
        except Exception:  # noqa: BLE001
            d = {}
        d["learn"] = {"seq": STATE["seq"]}
        return j(rt, d)
    if path == "/brain/learned":
        since = int((u.split("since=") + ["0"])[1].split("&")[0] or 0)
        return j(rt, {"seq": STATE["seq"], "items": [x for x in STATE["items"] if x["seq"] > since]})
    if path == "/memory":
        if m == "POST":
            d = json.loads(rt.request.post_data or "{}")
            POSTS.append(("memory", d))
            if d.get("forget"):
                gone = next((n for n in NOTES if n["id"] == d["forget"]), None)
                if gone:
                    NOTES.remove(gone)
                return j(rt, {"removed": gone["text"] if gone else None, "notes": NOTES})
            return j(rt, {"notes": NOTES})
        return j(rt, {"notes": NOTES})
    if path == "/vocab":
        if m == "POST":
            POSTS.append(("vocab", json.loads(rt.request.post_data or "{}")))
        return j(rt, {"words": ["Mira"], "fixes": [], "projects": ["Heron Yard", "Kestrel Forge"]})
    if path == "/brain/prefs":
        if m == "POST":
            d = json.loads(rt.request.post_data or "{}")
            POSTS.append(("prefs", d))
            if d.get("key") == "learn" and isinstance(d.get("value"), bool):
                STATE["learn"] = d["value"]
            return j(rt, dict(prefs(), ok=True, error=""))
        return j(rt, prefs())
    if path == "/brain/memory":
        return j(rt, {"aliases": [], "notes": [], "corrections": [], "friction": {"turns": 0, "by_kind": {}}})
    if path == "/brain/rules":
        return j(rt, {"seq": 0, "offers": [], "added": []})
    if path in ("/board", "/needs_you"):
        return j(rt, {"projects": [], "needs_you": []})
    if path == "/channels":
        return j(rt, {"channels": []})
    if path.startswith(("/term/open", "/term/answer", "/term/send", "/term/close", "/term/forget", "/term/notify", "/session_start",
                        "/session_send", "/v1/chat/completions", "/speak", "/brain/act", "/brain/turn", "/phonelink/lines")):
        return j(rt, {})
    return rt.continue_()


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    ctx = b.new_context(viewport={"width": 1400, "height": 900})
    ctx.add_init_script(INIT)
    ctx.route("**/*", route)
    use_page_file(ctx)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(L + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof LEARN !== 'undefined' && LEARN.seq === 0", timeout=60000)
    check(True, "the page has seen /stats.learn")

    # 1. a learned memory: one quiet "Noted:" line with Undo, nothing spoken, no question
    STATE["items"] = [{"seq": 1, "t": 0, "id": "lrn00001", "text": "Dan reviews the KiCad boards", "line": "Noted: Dan reviews the KiCad boards.",
                       "kind": "person", "what": "added"}]
    STATE["seq"] = 1
    page.wait_for_selector("#log .qline.qmem", timeout=15000)
    line = page.locator("#log .qline.qmem").first
    check(line.locator(".qtx").text_content().strip() == "Noted: Dan reviews the KiCad boards.", "the Noted: line")
    check(line.locator("button.qundo").count() == 1 and line.locator("button.qundo").text_content() == "Undo", "it has Undo")
    check(page.locator("#log .msg").filter(has_text="Dan reviews").count() == 0, "not a message in the conversation")
    check(page.evaluate("() => !pendingDo && !pendingSend && !(typeof pendingAsk!=='undefined' && pendingAsk)"), "no question was raised")

    # three ordinary quiet lines after it fold; the memory line does not
    page.evaluate("() => { addQuiet('Heron Yard — allowed'); addQuiet('Kestrel Forge — sent'); addQuiet('Wren Mill — done'); }")
    check(page.evaluate("() => !!document.querySelector('#log > .qline.qmem') && !document.querySelector('.qfold .qmem')"), "the memory line never folds away")
    check(page.evaluate("() => !!document.querySelector('#log .qfold')"), "the three ordinary lines fold")

    line.locator("button.qundo").click()
    page.wait_for_timeout(500)
    check(("memory", {"forget": "lrn00001"}) in POSTS, "Undo forgets that memory by id")
    check(line.locator(".qtx").text_content().strip() == "Forgotten.", "the line says Forgotten.")
    check(line.locator("button.qundo").count() == 0, "Undo is gone")

    # 2. after a reload the line is still there, undone
    page.reload(wait_until="domcontentloaded")
    page.wait_for_function("() => typeof LEARN !== 'undefined' && LEARN.seq !== null", timeout=60000)
    page.wait_for_timeout(500)
    q = page.locator("#log .qline.qmem")
    check(q.count() == 1 and q.first.locator(".qtx").text_content().strip() == "Forgotten." and q.first.locator("button").count() == 0,
          "after a reload: the line kept, undone")
    check(page.locator("#log .qline.qmem").count() == 1, "an announcement from before the window opened is not repeated")

    # 3. Settings > Memory: source tags, ✕, the switch
    NOTES.append({"id": "lrn00002", "text": "Has a stand-up every Monday", "kind": "routine", "source": "learned", "from": "x", "t": 3, "used": 0})
    page.evaluate("() => { openDrawer(true); loadNotes(); }")
    page.wait_for_timeout(600)
    rows = page.evaluate("() => [...document.querySelectorAll('#memList .listrow')].map(r => [r.querySelector('span').textContent, r.querySelector('i.memsrc').textContent, !!r.querySelector('b[data-id]')])")
    check(rows == [["Has a stand-up every Monday", "learned", True], ["Prefers metric units", "you", True]], f"memories with source tags and ✕ {rows}")
    check(page.evaluate("() => !!document.querySelector('#secMemory #memList')"), "the list is in Settings > Memory")
    page.locator("#memList b[data-id='lrn00002']").click()
    page.wait_for_timeout(400)
    check(("memory", {"forget": "lrn00002"}) in POSTS, "✕ forgets it")
    check(page.locator("#memList .listrow").count() == 1, "…and it leaves the list")

    sw = page.locator("#t-learn")
    page.wait_for_function("() => document.getElementById('t-learn').getAttribute('aria-checked') === 'true'", timeout=10000)
    check(sw.get_attribute("aria-checked") == "true" and "on" in sw.get_attribute("class"), "Learn automatically is on")
    foot = page.locator("#learnFoot").text_content()
    check("own words" in foot and "go to Claude with every reply" in foot and "Claude account" in foot, "the footnote says what it uses")
    sw.click()
    page.wait_for_timeout(500)
    check(("prefs", {"key": "learn", "value": False}) in POSTS, "the switch turns the server pref off")
    check(sw.get_attribute("aria-checked") == "false", "…and shows it off")
    sw.click()
    page.wait_for_timeout(500)
    check(("prefs", {"key": "learn", "value": True}) in POSTS and sw.get_attribute("aria-checked") == "true", "and on again")
    check(page.evaluate("() => !!regOf('learn') && regOf('learn').pref === true"), "voice-settable as `learn`")

    # 4. names he should always get right: the projects first, read-only
    page.evaluate("() => { document.getElementById('advBody').classList.add('open'); loadVocab(); }")
    page.wait_for_timeout(600)
    names = page.evaluate("() => [...document.querySelectorAll('#vocList .listrow')].map(r => [r.querySelector('span').textContent, (r.querySelector('i')||{}).textContent||'', !!r.querySelector('b')])")
    check(names == [["Heron Yard", "from your projects", False], ["Kestrel Forge", "from your projects", False], ["Mira", "", True]],
          f"project names above the user's own {names}")

    try:
        (Path(__file__).with_name("shots")).mkdir(exist_ok=True)
        page.locator("#secMemory").screenshot(path=str(Path(__file__).with_name("shots") / "memory_settings.png"))
    except Exception as e:  # noqa: BLE001
        print("screenshot skipped:", type(e).__name__)
    check(not [e for e in errors if "learn" in e.lower() or "quiet" in e.lower() or "memUndo" in e], f"no page errors from this ({errors[:3]})")
    b.close()

print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
