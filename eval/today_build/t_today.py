"""Today and the brief (luke_today, luke_connect_mail.headers, 1.3). Offline: stand-ins for the calendar, the mail
headers, the board, the digest, the list, the phone's feed and push; a stand-in IMAP server on 127.0.0.1 for the real
header reader. Nothing is written outside a temporary folder. The clock is fixed: every call takes `now`.
    python t_today.py
"""
import datetime as dt
import json
import os
import shutil
import socketserver
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

IFACE = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
ok = bad = 0


def check(cond, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if cond else (ok, bad + 1)
    if not cond:
        print("FAIL", what, flush=True)


TMP = Path(tempfile.mkdtemp(prefix="luke-today-"))
os.environ["LUKE_CONNECT_STORE"] = str(TMP / "conn.json")
FEED, PUSH = [], []
DAY = dt.datetime(2026, 12, 21)
NOW = (DAY + dt.timedelta(hours=8, minutes=30)).timestamp()
BODY = "BODYSECRET the body must never appear"

# ---------------------------------------------------------------- stand-ins
ROWS = [{"id": "p1", "name": "Heron Yard", "state": "needs_you", "questions": ["Should I merge the branch?"], "wait": ""},
        {"id": "p2", "name": "Kestrel Forge", "state": "running", "questions": []},
        {"id": "p3", "name": "Wren Mill", "state": "done", "questions": []}]
P = types.ModuleType("luke_phone")
P._board_raw = lambda max_age=2.0: [dict(r) for r in ROWS]
P.add_feed = lambda it, phone=False: (FEED.append(it), dict(it, seq=len(FEED)))[1]
P.log = lambda m: None
sys.modules["luke_phone"] = P
PP = types.ModuleType("luke_phone_push")
PP._queue_push = lambda kind, it: PUSH.append((kind, it))
sys.modules["luke_phone_push"] = PP
RM = types.ModuleType("luke_remote")
RM.digest = lambda since: {"projects": [{"project_id": "p3", "name": "Wren Mill", "did": "3 turns finished, 2 commits",
                                         "standing": "tests pass", "last_t": NOW - 3600},
                                        {"project_id": "p2", "name": "Kestrel Forge", "did": "", "standing": ""}]}
sys.modules["luke_remote"] = RM
TASKS = {"tasks": []}
TK = types.ModuleType("luke_tasks")
TK.page_get = lambda q: {"tasks": [dict(t) for t in TASKS["tasks"]]}
sys.modules["luke_tasks"] = TK
TR = types.ModuleType("luke_triggers")
TR.runs = lambda since=0: [{"id": "r1", "name": "Nightly tests", "started": NOW - 7200, "ended": NOW - 6000, "state": "finished",
                            "line": "Nightly tests finished: all green."}]
TR.start = lambda: None
sys.modules["luke_triggers"] = TR

import luke_connect as LC  # noqa: E402
import luke_connect_mail as MAIL  # noqa: E402
import luke_prefs  # noqa: E402
import luke_today as T  # noqa: E402

CONNS = [{"id": "c1", "kind": "calendar", "name": "Home", "on": True, "cfg": {}, "secret": False},
         {"id": "c2", "kind": "calendar", "name": "Work", "on": True, "cfg": {}, "secret": False},
         {"id": "m1", "kind": "mail", "name": "Personal mail", "on": True, "secret": False,
          "cfg": {"user": "robin@example.com", "sent": "Sent", "me": ["robin@home.example"]}},
         {"id": "m2", "kind": "mail", "name": "Work mail", "on": True, "secret": False, "cfg": {"user": "robin@work.example"}}]


def save_conns():
    (TMP / "conn.json").write_text(json.dumps({"conns": CONNS}), encoding="utf-8")


save_conns()


def at(h, m=0, days=0):
    return (DAY + dt.timedelta(days=days, hours=h, minutes=m)).astimezone()


EVENTS = [
    {"id": "e:c1:0", "conn": "Home", "conn_id": "c1", "start": at(0), "end": at(0, days=1), "all_day": True, "title": "Robin's birthday", "where": ""},
    {"id": "e:c2:0", "conn": "Work", "conn_id": "c2", "start": at(7), "end": at(8), "all_day": False, "title": "Early sync", "where": ""},
    {"id": "e:c2:1", "conn": "Work", "conn_id": "c2", "start": at(8, 55), "end": at(9, 30), "all_day": False, "title": "Stand-up", "where": "Room 2"},
    {"id": "e:c2:2", "conn": "Work", "conn_id": "c2", "start": at(9, 30), "end": at(10), "all_day": False, "title": "Touching", "where": ""},
    {"id": "e:c2:3", "conn": "Work", "conn_id": "c2", "start": at(14), "end": at(15), "all_day": False, "title": "Design review", "where": ""},
    {"id": "e:c1:1", "conn": "Home", "conn_id": "c1", "start": at(14, 30), "end": at(15, 30), "all_day": False, "title": "Dentist", "where": "High Street"},
]
CAL_ERR = []
LC.calendar_events = lambda a, b, max_age_s=300, purpose="today": [
    dict(e) for e in EVENTS if (purpose != "today" or next(c for c in CONNS if c["id"] == e["conn_id"]).get("in_today", True))]
LC.calendar_errors = lambda max_age_s=900: list(CAL_ERR)

HEADERS = {
    "m1": [
        {"id": "0.1", "t": NOW - 600, "from_name": "Sam Ortiz", "from_addr": "sam@friends.example", "to": ["robin@example.com"], "cc": [],
         "subject": "Dinner on Friday?", "unread": True, "list": False, "auto": False, "text": BODY},
        {"id": "0.2", "t": NOW - 1200, "from_name": "Lee Park", "from_addr": "lee@else.example", "to": ["robin@home.example"], "cc": [],
         "subject": "Your bike", "unread": True, "list": False, "auto": False},
        {"id": "0.3", "t": NOW - 1800, "from_name": "Shop", "from_addr": "noreply@shop.example", "to": ["robin@example.com"], "cc": [],
         "subject": "Order shipped", "unread": True, "list": False, "auto": False},
        {"id": "0.4", "t": NOW - 2400, "from_name": "Weekly", "from_addr": "editor@news.example", "to": ["robin@example.com"], "cc": [],
         "subject": "This week", "unread": True, "list": True, "auto": False},
        {"id": "0.5", "t": NOW - 3000, "from_name": "Robot", "from_addr": "bot@ci.example", "to": ["robin@example.com"], "cc": [],
         "subject": "Build passed", "unread": False, "list": False, "auto": True},
        {"id": "0.6", "t": NOW - 3600, "from_name": "Group", "from_addr": "kim@club.example", "to": ["club@club.example"],
         "cc": ["robin@example.com"], "subject": "Club meeting", "unread": False, "list": False, "auto": False},
    ],
    "m2": "fail",
}
SENT = {"m1": {"sam@friends.example"}}
MAIL_CALLS = []


def fake_headers(cfg, secret, since_days=2, limit=60):
    cid = next(c["id"] for c in CONNS if c["kind"] == "mail" and c["cfg"].get("user") == cfg.get("user"))
    MAIL_CALLS.append((cid, since_days))
    h = HEADERS.get(cid, [])
    if h == "fail":
        raise OSError("mail server down")
    return [dict(x) for x in h]


MAIL.headers = fake_headers
MAIL.sent_addresses = lambda cfg, secret, limit=300: set(SENT.get(next(
    c["id"] for c in CONNS if c["kind"] == "mail" and c["cfg"].get("user") == cfg.get("user")), set()))
AWAKE = {"v": True}
T._PAGE["awake"] = lambda: AWAKE["v"]
luke_prefs.set("provider", "claude_code")

# ================================================================ 1. the calendar
doc = T.build(NOW)
cal = doc["calendar"]["items"]
byt = {i["title"]: i for i in cal}
check(len(cal) == 6, f"every event of the day ({len(cal)})")
check(byt["Design review"]["overlaps"] == ["e:c1:1"] and byt["Dentist"]["overlaps"] == ["e:c2:3"], "overlaps found both ways")
check(byt["Stand-up"]["overlaps"] == [] and byt["Touching"]["overlaps"] == [], "events that only touch do not overlap")
check(byt["Robin's birthday"]["overlaps"] == [] and byt["Robin's birthday"]["all_day"], "an all-day event never overlaps")
check(byt["Early sync"]["past"] and not byt["Stand-up"]["past"], "past events are marked")
check(byt["Stand-up"]["start_hm"] == "08:55" and byt["Stand-up"]["end_hm"] == "09:30", "HH:MM made by the server")
nx = doc["next"]
check(nx and nx["title"] == "Stand-up" and nx["in_s"] == 25 * 60 and not nx["now"] and nx["where"] == "Room 2",
      f"next: the first timed event not over, in 25 minutes ({nx})")
doc2 = T.build(NOW + 30 * 60)
check(doc2["next"]["title"] == "Stand-up" and doc2["next"]["now"] and doc2["next"]["in_s"] < 0, "next is 'now' while it is on")
check(any(i["now"] for i in doc2["calendar"]["items"] if i["title"] == "Stand-up"), "the event on now is flagged")

# ================================================================ 2. mail tiers
mail = doc["mail"]
tiers = {m["subject"]: m["tier"] for m in mail["items"]}
check(tiers == {"Dinner on Friday?": "person", "Your bike": "direct"}, f"only person and direct mail is listed ({tiers})")
check(mail["counts"] == {"person": 1, "direct": 1, "cc": 1, "fyi": 3}, f"counts for all four tiers ({mail['counts']})")
check(mail["items"][0]["why"] == "you've written to them" and mail["items"][1]["why"] == "sent to you", "why each is shown")
check(mail["items"][0]["id"] == "m:m1:0.1" and mail["items"][0]["date_hm"] == time.strftime("%H:%M", time.localtime(NOW - 600)),
      "record ids and HH:MM")
check(mail["errors"] == ["Work mail"], f"a failing mail connection is listed, nothing raised ({mail['errors']})")
known = T._KNOWN["m1"][1]
check(all(len(h) == 64 for h in known) and "sam@friends.example" not in known, "known senders kept as hashes only")
check(T.tier({"from_addr": "notifications@github.example", "to": ["robin@example.com"]}, {"robin@example.com"}, set()) == "fyi",
      "notifications@ is fyi")
check(T.tier({"from_addr": "mailer-daemon@x.example", "to": []}, set(), set()) == "fyi", "mailer-daemon@ is fyi")
check(T.tier({"from_addr": "no-reply@x.example", "to": []}, set(), {T._hash("no-reply@x.example")}) == "fyi", "fyi wins over person")
check(T.tier({"from_addr": "a@b.example", "to": ["x@y"]}, {"robin@example.com"}, set()) == "cc", "neither to nor known: cc")
check(BODY not in json.dumps(doc) and "BODYSECRET" not in json.dumps(T.public(doc)), "no body text ever in the document")
check("conn_id" not in json.dumps(T.public(doc)) and "by_conn" not in json.dumps(T.public(doc)), "internal ids not sent out")
check(MAIL_CALLS[0][1] == 1, "one day of mail when the last brief was recent")
with T._LOCK:
    T._D["last_brief_t"] = NOW - 2.5 * 86400
MAIL_CALLS.clear()
T.build(NOW)
check(MAIL_CALLS[0][1] == 3, f"since the last brief, at most three days ({MAIL_CALLS[:1]})")
with T._LOCK:
    T._D["last_brief_t"] = 0.0

# ================================================================ 3. tasks, projects, results, sources
TASKS["tasks"] = [
    {"id": "t1", "text": "call the garage", "state": "open", "due": NOW - 7200, "due_hm": "06:30", "due_label": "Today 06:30"},
    {"id": "t2", "text": "post the parcel", "state": "open", "due": NOW + 3 * 3600, "due_hm": "11:30", "due_label": "Today 11:30"},
    {"id": "t3", "text": "printer paper", "state": "open", "due": None},
    {"id": "t4", "text": "next week thing", "state": "open", "due": NOW + 5 * 86400},
    {"id": "t5", "text": "done today", "state": "done", "done_t": NOW - 60},
    {"id": "t6", "text": "done yesterday", "state": "done", "done_t": NOW - 86400},
]
doc = T.build(NOW)
tk = doc["tasks"]
check([t["id"] for t in tk["overdue"]] == ["t1"] and [t["id"] for t in tk["today"]] == ["t2"], "overdue and today's")
check(tk["later"] == 2 and tk["done_today"] == 1, f"later and done today ({tk['later']}, {tk['done_today']})")
pr = doc["projects"]
check([p["name"] for p in pr["needs_you"]] == ["Heron Yard"] and pr["needs_you"][0]["questions"] == ["Should I merge the branch?"],
      "needs-you projects from the board")
check([p["name"] for p in pr["overnight"]] == ["Wren Mill"] and [p["name"] for p in pr["running"]] == ["Kestrel Forge"],
      "overnight work from the digest (only what did something), running rows")
check(doc["results"] and doc["results"][0]["kind"] == "schedule" and doc["results"][0]["name"] == "Nightly tests", "scheduled results")
check({s["name"] for s in doc["sources"]} == {"Home", "Work", "Personal mail", "Work mail"}, "every source named")
check(next(s for s in doc["sources"] if s["name"] == "Work mail")["ok"] is False, "a failing source is marked")
check(doc["privacy"].startswith("For the spoken brief") and "bodies never" in doc["privacy"], "where the words go, said")
check(doc["day_label"] == "Monday 21 December" and doc["date"] == "2026-12-21", f"day label ({doc['day_label']})")

CONNS[1]["in_today"] = False
CONNS[3]["in_today"] = False
save_conns()
d3 = T.build(NOW)
check(not any(i["conn"] == "Work" for i in d3["calendar"]["items"]) and d3["next"]["title"] == "Dentist",
      f"a calendar not shown in Today is hidden ({d3['next']})")
check(d3["mail"]["errors"] == [] and {s["name"] for s in d3["sources"]} == {"Home", "Personal mail"}, "mail not in Today is not read")
CONNS[1].pop("in_today")
CONNS[3].pop("in_today")
save_conns()

CAL_ERR[:] = ["Work"]
d4 = T.build(NOW)
check(d4["calendar"]["errors"] == ["Work"], "calendar errors listed")
CAL_ERR.clear()
LC_ev = LC.calendar_events
LC.calendar_events = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
d5 = T.build(NOW)
check(d5["calendar"]["items"] == [] and set(d5["calendar"]["errors"]) == {"Home", "Work"}, "a calendar part that raises: errors, no raise")
LC.calendar_events = LC_ev

# ================================================================ 4. the brief
doc = T.build(NOW)
b = T.brief(doc, "claude_code")
texts = [f["text"] for f in b["facts"]]
check(texts[0] == "Next: Stand-up at 08:55, in 25 minutes at Room 2.", f"first the next event, minutes and HH:MM ({texts[0]})")
check(any("Design review at 14:00 overlaps Dentist at 14:30" in t for t in texts), "then overlaps")
i_mail = next(i for i, t in enumerate(texts) if "new email" in t)
i_task = next(i for i, t in enumerate(texts) if t.startswith("Overdue"))
i_proj = next(i for i, t in enumerate(texts) if t.startswith("Heron Yard needs you"))
i_over = next(i for i, t in enumerate(texts) if "Wren Mill" in t)
check(1 < i_mail < i_task < i_proj < i_over, f"order: event, overlaps, mail, tasks, projects, overnight ({texts})")
check(any(t == "Sam Ortiz wrote about Dinner on Friday?." for t in texts), "mail facts: sender and subject")
check(any("1 more in CC" in t and "3 newsletters" in t for t in texts), "mail counts")
check(texts[-1].startswith("Nightly tests"), "results last")
check(b["use_model"] and b["withheld"] == [], "Claude may word it when nothing is withheld")
check(all(f["id"] == f"F{i + 1}" for i, f in enumerate(b["facts"])), "fact ids F1…")
plain = b["plain"]
check(len(plain.split()) <= 80, f"plain brief at most 80 words ({len(plain.split())})")
for f in b["facts"]:
    if f["must"]:
        check(any(k.lower() in plain.lower() for k in f["keys"]), f"plain says the must fact: {f['text']}")
check("Nothing else needs you." not in plain, "not 'nothing else' when something waits")

CONNS[2]["in_brief"] = False
save_conns()
b2 = T.brief(T.build(NOW), "claude_code")
check(not any("Sam Ortiz" in f["text"] or "new email" in f["text"] for f in b2["facts"]) and "Sam Ortiz" not in b2["plain"],
      "a connection kept out of the brief is left out entirely")
CONNS[2].pop("in_brief")
CONNS[1]["policy"] = "never"
save_conns()
b3 = T.brief(T.build(NOW), "claude_code")
check(not b3["use_model"] and b3["withheld"] == ["Work"], f"policy never + Claude: the model is not used ({b3['withheld']})")
check(not any("Stand-up" in f["text"] for f in b3["facts"]) and "Stand-up" in b3["plain"],
      "the withheld fact is not handed to the model, but the plain brief (this PC's) says it")
b4 = T.brief(T.build(NOW), "local")
check(not b4["use_model"] and b4["withheld"] == [] and any("Stand-up" in f["text"] for f in b4["facts"]),
      "a local model: nothing withheld, plain used")
# (1.3 review) what can be resent later never holds a never-leaves fact: the page keeps safe_plain in its history,
# and a brief pushed to the phone (through Google's FCM) is built from it too
check("Stand-up" in b3["plain"] and "Stand-up" not in b3["safe_plain"], "safe_plain leaves out the never-leaves fact")
n_feed = len(FEED)
T._to_phone(NOW)
check(len(FEED) == n_feed + 1 and "Stand-up" in FEED[-1]["text"], "the phone's feed (read over the tailnet) has the whole brief")
check(PUSH and PUSH[-1][0] == "brief" and "Stand-up" not in PUSH[-1][1]["body"] and "Stand-up" not in PUSH[-1][1]["text"],
      f"the push body never carries the never-leaves fact ({PUSH[-1][1]['body'][:80]})")
FEED.clear()
PUSH.clear()
CONNS[1].pop("policy")
save_conns()
# (1.3 review) the user agreed to subjects, senders and titles going to Claude for the brief, to no other service
b5 = T.brief(T.build(NOW), "openai_api")
check(not b5["use_model"] and b5["facts"], "OpenAI: the brief is put together on this PC, the model is not handed the facts")
check(T._privacy("openai_api").startswith("Stays on this PC") and "Claude" in T._privacy("claude_code"),
      "the privacy line says so")
check(T.brief(T.build(NOW), "anthropic_api")["use_model"], "an Anthropic key counts as Claude")
# (1.3 review) /check reads the facts the brief was made from, never a rebuilt copy whose minutes moved
# page_get builds with the clock; the stand-in events are at fixed times, so the clock is held at NOW here (else this
# check failed every evening, once the events had passed)
_real_now = T._now
T._now = lambda now: NOW if now is None else float(now)
try:
    qb = T.page_get({"brief": ["1"], "fresh": ["1"]})["brief"]
finally:
    T._now = _real_now
check(qb.get("id") and "sources" not in qb and "items" not in qb, "the brief carries an id (its sources stay on the server)")
src, its = T.last_brief_sources()
check("Work" in src and any(i.startswith("e:") for i in its) and any(i.startswith("m:") for i in its),
      f"the last brief's sources and item ids are kept for the record ({src}, {its[:3]})")
_build = T.build
T.build = lambda *a, **k: (_ for _ in ()).throw(AssertionError("rebuilt"))
try:
    rc = T.page_post("/brain/today/check", {"reply": qb["plain"], "id": qb["id"]})
    check(rc["ok"] and rc["text"] == qb["plain"].strip(), f"check by id: no rebuild, the same facts ({rc.get('why')})")
except AssertionError:
    check(False, "check by id rebuilt the document")
finally:
    T.build = _build

# check_reply
good = ("Morning. Stand-up is in 25 minutes at 8:55 in Room 2. Design review overlaps the Dentist at 2:30 pm. "
        "Sam Ortiz asked about dinner. Calling the garage is overdue, and Heron Yard needs you.")
okr, why = T.check_reply(good, b)
check(okr, f"a faithful reply passes ({why})")
check(not T.check_reply(good.replace("25 minutes", "40 minutes"), b)[0], "an invented number fails")
check(not T.check_reply(good.replace("8:55", "9:15"), b)[0], "an invented time fails")
check(not T.check_reply(good.replace("in 25 minutes", "in forty minutes"), b)[0], "an invented number word fails")
check(T.check_reply(good.replace("25 minutes", "twenty-five minutes"), b)[0], "a number in words that is in the facts passes")
check(not T.check_reply(good.replace("Heron Yard needs you", "a project needs you"), b)[0], "a missing must fact fails")
check(not T.check_reply(good + " " + "word " * 80, b)[0], "over 80 words fails")
check(not T.check_reply(good + " [[do: task | done | garage]]", b)[0], "an action line fails")
check(T.check_reply("Today is the 21st: " + good, b)[0], "today's date numbers are allowed")
c = T.checked(good.replace("25", "45"), b)
check(not c["ok"] and c["text"] == b["plain"], "a failed reply is replaced by the plain brief")

# empty day
EV_SAVE, ROWS_SAVE, T_SAVE, H_SAVE = list(EVENTS), list(ROWS), list(TASKS["tasks"]), dict(HEADERS)
EVENTS.clear()
ROWS[:] = []
TASKS["tasks"] = []
HEADERS.clear()
TR_runs = TR.runs
TR.runs = lambda since=0: []
RM_dig = RM.digest
RM.digest = lambda since: {"projects": []}
e = T.build(NOW)
be = T.brief(e, "claude_code")
check(be["plain"] == "Nothing on your calendar today and nothing waiting on you." and not be["use_model"], f"an empty day ({be['plain']})")
EVENTS.append(EV_SAVE[4])
bq = T.brief(T.build(NOW), "claude_code")
check(bq["plain"].endswith("Nothing else needs you."), f"'Nothing else needs you.' when nothing waits ({bq['plain']})")
EVENTS[:] = EV_SAVE
ROWS[:] = ROWS_SAVE
TASKS["tasks"] = T_SAVE
HEADERS.update(H_SAVE)
TR.runs, RM.digest = TR_runs, RM_dig

# a very long brief stays under 80 words and keeps the must facts
ROWS[:] = ROWS_SAVE + [{"id": f"x{i}", "name": f"Project {chr(65 + i)}", "state": "needs_you",
                        "questions": ["Can I go ahead with the long careful plan we discussed yesterday afternoon?"]} for i in range(3)]
bl = T.brief(T.build(NOW), "claude_code")
check(len(bl["plain"].split()) <= 80, f"a long day still at most 80 words ({len(bl['plain'].split())})")
ROWS[:] = ROWS_SAVE

# ================================================================ 5. the brief at a set time
luke_prefs.set("brief_morning", "08:00")
check(not luke_prefs.set("brief_evening", "8pm")[0] and luke_prefs.set("brief_evening", "")[0], "HH:MM checked; empty = off")
check(T.pending(), "a set brief keeps the watcher running")
r = T.brief_tick(NOW - 3600)
check(r == "" and T.stats_part()["brief_due"] == 0, "before the time: nothing")
seq0 = T.stats_part()["seq"]
r = T.brief_tick(NOW)
check(r == "page" and T.stats_part()["brief_due"] == NOW and T.stats_part()["seq"] > seq0, "window in use: the page is asked to say it")
check(T.brief_tick(NOW + 5) == "" and not FEED, "once a day per slot")
T.briefed(NOW + 20)
check(T.stats_part()["brief_due"] == 0 and T._D["last_brief_t"] == NOW + 20, "briefed clears it and marks the time")
AWAKE["v"] = False
r = T.brief_tick(NOW + 86400)
check(r == "phone" and FEED and FEED[-1]["event"] == "brief" and FEED[-1]["text"], "asleep: a feed line ...")
check(PUSH and PUSH[-1][0] == "brief" and PUSH[-1][1]["body"] == FEED[-1]["text"], "... and a push of kind brief")
AWAKE["v"] = True
luke_prefs.set("quiet_from", "08:00")
luke_prefs.set("quiet_to", "09:00")
n = len(FEED)
r = T.brief_tick(NOW + 2 * 86400)
check(r == "phone" and len(FEED) == n + 1, "awake but quiet hours: to the phone instead")
luke_prefs.set("quiet_from", "22:00")
luke_prefs.set("quiet_to", "07:00")
n = len(FEED)
r = T.brief_tick(NOW + 3 * 86400 + 5 * 3600)
check(r == "" and len(FEED) == n, "more than four hours late (Luke was off): skipped")
r = T.brief_tick(NOW + 4 * 86400)
check(r == "page", "next day: page")
r = T.brief_tick(NOW + 4 * 86400 + T.BRIEF_WAIT_S + 1)
check(r == "phone" and T.stats_part()["brief_due"] == 0, "a brief the page never took goes to the phone")
luke_prefs.set("brief_morning", "")
check(not T.pending(), "nothing set: the watcher may stop")

# ================================================================ 6. the routes' shapes
q = T.page_get({"brief": ["1"]})
check("brief" in q and {"facts", "plain", "use_model", "withheld"} <= set(q["brief"]), "GET /brain/today?brief=1 adds the brief")
check(T.page_post("/brain/today/check", {"reply": "Nothing at 3:17."})["ok"] is False, "POST check refuses an invented time")
ph = T.phone_get()
check(ph["brief"]["plain"] and "facts" not in ph["brief"] and "conn_id" not in json.dumps(ph), "phone: the plain brief only")

# ================================================================ 7. the real header reader (stand-in IMAP server)
HDRS = {
    101: (b"From: Sam Ortiz <Sam@Friends.example>\r\nTo: robin@example.com, other@x.example\r\nCc: kim@club.example\r\n"
          b"Date: Mon, 21 Dec 2026 08:00:00 +0000\r\nSubject: =?utf-8?q?Dinner_=E2=9C=93?=\r\n\r\n", False),
    102: (b"From: Weekly <editor@news.example>\r\nTo: robin@example.com\r\nList-Id: <weekly.news.example>\r\n"
          b"Date: Mon, 21 Dec 2026 07:00:00 +0000\r\nSubject: This week\r\n\r\n", True),
    103: (b"From: Robot <bot@ci.example>\r\nTo: robin@example.com\r\nAuto-Submitted: auto-generated\r\n"
          b"Date: Mon, 21 Dec 2026 06:00:00 +0000\r\nSubject: Build\r\n\r\n", True),
    104: (b"From: Spam <spam@blocked.example>\r\nTo: robin@example.com\r\nDate: Mon, 21 Dec 2026 05:00:00 +0000\r\n"
          b"Subject: Buy\r\n\r\n", False),
}
SENTB = {201: b"To: Sam@Friends.example\r\nCc: Lee <lee@else.example>\r\n\r\n"}


class Imap(socketserver.StreamRequestHandler):
    cmds = []

    def w(self, s):
        self.wfile.write(s if isinstance(s, bytes) else s.encode())

    def handle(self):
        self.w("* OK ready\r\n")
        box = "INBOX"
        while True:
            line = self.rfile.readline()
            if not line:
                return
            text = line.decode().rstrip("\r\n")
            tag, _, rest = text.partition(" ")
            cmd = rest.split(" ", 1)[0].upper()
            Imap.cmds.append(rest)
            if cmd == "CAPABILITY":
                self.w("* CAPABILITY IMAP4rev1\r\n" + tag + " OK done\r\n")
            elif cmd == "LOGIN":
                self.w(tag + " OK in\r\n")
            elif cmd in ("EXAMINE", "SELECT"):
                box = rest.split(" ", 1)[1].strip('"')
                if box in ("INBOX", "Sent"):
                    self.w("* 1 EXISTS\r\n" + tag + " OK [READ-ONLY] done\r\n")
                else:
                    self.w(tag + " NO no such folder\r\n")
            elif cmd == "UID" and rest.split()[1].upper() == "SEARCH":
                src = HDRS if box == "INBOX" else SENTB
                self.w("* SEARCH " + " ".join(map(str, sorted(src))) + "\r\n" + tag + " OK done\r\n")
            elif cmd == "UID" and rest.split()[1].upper() == "FETCH":
                src = HDRS if box == "INBOX" else SENTB
                for u in rest.split()[2].split(","):
                    v = src[int(u)]
                    raw, seen = v if isinstance(v, tuple) else (v, True)
                    fl = "\\Seen" if seen else ""
                    self.w(f"* 1 FETCH (UID {u} FLAGS ({fl}) BODY[HEADER.FIELDS (X)] {{{len(raw)}}}\r\n".encode() + raw + b")\r\n")
                self.w(tag + " OK done\r\n")
            elif cmd == "LOGOUT":
                self.w("* BYE\r\n" + tag + " OK bye\r\n")
                return
            else:
                self.w(tag + " BAD unknown\r\n")


class TS(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


ims = TS(("127.0.0.1", 0), Imap)
threading.Thread(target=ims.serve_forever, daemon=True).start()
import importlib  # noqa: E402
REAL = importlib.reload(MAIL)
MCFG = {"host": "127.0.0.1", "port": str(ims.server_address[1]), "user": "robin@example.com", "tls": "none",
        "folders": ["INBOX"], "sent": "Sent", "block": ["@blocked.example"]}
hs = REAL.headers(MCFG, "pw", since_days=1)
check([h["id"] for h in hs] == ["0.101", "0.102", "0.103"], f"headers newest first, blocked sender left out ({[h['id'] for h in hs]})")
h0 = hs[0]
check(h0["from_name"] == "Sam Ortiz" and h0["from_addr"] == "sam@friends.example" and h0["subject"] == "Dinner ✓", "names, address, subject decoded")
check(h0["to"] == ["robin@example.com", "other@x.example"] and h0["cc"] == ["kim@club.example"] and h0["unread"], "to, cc, unread")
check(hs[1]["list"] and not hs[1]["auto"] and hs[2]["auto"] and not h0["list"], "List-Id and Auto-Submitted read")
check(all(set(h) == {"id", "t", "date", "from", "from_name", "from_addr", "to", "cc", "subject", "unread", "list", "auto"} for h in hs),
      "nothing but the header fields")
up = [c.upper() for c in Imap.cmds]
check(all("BODY.PEEK[HEADER.FIELDS" in c for c in up if " FETCH " in c) and not any("BODY[]" in c or "RFC822" in c for c in up),
      "only header fields fetched, with PEEK")
check(any(c.startswith("UID SEARCH SINCE") for c in up), "since a date")
check(REAL.sent_addresses(MCFG, "pw") == {"sam@friends.example", "lee@else.example"}, "sent folder: To and Cc addresses, lowercase")
check(REAL.sent_addresses(dict(MCFG, sent=""), "pw") == set(), "no sent folder: empty")
try:
    REAL.headers(dict(MCFG, folders=["Nope"]), "pw")
    check(False, "a missing folder raises")
except Exception:  # noqa: BLE001
    check(True, "a missing folder raises (Today lists it as an error)")

# ================================================================ 8. nothing written outside the temporary folder
check(sorted(p.name for p in TMP.iterdir()) == ["conn.json"], f"only temporary files: {sorted(p.name for p in TMP.iterdir())}")
ims.shutdown()
T.disable()
shutil.rmtree(TMP, ignore_errors=True)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
