"""The README's screenshots: docs/screenshots/*.png, made from this checkout's page and phone web app with stand-in data
only (made-up projects Heron Yard, Kestrel Forge, Wren Mill, Osprey Bay, Larch Point). Nothing reaches the running Luke:
the PC page runs on eval/demo/make_demo.py's stand-in (via eval/redesign_build/shoot.py), the phone web app on
eval/webapp_build/standin.py (the real phone listener on a port of its own, everything behind it stood in).

    python eval/demo/shoot_readme.py          (the system Python: it has Playwright and Pillow)

Writes:
    docs/screenshots/main-dark.png      the window: sessions pane, a permission card, the board, the This PC bar
    docs/screenshots/main-light.png     the same moment in light mode
    docs/screenshots/settings.png       Settings with its sidebar and a search ("learn") typed in
    docs/screenshots/setup-model.png    the first-run setup wizard, Model step
    docs/screenshots/phone.png          the phone web app: the Luke tab with a card, and Projects
"""
import json
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = ROOT / "docs" / "screenshots"
TMP = HERE / "out" / "readme"
sys.path.insert(0, str(ROOT / "eval" / "redesign_build"))
sys.path.insert(0, str(ROOT / "eval" / "webapp_build"))

import shoot as S  # noqa: E402  (imports make_demo as S.D and adds Larch Point)
from PIL import Image  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

D = S.D
W, H = 1400, 860
MAX_BYTES = 400_000

# ------------------------------------------------------------------ the scene
# Larch Point is running too (shoot.py made it stalled by the usage limit, which adds a red card)
D.BOARD["larch"].update(state="running", age_s=20, stopped_by=None, live=True,
                        standing="Rewriting the parser for the new price pages; 9 of 14 sites done.")
D.BOARD["larch"].pop("stopped_by", None)
S.BASE_BOARD = json.loads(json.dumps(D.BOARD))
D.REPLIES.insert(0, ("anything", "Two things. Heron Yard asks whether to deploy to staging first or straight to production, "
                                 "and Kestrel Forge wants to run its migrations against the test database."))

_config = D.config


def config():
    c = _config()
    c["profile"] = {"file": "My Assistant Profile.md", "text": "", "address": "Robin"}   # a name, so no onboarding questions
    return c


D.config = config
_answer = D.answer
SETUP = {"on": False}


def setup_state():
    return {
        "done": False, "provider": "",
        "steps": {"profile": False, "model": False, "mic": False, "phone": False},
        "hardware": {"os": "Windows 11", "ram_gb": 32, "gpu": {"name": "Graphics card", "vram_gb": 12}},
        "claude_code": {"installed": True, "signed_in": True, "plan": "max"},
        "anthropic_api": {"key_set": False},
        "huggingface": {"token_set": False, "user": ""},
        "providers": {
            "claude_code": {"offered": True, "installed": True, "signed_in": True, "plan": "max", "ready": True},
            "openai_api": {"offered": True, "key_set": False, "models": []},
            "openai_codex": {"offered": False},
            "gemini_api": {"offered": True, "key_set": False},
            "gemini_cli": {"offered": False},
            "openai_compatible": {"offered": True, "presets": [
                {"id": "openrouter", "base_url": "https://openrouter.ai/api/v1", "needs_key": True},
                {"id": "ollama", "base_url": "http://127.0.0.1:11434/v1", "running": False},
                {"id": "lmstudio", "base_url": "http://127.0.0.1:1234/v1", "running": False}]},
        },
        "local": {"server": {"installed": False, "build": ""}, "models": [],
                  "recommended": [
                      {"id": "qwen3-8b", "repo": "standin/Qwen3-8B-GGUF", "file": "Qwen3-8B-Q4_K_M.gguf", "size_gb": 5.0,
                       "min_vram_gb": 8, "note": "good everyday replies"},
                      {"id": "qwen3-30b", "repo": "standin/Qwen3-30B-GGUF", "file": "Qwen3-30B-Q4_K_M.gguf", "size_gb": 18.6,
                       "min_vram_gb": 24, "note": "the strongest"}]},
    }


def answer(path, q, body):
    if path == "/setup/state":
        return setup_state() if SETUP["on"] else {"done": True, "provider": "claude_code", "steps": {}, "providers": {}}
    if path == "/brain/profile":
        return {"ok": True, "profile": {"address": body.get("address") or "Robin", "file": "My Assistant Profile.md"}}
    if path in ("/brain/prefs", "/brain/rules", "/brain/warm"):
        return {"ok": True}
    return _answer(path, q, body)


D.answer = answer


def save(src, name, size=None):
    """Writes docs/screenshots/<name> as an optimised PNG (palette when that keeps it under MAX_BYTES)."""
    im = Image.open(src).convert("RGB")
    if size:
        im = im.resize(size, Image.LANCZOS)
    dst = OUT / name
    im.save(dst, optimize=True)
    if dst.stat().st_size > MAX_BYTES:
        im.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(dst, optimize=True)
    print(f"{name}: {im.size[0]}x{im.size[1]}, {dst.stat().st_size // 1024} KB")


def no_stage(page):
    """The page dims everything but the permission card while one waits; for a still picture show it all."""
    page.evaluate("() => { window.stageTick = () => {}; app.classList.remove('stage-term', 'stage-ask'); }")


def pc(b, stand):
    for scheme in ("dark", "light"):
        ctx, page, errs = S.new_page(b, stand, scheme, W, H)
        page.evaluate("t => send(t)", "Is there anything I need to do?")
        page.wait_for_timeout(4500)
        page.evaluate("t => send(t)", "What is Kestrel Forge doing?")
        page.wait_for_timeout(4500)
        S.permission(page)
        page.wait_for_timeout(1200)
        no_stage(page)
        page.mouse.move(W - 5, 5)
        page.wait_for_timeout(600)
        page.screenshot(path=str(TMP / f"main-{scheme}.png"))
        if scheme == "light":
            page.evaluate("() => { closeAlerts(); openDrawer(true); }")
            page.wait_for_timeout(700)
            page.evaluate("() => { const s = document.getElementById('setSearch'); if (s) { s.focus(); } }")
            page.keyboard.type("learn")
            page.wait_for_timeout(700)
            page.screenshot(path=str(TMP / "settings.png"))
        print(scheme, "page errors:", errs[:4] or "none")
        ctx.close()


def wizard(b, stand):
    SETUP["on"] = True
    D.config = lambda: dict(_config(), profile={"file": "", "text": "", "address": ""})
    errs = []
    origin, route, ws_route, _ = stand
    S.reset()
    ctx = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=1, color_scheme="dark", service_workers="block")
    ctx.add_init_script(S.INIT.replace("brain:true}", "brain:true, appearance:'dark'}"))
    ctx.route("**/*", route)
    ctx.route_web_socket(re.compile(".*"), ws_route)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(origin + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof WIZ === 'object' && WIZ.open", timeout=30000)
    page.wait_for_timeout(800)
    page.fill("#wz-name", "Robin")
    page.click("#wzNext")
    page.wait_for_function("() => WIZ.step === 'model'")
    page.click("[data-choice=claude_code]")
    page.wait_for_timeout(1200)
    page.mouse.move(W - 5, H - 5)
    page.screenshot(path=str(TMP / "setup-model.png"))
    print("wizard page errors:", errs[:4] or "none")
    ctx.close()
    SETUP["on"] = False
    D.config = config


def phone(b):
    import standin
    port = 18771
    P = standin.start(port)
    import luke_remote
    luke_remote.AWAY_FILE = Path(standin.TMP) / "luke_away.json"
    LONG = "npm run build && npm run smoke -- --target staging"
    perm = {"kind": "permission", "title": "Bash command", "question": "", "command": LONG, "detail": [], "sig": "sig-perm",
            "sure": True, "options": [{"n": 1, "label": "Yes"}, {"n": 2, "label": "Yes, and don't ask again"},
                                      {"n": 3, "label": "No, and tell Claude what to do differently"}]}
    hy = {"id": "host:hy1", "name": "Heron Yard", "folder": "Heron Yard", "state": "prompt", "hosted": True, "conv": "b7",
          "since_s": 10, "prompt": perm, "project_id": "b7c8d9e0", "questions": []}
    P.phone_sessions = lambda: [dict(hy)]
    standin.ROWS[1].update(state="running", standing="Deploying to staging.")
    standin.ROWS.append({"id": "aa11bb22", "sid": "aa", "name": "Wren Mill", "folder": standin.F + "\\Wren Mill", "state": "done",
                         "wait": "", "wait_sure": False, "wants": "", "age_s": 900, "wait_s": 0, "purpose": "CSV importer.",
                         "standing": "Finished the importer; all 48 tests pass.", "questions": [], "ask_id": "", "linked": False,
                         "finished": None})
    standin.ROWS.append({"id": "cc33dd44", "sid": "cc", "name": "Osprey Bay", "folder": standin.F + "\\Osprey Bay", "state": "idle",
                         "wait": "", "wait_sure": False, "wants": "", "age_s": 9000, "wait_s": 0, "purpose": "Documentation site.",
                         "standing": "Paused before the first chapter.", "questions": [], "ask_id": "", "linked": False, "finished": None})
    P._PAGE_PREFS["claudeModel"] = "sonnet"
    app = f"http://127.0.0.1:{port}/phone/app/"
    ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=1,
                        user_agent="Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36")

    def guard(r):
        u = r.request.url
        return r.continue_() if u.startswith(f"http://127.0.0.1:{port}/") or u.startswith("data:") else r.abort()
    ctx.route("**/*", guard)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(app)
    page.wait_for_selector("#v-pair:not([hidden])")
    code = P.make_code()["code"]
    if page.locator("#pairCode input").count():
        page.click("#pairCode input >> nth=0")
        page.keyboard.type(code)
    else:
        page.fill("#pairCode", code)
    page.click("#pairBtn")
    page.wait_for_selector("#v-luke:not([hidden])", timeout=10000)
    P.add_feed({"kind": "you", "text": "What needs me?", "via": "phone"}, phone=True)
    P.add_feed({"kind": "luke", "text": "Kestrel Forge asks whether you approve its two fixes, and Heron Yard wants to "
                                        "build and run the smoke checks on staging.", "turn": "t1"}, phone=True)
    P.add_feed({"kind": "you", "text": "Did Wren Mill finish?", "via": "phone"}, phone=True)
    P.add_feed({"kind": "luke", "text": "Yes. Wren Mill finished the importer and all 48 tests pass.", "turn": "t2"}, phone=True)
    P._BOARD["t"] = 0
    time.sleep(6)
    page.evaluate("localStorage.setItem('luke.appearance','dark'); window.lukeAppearance && window.lukeAppearance('dark')")

    def tab(t):
        page.evaluate(f"document.querySelector('#tabs button[data-tab={t}]').click()")
    tab("luke")
    page.wait_for_timeout(2000)
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_timeout(800)
    page.screenshot(path=str(TMP / "phone-luke.png"))
    tab("board")
    page.wait_for_timeout(1500)
    page.evaluate("window.scrollTo(0, 0)")
    page.click("#p-a1b2c3d4 .head")
    page.wait_for_timeout(900)
    page.screenshot(path=str(TMP / "phone-projects.png"))
    print("phone page errors:", errs[:4] or "none")
    ctx.close()


def phone_pair():
    a, c = Image.open(TMP / "phone-luke.png").convert("RGB"), Image.open(TMP / "phone-projects.png").convert("RGB")
    gap, pad = 32, 24
    bg = (24, 24, 27)
    im = Image.new("RGB", (a.width + c.width + gap + 2 * pad, max(a.height, c.height) + 2 * pad), bg)
    im.paste(a, (pad, pad))
    im.paste(c, (pad + a.width + gap, pad))
    im.save(TMP / "phone.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    TMP.mkdir(parents=True, exist_ok=True)
    stand = S.stand_in()
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge", headless=True)
        pc(b, stand)
        wizard(b, stand)
        phone(b)
        b.close()
    stand[3].shutdown()
    phone_pair()
    for n in ("main-dark.png", "main-light.png", "settings.png", "setup-model.png", "phone.png"):
        save(TMP / n, n)
    print("blocked requests:", D.blocked[:6] or "none")
    print("unknown routes:", sorted(D.unknown) or "none")


if __name__ == "__main__":
    os.chdir(ROOT)
    main()
