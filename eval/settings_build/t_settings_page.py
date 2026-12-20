"""Safe defaults for new installs and settings changed by voice (2026-12-18): the real page from the running Luke in a
headless browser, with the server's setting and action routes stubbed (nothing on this PC changes) and spoken replies
off. Runs the page's own functions (brainVerb, doNow) as a Claude reply's [[do: set | …]] would.
    python t_settings_page.py          (system Python, which has Playwright)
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
PREFS = {"prefs": {"channelEnter": False, "ruleOffers": True}, "loosens": {"channelEnter": True},
         "applies": {"channelEnter": True, "ruleOffers": True}}
POSTED, ACTS = [], []


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


STUB = """
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
window.WebSocket = class { constructor() { this.readyState = 3; } send() {} close() {} addEventListener() {} };
"""


def route(rt):
    u, m = rt.request.url, rt.request.method
    path = u.split("?")[0]
    if path.endswith("/brain/prefs"):
        if m == "POST":
            d = json.loads(rt.request.post_data or "{}")
            POSTED.append(d)
            PREFS["prefs"][d["key"]] = d["value"]
        return rt.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, **PREFS}))
    if path.endswith("/brain/act"):
        ACTS.append(json.loads(rt.request.post_data or "{}"))
        return rt.fulfill(status=200, content_type="application/json", body='{"ok": true, "text": "Done."}')
    if path.endswith("/channels"):
        return rt.fulfill(status=200, content_type="application/json", body='{"channels": []}')
    if any(x in u for x in ("/chat/completions", "/speak", "/term/open", "/term/answer", "/term/send", "/term/close",
                            "/session_start", "/session_send", "/term/notify", "/wake_listen", "/phonelink/")):
        return rt.fulfill(status=200, content_type="application/json", body="{}")
    return rt.continue_()


def boot(ctx, init=""):
    use_page_file(ctx)                                        # LUKE_PAGE_FILE: test that page instead of Luke's own
    ctx.add_init_script(STUB + init)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(L + "/", wait_until="load")
    page.wait_for_function("() => typeof brainVerb === 'function' && typeof S === 'object' && !!document.getElementById('t-takecharge')", timeout=60000)
    page.evaluate("() => { S.voiceOn = false; applySettingsUI(); }")
    return page, errs


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)

    # 1. a new install: nothing saved
    ctx = b.new_context(viewport={"width": 1400, "height": 900})
    ctx.route("**/*", route)
    page, errs = boot(ctx)
    s = page.evaluate("() => ({ask: S.askSend, tc: S.takeCharge, flag: localStorage.getItem('luke.takeCharge')})")
    check(s == {"ask": True, "tc": False, "flag": "2"}, f"new install: asks before sending, not hands-free ({s})")
    try:   # ruleOffers comes from the server's prefs (/brain/prefs) a moment after load: wait for it (flaked 2026-12-19)
        page.wait_for_function("() => { const e = document.getElementById('t-ruleoffers'); return e && e.classList.contains('on') && /ruleOffers = on/.test(settingsCtx()); }", timeout=10000)
    except Exception:  # noqa: BLE001
        pass
    rows = page.evaluate("() => ['t-takecharge','t-ruleoffers','t-chanenter'].map(id => { const e = document.getElementById(id); return e ? [e.classList.contains('on'), !e.closest('.sw').hidden] : null })")
    check(rows == [[False, True], [True, True], [False, True]], f"the three new rows, in their states ({rows})")
    ctxline = page.evaluate("() => settingsCtx()")
    check("SETTINGS YOU CAN CHANGE" in ctxline and "takeCharge = off" in ctxline and "length = brief" in ctxline and "ruleOffers = on" in ctxline,
          "the settings are in what Claude is shown")

    def verb(args, barge=False):
        return page.evaluate("async ([a, b]) => { await brainVerb({verb: 'set', args: a}, '', {barge: b}, false); "
                             "const last = [...document.querySelectorAll('#log .msg')].slice(-1)[0]; return last ? last.textContent : ''; }", [args, barge])

    out = verb(["length", "normal"])
    check(page.evaluate("() => S.length") == "normal" and "Reply length: normal" in out, f"set length normal: at once ({out[-60:]!r})")
    out = verb(["rate", "faster"])
    check(float(page.evaluate("() => S.rate")) > 1.1, f"speaking speed faster ({page.evaluate('() => S.rate')})")
    out = verb(["voiceOn", "on"])
    check(page.evaluate("() => S.voiceOn") is True and "Spoken replies: on" in out, "spoken replies on")
    page.evaluate("() => { S.voiceOn = false; applySettingsUI(); }")
    out = verb(["takeCharge", "on"])
    check(page.evaluate("() => S.takeCharge") is False and page.evaluate("() => !!pendingDo && pendingDo.verb === 'set'")
          and "Turn on hands-free" in out, f"hands-free on: read back, nothing changed yet ({out[-90:]!r})")
    page.evaluate("async () => { const pd = pendingDo; pendingDo = null; await doNow(pd, 'Yes.'); }")
    check(page.evaluate("() => S.takeCharge") is True and page.evaluate("() => document.getElementById('t-takecharge').classList.contains('on')"),
          "…after the yes it is on, and the row shows it")
    out = verb(["askSend", "off"])
    check(page.evaluate("() => S.askSend") is True and "Stop asking before I send" in out, "ask-before-sending off: read back first")
    page.evaluate("() => { pendingDo = null; }")
    out = verb(["shareProfile", "on"])
    check(page.evaluate("() => S.shareProfile") is False and "Share your profile" in out, "sharing the profile: read back first")
    page.evaluate("() => { pendingDo = null; }")
    out = verb(["ruleOffers", "off"])
    check(POSTED[-1:] == [{"key": "ruleOffers", "value": False}] and "i keep allowing: off" in out.lower(), f"a server setting goes to /brain/prefs ({POSTED})")
    out = verb(["channelEnter", "on"])
    check(POSTED[-1] == {"key": "ruleOffers", "value": False} and "channel warning" in out, "channel Enter on: read back first")
    page.evaluate("() => { pendingDo = null; }")
    out = verb(["length", "detailed"], barge=True)
    check(page.evaluate("() => S.length") == "normal" and page.evaluate("() => !!pendingDo"), "said over his voice: even a harmless change asks")
    page.evaluate("() => { pendingDo = null; }")
    out = verb(["warp drive", "on"])
    check("don’t have a setting" in out, "an unknown setting is said plainly")
    out = verb(["length", "enormous"])
    check("brief" in out and "Which?" in out, f"a value it cannot take: the choices are offered ({out[-80:]!r})")
    out = verb(["length", "normal"])
    check("already normal" in out, "no change needed: said so")
    # appearance (2026-12-18): dark by default, "switch to light mode" by voice
    if page.evaluate("() => !!document.getElementById('s-appearance')"):
        check(page.evaluate("() => document.documentElement.getAttribute('data-theme')") == "dark", "a new install is dark by default")
        out = verb(["appearance", "light"])
        check(page.evaluate("() => [S.appearance, document.documentElement.getAttribute('data-theme')]") == ["light", "light"] and "Appearance" in out,
              f"appearance light by voice: at once ({out[-60:]!r})")
        out = verb(["appearance", "system"])
        check(page.evaluate("() => [S.appearance, document.documentElement.hasAttribute('data-theme')]") == ["system", False], "follow the system: no theme forced")
        verb(["appearance", "dark"])

    # 2. not hands-free: a prompt answer asks first
    page.evaluate("() => { S.takeCharge = false; }")
    n0 = len(ACTS)
    page.evaluate("async () => { await brainVerb({verb: 'answer', args: ['Kestrel Forge', '1']}, '', {barge: false}, false); }")
    check(len(ACTS) == n0 and page.evaluate("() => pendingDo && pendingDo.verb") == "answer", "not hands-free: answering a prompt asks first")
    page.evaluate("() => { pendingDo = null; S.takeCharge = true; }")
    # changed on purpose (2026-12-19, security fixes M2): hands-free answers at once only when his words name the project
    page.evaluate("async () => { await brainVerb({verb: 'answer', args: ['Kestrel Forge', '1']}, '', {barge: false}, false); }")
    check(len(ACTS) == n0 and page.evaluate("() => pendingDo && pendingDo.verb") == "answer", "hands-free, project not in his words: asks first")
    page.evaluate("() => { pendingDo = null; }")
    page.evaluate("async () => { await brainVerb({verb: 'answer', args: ['Kestrel Forge', '1']}, 'yes let kestrel forge do it', {barge: false}, false); }")
    check(len(ACTS) == n0 + 1 and ACTS[-1]["verb"] == "answer", "hands-free: answered at once")
    check(not errs, f"no page errors ({errs[:2]})")
    ctx.close()

    # 3. an install from before: hands-free kept
    ctx = b.new_context(viewport={"width": 1400, "height": 900})
    ctx.route("**/*", route)
    page, errs = boot(ctx, "if (!sessionStorage.getItem('seeded')) { sessionStorage.setItem('seeded', '1'); "
                           "localStorage.setItem('luke.settings', JSON.stringify({askSend: false, voiceOn: false, v: 4})); localStorage.setItem('luke.takeCharge', '1'); }")
    s = page.evaluate("() => ({ask: S.askSend, tc: S.takeCharge})")
    check(s == {"ask": False, "tc": True}, f"older install: hands-free and its own ask setting kept ({s})")
    check(not errs, f"no page errors ({errs[:2]})")
    b.close()
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
