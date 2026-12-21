"""eval/redesign_build/mock_plus.py plus the 1.3 routes (Today, the list, workbench jobs, scheduled work, connections,
the record, hand-off), for screenshots of the Android app on MY emulator only (emulator-5590). Made-up names only.
Never touches Luke (8750/8751/8755).

    python mock_13.py --port 8766 --code 123456
"""
import os
import sys
import time
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "redesign_build"))
import mock_plus as MP  # noqa: E402

M = MP.M
NOW = time.time()
TASKS = [
    {"id": "t00000001", "text": "Call the garage", "kind": "reminder", "due": NOW - 60, "due_label": "Today 17:00", "state": "open",
     "overdue": False, "fired_t": NOW - 30, "every": None},
    {"id": "t00000002", "text": "Buy stamps", "kind": "task", "due": None, "due_label": "", "state": "open", "overdue": False, "fired_t": None, "every": None},
    {"id": "t00000003", "text": "Book the dentist", "kind": "reminder", "due": NOW - 7200, "due_label": "Today 08:00", "state": "open",
     "overdue": True, "fired_t": None, "every": None},
]
TIMED = [{"id": "0123456789", "line": "Every day at 02:00 I'll start a new session in Heron Yard: “Run the tests.”, with away mode's checks on.",
          "then": "session", "name": "Heron Yard", "next": NOW + 3600, "next_label": "Tomorrow 02:00", "every": True}]
CONNS = [{"id": "c1", "name": "Work mail", "kind": "mail", "on": True, "last": {"ok": True, "t": NOW - 300}},
         {"id": "c2", "name": "Family calendar", "kind": "calendar", "on": True, "last": {"ok": False, "t": NOW - 60}}]
JOBS = [{"id": "w1a2b3c", "name": "Budget", "state": "done", "created": NOW - 900, "instruction": "make a budget", "files": ["in/oct.csv"],
         "result": {"t": NOW - 60, "new": ["out/budget.xlsx", "out/notes.md"], "changed": []}, "copied_t": None,
         "line": "2 new files; waiting for you to copy back", "summary": "2 new files", "session_id": "h_hy"}]


def today():
    t = time.time()
    return {"v": 1, "t": t, "day_label": "Monday 21 December",
            "next": {"id": "e:c2:1", "title": "Stand-up", "start": t + 25 * 60, "start_hm": "08:55", "end": t + 40 * 60, "end_hm": "09:10",
                     "in_s": 1500, "where": "Room 2", "now": False},
            "calendar": {"items": [
                {"id": "e:c2:1", "title": "Stand-up", "start_hm": "08:55", "end_hm": "09:10", "where": "Room 2", "overlaps": ["e:c2:2"]},
                {"id": "e:c2:2", "title": "Dentist", "start_hm": "09:00", "end_hm": "09:30", "overlaps": ["e:c2:1"]},
                {"id": "e:c2:3", "title": "Lunch with Robin", "start_hm": "12:30", "end_hm": "13:30", "where": "The Wren"}], "errors": []},
            "mail": {"items": [{"id": "m:c1:0.12", "from_name": "Robin", "subject": "Invoice for December", "date_hm": "07:41", "tier": "person"}],
                     "counts": {"person": 1, "direct": 0, "cc": 3, "fyi": 2}, "errors": []},
            "tasks": {"overdue": [], "today": [], "later": 0, "done_today": 0},
            "projects": {"needs_you": [{"id": "a1b2c3d4", "name": "Kestrel Forge", "questions": ["Which channel should the build go to first?"], "wait": ""}],
                         "overnight": [{"id": "d4e5f6a7", "name": "Heron Yard", "did": "Rewrote the planner's tests and pushed two commits."}],
                         "running": []},
            "results": [{"kind": "schedule", "id": "r1234abcd", "name": "Heron Yard", "t": t - 100, "state": "finished", "state_word": "Finished",
                         "line": "Heron Yard's 02:00 run finished: 3 commits; tests passed.", "term": "", "alive": False, "actions": []}],
            "sources": [{"kind": "calendar", "name": "Family calendar"}],
            "privacy": "For the spoken brief, subjects, senders and event titles go to Claude; message bodies never.",
            "brief": {"plain": "Next: Stand-up at 08:55, in 25 minutes; it overlaps the dentist. One email from Robin."}}


LEDGER = {"actions": [
    {"id": "a1", "t": NOW - 3000, "t_hm": "08:12", "t_label": "Today 08:12", "line": "Told Heron Yard: “merge the branch”", "who": "phone",
     "said": "tell heron yard to merge the branch", "name": "Heron Yard", "result": "ok", "undone": False},
    {"id": "a2", "t": NOW - 2000, "t_hm": "08:29", "t_label": "Today 08:29", "line": "Away mode on", "who": "pc", "result": "ok", "undone": True}],
    "sent": [{"id": "s1", "t": NOW - 2500, "t_hm": "08:20", "t_label": "Today 08:20", "purpose": "reply", "provider": "Claude", "model": "Sonnet",
              "sources": ["Work mail", "memory"], "chars": 1234, "profile": True, "withheld": ["Diary"]}]}


class H(MP.H):
    def _who(self):
        if not self._gate():
            return False
        self._dev = self._auth()
        if not self._dev:
            self._out(401, {"error": "unpaired"})
            return False
        return True

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        r = {"/phone/today": today, "/phone/tasks": lambda: {"seq": 1, "tasks": TASKS, "fired": []},
             "/phone/workbench": lambda: {"seq": 1, "jobs": JOBS}, "/phone/schedule": lambda: {"seq": 1, "timed": TIMED, "runs": []},
             "/phone/connections": lambda: {"connections": CONNS}}
        if u.path in r or u.path == "/phone/ledger":
            if not self._who():
                return
            if u.path == "/phone/ledger":
                tab = (q.get("tab") or ["actions"])[0]
                days = int((q.get("days") or ["1"])[0])
                return self._out(200, {"tab": tab, "days": days, "items": LEDGER.get(tab, []),
                                       "today": {"actions": 2, "sent": 1, "left_pc": True, "since_hm": "08:12"}})
            return self._out(200, r[u.path]())
        return super().do_GET()

    def do_POST(self):
        u = urlparse(self.path)
        if u.path in ("/phone/task", "/phone/connections/toggle", "/phone/schedule/drop", "/phone/handoff"):
            if not self._who():
                return
            d = self._json_body() or {}
            if u.path == "/phone/task":
                t = next((x for x in TASKS if x["id"] == d.get("id")), None)
                if d.get("op") == "add":
                    TASKS.append({"id": "t%08x" % (len(TASKS) + 1), "text": d.get("text"), "state": "open", "due_label": "", "fired_t": None})
                    return self._out(200, {"ok": True, "text": "Added to your list: %s." % d.get("text"), "change": "c1"})
                if t and d.get("op") in ("done", "drop"):
                    t["state"], t["fired_t"] = ("done" if d["op"] == "done" else "dropped"), None
                    return self._out(200, {"ok": True, "text": "Done: %s." % t["text"], "change": "c2"})
                if t and d.get("op") == "snooze":
                    t["fired_t"] = None
                    return self._out(200, {"ok": True, "text": "Snoozed until 17:10: %s." % t["text"], "change": "c3"})
                return self._out(409, {"ok": False, "text": "I couldn't find that on your list."})
            if u.path == "/phone/connections/toggle":
                c = next((x for x in CONNS if x["id"] == d.get("id")), None)
                c["on"] = bool(d.get("on"))
                return self._out(200, {"ok": True, "on": c["on"]})
            if u.path == "/phone/schedule/drop":
                TIMED[:] = [x for x in TIMED if x["id"] != d.get("id")]
                return self._out(200, {"ok": True, "text": "Done. I've dropped that."})
            return self._out(200, {"ok": True, "seq": 1})
        return super().do_POST()


def main():
    def later():
        time.sleep(3)
        M.add_feed({"kind": "event", "event": "result", "job_id": "w1a2b3c", "name": "Budget", "text": "Budget is done: 2 new files."})
        M.add_feed({"kind": "event", "event": "brief", "text": "Next: Stand-up at 08:55. One email from Robin."})
        M.add_feed({"kind": "event", "event": "handoff", "to": "phone", "session_id": "h_kf", "project_id": "a1b2c3d4",
                    "name": "Kestrel Forge", "text": "Continue Kestrel Forge on your phone."})
        M.add_feed({"kind": "event", "event": "reminder", "task_id": "t00000001", "text": "Call the garage", "due_label": "Today 17:00"})
    import threading
    threading.Thread(target=later, daemon=True).start()
    MP.H = H                  # mock_plus.main() sets M.H = H by name at call time: ours
    MP.main()


if __name__ == "__main__":
    main()
