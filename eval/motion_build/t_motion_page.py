"""Motion on the PC page (2026-12-19): the real page in headless Edge with the board, the sessions and everything that
acts stubbed (nothing real is opened, sent, answered or closed; no terminal WebSocket is ever opened).
    python t_motion_page.py            (system Python, which has Playwright; LUKE_PAGE_FILE to test a worktree's page)
    python t_motion_page.py --shots    also writes frame sequences to eval/motion_build/shots/ (git-ignored)
Checks: the tab indicator moves by transform; the Settings sidebar's indicator follows the selection; badges pop only
when the number goes up; folds animate their height and end at auto; FLIP when rows reorder (transform set, then
cleared); sheets, toasts and the This PC popover open with the spring; floating labels float on focus and typing and
stay up with a value; the stagger runs on first appearance only; with reduced motion nothing animates.
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from page_file import use_page_file  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
L = "http://127.0.0.1:8750"
SHOTS = "--shots" in sys.argv
SHOT_DIR = Path(__file__).with_name("shots")
SPRING = "cubic-bezier(0.34, 1.36, 0.64, 1)"
ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


def board():
    return {"projects": [
        {"id": "p_a", "name": "Heron Yard", "folder": "D:\\Stand In\\Heron Yard", "state": "running", "age_s": 5, "purpose": "Docks", "standing": "Working on the crane."},
        {"id": "p_b", "name": "Kestrel Forge", "folder": "D:\\Stand In\\Kestrel Forge", "state": "done", "age_s": 60, "purpose": "Forge", "standing": "Delivered."},
        {"id": "p_c", "name": "Wren Mill", "folder": "D:\\Stand In\\Wren Mill", "state": "idle", "age_s": 900, "purpose": "Mill", "standing": "Quiet."}]}


BOARD = board()
TERM = {"seq": 1, "sessions": [
    {"id": "h1", "name": "Heron Yard", "folder": "D:\\Stand In\\Heron Yard", "alive": True, "state": "input"},
    {"id": "h2", "name": "Kestrel Forge with a longer name", "folder": "D:\\Stand In\\Kestrel Forge", "alive": True, "state": "working"}]}

INIT = """
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
window.WebSocket = class { constructor() { this.readyState = 3; } send() {} close() {} addEventListener() {} };
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, brain: true });
localStorage.setItem('luke.settings', JSON.stringify(s));
localStorage.removeItem('luke.quietLines'); localStorage.removeItem('luke.boardHidden'); localStorage.removeItem('luke.deskFold');
"""


def route(rt):
    u = rt.request.url
    if "/board" in u and "/boardx" not in u:
        return rt.fulfill(status=200, content_type="application/json", body=json.dumps(BOARD))
    if u.split("?")[0].endswith("/channels"):
        return rt.fulfill(status=200, content_type="application/json", body='{"channels": []}')
    if "/term/state" in u or "/term/since" in u:
        return rt.fulfill(status=200, content_type="application/json", body=json.dumps(TERM))
    if "/setup/state" in u:
        return rt.fulfill(status=404, body="")
    if any(x in u for x in ("/term/open", "/term/answer", "/term/send", "/term/close", "/term/forget", "/session_start", "/session_send",
                            "/term/notify", "/chat/completions", "/speak", "/phonelink/answer", "/phonelink/code", "/memory", "/brain/learned")):
        return rt.fulfill(status=200, content_type="application/json", body="{}")
    return rt.continue_()


def frames(page, label, el_sel, times, trigger):
    """Run trigger, pause every animation at each time (ms) and shoot el_sel: a frame sequence without timing jitter."""
    if not SHOTS:
        return
    SHOT_DIR.mkdir(exist_ok=True)
    page.evaluate(trigger)
    for t in times:
        page.evaluate(f"() => document.getAnimations().forEach(a => {{ try {{ a.pause(); a.currentTime = {t}; }} catch (e) {{}} }})")
        page.locator(el_sel).first.screenshot(path=str(SHOT_DIR / f"{label}-{t:03d}ms.png"), animations="allow")
    page.evaluate("() => document.getAnimations().forEach(a => { try { a.finish(); } catch (e) {} })")


def start(pw, reduced=False):
    b = pw.chromium.launch(channel="msedge", headless=True)
    ctx = b.new_context(viewport={"width": 1400, "height": 900}, reduced_motion="reduce" if reduced else "no-preference")
    ctx.add_init_script(INIT)
    ctx.route("**/*", route)
    use_page_file(ctx)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(L + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof renderBoard === 'function' && document.querySelectorAll('#sessList .prow').length === 3", timeout=60000)
    page.wait_for_function("() => typeof TERM !== 'undefined' && TERM.rows && TERM.rows.length === 2", timeout=30000)
    return b, page, errors


RUNNING = "(sel) => [...document.querySelectorAll(sel)].some(e => e.getAnimations().some(a => a.playState === 'running'))"

with sync_playwright() as pw:
    b, page, errors = start(pw)

    # ---- 8. stagger, first appearance only (recorded from the first render by the init script)
    page.wait_for_timeout(600)
    st = page.evaluate("() => MOTION.staggered.slice()")
    check(len({s for s in st if s.startswith("prow:")}) == 3, f"the three rows came in staggered on first load ({st})")
    check(page.evaluate("() => [...document.querySelectorAll('#sessList .prow')].every(r => r.getAnimations().length === 0 && getComputedStyle(r).opacity === '1')"),
          "the stagger leaves nothing behind")
    page.evaluate("() => { MOTION.staggered.length = 0; refreshBoard(); }")
    page.wait_for_timeout(500)
    check(not any(s.startswith("prow:") for s in page.evaluate("() => MOTION.staggered")), "a poll of the board staggers nothing")

    # ---- 4. FLIP when the rows reorder
    order = lambda: page.evaluate("() => [...document.querySelectorAll('#sessList .prow')].map(r => r.dataset.id)")  # noqa: E731
    check(order() == ["p_a", "p_b", "p_c"], f"rows in board order {order()}")
    BOARD["projects"][2].update(state="needs_you", questions=["Should I mill the oats?"], question="Should I mill the oats?", ask_id="a1")
    page.evaluate("() => refreshBoard()")
    page.wait_for_function("() => document.querySelector('#sessList .prow').dataset.id === 'p_c'", timeout=5000)
    mid = page.evaluate("""() => [...document.querySelectorAll('#sessList .prow')].map(r => ({id: r.dataset.id, flip: r.classList.contains('flipping'),
        t: getComputedStyle(r).transform, anim: r.getAnimations().some(a => a.playState === 'running')}))""")
    moved = [m for m in mid if m["flip"]]
    check(len(moved) >= 2 and all(m["t"] not in ("none", "") and m["anim"] for m in moved),
          f"the rows that moved glide by transform ({[(m['id'], m['t']) for m in moved]})")
    page.wait_for_timeout(450)
    after = page.evaluate("() => [...document.querySelectorAll('#sessList .prow')].map(r => [r.classList.contains('flipping'), getComputedStyle(r).transform])")
    check(all(not f and t == "none" for f, t in after), f"…and the transform is cleared when they arrive ({after})")
    page.evaluate("() => refreshBoard()")
    page.wait_for_timeout(200)
    check(page.evaluate("() => !document.querySelector('#sessList .prow.flipping')"), "a poll with nothing moved plays no FLIP")
    # closing a DONE row: the rows below glide up (Heron Yard finishes first, so Kestrel Forge is below it)
    BOARD["projects"][0].update(state="done", age_s=8)
    page.evaluate("() => refreshBoard()")
    page.wait_for_timeout(450)
    check(order() == ["p_c", "p_a", "p_b"], f"rows before the close {order()}")
    page.locator("#sessList .prow", has_text="Heron Yard").locator(".pclose").click()
    flipped = page.evaluate("() => [...document.querySelectorAll('#sessList .prow.flipping')].map(r => r.dataset.id)")
    check(flipped == ["p_b"], f"closing a row: the row below it glides into its place ({flipped})")
    page.wait_for_timeout(400)
    page.evaluate("() => { const t = document.querySelector('#toast .tact'); if (t) t.click(); }")
    page.wait_for_timeout(400)
    BOARD["projects"][0].update(state="running", age_s=2)
    page.evaluate("() => refreshBoard()")
    page.wait_for_timeout(450)

    # ---- 3. Work in progress rows grow in place and end at auto
    page.evaluate("() => toggleRow('p_a')")
    g = page.evaluate("() => { const r = document.querySelector('#sessList .prow[data-id=p_a]'); return [r.getAnimations().length, r.style.overflow] }")
    check(g[0] >= 1 and g[1] == "hidden", f"a row grows in place ({g})")
    page.wait_for_timeout(450)
    g2 = page.evaluate("() => { const r = document.querySelector('#sessList .prow[data-id=p_a]'); return [r.style.height, r.style.overflow, r.style.maxHeight, r.classList.contains('open')] }")
    check(g2 == ["", "", "", True], f"…and ends at its own height, no inline height left ({g2})")
    page.evaluate("() => toggleRow('p_a')")
    page.wait_for_timeout(400)

    # ---- 1. the session tab indicator
    page.evaluate("() => termActivate('h1', {quiet: true, noSince: true})")
    page.wait_for_timeout(400)
    tab = lambda: page.evaluate("""() => { const h = document.getElementById('termTabs'), i = h.querySelector('.tind'), on = h.querySelector('.ttab.on');
        return {has: !!i, show: i && i.classList.contains('show'), tf: i && i.style.transform, left: on && on.offsetLeft, w: on && on.offsetWidth,
                shadow: on && getComputedStyle(on).boxShadow, running: !!i && i.getAnimations().some(a => a.playState === 'running'), n: h.querySelectorAll('.tind').length} }""")  # noqa: E731
    t1 = tab()
    check(t1["has"] and t1["show"] and t1["n"] == 1, f"one indicator under the session tabs ({t1})")
    check(t1["tf"].startswith(f"translateX({t1['left']}px)"), "it sits under the active tab")
    check(t1["shadow"] in ("none", ""), "the active tab's own underline gives way to it")
    frames(page, "tabs", "#termTabs", [0, 60, 130, 200, 260], "() => termActivate('h2', {quiet: true, noSince: true})")
    if not SHOTS:
        page.evaluate("() => termActivate('h2', {quiet: true, noSince: true})")
    t2 = tab()
    check(t2["tf"] != t1["tf"] and t2["tf"].startswith(f"translateX({t2['left']}px)") and "scaleX" in t2["tf"],
          f"switching tabs moves it by transform to the new tab ({t1['tf']} -> {t2['tf']})")
    if not SHOTS:
        check(t2["running"], "…gliding, not jumping")
    page.wait_for_timeout(350)
    check(not tab()["running"] and tab()["n"] == 1, "the glide ends, and the rebuilt strip still has one indicator")

    # ---- 2. badge pop only when the number goes up
    pop = lambda sel: page.evaluate(f"() => document.querySelector('{sel}').classList.contains('bpop')")  # noqa: E731
    page.evaluate("() => { unseen.clear(); updateBell(); }")
    page.evaluate("() => { unseen.add('t1'); updateBell(); }")
    check(pop("#bellBadge"), "the Alerts badge pops when its count goes up")
    page.wait_for_timeout(450)
    check(not pop("#bellBadge"), "…once")
    page.evaluate("() => { unseen.add('t2'); unseen.add('t3'); updateBell(); unseen.delete('t3'); updateBell(); }")
    page.wait_for_timeout(450)
    page.evaluate("() => { unseen.delete('t2'); updateBell(); }")
    check(not pop("#bellBadge"), "going down does not pop")
    page.evaluate("() => { updateBell(); }")
    check(not pop("#bellBadge"), "the same number again does not pop")
    page.evaluate("() => { unseen.clear(); updateBell(); }")
    page.evaluate("() => { window.__termCount = 0; deskNeedSync(); window.__termCount = 2; deskNeedSync(); }")
    check(pop("#deskNeed"), "the side rail's needs-you count pops when it goes up")
    down = page.evaluate("() => { const d = document.getElementById('deskNeed'); window.__termCount = 2; deskNeedSync(); d.classList.remove('bpop'); window.__termCount = 1; deskNeedSync(); const r = d.classList.contains('bpop'); window.__termCount = 0; deskNeedSync(); return r }")
    check(not down, "…and not when it goes down")

    # ---- 3. folds: "n updates from your sessions"
    page.evaluate("() => { ['Heron Yard — allowed', 'Wren Mill — answered', 'Kestrel Forge — finished'].forEach((t, i) => addQuiet(t, Date.now() - 3000 + i)); }")
    page.wait_for_selector("#log .qfold .qfoldbtn")
    page.evaluate("() => { const l = document.querySelector('#log .qfold .qfoldlist'); l.scrollIntoView(); }")
    frames(page, "fold", "#log .qfold", [0, 70, 140, 210, 280], "() => document.querySelector('#log .qfold .qfoldbtn').click()")
    if SHOTS:
        page.evaluate("() => document.querySelector('#log .qfold .qfoldbtn').click()")       # closed again
        page.wait_for_timeout(300)
    page.evaluate("() => document.querySelector('#log .qfold .qfoldbtn').click()")
    f1 = page.evaluate("""() => { const l = document.querySelector('#log .qfold .qfoldlist'); const a = l.getAnimations()[0];
        const kf = a ? a.effect.getKeyframes().map(k => k.height) : []; return {hidden: l.hidden, kf, ov: l.style.overflow} }""")
    check(not f1["hidden"] and len(f1["kf"]) == 2 and f1["kf"][0] == "0px" and f1["kf"][1] != "0px",
          f"opening the fold animates its height from 0 ({f1})")
    page.wait_for_timeout(400)
    f2 = page.evaluate("() => { const l = document.querySelector('#log .qfold .qfoldlist'); return [l.style.height, l.style.overflow, l.getAnimations().length, Math.round(l.getBoundingClientRect().height) === l.scrollHeight] }")
    check(f2 == ["", "", 0, True], f"…and ends at its natural height ({f2})")
    page.evaluate("() => document.querySelector('#log .qfold .qfoldbtn').click()")
    f3 = page.evaluate("() => { const l = document.querySelector('#log .qfold .qfoldlist'); return [l.hidden, getComputedStyle(l).display, l.getAnimations().length] }")
    check(f3[0] is True and f3[1] != "none" and f3[2] == 1, f"closing: hidden at once for the page, still gliding shut on screen ({f3})")
    page.wait_for_timeout(400)
    f4 = page.evaluate("() => { const l = document.querySelector('#log .qfold .qfoldlist'); return [getComputedStyle(l).display, l.style.display] }")
    check(f4 == ["none", ""], f"…then gone ({f4})")

    # ---- 6. the Settings sheet springs open; 3. Show More glides; 8. sections stagger the first time only
    page.evaluate("() => { MOTION.staggered.length = 0; openDrawer(true); }")
    page.wait_for_timeout(60)
    tf = page.evaluate("() => getComputedStyle(document.getElementById('drawer')).transitionTimingFunction")
    check(SPRING in tf, f"the Settings sheet opens with the spring ({tf})")
    page.wait_for_timeout(600)
    groups = {s for s in page.evaluate("() => MOTION.staggered") if s.startswith("group:")}
    check(len(groups) >= 4, f"its sections come in one after another the first time ({len(groups)})")
    # the sidebar's indicator follows the selection
    nav = lambda: page.evaluate("""() => { const n = document.getElementById('setNav'), i = n.querySelector('.navind'), on = n.querySelector('button.on');
        return {tf: i && i.style.transform, top: on && on.offsetTop, show: i && i.classList.contains('show'), bg: on && getComputedStyle(on).backgroundColor,
                running: !!i && i.getAnimations().some(a => a.playState === 'running')} }""")  # noqa: E731
    n1 = nav()
    check(n1["show"] and n1["tf"].endswith(f",{n1['top']}px)") or n1["tf"].endswith(f", {n1['top']}px)"), f"the sidebar's indicator sits behind the selection ({n1})")
    page.evaluate("() => document.querySelectorAll('#setNav button')[3].click()")
    page.wait_for_timeout(30)
    n2 = nav()
    check(n2["tf"] != n1["tf"] and n2["running"], f"choosing another section sweeps it there by transform ({n1['tf']} -> {n2['tf']})")
    page.wait_for_timeout(700)
    n3 = nav()
    check(n3["tf"].endswith(f",{n3['top']}px)") or n3["tf"].endswith(f", {n3['top']}px)"), f"…and it comes to rest behind the new one ({n3})")
    page.evaluate("() => { document.getElementById('advToggle').scrollIntoView(); document.getElementById('advToggle').click(); }")
    a1 = page.evaluate("() => { const b = document.getElementById('advBody'); return [b.classList.contains('open'), b.getAnimations().length] }")
    check(a1 == [True, 1], f"Show More glides open ({a1})")
    page.wait_for_timeout(400)
    check(page.evaluate("() => { const b = document.getElementById('advBody'); return b.style.height === '' && b.getAnimations().length === 0 }"), "…and ends at auto")
    page.evaluate("() => document.getElementById('advToggle').click()")
    page.wait_for_timeout(400)
    check(page.evaluate("() => getComputedStyle(document.getElementById('advBody')).display === 'none'"), "Show Less glides it shut")

    # ---- 7. floating labels
    fl = lambda id: page.evaluate(f"""() => {{ const i = document.getElementById('{id}'), w = i.parentElement, l = w.querySelector('label.flab');
        return {{wrapped: w.classList.contains('fl'), label: l && l.textContent, tf: l && getComputedStyle(l).transform}} }}""")  # noqa: E731
    page.evaluate("() => { const i = document.getElementById('memIn'); i.value = ''; i.scrollIntoView(); i.blur(); }")
    page.wait_for_timeout(250)
    m0 = fl("memIn")
    check(m0["wrapped"] and m0["label"] and m0["tf"] == "none", f"a Settings field's label sits in the field when empty ({m0})")
    page.focus("#memIn")
    page.wait_for_timeout(250)
    m1 = fl("memIn")
    check(m1["tf"].startswith("matrix(0.75"), f"…floats up on focus ({m1['tf']})")
    page.keyboard.type("Dan reviews")
    page.evaluate("() => document.getElementById('memIn').blur()")
    page.wait_for_timeout(250)
    check(fl("memIn")["tf"].startswith("matrix(0.75"), "…and stays up with a value after leaving the field")
    page.evaluate("() => { const i = document.getElementById('memIn'); i.value = ''; }")
    page.wait_for_timeout(250)
    check(fl("memIn")["tf"] == "none", "…and comes back down when emptied")
    check(page.evaluate("() => document.getElementById('memIn').getAttribute('aria-label') === 'Add something for him to remember'"), "its accessible name is unchanged")
    for fid in ("accIn", "vocIn", "s-address", "wz-name", "wz-key", "wz-repo", "wz-file", "wz-path", "wz-hf", "wz-url"):
        r = page.evaluate(f"() => {{ const i = document.getElementById('{fid}'); return !!i && i.parentElement.classList.contains('fl') && !!i.parentElement.querySelector('label.flab') }}")
        check(r, f"{fid} has a floating label")
    check(page.evaluate("() => { const l = document.querySelector('label[for=\"wz-name\"]'); return l.classList.contains('flab') && l.textContent.trim() === 'What should I call you?' }"),
          "the wizard's own label is the one that floats (no copy)")
    page.evaluate("() => { const i = document.getElementById('s-address'); i.value = 'Robin'; }")
    page.wait_for_timeout(250)
    check(fl("s-address")["tf"].startswith("matrix(0.75"), "a value the page puts in floats the label too")
    check(page.evaluate("() => !document.getElementById('in').parentElement.classList.contains('fl')"), "the composer keeps its plain placeholder")
    page.evaluate("() => openDrawer(false)")
    page.wait_for_timeout(500)
    page.evaluate("() => { MOTION.staggered.length = 0; openDrawer(true); }")
    page.wait_for_timeout(500)
    check(not any(s.startswith("group:") for s in page.evaluate("() => MOTION.staggered")), "opening Settings again staggers nothing")
    page.evaluate("() => openDrawer(false)")
    page.wait_for_timeout(500)
    if SHOTS:
        page.evaluate("() => document.querySelectorAll('#setNav button')[0].click()")
        frames(page, "sheet", "body", [0, 90, 180, 270, 380], "() => openDrawer(true)")
        page.evaluate("() => openDrawer(false)")
        page.wait_for_timeout(500)

    # ---- 6. toast and This PC popover
    page.evaluate("() => showToast('Motion check.', 'good')")
    page.wait_for_timeout(40)
    tt = page.evaluate("() => getComputedStyle(document.getElementById('toast')).transitionTimingFunction")
    check(SPRING in tt, f"a toast springs in ({tt})")
    page.evaluate("() => pcOpen(true)")
    mc = page.evaluate("() => { const s = getComputedStyle(document.getElementById('machineCard')); return [s.animationName, s.animationTimingFunction] }")
    check(mc[0] == "sheetup" and SPRING in mc[1], f"the This PC details open above the bar with the spring ({mc})")
    page.evaluate("() => pcOpen(false)")

    # ---- 5. the pairing code: six boxes one after another, with Copy
    page.evaluate("() => { const box = document.createElement('div'); box.id = 'pairT'; document.body.appendChild(box); box.innerHTML = pairBlock('482913', {}, 'web'); pairBlockWire(box, () => {}); }")
    pc = page.evaluate("""() => { const d = document.querySelector('#pairT .phdigits'); return {n: d.querySelectorAll('.dg').length, enter: d.classList.contains('enter'),
        delays: [...d.querySelectorAll('.dg')].map(x => getComputedStyle(x).animationDelay), text: d.innerText, label: d.getAttribute('aria-label'),
        copy: !!document.querySelector('#pairT .paircopy')} }""")
    check(pc["n"] == 6 and pc["enter"] and pc["delays"] == ["0s", "0.06s", "0.12s", "0.18s", "0.24s", "0.3s"], f"six digit boxes appear one after another ({pc['delays']})")
    check(pc["text"].strip() == "482 913" and pc["label"] == "Pairing code 4 8 2 9 1 3" and pc["copy"], f"the code still reads 482 913, with Copy ({pc['text']!r})")
    page.evaluate("() => { document.getElementById('pairT').innerHTML = pairBlock('482913', {}, 'app'); }")
    check(not page.evaluate("() => document.querySelector('#pairT .phdigits').classList.contains('enter')"), "the same code drawn again does not replay the entrance")
    page.evaluate("() => document.getElementById('pairT').remove()")

    # ---- 4. the palette's matches glide as you type
    page.evaluate("() => palOpen()")
    page.wait_for_timeout(200)
    page.fill("#palIn", "o")
    page.wait_for_timeout(50)
    page.evaluate("() => { const i = document.getElementById('palIn'); i.value = 'op'; i.dispatchEvent(new Event('input', {bubbles: true})); }")
    pal = page.evaluate("() => [...document.querySelectorAll('#palList .palit')].some(d => d.getAnimations().length > 0)")
    check(pal, "the palette's matches move or fade in as the words change")
    page.keyboard.press("Escape")

    check(not errors, f"no page errors ({errors[:2]})")
    if SHOTS:
        print("frames in", SHOT_DIR)
    b.close()

    # ---- reduced motion: the end state at once, nothing moving
    b, page, errors = start(pw, reduced=True)
    page.wait_for_timeout(400)
    check(not page.evaluate("() => MOTION.staggered.length"), "reduced motion: no stagger")
    BOARD.clear(); BOARD.update(board())
    BOARD["projects"][2].update(state="needs_you", questions=["Should I mill the oats?"], question="Should I mill the oats?", ask_id="a1")
    page.evaluate("() => refreshBoard()")
    page.wait_for_function("() => document.querySelector('#sessList .prow').dataset.id === 'p_c'", timeout=5000)
    page.evaluate("() => termActivate('h2', {quiet: true, noSince: true})")
    page.evaluate("() => { ['a', 'b', 'c'].forEach((t, i) => addQuiet('line ' + t, Date.now() + i)); document.querySelector('#log .qfold .qfoldbtn').click(); }")
    page.evaluate("() => { unseen.add('r1'); updateBell(); openDrawer(true); showToast('Still.', 'good'); toggleRow('p_a'); }")
    rm = page.evaluate("""() => { const anims = document.getAnimations().map(a => (a.animationName || a.transitionProperty || (a.effect && a.effect.target && a.effect.target.className) || '?'));
        const d = getComputedStyle(document.getElementById('drawer'));
        return {anims, drawer: d.transitionDuration, flip: !!document.querySelector('.flipping'), bpop: document.getElementById('bellBadge').classList.contains('bpop'),
                fold: document.querySelector('#log .qfold .qfoldlist').hidden} }""")
    check(rm["anims"] == [] and not rm["flip"] and not rm["bpop"], f"reduced motion: no animation or transition anywhere ({rm['anims'][:5]})")
    check(all(x in ("0s",) for x in rm["drawer"].split(", ")), f"…the sheet has no transition ({rm['drawer']})")
    check(rm["fold"] is False, "…and the fold is simply open")
    check(not errors, f"no page errors with reduced motion ({errors[:2]})")
    b.close()

print(f"\n{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
