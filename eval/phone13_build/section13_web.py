"""The 1.3 section of eval/webapp_build/t_webapp_page.py, kept here as its source: patch_test_web.py inserts it before the
service-worker check. Runs inside that file's `with sync_playwright()` block (page, P, standin, check, until, APP)."""
SECTION = r'''
    # ---------------------------------------------------------------- 1.3 (2026-12-21): Today, your list and reminders,
    # results, scheduled work, the record, connections and hand-off (stand-ins in standin.T13; nothing real is read)
    T, C13 = standin.T13, standin.CALLS13
    now = time.time()
    T["tasks"][:] = [
        {"id": "t00000001", "text": "Call the garage", "kind": "reminder", "due": now - 60, "due_label": "Today 17:00", "state": "open",
         "overdue": False, "fired_t": now - 30, "every": None},
        {"id": "t00000002", "text": "Buy stamps", "kind": "task", "due": None, "due_label": "", "state": "open", "overdue": False,
         "fired_t": None, "every": None},
        {"id": "t00000003", "text": "Water the plants", "kind": "reminder", "due": now - 7200, "due_label": "Today 08:00", "state": "open",
         "overdue": True, "fired_t": now - 7000, "every": None}]
    T["jobs"][:] = [{"id": "w1a2b3c", "name": "Budget", "state": "done", "created": now - 600, "instruction": "make a budget",
                     "files": ["in/oct.csv"], "result": {"t": now - 60, "new": ["out/budget.xlsx", "out/notes.md"], "changed": []},
                     "copied_t": None, "line": "2 new files; waiting for you to copy back", "summary": "2 new files", "session_id": "host:kf1"}]
    T["runs"][:] = [{"id": "r1234abcd", "name": "Heron Yard", "started": now - 4000, "ended": now - 100, "state": "finished",
                     "line": "Heron Yard's 02:00 run finished: 3 commits.", "summary": "", "commits": 3, "alive": True, "session_id": "host:kf1"}]
    T["timed"][:] = [{"id": "0123456789", "line": "Every day at 02:00 I'll start a new session in Heron Yard: “Run the tests.”, with away mode's checks on.",
                      "then": "session", "name": "Heron Yard", "next": now + 3600, "next_label": "Tomorrow 02:00", "every": True}]
    T["conns"][:] = [{"id": "c1", "name": "Work mail", "kind": "mail", "on": True, "last": {"ok": True, "t": now - 300}},
                     {"id": "c2", "name": "Family calendar", "kind": "calendar", "on": True, "last": {"ok": False, "t": now - 60}, "refuse": True}]
    T["ledger"] = {"actions": [
        {"id": "a0000000001", "t": now - 3000, "t_hm": "08:12", "t_label": "Today 08:12", "kind": "act", "action": "tell", "line": "Told Heron Yard: “merge the branch”",
         "who": "phone", "said": "tell heron yard to merge the branch", "name": "Heron Yard", "result": "ok", "undo": None, "undone": False, "can_undo": False},
        {"id": "a0000000002", "t": now - 2000, "t_hm": "08:29", "t_label": "Today 08:29", "kind": "act", "action": "away", "line": "Away mode on",
         "who": "pc", "said": "", "name": "", "result": "ok", "undo": None, "undone": True, "can_undo": False}],
        "sent": [{"id": "s1", "t": now - 2500, "t_hm": "08:20", "t_label": "Today 08:20", "purpose": "reply", "provider": "Claude", "model": "Sonnet",
                  "origin": "phone", "sources": ["Work mail", "memory"], "items": ["m:c1:0.12"], "chars": 1234, "profile": True, "withheld": ["Diary"]}]}
    T["today"] = {"v": 1, "t": now, "day_label": "Monday 21 December",
                  "next": {"id": "e:c2:1", "title": "Stand-up", "start": now + 25 * 60, "start_hm": "08:55", "end": now + 40 * 60, "end_hm": "09:10",
                           "in_s": 25 * 60, "where": "Room 2", "now": False},
                  "calendar": {"items": [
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
                               "line": "Heron Yard's 02:00 run finished: 3 commits.", "term": "kf1", "alive": True, "actions": ["open"]}],
                  "sources": [{"kind": "calendar", "name": "Family calendar", "in_brief": True, "policy": "", "ok": False}],
                  "privacy": "For the spoken brief, subjects, senders and event titles go to Claude; message bodies never."}

    # the tab bar: Today is the second of five, the Luke tab stays the first
    tabs = page.evaluate("[...document.querySelectorAll('#tabs button')].map(b => b.dataset.tab)")
    check(tabs == ["luke", "today", "board", "sessions", "settings"], f"Today is the second tab ({tabs})")

    # a reminder card in the Luke tab: Done / Snooze 10 min / Later…
    page.click("#tabs button[data-tab=luke]")
    # the PC says a reminder came due (feed event "reminder"): the app reads the list, and each one that has come due is a card
    P.add_feed({"kind": "event", "event": "reminder", "task_id": "t00000001", "text": "Call the garage", "due": now - 60,
                "due_label": "Today 17:00", "line": "Reminder: Call the garage."}, phone=True)
    check(until(lambda: page.locator("#cards .lcard.k-reminder").count() == 2, 8), "a card for each reminder that has come due")
    if page.locator("#cardsMore").count() and page.get_attribute("#cardsMore", "aria-expanded") == "false":
        page.click("#cardsMore")
    card1 = page.locator("#cards .lcard.k-reminder", has_text="Call the garage")
    labels = card1.locator(".lcacts button").all_text_contents()
    check(labels[:3] == ["Done", "Snooze 10 min", "Later…"], f"the reminder's buttons ({labels})")
    check("Today 17:00" in card1.text_content(), "the reminder says when it was due")
    card1.locator("button:has-text('Done')").click()
    check(until(lambda: "· Done" in card1.text_content(), 2), "Done shows at once (· Done)")
    check(until(lambda: C13["task"] and C13["task"][-1] == {"op": "done", "id": "t00000001"}, 5), f"Done posts op done with the task's id ({C13['task'][-1:]})")
    check(until(lambda: "Call the garage — done" in page.text_content("#convo"), 8), "the card leaves a quiet line when it goes")
    card3 = page.locator("#cards .lcard.k-reminder", has_text="Water the plants")
    card3.locator("button:has-text('Later…')").click()
    later = card3.locator(".lcmenu button").all_text_contents()
    check(later == ["In 1 hour", "This evening", "Tomorrow morning"], f"Later… offers three times ({later})")
    card3.locator(".lcmenu button:has-text('This evening')").click()
    check(until(lambda: C13["task"][-1] == {"op": "snooze", "id": "t00000003", "when": "this evening"}, 5), f"a later time is a snooze with words ({C13['task'][-1]})")
    check(until(lambda: page.locator("#convo .qline:has-text('Snoozed until 17:10') .qundo").count() == 1, 6), "a snooze leaves its own line with Undo")
    page.locator("#convo .qline:has-text('Snoozed until 17:10') .qundo").evaluate("b => b.click()")    # (it may sit in a folded run)
    check(until(lambda: C13["task"][-1] == {"op": "undo", "id": "c0000004"}, 5), "Undo posts op undo with the change's id")
    # a reminder notification's Done (the service worker opens #task=…&op=done; the app acts while it is still open)
    T["tasks"][2].update(fired_t=now, state="open")
    page.goto(APP + "#task=t00000003&op=done")
    check(until(lambda: C13["task"][-1] == {"op": "done", "id": "t00000003"}, 8), "a notification's Done marks it done")
    check(page.evaluate("location.hash") == "#luke", "the task is not left in the address")
    n_task = len(C13["task"])
    page.goto(APP + "#task=t00000003&op=done")
    check(until(lambda: "already been dealt with" in page.text_content("#toast"), 6) and len(C13["task"]) == n_task, "a second tap does nothing")

    # a workbench result card, a scheduled run's result line, the brief and a hand-off from the PC
    P.add_feed({"kind": "event", "event": "result", "job_id": "w1a2b3c", "name": "Budget", "text": "Budget is done: 2 new files."}, phone=True)
    check(until(lambda: page.locator("#cards .lcard.k-result").count() == 1, 8), "a workbench result is a card")
    rc = page.locator("#cards .lcard.k-result")
    check("Budget is done" in rc.text_content() and "Copy back at the PC." in rc.text_content() and rc.locator("button:has-text('Open Session')").count() == 1,
          f"the result card: title, the note, Open Session ({rc.text_content()!r})")
    page.goto(APP + "#today")
    page.wait_for_selector("#v-today:not([hidden])")
    page.goto(APP + "#luke")
    P.add_feed({"kind": "event", "event": "result", "run_id": "r1234abcd", "name": "Heron Yard", "text": "Heron Yard's 02:00 run finished: 3 commits."}, phone=True)
    P.add_feed({"kind": "event", "event": "brief", "text": "Next: Stand-up at 08:55. Nothing else needs you."}, phone=True)
    P.add_feed({"kind": "event", "event": "handoff", "to": "phone", "session_id": "host:kf1", "project_id": "a1b2c3d4", "name": "Kestrel Forge",
                "text": "Continue Kestrel Forge on your phone."}, phone=True)
    P.add_feed({"kind": "event", "event": "connection", "text": "Work mail is off."}, phone=True)
    check(until(lambda: page.locator("#convo .msg.luke:has-text('02:00 run finished')").count() == 1, 8), "a scheduled run's result is Luke's line")
    check(page.locator("#convo .msg.luke:has-text('02:00 run finished') button:has-text('Open Session')").count() == 1, "with Open Session while its session is open")
    check(page.locator("#convo .msg.luke:has-text('Stand-up at 08:55')").count() == 1, "the brief is Luke's line")
    check(page.locator("#convo .qline:has-text('Work mail is off.')").count() == 1, "a connection change is a quiet line")
    ho = page.locator("#convo .msg.luke:has-text('Continue Kestrel Forge on your phone.')")
    check(ho.count() == 1, "a hand-off from the PC is Luke's line")
    ho.locator("button:has-text('Open Session')").click()
    check(until(lambda: page.is_visible("#v-session") and page.text_content("#sessName") == "Kestrel Forge", 6), "its Open Session opens that session")

    # Continue on PC: from a session (with the box's draft) and from a project row
    check(until(lambda: page.is_visible("#sessHand"), 5), "a session shows Continue on PC")
    check(page.get_attribute("#sessHand", "aria-label") == "Continue on PC", "the button is named")
    page.fill("#sessText", "half a thought about the fixes")
    page.click("#sessHand")
    check(until(lambda: C13["handoff"] and C13["handoff"][-1] == {"to": "pc", "session_id": "host:kf1", "draft": "half a thought about the fixes"}, 5),
          f"Continue on PC posts the session and the draft ({C13['handoff'][-1:]})")
    check(until(lambda: "It opens when you’re at your desk." in page.text_content("#toast"), 4), "and says when it opens")
    page.fill("#sessText", "")
    page.evaluate("document.activeElement.blur()")                   # (the tab bar hides while you type)
    page.click("#tabs button[data-tab=board]")
    page.wait_for_selector("#p-b7c8d9e0")
    if "open" not in (page.get_attribute("#p-b7c8d9e0", "class") or ""):
        page.click("#p-b7c8d9e0 .head")
    page.click("#p-b7c8d9e0 button:has-text('Continue on PC')")
    check(until(lambda: C13["handoff"][-1] == {"to": "pc", "project_id": "b7c8d9e0"}, 5), "a project row's Continue on PC posts the project")

    # Today: next with a countdown, the calendar with overlaps, the list, mail, needs you, results, the brief
    page.click("#tabs button[data-tab=today]")
    check(until(lambda: page.is_visible("#tdIn"), 8), "Today shows what is next")
    tdin = page.text_content("#tdIn")
    check(tdin in ("in 25 min", "in 24 min"), f"a countdown to it from the PC's clock ({tdin})")
    check(page.text_content("#todayDay") == "Monday 21 December", "the day, as the PC words it")
    body = lambda: page.text_content("#todayBody")  # noqa: E731
    check("Overlaps Dentist" in body() and "Overlaps Stand-up" in body(), "the calendar notes the overlaps")
    check("Couldn’t read Family calendar." in body(), "a calendar that could not be read says so")
    check("Robin · Invoice for December" in body() and page.text_content("#tdMailMore") == "3 more in CC · 2 newsletters", "mail rows and the counts line")
    check(page.locator("#todayBody .tk").count() == 1 and "Buy stamps" in body(), "your list: the open tasks")
    page.click("#todayBody .tk >> nth=0 >> .check")
    check(until(lambda: C13["task"][-1] == {"op": "done", "id": "t00000002"}, 5), "the check button posts done")
    check(until(lambda: "Done: Buy stamps." in body() and page.locator("#todayBody .tdline .qundo").count() == 1, 5), "the result line, with Undo")
    page.click("#todayBody .tdline .qundo")
    check(until(lambda: C13["task"][-1] == {"op": "undo", "id": "c0000002"}, 5), "Undo takes it back")
    page.fill("#tdAdd", "call Wren at five")
    page.click("#todayBody .tdadd button")
    check(until(lambda: C13["task"][-1] == {"op": "add", "text": "call Wren at five", "when": "call Wren at five"}, 5), "Add posts the words (when included)")
    check(until(lambda: "Added to your list: call Wren at five." in body() and page.input_value("#tdAdd") == "", 5), "the field empties and the line says what was added")
    check(until(lambda: page.locator("#todayBody .tk:has-text('call Wren at five') .tkx").count() == 1, 5), "the new task is on the list")
    page.click("#todayBody .tk:has-text('call Wren at five') .tkx")
    check(until(lambda: C13["task"][-1]["op"] == "drop", 5), "✕ drops a task")
    res = page.locator("#todayBody .cell:has-text('Budget')")
    check(res.count() == 1 and "Done" in res.text_content() and "Copy back at the PC." in res.text_content(), "Results: the workbench job, its state and the note")
    check(page.locator("#todayBody .cell:has-text('02:00 run finished') .word").text_content() == "Finished", "Results: the scheduled run's state word")
    check(page.locator("#todayBody .cell:has-text('02:00 run finished') button:has-text('Open Session')").count() == 1, "Results: Open Session while it is open")
    check("Rewrote the planner's tests." in body(), "what happened while you were away")
    check("message bodies never" in body(), "the privacy line")
    page.click("#tdBriefBtn")
    check(until(lambda: page.is_visible("#tdBrief") and "Stand-up at 08:55" in page.text_content("#tdBrief"), 3), "Show Brief shows the plain brief")
    n_today = len(C13["today"])
    page.click("#tdRefresh")
    check(until(lambda: len(C13["today"]) > n_today and C13["today"][n_today] is True, 5), "Refresh asks for a fresh copy")
    n_today = len(C13["today"])
    page.click("#tdRefresh")
    check(until(lambda: len(C13["today"]) > n_today, 5) and True not in C13["today"][n_today:], "a second Refresh within 15 s reads the cached copy")
    check(page.evaluate("document.documentElement.scrollWidth") <= 360, "Today: no sideways scroll at 360 px")
    page.screenshot(path=os.path.join(SHOTS, "13-today.png"), full_page=True)
    page.click("#todayBody button.td-row:has-text('Kestrel Forge')")
    check(until(lambda: page.is_visible("#v-board") and "open" in (page.get_attribute("#p-a1b2c3d4", "class") or ""), 6), "a project that needs you opens its row")

    # Settings › More: connections (switches only), scheduled work (✕), the record (read only)
    page.click("#tabs button[data-tab=settings]")
    if page.get_attribute("#setMore", "open") is None:
        page.click("#setMore > summary")
    check(until(lambda: page.locator("#connList .cell").count() == 2, 6), "Connections lists the two")
    cl = page.text_content("#connList")
    check("Email · read 5 min ago" in cl and "Calendar · couldn’t read" in cl, f"each with its kind and last read ({cl!r})")
    check(page.locator("#connList .conn-last.bad").count() == 1, "couldn’t read is in red text")
    check(page.locator("#connWrap .footnote").text_content() == "Add or change connections on the PC.", "nothing to add or edit here")
    page.click("#connList .switch >> nth=0")
    check(page.get_attribute("#connList .switch >> nth=0", "aria-checked") == "false", "a switch flips at once")
    check(until(lambda: C13["toggle"] and C13["toggle"][-1] == {"id": "c1", "on": False}, 5), "and posts the toggle")
    page.click("#connList .switch >> nth=1")
    check(until(lambda: page.get_attribute("#connList .switch >> nth=1", "aria-checked") == "true" and "didn’t change" in page.text_content("#toast"), 5),
          "a refused toggle goes back, with a toast")
    check(until(lambda: page.locator("#schedList .cell").count() == 1, 6) and "Next: Tomorrow 02:00" in page.text_content("#schedList"), "Scheduled lists what is set, with its next time")
    page.click("#schedList .tkx")
    check(until(lambda: C13["drop"] and C13["drop"][-1] == ("unwhen", ["0123456789"]), 5) and until(lambda: page.is_hidden("#schedWrap"), 5),
          "✕ cancels a scheduled instruction")
    page.click("#recordBtn")
    check(until(lambda: page.is_visible("#v-record") and page.locator("#recList .rec-row").count() == 2, 6), "Record opens on today's actions")
    check(page.text_content("#recSum") == "Today Luke did two things for you; one request left this PC, the first at 08:12.", f"the header sentence ({page.text_content('#recSum')!r})")
    rl = page.text_content("#recList")
    check("Your words: “tell heron yard to merge the branch”" in rl and "From your phone · Heron Yard" in rl, "an action: its line, your words, who")
    check(page.locator("#recList .rec-row.undone .word").text_content() == "Undone", "an undone action is marked")
    check(page.locator("#recList button").count() == 0 and "Undo at the PC" in page.text_content("#v-record"), "no Undo on the phone")
    check(page.get_attribute("#tabs button[data-tab=settings]", "aria-current") == "page", "Settings stays the current tab")
    page.click("#recTabSent")
    check(until(lambda: "1,234 characters" in page.text_content("#recList"), 5), "Sent out: provider, model and characters")
    sl = page.text_content("#recList")
    check("Profile shared" in sl and "From Work mail, memory" in sl and "Held back: Diary" in sl and C13["ledger"][-1] == ("sent", 1), f"sources, the profile and what was held back ({sl!r})")
    page.click("[data-recdays='7']")
    check(until(lambda: C13["ledger"][-1] == ("sent", 7), 5) and page.get_attribute("[data-recdays='7']", "aria-checked") == "true", "the days filter")
    check(page.evaluate("document.documentElement.scrollWidth") <= 360, "Record: no sideways scroll at 360 px")
    page.screenshot(path=os.path.join(SHOTS, "13-record.png"), full_page=True)
    page.click("#recBack")
    check(until(lambda: page.is_visible("#v-settings"), 4), "Back returns to Settings")
'''
