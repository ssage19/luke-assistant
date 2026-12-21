"""Meeting someone new (2026-12-18): the real page from the running Luke in a headless browser, made to look like a new
install (no name in /config's profile, nothing in localStorage). The profile save is stubbed, so no profile file on this
PC is touched; the terminal and every acting route are stubbed.
    python t_onboarding_page.py          (system Python, which has Playwright)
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
SAVED = []
ADDR = {"v": ""}


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


INIT = """
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
window.WebSocket = class { constructor() { this.readyState = 3; } send() {} close() {} addEventListener() {} };
localStorage.setItem('luke.settings', JSON.stringify({voiceOn:false, micOn:false, v:4}));
"""


def route(rt):
    u, m = rt.request.url, rt.request.method
    path = u.split("?")[0]
    if path.endswith("/config"):
        r = rt.fetch()
        d = r.json()
        d["profile"] = {"file": "", "text": "", "address": ADDR["v"]}          # a new install: no profile yet
        return rt.fulfill(response=r, body=json.dumps(d), content_type="application/json")
    if path.endswith("/brain/profile") and m == "POST":
        a = json.loads(rt.request.post_data or "{}").get("address")
        SAVED.append(a)
        return rt.fulfill(status=200, content_type="application/json",
                          body=json.dumps({"ok": True, "profile": {"address": a, "file": "My Assistant Profile.md"}}))
    if "/setup/" in path:                      # this suite is the chat-style fallback: a server with no setup wizard
        return rt.fulfill(status=404, content_type="text/plain", body="not found")
    if path.endswith("/channels"):
        return rt.fulfill(status=200, content_type="application/json", body='{"channels": []}')
    if any(x in u for x in ("/chat/completions", "/speak", "/term/open", "/term/answer", "/term/send", "/term/close",
                            "/session_start", "/session_send", "/term/notify", "/brain/act", "/brain/warm",
                            "/phonelink/lines", "/phonelink/page", "/brain/turn")):    # 2026-12-21: never the real phone feed
        return rt.fulfill(status=200, content_type="application/json", body="{}")
    return rt.fallback()


def last_msg(page):
    return page.evaluate("() => { const m = [...document.querySelectorAll('#log .msg')].slice(-1)[0]; return m ? m.textContent : ''; }")


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    ctx = b.new_context(viewport={"width": 1400, "height": 900})
    use_page_file(ctx)                                        # LUKE_PAGE_FILE: test that page instead of Luke's own
    ctx.add_init_script(INIT)
    ctx.route("**/*", route)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(L + "/", wait_until="load")
    page.wait_for_function("() => typeof ONB === 'object' && ONB.step === 'name'", timeout=60000)
    first = last_msg(page)
    check("What should I call you?" in first and "sir" not in first.lower(), f"a new install is asked its name ({first[-80:]!r})")
    check(page.evaluate("() => timeOfDay()") in ("Good morning.", "Good afternoon.", "Good evening.", "You’re up late."),
          f"no name yet: the greeting has none, and no 'sir' ({page.evaluate('() => timeOfDay()')!r})")
    page.evaluate("async () => { await localCommand('hmm what') }")
    check("didn’t catch a name" in last_msg(page) and ONB.__class__ if False else "didn’t catch a name" in last_msg(page), "something that is not a name: asked again")
    page.evaluate("async () => { await localCommand('you can call me robin') }")
    check(SAVED == ["Robin"], f"'you can call me robin' -> Robin saved to the profile ({SAVED})")
    out = last_msg(page)
    check("Nice to meet you, Robin." in out and "how should I greet you" in out, "it says hello by name and asks about greetings")
    page.evaluate("async () => { await localCommand('a quick rundown of my projects please') }")
    s = page.evaluate("() => ({g: S.greeting, done: localStorage.getItem('luke.onboarded'), step: ONB.step})")
    check(s == {"g": "rundown", "done": "1", "step": ""}, f"greeting saved, onboarding over ({s})")
    check("call me Robin" in last_msg(page), "it says how to change either later")
    check(page.evaluate("() => timeOfDay()").endswith(", Robin."), "now greetings use the name")
    rows = page.evaluate("() => ({a: (document.getElementById('s-address')||{}).value, g: (document.getElementById('s-greeting')||{}).value})")
    check(rows == {"a": "Robin", "g": "rundown"}, f"Settings shows both ({rows})")
    page.evaluate("async () => { await brainVerb({verb:'set', args:['address','Alex']}, '', {barge:false}, false); }")
    check("Call you Alex?" in last_msg(page) and len(SAVED) == 1, "a new name by voice is read back first")
    page.evaluate("async () => { const pd = pendingDo; pendingDo = null; await doNow(pd, 'Yes.'); }")
    check(SAVED[-1] == "Alex", f"…and saved after the yes ({SAVED})")
    page.evaluate("async () => { await brainVerb({verb:'set', args:['greeting','hello']}, '', {barge:false}, false); }")
    check(page.evaluate("() => S.greeting") == "hello", "greeting changed by voice at once")
    check(page.evaluate("() => replyCeiling()") == 16000 and page.evaluate("() => document.getElementById('s-max').closest('.set').hidden"),
          "Claude: the reply ceiling follows the model, and the token slider is hidden")
    logo = page.evaluate("() => { const l = document.querySelector('#subtitle .logo'), x = document.querySelector('#subtitle .exp');"
                         " return l ? [l.getAttribute('aria-label'), getComputedStyle(l).maskImage.includes('logo-mark.png') || getComputedStyle(l).webkitMaskImage.includes('logo-mark.png'),"
                         " x ? x.textContent : '', document.getElementById('subtitle').title, document.getElementById('subtitle').getAttribute('aria-label')] : null }")
    # changed on purpose (one-row header, 2026-12-19): the logo only; the words are the heading's name and its tooltip
    check(logo == ["LUKE", True, "", "Local Unified Knowledge Executive", "LUKE: Local Unified Knowledge Executive"], f"the toolbar shows the logo, its words as name and tooltip ({logo})")
    ok_img = page.evaluate("async () => (await fetch('/logo-mark.png')).ok")
    check(ok_img, "the logo file is served")
    check(not page.evaluate("() => !!document.querySelector('.mark .tiles')"), "the letter tiles are gone")
    try:
        page.locator(".toprow").first.screenshot(path=str(Path(__file__).with_name("shots") / "toolbar.png"))
    except Exception:  # noqa: BLE001
        pass
    check(not errs, f"no page errors ({errs[:2]})")

    # someone who already has a name: no questions
    ADDR["v"] = "Robin"
    ctx2 = b.new_context(viewport={"width": 1400, "height": 900})
    use_page_file(ctx2)
    ctx2.add_init_script(INIT)
    ctx2.route("**/*", route)
    p2 = ctx2.new_page()
    p2.goto(L + "/", wait_until="load")
    p2.wait_for_function("() => typeof ONB === 'object' && typeof welcomed !== 'undefined' && welcomed", timeout=60000)
    p2.wait_for_timeout(1500)
    check(p2.evaluate("() => ONB.step") == "" and "call you" not in last_msg(p2), "a profile with a name: no onboarding")
    b.close()
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
