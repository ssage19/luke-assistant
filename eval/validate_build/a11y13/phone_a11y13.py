"""Check 6 (1.3 validation): accessibility and contrast of every new 1.3 screen of the web phone app, in a real browser.

The app is served by the real luke_phone listener against eval/webapp_build/standin.py's stand-ins (made-up names;
nothing real is read, nothing reaches Luke or a phone). Paired with a code per context, as t_webapp_page.py does.

Screens: Today (next, calendar, mail, your list with Add, results, the brief, the footer), reminder cards (Later…
open) and the workbench result card in the Luke tab, a list change's line with Undo, the conversation's hand-off line
with Open Session, a session's "Continue on PC", Settings › More › Connections and Scheduled, the Record (Actions and
Sent out). Each in dark (the app's default) and light, at 390 x 844, plus dark with reduced motion:
names on every control, 44 px targets, a visible focus ring on every Tab stop (and its contrast, 3:1), every visible
text >= 4.5:1 (composited over every background behind it, opacity included), nothing clickable that is no control,
and under reduced motion nothing running.

    python phone_a11y13.py            (the system Python)   -> phone_a11y13.json beside it
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "eval" / "webapp_build"))
import standin  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
PORT = 18862
P = standin.start(PORT)
standin.stub_connections_and_handoff()
from playwright.sync_api import sync_playwright  # noqa: E402

BASE = f"http://127.0.0.1:{PORT}"
APP = BASE + "/phone/app/"
AUDIT = (HERE / "audit.js").read_text(encoding="utf-8")
T = standin.T13
now = time.time()
T["tasks"][:] = [
    {"id": "t00000001", "text": "Call the garage", "kind": "reminder", "due": now - 60, "due_label": "Today 17:00", "state": "open",
     "overdue": False, "fired_t": now - 30, "every": None},
    {"id": "t00000002", "text": "Buy stamps", "kind": "task", "due": None, "due_label": "", "state": "open", "overdue": False,
     "fired_t": None, "every": None},
    {"id": "t00000003", "text": "Water the plants", "kind": "reminder", "due": now - 7200, "due_label": "Today 08:00", "state": "open",
     "overdue": True, "fired_t": now - 7000, "every": None}]
import copy  # noqa: E402
TASKS0 = copy.deepcopy(T["tasks"])
T["jobs"][:] = [{"id": "w1a2b3c", "name": "Budget", "state": "done", "created": now - 600, "instruction": "make a budget",
                 "files": ["in/oct.csv"], "result": {"t": now - 60, "new": ["out/budget.xlsx", "out/notes.md"], "changed": []},
                 "copied_t": None, "line": "2 new files; waiting for you to copy back", "summary": "2 new files", "session_id": "host:kf1"}]
T["runs"][:] = [{"id": "r1234abcd", "name": "Heron Yard", "started": now - 4000, "ended": now - 100, "state": "finished",
                 "line": "Heron Yard's 02:00 run finished: 3 commits.", "summary": "", "commits": 3, "alive": True, "session_id": "host:kf1"}]
T["timed"][:] = [{"id": "0123456789", "line": "Every day at 02:00 I'll start a new session in Heron Yard: “Run the tests.”, with away mode's checks on.",
                  "then": "session", "name": "Heron Yard", "next": now + 3600, "next_label": "Tomorrow 02:00", "every": True}]
T["conns"][:] = [{"id": "c1", "name": "Work mail", "kind": "mail", "on": True, "last": {"ok": True, "t": now - 300}},
                 {"id": "c2", "name": "Family calendar", "kind": "calendar", "on": True, "last": {"ok": False, "t": now - 60}}]
T["ledger"] = {"actions": [
    {"id": "a0000000001", "t": now - 3000, "t_hm": "08:12", "t_label": "Today 08:12", "kind": "act", "action": "tell", "line": "Told Heron Yard: “merge the branch”",
     "who": "phone", "said": "tell heron yard to merge the branch", "name": "Heron Yard", "result": "ok", "undo": None, "undone": False, "can_undo": False},
    {"id": "a0000000002", "t": now - 2000, "t_hm": "08:29", "t_label": "Today 08:29", "kind": "act", "action": "away", "line": "Away mode on",
     "who": "pc", "said": "", "name": "", "result": "ok", "undo": None, "undone": True, "can_undo": False},
    {"id": "a0000000003", "t": now - 1000, "t_hm": "08:45", "t_label": "Today 08:45", "kind": "act", "action": "tell", "line": "Couldn't pass in: “deploy it”",
     "who": "schedule", "said": "", "name": "Larch Point", "result": "failed", "undo": None, "undone": False, "can_undo": False}],
    "sent": [{"id": "s1", "t": now - 2500, "t_hm": "08:20", "t_label": "Today 08:20", "purpose": "reply", "provider": "Claude", "model": "Sonnet",
              "origin": "phone", "sources": ["Work mail", "memory"], "items": ["m:c1:0.12"], "chars": 1234, "profile": True, "withheld": ["Diary"]}]}
T["today"] = {"v": 1, "t": now, "day_label": "Monday 21 December",
              "next": {"id": "e:c2:1", "title": "Stand-up", "start": now + 25 * 60, "start_hm": "08:55", "end": now + 40 * 60, "end_hm": "09:10",
                       "in_s": 25 * 60, "where": "Room 2", "now": False},
              "calendar": {"items": [
                  {"id": "e:c2:0", "title": "Early sync", "start_hm": "07:00", "end_hm": "07:30", "all_day": False, "where": "", "overlaps": [], "now": False, "past": True},
                  {"id": "e:c2:1", "title": "Stand-up", "start_hm": "08:55", "end_hm": "09:10", "all_day": False, "where": "Room 2", "overlaps": ["e:c2:2"], "now": False, "past": False},
                  {"id": "e:c2:2", "title": "Dentist", "start_hm": "09:00", "end_hm": "09:30", "all_day": False, "where": "", "overlaps": ["e:c2:1"], "now": False, "past": False}],
                  "errors": ["Family calendar"]},
              "mail": {"items": [{"id": "m:c1:0.12", "from_name": "Robin", "from_addr": "robin@example.com", "subject": "Invoice for December",
                                  "t": now - 900, "date_hm": "07:41", "unread": True, "tier": "person", "why": "you have written to Robin"}],
                       "counts": {"person": 1, "direct": 0, "cc": 3, "fyi": 2}, "errors": []},
              "tasks": {"overdue": [], "today": [], "later": 0, "done_today": 0},
              "projects": {"needs_you": [{"id": "a1b2c3d4", "name": "Kestrel Forge", "questions": ["Do you approve the two fixes?"], "wait": ""}],
                           "overnight": [{"id": "b7c8d9e0", "name": "Heron Yard", "did": "Rewrote the planner's tests.", "standing": "", "last_t": now - 20000}],
                           "running": []},
              "results": [{"kind": "schedule", "id": "r1234abcd", "name": "Heron Yard", "t": now - 100, "state": "finished", "state_word": "Finished",
                           "line": "Heron Yard's 02:00 run finished: 3 commits.", "term": "kf1", "alive": True, "actions": ["open"]},
                          {"kind": "schedule", "id": "r9", "name": "Wren Mill", "t": now - 900, "state": "missed", "state_word": "Missed",
                           "line": "I was off at 02:00, so Wren Mill's run didn't happen.", "term": "", "alive": False, "actions": []}],
              "sources": [{"kind": "calendar", "name": "Family calendar", "in_brief": True, "policy": "", "ok": False}],
              "privacy": "For the spoken brief, subjects, senders and event titles go to Claude; message bodies never."}

FAILS, RES = [], {"screens": {}}


def note(scr, k, v):
    RES["screens"].setdefault(scr, {})[k] = v


def fail(scr, what):
    FAILS.append(f"{scr}: {what}")
    print("FAIL " + scr + ": " + what, flush=True)


def ok(scr, what):
    print("ok   " + scr + ": " + what, flush=True)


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


def audit(page, scr, sel, reduced):
    page.evaluate("s => { const e=document.querySelector(s); if(e) e.scrollIntoView({block:'nearest'}); }", sel)
    page.wait_for_timeout(300)
    if not page.evaluate("s => [...document.querySelectorAll(s)].some(e => __a11y.visible(e))", sel):
        fail(scr, f"the screen did not show ({sel})")
        return
    ctr = page.evaluate("s => __a11y.controls(s)", sel)
    unnamed = [c for c in ctr if not c["named"]]
    (fail if unnamed else ok)(scr, f"{len(ctr)} controls, every one named" + (f" — unnamed: {unnamed[:5]}" if unnamed else ""))
    small = [c for c in ctr if (c["w"] < 44 or c["h"] < 44) and c["tag"] != "textarea"]
    (fail if small else ok)(scr, "every target at least 44 x 44" + (f" — small: {small[:8]}" if small else ""))
    note(scr, "controls", len(ctr))
    if unnamed:
        note(scr, "unnamed", unnamed)
    if small:
        note(scr, "small", small)
    txt = page.evaluate("s => __a11y.contrast(s)", sel)
    low = [t for t in txt if t["ratio"] < 4.5 and not t["disabled"] and not t["unknown"]]
    unk = [t for t in txt if t["unknown"]]
    worst = min([t["ratio"] for t in txt if not t["disabled"] and not t["unknown"]] or [99])
    (fail if low else ok)(scr, f"{len(txt)} texts, every one >= 4.5:1 (lowest {worst})" + (f" — under: {low[:8]}" if low else ""))
    note(scr, "lowest_text", worst)
    if low:
        note(scr, "low_text", low)
    if unk:
        note(scr, "contrast_unknown", unk[:10])
        print(f"note {scr}: {len(unk)} texts over a background that could not be computed: {unk[:2]}")
    page.evaluate("s => __a11y.baseline(s)", sel)
    stops = page.evaluate("s => __a11y.focusables(s).length", sel)
    noring, lowring, seen = [], [], []
    if stops:
        page.keyboard.press("Shift")
        page.evaluate("s => __a11y.focusables(s)[0].focus()", sel)
        hops = 0
        while hops < 80:
            info = page.evaluate("s => __a11y.focusInfo(s)", sel)
            if not info or not info["inside"] or info["what"] in seen:
                break
            seen.append(info["what"])
            if not info["ring"]:
                noring.append(info["what"])
            elif info["ringRatio"] is not None and info["ringRatio"] < 3:
                lowring.append((info["what"], info["ringRatio"]))
            page.keyboard.press("Tab")
            hops += 1
        rest = page.evaluate("s => __a11y.focusables(s).filter(e => !e.dataset.a11yVisited).length", sel)
        for _ in range(rest):
            page.keyboard.press("Shift")
            page.evaluate("s => __a11y.focusables(s).filter(e => !e.dataset.a11yVisited)[0].focus()", sel)
            info = page.evaluate("s => __a11y.focusInfo(s)", sel)
            if info and not info["ring"]:
                noring.append(info["what"] + " (not in the Tab walk)")
            elif info and info["ringRatio"] is not None and info["ringRatio"] < 3:
                lowring.append((info["what"], info["ringRatio"]))
        (fail if noring else ok)(scr, f"{stops} focusable ({len(seen)} in one Tab walk), each with a visible ring" + (f" — none on: {noring[:6]}" if noring else ""))
        (fail if lowring else ok)(scr, "every ring >= 3:1 against what is behind it" + (f" — low: {lowring[:6]}" if lowring else ""))
        if noring:
            note(scr, "no_ring", noring)
        if lowring:
            note(scr, "low_ring", lowring)
        page.evaluate("() => { document.activeElement && document.activeElement.blur(); document.querySelectorAll('[data-a11y-visited]').forEach(e => delete e.dataset.a11yVisited); }")
    cl = page.evaluate("s => __a11y.clickables(s)", sel)
    (fail if cl else ok)(scr, "nothing clickable that is not a control" + (f" — {cl[:6]}" if cl else ""))
    if cl:
        note(scr, "clickable_not_control", cl)
    if reduced:
        page.wait_for_timeout(500)
        m = page.evaluate("s => __a11y.motion(s)", sel)
        (fail if m["anims"] else ok)(scr, "reduced motion: nothing animating" + (f" — running: {m['anims'][:5]}" if m["anims"] else ""))
        if m["trans"]:
            note(scr, "reduced_transitions_left", m["trans"][:12])
            print(f"note {scr}: reduced motion leaves {len(m['trans'])} declared: {m['trans'][:4]}")


def run(br, scheme, reduced):
    tag = f"phone-{scheme}-390" + ("-reduced" if reduced else "")
    T["tasks"][:] = copy.deepcopy(TASKS0)
    ctx = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2, color_scheme=scheme,
                         reduced_motion="reduce" if reduced else "no-preference",
                         user_agent="Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36")
    ctx.add_init_script(AUDIT)
    if scheme == "light":
        ctx.add_init_script("try{ localStorage.setItem('luke.appearance','light'); }catch(e){}")
    errs = []
    page = ctx.new_page()
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.goto(APP)
    page.wait_for_selector("#v-pair:not([hidden])")
    page.fill("#pairCode input >> nth=0", P.make_code()["code"])
    page.click("#pairBtn")
    page.wait_for_selector("#v-luke:not([hidden])", timeout=15000)
    bg = page.evaluate("getComputedStyle(document.body).backgroundColor")
    note(tag, "body_background", bg)

    def s(name):
        return f"{tag} {name}"

    # ---- the Luke tab: reminder cards (Later… open), the result card, the hand-off line, a list change's Undo line
    P.add_feed({"kind": "event", "event": "reminder", "task_id": "t00000001", "text": "Call the garage", "due": now - 60,
                "due_label": "Today 17:00", "line": "Reminder: Call the garage."}, phone=True)
    P.add_feed({"kind": "event", "event": "result", "job_id": "w1a2b3c", "name": "Budget", "text": "Budget is done: 2 new files."}, phone=True)
    P.add_feed({"kind": "event", "event": "result", "run_id": "r1234abcd", "name": "Heron Yard", "text": "Heron Yard's 02:00 run finished: 3 commits."}, phone=True)
    P.add_feed({"kind": "event", "event": "handoff", "to": "phone", "session_id": "host:kf1", "project_id": "a1b2c3d4", "name": "Kestrel Forge",
                "text": "Continue Kestrel Forge on your phone."}, phone=True)
    until(lambda: page.locator("#cards .lcard.k-reminder").count() >= 2 and page.locator("#cards .lcard.k-result").count() == 1, 10)
    if page.locator("#cardsMore").count() and page.is_visible("#cardsMore") and page.get_attribute("#cardsMore", "aria-expanded") == "false":
        page.click("#cardsMore")
    card3 = page.locator("#cards .lcard.k-reminder", has_text="Water the plants")
    if card3.count():
        card3.first.locator("button:has-text('Later…')").click()
    page.wait_for_timeout(400)
    audit(page, s("reminder cards"), "#cards .lcard.k-reminder", reduced)
    audit(page, s("workbench result card"), "#cards .lcard.k-result", reduced)
    page.screenshot(path=str(HERE / "shots" / f"{tag}-cards.png"))
    until(lambda: page.locator("#convo .msg.luke:has-text('Continue Kestrel Forge on your phone.')").count() == 1, 8)
    page.locator("#convo .msg.luke:has-text('Continue Kestrel Forge on your phone.')").first.evaluate("e => e.setAttribute('data-a11y-pick','ho')")
    audit(page, s("hand-off line (Open Session)"), "[data-a11y-pick=ho]", reduced)
    if until(lambda: page.locator("#convo .msg.luke:has-text('02:00 run finished')").count() >= 1, 5):
        page.locator("#convo .msg.luke:has-text('02:00 run finished')").first.evaluate("e => e.setAttribute('data-a11y-pick','run')")
        audit(page, s("scheduled result line"), "[data-a11y-pick=run]", reduced)
    else:
        fail(s("scheduled result line"), "no line for the scheduled run's result")
    # a list change: Done on a card leaves a quiet line; Snooze leaves a line with Undo
    c1 = page.locator("#cards .lcard.k-reminder", has_text="Call the garage")
    if c1.count():
        c1.first.locator("button:has-text('Snooze 10 min')").click()
    until(lambda: page.locator("#convo .qline .qundo").count() >= 1, 8)
    page.evaluate("() => { const b=[...document.querySelectorAll('#convo .qfold button, #convo button')].find(x=>/^Show$/.test(x.textContent.trim())); if(b) b.click(); }")
    page.wait_for_timeout(400)
    if page.locator("#convo .qline:has(.qundo)").count():
        audit(page, s("list change line (Undo)"), "#convo .qline:has(.qundo)", reduced)
    else:
        fail(s("list change line (Undo)"), "no quiet line with Undo appeared after Snooze")
    # ---- a session: Continue on PC
    page.locator("#convo .msg.luke:has-text('Continue Kestrel Forge on your phone.') button:has-text('Open Session')").last.click()
    if until(lambda: page.is_visible("#v-session") and page.is_visible("#sessHand"), 8):
        page.evaluate("() => document.activeElement && document.activeElement.blur()")
        audit(page, s("session: Continue on PC"), "#sessHand", reduced)
    else:
        fail(s("session: Continue on PC"), "the session view or #sessHand did not show")
    # ---- Today
    page.click("#tabs button[data-tab=today]")
    until(lambda: page.is_visible("#tdIn"), 8)
    if page.locator("#tdBriefBtn").count():
        page.click("#tdBriefBtn")
    page.fill("#tdAdd", "") if page.locator("#tdAdd").count() else None
    page.wait_for_timeout(500)
    audit(page, s("Today"), "#v-today", reduced)
    page.screenshot(path=str(HERE / "shots" / f"{tag}-today.png"), full_page=True)
    # ---- Settings › More: Connections and Scheduled
    page.click("#tabs button[data-tab=settings]")
    if page.get_attribute("#setMore", "open") is None:
        page.click("#setMore > summary")
    until(lambda: page.locator("#connList .cell").count() == 2 and page.locator("#schedList .cell").count() == 1, 8)
    page.wait_for_timeout(400)
    audit(page, s("Settings › Connections"), "#connWrap", reduced)
    audit(page, s("Settings › Scheduled"), "#schedWrap", reduced)
    audit(page, s("Settings › Record link"), "#recordBtn", reduced)
    page.screenshot(path=str(HERE / "shots" / f"{tag}-settings.png"), full_page=True)
    # ---- the Record
    page.click("#recordBtn")
    until(lambda: page.is_visible("#v-record") and page.locator("#recList .rec-row").count() >= 2, 8)
    page.wait_for_timeout(300)
    audit(page, s("Record (actions)"), "#v-record", reduced)
    page.screenshot(path=str(HERE / "shots" / f"{tag}-record.png"), full_page=True)
    page.click("#recTabSent")
    until(lambda: "1,234 characters" in page.text_content("#recList"), 6)
    audit(page, s("Record (sent out)"), "#v-record", reduced)
    # ---- the tab bar (Today is new: five tabs)
    audit(page, s("tab bar"), "#tabs", reduced)
    if errs:
        fail(tag, f"console errors: {errs[:3]}")
    note(tag, "errors", errs[:6])
    ctx.close()


def main():
    (HERE / "shots").mkdir(exist_ok=True)
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge", headless=True)
        for scheme, reduced in (("dark", False), ("light", False), ("dark", True)):
            try:
                run(br, scheme, reduced)
            except Exception as e:  # noqa: BLE001
                fail(f"phone-{scheme}{'-reduced' if reduced else ''}", f"run stopped: {str(e)[:400]}")
        br.close()
    RES["fails"] = FAILS
    (HERE / "phone_a11y13.json").write_text(json.dumps(RES, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\n{len(FAILS)} failures")
    for f in FAILS:
        print("  - " + f[:400])
    os._exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
