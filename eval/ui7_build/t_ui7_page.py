"""Live cards and a quieter conversation (2026-12-18): the seven UI items, in a real (headless) Edge against the
running Luke, with the board, the channels, the session host's state, the phone feed, the inbox and every acting
route stubbed (nothing real is answered, sent or opened; no terminal is attached: WebSocket is replaced). Made-up
projects only. Spoken replies and the microphone off; BroadcastChannel removed so no other Luke window goes to standby.
    LUKE_PAGE_FILE=<worktree>\\interface\\ui\\index.html  python t_ui7_page.py      (system Python, which has Playwright)
Screenshots (git-ignored) go to eval/ui7_build/shots/.
"""
import copy
import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tests"))
from page_file import use_page_file  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
L = "http://127.0.0.1:8750"
SHOTS = HERE / "shots"
SHOTS.mkdir(exist_ok=True)
ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


F = "D:\\Stand In\\"
LONG_CMD = ('git commit -q -m "Merge the phone apps\' HUD and the board fixes into one branch" -m "Co-Authored-By: someone" '
            '&& git log --oneline -3 && for w in agent-a agent-b; do git worktree remove --force $w; done')
NEAR = "You've used 75% of your weekly limit · resets Mon 9:00"
TERM0 = {"seq": 1, "up": True, "sessions": [
    {"id": "h1", "name": "Heron Yard", "folder": F + "Heron Yard", "alive": True, "state": "prompt", "conv": "aaaa1111",
     "usage": {"kind": "near", "line": NEAR},
     "prompt": {"sure": True, "kind": "permission", "title": "Bash command", "command": LONG_CMD, "sig": "s1", "detail": [],
                "options": [{"n": 1, "text": "Yes"}, {"n": 2, "text": "Yes, and don't ask again for git commit commands"},
                            {"n": 3, "text": "No, and tell Claude what to do differently"}]}},
    {"id": "h2", "name": "Wren Mill", "folder": F + "Wren Mill", "alive": True, "state": "prompt", "conv": "bbbb2222",
     "usage": {"kind": "near", "line": NEAR},
     "prompt": {"sure": True, "kind": "question", "title": "☐ Logo", "question": "Which of the four logo iterations do you pick?", "sig": "s2",
                "options": [{"n": 1, "text": "Iteration A"}, {"n": 2, "text": "Iteration B"}, {"n": 3, "text": "Type something."},
                            {"n": 4, "text": "Chat about this"}]}},
    {"id": "h3", "name": "Osprey Bank", "folder": F + "Osprey Bank", "alive": True, "state": "working", "conv": "cccc3333"}]}
BOARD0 = {"projects": [
    {"id": "p_kf", "sid": "kf00aaaa-1111", "name": "Kestrel Forge", "folder": F + "Kestrel Forge", "state": "needs_you", "age_s": 20,
     "summarised": True, "purpose": "A board for the clean trees.", "standing": "Waiting on a choice.",
     "questions": ["Should the clean trees board be built with option A?"], "question": "Should the clean trees board be built with option A?",
     "ask_id": "a1", "turn": "t1"},
    {"id": "p_tq", "sid": "tq00aaaa-2222", "name": "Tern Quay", "folder": F + "Tern Quay", "state": "needs_you", "age_s": 25, "summarised": True,
     "purpose": "Quay works.", "standing": "Merged.", "questions": ["Nothing is waiting on you."], "question": "Nothing is waiting on you.",
     "ask_id": "a2", "turn": "t2"},
    {"id": "p_lf", "sid": "lf00aaaa-3333", "name": "Lark Field", "folder": F + "Lark Field", "state": "needs_you", "age_s": 30, "wait": "permission",
     "wait_sure": True, "wait_s": 12, "wants": "npm publish", "summarised": True, "purpose": "A package.", "standing": "Publishing.",
     "questions": ["It is waiting for your permission to run npm publish in its window."], "ask_id": "a3", "turn": "t3"},
    {"id": "p_hy", "sid": "aaaa1111", "name": "Heron Yard", "folder": F + "Heron Yard", "state": "needs_you", "age_s": 5, "wait": "permission",
     "wait_sure": True, "wait_s": 9, "wants": "git", "summarised": True, "purpose": "A yard.", "standing": "Merging.", "questions": ["It is waiting."],
     "ask_id": "a4", "turn": "t4"},
    {"id": "p_ob", "sid": "cccc3333", "name": "Osprey Bank", "folder": F + "Osprey Bank", "state": "running", "age_s": 3, "summarised": True,
     "purpose": "A bank.", "standing": "Building the release candidate for the store.", "turn": "t5"}]}
CHANNELS = {"channels": [{"id": "ch-kf", "name": "Kestrel Forge", "cwd": F + "Kestrel Forge", "session": "kf00aaaa-1111"}]}
FEED = {"seq": 2, "items": [{"kind": "you", "text": "How is Heron Yard doing?", "seq": 2},
                            {"kind": "event", "event": "asking", "name": "Heron Yard",
                             "text": "Heron Yard is waiting for your answer: " + LONG_CMD, "seq": 2}]}
state = {"term": copy.deepcopy(TERM0), "board": copy.deepcopy(BOARD0)}
posted = []

DAY = 86400000
INIT = """
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
window.WebSocket = class { constructor() { this.readyState = 3; } send() {} close() {} addEventListener() {} };
if (!sessionStorage.getItem('ui7.seeded')) {
  sessionStorage.setItem('ui7.seeded', '1');
  const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
  Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: true, brain: true, askSend: false, appearance: '__SCHEME__' });
  localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('luke.takeCharge', '1'); localStorage.setItem('luke.needsV', '2');
  ['luke.needsSeen','luke.needsAsked','luke.usageWarned','luke.usageSaidAt','luke.quietLines','luke.termCompact','luke.finSeen','luke.toasted'].forEach(k => localStorage.removeItem(k));
  const now = Date.now(), y = now - 2 * __DAY__;
  localStorage.setItem('luke.history', JSON.stringify([
    {role: 'user', content: 'An old question from two days ago', t: y},
    {role: 'assistant', content: 'An old answer from two days ago.', t: y + 1000},
    {role: 'user', content: 'What is on today?', t: now - 60000},
    {role: 'assistant', content: 'Three projects are moving.', t: now - 59000},
    {role: 'user', content: 'Send Heron Yard the plan', t: now - 50000, ph: 1},
    {role: 'assistant', content: 'Heron Yard is waiting for your permission in its tab here.', t: now - 40000, note: 1}]));
}
""".replace("__DAY__", str(DAY))


def jsonr(rt, obj, status=200):
    return rt.fulfill(status=status, content_type="application/json", body=json.dumps(obj))


def route(rt):
    u = rt.request.url
    path = u.split("?")[0]
    if path.endswith("/board"):
        return jsonr(rt, state["board"])
    if path.endswith("/channels"):
        return jsonr(rt, CHANNELS)
    # the user's real projects, notes, folders and names stay out of the test and its screenshots
    if path.endswith("/briefing"):
        return jsonr(rt, {"projects": [], "hours": 1})
    if path.endswith("/sessions") or path.endswith("/projects"):
        return jsonr(rt, {"sessions": [], "projects": []})
    if path.endswith("/memory"):
        return jsonr(rt, {"notes": []})
    if path.endswith("/access"):
        return jsonr(rt, {"folders": []})
    if path.endswith("/vocab"):
        return jsonr(rt, {"words": [], "fixes": []})
    if "/session_detail" in u or path.endswith("/brain/memory") or path.endswith("/brain/context"):
        return jsonr(rt, {})
    if "/term/state" in u:
        return jsonr(rt, state["term"])
    if "/term/since" in u:
        return jsonr(rt, {"ok": False})
    if "/term/answer" in u:
        posted.append(("term/answer", rt.request.post_data_json))
        return jsonr(rt, {"ok": True, "cleared": True, "option": {"text": "Yes"}})
    if "/phonelink/answer" in u:
        posted.append(("phonelink/answer", rt.request.post_data_json))
        return jsonr(rt, {"ok": True})
    if "/phonelink/away" in u:
        posted.append(("away", rt.request.post_data_json))
        return jsonr(rt, {"ok": True, "on": False})
    if "/phonelink/inbox" in u:
        return jsonr(rt, {"items": [], "away": {"on": True}})
    if "/phonelink/feed" in u:
        return jsonr(rt, FEED)
    if "/session_send" in u:
        posted.append(("session_send", rt.request.post_data_json))
        return jsonr(rt, {"ok": True, "name": "Kestrel Forge"})
    if any(x in u for x in ("/term/open", "/term/send", "/term/close", "/term/forget", "/session_start", "/term/notify",
                            "/chat/completions", "/speak", "/phonelink/reply", "/phonelink/lines", "/phonelink/page",
                            "/project_activity", "/phonelink/gist", "/brain/")):
        return jsonr(rt, {})
    return rt.continue_()


def run(scheme, width, height, full):
    state["term"], state["board"] = copy.deepcopy(TERM0), copy.deepcopy(BOARD0)
    posted.clear()
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge", headless=True)
        ctx = b.new_context(viewport={"width": width, "height": height}, color_scheme=scheme)
        ctx.add_init_script(INIT.replace("__SCHEME__", scheme))
        ctx.route("**/*", route)
        use_page_file(ctx)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
        page.goto(L + "/", wait_until="domcontentloaded")
        page.wait_for_function("() => typeof cardsRender === 'function' && document.querySelectorAll('#sessList .prow').length >= 4", timeout=60000)
        page.wait_for_function("() => typeof TERM !== 'undefined' && TERM.rows && TERM.rows.length === 3", timeout=30000)
        page.evaluate("() => { renderBoard(); cardsRender(); }")
        page.wait_for_timeout(300)
        tag = f"{scheme}-{width}"
        if not full:
            page.wait_for_timeout(800)
            page.screenshot(path=str(SHOTS / f"{tag}-luke.png"))
            if width < 900:
                page.evaluate("() => showView('projects')")
                page.wait_for_timeout(300)
                page.screenshot(path=str(SHOTS / f"{tag}-projects.png"))
                page.evaluate("() => showView('sessions')")
                page.wait_for_timeout(300)
                page.screenshot(path=str(SHOTS / f"{tag}-sessions.png"))
            check(not errors, f"[{tag}] no console or page errors ({errors[:2]})")
            b.close()
            return

        def cards():
            return page.evaluate("() => [...document.querySelectorAll('#cards .lcard')].map(e => ({k: e.dataset.key, kind: (e.className.match(/k-(\\w+)/)||[])[1], "
                                 "title: e.querySelector('.lctitle').textContent, btns: [...e.querySelectorAll('.cbtn')].map(b => b.textContent + (b.disabled ? '(off)' : ''))}))")

        def card(name):
            return next((c for c in cards() if c["title"].startswith(name)), None)

        cs = cards()
        print("cards:", [(c["kind"], c["title"], c["btns"]) for c in cs])
        # 1. one card per project, the right kinds, never in the chat
        check(len([c for c in cs if c["title"].startswith("Heron Yard")]) == 1, "one card for Heron Yard (its screen and the board agree on one)")
        hy = card("Heron Yard")
        check(hy and hy["kind"] == "perm" and hy["title"] == "Heron Yard wants to run three commands", f"permission card titled by its commands ({hy and hy['title']!r})")
        check(hy and hy["btns"][:3] == ["Allow", "Deny", "Open"], f"Allow / Deny / Open ({hy and hy['btns']})")
        li = page.evaluate("() => [...document.querySelectorAll('#cards .lcard[aria-label^=Heron] .lccmds li')].map(l => [l.textContent, getComputedStyle(l.querySelector('.ltx')||l).whiteSpace, Math.round(l.getBoundingClientRect().height)])")
        print("commands:", li)
        check(len(li) >= 3 and li[0][0].startswith("git commit") and li[1][0] == "git log --oneline -3" and li[2][0].startswith("for w in"),
              "the three commands are listed one per line")
        check(len(li) == 3 and all(x[2] <= 30 and x[1] == "nowrap" for x in li), "each command takes one line (long ones end in …)")
        wm = card("Wren Mill")
        check(wm and wm["kind"] == "ask" and wm["btns"][:2] == ["Iteration A", "Iteration B"] and "Type something." not in wm["btns"]
              and "Chat about this" not in wm["btns"] and "Reply…" in wm["btns"], f"AskUserQuestion options as buttons, own answer as Reply… ({wm and wm['btns']})")
        kf = card("Kestrel Forge")
        check(kf and kf["kind"] == "question" and kf["btns"][:3] == ["Yes", "No", "Reply…"], f"a yes/no question: Yes / No / Reply… on the card ({kf and kf['btns']})")
        lf = card("Lark Field")
        check(lf and lf["kind"] == "perm" and "Allow" not in lf["btns"], "a permission in a window of its own: a card, nothing to press here")
        check(card("Tern Quay") is None, "“Nothing is waiting on you.” is not a question: no card")
        tq = page.evaluate("() => { const r=[...document.querySelectorAll('#sessList .prow')].find(e => e.querySelector('.pname').textContent==='Tern Quay'); return r ? [r.querySelector('.pq').textContent, r.querySelector('.pacts').textContent] : null }")
        check(tq and tq[0] == "" and "Answer" not in tq[1], f"…and its row shows no question and no Answer ({tq})")
        row_kf = page.evaluate("() => { const r=[...document.querySelectorAll('#sessList .prow')].find(e => e.querySelector('.pname').textContent==='Kestrel Forge'); return [...r.querySelectorAll('.pacts .pbtn')].map(b => b.textContent) }")
        check(row_kf[:3] == ["Yes", "No", "Reply…"], f"the board row has Yes / No / Reply… too ({row_kf})")

        # notices are said (history), never chat messages; usage once for the account
        page.wait_for_function("() => history.some(m => m.note && /usage limit/.test(m.content))", timeout=40000)
        page.wait_for_timeout(4000)
        notes = page.evaluate("() => history.filter(m => m.note).map(m => m.content)")
        print("notes:", notes)
        msgs = page.evaluate("() => [...document.querySelectorAll('#log .msg')].map(m => m.querySelector('.body').textContent)")
        check(not any(("waiting" in m or "is asking" in m or "usage limit" in m or "questions for you" in m) for m in msgs), f"no notice in the chat log ({msgs[-3:]})")
        check(any("Kestrel Forge" in n for n in notes), "Kestrel Forge's question was said (kept for the model)")
        use = [n for n in notes if "usage limit" in n]
        check(len(use) == 1 and use[0] == "Your Claude account is near its usage limit.", f"usage said once for two sessions, naming no session ({use})")
        uc = page.evaluate("() => [...document.querySelectorAll('#cards .lcard.k-usage')].map(e => e.textContent)")
        check(len(uc) == 1 and "75% of your weekly limit" in uc[0], "one usage card with Claude Code's own words")
        check(page.evaluate("() => !document.querySelector('#log .askrow')"), "no Answer / Later rows in the log")

        # 6. long things shorten, and expand
        lt = page.evaluate("() => { const l=document.querySelector('#cards .lcard[aria-label^=Heron] .lccmds li.lt'); const b=l.querySelector('.ltb'); const a=[b.getAttribute('aria-expanded'), b.getAttribute('aria-label')]; b.click(); return [a, b.getAttribute('aria-expanded'), l.classList.contains('open'), getComputedStyle(l.querySelector('.ltx')).whiteSpace, b.tagName] }")
        check(lt[0] == ["false", "Show all"] and lt[1] == "true" and lt[2] and lt[3] == "pre-wrap" and lt[4] == "BUTTON", f"a long command: one line, a button expands it ({lt})")

        page.screenshot(path=str(SHOTS / f"{scheme}-{width}-cards.png"))
        # 3. Allow presses the right option; optimistic "· Answered"; then resolved into one quiet line
        page.locator("#cards .lcard.k-perm", has_text="Heron Yard").locator(".cbtn", has_text="Allow").click()
        page.wait_for_timeout(400)
        check(("term/answer", {"id": "h1", "sig": "s1", "n": 1}) in posted, f"Allow pressed 1 in Heron Yard with its sig ({posted})")
        hy = card("Heron Yard")
        check(hy and hy["title"].endswith("· Answered") and all(x.endswith("(off)") for x in hy["btns"]), f"optimistic · Answered, buttons off ({hy})")
        state["term"]["sessions"][0].update(state="working", prompt=None)
        state["term"]["seq"] = 2
        state["board"]["projects"][3].update(state="running", wait="", questions=[], ask_id="")
        page.evaluate("() => termRefresh().then(() => refreshBoard())")
        page.wait_for_timeout(3200)
        page.evaluate("() => cardsRender()")
        check(card("Heron Yard") is None, "the card goes when the prompt is gone")
        ql = page.evaluate("() => [...document.querySelectorAll('#log .qline')].map(q => q.textContent)")
        check(any(q.startswith("Heron Yard — allowed") for q in ql), f"…leaving one quiet line in the log ({ql})")

        # AskUserQuestion: an option button presses that number
        page.locator("#cards .lcard.k-ask").locator(".cbtn", has_text="Iteration B").click()
        page.wait_for_timeout(300)
        check(("term/answer", {"id": "h2", "sig": "s2", "n": 2}) in posted, "Iteration B pressed 2 in Wren Mill")
        page.locator("#cards .lcard.k-ask").locator(".cbtn", has_text="Reply…").count()

        # yes/no on the card goes to the conversation that asked
        page.locator("#cards .lcard.k-question").locator(".cbtn", has_text="Yes").click()
        page.wait_for_timeout(1200)
        sent = [p for p in posted if p[0] == "session_send"]
        check(sent and sent[-1][1] == {"to": "ch-kf", "text": "Yes."}, f"Yes went to Kestrel Forge's own conversation ({sent})")
        kf = card("Kestrel Forge")
        check(kf and "· Answered" in kf["title"] and all(x.endswith("(off)") for x in kf["btns"]), f"its buttons are off at once ({kf})")
        row_kf = page.evaluate("() => { const r=[...document.querySelectorAll('#sessList .prow')].find(e => e.querySelector('.pname').textContent==='Kestrel Forge'); return [r.querySelector('.ptag').textContent, [...r.querySelectorAll('.pacts .pbtn')].map(b => b.textContent)] }")
        check(row_kf[0] == "Answered" and "Yes" not in row_kf[1] and "Answer" not in row_kf[1], f"…and on its row: no stale Yes / No / Answer ({row_kf})")
        reply_msgs = page.evaluate("() => [...document.querySelectorAll('#log .msg')].slice(-2).map(m => m.querySelector('.body').textContent)")
        check(any("passed that to Kestrel Forge" in m for m in reply_msgs), f"his reply to your answer is in the conversation ({reply_msgs})")
        # a newer report (ask_id changes) with the same question is not stale: buttons come back only for the new one after it left
        state["board"]["projects"][0].update(state="done", questions=[], ask_id="")
        page.evaluate("() => refreshBoard()")
        page.wait_for_timeout(3200)
        page.evaluate("() => cardsRender()")
        check(card("Kestrel Forge") is None, "the question's card goes once the row has left Needs you")

        # 4. the terminal summary line
        def summ():
            return page.evaluate("() => { const s=document.getElementById('termSum'); return s && !s.hidden ? s.querySelector('.tstext').textContent : '' }")
        page.evaluate("() => termActivate('h3', {quiet:true, noSince:true})")
        page.wait_for_timeout(200)
        check(summ().startswith("Working · Building the release candidate") and (summ().endswith("need you") or summ().endswith("needs you")),
              f"working: state · gist · who needs you ({summ()!r})")
        page.evaluate("() => termActivate('h2', {quiet:true, noSince:true})")
        page.wait_for_timeout(200)
        check(summ() == "Asking you: Which of the four logo iterations do you pick?", f"asking: the question ({summ()!r})")
        state["term"]["sessions"][2].update(state="input")
        state["term"]["seq"] = 3
        page.evaluate("() => termRefresh().then(() => termActivate('h3', {quiet:true, noSince:true}))")
        page.wait_for_timeout(400)
        check(summ().startswith("Ready for your next message"), f"ready: ({summ()!r})")
        state["term"]["sessions"][2].update(state="prompt", prompt={"sure": True, "kind": "permission", "command": "npm test", "sig": "s9",
                                                                    "options": [{"n": 1, "text": "Yes"}, {"n": 2, "text": "No"}]})
        state["term"]["seq"] = 4
        page.evaluate("() => termRefresh()")
        page.wait_for_timeout(400)
        page.evaluate("() => termFoot()")
        check(summ() == "Waiting for your permission: npm test", f"permission: the command ({summ()!r})")
        cb = page.evaluate("() => { const b=document.getElementById('termCompact'); const a=b.getAttribute('aria-expanded'); b.click(); return [a, b.getAttribute('aria-expanded'), b.textContent, document.getElementById('termPane').classList.contains('compact'), getComputedStyle(document.getElementById('termBody')).display, localStorage.getItem('luke.termCompact')] }")
        check(cb == ["true", "false", "Expand", True, "none", "1"], f"Compact hides the terminal, remembered ({cb})")
        page.screenshot(path=str(SHOTS / f"{scheme}-{width}-terminal-compact.png"))
        page.evaluate("() => document.getElementById('termCompact').click()")

        # 5. the header (changed on purpose, 2026-12-19: one row; the chips for focus, provider and mic are gone, Away is a
        #    small control among the right-hand buttons shown only while on, the inbox count is the Alerts badge)
        page.evaluate("() => { setFocus('Kestrel Forge', 'D:\\\\Stand In\\\\Kestrel Forge'); statusArea(); }")
        page.wait_for_timeout(2200)
        st = page.evaluate("() => ({state: stateRaw(), word: document.getElementById('statetext').textContent, chips: !!document.getElementById('stMore') || !!document.getElementById('stProv') || !!document.getElementById('stMic'), "
                           "focusShown: document.getElementById('focusTag').getBoundingClientRect().width > 0, away: document.getElementById('stAway').hidden ? '' : document.getElementById('stAway').textContent.trim(), "
                           "inToggles: !!document.getElementById('stAway').closest('.toggles'), pressed: document.getElementById('stAway').getAttribute('aria-pressed'), tele: document.getElementById('tele').textContent, "
                           "line: document.getElementById('statusLine').textContent, strip: !!document.querySelector('.composer #inboxBar'), focusRow: !!document.querySelector('.prow.focus')})")
        print("toolbar:", st)
        check(not st["chips"] and not st["focusShown"], "no status chips in the header (focus, provider, mic)")
        check(st["focusRow"], "the focus stays visible in Work in progress")
        check("via Claude" not in st["tele"] and "Mic off" not in st["line"], f"the provider is not in the date line, the mic state not under the composer ({st['tele']!r})")
        check(st["away"] == "Away" and st["pressed"] == "true" and st["inToggles"], "Away is a small control among the header's buttons")
        check(not st["strip"], "no inbox strip above the composer")
        check(st["state"] == st["state"].upper(), f"#statetext still carries the state key ({st['state']!r})")
        page.click("#stAway")
        page.wait_for_timeout(500)
        check(("away", {"on": False}) in posted, "the header's Away control turns it off")

        # 7. history: phone icon, Show earlier, no divider
        h = page.evaluate("() => ({icons: [...document.querySelectorAll('#log .phico')].map(i => i.getAttribute('aria-label')), meta: [...document.querySelectorAll('#log .meta')].map(m => m.textContent), "
                          "btn: (document.getElementById('showEarlier')||{}).textContent, hidden: (document.getElementById('logEarlier')||{}).hidden, divider: !!document.querySelector('#log .divider'), "
                          "first: document.querySelector('#log').firstElementChild.id, notes: [...document.querySelectorAll('#log .msg .body')].some(b => b.textContent.includes('waiting for your permission in its tab'))})")
        print("history:", h)
        check(h["icons"] and h["icons"][0] == "from your phone" and not any("phone" in m for m in h["meta"]), "a phone message has the phone icon, not a caption")
        check(h["btn"] == "Show earlier (2)" and h["hidden"] is True and h["first"] == "showEarlier", "older than today is folded behind Show earlier at the top")
        check(not h["divider"], "no “earlier conversation” divider")
        check(not h["notes"], "a notice kept in the history is not drawn as a message on reload")
        page.click("#showEarlier")
        check(page.evaluate("() => !document.getElementById('logEarlier').hidden && document.getElementById('showEarlier').getAttribute('aria-expanded')==='true'"), "Show earlier opens it")
        page.evaluate("() => { PH.seq = 1; PH.paired = 1; return phoneSeen({paired: 1, seq: 2}); }")
        page.wait_for_timeout(600)
        pm = page.evaluate("() => [...document.querySelectorAll('#log .msg')].slice(-3).map(m => [m.querySelector('.body').textContent, (m.querySelector('.phico')||{getAttribute(){return ''}}).getAttribute('aria-label')])")
        check(["How is Heron Yard doing?", "from your phone"] in pm, f"a phone turn arrives with the icon ({pm})")
        check(not any("waiting for your answer" in x[0] for x in pm), "a phone feed event (asking) is not a chat message")

        # the done card: a finished long run
        page.evaluate("() => cardDone([{name: 'Tern Quay', folder: 'D:\\\\Stand In\\\\Tern Quay'}])")
        d = card("Tern Quay")
        check(d and d["kind"] == "done", "a finished run is a short-lived card")
        page.screenshot(path=str(SHOTS / f"{scheme}-{width}-after.png"))
        check(not errors, f"no console or page errors ({errors[:3]})")
        b.close()


run("dark", 1400, 900, True)
for sch in ("light", "dark"):
    run(sch, 1400, 900, False)
    run(sch, 390, 844, False)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
