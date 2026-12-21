"""The record (1.3, item 4): the action ledger (luke_timeline.record/actions), what left this PC (luke_egress), Undo
(luke_record), the away guard's line, the connections' "never leaves this PC" policy, and the egress lines of a
look-up, the MCP server and luke_projects.ask_claude. Offline: every log and state file is a temporary one, and the
modules Undo reaches are stand-ins (except luke_connect and luke_learn, run on temporary files).
    python t_record.py
"""
import io
import json
import os
import shutil
import sys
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


HERE = Path(__file__).resolve().parent
TMP = HERE / "scratch" / f"run-{os.getpid()}"
TMP.mkdir(parents=True, exist_ok=True)
os.environ["LUKE_CONNECT_STORE"] = str(TMP / "connections.json")

import luke_egress as E  # noqa: E402
import luke_timeline as T  # noqa: E402

T.LOG = TMP / "timeline.jsonl"
E.LOG = TMP / "egress.jsonl"
check(T.file_on() and E.file_on(), "a log pointed elsewhere is written")

import luke_record as R  # noqa: E402

SECRET = "The vault code is purple-otter-4471"

# ---------------------------------------------------------------- 1. the ledger
e1 = T.record("away", "Away mode on", who="phone", said="turn away on", undo={"kind": "away", "ref": "off"})
check(e1 and e1["id"].startswith("a") and len(e1["id"]) == 11, "an entry has an a+10 hex id")
check(e1["who"] == "phone" and e1["said"] == "turn away on" and e1["result"] == "ok" and e1["undone"] is False, "entry shape")
check(T.record("nonsense", "x") is None, "an unknown action is refused")
e2 = T.record("rule", "Always allowed now: npm test", who="weird", folder=str(TMP / "Heron Yard"), name="Heron Yard",
              undo={"kind": "rule", "ref": str(TMP / "Heron Yard") + "|Bash(npm test *)"})
check(e2["who"] == "pc", "an unknown who becomes pc")
with T.acting("phone", "tell heron yard to rebase"):
    s1 = T.add(str(TMP / "Heron Yard"), "sent", "I passed in: “rebase”", "Heron Yard", dedupe=False)
check(s1["who"] == "phone" and s1["said"] == "tell heron yard to rebase", "a sent line takes who/said from acting()")
T.add(str(TMP / "Heron Yard"), "perm", "You answered “Yes” to npm test", "Heron Yard", dedupe=False, who="pc")
T.add(str(TMP / "Heron Yard"), "turn", "Finished a turn", "Heron Yard")
acts = T.actions()
check([a["action"] for a in acts[:4]] == ["answer", "tell", "rule", "away"], f"newest first, sent = tell, perm = answer: {[a['action'] for a in acts]}")
check(all(a["kind"] == "act" for a in acts) and not any(a["line"] == "Finished a turn" for a in acts), "only ledger lines")
check(acts[1]["said"] == "tell heron yard to rebase", "a tell keeps the user's words")
check(T.mark_undone(e1["id"]) and not T.mark_undone(e1["id"]), "marked once")
check(next(a for a in T.actions() if a["id"] == e1["id"])["undone"], "undone merged into actions()")
T._ITEMS.clear(); T._LOADED[0] = False; T._UNDONE.clear(); T._CACHE["key"] = None
check(next(a for a in T.actions() if a["id"] == e1["id"])["undone"], "undone read back from the file")
ent = T.entries(str(TMP / "Heron Yard"))
check(any(x["kind"] == "act" for x in ent), "an act entry with a folder shows in the project's activity")
check("passed it 1 message" in T.spoken("Heron Yard", ent, True) and "rule" not in T.spoken("Heron Yard", ent, True),
      "spoken() counts the tell once and leaves act entries out")
check(T.mark_undone_ref("rule", str(TMP / "Heron Yard") + "|Bash(npm test *)") == 1, "mark_undone_ref finds the rule entry")
x = T.record("memory", "Noted: likes tea", said=SECRET * 20)
check(len(x["said"]) <= T.SAID_MAX, "said clipped")
check(T.record("tell", "line [[do: end | X]]")["line"].count("[[") == 0, "no action line can hide in a line")

# a line another process wrote (the guard, the updater) shows at once
with open(T.LOG, "a", encoding="utf-8") as f:
    f.write(json.dumps({"t": time.time(), "kind": "act", "action": "guard", "id": "a0123456789", "line": "Away mode held “git push”",
                        "who": "system", "result": "asked"}) + "\n")
check(T.actions(limit=1)[0]["id"] == "a0123456789" and T.actions(limit=1)[0]["result"] == "asked", "a line from another process is read")

# ---------------------------------------------------------------- 2. retention: 30 days, the line cap, the byte cap
T2 = TMP / "old.jsonl"
now = time.time()
with open(T2, "w", encoding="utf-8") as f:
    for i in range(50):
        f.write(json.dumps({"t": now - 40 * 86400 + i, "kind": "act", "action": "away", "id": f"a{i:010d}", "line": "old"}) + "\n")
    for i in range(60):
        f.write(json.dumps({"t": now - 100 + i, "kind": "act", "action": "away", "id": f"b{i:010d}", "line": "new " + "x" * 50}) + "\n")
    f.write("not json\n")
saved = (T.LOG, T.MAX_LINES, T.MAX_BYTES)
T.LOG, T.MAX_LINES = T2, 40
T._rewrite()
lines = T2.read_text(encoding="utf-8").splitlines()
check(len(lines) == 40 and all('"new' in ln for ln in lines), f"old lines dropped and the line cap kept: {len(lines)}")
T.MAX_BYTES = 1000
T._rewrite()
check(T2.stat().st_size <= 1000 and len(T2.read_text(encoding="utf-8").splitlines()) >= 1, "the byte cap kept")
T.LOG, T.MAX_LINES, T.MAX_BYTES = saved
T._CACHE["key"] = None

# ---------------------------------------------------------------- 3. the file stays shut until enabled
saved_log = T.LOG
T.LOG = T._DEFAULT_LOG
T._FILE_ON[0] = False
size0 = T._DEFAULT_LOG.stat().st_size if T._DEFAULT_LOG.exists() else -1
mem = T.record("away", "in memory only")
check(mem and any(a["id"] == mem["id"] for a in T.actions()), "without a file the ledger is kept in memory")
check((T._DEFAULT_LOG.stat().st_size if T._DEFAULT_LOG.exists() else -1) == size0, "the user's log is never written by a suite")
T.LOG = saved_log
T._CACHE["key"] = None

# ---------------------------------------------------------------- 4. Undo for every kind (stand-ins)
CALLS = []


def standin(name, **fns):
    m = types.ModuleType(name)
    for k, v in fns.items():
        setattr(m, k, v)
    return m


real = {k: sys.modules.get(k) for k in ("luke_rules", "luke_learn", "luke_triggers", "luke_tasks", "luke_remote", "luke_connect")}
sys.modules.update({
    "luke_rules": standin("luke_rules", remove=lambda f, r, n="", record=True: (CALLS.append(("rule", f, r, record)), (True, "ok"))[1]),
    "luke_learn": standin("luke_learn", forget=lambda note_id=None, record=True, **k: (CALLS.append(("memory", note_id, record)), ("likes tea", []))[1]),
    "luke_triggers": standin("luke_triggers", drop=lambda wid: (CALLS.append(("trigger", wid)), wid != "gone")[1]),
    "luke_tasks": standin("luke_tasks", undo=lambda cid, origin="pc", record=True: (CALLS.append(("task", cid, record)), (True, "Undone: x", None))[1]),
    "luke_remote": standin("luke_remote", set_away=lambda on=None, who="", record=True: CALLS.append(("away", on, record))),
    "luke_connect": standin("luke_connect", FLAG_TYPES={"on": bool, "in_today": bool, "in_brief": bool, "policy": ("allowed", "never")},
                            set_flags_ex=lambda cid, flags, record=True: (CALLS.append(("connection", cid, flags, record)), {"ok": True})[1])})
try:
    cases = [("rule", str(TMP / "Wren Mill") + "|Bash(make test *)", ("rule", str(TMP / "Wren Mill"), "Bash(make test *)", False)),
             ("memory", "n1", ("memory", "n1", False)), ("trigger", "w42", ("trigger", "w42")),
             ("task", "c1234abcd", ("task", "c1234abcd", False)), ("away", "on", ("away", True, False)),
             ("connection", json.dumps({"id": "k1", "policy": "allowed", "in_today": True}),
              ("connection", "k1", {"policy": "allowed", "in_today": True}, False))]
    for kind, ref, want in cases:
        CALLS.clear()
        e = T.record("rule" if kind == "rule" else "memory" if kind == "memory" else "when" if kind == "trigger" else
                     "task" if kind == "task" else "away" if kind == "away" else "connection", f"something {kind}",
                     folder=str(TMP / "Wren Mill") if kind == "rule" else "", undo={"kind": kind, "ref": ref})
        okk, line = R.undo(e["id"])
        check(okk and CALLS == [want], f"undo {kind}: {okk} {line} {CALLS}")
        check(line.startswith("Undid: "), f"undo {kind} says what it undid")
        check(next(a for a in T.actions() if a["id"] == e["id"])["undone"], f"undo {kind}: entry marked")
        check(any(a["line"] == line and a.get("ref") == e["id"] for a in T.actions()), f"undo {kind}: a new entry")
        check(R.undo(e["id"]) == (False, "That has already been undone."), f"undo {kind}: not twice")
    CALLS.clear()
    g = T.record("when", "When X finishes…", undo={"kind": "trigger", "ref": "gone"})
    check(R.undo(g["id"])[0] is False and not next(a for a in T.actions() if a["id"] == g["id"])["undone"], "a fired trigger can't be undone")
    n = T.record("tell", "no undo here")
    check(R.undo(n["id"]) == (False, "That can't be undone from here."), "an entry without undo is refused")
    check(R.undo("a9999999999")[0] is False, "an unknown id is refused")
    with open(T.LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"t": time.time() - 31 * 86400, "kind": "act", "action": "away", "id": "aold0000001", "line": "old",
                            "undo": {"kind": "away", "ref": "on"}}) + "\n")
    check(R.undo("aold0000001") == (False, "That's too long ago to undo."), "older than 30 days is refused")
    v = R.view({"tab": ["actions"], "days": ["1"]})
    check(v["tab"] == "actions" and v["items"] and all("t_hm" in i and "t_label" in i for i in v["items"]), "view: times from the server")
    one = next(i for i in v["items"] if i["id"] == n["id"])
    check(one["can_undo"] is False, "view: can_undo false without undo")
    w = T.record("away", "Away mode off", undo={"kind": "away", "ref": "on"})
    check(next(i for i in R.view({"tab": ["actions"]})["items"] if i["id"] == w["id"])["can_undo"], "view: can_undo with undo")
    ph = R.view({"tab": ["actions"]}, phone=True)
    check(all(i["undo"] is None and i["can_undo"] is False for i in ph["items"]), "the phone gets no Undo")
    check(R.page_post("/brain/record/undo", {"id": w["id"]})["ok"], "page_post undo")
    check(R.view({"days": ["99"], "limit": ["9999"]})["days"] == 30, "days clamped to 30")
finally:
    for k, m in real.items():
        if m is None:
            sys.modules.pop(k, None)
        else:
            sys.modules[k] = m

# ---------------------------------------------------------------- 5. what left this PC
check(E.record("reply", "local", chars=10) is None, "a local model's request is not written")
check(E.record("nonsense", "claude_code") is None, "an unknown purpose is refused")
x = E.record("reply", "claude_code", model="sonnet", chars=1234, sources=["Work mail", "memory"], items=["m:k1:0.12"],
             profile=True, withheld=["Home mail"])
check(x and x["purpose"] == "reply" and x["chars"] == 1234 and x["profile"] and x["items"] == ["m:k1:0.12"], "an egress entry")
E.record("brief", "anthropic_api", chars=10)
E.record("learn", "openai_api", chars=10, items=[f"m:k1:0.{i}" for i in range(100)])
check(len(E.list(limit=1)[0]["items"]) == E.MAX_ITEMS, "at most 40 items")
s = E.today_summary()
check(s["sent"] == 3 and s["left_pc"] and len(s["since_hm"]) == 5 and s["by_purpose"]["brief"] == 1, f"today_summary {s}")
check(R.today()["sent"] == 3, "the record's day counts")
check(R.report_counts()["sent"]["today"].get("reply") == 1, "doctor's counts")
check(E.allowed({"policy": "never"}, "claude_code") is False and E.allowed({"policy": "never"}, "local") is True
      and E.allowed({"policy": "allowed"}, "openai_api") is True, "allowed(): never leaves only for a model that leaves")

# ---------------------------------------------------------------- 6. connections: policy, items, never content
import luke_connect as C  # noqa: E402
import luke_platform  # noqa: E402
import luke_prefs  # noqa: E402

luke_platform.write_private(C.STORE, json.dumps({"conns": [
    {"id": "k1", "kind": "mail", "name": "Work mail", "on": True, "cfg": {"host": "imap.example.com", "folders": ["INBOX"]}, "secret": False},
    {"id": "k2", "kind": "mail", "name": "Home mail", "on": True, "cfg": {"host": "imap.example.com", "folders": ["INBOX"]}, "secret": False,
     "policy": "never"}]}))
MAIL = types.SimpleNamespace(
    search=lambda cfg, secret, text="", sender="", since_days=7, unread=False, limit=8:
        [{"id": "0.12", "date": "Mon 21 Dec 09:00", "from": "Robin", "subject": "Plans", "snippet": SECRET, "unread": True}],
    read=lambda cfg, secret, uid, room=3000: {"from": "Robin", "to": "me", "date": "Mon", "subject": "Plans", "text": SECRET})
C._module = lambda kind: MAIL
E.LOG = TMP / "egress2.jsonl"
msgs = [{"role": "system", "content": "You are Luke."}, {"role": "user", "content": "[The user says:]\nany new emails?"}]
out, info = C.augment([dict(m) for m in msgs], "openai_api", chat_once=None)
check(info["how"] == "fetch" and info["sources"] == ["Work mail"], f"fetch read the allowed connection only: {info}")
check(info["withheld"] == ["Home mail"], "the never-leaves connection is withheld")
check("Home mail is set to never leave this PC, so it was not read for this reply." in out[-1]["content"], "the withheld line is in the prompt")
check(info["items"] == ["m:k1:0.12"], f"item ids recorded: {info['items']}")
E.record("reply", "openai_api", chars=E.chars_of(out), sources=info["sources"], items=info["items"], withheld=info["withheld"])
text = E.LOG.read_text(encoding="utf-8")
check(SECRET not in text and "Plans" not in text and "Robin" not in text, "no content in egress.jsonl")
check(SECRET in out[-1]["content"], "(the model was handed the mail)")
out, info = C.augment([dict(m) for m in msgs], "local", chat_once=None)
check(sorted(info["sources"]) == ["Home mail", "Work mail"] and not info["withheld"], "with a model on this PC both are read")
seen = {}
real_ct = C.claude_tools
C.claude_tools = lambda ids: (seen.setdefault("ids", sorted(ids)), {"config": "x", "allowed": []})[1]
out, info = C.augment([dict(m) for m in msgs], "claude_code")
C.claude_tools = real_ct
check(seen.get("ids") == ["k1"] and info["withheld"] == ["Home mail"], f"Claude's tools get the allowed ids only: {seen}")
check(out[-1]["content"].startswith("(Home mail is set to never leave"), "the withheld line comes first for Claude too")
specs = C.tool_specs(["k1"])
check([s[0] for s in specs] == ["search_mail", "read_mail"], "tool_specs of the filtered ids")

# tool_rounds: each planning call is written, with the items read so far
E.LOG = TMP / "egress3.jsonl"
calls = [{"tool_calls": [{"id": "c1", "function": {"name": "search_mail", "arguments": "{\"text\": \"plans\"}"}}]}, {"content": "done"}]
block, used = C.tool_rounds(msgs, 1, ["k1"], lambda convo, tools: calls.pop(0), "openai_api", st := {})
rows = E.list()
check(len(rows) == 2 and all(r["purpose"] == "tools" for r in rows), f"two planning calls written: {len(rows)}")
check(rows[0]["items"] == ["m:k1:0.12"] and st["ids"] == ["m:k1:0.12"], f"look-up items: {rows[0]['items']}")
check(SECRET not in E.LOG.read_text(encoding="utf-8"), "no content from a look-up")

# the MCP server Claude Code runs: each tool result is written to the path it was given
E2 = TMP / "egress-mcp.jsonl"
saved_in, saved_out = sys.stdin, sys.stdout
sys.stdin = io.StringIO("\n".join(json.dumps(m) for m in [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "search_mail", "arguments": {"text": "plans"}}}]) + "\n")
sys.stdout = io.StringIO()
try:
    C.serve_mcp({"k1"}, str(E2))
    got = sys.stdout.getvalue()
finally:
    sys.stdin, sys.stdout = saved_in, saved_out
mrow = [json.loads(ln) for ln in E2.read_text(encoding="utf-8").splitlines()] if E2.exists() else []
check(len(mrow) == 1 and mrow[0]["purpose"] == "tools" and mrow[0]["provider"] == "claude_code" and mrow[0]["items"] == ["m:k1:0.12"],
      f"the MCP server wrote one egress line: {mrow}")
check(mrow and mrow[0]["sources"] == ["Work mail"] and SECRET not in E2.read_text(encoding="utf-8") and SECRET in got,
      "names and ids only; the content went to Claude Code alone")
cfgd = C.claude_tools(["k1"])
args = json.loads(Path(cfgd["config"]).read_text(encoding="utf-8"))["mcpServers"]["luke"]["args"]
check(args[-1] == str(E.LOG), "the MCP server is handed the egress path")
Path(cfgd["config"]).unlink()

# a connection switched in Settings: the record, and Undo puts it back
T.LOG = TMP / "timeline2.jsonl"
T._CACHE["key"] = None
r = C.set_flags("k1", policy="never")
ent = T.actions(limit=1)[0]
check(r["ok"] and ent["action"] == "connection" and ent["who"] == "settings" and "never leaves this PC" in ent["line"], f"set_flags recorded: {ent}")
okk, line = R.undo(ent["id"])
check(okk and C.public(C.get("k1"))["policy"] == "allowed", f"Undo put the policy back: {line}")
check(T.actions(limit=1)[0]["line"].startswith("Undid: ") and sum(a["action"] == "connection" for a in T.actions()) == 2,
      "the undo wrote one line, not a second switch line")
check(C.set_flags("k1", policy="allowed")["ok"] and sum(a["action"] == "connection" for a in T.actions()) == 2, "no change, no line")

# ---------------------------------------------------------------- 7. a memory: the record and its Undo (luke_learn on a temp file)
import luke_learn as L  # noqa: E402

L.MEM_FILE = TMP / "memory.json"
e, what, _ = L.add("Robin takes the 08:12 train", source="learned", kind="routine", frm="I take the 08:12")
ent = T.actions(limit=1)[0]
check(ent["action"] == "memory" and ent["who"] == "system" and ent["undo"] == {"kind": "memory", "ref": e["id"]}, f"learned memory recorded: {ent}")
okk, line = R.undo(ent["id"])
check(okk and not L.load(), "Undo forgot the memory")
with T.acting("pc", "remember I like oat milk"):
    e2_, _w, _ = L.add("I like oat milk")
ent = T.actions(limit=1)[0]
check(ent["who"] == "pc" and ent["said"] == "remember I like oat milk", "a memory asked for keeps the words")
L.forget(note_id=e2_["id"])
check(next(a for a in T.actions() if a["id"] == ent["id"])["undone"], "forgetting it another way marks the entry undone")
check(T.actions(limit=1)[0]["line"].startswith("Forgot: "), "and is written")

# ---------------------------------------------------------------- 8. luke_projects.ask_claude names its purpose
CL = types.ModuleType("luke_claude")
CL._LOCK, CL._STANDBY, CL._GEN = __import__("threading").Lock(), {}, [0]
CL.reply = lambda msgs, model="", max_out=0, holder=None, effort="", **k: iter([("text", "ok"), ("done", {})])
CL.stop = lambda h: None
CL._kill = lambda p: None
saved_cl = sys.modules.get("luke_claude")
sys.modules["luke_claude"] = CL
try:
    import luke_projects as LP
    E.LOG = TMP / "egress4.jsonl"
    LP.ask_claude("sys", "prompt " + SECRET, purpose="board_summary")
    LP.ask_claude("sys", "prompt")
    rows = E.list()
    check([r["purpose"] for r in rows] == ["summary", "board_summary"], f"ask_claude purposes: {[r['purpose'] for r in rows]}")
    check(rows[1]["chars"] == len("sys") + len("prompt " + SECRET) and SECRET not in E.LOG.read_text(encoding="utf-8"), "counts only")
finally:
    if saved_cl is None:
        sys.modules.pop("luke_claude", None)
    else:
        sys.modules["luke_claude"] = saved_cl

# ---------------------------------------------------------------- 9. the away guard's line
import luke_guard as G  # noqa: E402

G.AWAY = str(TMP / "away.json")
G.LOGS = str(TMP / "guardlogs")


def guard(ev, on=True):
    Path(G.AWAY).write_text(json.dumps({"on": on}), encoding="utf-8")
    si, so = sys.stdin, sys.stdout
    sys.stdin, sys.stdout = io.StringIO(json.dumps(ev)), io.StringIO()
    try:
        G.main()
        return sys.stdout.getvalue()
    finally:
        sys.stdin, sys.stdout = si, so


gl = Path(G.LOGS) / "timeline.jsonl"
o = guard({"tool_name": "Bash", "cwd": str(TMP / "Kestrel Forge"), "tool_input": {"command": "git push --force origin robin-secret-branch"}})
check('"ask"' in o, "the guard still asks")
rows = [json.loads(ln) for ln in gl.read_text(encoding="utf-8").splitlines()] if gl.exists() else []
check(len(rows) == 1 and rows[0]["action"] == "guard" and rows[0]["result"] == "asked" and rows[0]["who"] == "system", f"guard line: {rows}")
check(rows and rows[0]["line"] == "Away mode held “git push” in Kestrel Forge for your yes", f"program + subcommand only: {rows and rows[0]['line']}")
check("robin-secret-branch" not in gl.read_text(encoding="utf-8"), "never the command line")
o = guard({"tool_name": "Bash", "cwd": str(TMP), "tool_input": {"command": "C:\\tools\\rm -rf build"}})
check(json.loads(gl.read_text(encoding="utf-8").splitlines()[-1])["line"].startswith("Away mode held “rm”"), "a path to the program is cut")
guard({"tool_name": "Bash", "cwd": str(TMP), "tool_input": {"command": "git status"}})
guard({"tool_name": "Bash", "cwd": str(TMP), "tool_input": {"command": "git push --force"}}, on=False)
check(len(gl.read_text(encoding="utf-8").splitlines()) == 2, "nothing written when nothing is held")
G.LOGS = str(TMP / "no" / "\0bad")
check('"ask"' in guard({"tool_name": "Bash", "cwd": "", "tool_input": {"command": "git push --force"}}), "a log that can't be written never fails the hook")

# ---------------------------------------------------------------- 10. luke_brain writes end/interrupt/alias, in acting() words
import luke_brain as B  # noqa: E402

T.LOG = TMP / "timeline3.jsonl"
T._CACHE["key"] = None
with B._acting("phone", "the yard means heron yard"):
    B._ledger("alias", ["the yard", "Heron Yard"], True, "")
a = T.actions(limit=1)[0]
check(a["action"] == "alias" and a["who"] == "phone" and a["said"] == "the yard means heron yard" and "Heron Yard" in a["line"], f"alias: {a}")
check(luke_prefs.get("provider") in ("claude_code", None, ""), "(prefs untouched)")

shutil.rmtree(TMP, ignore_errors=True)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
