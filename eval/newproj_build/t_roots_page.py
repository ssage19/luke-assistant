"""Settings › Phones › Where new projects go (1.2.0, 2026-12-20) on the PC page, in a real browser. The page is this
checkout's built index.html (LUKE_PAGE_FILE, else interface/ui/index.html); /phonelink/roots is a stand-in that keeps
its own list, everything else goes to the running Luke read-only (no setting of his is changed).

    python t_roots_page.py         (the system Python, which has Playwright; needs a running Luke on 8750)
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("LUKE_PAGE_FILE", str(ROOT / "interface" / "ui" / "index.html"))
from page_file import use_page_file  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

ok, fails, errors = 0, [], []
ROOTS = {"list": [], "posts": []}


def check(c, what):
    global ok
    if c:
        ok += 1
    else:
        fails.append(what)
        print("FAIL:", what)


def until(fn, t=6.0):
    end = time.time() + t
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.1)
    return False


def route(rt):
    req = rt.request
    if "/phonelink/roots" in req.url:
        if req.method == "POST":
            d = json.loads(req.post_data or "{}")
            ROOTS["posts"].append(d)
            if d.get("add"):
                if "Windows" in d["add"]:
                    return rt.fulfill(status=200, content_type="application/json",
                                      body=json.dumps({"ok": False, "message": "that is one of the system's own folders", "roots": ROOTS["list"]}))
                ROOTS["list"].append(d["add"])
            if d.get("remove"):
                ROOTS["list"] = [x for x in ROOTS["list"] if x != d["remove"]]
            return rt.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "message": "", "roots": ROOTS["list"]}))
        return rt.fulfill(status=200, content_type="application/json", body=json.dumps({"roots": ROOTS["list"]}))
    if req.method == "POST" and not any(s in req.url for s in ("/term/key",)):
        return rt.fulfill(status=200, content_type="application/json", body="{}")     # nothing the page posts reaches Luke
    return rt.continue_()


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1280, "height": 860})
    ctx.add_init_script("try{ delete window.BroadcastChannel; }catch(e){}; localStorage.setItem('luke.settings', JSON.stringify({speak:false, handsFree:false}));")
    ctx.route("**/*", route)
    use_page_file(ctx)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8750/")
    page.wait_for_function("() => typeof rootsLoad === 'function'")
    check(until(lambda: page.evaluate("!document.getElementById('rootsWrap').hidden")), "the list shows once the server answers /phonelink/roots")
    page.evaluate("openDrawer(true)")
    page.click("#setNav button[data-sec=secPhones]")
    check(until(lambda: page.is_visible("#rootIn")), "Settings › Phones has “Where new projects go” with a field")
    check("None yet" in page.text_content("#rootList"), "an empty list says what that means")
    page.fill("#rootIn", "Projects")
    page.click("#rootAdd")
    check("whole folder path" in page.text_content("#rootNote") and not ROOTS["posts"], "a relative path is caught before anything is sent")
    page.fill("#rootIn", "C:\\Windows")
    page.click("#rootAdd")
    check(until(lambda: "system's own folders" in page.text_content("#rootNote")), "the server's refusal is shown under the field")
    page.fill("#rootIn", "D:\\Projects")
    page.press("#rootIn", "Enter")
    check(until(lambda: "D:\\Projects" in page.text_content("#rootList")), "Enter adds the place, and it is listed")
    check(page.input_value("#rootIn") == "" and "Added" in page.text_content("#rootNote"), "the field empties and says it was added")
    x = page.locator("#rootList .listrow b")
    # read in one step and waited for: the list is drawn again whenever /phonelink/roots answers (the load at start and
    # the add both call rootsRender), and two separate reads failed now and then (2 of 5 runs, 1.3.1 RC validation)
    def named():
        return page.evaluate("""() => [...document.querySelectorAll('#rootList .listrow b')].map(b =>
            [b.getAttribute('role'), b.getAttribute('aria-label'), b.tabIndex])""")
    check(until(lambda: named() == [["button", "Remove D:\\Projects", 0]]), f"the ✕ is a named button ({named()})")
    # The cause (1.3.1 RC validation): the page-wide keyboard pass (a11yPass, 27-palette-panels.js), run 300 ms after any
    # change, renamed it to its tooltip ("Stop offering this place to your phone"), so the path was lost when it ran
    # between the add and the read. Run it now, so this does not depend on timing.
    page.evaluate("a11yPass(document)")
    check(named() == [["button", "Remove D:\\Projects", 0]], f"…and keeps its name after the page's keyboard pass ({named()})")
    x.focus()
    page.keyboard.press("Enter")
    check(until(lambda: "None yet" in page.text_content("#rootList")) and ROOTS["posts"][-1] == {"remove": "D:\\Projects"},
          "✕ (by keyboard) removes the place")
    page.fill("#setSearch", "new projects")
    check(until(lambda: page.is_visible("#rootIn")), "Settings search finds it by its words")
    br.close()

check(not errors, f"no page errors {errors[:3]}")
print(f"{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
