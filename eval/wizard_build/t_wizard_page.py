"""First-run setup wizard and Settings > Model (2026-12-18): the page in a headless Edge, against the running Luke for
the page's ordinary routes, with every /setup/* route answered by a scripted stand-in (nothing is installed, signed
in, stored or downloaded), the profile save, the phone routes and /transcribe stubbed, the terminal WebSocket and
BroadcastChannel removed. Edge's fake microphone feeds the level check.

    LUKE_PAGE_FILE=<a built index.html>  python t_wizard_page.py      (system Python, which has Playwright)

Without LUKE_PAGE_FILE the page of this checkout (interface/ui/index.html) is used. Screenshots of every step in both
schemes go to shots/ (git-ignored).
"""
import json
import os
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("LUKE_PAGE_FILE", str(ROOT / "interface" / "ui" / "index.html"))
from page_file import use_page_file  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
L = "http://127.0.0.1:8750"
SHOTS = HERE / "shots"
SHOTS.mkdir(exist_ok=True)
ok = bad = 0
SECRET = "sk-ant-api03-THIS-IS-A-STAND-IN-KEY-0123456789abcdefghij"


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


def fresh_state(done=False):
    return {
        "done": done, "provider": "",
        "steps": {"profile": False, "model": False, "mic": False, "phone": False},
        "hardware": {"os": "Windows 11", "ram_gb": 32, "gpu": {"name": "Stand-in GPU", "vram_gb": 12}},
        "claude_code": {"installed": False, "signed_in": False, "plan": ""},
        "anthropic_api": {"key_set": False},
        "huggingface": {"token_set": False, "user": ""},
        "providers": {
            "openai_api": {"offered": True, "key_set": False, "models": []},
            "openai_codex": {"offered": False},
            "gemini_api": {"offered": True, "key_set": False},
            "gemini_cli": {"offered": True, "installed": True, "signed_in": False},
            "openai_compatible": {"offered": True, "presets": [
                {"id": "openrouter", "base_url": "https://openrouter.ai/api/v1", "needs_key": True},
                {"id": "ollama", "base_url": "http://127.0.0.1:11434/v1", "running": True},
                {"id": "lmstudio", "base_url": "http://127.0.0.1:1234/v1", "running": False}]},
        },
        "local": {"server": {"installed": False, "build": ""}, "models": [],
                  "recommended": [
                      {"id": "small-7b", "repo": "standin/small-7b-GGUF", "file": "small-7b-Q4_K_M.gguf", "size_gb": 4.4, "min_vram_gb": 6, "note": "quick replies"},
                      {"id": "big-70b", "repo": "standin/big-70b-GGUF", "file": "big-70b-Q4_K_M.gguf", "size_gb": 40, "min_vram_gb": 48, "note": "the strongest"}]},
    }


class Stand:
    def __init__(self, done=False, missing=False):
        self.st = fresh_state(done)
        self.missing = missing
        self.posts = []
        self.jobs = {}
        self.n = 0
        self.login_polls = 0
        self.login_started = False
        self.fail_next_download = True
        self.profile = []
        self.paired = False
        self.transcribed = 0

    def job(self, kind, fail=False):
        self.n += 1
        jid = f"j{self.n}"
        self.jobs[jid] = {"kind": kind, "polls": 0, "fail": fail}
        return jid

    def route(self, rt):
        u, m = rt.request.url, rt.request.method
        path = u.split("?")[0][len(L):]
        body = {}
        if m == "POST":
            try:
                body = json.loads(rt.request.post_data or "{}")
            except Exception:  # noqa: BLE001
                body = {}
        j = lambda d, s=200: rt.fulfill(status=s, content_type="application/json", body=json.dumps(d))  # noqa: E731
        if path == "/config":
            r = rt.fetch()
            d = r.json()
            d["profile"] = {"file": "", "text": "", "address": ""}
            return rt.fulfill(response=r, body=json.dumps(d), content_type="application/json")
        if path.startswith("/setup/"):
            if self.missing:
                return rt.fulfill(status=404, content_type="text/plain", body="not found")
            if m == "POST":
                self.posts.append((path, body))
            return self.setup(path, u, body, j)
        if path == "/brain/profile" and m == "POST":
            self.profile.append(body.get("address"))
            return j({"ok": True, "profile": {"address": body.get("address"), "file": "My Assistant Profile.md"}})
        if path == "/phonelink/state":
            last = {"name": "Stand-in phone", "t": time.time()} if self.paired else None
            return j({"up": True, "devices": [{"name": "Stand-in phone", "device_id": "d1"}] if self.paired else [],
                      "pair": {"active": False, "last": last}, "push": {"content": "full", "configured": False}})
        if path == "/phonelink/code":
            self.paired = True                       # the next look finds the phone paired
            return j({"ok": True, "code": "123456", "expires_in": 300})
        if path.startswith("/phonelink/"):
            return j({"ok": True})
        if path == "/transcribe":
            self.transcribed += 1
            return j({"text": "Luke, what's on my plate today?"})
        if path == "/channels":
            return j({"channels": []})
        if any(x in u for x in ("/chat/completions", "/speak", "/term/open", "/term/answer", "/term/send", "/term/close",
                                "/session_start", "/session_send", "/term/notify", "/brain/act", "/brain/warm", "/wake_listen", "/model",
                                "/brain/care/claim")):          # 1.3.1: never claim the real install's care card
            return j({})
        return rt.fallback()

    def setup(self, path, url, body, j):
        st = self.st
        if path == "/setup/state":
            if self.login_started and not st["claude_code"]["signed_in"]:
                self.login_polls += 1
                if self.login_polls >= 2:
                    st["claude_code"].update(signed_in=True, plan="max")
            return j(st)
        if path == "/setup/job":
            jid = url.split("id=")[-1]
            jb = self.jobs.get(jid)
            if not jb:
                return j({"ok": False, "error": "no such job"}, 404)
            jb["polls"] += 1
            tot = 5 * 2**30
            if jb["polls"] < 3:
                return j({"state": "running", "done_bytes": jb["polls"] * 2**30, "total_bytes": tot if jb["kind"] != "install" else 0})
            if jb["fail"]:
                return j({"state": "error", "done_bytes": 2 * 2**30, "total_bytes": tot, "error": "the connection dropped"})
            if jb["kind"] == "install":
                st["claude_code"]["installed"] = True
            elif jb["kind"] == "server":
                st["local"]["server"] = {"installed": True, "build": "b9999"}
            elif jb["kind"] == "model":
                rep, fil = jb["what"]
                mid = fil.replace(".gguf", "").replace("-Q4_K_M", "")
                st["local"]["models"].append({"id": mid, "repo": rep, "file": fil, "size_gb": 4.4, "ready": True, "downloading": False})
            return j({"state": "done", "done_bytes": tot, "total_bytes": tot})
        if path == "/setup/claude/install":
            return j({"ok": True, "job": self.job("install")})
        if path == "/setup/claude/login":
            self.login_started = True
            return j({"ok": True})
        if path == "/setup/anthropic/key":
            k = body.get("key", "")
            if k != SECRET:
                return j({"ok": False, "error": "Anthropic said the key is not valid"})
            st["anthropic_api"]["key_set"] = True
            return j({"ok": True})
        if path == "/setup/anthropic/forget":
            st["anthropic_api"]["key_set"] = False
            return j({"ok": True})
        if path == "/setup/key":
            p = body.get("provider")
            st["providers"][p]["key_set"] = True
            st["providers"][p]["models"] = [{"id": "gpt-standin-1", "name": "GPT stand-in 1"}, {"id": "gpt-standin-mini", "name": "GPT stand-in mini"}]
            return j({"ok": True, "models": st["providers"][p]["models"]})
        if path == "/setup/hf/token":
            st["huggingface"] = {"token_set": True, "user": "standin-user"}
            return j({"ok": True, "user": "standin-user"})
        if path == "/setup/local/server":
            return j({"ok": True, "job": self.job("server")})
        if path == "/setup/local/download":
            jid = self.job("model", fail=self.fail_next_download)
            self.fail_next_download = False
            self.jobs[jid]["what"] = (body.get("repo"), body.get("file"))
            return j({"ok": True, "job": jid})
        if path == "/setup/local/scan":
            return j({"ok": True, "models": [
                {"path": "D:\\Models\\mid-13b.Q5_K_M.gguf", "name": "mid-13b", "size_gb": 9.2, "format": "gguf", "quant": "Q5_K_M", "params": "13B", "fits": True},
                {"path": "D:\\Models\\huge-120b.Q4_0.gguf", "name": "huge-120b", "size_gb": 66, "format": "gguf", "quant": "Q4_0", "params": "120B", "fits": False}]})
        if path == "/setup/provider":
            p = body.get("provider")
            st["provider"] = p
            if p == "local":
                st["local"]["local_model"] = body.get("local_model", "")
                st["local"]["local_path"] = body.get("local_path", "")
            if body.get("model"):
                st["providers"][p]["model"] = body["model"]
            return j({"ok": True})
        if path == "/setup/done":
            st["done"] = True
            return j({"ok": True})
        if path == "/setup/reset":
            st["done"] = False
            return j({"ok": True})
        return j({"ok": False, "error": "not offered"}, 404)          # e.g. /setup/claude/logout


INIT = """
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
window.WebSocket = class { constructor() { this.readyState = 3; } send() {} close() {} addEventListener() {} };
try { if (!localStorage.getItem('luke.settings')) localStorage.setItem('luke.settings', JSON.stringify({voiceOn:false, micOn:false, v:4})); } catch (e) {}
window.__opened = []; window.open = (u) => { window.__opened.push(String(u)); return null; };
"""


def shot(page, name):
    for scheme in ("dark", "light"):
        page.evaluate(f"() => {{ document.documentElement.setAttribute('data-theme', '{scheme}'); try{{ schemeChanged(); }}catch(e){{}} }}")
        page.wait_for_timeout(120)
        page.screenshot(path=str(SHOTS / f"{scheme}-{name}.png"))
    page.evaluate("() => { document.documentElement.setAttribute('data-theme', 'dark'); try{ schemeChanged(); }catch(e){} }")


def new_page(b, stand, reduced=False, init=""):
    ctx = b.new_context(viewport={"width": 1280, "height": 860}, reduced_motion="reduce" if reduced else "no-preference",
                        permissions=["microphone"])
    use_page_file(ctx)
    ctx.add_init_script(INIT + init)
    ctx.route("**/*", stand.route)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    # the browser logs every 404 it receives; the ones on /setup/ are deliberate here (no logout route, an older server)
    page.on("console", lambda m: errs.append("console: " + m.text + " " + str((m.location or {}).get("url", "")))
            if m.type == "error" and "favicon" not in m.text and "/setup/" not in str((m.location or {}).get("url", "")) else None)
    page.goto(L + "/", wait_until="load")
    return ctx, page, errs


def vis(page, sel):
    return page.evaluate(f"() => {{ const e = document.querySelector({json.dumps(sel)}); return !!e && e.getClientRects().length > 0 && !e.closest('[hidden]'); }}")


def txt(page, sel):
    return page.evaluate(f"() => {{ const e = document.querySelector({json.dumps(sel)}); return e ? e.textContent : ''; }}")


def step(page):
    return page.evaluate("() => WIZ.step")


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True,
                           args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
    S1 = Stand(done=False)
    ctx, page, errs = new_page(b, S1)
    page.wait_for_function("() => typeof WIZ === 'object' && WIZ.open", timeout=60000)
    page.wait_for_timeout(300)

    # ---- 1. Hello
    check(vis(page, "#wizard") and page.evaluate("() => document.getElementById('app').inert"), "done:false -> the wizard is up and the page behind it is inert")
    check(page.evaluate("() => ONB.step") == "name" and "What should I call you?" not in txt(page, "#log"),
          "the chat-style questions are not asked (the wizard's Hello step takes the name)")
    check(step(page) == "hello" and not vis(page, "#wzSkip") and not vis(page, "#wzBack"), "Hello: no Skip, no Back")
    check(page.evaluate("() => document.activeElement && document.activeElement.id") == "wzHelloH", "focus starts on the step's heading")
    check(page.evaluate("() => document.querySelectorAll('#wzDots li').length") == 5
          and "Step 1 of 5: Hello" in txt(page, "#wzDots"), "five progress dots, read as 'Step 1 of 5: Hello'")
    page.wait_for_timeout(300)
    shot(page, "1-hello")
    page.fill("#wz-name", "what is this?")
    page.click("#wzNext")
    page.wait_for_timeout(200)
    check(step(page) == "hello" and "doesn’t look like a name" in txt(page, "#wz-nameNote"), "a question is not a name: stays, says why under the field")
    # voice: the onboarding answers by voice go into the form
    page.evaluate("async () => { await localCommand('call me robin') }")
    page.wait_for_timeout(200)
    check(page.input_value("#wz-name") == "Robin" and "Nice to meet you, Robin" in txt(page, "#wzSaid"), "by voice: 'call me robin' fills the name")
    page.evaluate("async () => { await localCommand('just a hello please') }")
    check(page.evaluate("() => document.querySelector('input[name=wz-greet]:checked').value") == "hello", "by voice: 'just a hello' picks the greeting")
    page.keyboard.press("Tab")
    page.click("#wzNext")
    page.wait_for_function("() => WIZ.step === 'model'")
    check("Robin" in S1.profile and page.evaluate("() => S.greeting") == "hello", f"Continue: the name saved through /brain/profile ({S1.profile}), the greeting kept")

    # ---- 2. Model
    groups = page.evaluate("() => [...document.querySelectorAll('#wzGroups .wzgh')].map(h => h.textContent)")
    # changed on purpose (2026-12-19, setup help): the first group is named for what it is; "Recommended for you" moves
    # to whichever card suits this PC (eval/setuphelp_build/t_setup_help.py tests that marker)
    check(groups == ["Claude subscription", "Other AI services", "On this PC"], f"three groups, the Claude plan first ({groups})")
    cards = page.evaluate("() => [...document.querySelectorAll('#wzGroups .wzcard')].map(c => c.dataset.choice)")
    check(cards == ["claude_code", "anthropic", "openai", "gemini", "openrouter", "local", "localserver"], f"the offered choices ({cards})")
    costs = page.evaluate("() => [...document.querySelectorAll('#wzGroups .wzcost')].map(c => c.textContent)")
    check(all(costs) and "limits" in costs[0] and "per use" in costs[1] and "12 GB" in costs[5], f"each card says its cost ({costs[:2]}, {costs[5]})")
    check(vis(page, "#wzBrainNote") and "still Claude Code sessions" in txt(page, "#wzBrainNote"), "the note that other models replace his brain, once")
    # changed on purpose (2026-12-19, setup help): with Claude Code missing and a 12 GB card that fits small-7b, the
    # smart default is the recommended local model; the Claude account is then chosen by hand
    check(page.evaluate("() => document.querySelector('[data-choice=local]').getAttribute('aria-checked')") == "true",
          "smart default: the recommended choice (a model on this PC) is chosen")
    page.click("[data-choice=claude_code]")
    check(vis(page, "#wzClaudeInstall") and not vis(page, "#wzClaudeLogin"), "Claude Code missing: Install, no Sign In yet")
    shot(page, "2-model-claude")
    page.click("#wzNext")
    # changed on purpose (1.3.1, C13): with Claude Code missing the note said "Sign in first" beside an Install button
    check(step(page) == "model" and "Install Claude Code first" in txt(page, "#wzModelNote"), "Continue before installing: stays and says why")
    page.click("#wzClaudeInstall")
    page.wait_for_function("() => !document.getElementById('wzClaudeProg').hidden")
    check(page.evaluate("() => document.getElementById('wzClaudeProg').classList.contains('unknown')"), "install progress shows (size unknown: a moving bar)")
    page.wait_for_function("() => !document.getElementById('wzClaudeLogin').hidden", timeout=30000)
    check(("/setup/claude/install", {}) in S1.posts, "Install Claude Code posted /setup/claude/install")
    page.click("#wzClaudeLogin")
    page.wait_for_function("() => /Signed in/.test(document.getElementById('wzClaudeState').textContent)", timeout=30000)
    check("Max plan" in txt(page, "#wzClaudeState"), f"Sign In -> polls /setup/state until signed in ({txt(page, '#wzClaudeState')!r})")
    shot(page, "2-model-claude-signed-in")

    # the API key path
    page.click("[data-choice=anthropic]")
    check(vis(page, "#wzSvcKey") and page.get_attribute("#wz-key", "type") == "password", "API key: a password field")
    page.click("#wzKeyOpen")
    check(page.evaluate("() => window.__opened") == ["https://console.anthropic.com/settings/keys"], "Open the Key Page opens the console's key page")
    page.fill("#wz-key", "abc")
    page.locator("#wz-key").blur()
    check("starts with “sk-ant-”" in txt(page, "#wz-keyNote") or "too short" in txt(page, "#wz-keyNote"), f"inline check as the field is left ({txt(page, '#wz-keyNote')!r})")
    page.fill("#wz-key", "sk-ant-api03-wrong-but-long-enough-0123456789abcdef")
    page.click("#wzSvcSave")
    page.wait_for_function("() => /refused/.test(document.getElementById('wzSvcNote').textContent)")
    check("not valid" in txt(page, "#wzSvcNote"), "a bad key: the server's reason is shown")
    page.fill("#wz-key", SECRET)
    shot(page, "2-model-key")
    page.click("#wzSvcSave")
    page.wait_for_function("() => /saved/.test(document.getElementById('wzSvcNote').textContent)")
    check(page.input_value("#wz-key") == "" and SECRET not in page.content(), "a good key: saved, the field cleared, the key nowhere in the page")

    # ChatGPT (key only here) and Gemini (two ways)
    page.click("[data-choice=openai]")
    check(not vis(page, "#wzSvcWays") and "OpenAI" in txt(page, "#wzSvcState"), "ChatGPT with only a key offered: no sign-in choice shown")
    page.click("[data-choice=gemini]")
    ways = page.evaluate("() => [...document.querySelectorAll('#wzSvcWays span')].map(s => s.textContent)")
    check(ways == ["Sign in with Google", "Use an API key"] and vis(page, "#wzSvcLogin"), f"Gemini: both ways the state lists ({ways})")
    page.click("[data-choice=localserver]")
    check(page.input_value("#wz-url") == "http://127.0.0.1:11434/v1" and "Ollama is running" in txt(page, "#wzSvcState"),
          "Ollama / LM Studio: the running server's address prefilled")
    shot(page, "2-model-ollama")

    # a model on this PC
    page.click("[data-choice=local]")
    check("Stand-in GPU, 12 GB" in txt(page, "#wzHw"), "local: the hardware is shown")
    fits = page.evaluate("() => [...document.querySelectorAll('#wzModels .fit')].map(f => f.textContent)")
    check(fits[0] == "Fits this PC" and "Too big" in fits[1] and "48 GB" in fits[1], f"recommended models marked fit / too big ({fits})")
    check("model server" in txt(page, "#wzDlCost") and "4.4 GB" in txt(page, "#wzDownload"), "the download says its size and that the server comes too")
    page.click("#wzDownload")
    page.wait_for_function("() => /stopped/.test(document.getElementById('wzDlNote').textContent)", timeout=20000)
    check(page.evaluate("() => document.getElementById('wzSrvProg').classList.contains('done') && document.getElementById('wzDlProg').classList.contains('failed')"),
          "server downloaded first; a failed model download shows a red bar and a way to retry")
    shot(page, "2-model-local-failed")
    page.click("#wzDownload")
    page.wait_for_function("() => /Downloaded/.test(document.getElementById('wzDlNote').textContent)", timeout=20000)
    check(page.evaluate("() => WIZ.localPick && WIZ.localPick.ready") and "Downloaded" in txt(page, "#wzModels"), "retry: downloaded and marked")
    page.click("#wzFolder summary")
    sugg = page.evaluate("() => [...document.querySelectorAll('#wzSugg button')].map(b => b.textContent)")
    check(any("ollama" in s for s in sugg) and any("lmstudio" in s for s in sugg) and any("Downloads" in s for s in sugg), f"common model folders suggested ({sugg})")
    page.fill("#wz-path", "Models")
    page.click("#wzScan")
    check("drive" in txt(page, "#wz-pathNote"), "a relative folder is refused before scanning")
    page.fill("#wz-path", "D:\\Models")
    page.click("#wzScan")
    page.wait_for_function("() => document.querySelectorAll('#wzFound .wzm').length === 2")
    found = txt(page, "#wzFound")
    check("Q5_K_M" in found and "13B" in found and "Too big" in found, "scan: models listed with size, quantisation and fit")
    page.click("#wzFound .wzm")
    check(page.evaluate("() => WIZ.localPick.path") == "D:\\Models\\mid-13b.Q5_K_M.gguf", "a found model can be chosen")
    page.click("#wzHfTok summary")
    page.fill("#wz-hf", "hf_standintoken123456")
    page.click("#wzHfSave")
    page.wait_for_function("() => /standin-user/.test(document.getElementById('wz-hfNote').textContent)")
    check(page.input_value("#wz-hf") == "", "Hugging Face token: checked, saved, field cleared")
    shot(page, "2-model-local")

    # skip and back
    page.click("#wzSkip")
    check(step(page) == "mic" and not any(p == "/setup/provider" for p, _ in S1.posts), "Skip moves on and applies nothing")
    page.click("#wzBack")
    check(step(page) == "model", "Back returns to the model step")
    page.click("[data-choice=claude_code]")
    page.click("#wzNext")
    page.wait_for_function("() => WIZ.step === 'mic'")
    check(("/setup/provider", {"provider": "claude_code"}) in S1.posts, "Continue with the Claude account posts /setup/provider")

    # ---- 3. Microphone
    shot(page, "3-mic")
    page.click("#wzMicStart")
    page.wait_for_function("() => !document.getElementById('wzMeter').hidden", timeout=30000)
    page.wait_for_function("() => +document.getElementById('wzMeter').getAttribute('aria-valuenow') > 0 || WIZ.peak > 0", timeout=10000)
    check(page.evaluate("() => WIZ.peak") > 0, f"the fake microphone moves the meter (peak {page.evaluate('() => WIZ.peak'):.4f})")
    page.click("#wzMicSay")
    page.wait_for_function("() => /heard/i.test(document.getElementById('wzMicState').textContent) && !WIZ.rec", timeout=30000)
    check(S1.transcribed == 1 and "came through clearly" in txt(page, "#wzMicState"), "the test phrase: recorded ~4 s, sent to /transcribe, judged")
    shot(page, "3-mic-heard")
    page.click("#wzNext")
    check(page.evaluate("() => WIZ.mic") is False and page.evaluate("() => micCtx") is None, "leaving the step closes the microphone (hands-free was off)")

    # ---- 4. Phone
    page.wait_for_function("() => WIZ.step === 'phone'")
    page.click("#wzPair")
    page.wait_for_function("() => !document.getElementById('wzCode').hidden")
    check("123 456" in txt(page, "#wzCode"), "Pair a Phone shows the code")
    shot(page, "4-phone")
    page.wait_for_function("() => /Paired/.test(document.getElementById('wzPhoneState').textContent)", timeout=10000)
    check("Stand-in phone" in txt(page, "#wzPhoneState"), "pairing is noticed")
    page.click("#wzNext")

    # ---- 5. Done
    page.wait_for_function("() => WIZ.step === 'done'")
    summ = txt(page, "#wzSummary")
    check(all(x in summ for x in ("Robin", "Claude account", "Max", "microphone checked", "Stand-in phone")), f"one-line summary ({summ!r})")
    check(page.inner_text("#wzNext") == "Start Using Luke" and not vis(page, "#wzSkip"), "Done: Start Using Luke, no Skip")
    shot(page, "5-done")
    page.click("#wzNext")
    page.wait_for_function("() => !WIZ.open")
    check(("/setup/done", {}) in S1.posts and not page.evaluate("() => document.getElementById('app').inert"), "Start posts /setup/done; the page is usable")

    # ---- Settings > Model
    page.evaluate("() => openDrawer(true)")
    page.wait_for_timeout(400)
    page.evaluate("() => document.querySelector('[data-sec=secModel]').click()")
    page.wait_for_timeout(400)
    check(txt(page, "[data-sec=secModel]") == "Model" and txt(page, "#gh4") == "Model", "the section and its sidebar entry are called Model")
    rows = lambda: page.evaluate("() => ({prov: document.getElementById('s-provider').value, claude: document.getElementById('claudeSet').style.display !== 'none',"  # noqa: E731
                                 " svc: !document.getElementById('svcModelRow').hidden, lmodel: !document.getElementById('localModelRow').hidden,"
                                 " temp: !document.getElementById('s-temp').closest('.set').hidden, server: !document.getElementById('localServerRow').hidden,"
                                 " status: document.getElementById('provText').textContent, btns: [...document.querySelectorAll('#provBtns button')].map(b => b.textContent)})")
    r = rows()
    check(r["prov"] == "claude_code" and r["claude"] and not r["svc"] and not r["lmodel"] and not r["temp"] and "Max plan" in r["status"] and r["btns"] == ["Sign Out"],
          f"Claude account: model, reasoning, share and the sign-in status; no local rows ({r})")
    shot(page, "6-settings-claude")
    page.click("#provBtns button")
    page.wait_for_timeout(300)
    check("claude auth logout" in txt(page, "#provNote"), "Sign Out with no server route: says how")
    opts = page.evaluate("() => [...document.getElementById('s-provider').options].map(o => o.value)")
    check(opts == ["claude_code", "anthropic_api", "openai_api", "gemini_cli", "gemini_api", "openai_compatible", "local"], f"the picker lists what the server offers ({opts})")
    page.select_option("#s-provider", "anthropic_api")
    page.wait_for_function("() => document.getElementById('provText').textContent.includes('key is saved')")
    r = rows()
    check(r["claude"] and "Forget Key" in r["btns"] and "per use" in txt(page, "#providerFoot"), f"API key: Claude rows, key status, Forget Key, the cost ({r['btns']})")
    shot(page, "6-settings-apikey")
    page.click("#provBtns button.danger")
    check("Press Again" in txt(page, "#provBtns button.danger") and S1.st["anthropic_api"]["key_set"], "Forget Key asks once")
    page.click("#provBtns button.danger")
    page.wait_for_function("() => document.getElementById('provText').textContent.includes('No key')")
    check(("/setup/anthropic/forget", {}) in S1.posts, "…then forgets it")
    # a provider not set up yet opens its setup as a sheet
    page.select_option("#s-provider", "openai_api")
    page.wait_for_function("() => WIZ.open && WIZ.sheet === 'openai_api'")
    check(vis(page, "#wzSvcKey") and not vis(page, "#wzGroups") and page.inner_text("#wzNext") == "Use This Key", "not set up: its key panel opens as a sheet")
    shot(page, "7-sheet-openai")
    page.fill("#wz-key", "sk-standin-openai-0123456789abcdefghij")
    page.click("#wzSvcSave")
    page.wait_for_function("() => !document.getElementById('wzSvcModelF').hidden")
    page.select_option("#wz-svcmodel", "gpt-standin-mini")
    page.click("#wzNext")
    page.wait_for_function("() => !WIZ.open")
    check(("/setup/provider", {"provider": "openai_api", "model": "gpt-standin-mini"}) in S1.posts, "Use This Key: provider and model posted")
    page.evaluate("() => openDrawer(true)")
    page.wait_for_function("() => document.getElementById('s-provider').value === 'openai_api' && !document.getElementById('svcModelRow').hidden")
    r = rows()
    check(not r["claude"] and r["svc"] and page.input_value("#s-svcmodel") == "gpt-standin-mini" and "Forget Key" in r["btns"],
          f"ChatGPT key: the model list from the service, key status, Forget Key ({r})")
    shot(page, "6-settings-openai")
    # by voice: "switch to the local model" -> read back -> yes
    page.evaluate("async () => { await brainVerb({verb:'set', args:['provider','local']}, '', {barge:false}, false); }")
    last = page.evaluate("() => [...document.querySelectorAll('#log .msg')].slice(-1)[0].textContent")
    check("Switch to the model on this PC?" in last and S1.st["provider"] == "openai_api", f"voice 'set provider local' is read back first ({last[-90:]!r})")
    page.evaluate("async () => { const pd = pendingDo; pendingDo = null; await doNow(pd, 'Yes.'); }")
    page.wait_for_function("() => document.getElementById('s-provider').value === 'local'")
    r = rows()
    check(S1.st["provider"] == "local" and r["lmodel"] and r["temp"] and r["server"] and not r["claude"], f"…after the yes: local, with model, temperature, ceiling and server rows ({r})")
    check("b9999" in txt(page, "#localServerText"), "server status shown")
    shot(page, "6-settings-local")
    page.click("#localMore")
    page.wait_for_function("() => WIZ.open && WIZ.sheet === 'local'")
    check(vis(page, "#wzModels") and page.inner_text("#wzNext") == "Use This Model", "Download Another… opens the local step as a sheet")
    page.keyboard.press("Escape")
    page.wait_for_function("() => !WIZ.open")
    page.evaluate("() => openDrawer(true)")
    page.wait_for_timeout(300)
    page.click("#setupAgain")
    page.wait_for_function("() => WIZ.open && WIZ.step === 'hello' && !WIZ.sheet")
    check(("/setup/reset", {}) in S1.posts and page.input_value("#wz-name") == "Robin", "Run Setup Again: /setup/reset, the wizard from Hello, the name kept")
    check(not errs, f"no page or console errors ({errs[:3]})")
    ctx.close()

    # ---- reduced motion
    S2 = Stand(done=False)
    ctx, page, errs = new_page(b, S2, reduced=True)
    page.wait_for_function("() => typeof WIZ === 'object' && WIZ.open", timeout=60000)
    page.fill("#wz-name", "Robin")
    page.click("#wzNext")
    page.wait_for_function("() => WIZ.step === 'model'")
    anim = page.evaluate("() => getComputedStyle(document.querySelector('.wzstep.on')).animationName")
    drawn = page.evaluate("() => { WIZ.step='hello'; const c=document.getElementById('wzLine'); return c.width > 0; }")
    check(anim == "none" and not page.evaluate("() => document.getElementById('wizard').classList.contains('enter')") and drawn and page.evaluate("() => WIZ.lineRaf") == 0,
          f"reduced motion: no step animation, no entrance, the line drawn once and still ({anim})")
    check(not errs, f"no errors under reduced motion ({errs[:2]})")
    ctx.close()

    # ---- an install that is already set up
    S3 = Stand(done=True)
    ctx, page, errs = new_page(b, S3)
    page.wait_for_function("() => typeof WIZ === 'object' && WIZ.avail !== null", timeout=60000)
    page.wait_for_timeout(800)
    check(not page.evaluate("() => WIZ.open") and page.evaluate("() => document.getElementById('wizard').hidden"), "done:true -> no wizard")
    check(page.evaluate("() => ONB.step") == "", "…and no chat-style questions either")
    ctx.close()

    # ---- an older server with no /setup routes: the page as before
    S4 = Stand(missing=True)
    ctx, page, errs = new_page(b, S4)
    page.wait_for_function("() => typeof WIZ === 'object' && WIZ.avail === false", timeout=60000)
    page.wait_for_timeout(1500)
    check(page.evaluate("() => document.getElementById('wizard').hidden") and page.evaluate("() => document.getElementById('providerSet').hidden")
          and page.evaluate("() => document.getElementById('setupAgainWrap').hidden"), "no /setup: no wizard, no provider picker, no Run Setup Again")
    claude_rows = page.evaluate("() => document.getElementById('claudeSet').style.display")
    check(claude_rows == "" and page.evaluate("() => document.getElementById('s-max').closest('.set').hidden") == page.evaluate("() => inClaude()"),
          "no /setup: the Claude rows as before, the local rows follow Claude mode as before")
    on = page.evaluate("() => ONB.step")
    check(on == "name" or not page.evaluate("() => modelUp"), f"no /setup: the chat-style first-run question is the fallback (ONB.step={on!r})")
    check(not errs, f"no errors with an older server ({errs[:2]})")
    ctx.close()
    b.close()

print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
