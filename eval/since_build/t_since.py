"""Since you left (luke_since, luke_today; 1.3.1 roadmap item 23). Offline: the user's turn times, the board, the
digest, the calendar and the list are stand-ins; the timeline and its ledger are in memory. State is written only
under this suite's scratch folder. The clock is fixed: every call takes `now`.
    python t_since.py
"""
import datetime as dt
import json
import os
import shutil
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
SCRATCH = HERE / "scratch" / "run"
shutil.rmtree(SCRATCH, ignore_errors=True)
SCRATCH.mkdir(parents=True)
os.environ["LUKE_CONNECT_STORE"] = str(SCRATCH / "conn.json")
ok = bad = 0


def check(cond, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if cond else (ok, bad + 1)
    if not cond:
        print("FAIL", what, flush=True)


def at(day, h, m=0):
    return (dt.datetime(2026, 12, day) + dt.timedelta(hours=h, minutes=m)).timestamp()


def hm(t):
    return dt.datetime.fromtimestamp(t).strftime("%H:%M")


NOW = at(21, 8, 30)                     # Monday morning
LEFT = at(20, 23, 5)                    # his last word last night

# ---------------------------------------------------------------- stand-ins (never the real phone, board or tasks)
ROWS = []
P = types.ModuleType("luke_phone")
P._board_raw = lambda max_age=2.0: [dict(r) for r in ROWS]
P.add_feed = lambda it, phone=False: dict(it, seq=1)
P.log = lambda m: None
sys.modules["luke_phone"] = P
PP = types.ModuleType("luke_phone_push")
PP._queue_push = lambda kind, it: None
sys.modules["luke_phone_push"] = PP
DIGEST = {"projects": []}
RM = types.ModuleType("luke_remote")
RM.digest = lambda since: DIGEST
sys.modules["luke_remote"] = RM
TK = types.ModuleType("luke_tasks")
TK.page_get = lambda q: {"tasks": []}
sys.modules["luke_tasks"] = TK
TR = types.ModuleType("luke_triggers")
TR.runs = lambda since=0: []
TR.start = lambda: None
sys.modules["luke_triggers"] = TR

import luke_connect as LC  # noqa: E402
import luke_since as S  # noqa: E402
import luke_timeline as TL  # noqa: E402
import luke_today as T  # noqa: E402

check(not TL.file_on(), "the timeline is in memory only (never the user's log)")
LC.calendar_events = lambda lo, hi, purpose="": []
LC.calendar_errors = lambda: []
CONNS = []
LC.conns = lambda public=False: [dict(c) for c in CONNS]
T.disable()
TURNS = []
S._HOOK["turns"] = lambda: list(TURNS)
S._HOOK["board"] = lambda: [dict(r) for r in ROWS]

# ================================================================ 1. when he left
L = S.left
check(L([], NOW) == (0.0, 0.0), "no turns: no block (it cannot be known when he left)")
check(L([LEFT], NOW) == (LEFT, NOW), "one turn last night, nothing since: left then, back now")
check(L([at(20, 21), LEFT, at(21, 8, 0)], NOW) == (LEFT, at(21, 8, 0)), "back = his first word after the gap")
check(L([at(20, 21), LEFT, at(21, 8), at(21, 8, 20)], NOW) == (LEFT, at(21, 8)), "later turns today keep the same gap")
check(L([at(21, 1), at(21, 7, 30)], NOW) == (at(21, 1), at(21, 7, 30)), "a 6 h pause on the same day counts")
check(L([at(21, 3), at(21, 7)], NOW) == (0.0, 0.0), "a 4 h pause within one day is not leaving")
check(L([at(20, 23, 50), at(21, 0, 10)], at(21, 0, 30)) == (0.0, 0.0), "midnight with a 20 min pause is not leaving")
check(L([at(20, 23, 0), at(21, 0, 30)], at(21, 0, 40)) == (at(20, 23), at(21, 0, 30)), "a new day after a pause of an hour or more counts")
check(L([at(19, 22), at(20, 9), at(20, 23, 50), at(21, 0, 20)], at(21, 0, 40)) == (0.0, 0.0),
      "a gap that ended yesterday is not today's block (he worked on past midnight)")
check(L([at(17, 22)], NOW) == (0.0, 0.0), "activity more than three days back is not looked at")
check(L([NOW + 60, LEFT], NOW) == (LEFT, NOW), "a turn time in the future is ignored")
W = S.when_words
check(W(LEFT, NOW) == "last night", "23:05 yesterday is last night")
check(W(at(20, 14), NOW) == "yesterday", "14:00 yesterday is yesterday")
check(W(at(21, 2), NOW) == "last night", "02:00 today is last night")
check(W(at(18, 20), NOW) == "on Friday", "further back: the day's name")
check(not any(c.isdigit() for c in W(at(18, 20), NOW) + W(LEFT, NOW)), "the when words carry no number (the brief's check counts numbers)")

# ================================================================ 2. the block, from the timeline and the board
FH, FK, FW, FT = (str(SCRATCH / n) for n in ("Heron Yard", "Kestrel Forge", "Wren Mill", "Tern Quay"))
TL.add(FH, "sent", "Fix the failing migration test", name="Heron Yard", t=at(20, 22, 50), dedupe=False)
TL.add(FH, "turn", "Finished a turn after 4 min", name="Heron Yard", t=at(20, 23, 20), dedupe=False)
TL.add(FH, "turn", "Finished a turn after 9 min", name="Heron Yard", t=at(20, 23, 40), dedupe=False)
TL.add(FK, "sent", "Run the nightly import", name="Kestrel Forge", t=at(20, 22, 0), dedupe=False)
TL.add(FK, "turn", "Finished a turn", name="Kestrel Forge", t=at(21, 0, 15), dedupe=False)
TL.add(FK, "limit", "Stopped by the usage limit", name="Kestrel Forge", t=at(21, 1, 10), dedupe=False)
TL.add(FW, "turn", "Finished a turn", name="Wren Mill", t=at(20, 20, 0), dedupe=False)        # before he left
TL.add(FT, "sent", "Tidy the README", name="Tern Quay", t=at(21, 8, 10), dedupe=False)          # after he came back
TL.add(FT, "turn", "Finished a turn", name="Tern Quay", t=at(21, 8, 15), dedupe=False)
ROWS[:] = [{"id": "hy000001", "name": "Heron Yard", "folder": FH, "state": "done", "age_s": NOW - at(20, 23, 40),
            "finished": {"id": "f1", "ran_s": 1500, "age_s": NOW - at(20, 23, 40), "away": True}, "questions": []},
           {"id": "kf000001", "name": "Kestrel Forge", "folder": FK, "state": "stalled", "age_s": NOW - at(21, 1, 10),
            "stopped_by": "rate_limit", "questions": []},
           {"id": "wm000001", "name": "Wren Mill", "folder": FW, "state": "done", "age_s": NOW - at(20, 20), "questions": []},
           {"id": "tq000001", "name": "Tern Quay", "folder": FT, "state": "done", "age_s": NOW - at(21, 8, 15), "questions": []},
           {"id": "", "name": "", "folder": "", "state": "done"}]
TURNS[:] = [at(20, 21), LEFT, at(21, 8)]
b = S.block(NOW)
check(b and b["left_t"] == round(LEFT, 1) and b["back_t"] == round(at(21, 8), 1) and b["when"] == "last night", f"the block's window ({b and b['when']})")
names = [i["name"] for i in b["items"]]
check(names == ["Kestrel Forge", "Heron Yard"], f"stalled first, then finished; nothing from before he left or after he came back ({names})")
kf, hy = b["items"]
check(kf["kind"] == "stalled" and kf["must"] and "stopped partway at 01:10" in kf["text"] and "the usage limit" in kf["text"],
      f"a stalled row: when and why, and it must be said ({kf['text']})")
check(hy["kind"] == "finished" and not hy["must"] and "finished at 23:40" in hy["text"] and "after 2 turns" in hy["text"],
      f"a finished row: when, and the turns ({hy['text']})")
check("“Fix the failing migration test”" in hy["text"] and hy["asked"] == "Fix the failing migration test",
      "the last thing he asked that project")
check("“Run the nightly import”" in kf["text"], "the last thing asked, also for the stalled one")
check(b["items"][0]["text"].startswith("Since you left last night, Kestrel Forge"), f"the first fact opens the block ({b['items'][0]['text']})")
check(len({i["id"] for i in b["items"]}) == len(b["items"]) and all(i["id"].startswith("s:") for i in b["items"]), "items carry their own ids")
check(kf["project_id"] == "kf000001" and kf["line"].startswith("Stopped partway"), "row fields for the page")
check(b["label"] == "Since you left last night" and b["acked"] is False and b["key"] == f"{LEFT:.1f}", "label and key")
# a chained instruction carried out while he was away is in the record (who = trigger)
e = TL.record("tell", "Told Wren Mill “run the tests” when Heron Yard finished", who="trigger", folder=FW, name="Wren Mill")
e["t"] = at(20, 23, 41)
e2 = TL.record("tell", "Told Wren Mill “something”", who="pc", folder=FW, name="Wren Mill")
e2["t"] = at(20, 23, 42)
e3 = TL.record("tell", "Told Wren Mill “late”", who="trigger", folder=FW, name="Wren Mill", result="failed")
e3["t"] = at(20, 23, 43)
TL._CACHE.update(key=None)
b = S.block(NOW)
did = [i for i in b["items"] if i["kind"] == "did"]
check(len(did) == 1 and did[0]["text"] == "At 23:41, as you'd asked: Told Wren Mill “run the tests” when Heron Yard finished.",
      f"what a trigger did for him is said; his own and failed acts are not ({[i['text'] for i in did]})")
# with nothing since he left there is no block worth saying
TURNS[:] = [at(21, 8, 20)]
check(S.block(NOW) is None, "no gap ending today: no block")
TURNS[:] = [at(20, 21), LEFT, at(21, 8)]
S._HOOK["board"] = lambda: (_ for _ in ()).throw(RuntimeError("board down"))
b0 = S.block(NOW)
check(b0 is not None and all(i["kind"] == "did" for i in b0["items"]), "a board that cannot be read leaves only the record's lines")
S._HOOK["board"] = lambda: [dict(r) for r in ROWS]
# turn record on disk is read only under the real server (enable)
S._HOOK["turns"] = None
check(S._turn_times() == [], "without enable() the user's own turn record is never read")
logs = SCRATCH / "logs"
logs.mkdir()
S.HERE = SCRATCH
(logs / "turns.jsonl").write_text("\n".join(json.dumps(x) for x in [
    {"t": at(20, 21), "said": "hello", "reply": "hi"}, {"t": LEFT, "heard": "tell heron yard to fix it"},
    {"t": at(21, 8), "said": "", "heard": "", "reply": "Good morning"}, "not json"]) + "\nnot json\n", encoding="utf-8")
S.enable(SCRATCH / "luke_since.json")
check(sorted(S._turn_times()) == [at(20, 21), LEFT], "turn times from the record; a page-worded turn (no words of his) is not his activity")
S.disable()
S._HOOK["turns"] = lambda: list(TURNS)

# ================================================================ 3. in Today and the brief
T.disable()
S.disable()
DIGEST["projects"] = [{"project_id": "hy000001", "name": "Heron Yard", "did": "2 turns finished", "standing": "", "last_t": at(20, 23, 40)},
                      {"project_id": "x", "name": "Atlas", "did": "1 turn finished", "standing": "", "last_t": at(21, 2)}]
doc = T.build(NOW)
check(isinstance(doc.get("since"), dict) and len(doc["since"]["items"]) == 3, "Today's document carries the block")
pub = T.public(doc)
check(pub["since"]["items"][0]["name"] == "Kestrel Forge", "the page gets it")
bf = T.brief(doc, "claude_code", since=True)
texts = [f["text"] for f in bf["facts"]]
check(texts[0].startswith("Since you left last night") and bf["since_key"] == doc["since"]["key"], f"the page's brief opens with it ({texts[:2]})")
check(not any(t.startswith("Since last time, Heron Yard") for t in texts) and any(t.startswith("Since last time, Atlas") for t in texts),
      "the overnight digest is not said twice for a project the block covers")
check(bf["plain"].startswith("Since you left last night, Kestrel Forge") and "stopped partway at 01:10" in bf["plain"],
      f"the plain brief opens with it ({bf['plain'][:80]})")
check(bf["use_model"] and "01:10" in bf["facts"][0]["nums"], "the model may word it; its times are the facts' own")
nb = T.brief(doc, "claude_code")
check(not any(f["text"].startswith("Since you left") for f in nb["facts"]) and nb["since_key"] == "", "the phone's brief does not carry it")
# check_reply: numbers and times only from the facts, the stalled project must be said
good = "Morning. Kestrel Forge stopped at 01:10 on the usage limit, and Heron Yard finished at 23:40."
check(T.check_reply(good, bf)[0], f"a faithful wording passes ({T.check_reply(good, bf)})")
check(not T.check_reply("Morning. Kestrel Forge stopped at 02:10 and Heron Yard finished at 23:40.", bf)[0], "a wrong time fails")
check(not T.check_reply("Morning. Heron Yard finished at 23:40 after 5 turns.", bf)[0], "a wrong count fails")
check(not T.check_reply("Morning. Heron Yard finished at 23:40.", bf)[0], "leaving out the project that stopped fails")
check(T.checked("Kestrel Forge stopped at 02:10.", bf)["text"] == bf["plain"], "a failing wording falls back to the template")
# withheld facts follow the brief's rules: a policy-never connection's fact is held back; the block is not
CONNS[:] = [{"id": "m9", "kind": "mail", "name": "Private mail", "on": True, "policy": "never", "in_brief": True}]
doc2 = dict(doc, mail={"items": [{"id": "m:m9:1", "conn_id": "m9", "from_name": "Sam Ortiz", "subject": "Secret plans", "tier": "person"}],
                       "counts": {}, "by_conn": {}})
b2 = T.brief(doc2, "openai_api", since=True)
check("Secret plans" not in b2["safe_plain"] and "stopped partway at 01:10" in b2["safe_plain"], "safe_plain keeps the block, drops the never-leaves fact")
check(b2["withheld"] == ["Private mail"] and any(f["text"].startswith("Since you left") for f in b2["facts"]), "withheld as for any brief")
check(not b2["use_model"], "another cloud service never words it")
CONNS[:] = []

# ================================================================ 4. said once
S.enable(SCRATCH / "luke_since.json")
T._CACHE.update(t=0.0, doc=None, day="")
real_build = T.build
T.build = lambda now=None, fresh=False: real_build(NOW)
try:
    g = T.page_get({"brief": ["1"]})
    check(g["brief"]["since_key"] and g["since"]["acked"] is False and g["brief"]["facts"][0]["text"].startswith("Since you left"),
          "the first brief carries it, unsaid")
    c = T.page_post("/brain/today/check", {"id": g["brief"]["id"], "reply": "Heron Yard finished at 23:40."})
    check(not c["ok"] and c["text"].startswith("Since you left"), "the check reads the same facts (the template has the block)")
    T.page_post("/brain/today/briefed", {"id": g["brief"]["id"]})
    check(S.acked(g["brief"]["since_key"]), "a given brief acks its block")
    g2 = T.page_get({"brief": ["1"]})
    check(g2["since"]["acked"] is True and g2["brief"]["since_key"] == "" and
          not any(f["text"].startswith("Since you left") for f in g2["brief"]["facts"]), "never said twice; Today still shows it, marked said")
    saved = json.loads((SCRATCH / "luke_since.json").read_text(encoding="utf-8"))
    check(g["brief"]["since_key"] in saved["acked"], "the ack is kept on disk")
    S.disable()
    check(not S.acked(g["brief"]["since_key"]), "(memory cleared)")
    S.enable(SCRATCH / "luke_since.json")
    check(S.acked(g["brief"]["since_key"]), "a restart keeps it said")
    check(S.ack(g["brief"]["since_key"]) is False and S.ack("") is False, "acking twice or nothing is a no-op")
    # an older page posts briefed without an id: the latest brief's block is acked
    S.disable()
    T._BRIEFS.clear()
    g3 = T.page_get({"brief": ["1"]})
    T.page_post("/brain/today/briefed", {})
    check(S.acked(g3["brief"]["since_key"]), "briefed without an id acks the latest brief's block")
    for i in range(14):
        S.ack(f"k{i}")
    check(len(S._D["acked"]) == 10, "at most ten keys kept")
finally:
    T.build = real_build
    S.disable()
    T.disable()

# ================================================================ 5. the page's source
js = (IFACE / "ui" / "src" / "js" / "47-today.js").read_text(encoding="utf-8")
check("tdSection('since'" in js and "termApi('/brain/today/briefed',{id:b.id||''})" in js, "the page draws the section and posts the brief's id")
check("innerHTML" not in js.split("// Since you left (1.3.1)")[1].split("// Next")[0], "the section writes text only")

shutil.rmtree(HERE / "scratch", ignore_errors=True)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
