"""Luke learns from what you say (luke_learn.py, 2026-12-19). Offline: a stand-in for the Haiku call, a synthetic
turns file and notes file in a temporary folder. Nothing reads the user's own turns or notes; nothing reaches Claude.
    python t_learn.py
"""
import json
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


TMP = Path(tempfile.mkdtemp(prefix="luke-learn-"))
FEED = []
P = types.ModuleType("luke_phone")              # stand-in: the feed, and whether a phone is paired
P._DB = {"devices": []}
P.add_feed = lambda item, phone=False: FEED.append(item) or item
sys.modules["luke_phone"] = P

import luke_prefs  # noqa: E402
import luke_learn as L  # noqa: E402

L.MEM_FILE = TMP / "luke_memory.json"
L.TURNS = TMP / "logs" / "turns.jsonl"
L.STATE_FILE = TMP / "luke_learn_state.json"
L.TURNS.parent.mkdir()
L.log = lambda msg: None
ASKED = []                                      # (system, prompt) handed to the stand-in
ANSWER = {"text": "[]", "err": ""}


def fake_haiku(system, prompt):
    ASKED.append((system, prompt))
    return ANSWER["text"], ANSWER["err"]


L.ask_haiku = fake_haiku
L.provider_ok = lambda: True
INUSE = {"v": True}
L.in_use = lambda: INUSE["v"]


def write_turns(rows):
    with open(L.TURNS, "a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def reset():
    for f in (L.MEM_FILE, L.TURNS):
        if f.exists():
            f.unlink()
    L._STATE.update(cursor=0.0, passes=[], last_turn=0.0, running=False, events=[], seq=0)
    ASKED.clear()
    FEED.clear()
    ANSWER.update(text="[]", err="")


# ---------------------------------------------------------------- 1. only the user's own words are sent
reset()
now = time.time()
PLANT_FILE = "PLANTED-FILE-CONTENT secret_budget.xlsx line 42"
PLANT_SESSION = "PLANTED-SESSION-TRANSCRIPT tool_use Bash rm -rf"
PLANT_BOARD = "PLANTED-BOARD-SUMMARY standing: tests pass"
PLANT_ACTION = "PLANTED-ACTION-ARG"
write_turns([
    {"t": now - 600, "origin": "pc", "said": "Dan reviews the KiCad boards for me, always send board questions to him.",
     "heard": "", "reply": "Understood.", "actions": [{"verb": "tell", "args": ["Yarrow Panel", PLANT_ACTION]}],
     "context": PLANT_SESSION, "board": PLANT_BOARD, "file": PLANT_FILE, "timing": {"total": 900}},
    {"t": now - 500, "origin": "pc", "said": "read me the budget file", "reply": PLANT_FILE + " and more of the file", "fx": True},
    {"t": now - 400, "origin": "phone", "said": "what did the session say?", "reply": "It said " + "x" * 400 + PLANT_SESSION},
    {"t": now - 300, "origin": "pc", "said": "", "heard": "I like short answers in the morning", "reply": "Noted."},
])
ANSWER["text"] = json.dumps([{"text": "Dan reviews the KiCad boards.", "kind": "person", "from": "Dan reviews the KiCad boards"}])
made = L.run_pass(now)
check(len(ASKED) == 1, "one Haiku call")
prompt = ASKED[0][1] if ASKED else ""
check("Dan reviews the KiCad boards" in prompt, "the user's said words are sent")
check("I like short answers in the morning" in prompt, "heard words are sent when said is empty")
for p in (PLANT_FILE, PLANT_SESSION, PLANT_BOARD, PLANT_ACTION, "secret_budget", "tool_use", "900"):
    check(p not in prompt, f"never sent: {p}")
check("Luke: Understood." in prompt, "Luke's reply goes along for context")
check(len(made) == 1 and made[0]["source"] == "learned" and made[0]["kind"] == "person", "one learned memory saved")
check(FEED and FEED[-1].get("event") == "learned" and FEED[-1]["text"] == "Noted: Dan reviews the KiCad boards.", "phone feed line")
ev = L.events_since(0)
check(ev["seq"] == 1 and ev["items"][0]["line"] == "Noted: Dan reviews the KiCad boards.", "the page's event")
check(L.events_since(1)["items"] == [], "events since a seq")
check(L.stats_part()["seq"] == 1, "stats seq")
check(L._STATE["cursor"] == now - 300, "the cursor moves to the last turn")
ASKED.clear()
check(L.run_pass(now + 10) == [] and not ASKED, "nothing new: no call")

# ---------------------------------------------------------------- 2. what comes back is checked
U = ["My accountant is Mira, she does the quarterly VAT.", "my password is hunter2 for the NAS",
     "remember my email is dan@example.com", "the office number is 0161 496 0000",
     "I call the PCB project the Panel", "my card is 4111 1111 1111 1111"]
facts = [
    {"text": "Mira is the user's accountant.", "kind": "person", "from": "My accountant is Mira"},
    {"text": "The NAS password is hunter2.", "kind": "preference", "from": "my password is hunter2"},
    {"text": "Their email is dan@example.com.", "kind": "preference", "from": "remember my email is dan@example.com"},
    {"text": "Office number is 0161 496 0000.", "kind": "preference", "from": "the office number is 0161 496 0000"},
    {"text": "Calls the PCB project the Panel.", "kind": "naming", "from": "I call the PCB project the Panel"},
    {"text": "Probably likes cats.", "kind": "preference", "from": "My accountant is Mira"},
    {"text": "Invented fact from Luke.", "kind": "preference", "from": "something the user never said"},
    {"text": "Bad kind fact here.", "kind": "secret", "from": "My accountant is Mira"},
    {"text": "Card is 4111 1111 1111 1111.", "kind": "preference", "from": "my card is 4111 1111 1111 1111"},
]
got = L.parse("Here you go:\n" + json.dumps(facts) + "\nthanks", U)
texts = [g["text"] for g in got]
check("Mira is the user's accountant." in texts, "a plain fact kept")
check(not any("hunter2" in t for t in texts), "password dropped")
check(not any("4111" in t for t in texts), "card number dropped")
check(not any("0161" in t for t in texts), "phone number dropped when not asked")
check(not any("Probably" in t for t in texts), "a guess dropped")
check(not any("Invented" in t for t in texts), "a quote that is not the user's words dropped")
check(not any("Bad kind" in t for t in texts), "unknown kind dropped")
check(len(got) <= 3, "at most three per pass")
got2 = L.parse(json.dumps([facts[2]]), U)
check(len(got2) == 1 and "dan@example.com" in got2[0]["text"], "an e-mail kept when they asked to remember it")
check(L.parse("not json at all", U) == [] and L.parse("{}", U) == [] and L.parse("[1, 2]", U) == [], "bad answers give nothing")
for s in ("my api key is sk-abcdefghijklmnop1234", "IBAN GB29 NWBK 6016 1331 9268 19", "token ghp_abcdefghijklmnopqrstuvwx",
          "a0f3c9e1b2d4a6f8c0e2b4d6f8a0c2e4"):
    check(L.SECRET.search(s), f"secret pattern: {s[:20]}")
for s in ("Dan reviews the KiCad boards.", "Prefers short answers before 9 am.", "Calls Yarrow Panel the panel.",
          "Has a stand-up every Monday at 10:30."):
    check(not L.SECRET.search(s) and not L._phone(s), f"ordinary fact kept: {s}")

# ---------------------------------------------------------------- 3. duplicates and updates
reset()
e1, w1, _ = L.add("Dan reviews the KiCad boards", source="learned", kind="person", frm="x")
e2, w2, _ = L.add("Dan reviews the KiCad boards.", source="learned", kind="person", frm="x")
check(e1 and w1 == "added" and e2 is None and w2 == "same", "the same memory twice is kept once")
e3, w3, notes = L.add("Dan reviews the KiCad boards and the BOM", source="learned", kind="person", frm="x")
check(w3 == "updated" and len(notes) == 1 and notes[0]["text"] == "Dan reviews the KiCad boards and the BOM", "an update replaces the older line")
L.add("Mira does the quarterly VAT", source="you")
e4, w4, notes = L.add("Mira does the quarterly VAT returns", source="learned", kind="person", frm="x")
check(e4 is None and any(n["text"] == "Mira does the quarterly VAT" and n["source"] == "you" for n in notes), "the user's own note is never replaced by a learned one")
_, _, notes = L.add("Dan reviews the KiCad boards and the BOM", source="you")
check(sum(1 for n in notes if "KiCad" in n["text"]) == 1 and next(n for n in notes if "KiCad" in n["text"])["source"] == "you",
      "the user saying it replaces the learned copy")

# ---------------------------------------------------------------- 4. the cap: least recently used learned ones go, never the user's
reset()
for i in range(10):
    L.add(f"user note number {i} alpha{i}", source="you")
base = time.time()
for i in range(45):
    e, _, _ = L.add(f"topic{i} zeta{i} omega{i}", source="learned", kind="preference", frm="x")
notes = L.load()
check(len(notes) == L.CAP, "capped at 50")
check(sum(1 for n in notes if n["source"] == "you") == 10, "every user note kept")
# mark one old learned memory as used: it outlives newer unused ones
oldest = min((n for n in notes if n["source"] == "learned"), key=lambda n: n["t"])
data = json.loads(L.MEM_FILE.read_text(encoding="utf-8"))
for d in data:
    if d["source"] == "learned":
        d["t"] = int(base) - 1000 + int(d["text"].split()[0][5:])
    if d["id"] == oldest["id"]:
        d["used"] = int(base) + 10
L.MEM_FILE.write_text(json.dumps(data), encoding="utf-8")
L.add("psi chi phi", source="learned", kind="preference", frm="x")
L.add("rho tau upsilon", source="learned", kind="preference", frm="x")
notes = L.load()
ids = {n["id"] for n in notes}
check(oldest["id"] in ids, "a recently used memory is kept")
check(len(notes) == L.CAP and sum(1 for n in notes if n["source"] == "you") == 10, "still 50, user notes untouched")
check(not any(n["text"].startswith("topic1 ") for n in notes), "the least recently used learned one went")
# only user notes beyond the cap: none dropped up to YOU_MAX
reset()
for i in range(60):
    L.add(f"user note {i} kappa{i}", source="you")
check(len(L.load()) == 60, "user notes are never dropped for the cap (up to the old 80)")

# ---------------------------------------------------------------- 5. used marking
reset()
L.add("Dan reviews the KiCad boards", source="learned", kind="person", frm="x")
L.add("Prefers tea", source="you")
check(L.mark_used("I've asked Dan to look at the KiCad layout.") == 1, "a reply naming a memory marks it")
n = next(n for n in L.load() if "Dan" in n["text"])
check(n["used"] > 0, "used time written")
check(L.mark_used("The weather is fine.") == 0, "an unrelated reply marks nothing")
L.on_turn({"t": 123.0, "reply": "tea is ready"})
check(L._STATE["last_turn"] == 123.0, "a turn restarts the pause clock")

# ---------------------------------------------------------------- 6. when a pass may run
reset()
t0 = time.time()
write_turns([{"t": t0 - 30, "origin": "pc", "said": "I prefer metric units always", "reply": "Understood."}])
L._STATE["last_turn"] = t0 - 30
yes, why = L.due(t0)
check(not yes and why == "conversation going on", "no pass while the conversation goes on")
yes, why = L.due(t0 + L.PAUSE_S)
check(yes, "a pass once it pauses")
luke_prefs.set("learn", False)
yes, why = L.due(t0 + L.PAUSE_S)
check(not yes and why == "off", "the off switch stops passes")
luke_prefs.set("learn", True)
INUSE["v"] = False
check(L.due(t0 + L.PAUSE_S) == (False, "not in use"), "no window and no phone: no pass")
INUSE["v"] = True
L.provider_ok = lambda: False
check(L.due(t0 + L.PAUSE_S) == (False, "provider"), "not Claude: no pass")
L.provider_ok = lambda: True
L._STATE["passes"] = [t0 - 60 * i for i in range(L.MAX_PASSES_HOUR)]
check(L.due(t0 + L.PAUSE_S) == (False, "rate"), "rate limit: a few passes an hour")
L._STATE["passes"] = [t0 - 4000] * 10
check(L.due(t0 + L.PAUSE_S)[0], "old passes do not count")
L._STATE["cursor"] = t0
check(L.due(t0 + L.PAUSE_S) == (False, "nothing new"), "nothing since the cursor: no pass")
# a failed call keeps the cursor, so the turns are looked at again
reset()
write_turns([{"t": t0 - 600, "origin": "pc", "said": "I prefer metric units always", "reply": "Understood."}])
ANSWER.update(text="", err="no answer in time")
check(L.run_pass(t0) == [] and L._STATE["cursor"] == 0.0, "a failed call keeps the cursor")
ANSWER.update(text=json.dumps([{"text": "Prefers metric units.", "kind": "preference", "from": "I prefer metric units always"}]), err="")
made = L.run_pass(t0)
check(len(made) == 1 and L._STATE["cursor"] == t0 - 600, "the next pass learns it")

# ---------------------------------------------------------------- 7. old notes files load
reset()
L.MEM_FILE.write_text(json.dumps(["plain string note", {"id": "ab12cd34", "text": "old dict note", "t": 1700000000},
                                  {"text": ""}, 42, {"id": "ab12cd34", "text": "dup id"}]), encoding="utf-8")
notes = L.load()
check(len(notes) == 2, "plain strings and old dicts load, junk skipped")
check(all(n["source"] == "you" for n in notes), "old notes count as the user's own")
check(notes[1]["id"] == "ab12cd34" and notes[1]["t"] == 1700000000, "old fields kept")
gone, notes = L.forget("ab12cd34")
check(gone == "old dict note" and len(notes) == 1, "forget by id")
gone, _ = L.forget(match="plain string note", learned_only=True)
check(gone is None, "learned_only never forgets the user's own (phone Undo)")
gone, notes = L.forget(match="the plain note")
check(gone == "plain string note" and notes == [], "forget by words")
L.MEM_FILE.write_text("not json", encoding="utf-8")
check(L.load() == [], "an unreadable file is empty")

# ---------------------------------------------------------------- 8. enable: a first start learns only from now on
reset()
if L.STATE_FILE.exists():
    L.STATE_FILE.unlink()
before = time.time()
L.enable(L.STATE_FILE)
check(L._STATE["cursor"] >= before, "first start: cursor at now (never what was said before)")
check(L.STATE_FILE.exists(), "state file written")
L._STATE["cursor"] = 5.0
L._save_state()
L._STATE["cursor"] = 0.0
L.enable(L.STATE_FILE)
check(L._STATE["cursor"] == 5.0, "the cursor survives a restart")
L._STATE["on"] = False

# ---------------------------------------------------------------- 9. the server's notes functions go through luke_learn
src = (IFACE / "luke_server.py").read_text(encoding="utf-8")
check("return luke_learn.add(text, source=\"you\")[2]" in src and "luke_learn.forget(note_id, match)" in src, "server delegates")
check(luke_prefs.DEFAULTS.get("learn") is True, "learn is on by default")
http = (IFACE / "luke_phone_http.py").read_text(encoding="utf-8")
check("/phone/memory/forget" in http and "learned_only=True" in http, "phone Undo forgets only a learned memory")

print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
