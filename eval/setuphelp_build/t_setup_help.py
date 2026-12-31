"""Plain descriptions in setup and Settings (2026-12-19): the page in a headless Edge, against the running Luke for the
page's ordinary routes, with every /setup/* route, the profile save, the phone routes and /transcribe answered by the
stand-in of eval/wizard_build/t_wizard_page.py (copied here: that file runs its own suite when imported). Nothing is
installed, signed in, stored or downloaded; the terminal WebSocket and BroadcastChannel are removed.

    LUKE_PAGE_FILE=<a built index.html>  python t_setup_help.py [--shots]

Checks: every wizard choice and field has a description, the "why we ask" lines, the "Recommended for you" marker for
three PCs (signed in to Claude / a graphics card that fits / neither), "How?" opens and closes, the skip lines name the
right Settings section, the step names on the dots and the progress words, every Settings row has a footnote of at most
90 characters, the Settings search (forgiving matches, the empty message, Esc, narrow windows), field examples, and
reduced motion. --shots writes every wizard step and the Settings sections in both schemes to shots/ (git-ignored).
"""
import json
import os
import sys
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
DO_SHOTS = "--shots" in sys.argv
if DO_SHOTS:
    SHOTS.mkdir(exist_ok=True)
ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


def state(kind="gpu", done=False):
    """gpu: Claude Code missing, a 12 GB card that fits small-7b. claude: signed in with Max. none: neither.
    installed: Claude Code installed but not signed in, no graphics card."""
    gpu = {"name": "Stand-in GPU", "vram_gb": 12} if kind in ("gpu", "claude") else None
    cc = {"installed": kind in ("claude", "installed"), "signed_in": kind == "claude", "plan": "max" if kind == "claude" else ""}
    return {
        "done": done, "provider": "",
        "steps": {"profile": False, "model": False, "mic": False, "phone": False},
        "hardware": {"os": "Windows 11", "ram_gb": 32, "gpu": gpu},
        "claude_code": cc,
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
                      {"id": "tiny-3b", "repo": "standin/tiny-3b-GGUF", "file": "tiny-3b-Q4_K_M.gguf", "size_gb": 2.0, "min_vram_gb": 0, "note": "processor only"},
                      {"id": "small-7b", "repo": "standin/small-7b-GGUF", "file": "small-7b-Q4_K_M.gguf", "size_gb": 4.4, "min_vram_gb": 6, "note": "quick replies"},
                      {"id": "big-70b", "repo": "standin/big-70b-GGUF", "file": "big-70b-Q4_K_M.gguf", "size_gb": 40, "min_vram_gb": 48, "note": "the strongest"}]},
    }


class Stand:
    def __init__(self, kind="gpu", done=False):
        self.st = state(kind, done)

    def route(self, rt):
        u, m = rt.request.url, rt.request.method
        path = u.split("?")[0][len(L):]
        j = lambda d, s=200: rt.fulfill(status=s, content_type="application/json", body=json.dumps(d))  # noqa: E731
        if path == "/config":
            r = rt.fetch()
            d = r.json()
            d["profile"] = {"file": "", "text": "", "address": ""}
            return rt.fulfill(response=r, body=json.dumps(d), content_type="application/json")
        if path == "/setup/state":
            return j(self.st)
        if path.startswith("/setup/"):
            return j({"ok": False, "error": "not in this test"}, 404)
        if path == "/brain/profile" and m == "POST":
            return j({"ok": True, "profile": {"address": "Robin", "file": "My Assistant Profile.md"}})
        if path == "/phonelink/state":
            return j({"up": True, "devices": [], "pair": {"active": False, "last": None}, "push": {"content": "full", "configured": False}})
        if path.startswith("/phonelink/"):
            return j({"ok": True})
        if path == "/channels":
            return j({"channels": []})
        if any(x in u for x in ("/chat/completions", "/speak", "/term/open", "/term/answer", "/term/send", "/term/close", "/transcribe",
                                "/session_start", "/session_send", "/term/notify", "/brain/act", "/brain/warm", "/wake_listen", "/model",
                                "/memory", "/vocab", "/access", "/update", "/brain/care/claim")) and m == "POST":
            return j({})
        return rt.fallback()


INIT = """
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
window.WebSocket = class { constructor() { this.readyState = 3; } send() {} close() {} addEventListener() {} };
try { localStorage.setItem('luke.settings', JSON.stringify({voiceOn:false, micOn:false, v:4})); } catch (e) {}
window.open = () => null;
"""


def new_page(b, stand, reduced=False, width=1280, height=860):
    ctx = b.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce" if reduced else "no-preference")
    use_page_file(ctx)
    ctx.add_init_script(INIT)
    ctx.route("**/*", stand.route)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(L + "/", wait_until="load")
    return ctx, page, errs


def ev(page, js):
    return page.evaluate(js)


def txt(page, sel):
    return page.evaluate(f"() => {{ const e = document.querySelector({json.dumps(sel)}); return e ? e.textContent.trim() : ''; }}")


def vis(page, sel):
    return page.evaluate(f"() => {{ const e = document.querySelector({json.dumps(sel)}); return !!e && e.getClientRects().length > 0 && !e.closest('[hidden]'); }}")


def shot(page, name):
    if not DO_SHOTS:
        return
    for scheme in ("dark", "light"):
        page.evaluate(f"() => {{ document.documentElement.setAttribute('data-theme', '{scheme}'); try{{ schemeChanged(); }}catch(e){{}} }}")
        page.wait_for_timeout(150)
        page.screenshot(path=str(SHOTS / f"{scheme}-{name}.png"))
    page.evaluate("() => { document.documentElement.setAttribute('data-theme', 'dark'); try{ schemeChanged(); }catch(e){} }")


def go(page, step):
    page.evaluate(f"() => wizShow('{step}', 1)")
    page.wait_for_timeout(420)


SKIP_NAMES = {"model": ("secModel", "Model"), "mic": ("secListen", "Listening"), "phone": ("secPhones", "Phones")}

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)

    # ================================================================ the wizard, a PC with a graphics card that fits
    S = Stand("gpu")
    ctx, page, errs = new_page(b, S)
    page.wait_for_function("() => typeof WIZ === 'object' && WIZ.open", timeout=60000)
    page.wait_for_timeout(500)

    # ---- progress: dots with names, words in the footer
    names = ev(page, "() => [...document.querySelectorAll('#wzDots li')].map(li => li.dataset.name)")
    check(names == ["Hello", "Model", "Microphone", "Phone", "Done"], f"each dot carries its step's name ({names})")
    check(ev(page, "() => [...document.querySelectorAll('#wzDots li')].every(li => li.tabIndex === 0)"), "every dot can take keyboard focus")
    page.hover("#wzDots li:nth-child(2)")
    page.wait_for_timeout(300)
    tip = ev(page, "() => { const s = getComputedStyle(document.querySelector('#wzDots li:nth-child(2)'), '::after'); return {c: s.content, o: s.opacity}; }")
    check('"Model"' in tip["c"] and float(tip["o"]) > 0.9, f"hovering a dot shows its step name ({tip})")
    page.mouse.move(5, 500)
    page.focus("#wzDots li:nth-child(3)")
    page.keyboard.press("Shift+Tab")
    page.keyboard.press("Tab")
    page.wait_for_timeout(300)
    tip = ev(page, "() => { const a = document.activeElement; const s = getComputedStyle(a, '::after'); return {c: s.content, o: s.opacity, name: a.dataset.name}; }")
    check(tip["name"] == "Microphone" and '"Microphone"' in tip["c"] and float(tip["o"]) > 0.9, f"…and so does keyboard focus ({tip})")
    check(txt(page, "#wzProgTxt") == "Step 1 of 5 · about 3 minutes left", f"footer: '{txt(page, '#wzProgTxt')}'")

    # ---- Hello: why we ask, no skip line, examples
    check(vis(page, "#wzWhy-hello") and txt(page, "#wzWhy-hello") == "So Luke can greet you properly. Saved only on this PC.", "Hello: why we ask")
    check(ev(page, "() => document.querySelector('.wzstep[data-step=hello]').getAttribute('aria-describedby') === 'wzWhy-hello'"), "…and the step is described by it")
    check(not ev(page, "() => !!document.querySelector('.wzstep[data-step=hello] .wzskipline')"), "Hello cannot be skipped, so it has no skip line")
    check(ev(page, "() => document.getElementById('wz-name').placeholder") == "e.g. Robin", "the name field's example is realistic")
    shot(page, "1-hello")

    # ---- Model
    go(page, "model")
    check(txt(page, "#wzProgTxt") == "Step 2 of 5 · about 2 minutes left", f"footer on the Model step: '{txt(page, '#wzProgTxt')}'")
    check(vis(page, "#wzWhy-model") and "brain" in txt(page, "#wzWhy-model"), f"Model: why we ask says what the brain is ({txt(page, '#wzWhy-model')!r})")
    cards = ev(page, """() => [...document.querySelectorAll('#wzGroups .wzcard')].map(c => ({id: c.dataset.choice,
        d: (c.querySelector('.wzcd')||{}).textContent||'', cost: (c.querySelector('.wzcost')||{}).textContent||'', where: (c.querySelector('.wzwhere')||{}).textContent||'',
        rec: !!c.querySelector('.wzrec'), checked: c.getAttribute('aria-checked')}))""")
    check(len(cards) == 7 and all(c["d"] and c["cost"] and c["where"] for c in cards), "every choice has a description, its cost and where your words go")
    check(all(len(c["d"]) <= 90 and len(c["cost"]) <= 90 and len(c["where"]) <= 90 for c in cards), "…each under 90 characters")
    wh = {c["id"]: c["where"] for c in cards}
    check(wh["local"] == "Stays on this PC." and "OpenAI" in wh["openai"] and "Google" in wh["gemini"] and "Anthropic" in wh["anthropic"], f"where the words go, per choice ({wh})")
    recs = [c["id"] for c in cards if c["rec"]]
    check(recs == ["local"], f"a graphics card that fits: 'Recommended for you' is on the model on this PC ({recs})")
    check("12 GB" in txt(page, "[data-choice=local] .wzwhy2") and "small-7b" in txt(page, "[data-choice=local] .wzwhy2"),
          f"…with one line saying why ({txt(page, '[data-choice=local] .wzwhy2')!r})")
    check(txt(page, "[data-choice=local] .wzrec") == "Recommended for you", "the marker reads 'Recommended for you'")
    check([c["id"] for c in cards if c["checked"] == "true"] == ["local"], "smart default: the recommended choice is the one chosen")
    best = ev(page, "() => [...document.querySelectorAll('#wzModels .wzm')].map(r => ({id: r.dataset.id, best: !!r.querySelector('.wzbest'), on: r.getAttribute('aria-checked')}))")
    check([r["id"] for r in best if r["best"]] == ["small-7b"] and [r["id"] for r in best if r["on"] == "true"] == ["small-7b"],
          f"the largest model that fits is marked 'Best fit for this PC' and chosen ({best})")
    sk = txt(page, "#wzSkip-model")
    check(vis(page, "#wzSkip-model") and sk == "Skip for now — you can set this up later in Settings › Model.", f"skip line: {sk!r}")
    shot(page, "2-model-local")

    # How? on the key services
    page.click("[data-choice=anthropic]")
    page.wait_for_timeout(300)
    hb = "#wizard .how[data-how=svc] .howbtn"
    check(vis(page, hb) and ev(page, f"() => document.querySelector('{hb}').getAttribute('aria-expanded')") == "false" and not vis(page, "#how-svc"), "a key service: How? starts closed")
    page.click(hb)
    page.wait_for_timeout(450)
    steps = ev(page, "() => [...document.querySelectorAll('#how-svc li')].map(l => l.textContent)")
    check(vis(page, "#how-svc") and ev(page, f"() => document.querySelector('{hb}').getAttribute('aria-expanded')") == "true"
          and 2 <= len(steps) <= 4 and any("sk-ant-" in s for s in steps), f"How? opens two to four numbered steps for that service ({len(steps)})")
    check(ev(page, "() => getComputedStyle(document.getElementById('how-svc')).listStyleType") == "decimal", "…numbered")
    shot(page, "2-model-key-how")
    page.click(hb)
    page.wait_for_timeout(450)
    check(not vis(page, "#how-svc") and ev(page, f"() => document.querySelector('{hb}').getAttribute('aria-expanded')") == "false", "a second press closes it")
    page.click(hb)
    page.wait_for_timeout(100)
    page.click("[data-choice=openai]")
    page.wait_for_timeout(450)
    steps = ev(page, "() => [...document.querySelectorAll('#how-svc li')].map(l => l.textContent)")
    check(any("OpenAI" in s for s in steps) and not vis(page, "#how-svc"), "another service: its own steps, closed again")
    page.click("[data-choice=localserver]")
    page.wait_for_timeout(300)
    steps = ev(page, "() => [...document.querySelectorAll('#how-svc li')].map(l => l.textContent)")
    check(any("Ollama" in s for s in steps), "Ollama or LM Studio: the steps say how to get a server running")
    page.click("[data-choice=claude_code]")
    page.wait_for_timeout(300)
    check(vis(page, "#wizard .how[data-how=claude] .howbtn"), "the Claude account panel has a How? for Claude Code's sign-in")
    page.click("#wizard .how[data-how=claude] .howbtn")
    page.wait_for_timeout(450)
    check(vis(page, "#how-claude") and len(ev(page, "() => document.querySelectorAll('#how-claude li')")) == 4, "…four steps")
    shot(page, "2-model-claude-how")
    page.click("[data-choice=local]")
    page.wait_for_timeout(300)
    page.click("#wzHfTok summary")
    page.wait_for_timeout(200)
    check(vis(page, "#wizard .how[data-how=hf] .howbtn"), "the Hugging Face token has a How?")

    # every field in the wizard has a description; every floating field a realistic example
    fields = ev(page, """() => [...document.querySelectorAll('#wizard input:not([type=radio]), #wizard select')].map(i => {
        const ids = (i.getAttribute('aria-describedby')||'').split(/\\s+/).filter(Boolean);
        const d = ids.map(x => (document.getElementById(x)||{}).textContent||'').join(' ').trim();
        return {id: i.id, d, ph: i.getAttribute('placeholder')||'', label: ((document.querySelector('label[for="'+i.id+'"]')||{}).textContent||i.getAttribute('aria-label')||'').trim()}; })""")
    nodesc = [f["id"] for f in fields if not f["d"]]
    check(not nodesc, f"every wizard field has a description it is linked to ({nodesc})")
    noex = [f["id"] for f in fields if f["id"] in ("wz-name", "wz-url", "wz-key", "wz-repo", "wz-file", "wz-path", "wz-hf")
            and (not f["ph"].strip() or f["ph"].strip().lower() == f["label"].lower())]
    check(not noex, f"every floating wizard field keeps a realistic example as its placeholder ({noex})")
    check(ev(page, "() => document.getElementById('wz-repo').placeholder") == "Qwen/Qwen3-8B-GGUF", "the repository example is a real-looking one")

    # ---- Microphone
    go(page, "mic")
    check(txt(page, "#wzProgTxt") == "Step 3 of 5 · about 1 minute left", f"footer on the Microphone step: '{txt(page, '#wzProgTxt')}'")
    check(vis(page, "#wzWhy-mic") and vis(page, "#wzSkip-mic") and "Settings › Listening" in txt(page, "#wzSkip-mic"), "Microphone: why line, skip line to Settings › Listening")
    check(not vis(page, "#how-claude"), "an open How? closes when its step is left")
    shot(page, "3-mic")

    # ---- Phone
    go(page, "phone")
    check(txt(page, "#wzProgTxt") == "Step 4 of 5 · under a minute left", f"footer on the Phone step: '{txt(page, '#wzProgTxt')}'")
    check(vis(page, "#wzWhy-phone") and "Settings › Phones" in txt(page, "#wzSkip-phone"), "Phone: why line, skip line to Settings › Phones")
    check("README" not in txt(page, ".wzstep[data-step=phone] .wzlead"), "the phone step no longer sends you to the README")
    page.click("#wizard .how[data-how=phone] .howbtn")
    page.wait_for_timeout(450)
    steps = ev(page, "() => [...document.querySelectorAll('#how-phone li')].map(l => l.textContent)")
    check(len(steps) == 4 and any("Tailscale" in s for s in steps) and any("tailscale serve" in s for s in steps), "How? for Tailscale: four steps, the serve command among them")
    shot(page, "4-phone-how")

    # every skip line names a section that exists, by its heading
    for st, (sec, name) in SKIP_NAMES.items():
        r = ev(page, f"() => {{ const p = document.getElementById('wzSkip-{st}'); const s = document.getElementById(p.dataset.setsec); const nav = document.querySelector('#setNav button[data-sec=\"{sec}\"]');"
                      f" return {{sec: p.dataset.setsec, said: p.querySelector('b').textContent, head: s && s.querySelector('.ghead').textContent.trim(), nav: nav && nav.textContent.trim()}}; }}")
        check(r["sec"] == sec and r["said"] == "Settings › " + r["head"] and r["head"] == name and r["nav"] == name,
              f"the {st} skip line names Settings › {name}, which is that section's heading and sidebar entry ({r})")

    # ---- Done
    go(page, "done")
    check(txt(page, "#wzProgTxt") == "Step 5 of 5 · that’s everything", f"footer on Done: '{txt(page, '#wzProgTxt')}'")
    check(not ev(page, "() => !!document.querySelector('.wzstep[data-step=done] .wzskipline')") and not vis(page, "#wzSkip"), "Done: nothing to skip")
    shot(page, "5-done")
    check(not errs, f"no page errors ({errs[:2]})")
    ctx.close()

    # ================================================================ the marker on other PCs
    for kind, want, words in (("claude", "claude_code", "Max plan"), ("none", "anthropic", "any PC"), ("installed", "claude_code", "sign in")):
        ctx, page, errs = new_page(b, Stand(kind))
        page.wait_for_function("() => typeof WIZ === 'object' && WIZ.open", timeout=60000)
        go(page, "model")
        recs = ev(page, "() => [...document.querySelectorAll('#wzGroups .wzcard')].filter(c => c.querySelector('.wzrec')).map(c => c.dataset.choice)")
        chosen = ev(page, "() => [...document.querySelectorAll('#wzGroups .wzcard')].filter(c => c.getAttribute('aria-checked') === 'true').map(c => c.dataset.choice)")
        why = txt(page, f"[data-choice={want}] .wzwhy2")
        check(recs == [want] and chosen == [want] and words in why, f"{kind}: recommended and chosen {recs} / {chosen}, why: {why!r}")
        if kind == "claude":
            shot(page, "2-model-claude-recommended")
        check(not errs, f"{kind}: no page errors ({errs[:2]})")
        ctx.close()

    # ================================================================ Settings
    ctx, page, errs = new_page(b, Stand("claude", done=True))
    page.wait_for_function("() => typeof WIZ === 'object' && WIZ.avail !== null", timeout=60000)
    page.wait_for_timeout(1500)
    page.evaluate("() => openDrawer(true)")
    page.wait_for_timeout(600)
    page.evaluate("() => { if (!document.getElementById('advBody').classList.contains('open')) document.getElementById('advToggle').click(); }")
    page.wait_for_timeout(500)
    rows = ev(page, """() => [...document.querySelectorAll('#setBody .group')].filter(s => !s.hidden && s.id !== 'secUpdates').flatMap(s =>
        [...s.querySelectorAll('.list > .sw, .list > .set')].filter(r => r.getClientRects().length).map(r => ({sec: s.id,
          label: (r.querySelector('label,span')||r).textContent.trim().slice(0, 50),
          feet: [...r.querySelectorAll(':scope > small.foot')].map(x => x.textContent.trim()).filter(Boolean)})))""")
    nofoot = [r["label"] for r in rows if not r["feet"]]
    check(len(rows) > 25 and not nofoot, f"every Settings row has a one-line description ({len(rows)} rows; missing: {nofoot})")
    long_ = [f for r in rows for f in r["feet"] if len(f) > 90]
    check(not long_, f"…each at most 90 characters ({long_[:3]})")
    lbls = ev(page, """() => [...document.querySelectorAll('#setBody .advlbl')].filter(l => l.getClientRects().length).map(l => ({l: l.textContent.trim(),
        d: (l.nextElementSibling && l.nextElementSibling.matches('small.foot')) ? l.nextElementSibling.textContent.trim() : ''}))""")
    check(lbls and all(x["d"] for x in lbls), f"every list heading (Memory, Advanced) has a description ({[x['l'] for x in lbls if not x['d']]})")
    btns = ev(page, "() => [...document.querySelectorAll('#secAdvanced .btnlist > button')].map(b => !!(b.nextElementSibling && b.nextElementSibling.matches('small.foot') && b.nextElementSibling.textContent.trim()))")
    check(btns and all(btns), f"each Advanced button says what it does ({btns})")
    feet = {r["label"]: r["feet"] for r in rows}
    check("goes to Claude with every reply" in txt(page, "#t-share ~ small.foot") and "Stays on this PC" in txt(page, "#shelp-adv-Folders-Luke-may-read"),
          "where data goes: sharing the profile, the folders he may read")
    ex = ev(page, "() => ({mem: document.getElementById('memIn').placeholder, voc: document.getElementById('vocIn').placeholder, acc: document.getElementById('accIn').placeholder, addr: (document.getElementById('s-address')||{}).placeholder})")
    check(ex["mem"].startswith("e.g.") and ex["voc"].startswith("e.g.") and ex["acc"].strip() and ex["addr"] == "e.g. Robin", f"Settings fields carry realistic examples ({ex})")
    check(ev(page, "() => document.getElementById('memIn').getAttribute('aria-label')") == "Add something for him to remember", "…and keep their names")
    shot(page, "settings-general")
    page.evaluate("() => document.querySelector('#setNav button[data-sec=secModel]').click()")
    page.wait_for_timeout(600)
    shot(page, "settings-model")
    page.evaluate("() => document.querySelector('#setNav button[data-sec=secMemory]').click()")
    page.wait_for_timeout(600)
    shot(page, "settings-memory")
    page.evaluate("() => document.querySelector('#setNav button[data-sec=secAdvanced]').click()")
    page.wait_for_timeout(600)
    shot(page, "settings-advanced")
    page.evaluate("() => document.getElementById('advToggle').click()")       # closed again, so the search must open it
    page.wait_for_timeout(400)

    # ---- the search
    check(vis(page, "#setNav #setSearch") and ev(page, "() => document.getElementById('setSearch').getAttribute('aria-label')") == "Search settings",
          "a search field at the top of the sidebar")

    def search(q):
        page.fill("#setSearch", q)
        page.wait_for_timeout(350)
        return ev(page, """() => ({rows: [...document.querySelectorAll('#setBody .list > .sw, #setBody .list > .set, #setBody .advlbl, #setBody .btnlist > button')]
            .filter(r => r.getClientRects().length).map(r => ((r.querySelector('label,span')||r).textContent||'').trim().slice(0, 40)),
            nav: [...document.querySelectorAll('#setNav button')].filter(b => b.getClientRects().length).map(b => b.textContent.trim()),
            none: (() => { const n = document.getElementById('setNoMatch'); return n.hidden ? '' : n.textContent; })()})""")

    r = search("theme")
    check(r["rows"] == ["Appearance"] and r["nav"] == ["General"] and not r["none"], f"'theme' finds Appearance by its extra words ({r})")
    shot(page, "settings-search")
    r = search("apperance")
    check("Appearance" in r["rows"], f"a typo still matches ('apperance' -> {r['rows']})")
    r = search("handsfree")
    check(any(x.startswith("Hands-free mic") for x in r["rows"]), f"words run together match ('handsfree' -> {r['rows']})")
    r = search("go to claude")
    check(any(x.startswith("Learn automatically") for x in r["rows"]), f"descriptions are searched too ('go to claude' -> {r['rows']})")
    r = search("vocabulary")
    check(any(x.startswith("Names he should always") for x in r["rows"]) and ev(page, "() => document.getElementById('advBody').classList.contains('open')"),
          f"a match inside Advanced opens it ({r['rows']})")
    r = search("diagnostics")
    check(any(x.startswith("Copy Diagnostics") for x in r["rows"]), f"buttons are found too ({r['rows']})")
    r = search("fix")                                   # added 1.3.1: Check This PC is in the search index
    check(any(x.startswith("Check This PC") for x in r["rows"]), f"Check This PC is found by what it does ('fix' -> {r['rows']})")
    r = search("phones")
    check(r["nav"] == ["Phones"] and any(x.startswith("Phones") for x in r["rows"]), f"a section's name shows that section ({r})")
    r = search("zzqx")
    check(not r["rows"] and r["none"] == "No settings match “zzqx”." and not r["nav"], f"nothing matches: 'No settings match' ({r['none']!r})")
    shot(page, "settings-nomatch")
    page.focus("#setSearch")
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    check(ev(page, "() => document.getElementById('setSearch').value") == "" and ev(page, "() => document.getElementById('drawer').classList.contains('open')")
          and not ev(page, "() => document.querySelectorAll('#setBody .shide').length"), "Esc in the field clears the search and keeps Settings open")
    search("voice")
    page.evaluate("() => openDrawer(false)")
    page.wait_for_timeout(300)
    check(ev(page, "() => document.getElementById('setSearch').value") == "" and not ev(page, "() => document.querySelectorAll('#setBody .shide').length"),
          "closing Settings clears the search")
    check(not errs, f"Settings: no page errors ({errs[:2]})")
    ctx.close()

    # ---- narrow: the sidebar is hidden, the search sits above the sections
    ctx, page, errs = new_page(b, Stand("claude", done=True), width=390, height=844)
    page.wait_for_function("() => typeof WIZ === 'object' && WIZ.avail !== null", timeout=60000)
    page.wait_for_timeout(1200)
    page.evaluate("() => openDrawer(true)")
    page.wait_for_timeout(600)
    r = ev(page, "() => { const i = document.getElementById('setSearch'); return {inBody: !!i.closest('#setBody'), h: i.getBoundingClientRect().height, shown: i.getClientRects().length > 0}; }")
    check(r["inBody"] and r["shown"] and r["h"] >= 44, f"narrow: the search is above the sections, 44 px tall ({r})")
    page.fill("#setSearch", "speed")
    page.wait_for_timeout(350)
    check(vis(page, "#s-rate") and not vis(page, "#t-voice"), "narrow: it filters the same way")
    shot(page, "settings-narrow-search")
    check(not errs, f"narrow: no page errors ({errs[:2]})")
    ctx.close()

    # ================================================================ reduced motion
    ctx, page, errs = new_page(b, Stand("gpu"), reduced=True)
    page.wait_for_function("() => typeof WIZ === 'object' && WIZ.open", timeout=60000)
    go(page, "phone")
    page.click("#wizard .how[data-how=phone] .howbtn")
    r = ev(page, "() => { const l = document.getElementById('how-phone'); return {shown: l.getClientRects().length > 0 && !l.hidden, anims: l.getAnimations().length}; }")
    check(r["shown"] and r["anims"] == 0, f"reduced motion: How? opens at once, with no animation ({r})")
    page.click("#wizard .how[data-how=phone] .howbtn")
    check(ev(page, "() => document.getElementById('how-phone').hidden && !document.getElementById('how-phone').getClientRects().length"), "…and closes at once")
    check(ev(page, "() => getComputedStyle(document.querySelector('#wzDots li'), '::after').transitionDuration") in ("0s", "0s, 0s"), "reduced motion: the dot names appear without a fade")
    check(not errs, f"reduced motion: no page errors ({errs[:2]})")
    ctx.close()
    b.close()

print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
