"""Screenshots of the web phone app after the Apple-style redesign (2026-12-18), against the stand-in Luke of
eval/webapp_build/standin.py: both appearances (Dark, the default, under a light system; Light chosen in Settings), at 390x844 and 360x780, plus a reduced-motion pass.
Screens: pairing, conversation, projects with a question open, the answer sheet, a session with its prompt card,
sessions list, settings, offline. Also reports console errors and the widest page (no sideways scroll).

    python shoot_web.py          (the system Python, which has Playwright)
Writes phone_shots/web/<screen>-<light|dark>-<width>.png (git-ignored).
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "webapp_build"))
import standin  # noqa: E402

PORT = 18761
P = standin.start(PORT)
from playwright.sync_api import sync_playwright  # noqa: E402

BASE = f"http://127.0.0.1:{PORT}"
APP = BASE + "/phone/app/"
OUT = os.path.join(HERE, "phone_shots", "web")
os.makedirs(OUT, exist_ok=True)
EP = "https://fcm.googleapis.com/fcm/send/standInShots"
PUSH_STUB = """(() => {
  if (!window.PushManager) return;
  let sub = null;
  const mk = () => ({ endpoint: %s, options: { applicationServerKey: null },
    toJSON() { return { endpoint: %s, expirationTime: null, keys: { p256dh: 'BKx', auth: 'x' } }; }, unsubscribe: async () => { sub = null; return true; } });
  PushManager.prototype.subscribe = async function () { sub = mk(); return sub; };
  PushManager.prototype.getSubscription = async function () { return sub; };
})();""" % (json.dumps(EP), json.dumps(EP))
problems = []


def until(fn, t=10.0):
    end = time.time() + t
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.1)
    return False


def run(pw, scheme, w, hgt, motion="no-preference"):
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": w, "height": hgt}, is_mobile=True, has_touch=True, device_scale_factor=2,
                         color_scheme="light" if scheme != "system" else "dark", reduced_motion=motion,
                         user_agent="Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36")
    ctx.grant_permissions(["microphone", "notifications"], origin=BASE)
    ctx.add_init_script(PUSH_STUB)
    if scheme != "dark":     # dark is the default even under a light system; light and system are chosen in Settings
        ctx.add_init_script("try { localStorage.setItem(\"luke.appearance\", %s); } catch (_) {}" % json.dumps(scheme))
    page = ctx.new_page()
    errs = []
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    tag = f"{scheme}-{w}" + ("-rm" if motion == "reduce" else "")

    def shot(name, full=False):
        time.sleep(0.5)
        page.screenshot(path=os.path.join(OUT, f"{name}-{tag}.png"), full_page=full)
        sw = page.evaluate("document.documentElement.scrollWidth")
        if sw > w:
            problems.append(f"{name}-{tag}: page {sw} px wide")

    standin.reset_prompt()
    page.goto(APP)
    page.wait_for_selector("#v-pair:not([hidden])")
    page.fill("#pairCode", "12")
    page.focus("#pairName")
    shot("1-pair")
    page.fill("#pairCode", standin.make_code(P))
    page.click("#pairBtn")
    page.wait_for_selector("#v-luke:not([hidden])", timeout=10000)
    page.fill("#sayText", "What needs me?")
    page.click("#sayBtn")
    until(lambda: standin.REPLY["text"] in page.text_content("#convo") + page.text_content("#live"), 15)
    until(lambda: "Thinking" not in (page.text_content("#actPlate") or ""), 10)
    page.evaluate("document.activeElement && document.activeElement.blur()")
    shot("2-conversation")
    page.click("#tabs button[data-tab=board]")
    page.wait_for_selector("#boardList .prow")
    page.click("#p-a1b2c3d4 .head")
    shot("3-projects")
    page.click("#p-a1b2c3d4 .q button")
    page.fill("#ansText", "Yes, make both fixes.")
    page.click("#answerPanel button:has-text('Review')")
    page.wait_for_selector("#answerPanel .exact")
    shot("4-answer-review")
    page.click("#answerPanel .sheet-head button")
    page.click("#tabs button[data-tab=sessions]")
    page.wait_for_selector("#sessList .srow")
    shot("5-sessions")
    page.click("#sessList .srow")
    page.wait_for_selector("#promptBox .pcard")
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    shot("6-session-prompt")
    page.click("#tabs button[data-tab=settings]")
    page.wait_for_selector("#v-settings:not([hidden])")
    until(lambda: page.text_content("#pushMeta") == "On", 5)
    until(lambda: page.locator("#prefRows .switch").count() == 4, 5)
    shot("7-settings")
    page.click("#unpairBtn")
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    shot("7b-settings-end")
    page.click("#unpairNo")
    # offline: every API call fails as if the PC were off; the app's own files still load
    page.route("**/phone/*", lambda r: r.abort() if "/phone/app/" not in r.request.url else r.continue_())
    page.route("**/phone/*/*", lambda r: r.abort() if "/phone/app/" not in r.request.url else r.continue_())
    page.click("#tabs button[data-tab=luke]")
    until(lambda: page.text_content("#connPlate") == "Offline", 10)
    page.evaluate("window.scrollTo(0, 0)")
    shot("8-offline")
    bad = [e for e in errs if "ERR_FAILED" not in e and "Failed to load resource" not in e]
    if bad:
        problems.append(f"{tag}: console {bad[:3]}")
    br.close()


with sync_playwright() as pw:
    for scheme in ("light", "dark"):
        for w, hgt in ((390, 844), (360, 780)):
            run(pw, scheme, w, hgt)
    run(pw, "light", 390, 844, motion="reduce")
    run(pw, "system", 390, 844)              # "System" under a dark system
print("shots in", OUT)
print("problems:", problems or "none")
