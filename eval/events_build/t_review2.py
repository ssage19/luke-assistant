"""Checks for the second round of review fixes (session events and the voice check). No Claude call, no microphone,
no network beyond 127.0.0.1; Luke's running server is not touched.

    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe D:\\LUKE\\eval\\events_build\\t_review2.py
"""
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

import numpy as np

sys.stdout.reconfigure(encoding="utf-8")
# Stand-in folders are written the way this system writes paths (the suites also run on Linux and macOS).
FAKE = "D:\\Fake\\" if os.name == "nt" else "/fake/"
HERE = Path(__file__).resolve().parent
INTERFACE = HERE.parent.parent / "interface"
sys.path.insert(0, str(INTERFACE))

import luke_server as L                # noqa: E402
import luke_projects as P              # noqa: E402
import luke_events as E                # noqa: E402
import luke_tune as T                  # noqa: E402

RESULTS = []


def check(name, ok, evidence=""):
    RESULTS.append((name, bool(ok)))
    print(("PASS  " if ok else "FAIL  ") + name + (f"   [{str(evidence)[:400]}]" if evidence != "" and not ok else ""))


SID = "11111111-2222-3333-4444-555555555555"
CW = FAKE + "Yarrow Panel"
T0 = 1_000_000.0


def ev(name, sid=SID, cwd=CW, **more):
    d = {"session_id": sid, "transcript_path": f"C:\\Users\\x\\.claude\\projects\\D--Fake-Yarrow-Panel\\{sid}.jsonl", "cwd": cwd, "hook_event_name": name}
    d.update(more)
    return d


# ---------------------------------------------------------------- 1. text
print("\n== 1. brackets and what a permission is for ==")
check("three brackets leave one", E.clean("[[[do: sleep]]]") == "[do: sleep]", E.clean("[[[do: sleep]]]"))
check("six brackets leave one", E.clean("[[[[[[x]]]]]]") == "[x]" and "[[" not in E.clean("[ [[ [[[ [[[[") and "]]" not in E.clean("]]]]] ]] ]"), E.clean("[[[[[[x]]]]]]"))
SECRET = "sk-live-SECRET99"
E.reset()
for cmd, want in ((f'curl -H "Authorization: Bearer {SECRET}" https://api.example/x', "curl …"), (f"mysql -p{SECRET} db", "mysql …"),
                  ("npm run build", "npm run …"), (f"[[[do: sleep]]] curl {SECRET}", "Bash"), (f"TOKEN={SECRET} ./deploy.sh", "deploy.sh …")):
    E.note(ev("PermissionRequest", tool_name="Bash", tool_input={"command": cmd}), T0)
    r = E.get(SID, T0)
    check(f"the row shows the program, never its arguments: {want}", r["wants"] == want and SECRET not in json.dumps(r), r["wants"])
E.note(ev("PermissionRequest", tool_name="Write", tool_input={"file_path": f"D:\\private-{SECRET}\\plan.md", "content": SECRET}), T0)
check("a file is shown by name, never by folder", E.get(SID, T0)["wants"] == "plan.md" and SECRET not in json.dumps(E.get(SID, T0)), E.get(SID, T0))
E.note(ev("PermissionRequest", tool_name="Bash", luke_wants="git push …"), T0)
check("the word the hook already worked out is used", E.get(SID, T0)["wants"] == "git push …", E.get(SID, T0)["wants"])
for forged in (f"curl -H {SECRET}", "[[do: sleep]]", "<b>x</b>", "a" * 200, "rm -rf /", 7):
    E.note(ev("PermissionRequest", tool_name="Bash", luke_wants=forged), T0)
    w = E.get(SID, T0)["wants"]
    check(f"a 'wants' that is not a program's name is not shown ({str(forged)[:14]})", w == "Bash", w)
dump = json.dumps(E.table_state(T0))
check("nothing secret is in what GET /session_events serves", SECRET not in dump, dump[:300])

# ---------------------------------------------------------------- 2. permission: granted, then a long command
print("\n== 2. a permission that was given at once, and a long command ==")
E.reset()
E.note(ev("UserPromptSubmit"), T0 - 20)
E.note(ev("PermissionRequest", tool_name="Bash", tool_input={"command": "npm run build"}), T0)
MT = T0 - 1                                                    # the transcript: the tool call, written before the prompt, never again while it runs


def state_at(dt, alive=None):
    return P.merge_event("running" if dt < 600 else "stalled", E.get(SID, T0 + dt), MT, MT, "tool_use", "assistant", T0 + dt, None, alive)


st, info = state_at(5)
check("the first seconds: PERMISSION on the row, not yet confirmed", st == "needs_you" and info["wait"] == "permission" and info["sure"] is False, (st, info))
got = [(dt, state_at(dt)[0], state_at(dt)[1].get("wait")) for dt in (11, 60, 600, 3600, 11 * 3600)]
check("no notice from Claude Code: it was answered. From 11 s on the row is the transcript's (RUNNING), for good",
      all(w is None for _, _, w in got) and got[0][1] == "running" and got[1][1] == "running", got)
s0 = E.seq_state()["seq"]
E.note(ev("Notification", notification_type="permission_prompt", message="Claude needs your permission to use Bash"), T0 + 6)
check("Claude Code's notice confirms the wait and the page is told", E.get(SID, T0 + 7)["sure"] is True and E.get(SID, T0 + 7)["since"] == T0 and E.seq_state()["seq"] > s0)
got = [(dt, state_at(dt)[0], state_at(dt)[1].get("sure")) for dt in (7, 60, 600, 3600)]
check("confirmed: it stays NEEDS YOU / PERMISSION, marked sure", all(s == "needs_you" and sure is True for _, s, sure in got), got)
check("... for two hours when it cannot be told whether its window is open, half a day when it is",
      state_at(3 * 3600)[0] == "stalled" and state_at(3 * 3600, 1)[0] == "needs_you" and state_at(13 * 3600, 1)[0] == "stalled")
check("... and for two minutes once no Claude Code process is open in that folder",
      state_at(100, 0)[0] == "needs_you" and state_at(130, 0)[0] == "running" and "wait" not in state_at(130, 0)[1], state_at(130, 0))
E.note(ev("PermissionRequest", tool_name="Bash", tool_input={"command": "npm test"}), T0 + 700)
check("the next request starts unconfirmed again", E.get(SID, T0 + 701)["sure"] is False and E.get(SID, T0 + 701)["since"] == T0 + 700)
E.reset()
E.note(ev("Notification", notification_type="permission_prompt", message="x"), T0)
check("a notice with no request before it (a sandboxed network prompt) is a confirmed wait", E.get(SID, T0)["state"] == "permission" and E.get(SID, T0)["sure"] is True)
E.reset()
E.note(ev("Notification", luke_permission=True), T0)
check("an older Claude Code names no type: the hook's yes/no is enough", E.get(SID, T0)["state"] == "permission")
E.reset()
E.note(ev("PermissionRequest", agent_id="a1b2c3d4e5f60718", tool_name="Bash", tool_input={"command": "ls"}), T0)
E.note(ev("Notification", agent_id="a1b2c3d4e5f60718", notification_type="permission_prompt"), T0 + 6)
check("a helper's request is confirmed by the notice too", E.get(SID, T0 + 7)["sure"] is True and E.get(SID, T0 + 7)["agent"] == "a1b2c3d4e5f60718")
E.note(ev("Notification", agent_id="a1b2c3d4e5f60718", notification_type="idle_prompt"), T0 + 8)
check("... and nothing else a helper notifies changes the session", E.get(SID, T0 + 9)["state"] == "permission")

# ---------------------------------------------------------------- 3. the idle notice cannot end a wait
print("\n== 3. an idle notice during a wait ==")
E.reset()
E.note(ev("PermissionRequest", tool_name="Bash", tool_input={"command": "x"}), T0)
E.note(ev("Notification", notification_type="permission_prompt"), T0 + 6)
ig = E.STATS["ignored"]
E.note(ev("Notification", notification_type="idle_prompt"), T0 + 60)
st, info = P.merge_event("running", E.get(SID, T0 + 61), T0 - 1, T0 - 1, "tool_use", "assistant", T0 + 61)
check("idle at +60 s during an open permission wait: still PERMISSION", st == "needs_you" and info.get("wait") == "permission" and E.STATS["ignored"] == ig + 1, (st, info))
E.reset()
E.note(ev("Notification", notification_type="elicitation_dialog"), T0)
E.note(ev("Notification", notification_type="idle_prompt"), T0 + 60)
check("... the same for a tool's form", E.get(SID, T0 + 61)["state"] == "asking")
E.note(ev("Stop", background_tasks=[]), T0 + 90)
E.note(ev("Notification", notification_type="idle_prompt"), T0 + 150)
check("after a Stop the idle notice is taken as before", E.get(SID, T0 + 151)["state"] == "idle")

# ---------------------------------------------------------------- 4. working, with no Stop
print("\n== 4. a turn that ends without a Stop ==")
NOW = 2_000_000.0


def R(state, t, **k):
    d = {"id": SID, "state": state, "t": t, "since": t, "tool": "", "wants": "", "bg": 0, "fin": 0.0, "ran_s": 0}
    d.update(k)
    return d


for dt, tr in ((400, "done"), (1200, "done"), (1700, "done")):
    st, info = P.merge_event(tr, R("working", NOW - dt), NOW - dt + 30, NOW - dt + 30, "text", "assistant", NOW)
    check(f"prompt, then finished text 30 s later and no Stop: at +{dt} s the transcript stands (DONE)", st == "done" and not info["live"], (st, info))
st, info = P.merge_event("stalled", R("working", NOW - 700), NOW - 695, NOW - 695, "text", "user", NOW)
check("interrupted with the user's line last: STALLED after ten minutes as before", st == "stalled", (st, info))
st, info = P.merge_event("stalled", R("working", NOW - 900), NOW - 800, NOW - 800, "tool_use", "assistant", NOW)
check("in the middle of a tool: a quiet 13 minutes is still RUNNING", st == "running" and info["live"], (st, info))
st, info = P.merge_event("done", R("working", NOW - 900), NOW - 850, NOW - 20, "text", "assistant", NOW)
check("helpers still writing: RUNNING", st == "running" and info["live"], (st, info))
st, info = P.merge_event("done", R("working", NOW - 20), NOW - 4000, NOW - 4000, "text", "assistant", NOW)
check("the word has just been given and the transcript does not show it yet: RUNNING", st == "running" and info["live"], (st, info))
st, info = P.merge_event("done", R("working", NOW - 400), NOW - 4000, NOW - 4000, "text", "assistant", NOW)
check("... for five minutes, not for ever", st == "done", (st, info))
E.reset()
E.note(ev("UserPromptSubmit"), T0)
check("StopFailure -> stopped, with the error's kind and nothing finished",
      E.note(ev("StopFailure", error="rate_limit", error_details="429", last_assistant_message="API Error: SECRET"), T0 + 40) == "stopped"
      and E.get(SID, T0 + 41)["failed"] == "rate_limit" and not E.get(SID, T0 + 41)["fin"] and "SECRET" not in json.dumps(E.get(SID, T0 + 41)), E.get(SID, T0 + 41))
st, info = P.merge_event("running", E.get(SID, T0 + 41), T0 + 39, T0 + 39, "text", "assistant", T0 + 41)
check("the board: stopped by an error is STALLED at once, never 'finished'", st == "stalled" and info["live"] and info["failed"] == "rate_limit" and "finished" not in info, (st, info))
E.note(ev("UserPromptSubmit"), T0 + 100)
check("the next prompt clears it", E.get(SID, T0 + 101)["failed"] == "" and E.get(SID, T0 + 101)["state"] == "working")

# ---------------------------------------------------------------- 5. a Stop with something of its own left running
print("\n== 5. Stop with jobs of its own ==")
E.reset()
E.note(ev("UserPromptSubmit"), T0)
E.note(ev("Stop", background_tasks=[{"id": "s", "type": "shell", "command": "npm run dev"}], session_crons=[{"id": "c", "schedule": "* * * * *"}]), T0 + 300)
r = E.get(SID, T0 + 301)
check("a dev server left running and a scheduled wake-up: the turn is finished", r["bg"] == 0 and r["bg_other"] == 1 and r["fin"] == T0 + 300 and r["ran_s"] == 300, r)
st, info = P.merge_event("running", r, T0 + 299, T0 + 299, "text", "assistant", T0 + 310)
check("... DONE with what finished", st == "done" and info["finished"]["ran_s"] == 300, (st, info))
st, info = P.merge_event("done", r, T0 + 299, T0 + 299, "text", "assistant", T0 + 300 + 45 * 60)
check("... and still DONE 45 minutes later", st == "done", st)
st, info = P.merge_event("running", r, T0 + 299, T0 + 299, "text", "assistant", T0 + 310, None, None, True)
check("its last words say it is waiting on that job: RUNNING", st == "running" and "finished" not in info, (st, info))
st, info = P.merge_event("stalled", r, T0 + 299, T0 + 299, "text", "assistant", T0 + 300 + 3700, None, None, True)
check("... for an hour, then DONE, never STALLED", st == "done", st)
E.note(ev("UserPromptSubmit"), T0 + 1000)
E.note(ev("Stop", luke_bg={"agents": 0, "other": 1}), T0 + 1030)
check("the next turn is timed from its own prompt (the hook's counts are read)", E.get(SID, T0 + 1031)["ran_s"] == 30 and E.get(SID, T0 + 1031)["bg_other"] == 1, E.get(SID, T0 + 1031))
E.note(ev("UserPromptSubmit"), T0 + 2000)
E.note(ev("Stop", luke_bg={"agents": 2, "other": 0}), T0 + 2100)
r = E.get(SID, T0 + 2101)
check("helpers still going: not finished", r["bg"] == 2 and not r["fin"], r)
st, info = P.merge_event("done", r, T0 + 2099, T0 + 2099, "text", "assistant", T0 + 2110)
check("... RUNNING", st == "running" and info["live"], (st, info))
for junk in ({"agents": True, "other": -3}, {"agents": "9"}, [1], "x"):
    E.note(ev("Stop", luke_bg=junk), T0 + 3000)
    if E.get(SID, T0 + 3001)["bg"] or E.get(SID, T0 + 3001).get("bg_other"):
        check("odd counts are nothing", False, (junk, E.get(SID, T0 + 3001)))
        break
else:
    check("odd counts are nothing", True)

# ---------------------------------------------------------------- 6. finished: who was watching
print("\n== 6. finished ==")
r = R("stopped", NOW - 3, fin=NOW - 3, ran_s=400)
st, info = P.merge_event("running", r, NOW - 4, NOW - 4, "text", "assistant", NOW)
check("just stopped: finished, but nobody has been shown to be away", st == "done" and info["finished"]["away"] is False, info)
st, info = P.merge_event("done", R("idle", NOW - 3, fin=NOW - 63, ran_s=400), NOW - 64, NOW - 64, "text", "assistant", NOW)
check("its idle notice a minute later: away", st == "done" and info["finished"]["away"] is True and info["finished"]["id"] == P._h("fin", SID, str(int(NOW - 63))), info)
st, info = P.merge_event("running", R("ended", NOW - 2, fin=NOW - 3, ran_s=900, reason="other"), NOW - 4, NOW - 4, "text", "assistant", NOW)
check("a headless run (Stop, then closed within a second): finished, away", st == "done" and info["finished"]["away"] is True and info["finished"]["ran_s"] == 900, info)
st, info = P.merge_event("running", R("ended", NOW - 2, fin=NOW - 3, ran_s=900, reason="prompt_input_exit"), NOW - 4, NOW - 4, "text", "assistant", NOW)
check("closed by the user at its prompt: he was there, nothing to say", st == "done" and "finished" not in info, info)
st, info = P.merge_event("done", R("ended", NOW - 2, fin=NOW - 500, ran_s=900, reason="other"), NOW - 501, NOW - 501, "text", "assistant", NOW)
check("closed long after its turn ended: nothing to say", "finished" not in info, info)

# ---------------------------------------------------------------- 7. timers
print("\n== 7. look-again timers are capped ==")
E.reset()
n0 = threading.active_count()
for k in range(60):
    E.note(ev("Stop", sid=f"aaaaaaaa-0000-0000-0000-{k:012d}"), time.time())
    E.note(ev("PermissionRequest", sid=f"aaaaaaaa-0000-0000-0000-{k:012d}", tool_name="Bash"), time.time())
check("120 events leave at most a handful of timers", len(E._PENDING) <= E.MAX_TIMERS and threading.active_count() - n0 <= E.MAX_TIMERS, (len(E._PENDING), threading.active_count() - n0))
E.reset()

# ---------------------------------------------------------------- 8. the board: a closed window, a second conversation
print("\n== 8. board() ==")
TMP_PROJ = HERE / "work" / "tmp_projects_r2"
TMP_CACHE = HERE / "work" / "tmp_board_cache_r2.json"
shutil.rmtree(TMP_PROJ, ignore_errors=True)
REAL_CACHE, REAL_ALIVE = P.CACHE_FILE, P._session_alive


def rec(role, text, cwd):
    return json.dumps({"type": role, "cwd": cwd, "sessionId": "x", "message": {"role": role, "content": text if role == "user" else [{"type": "text", "text": text}]}})


def tool_rec(cwd):
    return json.dumps({"type": "assistant", "cwd": cwd, "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "npm test"}}]}})


def make_project(name, lines, age_s):
    d = TMP_PROJ / ("D--Fake-" + name.replace(" ", "-"))
    d.mkdir(parents=True, exist_ok=True)
    f = d / (uuid.uuid4().hex[:8] + "-0000-0000-0000-000000000000.jsonl")
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    t = time.time() - age_s
    os.utime(f, (t, t))
    return f


def row(name):
    P._TAIL.clear()
    return next((p for p in P.board(24, use_claude=False)["projects"] if p["name"] == name), None)


def said(f, name, age_s=0.0, **more):
    return E.note(ev(name, sid=f.stem, cwd=L.session_cwd(f), **more), time.time() - age_s)


ALIVE = {"n": None}
P._session_alive = lambda *a: ALIVE["n"]
P.PROJECTS_DIR, P.CACHE_FILE, P._CACHE = TMP_PROJ, TMP_CACHE, None
try:
    EP = FAKE + "Yarrow Panel"
    f1 = make_project("Yarrow Panel", [rec("user", "Build it", EP), tool_rec(EP)], age_s=40)
    said(f1, "PermissionRequest", 38, tool_name="Bash", tool_input={"command": "npm run build -- --token SECRETX"})
    p = row("Yarrow Panel")
    check("allowed after 3 s, the build still running at 38 s: RUNNING, no wait, nothing to say",
          p["state"] == "running" and p["wait"] == "" and p["wait_sure"] is False and p["questions"] == [], p)
    said(f1, "PermissionRequest", 4, tool_name="Bash", tool_input={"command": "npm run build -- --token SECRETX"})
    p = row("Yarrow Panel")
    check("a request 4 s old: the row says PERMISSION, unconfirmed, and shows the program only",
          p["state"] == "needs_you" and p["wait"] == "permission" and p["wait_sure"] is False and p["wants"] == "npm run …" and "SECRETX" not in json.dumps(p), p)
    said(f1, "Notification", 0, notification_type="permission_prompt")
    p = row("Yarrow Panel")
    check("Claude Code confirms it: wait_sure, same ask_id", p["wait_sure"] is True and p["wait"] == "permission", p)
    ny = next(x for x in P.needs_you(24, False) if x["name"] == "Yarrow Panel")
    check("needs_you rows carry wait_sure", ny["wait_sure"] is True, ny)

    f2 = make_project("Closed", [rec("user", "go", FAKE + "Closed"), tool_rec(FAKE + "Closed")], age_s=700)
    said(f2, "PermissionRequest", 690, tool_name="Bash", tool_input={"command": "x"})
    said(f2, "Notification", 684, notification_type="permission_prompt")
    ALIVE["n"] = 1
    check("a confirmed wait with its window open stays", row("Closed")["wait"] == "permission")
    ALIVE["n"] = 0
    p = row("Closed")
    check("its window was closed at the prompt (no process there): the wait is dropped, the transcript's reading stands",
          p["wait"] == "" and p["state"] == "stalled" and p["standing"] == P.QUIET_TOOL, p)

    f3 = make_project("Twin", [rec("user", "old talk", FAKE + "Twin"), tool_rec(FAKE + "Twin")], age_s=3000)
    f4 = make_project("Twin", [rec("user", "new talk", FAKE + "Twin"), rec("assistant", "Working on it.", FAKE + "Twin"), tool_rec(FAKE + "Twin")], age_s=20)
    said(f3, "PermissionRequest", 2990, tool_name="Bash", tool_input={"command": "x"})
    said(f3, "Notification", 2984, notification_type="permission_prompt")
    said(f4, "UserPromptSubmit", 25)
    ALIVE["n"] = 1
    p = row("Twin")
    check("one window open in the folder and its session has reported since: the old conversation's wait does not take the row",
          p["state"] == "running" and p["wait"] == "", p)
    ALIVE["n"] = 2
    p = row("Twin")
    check("two windows open there: the other one's prompt is shown", p["state"] == "needs_you" and p["wait"] == "permission", p)
    ALIVE["n"] = None
    check("cannot be told: shown (the safe side)", row("Twin")["wait"] == "permission")

    f5 = make_project("Limit", [rec("user", "do it", FAKE + "Limit"), rec("assistant", "API Error: usage limit reached", FAKE + "Limit")], age_s=30)
    said(f5, "UserPromptSubmit", 60)
    said(f5, "StopFailure", 29, error="rate_limit")
    p = row("Limit")
    check("stopped by the usage limit: STALLED at once, and the row says why", p["state"] == "stalled" and p["standing"] == "Stopped by the usage limit." and p["finished"] is None, p)
finally:
    P._session_alive = REAL_ALIVE
    P.PROJECTS_DIR, P.CACHE_FILE, P._CACHE = None, REAL_CACHE, None
    P._TAIL.clear()
    shutil.rmtree(TMP_PROJ, ignore_errors=True)
    TMP_CACHE.unlink(missing_ok=True)
E.reset()

P._PROCS["t"] = 0.0
def _claude_above_us():
    """The folder of the Claude Code process this test runs under (walking up our parents), or None (CI, a terminal)."""
    try:
        import psutil
        for a in psutil.Process().parents():
            n = (a.name() or "").lower()
            if n.startswith("claude") or (n in ("node.exe", "bun.exe") and "claude" in " ".join(a.cmdline()).lower()):
                return a.cwd()
    except Exception:  # noqa: BLE001
        return None
    return None


HOME_OF_SESSION = _claude_above_us()
here_n = P._session_alive(HOME_OF_SESSION) if HOME_OF_SESSION else None
gone_n = P._session_alive("Q:\\no\\such\\folder-" + uuid.uuid4().hex)
print(f"      Claude Code processes found in {HOME_OF_SESSION or '(not run from Claude Code)'}: {here_n}; in a folder that does not exist: {gone_n}")
check("the process check finds the session running this test (when there is one), and none in a folder that does not exist",
      (here_n is None or here_n >= 1) and gone_n in (0, None), (here_n, gone_n))
check("no folder to look in: cannot be told", P._session_alive("", None) is None)

# ---------------------------------------------------------------- 9. /stats
print("\n== 9. events in /stats ==")
s = L.events_state()
check("events_state has seq, received and hooks", isinstance(s.get("seq"), int) and isinstance(s.get("received"), int) and isinstance(s.get("hooks"), bool), s)

# ---------------------------------------------------------------- 10. the voice check: the reviewers' cases through the real analyse()
print("\n== 10. voice check ==")
rng = np.random.default_rng(5)


def nz(sec, level):
    return (rng.normal(0, 1, int(sec * 16000)) * level).astype(np.float32)


def clip(parts, room=0.0006, lead=1.2, tail=2.2):
    seg = [np.zeros(int(lead * 16000), np.float32)]
    for p in parts:
        seg.append(np.zeros(int(p * 16000), np.float32) if isinstance(p, (int, float)) else nz(*p))
    seg.append(np.zeros(int(tail * 16000), np.float32))
    x = np.concatenate(seg)
    return x + nz(len(x) / 16000, room)[:len(x)]


TEXTS = [ln for ln in T.lines(["Yarrow Panel", "Stone Under Harbor", "atlas"]) if ln["kind"] not in ("room", "echo")]


def make_run(build, room_extra=None, echo=None, settings=None, n_lines=12):
    run = T.new_run()
    meta = {"lines": [], "settings": settings or dict(T.DEFAULTS)}
    r = nz(5.1, 0.0006)
    if room_extra is not None:
        r = room_extra(r)
    T.save_clip(run, 0, T.wav_bytes(r))
    meta["lines"].append({"i": 0, "id": "room", "kind": "room", "text": ""})
    for k, ln in enumerate(TEXTS[:n_lines]):
        T.save_clip(run, k + 1, T.wav_bytes(clip(build(k))))
        meta["lines"].append({"i": k + 1, "id": ln["id"], "kind": ln["kind"], "text": ln["text"]})
    if echo is not None:
        T.save_clip(run, 13, T.wav_bytes(echo[0]))
        meta["lines"].append({"i": 13, "id": "echo", "kind": "echo", "text": T.ECHO_LINE, "marks": echo[1]})
    return run, meta


def item(res, control):
    return next(i for i in res["items"] if i["control"] == control)


def one_noise(r):
    r = r.copy()
    a = int(2.0 * 16000)
    r[a:a + int(0.3 * 16000)] += nz(0.3, 0.010)
    return r


def two_noises(r):
    r = one_noise(r)
    a = int(3.6 * 16000)
    r[a:a + int(0.3 * 16000)] += nz(0.3, 0.010)
    return r


REAL_STORE = T.STORE
with tempfile.TemporaryDirectory() as td:
    T.STORE = Path(td) / "voice_check"
    normal = lambda k: [(1.6, 0.04)]                                   # noqa: E731
    res = T.analyse(*make_run(normal, room_extra=one_noise))
    it = item(res, "micBar")
    check("one stray noise in the room sample: the bar stays, and the noise is named",
          res["recommend"]["micBar"] == 0.008 and not it["change"] and "One noise" in it["say"] and "1 false turn " in it["evidence"] + " " and "false turns" not in it["evidence"],
          (res["recommend"], it))
    res = T.analyse(*make_run(lambda k: [(0.6, 0.0105)] if k == 3 else [(1.6, 0.04)], room_extra=one_noise))
    check("... also with one softly spoken line that a higher bar would lose", res["recommend"]["micBar"] == 0.008 and res["best"]["not_heard"] <= res["now"]["not_heard"], (res["recommend"], res["now"], res["best"]))
    res = T.analyse(*make_run(normal, room_extra=two_noises))
    it = item(res, "micBar")
    check("the room sets him off twice and nothing said is lost by it: the bar goes up", res["recommend"]["micBar"] > 0.008 and it["change"] and "2 false turns" in it["evidence"], (res["recommend"], it["evidence"]))
    res = T.analyse(*make_run(lambda k: [(0.6, 0.0105)] if k == 3 else [(1.6, 0.04)], room_extra=two_noises))
    it = item(res, "micBar")
    check("... but not when that would lose a line of his: no change, said plainly",
          res["recommend"]["micBar"] == 0.008 and not it["change"] and "would lose some of what you say" in it["say"], (res["recommend"], it["say"]))

    hes = lambda k: [(0.9, 0.04), 1.2, (0.9, 0.04)] if k == 5 else [(1.6, 0.04)]      # noqa: E731
    res = T.analyse(*make_run(hes))
    it = item(res, "endWait")
    check("one hesitation of 1.2 s in twelve lines: Quick stays", res["recommend"]["endWait"] == "quick" and not it["change"] and "One line was cut at a pause of 1.2 s" in it["say"], (res["recommend"], it["say"]))
    res = T.analyse(*make_run(lambda k: [(0.9, 0.04), 1.2, (0.9, 0.04)] if k == 1 else [(1.6, 0.04)], n_lines=4))
    it = item(res, "endWait")
    check("four lines read, one hesitation: not judged at all", res["recommend"]["endWait"] == "quick" and "Too few lines" in it["say"], it["say"])
    res = T.analyse(*make_run(lambda k: [(0.9, 0.04), 0.9, (0.9, 0.04)] if k in (2, 5, 8) else [(1.6, 0.04)]))
    it = item(res, "endWait")
    check("three lines of twelve cut at 0.9 s pauses: Patient", res["recommend"]["endWait"] == "patient" and it["change"], (res["recommend"], it["say"]))
    res = T.analyse(*make_run(lambda k: [(0.9, 0.04), 1.2, (0.9, 0.04)] if k in (2, 5, 8, 10) else [(1.6, 0.04)]))
    check("four lines of twelve cut at 1.2 s pauses: Very patient", res["recommend"]["endWait"] == "slow", res["recommend"])
    res = T.analyse(*make_run(lambda k: [(0.9, 0.04), 0.9, (0.9, 0.04)] if k in (2, 5, 8) else [(0.9, 0.04), 1.2, (0.9, 0.04)] if k == 10 else [(1.6, 0.04)]))
    check("Patient saves three, Very patient only one more: Patient", res["recommend"]["endWait"] == "patient", (res["recommend"], res["now"], res["best"]))

    def echo_clip(leak, over):
        lead, his, tail = nz(0.6, 0.0006), nz(6.0, leak), nz(0.7, 0.0006)
        x = np.concatenate([lead, his, tail])
        a, c = len(lead) // 512, len(lead) // 512 + 88
        if over:
            s0 = (c + 10) * 512
            x[s0:s0 + int(1.2 * 16000)] += nz(1.2, over)
        return x, {"start": a, "cue": c, "end": (len(lead) + len(his)) // 512}
    res = T.analyse(*make_run(normal, echo=echo_clip(0.05, 0.02)))
    it = item(res, "talkBar")
    check("his voice comes back at 0.05 and the user's over it is no louder: the talk bar is NOT raised, and he says why",
          res["recommend"]["talkBar"] == 0.03 and not it["change"] and "would stop you interrupting too" in it["say"], (res["recommend"], it["say"], res["echo"]))
    res = T.analyse(*make_run(normal, echo=echo_clip(0.035, 0.2)))
    it = item(res, "talkBar")
    check("his voice comes back and the user is well above it: the talk bar is raised to one the user still passes",
          res["recommend"]["talkBar"] > 0.03 and it["change"] and res["echo"]["over_heard"][str(res["recommend"]["talkBar"])] is True and "too faint" not in it["say"], (res["recommend"], it["say"], res["echo"]))

    # an unfinished run is cleared at the next start; one being worked out is kept
    T.STORE = Path(td) / "voice_check2"
    a = T.new_run()
    T.save_clip(a, 0, T.wav_bytes(nz(1, 0.01)))
    b = T.new_run(keep=[a])
    check("a run still being worked out is kept", (T.STORE / a / "00.wav").is_file() and T._run_dir(b) is not None)
    (T.STORE / b / "result.json").write_text("{}", encoding="utf-8")
    c = T.new_run()
    check("a run that never reached a result is removed at the next start; a finished one stays",
          not (T.STORE / a / "00.wav").exists() and (T.STORE / b / "result.json").is_file() and T._run_dir(c) is not None, sorted(p.name for p in T.STORE.iterdir()))
T.STORE = REAL_STORE

bad = [n for n, ok in RESULTS if not ok]
print(f"\n{len(RESULTS) - len(bad)} of {len(RESULTS)} passed" + ("" if not bad else "   FAILED: " + "; ".join(bad)))
sys.exit(1 if bad else 0)
