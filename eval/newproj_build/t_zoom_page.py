"""Zoom on the PC page (1.2.1, 2026-12-20): Ctrl + scroll wheel (also over the sessions pane), Ctrl + = / - / 0, and
Settings › General › Zoom, remembered across a reload. The page is this checkout's built index.html; everything the
page posts is answered by a stand-in, reads go to the running Luke (nothing of his changes).

    python t_zoom_page.py          (the system Python, which has Playwright; needs a running Luke on 8750)
"""
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("LUKE_PAGE_FILE", str(ROOT / "interface" / "ui" / "index.html"))
from page_file import use_page_file  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

ok, fails, errors = 0, [], []


def check(c, what):
    global ok
    if c:
        ok += 1
    else:
        fails.append(what)
        print("FAIL:", what)


def until(fn, t=4.0):
    end = time.time() + t
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.05)
    return False


def route(rt):
    if rt.request.method == "POST" and "/term/key" not in rt.request.url:
        return rt.fulfill(status=200, content_type="application/json", body="{}")
    return rt.continue_()


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1280, "height": 860})
    ctx.add_init_script("try{ delete window.BroadcastChannel; }catch(e){}; if(!sessionStorage.getItem('z')){ sessionStorage.setItem('z','1'); localStorage.removeItem('luke.zoom'); localStorage.setItem('luke.settings', JSON.stringify({speak:false, handsFree:false})); }")
    ctx.route("**/*", route)
    use_page_file(ctx)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8750/")
    page.wait_for_function("() => typeof zoomApply === 'function'")
    z = lambda: page.evaluate("document.documentElement.style.zoom || '1'")  # noqa: E731
    check(z() == "1", "starts at 100%")
    page.mouse.move(640, 400)
    page.keyboard.down("Control")
    page.mouse.wheel(0, -100)
    page.keyboard.up("Control")
    check(until(lambda: z() == "1.1"), f"Ctrl + scroll up zooms in one step ({z()})")
    check(until(lambda: "Zoom 110%" in page.text_content("#toast")), "a toast says the new zoom")
    page.keyboard.down("Control")
    page.mouse.wheel(0, 100)
    page.keyboard.up("Control")
    check(until(lambda: z() == "1"), f"Ctrl + scroll down zooms back out ({z()})")
    page.mouse.wheel(0, 100)
    check(z() == "1", "a plain scroll (no Ctrl) does not zoom")
    page.keyboard.press("Control+Equal")
    page.keyboard.press("Control+Equal")
    check(until(lambda: z() == "1.25"), f"Ctrl + = twice: 125% ({z()})")
    page.keyboard.press("Control+Minus")
    check(until(lambda: z() == "1.1"), f"Ctrl + − : 110% ({z()})")
    # over the sessions pane: a ctrl+wheel aimed at something inside it is taken before the terminal sees it
    taken = page.evaluate("""() => { const el = document.querySelector('#termBody, #terms, .tpane, #termTabs') || document.body;
        const ev = new WheelEvent('wheel', {deltaY: -100, ctrlKey: true, bubbles: true, cancelable: true});
        el.dispatchEvent(ev); return ev.defaultPrevented; }""")
    check(taken and until(lambda: z() == "1.25"), f"Ctrl + scroll over the sessions pane zooms too ({z()})")
    page.reload()
    page.wait_for_function("() => typeof zoomApply === 'function'")
    check(z() == "1.25", f"the zoom is remembered after a reload ({z()})")
    page.evaluate("openDrawer(true)")
    page.click("#setNav button[data-sec=secGeneral]") if page.locator("#setNav button[data-sec=secGeneral]").count() else None
    check(until(lambda: page.text_content("#zoomVal") == "125%"), "Settings › General › Zoom shows 125%")
    page.click("#zoomIn")
    check(until(lambda: z() == "1.5" and page.text_content("#zoomVal") == "150%"), "+ in Settings zooms in")
    page.click("#zoomReset")
    check(until(lambda: z() == "1" and page.is_disabled("#zoomReset")), "Reset goes back to 100% (and is then off)")
    check(page.evaluate("localStorage.getItem('luke.zoom')") is None, "100% leaves nothing stored")
    page.keyboard.press("Control+Minus")
    for _ in range(8):
        page.keyboard.press("Control+Minus")
    check(z() == "0.67" and page.is_disabled("#zoomOut"), f"it stops at 67% ({z()})")
    page.keyboard.press("Control+0")
    check(until(lambda: z() == "1"), "Ctrl + 0 resets")
    br.close()

check(not errors, f"no page errors {errors[:3]}")
print(f"{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
