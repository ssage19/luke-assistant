"""Closing DONE rows on WORK IN PROGRESS (2026-12-18): the real page from the running Luke, in a headless browser, with
the board, the session list and every close request stubbed (nothing real is closed; no terminal is attached).
    python t_board_close.py          (system Python, which has Playwright)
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


BOARD = {"projects": [
    {"id": "p_run", "name": "Kestrel Forge", "folder": "D:\\Stand In\\Kestrel Forge", "state": "running", "age_s": 2, "purpose": "Running", "standing": "Working."},
    {"id": "p_a", "name": "Heron Yard", "folder": "D:\\Stand In\\Heron Yard", "state": "done", "age_s": 26, "live": True, "purpose": "A", "standing": "Delivered."},
    {"id": "p_b", "name": "Wren Mill", "folder": "D:\\Stand In\\Wren Mill", "state": "done", "age_s": 7200, "purpose": "B", "standing": "Stopped there."}]}
TERM = {"seq": 1, "sessions": [{"id": "h1", "name": "Heron Yard", "folder": "D:\\Stand In\\Heron Yard", "alive": True, "state": "input"}]}
closed = []

INIT = """
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
window.WebSocket = class { constructor() { this.readyState = 3; } send() {} close() {} addEventListener() {} };
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, brain: true });
localStorage.setItem('luke.settings', JSON.stringify(s));
"""


def route(rt):
    u = rt.request.url
    if "/board" in u and "/boardx" not in u:
        return rt.fulfill(status=200, content_type="application/json", body=json.dumps(BOARD))
    if u.split("?")[0].endswith("/channels"):                # the real linked sessions stay out of the test
        return rt.fulfill(status=200, content_type="application/json", body='{"channels": []}')
    if "/term/state" in u or "/term/since" in u:
        return rt.fulfill(status=200, content_type="application/json", body=json.dumps(TERM))
    if "/term/close" in u:
        closed.append(json.loads(rt.request.post_data or "{}"))
        return rt.fulfill(status=200, content_type="application/json", body='{"ok": true}')
    if any(x in u for x in ("/term/open", "/term/answer", "/term/send", "/term/forget", "/session_start", "/session_send",
                            "/term/notify", "/chat/completions", "/speak")):
        return rt.fulfill(status=200, content_type="application/json", body="{}")
    return rt.continue_()


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    ctx = b.new_context(viewport={"width": 1400, "height": 900})
    ctx.add_init_script(INIT)
    ctx.route("**/*", route)
    use_page_file(ctx)                                       # LUKE_PAGE_FILE: test that page instead of Luke's own
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(L + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof renderBoard === 'function' && document.querySelectorAll('#sessList .prow').length === 3", timeout=60000)
    page.wait_for_function("() => typeof TERM !== 'undefined' && TERM.rows && TERM.rows.length === 1", timeout=30000)
    page.evaluate("() => renderBoard()")

    def rows():
        return page.evaluate("() => [...document.querySelectorAll('#sessList .prow')].map(r => [r.querySelector('.pname').textContent, !r.querySelector('.pclose').hidden])")

    def clear_btn():
        return page.evaluate("() => { const b = document.getElementById('clearDone'); return b && !b.hidden ? b.textContent : '' }")

    check(rows() == [["Kestrel Forge", False], ["Heron Yard", True], ["Wren Mill", True]], f"a ✕ on the DONE rows only {rows()}")
    try:                                                       # for a look by eye (eval/**/shots is git-ignored)
        (Path(__file__).with_name("shots")).mkdir(exist_ok=True)
        page.locator(".card.work").screenshot(path=str(__import__("pathlib").Path(__file__).with_name("shots") / "board_close.png"))
    except Exception as e:  # noqa: BLE001
        print("screenshot skipped:", type(e).__name__)
    check(clear_btn() == "Clear Done (2)", f"Clear Done shows the count ({clear_btn()!r})")      # was CLEAR DONE (2): sentence/title case since the Apple-style page (2026-12-18)
    tip = page.evaluate("() => [...document.querySelectorAll('#sessList .prow')][1].querySelector('.pclose').title")
    check("end its session in my window" in tip, "the hosted row's ✕ says it ends the session")
    tip2 = page.evaluate("() => [...document.querySelectorAll('#sessList .prow')][2].querySelector('.pclose').title")
    check(tip2.startswith("Take it off this list"), "a row with nothing open only hides")

    page.locator("#sessList .prow", has_text="Heron Yard").locator(".pclose").click()
    page.wait_for_timeout(400)
    check(closed == [{"id": "h1"}], f"✕ on the hosted row ended its session ({closed})")
    check([r[0] for r in rows()] == ["Kestrel Forge", "Wren Mill"], "…and the row is gone")
    check("closing; its conversation is kept" in page.locator("#toast").text_content(), "the toast says so")
    check(page.evaluate("() => !document.querySelector('#sessList .prow.open')"), "clicking ✕ did not open the row")

    page.locator("#sessList .prow", has_text="Wren Mill").locator(".pclose").click()
    page.wait_for_timeout(300)
    check(len(closed) == 1 and [r[0] for r in rows()] == ["Kestrel Forge"], "a row with no session in the window is only hidden")
    check(clear_btn() == "", "CLEAR DONE goes when no DONE row is left")
    page.locator("#toast .tact").click()
    page.wait_for_timeout(200)
    check([r[0] for r in rows()] == ["Kestrel Forge", "Wren Mill"], "UNDO brings it back")

    # stays closed across a reload; comes back when the project moves again
    page.reload(wait_until="domcontentloaded")
    page.wait_for_function("() => typeof renderBoard === 'function' && document.querySelectorAll('#sessList .prow').length >= 2", timeout=60000)
    check([r[0] for r in rows()] == ["Kestrel Forge", "Wren Mill"], "after a reload the closed row stays closed")
    BOARD["projects"][1].update(state="running", age_s=1)
    page.evaluate("() => refreshBoard()")
    page.wait_for_timeout(500)
    check("Heron Yard" in [r[0] for r in rows()], "it comes back when it starts working again")
    BOARD["projects"][1].update(state="done", age_s=3)
    page.evaluate("() => refreshBoard()")
    page.wait_for_timeout(500)
    check(["Heron Yard", True] in rows(), "…and finishing again shows it as DONE with its ✕")

    # CLEAR DONE closes them all
    page.evaluate("() => document.getElementById('clearDone').click()")
    page.wait_for_timeout(500)
    check([r[0] for r in rows()] == ["Kestrel Forge"] and "Cleared 2 finished projects" in page.locator("#toast").text_content(),
          f"CLEAR DONE closes every DONE row ({page.locator('#toast').text_content()!r})")
    check(closed[-1] == {"id": "h1"}, "…ending the one in Luke's window")
    check(not errors, f"no page errors ({errors[:2]})")
    b.close()
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
