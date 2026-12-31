"""Tasks and reminders (luke_tasks, luke_quiet, timed luke_triggers, 1.3). Offline: stand-ins for the board, the phone
module, the sessions and the calendar; the state file is a temporary one (enable(tmp path)), and nothing is written
anywhere else. The clock is fixed through luke_tasks._now and the `now` every function takes.
    python t_tasks.py
"""
import datetime as dt
import json
import os
import shutil
import sys
import tempfile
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


TMP = Path(tempfile.mkdtemp(prefix="luke-tasks-"))
FEED, PUSH, SENT, STOPPED, NOTES = [], [], [], [], []

# ---------------------------------------------------------------- stand-ins
ROWS = [{"id": "p1", "name": "Heron Yard", "folder": str(TMP / "Heron Yard"), "state": "done"},
        {"id": "p2", "name": "Kestrel Forge", "folder": str(TMP / "Kestrel Forge"), "state": "done"}]
S = types.SimpleNamespace(_same_folder=lambda a, b: bool(a and b) and os.path.normcase(a) == os.path.normcase(b),
                          session_detail=lambda sid, n=14: {"reply": ""})
P = types.ModuleType("luke_phone")
P.SRV = S
P._board_raw = lambda max_age=2.0: [dict(r) for r in ROWS]
P._channels = lambda: []
P._hosted_now = lambda c: ("input", None)
P._squash = lambda t: "".join(ch for ch in str(t).lower() if ch.isalnum())
P._loose = lambda said, name: P._squash(name) in P._squash(said) and len(P._squash(name)) >= 5
P._find_rows = lambda rows, name: [r for r in rows if P._squash(r["name"]) == P._squash(name)]
P._named = lambda said, row, did: P._loose(said, row["name"])
P._alias_hit = lambda said, row: False
P.add_feed = lambda it, phone=False: (FEED.append(it), dict(it, seq=len(FEED)))[1]
P.log = lambda m: None
P._clean = lambda t, n=4000: " ".join(str(t or "").split())[:n]
P.PUSH_BODY = 200
P.PREFS_DEFAULT = {"needs_you": True, "permission": True, "finished": True, "luke": False, "reminder": True}
P._DB = {"devices": [], "settings": {}}
P._LOCK = __import__("threading").RLock()
sys.modules["luke_phone"] = P
PC = types.ModuleType("luke_phone_chat")
PC._act = lambda did, p, msg, fresh, said, mended, **k: (SENT.append((p["name"], msg, k.get("confirmed"))),
                                                         ("Done. I've passed that to " + p["name"] + ".", None))[1]
sys.modules["luke_phone_chat"] = PC
RM = types.ModuleType("luke_remote")
RM.interrupt_project = lambda name: (STOPPED.append(name), f"Stopped {name}.")[1]
RM.away_state = lambda: {"on": False}
sys.modules["luke_remote"] = RM
LT = types.ModuleType("luke_timeline")
LT.add = lambda *a, **k: None
sys.modules["luke_timeline"] = LT
LP = types.ModuleType("luke_projects")
LP.ago = lambda s: f"{int(s)} seconds ago"
sys.modules["luke_projects"] = LP
TERMM = types.ModuleType("luke_term")
TERMM.notify = lambda key, title, body: NOTES.append((key, title, body))
TERMM.hosted_rows = lambda: []
sys.modules["luke_term"] = TERMM
EVENTS = []
CONN = types.ModuleType("luke_connect")
CONN.calendar_events = lambda start, end, max_age_s=300, purpose="today": [dict(e) for e in EVENTS]
sys.modules["luke_connect"] = CONN

import luke_prefs  # noqa: E402
import luke_quiet as Q  # noqa: E402
import luke_tasks as K  # noqa: E402
import luke_triggers as TR  # noqa: E402
import luke_brain as B  # noqa: E402
import luke_phone_push as PP  # noqa: E402
import luke_webpush as WP  # noqa: E402

PP.P = P
WP.P = P
PP._queue_push = lambda kind, it: PUSH.append((kind, dict(it)))
check(not K._FLAGS["on"] and not luke_prefs._MEM["on"], "tasks and prefs start in memory only")


def T(*a):
    return dt.datetime(*a).timestamp()


NOW = T(2026, 12, 16, 10, 0)          # Wednesday 10:00, outside the default quiet hours
CLOCK = {"t": NOW}
K._now = lambda: CLOCK["t"]
K.enable(TMP / "luke_tasks.json")
check(K._FLAGS["on"], "enabled on a temporary file")

# ================================================================ 1. add, done, undo, drop
ok1, line, task, cid = K.add("call the garage", "", "pc", "add call the garage to my list")
check(ok1 and line == "Added to your list: call the garage." and task["kind"] == "task" and cid.startswith("c"), f"plain add: {line}")
check((TMP / "luke_tasks.json").exists(), "written at once after a change (flush)")
saved = json.loads((TMP / "luke_tasks.json").read_text(encoding="utf-8"))
check(saved["tasks"][0]["text"] == "call the garage", "the file holds the task")
check(FEED and FEED[-1].get("event") == "task" and FEED[-1].get("op") == "add", "a PC change is a quiet line on the phone")
okr, line, rem, cid2 = K.add("pick up the parcel", "at 5", "pc")
check(okr and line == "Reminder set: Today 17:00 — pick up the parcel." and rem["kind"] == "reminder" and rem["due_hm"] == "17:00",
      f"reminder add: {line}")
okx, line, _t, _c = K.add("ring the bank", "on the blue moon", "pc")
check(not okx and line.startswith("I couldn't tell when"), f"a when that does not parse: {line}")
okd, line, _t, _c = K.add("odd thing", "on 31 February at 9", "pc")
check(not okd and line.startswith("That date doesn't exist"), f"a date that does not exist says so (2026-12-21): {line}")
okp, line, _t, _c = K.add("old thing", "on 1 January 2020", "pc")
check(not okp and "already passed" in line, f"a past time is refused: {line}")
okw, line, rem2, _c = K.add("remind me to feed the cat at 6pm", "remind me to feed the cat at 6pm", "pc")
check(okw and rem2["text"] == "feed the cat" and rem2["due_hm"] == "18:00", f"the whole sentence: time taken out ({rem2})")
okn, line, plain, _c = K.add("water the plants", "water the plants", "pc")
check(okn and plain["kind"] == "task", "the sentence with no time is a plain task")
okd, line, t2 = K.done("garage", "pc")
check(okd and line == "Done: call the garage." and t2["state"] == "done", f"done by words: {line}")
oku, line, t3 = K.undo("", "pc")
check(oku and t3["state"] == "open" and "back on your list" in line, f"undo the newest change of this origin: {line}")
okdr, line, t4 = K.drop("water the plants", "pc")
check(okdr and t4["state"] == "dropped", "drop")
check(not K.undo("", "phone")[0], "undo only takes back this origin's own change")
check(K.undo(K.last_change(t4["id"]), "pc")[0], "undo by change id")
okz, line, _t, cidz = K.add("call the garage", "", "pc")
check(okz and "already on your list" in line, "the same open task is not added twice")
hits = K.find("the")
check(hits == [], "a word that says nothing finds nothing")
check(not K.done("unicorn", "pc")[0], "nothing found: nothing done")

# ================================================================ 2. coming due, once
FEED.clear()
PUSH.clear()
NOTES.clear()
CLOCK["t"] = T(2026, 12, 16, 17, 0, 5)
f1 = K.tick(CLOCK["t"])
check(len(f1) == 1 and f1[0]["line"] == "Reminder: pick up the parcel." and f1[0]["speak"] and not f1[0]["missed"], f"fires once: {f1}")
check(K.tick(CLOCK["t"] + 5) == [], "never twice for the same time")
ev = [x for x in FEED if x.get("event") == "reminder"]
check(ev and ev[0]["task_id"] == rem["id"] and ev[0]["due_label"] == "Today 17:00" and ev[0]["line"] == "Reminder: pick up the parcel.",
      f"feed event reminder: {ev}")
check(PUSH and PUSH[0][0] == "reminder" and PUSH[0][1]["task_id"] == rem["id"] and PUSH[0][1]["due"], f"push kind reminder: {PUSH}")
check(NOTES and NOTES[0][1] == "Reminder", "a system notification when no Luke window is in use")
st = K.stats_part()
check(st["due"] == 1 and st["open"] >= 2, f"stats: {st}")
g = K.page_get({"since": ["0"]})
check(any(x["id"] == rem["id"] and x["fired_t"] for x in g["tasks"]) and g["fired"], "GET /brain/tasks carries the fired item")
check(K.page_get({"since": [str(f1[0]["seq"])]})["fired"] == [], "since N: only newer fired items")
oks, line, sz = K.snooze("that", "", 0, "pc")
check(oks and sz["due"] - CLOCK["t"] == 600 and line.startswith("Snoozed: Today 17:10"), f"snooze 'that' (the last reminded) 10 min: {line}")
check(K.tick(CLOCK["t"] + 300) == [], "not before the snooze is up")
check(len(K.tick(CLOCK["t"] + 601)) == 1, "after the snooze it comes due again")
okl, line, sz2 = K.snooze(rem["id"], "tomorrow morning", 0, "pc")
check(okl and sz2["due_label"] == "Tomorrow 09:00", f"snooze to words: {line}")

# ================================================================ 3. repeating
CLOCK["t"] = T(2026, 12, 18, 7, 0)   # Friday 07:00
okr2, line, rep, _c = K.add("stand-up notes", "every weekday at 8:30", "pc")
check(okr2 and line == "Every weekday at 08:30 I'll remind you: stand-up notes." and rep["due_label"] == "Today 08:30", f"repeating: {line}")
fr = K.tick(T(2026, 12, 18, 8, 30, 1))
check(rep["id"] in [f["id"] for f in fr], "repeating fires")
r2 = next(x for x in K.list_open() if x["id"] == rep["id"])
check(dt.datetime.fromtimestamp(r2["due"]) == dt.datetime(2026, 12, 21, 8, 30) and r2["fired_t"], "and moves on to Monday")
CLOCK["t"] = T(2026, 12, 18, 9, 0)
okd2, line, r3 = K.done("stand-up notes", "pc")
check(okd2 and not r3["fired_t"] and r3["state"] == "open" and "Next: Mon 21 Dec 08:30" in line, f"done = this time only: {line}")
okd3, line, r4 = K.done(rep["id"], "pc")
check(okd3 and dt.datetime.fromtimestamp(r4["due"]) == dt.datetime(2026, 12, 22, 8, 30), f"done before it comes: skips to the next ({line})")
okdr2, line, r5 = K.drop("stand-up", "pc")
check(okdr2 and r5["state"] == "dropped" and line.startswith("I've stopped reminding you"), "drop stops a repeating one")

# ================================================================ 4. while Luke was off
CLOCK["t"] = T(2026, 12, 19, 10, 0)
K.add("call mum", "at 11", "pc")
K.add("feed the cat", "at 12:30", "pc")
FEED.clear()
K._FLAGS["caught_up"] = False
miss = K.catch_up(T(2026, 12, 19, 14, 0))
check(len(miss) == 1 and miss[0]["missed"] and miss[0]["line"].startswith("While I was off: ") and "call mum (11:00)" in miss[0]["line"]
      and "feed the cat (12:30)" in miss[0]["line"], f"one missed line: {miss}")
check(any(x.get("event") == "missed" for x in FEED), "feed event missed")
check(K.catch_up(T(2026, 12, 19, 14, 0)) == [], "catch_up runs once")
CLOCK["t"] = T(2026, 12, 19, 14, 0)
g = K.page_get({"since": ["0"]})
check(len(g["unsaid"]) == 1, "unsaid until the page has said it")
check(K.ack(miss[0]["seq"]) and K.page_get({"since": ["0"]})["unsaid"] == [], "ack: said once")
check(any(t["overdue"] for t in K.list_open() if t["text"] == "call mum"), "a missed one-off stays open and overdue")
check(K.tick(T(2026, 12, 19, 14, 1)) == [], "a missed one is not fired again by tick")
# a restart: the file is read back, and nothing is said again
K.disable()
check(K.list_open() == [], "disabled: memory only and empty")
K.enable(TMP / "luke_tasks.json")
check(any(t["text"] == "call mum" for t in K.list_open()), "the list comes back from the file")
check(K.catch_up(T(2026, 12, 19, 14, 5)) == [] and K.page_get({"since": ["0"]})["unsaid"] == [], "never repeated after a restart")

# ================================================================ 5. quiet hours, calendar, spoken off
luke_prefs.set("quiet_on", True)
check(luke_prefs.set("quiet_from", "23:00")[0] and luke_prefs.set("quiet_to", "06:30")[0], "quiet hours set")
check(not luke_prefs.set("quiet_from", "25:00")[0] and not luke_prefs.set("quiet_to", "7am")[0], "a bad time is refused")
check(Q.check(T(2026, 12, 19, 23, 30)) == {"speak": False, "why": "quiet hours"}, "quiet after 23:00")
check(not Q.check(T(2026, 12, 20, 6, 29))["speak"], "quiet across midnight until 06:30")
check(Q.check(T(2026, 12, 20, 6, 30))["speak"], "speaks again at 06:30")
check(Q.check(T(2026, 12, 20, 12, 0))["speak"], "speaks at noon")
luke_prefs.set("quiet_from", "08:00")
luke_prefs.set("quiet_to", "12:00")
check(not Q.check(T(2026, 12, 20, 9, 0))["speak"] and Q.check(T(2026, 12, 20, 12, 0))["speak"], "a window within one day")
luke_prefs.set("quiet_on", False)
check(Q.check(T(2026, 12, 20, 9, 0))["speak"], "quiet hours off")
here = dt.datetime(2026, 12, 20, 15, 0).astimezone()
EVENTS[:] = [{"id": "e:c1:0", "title": "Dentist", "start": here - dt.timedelta(minutes=10), "end": here + dt.timedelta(minutes=50),
              "all_day": False}]
check(Q.check(here.timestamp()) == {"speak": False, "why": "during Dentist"}, "never during a calendar event")
check(Q.in_event(here.timestamp()) == "Dentist", "in_event names it")
check(Q.check((here + dt.timedelta(hours=1)).timestamp())["speak"], "after the event")
EVENTS[:] = [{"id": "e:c1:0", "title": "Holiday", "start": here.replace(hour=0), "end": here.replace(hour=0) + dt.timedelta(days=1),
              "all_day": True}]
check(Q.check(here.timestamp())["speak"], "an all-day event does not silence him")
CONN.calendar_events = lambda *a, **k: 1 / 0
check(Q.check(here.timestamp())["speak"], "a failing calendar never stops him (and never raises)")
CONN.calendar_events = lambda start, end, max_age_s=300, purpose="today": [dict(e) for e in EVENTS]
EVENTS.clear()
CLOCK["t"] = T(2026, 12, 20, 10, 0)
K.add("take the bins out", "at 11", "pc")
luke_prefs.set("speak_reminders", False)
fq = K.tick(T(2026, 12, 20, 11, 0, 2))
check(fq and not fq[0]["speak"] and fq[0]["why_quiet"] == "spoken reminders are off", f"spoken reminders off: {fq}")
luke_prefs.set("speak_reminders", True)
luke_prefs.set("quiet_on", True)
luke_prefs.set("quiet_from", "22:00")
luke_prefs.set("quiet_to", "07:00")
K.add("lock the shed", "at 10pm", "pc")
fq = K.tick(T(2026, 12, 20, 22, 0, 2))
check(fq and not fq[0]["speak"] and fq[0]["why_quiet"] == "quiet hours", "a reminder in quiet hours is not spoken")

# ================================================================ 6. whose idea: ask_first for task / remind / when-at
said = "remind me at five to call the garage"
check(B.ask_first("remind", ["at five", "call the garage"], said) == "", "remind in his own words: no question")
q = B.ask_first("remind", ["at five", "renew the insurance before the price goes up again next month"], "what's new")
check(q.startswith("Remind you “renew the insurance") and q.endswith("?"), f"remind the model made up: asked ({q})")
check(B.ask_first("task", ["add", "printer paper"], "add printer paper to my list") == "", "add in his words")
q = B.ask_first("task", ["add", "order a new printer cartridge and some heavy paper for the cards"], "hello there")
check(q.startswith("Add “order a new printer"), f"add not in his words: {q}")
CLOCK["t"] = T(2026, 12, 21, 9, 0)
_o, _l, gt, _c = K.add("phone the garage about the tyres", "", "pc")
check(B.ask_first("task", ["done", "tyres"], "I've sorted the tyres") == "", "done: a word of it in his words")
K._D["last_ref"] = {}
check(B.ask_first("task", ["done", "tyres"], "yes do it").startswith("Mark “phone the garage about the tyres” done?"),
      "done: not named, not the last touched -> asked")
K._D["last_ref"] = {"task_id": gt["id"], "t": time.time()}
K._now = lambda: time.time()
check(B.ask_first("task", ["done", "tyres"], "that's done") == "", "done: 'that' and it was the last touched")
K._now = lambda: CLOCK["t"]
check(B.ask_first("task", ["undo"], "") == "", "undo never asks")
check(B.ask_first("task", ["snooze", "garage", "10"], "snooze the garage one") == "", "snooze in his words")
w = ["Heron Yard", "at 9 tonight", "tell", "Heron Yard", "run the tests"]
check(B.ask_first("when", w, "at 9 tonight tell heron yard to run the tests") == "", "timed tell in his words")
q = B.ask_first("when", w, "what's the weather")
check("tell Heron Yard “run the tests”?" in q and q.startswith("At "), f"timed tell not his: asked ({q})")
r = B.act_ex("remind", ["at five", "renew the insurance before the price goes up again next month"], "pc", "pc", "what's new")
check(not r["ok"] and r.get("ask"), "act_ex returns the question instead of acting")
r = B.act_ex("remind", ["in 2 hours", "stretch"], "pc", "pc", "remind me in 2 hours to stretch")
check(r["ok"] and r["change"] and r["task"]["text"] == "stretch", f"act_ex remind: {r}")
r = B.act_ex("task", ["undo"], "pc", "pc", "undo that")
check(r["ok"] and "off your list" in r["text"], f"act_ex task undo: {r}")
ctx = "\n".join(K.context_lines())
check("YOUR LIST" in ctx and "phone the garage about the tyres" in ctx and gt["id"] in ctx, "the list is in what Claude is shown")

# ================================================================ 7. timed instructions (luke_triggers)
TR.enable(TMP / "luke_triggers.json")
# "tomorrow at 9", not "at 9 tonight": act() reads the real clock and refuses a time already past, so this failed after 21:00
okt, line = TR.act("when", ["Heron Yard", "tomorrow at 9", "tell", "Heron Yard", "run the tests"])
check(okt and "I'll pass “run the tests” to Heron Yard" in line and line.startswith("Will do. "), f"timed tell set: {line}")
w1 = TR.timed()[0]
check(w1["on"] == "at" and w1["then"] == "tell" and w1["grace_s"] == 900 and TR.stats_part()["timed"] == 1, f"timed entry: {w1}")
check(TR.next_at() == w1["at"], "next_at")
now = time.time()
d = TR._load()
d["waiting"][0]["at"] = now - 10
TR._save(d)
fired = TR.tick(now)
check(fired and "so I passed “run the tests” to Heron Yard" in fired[0] and SENT[-1] == ("Heron Yard", "run the tests", True),
      f"fires a tell through _act, confirmed: {fired}")
check(TR.timed() == [], "an 'at' instruction runs once")
okt, line = TR.act("when", ["Kestrel Forge", "every night at 2", "notify", "Back up the drawings."])
check(okt and line.startswith("Will do. Every day at 02:00 I'll remind you: Back up the drawings.") , f"every: {line}")
d = TR._load()
d["waiting"][0]["at"] = now - 5
TR._save(d)
fired = TR.tick(now)
w2 = TR.timed()
check(fired and "Back up the drawings." in fired[0] and w2 and w2[0]["at"] > now, f"every fires and moves on: {fired} {w2}")
n_sent = len(SENT)
okt, line = TR.act("when", ["Heron Yard", "tomorrow at 9", "tell", "Heron Yard", "rebuild"])
d = TR._load()
for x in d["waiting"]:
    if x["on"] == "at":
        x["at"] = now - 2000
for x in d["waiting"]:
    if x["on"] == "every":
        x["at"] = now - 2000
TR._save(d)
fired = TR.tick(now)
check(len(fired) == 2 and all(f.startswith("I was off at ") for f in fired) and len(SENT) == n_sent, f"missed > grace not carried out: {fired}")
check([x["on"] for x in TR.timed()] == ["every"] and TR.timed()[0]["at"] > now, "a missed 'every' skips to the next; a missed 'at' is gone")
# (changed on purpose 1.3, item 15): a scheduled session is offered now (eval/schedule_build/t_schedule.py tests it)
oks, _l = TR.act("when", ["Heron Yard", "tomorrow at 9", "session", "Heron Yard", "go"])
check(oks and TR.drop([x for x in TR.timed() if x["then"] == "session"][0]["id"]), "a scheduled session is offered (and dropped again)")
check(TR.drop(TR.timed()[0]["id"]) and TR.timed() == [], "drop by id")
okt, line = TR.act("when", ["Heron Yard", "finished", "notify", "done"])
check(okt and TR.timed() == [] and TR.stats_part()["waiting"] == 1, "an event instruction is still an event instruction")
TR.act("unwhen", ["all"])

# ================================================================ 8. keeping the PC awake for a reminder
# (changed on purpose 1.3, item 15): the timed tell above is a scheduled run now, which keeps the PC awake too; it is
# taken out here so this section measures the reminder alone
d = TR._load()
d["runs"] = []
TR._save(d)
import luke_power  # noqa: E402
K._now = lambda: time.time()
K.add("check the oven", "in 5 minutes", "pc")
want, why = luke_power._wanted()
check(want and why.startswith("a reminder is due at "), f"pre-wake within ten minutes: {why}")
for t in K.list_open():
    K.drop(t["id"], "pc")
want, why = luke_power._wanted()
check(not want, f"nothing due: no hold ({why})")

# ================================================================ 9. what goes to the phone's push
it = {"seq": 7, "text": "call the garage", "body": "Reminder: call the garage.", "task_id": "t12345678", "due": 1797000000.0}
m = PP.fcm_message("tok", "reminder", it, "full")["message"]
check(m["android"]["priority"] == "high" and m["data"]["title"] == "Reminder" and m["data"]["task_id"] == "t12345678"
      and m["data"]["due"] == "1797000000", f"FCM reminder: {m}")
m = PP.fcm_message("tok", "reminder", it, "ping")["message"]
check(m["data"] == {"kind": "reminder", "seq": "7", "ping": "1"}, f"FCM ping carries no text: {m['data']}")
pl = WP.payload("reminder", it, "full")
check(pl["title"] == "Reminder" and pl["task_id"] == "t12345678" and [a["action"] for a in pl["actions"]] == ["done", "snooze"],
      f"Web Push reminder with Done / Snooze: {pl}")
check(WP.payload("reminder", it, "ping") == {"kind": "reminder", "seq": 7, "ping": 1}, "Web Push ping carries no text")
P._DB["devices"] = [{"device_id": "d1", "fcm": "tok", "prefs": {"needs_you": True}}]
check(dict(P.PREFS_DEFAULT, **P._DB["devices"][0]["prefs"]).get("reminder") is True, "a device that never set the kind gets its default")

# ================================================================ 10. luke_connect.calendar_events (the real module, a stand-in calendar)
import importlib.util  # noqa: E402
os.environ["LUKE_CONNECT_STORE"] = str(TMP / "conn.json")
(TMP / "conn.json").write_text(json.dumps({"conns": [
    {"id": "c1", "kind": "calendar", "name": "Home", "on": True, "cfg": {}},
    {"id": "c2", "kind": "calendar", "name": "Work", "on": True, "cfg": {}, "in_today": False},
    {"id": "c3", "kind": "calendar", "name": "Old", "on": False, "cfg": {}},
    {"id": "c4", "kind": "calendar", "name": "Broken", "on": True, "cfg": {}},
    {"id": "m1", "kind": "mail", "name": "Mail", "on": True, "cfg": {}}]}), encoding="utf-8")
spec = importlib.util.spec_from_file_location("luke_connect_real", IFACE / "luke_connect.py")
LC = importlib.util.module_from_spec(spec)
spec.loader.exec_module(LC)
LC._log = lambda line: None
day = dt.datetime(2026, 12, 21).astimezone()


def cal_events(who, a, b):
    base = [{"start": day + dt.timedelta(hours=15), "end": day + dt.timedelta(hours=16), "all_day": False, "title": f"{who} later"},
            {"start": day + dt.timedelta(hours=9), "end": day + dt.timedelta(hours=10), "all_day": False, "title": f"{who} early", "where": "Room 2"},
            {"start": day, "end": day + dt.timedelta(days=1), "all_day": True, "title": f"{who} all day"}]
    return [e for e in base if e["start"] < b and e["end"] > a]


READ = []


class _Cal2:
    def events(self, cfg, secret, a, b):
        READ.append(cfg.get("_id"))
        if cfg.get("_id") == "c4":
            raise OSError("down")
        return cal_events(cfg.get("_id"), a, b)


d = json.loads((TMP / "conn.json").read_text(encoding="utf-8"))
for c in d["conns"]:
    c["cfg"] = {"_id": c["id"]}
(TMP / "conn.json").write_text(json.dumps(d), encoding="utf-8")
LC._module = lambda kind: _Cal2()
evs = LC.calendar_events(day + dt.timedelta(hours=8), day + dt.timedelta(hours=12))
check([e["conn"] for e in evs] == ["Home", "Home"] and [e["all_day"] for e in evs] == [True, False], f"today: only on and in_today: {evs}")
check(evs[1]["id"] == "e:c1:1" and evs[1]["title"] == "c1 early" and evs[1]["where"] == "Room 2" and evs[1]["start"].tzinfo,
      "ids by place in the day's sorted list; aware times")
check(LC.calendar_errors() == ["Broken"], f"a failing calendar is skipped and named: {LC.calendar_errors()}")
n = len(READ)
LC.calendar_events(day + dt.timedelta(hours=14), day + dt.timedelta(hours=17))
check(len(READ) == n + 1, "the same day again comes from the cache (only the failing one is asked again)")
evs = LC.calendar_events(day + dt.timedelta(hours=14), day + dt.timedelta(hours=17), purpose="quiet")
check(sorted({e["conn"] for e in evs}) == ["Home", "Work"], "for quiet hours every calendar that is on counts")
check(LC.calendar_events("bad", "worse") == [], "never raises")

# ================================================================ 11. nothing written outside the temporary folder
files = sorted(p.name for p in TMP.iterdir())
check(set(files) <= {"luke_tasks.json", "luke_triggers.json", "luke_tasks.json.tmp", "conn.json"}, f"only temporary files: {files}")
check(not (IFACE / "luke_tasks.json").exists() or (IFACE / "luke_tasks.json").stat().st_mtime < NOW + 10 ** 9, "the user's file untouched")
K.disable()
shutil.rmtree(TMP, ignore_errors=True)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
