"""Settings > Updates, the "Updated to …" line and Copy Diagnostics, in the real page (2026-12-19). Headless Edge;
/config gains `updates: 1` and every /update/* route is a stand-in, so nothing is checked, downloaded or installed.
    python t_updates_page.py          (system Python, which has Playwright; LUKE_PAGE_FILE for a worktree's page)
"""
import json
import sys
import time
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


ST = {"version": "1.1.0", "install": "release", "auto": True, "repo": "ssage19/luke-assistant", "last_check": time.time() - 60,
      "error": "", "latest": {"version": "1.2.0", "name": "LUKE 1.2.0", "notes": "**Faster** replies.\n- A new thing", "published": "", "url": ""},
      "available": True, "staged": {"version": "1.2.0"}, "applying": None, "last": {"ok": True, "version": "1.1.0", "from": "1.0.0"},
      "previous": {"version": "1.0.0", "backup": "x"}, "skip": "", "failed": "", "blocked": "",
      "just_updated": {"from": "1.0.0", "to": "1.1.0", "notes": "Updated notes for 1.1.0.", "t": time.time(), "seen": False}}
POSTS = []
CONFIG = {"updates": 1}
INIT = """
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
window.WebSocket = class { constructor() { this.readyState = 3; } send() {} close() {} addEventListener() {} };
window.confirm = () => true;
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, brain: true });
localStorage.setItem('luke.settings', JSON.stringify(s));
"""


def j(rt, body, status=200):
    return rt.fulfill(status=status, content_type="application/json", body=json.dumps(body))


def route(rt):
    u, m = rt.request.url, rt.request.method
    path = u.split("?")[0][len(L):]
    if path == "/config":
        r = rt.fetch()
        d = r.json()
        d.update(CONFIG)
        if not CONFIG.get("updates"):          # an older server: the running Luke may already have the updater (2026-12-19)
            d.pop("updates", None)
        return j(rt, d)
    if path.startswith("/update/"):
        if not CONFIG.get("updates"):
            POSTS.append(("unexpected", path))
            return j(rt, {}, 404)
        if m == "POST":
            d = json.loads(rt.request.post_data or "{}")
            POSTS.append((path, d))
            if path == "/update/auto":
                ST["auto"] = bool(d.get("on"))
            if path == "/update/seen":
                ST["just_updated"]["seen"] = True
            if path == "/update/apply":
                ST["applying"] = {"action": "apply", "t": time.time()}
                return j(rt, dict(ST, ok=True, restarting=True))
            if path == "/update/rollback":
                return j(rt, {"ok": True, "restarting": True})
            return j(rt, dict(ST, ok=True))
        if path == "/update/state":
            return j(rt, ST)
        if path == "/update/diagnostics":
            POSTS.append((path, {}))
            return j(rt, {"ok": True, "text": "## LUKE diagnostics\n\n| | check |\n"})
    if path in ("/board", "/needs_you"):
        return j(rt, {"projects": [], "needs_you": []})
    if path == "/channels":
        return j(rt, {"channels": []})
    if path.startswith(("/term/open", "/term/answer", "/term/send", "/term/close", "/term/notify", "/session_start",
                        "/session_send", "/v1/chat/completions", "/speak", "/brain/act", "/brain/turn", "/phonelink/lines",
                        # 1.3.1 RC validation: the page's start-up brief acked the running Luke's "since you left" block
                        "/phonelink/page", "/brain/today/briefed", "/brain/care/claim", "/brain/triggers/ack")):
        return j(rt, {})
    return rt.continue_()


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    ctx = b.new_context(viewport={"width": 1400, "height": 900}, permissions=["clipboard-read", "clipboard-write"])
    ctx.add_init_script(INIT)
    ctx.route("**/*", route)
    use_page_file(ctx)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" and "favicon" not in m.text else None)
    page.goto(L + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof UPD !== 'undefined' && !!UPD.st", timeout=60000)

    # the "Updated to" line, once
    page.wait_for_selector("#log .qline.updline", timeout=10000)
    line = page.locator("#log .qline.updline")
    check(line.count() == 1 and "Updated to 1.1.0." in line.text_content(), "one quiet line: Updated to 1.1.0.")
    btn = line.locator("button")
    check(btn.text_content() == "What’s New" and page.locator("#log > .updnotes").is_hidden(), "  ... with What's New, notes closed")
    btn.click()
    check(page.locator("#log > .updnotes").is_visible() and "Updated notes for 1.1.0." in page.locator("#log > .updnotes").text_content(),
          "  ... a click shows the release notes")
    page.wait_for_timeout(300)
    check(("/update/seen", {}) in POSTS, "  ... and it is marked seen (said once)")

    # Settings > Updates
    page.evaluate("() => openDrawer(true)")
    page.wait_for_timeout(300)
    check(page.locator("#navUpdates").is_visible() and page.locator("#secUpdates").is_visible(), "Settings has an Updates section")
    check("1.1.0" in page.locator("#updVer").text_content(), "  ... with the version")
    stt = page.locator("#updState").text_content()
    check("1.2.0" in stt and "downloaded and checked" in stt and "five minutes" in stt, f"  ... and what will happen ({stt})")
    names = page.evaluate("() => [...document.querySelectorAll('#updBtns button')].map(b=>b.textContent)")
    check(names == ["Install 1.2.0 Now", "What’s New", "Roll Back to 1.0.0"], f"  ... Install Now, What's New, Roll Back ({names})")
    sw = page.locator("#t-autoupd")
    check(sw.get_attribute("aria-checked") == "true", "Update automatically is on (the default)")
    sw.click()
    page.wait_for_timeout(400)
    check(("/update/auto", {"on": False}) in POSTS and sw.get_attribute("aria-checked") == "false", "  ... the switch turns it off")
    sw.click()
    page.wait_for_timeout(400)
    check(("/update/auto", {"on": True}) in POSTS, "  ... and on")
    try:
        (Path(__file__).with_name("shots")).mkdir(exist_ok=True)
        page.locator("#secUpdates").screenshot(path=str(Path(__file__).with_name("shots") / "updates_settings.png"))
    except Exception as e:  # noqa: BLE001
        print("screenshot skipped:", type(e).__name__)
    page.locator("#updCheck").click()
    page.wait_for_timeout(400)
    check(("/update/check", {}) in POSTS, "Check Now asks the server")
    page.locator("#updBtns button", has_text="What’s New").click()
    check("Faster replies." in page.locator("#updNotes").text_content() and "**" not in page.locator("#updNotes").text_content(),
          "What's New shows 1.2.0's notes as plain text")
    page.locator("#updBtns button", has_text="Install 1.2.0 Now").click()
    page.wait_for_timeout(500)
    check(("/update/apply", {}) in POSTS and "Installing the update" in page.locator("#updState").text_content(),
          "Install Now: the server is asked, the page says it is installing")
    ST["applying"] = None
    page.evaluate("() => updLoad()")
    page.wait_for_timeout(300)
    page.locator("#updBtns button", has_text="Roll Back").click()
    page.wait_for_timeout(400)
    check(("/update/rollback", {}) in POSTS, "Roll Back asks the server")

    # a private repository: said plainly, nothing else
    ST.update(available=False, latest=None, staged=None, previous=None,
              error="I can't see Luke's releases on GitHub (github.com/ssage19/luke-assistant): the repository is private for now.")
    page.evaluate("() => updLoad()")
    page.wait_for_timeout(300)
    check("private" in page.locator("#updState").text_content() and page.locator("#updBtns button").count() == 0,
          "a private repository: one plain sentence, no buttons")
    # a failed update: says nothing was changed and offers the diagnostics
    ST.update(error="", available=True, latest={"version": "1.2.0", "notes": "x"}, failed="1.2.0",
              last={"ok": False, "version": "1.2.0", "from": "1.1.0", "error": "installing the new version's libraries failed"})
    page.evaluate("() => updLoad()")
    page.wait_for_timeout(300)
    check("nothing was changed" in page.locator("#updState").text_content() and
          page.locator("#updBtns button", has_text="Copy Diagnostics").count() == 1, "a failed update: 'nothing was changed' + Copy Diagnostics")

    # C10 (1.3.1): 1.2.0 failed and is still staged; 1.2.1 is out and its package was refused: nothing of it is here
    ST.update(latest={"version": "1.2.1", "notes": "y"}, staged={"version": "1.2.0"}, error="Its signature didn't check out, so nothing was kept.")
    page.evaluate("() => updLoad()")
    page.wait_for_timeout(300)
    t = page.locator("#updState").text_content()
    check("1.2.1 is out" in t and "signature" in t and "downloaded" not in t, f"an older one staged, the newer refused: the reason, and no claim that it was downloaded ({t})")
    ST.update(error="")
    page.evaluate("() => updLoad()")
    page.wait_for_timeout(300)
    t = page.locator("#updState").text_content()
    check("1.2.1 is out" in t and "downloaded and checked" not in t and "downloads in the background" in t, f"before the next look: out, not yet downloaded ({t})")
    ST.update(staged={"version": "1.2.1"})
    page.evaluate("() => updLoad()")
    page.wait_for_timeout(300)
    t = page.locator("#updState").text_content()
    check("1.2.1 is downloaded and checked" in t, f"once it is here: downloaded and checked ({t})")

    # Copy Diagnostics in Advanced
    page.locator("#diagBtn").scroll_into_view_if_needed()
    page.locator("#diagBtn").click()
    page.wait_for_timeout(800)
    clip = page.evaluate("() => navigator.clipboard.readText()")
    check(("/update/diagnostics", {}) in POSTS and clip.startswith("## LUKE diagnostics"), "Copy Diagnostics puts the report on the clipboard")
    check(not errors and not [p for p in POSTS if p[0] == "unexpected"], f"no page or console errors ({errors[:3]})")
    ctx.close()

    # an older server (no `updates` in /config): no section, no request, no 404 in the console
    CONFIG.clear()
    POSTS.clear()
    ctx = b.new_context(viewport={"width": 1400, "height": 900})
    ctx.add_init_script(INIT)
    ctx.route("**/*", route)
    use_page_file(ctx)
    page = ctx.new_page()
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text else None)
    page.goto(L + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof CFG !== 'undefined' && !!CFG", timeout=60000)
    page.wait_for_timeout(2500)
    page.evaluate("() => openDrawer(true)")
    check(page.locator("#secUpdates").is_hidden() and page.locator("#navUpdates").is_hidden() and not POSTS,
          "an older server: no Updates section and no /update request")
    check(not [e for e in errors if "/update" in e], "  ... and no 404 in the console")
    b.close()

print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
