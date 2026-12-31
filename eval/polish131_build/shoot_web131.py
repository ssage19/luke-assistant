"""Screenshots of the web phone app's 1.3 screens (the Luke tab's reminder and result cards, Today, Settings › More,
the Record) against eval/webapp_build/standin.py, in Dark (the default) and Light, at 390x844. Made-up names only.

    python eval\\polish131_build\\shoot_web131.py <label>       (the system Python, which has Playwright)

Writes eval\\polish131_build\\shots\\<label>\\web-<scheme>-<screen>.png and prints console errors and any sideways scroll.
"""
import json
import os
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / "webapp_build"))
import standin  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

PORT = 18833
P = standin.start(PORT)
BASE = f"http://127.0.0.1:{PORT}"
APP = BASE + "/phone/app/"
_t = threading.Timer(600, lambda: (print("TIMEOUT", flush=True), os._exit(3)))
_t.daemon = True
_t.start()


def until(fn, t=8.0):
    end = time.time() + t
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.1)
    return False


def fill_13():
    T = standin.T13
    now = time.time()
    T["tasks"][:] = [
        {"id": "t00000001", "text": "Call the garage", "kind": "reminder", "due": now - 60, "due_label": "Today 17:00", "state": "open",
         "overdue": False, "fired_t": now - 30, "every": None},
        {"id": "t00000002", "text": "Buy stamps", "kind": "task", "due": None, "due_label": "", "state": "open", "overdue": False,
         "fired_t": None, "every": None}]
    T["jobs"][:] = [{"id": "w1a2b3c", "name": "Budget", "state": "done", "created": now - 600, "instruction": "make a budget",
                     "files": ["in/oct.csv"], "result": {"t": now - 60, "new": ["out/budget.xlsx"], "changed": []},
                     "copied_t": None, "line": "1 new file; waiting for you to copy back", "summary": "1 new file", "session_id": "host:kf1"}]
    T["timed"][:] = [{"id": "0123456789", "line": "Every day at 02:00 I'll start a new session in Heron Yard: “Run the tests.”, with away mode's checks on.",
                      "then": "session", "name": "Heron Yard", "next": now + 3600, "next_label": "Tomorrow 02:00", "every": True}]
    T["conns"][:] = [{"id": "c1", "name": "Work mail", "kind": "mail", "on": True, "last": {"ok": True, "t": now - 300}},
                     {"id": "c2", "name": "Family calendar", "kind": "calendar", "on": True, "last": {"ok": False, "t": now - 60}}]
    T["ledger"] = {"actions": [
        {"id": "a0000000001", "t": now - 3000, "t_hm": "08:12", "t_label": "Today 08:12", "kind": "act", "action": "tell", "line": "Told Heron Yard: “merge the branch”",
         "who": "phone", "said": "tell heron yard to merge the branch", "name": "Heron Yard", "result": "ok", "undo": None, "undone": False, "can_undo": False}],
        "sent": [{"id": "s1", "t": now - 2500, "t_hm": "08:20", "t_label": "Today 08:20", "purpose": "reply", "provider": "Claude", "model": "Sonnet",
                  "origin": "phone", "sources": ["Work mail"], "items": ["m:c1:0.12"], "chars": 1234, "profile": True, "withheld": []}]}
    T["today"] = {"v": 1, "t": now, "day_label": "Monday 21 December",
                  "next": {"id": "e:c2:1", "title": "Stand-up", "start": now + 25 * 60, "start_hm": "08:55", "end": now + 40 * 60, "end_hm": "09:10",
                           "in_s": 25 * 60, "where": "Room 2", "now": False},
                  "calendar": {"items": [
                      {"id": "e:c2:1", "title": "Stand-up", "start_hm": "08:55", "end_hm": "09:10", "all_day": False, "where": "Room 2", "overlaps": ["e:c2:2"], "now": False, "past": False},
                      {"id": "e:c2:2", "title": "Dentist", "start_hm": "09:00", "end_hm": "09:30", "all_day": False, "where": "", "overlaps": ["e:c2:1"], "now": False, "past": False}],
                      "errors": ["Family calendar"]},
                  "mail": {"items": [{"id": "m:c1:0.12", "from_name": "Sam Ortiz", "from_addr": "sam@friends.example", "subject": "Invoice for December",
                                      "t": now - 900, "date_hm": "07:41", "unread": True, "tier": "person", "why": "you have written to them"}],
                           "counts": {"person": 1, "direct": 0, "cc": 3, "fyi": 2}, "errors": []},
                  "tasks": {"overdue": [], "today": [], "later": 0, "done_today": 0},
                  "projects": {"needs_you": [{"id": "a1b2c3d4", "name": "Kestrel Forge", "questions": ["Do you approve the two fixes?"], "wait": ""}],
                               "overnight": [{"id": "b7c8d9e0", "name": "Heron Yard", "did": "Rewrote the planner's tests.", "standing": "", "last_t": now - 20000}],
                               "running": []},
                  "results": [{"kind": "workbench", "id": "w1a2b3c", "name": "Budget", "t": now - 60, "state": "done", "line": "1 new file", "actions": ["copy_back", "open"]}],
                  "sources": [], "privacy": "For the spoken brief, subjects, senders and event titles go to Claude; message bodies never."}


def run(pw, scheme, out, label):
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2,
                         user_agent="Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36")
    if scheme == "light":
        ctx.add_init_script("try { localStorage.setItem('luke.appearance', 'light'); } catch (_) {}")
    page = ctx.new_page()
    errs, wide = [], []
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))

    def shot(name, full=False):
        time.sleep(0.6)
        page.screenshot(path=str(out / f"web-{scheme}-{name}.png"), full_page=full)
        if page.evaluate("document.documentElement.scrollWidth") > 390:
            wide.append(name)
        print("  shot", scheme, name, flush=True)

    standin.reset_prompt()
    fill_13()
    page.goto(APP)
    page.wait_for_selector("#v-pair:not([hidden])")
    page.click("#pairCode input >> nth=0")
    page.keyboard.type(standin.make_code(P))
    if page.is_visible("#pairBtn") and page.is_enabled("#pairBtn"):
        try:
            page.click("#pairBtn", timeout=2000)
        except Exception:  # noqa: BLE001
            pass
    page.wait_for_selector("#v-luke:not([hidden])", timeout=10000)
    now = time.time()
    P.add_feed({"kind": "event", "event": "reminder", "task_id": "t00000001", "text": "Call the garage", "due": now - 60,
                "due_label": "Today 17:00", "line": "Reminder: Call the garage."}, phone=True)
    P.add_feed({"kind": "event", "event": "result", "job_id": "w1a2b3c", "name": "Budget", "text": "Budget is done: 1 new file."}, phone=True)
    P.add_feed({"kind": "event", "event": "handoff", "to": "phone", "session_id": "host:kf1", "project_id": "a1b2c3d4", "name": "Kestrel Forge",
                "text": "Continue Kestrel Forge on your phone."}, phone=True)
    until(lambda: page.locator("#cards .lcard.k-result").count() >= 1, 8)
    if page.locator("#cardsMore").count() and page.get_attribute("#cardsMore", "aria-expanded") == "false":
        page.click("#cardsMore")
    shot("1-luke-cards")
    page.click("#tabs button[data-tab=today]")
    until(lambda: page.is_visible("#tdIn"), 8)
    shot("2-today", full=True)
    page.click("#tabs button[data-tab=settings]")
    if page.get_attribute("#setMore", "open") is None:
        page.click("#setMore > summary")
    until(lambda: page.locator("#connList .cell").count() == 2, 6)
    page.evaluate("document.getElementById('setMore').scrollIntoView()")
    shot("3-settings-more", full=True)
    try:
        page.click("text=What Luke did, and what left the PC", timeout=3000)
        time.sleep(1)
        shot("4-record", full=True)
    except Exception as e:  # noqa: BLE001
        errs.append("record: " + str(e)[:100])
    br.close()
    print(label, scheme, "errors:", errs[:5] or "none", "wide:", wide or "none", flush=True)


def main():
    label = next((a for a in sys.argv[1:] if not a.startswith("--")), "after")
    out = HERE / "shots" / label
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        for scheme in ("dark", "light"):
            run(pw, scheme, out, label)
    try:
        P.shutdown()
    except Exception:  # noqa: BLE001
        pass
    print(json.dumps({"written": str(out)}))


if __name__ == "__main__":
    main()
