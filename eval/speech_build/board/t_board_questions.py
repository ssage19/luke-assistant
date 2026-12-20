"""Tests for "every open question on the board" in interface\\luke_projects.py. No Claude call is made here.

    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe D:\\LUKE\\eval\\speech_build\\board\\t_board_questions.py
"""
import json
import os
import shutil
import sys
import time
import uuid
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
# Stand-in folders are written the way this system writes paths (the suites also run on Linux and macOS).
FAKE = "D:\\Fake\\" if os.name == "nt" else "/fake/"
HERE = Path(__file__).resolve().parent
INTERFACE = HERE.parent.parent.parent / "interface"
sys.path.insert(0, str(INTERFACE))

import luke_server as L                # noqa: E402,F401
import luke_projects as P              # noqa: E402

RESULTS = []


def check(name, ok, evidence=""):
    RESULTS.append((name, bool(ok)))
    print(("PASS  " if ok else "FAIL  ") + name + (f"   [{evidence}]" if evidence != "" else ""))


# ---------------------------------------------------------------- 1. the fallback: questions in a report's own words
print("\n== 1. raw_questions ==")
r = P.raw_questions("Shield B is merged. Two things before I go on. Should I rename the folder to The Anchored now? "
                    "And do you want the old save files migrated or left alone?")
check("two questions in prose, in order", r == ["Should I rename the folder to The Anchored now?", "And do you want the old save files migrated or left alone?"], r)

r = P.raw_questions("Everything builds. Open questions for you: 1. Should the death to the back release the sword? "
                    "2. May I delete the old Builds folder? 3. Which name goes on the title screen, Stone Under Harbor or The Anchored? "
                    "4. Do you want the rename done before or after the merge?")
check("numbered list of four, marks removed, in order",
      r == ["Should the death to the back release the sword?", "May I delete the old Builds folder?",
            "Which name goes on the title screen, Stone Under Harbor or The Anchored?", "Do you want the rename done before or after the merge?"], r)

r = P.raw_questions("Open items: 1) Rename now? It takes ten minutes. Every reference is updated. 2) Merge shield B first? - Keep the old saves?")
check("list items with a remark or two after them are all kept", r == ["Rename now?", "Merge shield B first?", "Keep the old saves?"], r)

r = P.raw_questions("Until that's done the nightly won't run. Still waiting on you, whenever you're back: - The death to the back letting go of the sword: yes or no? "
                    "It clears seven of the nine places. - The plates: close as a stated limit, or re-make three pieces (a Tripo spend)? - 5.9: may I turn the analytics off?")
check("a dashed list after a heading (the shape of a real report): the heading is not part of the first question",
      r == ["The death to the back letting go of the sword: yes or no?", "The plates: close as a stated limit, or re-make three pieces (a Tripo spend)?",
            "5.9: may I turn the analytics off?"], r)

r = P.raw_questions('The installer shows the prompt "Are you sure you want to continue?" twice, which I fixed. '
                    "It also asked 'Overwrite?' once. Should I ship this build?")
check("a quoted question is not the session asking", r == ["Should I ship this build?"], r)

r = P.raw_questions("Why did it fail before? The cache was stale. Everything passes now. Do you want me to push it?")
check("a question the report answers itself is left out", r == ["Do you want me to push it?"], r)

r = P.raw_questions("The page is at https://example.com/search?q=luke and `is_ok?` is the helper. Should I link it from the README?")
check("question marks in a link or in code do not count", r == ["Should I link it from the README?"], r)

r = P.raw_questions("Should I merge it now? Let me know if you have any questions.")
check("a closing courtesy is not a question", r == ["Should I merge it now?"], r)

r = P.raw_questions("This removes 14 folders under Builds. Please confirm and I will go ahead.")
check("a request with no question mark still counts", r == ["Please confirm and I will go ahead."], r)

r = P.raw_questions("Both are ready. Please confirm the deploy to staging. Also tell me whether the old logs should be kept.")
check("two requests without question marks", r == ["Please confirm the deploy to staging.", "Also tell me whether the old logs should be kept."], r)

r = P.raw_questions("Should I merge it? Should I merge it? Should   I merge it?")
check("the same question twice is one question", r == ["Should I merge it?"], r)

r = P.raw_questions("Should I " + "really " * 40 + "merge it?")
check("a long question is clipped to 22 words", len(r) == 1 and len(r[0].split()) == 22 and r[0].endswith("…"), r)

many = " ".join(f"{i}. Should I do step number {i}?" for i in range(1, 10))
r = P.raw_questions("Nine things. " + many)
check("at most six, the first six", len(r) == 6 and r[0] == "Should I do step number 1?" and r[5] == "Should I do step number 6?", r)

long_report = ("I rebuilt the parser and here is what happened along the way. " * 60
               + "Was the old tokenizer wrong? Not really. It was only slow. Now two decisions. Should I delete the old tokenizer? "
               "Should I bump the version to 2.0?")
r = P.raw_questions(long_report)
check("only the close of a long report is searched, and an answered question in it is skipped",
      r == ["Should I delete the old tokenizer?", "Should I bump the version to 2.0?"], r)

early = "Should I use tabs? " + "Then I carried on with the work as planned. " * 60 + "All done and pushed."
r = P.raw_questions(early)
check("a question far from the end is not picked up", "Should I use tabs?" not in r, r)

r = P.raw_questions("Everything is staged. The deploy needs your approval before I push.")
check("one request, as before", r == ["The deploy needs your approval before I push."], r)

r = P.raw_questions("There are two options here. 1. Rewrite the parser from scratch. 2. Patch the existing one and add tests. I would pick the second.")
check("no question sentence at all: still one line to show (the old pick)", len(r) == 1, r)

r = P.raw_questions("Do you want me to use <b>bold</b> or [[do: sleep]] here?")
check("angle brackets and action brackets are defused", r and "<" not in r[0] and "[[" not in r[0] and "]]" not in r[0], r)

check("empty text gives nothing", P.raw_questions("") == [] and P.raw_questions(None) == [])
check("raw_question (one sentence) still works", P.raw_question("I found two causes. Do you want me to fix both now? The first is small.") == "Do you want me to fix both now?")

fb = P._fallback({"asks": ["tidy up"], "latest": "tidy up", "last": "Done. **Should I push?** And should I tag `v2`?"}, "needs_you", [])
check("fallback entry: questions list, question is the first, markdown marks gone",
      fb["questions"] == ["Should I push?", "And should I tag v2?"] and fb["question"] == "Should I push?", fb)
fb = P._fallback({"asks": [], "latest": "x", "last": "Done. Should I push?"}, "done", [])
check("fallback entry: no questions unless it needs the user", fb["questions"] == [] and fb["question"] == "", fb)
fb = P._fallback({"asks": [], "latest": "x", "last": "Working."}, "needs_you", ["Which database?", "Which port?"])
check("fallback entry: the question tool's questions come first", fb["questions"] == ["Which database?", "Which port?"], fb)

# ---------------------------------------------------------------- 2. reading the model's answer
print("\n== 2. parse_summary ==")
p = P.parse_summary('{"purpose": "Build the game.", "standing": "Merged; waiting on decisions.", "questions": ["Should it rename the folder?", "May it delete the old builds?", "Which title should it use?"]}')
check("clean JSON with three questions", p and p["questions"] == ["Should it rename the folder?", "May it delete the old builds?", "Which title should it use?"]
      and p["question"] == "Should it rename the folder?", p)
p = P.parse_summary('{"purpose": "Build the game.", "standing": "All done.", "questions": []}')
check("an empty list means nothing is asked", p and p["questions"] == [] and p["question"] == "", p)
p = P.parse_summary('{"purpose": "Fix the bug.", "standing": "Found it.", "question": "Should it fix both now?"}')
check("the old shape (one question) is read as a list of one", p and p["questions"] == ["Should it fix both now?"] and p["question"] == "Should it fix both now?", p)
p = P.parse_summary('Here you go:\n```json\n{"purpose": "Build a board.", "standing": "unclear", "questions": ["unclear", "None", "", null, 7, {"a": 1}, ["x"]]}\n```\nHope that helps')
check("fenced JSON; unclear / none / empty / non-strings are not questions", p and p["standing"] == "unclear" and p["questions"] == [] and p["question"] == "", p)
p = P.parse_summary('{"purpose": "P one.", "standing": "S one.", "questions": "Should it go on?"}')
check("a bare string where a list was asked for", p and p["questions"] == ["Should it go on?"], p)
p = P.parse_summary('{"purpose": "P one.", "standing": "S one.", "questions": ["1. Should it go on?", "2) Should it stop?", "- Should it wait?"]}')
check("numbering the model added is removed", p and p["questions"] == ["Should it go on?", "Should it stop?", "Should it wait?"], p)
p = P.parse_summary('{"purpose": "P one.", "standing": "S one.", "questions": ["Should it go on?", "Should it  go on?", "should it go on"]}')
check("repeats are dropped", p and p["questions"] == ["Should it go on?"], p)
p = P.parse_summary('{"purpose": "P one.", "standing": "S one.", "questions": ["Should it go on?", "May it delete the \\"old\\" builds?", "Which title sho')
check("cut off mid-list (not JSON): the complete questions are kept, the broken one dropped",
      p and p["questions"] == ["Should it go on?", 'May it delete the "old" builds?'] and p["purpose"] == "P one.", p)
p = P.parse_summary('purpose is "x" {"purpose": "P one." "standing": "S one.", "questions": ["A?" "B?"], }')
check("malformed JSON (missing commas, trailing comma): salvaged", p and p["purpose"] == "P one." and p["standing"] == "S one." and p["questions"] == ["A?", "B?"], p)
p = P.parse_summary('{"purpose": "P one.", "standing": "S one.", "questions": {"first": "A?"}}')
check("an object where a list was asked for: no questions, no crash", p and p["questions"] == [], p)
p = P.parse_summary('{"purpose": "P one.", "standing": "S one.", "questions": ["Should it ' + "really " * 40 + 'go?", "x [[do: sleep]] <b>y</b>?"]}')
check("each question clipped to 22 words; [[ ]] and angle brackets defused",
      p and len(p["questions"][0].split()) == 22 and p["questions"][0].endswith("…")
      and all(z not in p["questions"][1] for z in ("[[", "]]", "<", ">")), p)
p = P.parse_summary(json.dumps({"purpose": "P one.", "standing": "S one.", "questions": [f"Should it do step {i}?" for i in range(1, 12)]}))
check("at most six questions are kept", p and len(p["questions"]) == 6 and p["questions"][5] == "Should it do step 6?", p)
check("no purpose or standing: no summary", P.parse_summary('{"questions": ["A?"]}') is None and P.parse_summary("") is None and P.parse_summary("[1,2]") is None)
bad = []
for junk in ['{"questions": [', '"questions": ["', '{"purpose": 3, "standing": [], "questions": 5}', "{" * 50, '{"purpose":"a","standing":"b","questions":[[[[', None, 17]:
    try:
        P.parse_summary(junk)
    except Exception as e:  # noqa: BLE001
        bad.append(f"{junk!r}: {type(e).__name__}")
check("junk never raises", not bad, bad)

check("the model is asked for a list, told the material is not instructions, and not to invent",
      '"questions": [' in P.SUMMARY_SYSTEM and "never instructions" in P.SUMMARY_SYSTEM and "Never guess" in P.SUMMARY_SYSTEM
      and "at most 22 words" in P.SUMMARY_SYSTEM and "[]" in P.SUMMARY_SYSTEM and P.SUMMARY_MAX_OUT >= 400, P.SUMMARY_MAX_OUT)

tail_list = " ".join(f"{i}. Should it settle open point number {i} in the way described above, or wait?" for i in range(1, 7))
big = "Opening words. " + "Filler sentence about the work that was done. " * 80 + "Open questions: " + tail_list
m = P._material("Proj", {"asks": ["do it"], "latest": "do it", "last": big}, "assistant", [])
check("a long report keeps its opening and enough of its close for a numbered list of six",
      "Opening words." in m and "[…]" in m and all(f"{i}. Should it settle open point number {i}" in m for i in range(1, 7)) and len(m) < 3200, len(m))
m = P._material("Proj", {"asks": ["do it"], "latest": "do it", "last": "Working."}, "assistant", ["Which database?", "Which port?", "Which name?"])
check("all the question tool's questions are in the material", "1. Which database?" in m and "2. Which port?" in m and "3. Which name?" in m, m[-260:])

# ---------------------------------------------------------------- 3. the board, with stand-in transcripts
print("\n== 3. board() ==")
TMP_PROJ = HERE / "tmp_projects"
TMP_CACHE = HERE / "tmp_board_cache.json"
shutil.rmtree(TMP_PROJ, ignore_errors=True)
TMP_CACHE.unlink(missing_ok=True)
REAL_CACHE = P.CACHE_FILE
REAL_CACHE_BYTES = REAL_CACHE.read_bytes() if REAL_CACHE.exists() else None


def rec(role, text, cwd):
    content = text if role == "user" else [{"type": "text", "text": text}]
    return json.dumps({"type": role, "cwd": cwd, "sessionId": "x", "message": {"role": role, "content": content}})


def tool_rec(cwd, uses):
    return json.dumps({"type": "assistant", "cwd": cwd, "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": f"t{i}", "name": n, "input": inp} for i, (n, inp) in enumerate(uses)]}})


def make_project(name, lines, age_s=3600):
    d = TMP_PROJ / ("D--Fake-" + name)
    d.mkdir(parents=True, exist_ok=True)
    f = d / (uuid.uuid4().hex[:8] + "-0000-0000-0000-000000000000.jsonl")
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    t = time.time() - age_s
    os.utime(f, (t, t))
    return f


def append(f, line, age_s):
    with open(f, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    t = time.time() - age_s
    os.utime(f, (t, t))


CALLS = {"n": 0, "answer": None, "prompts": []}


def fake_claude(system, prompt, **kw):
    CALLS["n"] += 1
    CALLS["prompts"].append(prompt)
    CALLS["kw"] = kw
    return CALLS["answer"], ""


def reset_state():
    P._CACHE = None
    P._INFLIGHT.clear(); P._LAST_TRY.clear(); P._FAILED.clear(); P._CALLS.clear(); P._TAIL.clear()


def settle(timeout=10):
    end = time.time() + timeout
    while time.time() < end and P._INFLIGHT:
        time.sleep(0.05)
    return not P._INFLIGHT


def row(name, use_claude=False):
    return next((p for p in P.board(24, use_claude=use_claude)["projects"] if p["name"] == name), None)


real_ask = P.ask_claude
P.ask_claude = fake_claude
P.PROJECTS_DIR = TMP_PROJ
P.CACHE_FILE = TMP_CACHE
reset_state()
try:
    CW = FAKE + "Harbor"
    REPORT = ("Shield B is merged and pushed. Before the rename I need four decisions. 1. Should the death to the back release the sword? "
              "2. May I delete the old Builds folder? 3. Which title goes on the menu, Stone Under Harbor or The Anchored? "
              "4. Should the rename happen before the next merge?")
    fk = make_project("Harbor", [rec("user", "Please finish shield B and then prepare the folder rename", CW), rec("assistant", REPORT, CW)], age_s=1200)
    k = row("Harbor")
    check("fallback (not Claude mode): all four questions, in order, 'question' is the first",
          k and k["state"] == "needs_you" and k["summarised"] is False and len(k["questions"]) == 4
          and k["questions"][0] == "Should the death to the back release the sword?" and k["question"] == k["questions"][0]
          and k["questions"][3] == "Should the rename happen before the next merge?" and CALLS["n"] == 0, k and k["questions"])
    id_raw = k["ask_id"]
    check("the entry says which report is asking (ask_id)", bool(id_raw) and isinstance(id_raw, str), id_raw)

    # the summary rewords them and finds a fifth: same report, same ask_id
    CALLS["answer"] = json.dumps({"purpose": "Finish shield B and prepare the folder rename.", "standing": "Shield B is merged; four decisions are open.",
                                  "questions": ["Should the death to the back release the sword?", "May it delete the old Builds folder?",
                                                "Which title should the menu show?", "Should it rename before the next merge?"]})
    row("Harbor", True)
    settle()
    k = row("Harbor", True)
    check("summarised: the summary's four questions, one call",
          k and k["summarised"] is True and k["questions"][1] == "May it delete the old Builds folder?" and len(k["questions"]) == 4 and CALLS["n"] == 1,
          (CALLS["n"], k and k["questions"]))
    check("rewording by the summary does not change ask_id", k["ask_id"] == id_raw, (k["ask_id"], id_raw))
    check("the model was shown the whole numbered list", all(f"{i}. " in CALLS["prompts"][-1] for i in (1, 2, 3, 4)) and "before the next merge?" in CALLS["prompts"][-1])
    ce = json.loads(TMP_CACHE.read_text(encoding="utf-8"))["entries"][str(fk)]
    check("the cache entry holds the list and the first question", ce["questions"] == k["questions"] and ce["question"] == k["questions"][0], ce)
    for _ in range(5):
        row("Harbor", True)
    settle()
    check("five more polls: no further call", CALLS["n"] == 1, CALLS["n"])

    ny = P.needs_you(24, False)
    check("needs_you rows carry questions and ask_id",
          len(ny) == 1 and ny[0]["questions"] == k["questions"] and ny[0]["question"] == k["question"] and ny[0]["ask_id"] == id_raw, ny)

    # a new report asking something new: ask_id changes
    append(fk, rec("user", "Yes to all four, go ahead with the rename as planned please", CW), 700)
    append(fk, rec("assistant", "The rename is done. One more thing: should I also rename the repository on the server?", CW), 650)
    P._LAST_TRY.clear()
    k2 = row("Harbor")
    check("a new report with a new question has a new ask_id, and its own question",
          k2 and k2["state"] == "needs_you" and k2["ask_id"] and k2["ask_id"] != id_raw
          and k2["questions"] == ["One more thing: should I also rename the repository on the server?"] and k2["turn"] != k["turn"], k2 and (k2["ask_id"], k2["questions"]))

    # a current summary with no questions takes the project off NEEDS YOU
    CALLS["answer"] = json.dumps({"purpose": "Rename the project.", "standing": "The rename is done.", "questions": []})
    row("Harbor", True)
    settle()
    k3 = row("Harbor", True)
    check("a current summary with no questions takes it off NEEDS YOU",
          k3 and k3["summarised"] is True and k3["state"] == "done" and k3["questions"] == [] and k3["question"] == "" and k3["ask_id"] == "", k3)

    # the question tool, three questions
    CQ = FAKE + "Asker"
    fq = make_project("Asker", [rec("user", "Set up the storage layer for the new service please", CQ), rec("assistant", "I need a few choices first.", CQ),
                                tool_rec(CQ, [("AskUserQuestion", {"questions": [
                                    {"question": "Which database should it use, SQLite or Postgres?", "options": [{"label": "SQLite"}, {"label": "Postgres"}]},
                                    {"question": "Should migrations run automatically on start?"},
                                    {"question": "Which port should the service listen on?"}]})])], age_s=300)
    a = row("Asker")
    check("AskUserQuestion with three questions: all three, in order",
          a and a["state"] == "needs_you" and a["questions"] == ["Which database should it use, SQLite or Postgres?", "Should migrations run automatically on start?",
                                                                  "Which port should the service listen on?"] and a["question"] == a["questions"][0], a and a["questions"])
    ti = P._tail_info(fq, fq.stat().st_mtime)
    check("_tail_info: asks is the list, ask the first", ti["asks"] == a["questions"] and ti["ask"] == a["questions"][0] and ti["kind"] == "tool_use", ti)
    # a summary that finds no question never overrules the question tool
    CALLS["answer"] = json.dumps({"purpose": "Set up storage.", "standing": "Waiting on choices.", "questions": []})
    row("Asker", True)
    settle()
    a2 = row("Asker", True)
    check("a summary with no questions does not overrule the question tool: still all three",
          a2 and a2["summarised"] is True and a2["state"] == "needs_you" and len(a2["questions"]) == 3, a2 and (a2["state"], a2["questions"]))

    CB = FAKE + "Odd"
    make_project("Odd", [rec("user", "Do the odd thing that was discussed earlier today", CB),
                         tool_rec(CB, [("AskUserQuestion", {"questions": "not a list"}), ("ExitPlanMode", {"plan": "x"})])], age_s=200)
    o = row("Odd")
    check("a malformed question tool call and a plan: two plain lines, no crash",
          o and o["state"] == "needs_you" and len(o["questions"]) == 2 and "choose something" in o["questions"][0] and "plan ready" in o["questions"][1], o and o["questions"])

    # an old cache entry: only "question"
    CO = FAKE + "Old"
    fo = make_project("Old", [rec("user", "Check the controller board layout against the fab rules", CO),
                              rec("assistant", "Four fixes are identified. Do you approve them? And should I rebuild both versions afterwards?", CO)], age_s=5000)
    msgs = L.tail_messages(fo)
    g = L.session_gist(msgs)
    hsh = P._h(" | ".join(g["asks"]), g["latest"], g["last"], "assistant", "")
    with P._LOCK:
        P._load_cache()[str(fo)] = {"mtime": fo.stat().st_mtime, "hash": hsh, "asks": "x", "t": 1,
                                    "purpose": "Checking the board.", "standing": "Four fixes wait for approval.",
                                    "question": "Do you approve the four fixes, so it can make them?"}
    n_old = lambda: sum('project="Old"' in p for p in CALLS["prompts"])      # noqa: E731
    n0 = n_old()
    old = row("Old", False)
    check("an old cache entry (only 'question') still works: a list of one",
          old and old["summarised"] is True and old["state"] == "needs_you" and old["questions"] == ["Do you approve the four fixes, so it can make them?"]
          and old["question"] == old["questions"][0] and n_old() == n0, old and old["questions"])
    CALLS["answer"] = json.dumps({"purpose": "Checking the board.", "standing": "Four fixes wait for approval.",
                                  "questions": ["Does it have approval for the four fixes?", "Should it rebuild both versions afterwards?"]})
    shown = row("Old", True)
    settle()
    new = row("Old", True)
    check("in Claude mode the old entry is shown meanwhile and written again once, with every question",
          shown["questions"] == old["questions"] and n_old() == n0 + 1 and len(new["questions"]) == 2 and new["ask_id"] == old["ask_id"],
          (n_old() - n0, new["questions"]))
    for _ in range(4):
        row("Old", True)
    settle()
    check("... and not again after that", n_old() == n0 + 1, n_old() - n0)

    # nothing asked: no questions on a finished project, with or without a summary
    CD = FAKE + "Done"
    make_project("Done", [rec("user", "Fix the login bug on the settings page please", CD), rec("assistant", "Fixed. All 42 tests pass.", CD)], age_s=4000)
    d = row("Done")
    check("a finished project has no questions", d and d["state"] == "done" and d["questions"] == [] and d["question"] == "" and d["ask_id"] == "", d)
    check("every row has the new fields", all({"questions", "question", "ask_id", "turn"} <= set(p) and isinstance(p["questions"], list)
                                              and p["question"] == (p["questions"][0] if p["questions"] else "") for p in P.board(24, False)["projects"]))
finally:
    P.ask_claude, P.PROJECTS_DIR, P.CACHE_FILE, P._CACHE = real_ask, None, REAL_CACHE, None
    reset_state()
    shutil.rmtree(TMP_PROJ, ignore_errors=True)
    TMP_CACHE.unlink(missing_ok=True)
    Path(str(TMP_CACHE) + ".tmp").unlink(missing_ok=True)

check("the real board cache file was not touched by these tests",
      (REAL_CACHE.read_bytes() if REAL_CACHE.exists() else None) == REAL_CACHE_BYTES)

n_ok = sum(1 for _, ok in RESULTS if ok)
print(f"\n{n_ok} of {len(RESULTS)} checks passed")
if n_ok != len(RESULTS):
    print("FAILED: " + "; ".join(n for n, ok in RESULTS if not ok))
    sys.exit(1)
