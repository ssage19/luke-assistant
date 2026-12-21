"""A stand-in Luke for the web app's tests: the real luke_phone listener (and so the real /phone/ handler, the real web
app files, the real Web Push code) on a port of its own, with a temporary device file and VAPID key, and stand-ins for
everything behind it (the board, sessions, the recogniser, the voice, Claude). Nothing real is touched: no running
Luke, no port 8750 or 8755, no Claude, no network.

    import standin; standin.start(port)      # before anything else of interface/ is imported
"""
import io
import os
import sys
import tempfile
import threading
import time
import types
import wave
from pathlib import Path

TMP = tempfile.mkdtemp(prefix="luke_webapp_t_")
IFACE = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
F = r"D:\stand\in"
ROWS = [
    {"id": "a1b2c3d4", "sid": "a1b2c3d4-0000-0000-0000-000000000001", "name": "Kestrel Forge", "folder": F + r"\Kestrel Forge",
     "state": "needs_you", "wait": "", "wait_sure": False, "wants": "", "age_s": 30, "wait_s": 0, "purpose": "Building the forge controller.",
     "standing": "Two fixes are proposed.", "questions": ["Do you approve the two fixes?"], "ask_id": "9f2e01aa", "linked": True,
     "finished": None, "chan_id": "ch1", "chans": 1},
    {"id": "b7c8d9e0", "sid": "b7", "name": "Heron Yard", "folder": F + r"\Heron Yard", "state": "running", "wait": "", "wait_sure": False,
     "wants": "", "age_s": 240, "wait_s": 0, "purpose": "Rewriting the yard planner.", "standing": "Working on the tests.", "questions": [],
     "ask_id": "", "linked": True, "finished": None},
]
CHANS = [{"id": "ch1", "name": "Kestrel Forge", "cwd": F + r"\Kestrel Forge", "session": ""}]
PUSHES = []                                    # (url, body, headers) of every Web Push the stand-in "sent"
REAL_POST = None                               # luke_webpush's own _post (set by start)
SEEN = []                                      # (method, Origin, Sec-Fetch-Site, static) of every request the listener judged
CALLS = {"send": [], "answer": [], "session_send": [], "interrupt": [], "stt": 0, "voice_bytes": 0}
REPLY = {"text": "Kestrel Forge is waiting for your approval of two fixes."}
PROMPT = {"kind": "ask", "title": "Style block", "question": "Which colour should the panel use?", "command": "", "detail": [],
          "options": [{"n": 1, "label": "Amber", "desc": "warm", "selected": True}, {"n": 2, "label": "Green", "desc": ""},
                      {"n": 3, "label": "Type something.", "free": True}], "sig": "sig-abc123", "sure": True}
SESSION = {"id": "host:kf1", "name": "Kestrel Forge", "folder": "Kestrel Forge", "state": "prompt", "hosted": True, "conv": "a1b2c3d4",
           "since_s": 40, "prompt": PROMPT, "project_id": "a1b2c3d4", "questions": []}
MESSAGES = [{"role": "user", "text": "Make the panel colour configurable."},
            {"role": "assistant", "text": "Done. **Two** options:\n\n- `amber`\n- `green`\n\n```\ncolour = amber\n```"}]


# 1.3 (2026-12-21): what the PC would say about the day, the list, workbench jobs, scheduled work, the record and the
# connections. Empty by default (so the earlier checks see what they always saw); a test fills these in.
T13 = {"tasks": [], "fired": [], "jobs": [], "timed": [], "runs": [], "conns": [], "ledger": {"actions": [], "sent": []},
       "today": None, "brief": "Next: Stand-up at 08:55. Nothing else needs you."}
CALLS13 = {"task": [], "toggle": [], "drop": [], "handoff": [], "today": [], "ledger": []}


def start(port):
    """Start the real luke_phone listener on 127.0.0.1:<port> against the stand-ins. -> the luke_phone module."""
    os.environ["LUKE_PHONE_FILE"] = os.path.join(TMP, "luke_phone.json")
    os.environ["LUKE_PHONE_PORT"] = str(port)
    os.environ["LUKE_FCM_KEY"] = os.path.join(TMP, "no-key.json")
    os.environ["LUKE_VAPID_FILE"] = os.path.join(TMP, "vapid.json")
    sys.path.insert(0, str(IFACE))
    import luke_phone as P
    import luke_projects
    import luke_remote
    P.LOG_FILE = type(P.LOG_FILE)(os.path.join(TMP, "phone.log"))

    S = types.ModuleType("fake_srv")
    S._PAGE = {"awake": 0.0, "seen": 0.0}
    S._MODEL = {"mode": "claude", "status": "ready"}
    S.MODES = {"fast": {}, "deep": {}}
    S.CONFIG = {"systemPrompt": "You are Luke.", "profile": {"text": "", "address": "Sir"}, "params": {}}
    S.DEFAULT_VOICE = "en_GB-alan-medium"
    S.board_may_use_claude = lambda: False
    S.channels_live = lambda: [dict(c) for c in CHANS]
    S._same_folder = lambda a, b: bool(a and b) and os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))
    S._norm = lambda t: "".join(ch for ch in str(t).lower() if ch.isalnum())
    S._mentions = lambda text, name: S._norm(name) in S._norm(text)
    S.load_notes = lambda: []
    S.port_open = lambda: False
    S.pick_startup_mode = lambda: "claude"

    def session_send(to, text):
        CALLS["send"].append((to, text))
        return True, "x"

    def transcribe(b):
        CALLS["stt"] += 1
        CALLS["voice_bytes"] = len(b)
        return {"text": "what needs me"}

    def synth_wav(text, voice, rate=None, alive=None, said=None, first=False):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\0\0" * 1600)
        return buf.getvalue()

    S.session_send = session_send
    S.session_start = lambda *a, **k: None
    S.transcribe = transcribe
    S.synth_wav = synth_wav
    luke_projects.board = lambda hours=24, use_claude=False: {"projects": [dict(r) for r in ROWS]}

    fake_claude = types.ModuleType("luke_claude")
    fake_claude.DEFAULT_MODEL = "sonnet"

    def reply(messages, model, max_out, holder, effort=""):
        time.sleep(0.2)
        for i in range(0, len(REPLY["text"]), 7):
            yield "text", REPLY["text"][i:i + 7]
        yield "done", {}

    fake_claude.reply = reply
    sys.modules["luke_claude"] = fake_claude

    # sessions: stand-ins for what the session host would say
    def phone_sessions():
        return [dict(SESSION)]

    def phone_session(sid, n=40):
        if sid != SESSION["id"]:
            return 404, {"error": "not_found", "message": "That session is not open any more."}
        return 200, dict(SESSION, messages=list(MESSAGES))

    def phone_session_answer(dev, d, watch=True):
        CALLS["answer"].append((d.get("id"), d.get("sig"), d.get("n"), d.get("text")))
        if d.get("sig") != PROMPT["sig"]:
            return 409, {"error": "changed", "message": "The question on its screen has changed. Look again."}
        opt = next((o for o in PROMPT["options"] if o["n"] == d.get("n")), None)
        SESSION["state"], SESSION["prompt"] = "working", None
        MESSAGES.append({"role": "user", "text": f"{PROMPT['question']} → {d.get('text') or opt['label']}", "answer": True})
        return 200, {"ok": True, "name": "Kestrel Forge", "cleared": True, "chose": d.get("text") or opt["label"]}

    def phone_session_send(dev, d):
        CALLS["session_send"].append((d.get("id"), d.get("text")))
        MESSAGES.append({"role": "user", "text": d.get("text")})
        return 200, {"ok": True, "name": "Kestrel Forge"}

    P.phone_sessions, P.phone_session = phone_sessions, phone_session
    P.phone_session_answer, P.phone_session_send = phone_session_answer, phone_session_send
    luke_remote.inbox = lambda: [{"kind": "question", "project_id": "a1b2c3d4", "name": "Kestrel Forge",
                                  "questions": ["Do you approve the two fixes?"], "age_s": 30}]

    def interrupt(dev, d):
        CALLS["interrupt"].append(d.get("id"))
        return 200, {"ok": True, "name": "Kestrel Forge"}

    luke_remote.interrupt = interrupt
    _stand_in_13(P, luke_remote)

    # push services: never reached from a test (the board watcher pushes as soon as a subscription exists)
    import luke_webpush

    def push_post(url, body, headers, timeout=15):
        PUSHES.append((url, body, headers))
        return 201, b""

    # what the browser really sent (Origin, Sec-Fetch-Site), as the listener saw it
    import luke_phone_web
    real_ok = luke_phone_web.browser_ok

    def browser_ok(h, method, static):
        SEEN.append((method, h.get("Origin"), h.get("Sec-Fetch-Site"), static))
        return real_ok(h, method, static)

    luke_phone_web.browser_ok = browser_ok
    global REAL_POST
    REAL_POST = luke_webpush._post             # for the SSRF test, with name resolution stubbed: it never connects
    luke_webpush._post = push_post
    assert P.start(S), P._STATE
    time.sleep(0.2)
    return P


def reset_prompt():
    SESSION["state"], SESSION["prompt"] = "prompt", PROMPT
    del MESSAGES[2:]


def make_code(P):
    return P.make_code()["code"]


def background(fn):
    threading.Thread(target=fn, daemon=True).start()


def _stand_in_13(P, luke_remote):
    """Stand-ins for the 1.3 routes' modules (the real /phone/ handler calls these; nothing real is read)."""
    import luke_record
    import luke_tasks
    import luke_today
    import luke_triggers
    import luke_workbench

    def phone_tasks():
        return {"seq": 1, "tasks": [dict(t) for t in T13["tasks"]], "fired": list(T13["fired"])}

    def task_post(d, origin="pc"):
        CALLS13["task"].append(dict(d))
        op, tid = d.get("op"), d.get("id")
        if op == "add":
            t = {"id": "t%08x" % (len(T13["tasks"]) + 1), "text": d.get("text"), "kind": "task", "due": None, "due_label": "", "state": "open",
                 "overdue": False, "fired_t": None, "every": None}
            T13["tasks"].append(t)
            return {"ok": True, "text": "Added to your list: " + str(d.get("text")) + ".", "task": t, "change": "c0000001"}
        if op == "undo":
            return {"ok": True, "text": "Undone."}
        t = next((x for x in T13["tasks"] if x["id"] == tid and x["state"] == "open"), None)
        if not t or t.get("refuse"):
            return {"ok": False, "text": "I couldn't find that on your list."}
        if op == "done":
            t["state"], t["fired_t"] = "done", None
            return {"ok": True, "text": "Done: " + t["text"] + ".", "change": "c0000002"}
        if op == "drop":
            t["state"] = "dropped"
            return {"ok": True, "text": "Dropped: " + t["text"] + ".", "change": "c0000003"}
        if op == "snooze":
            t["fired_t"], t["due_label"] = None, "Today 17:10"
            return {"ok": True, "text": "Snoozed until 17:10: " + t["text"] + ".", "change": "c0000004"}
        return {"ok": False, "text": "No."}

    def today_get(fresh=False):
        CALLS13["today"].append(bool(fresh))
        d = dict(T13["today"] or {"v": 1, "t": time.time(), "day_label": "Monday 21 December", "next": None, "calendar": {"items": [], "errors": []},
                                   "mail": {"items": [], "counts": {}, "errors": []}, "tasks": {"overdue": [], "today": [], "later": 0, "done_today": 0},
                                   "projects": {"needs_you": [], "overnight": [], "running": []}, "results": [], "sources": [], "privacy": "Stays on this PC."})
        d["brief"] = {"plain": T13["brief"]}
        return d

    def ledger(q, phone=False):
        tab = (q.get("tab") or ["actions"])[0]
        days = int((q.get("days") or ["1"])[0])
        CALLS13["ledger"].append((tab, days))
        return {"tab": tab, "days": days, "items": [dict(x) for x in T13["ledger"].get(tab, [])],
                "today": {"actions": len(T13["ledger"]["actions"]), "sent": len(T13["ledger"]["sent"]), "left_pc": bool(T13["ledger"]["sent"]), "since_hm": "08:12"}}

    def sched_act(verb, args, origin="pc", *a, **k):
        CALLS13["drop"].append((verb, list(args)))
        before = len(T13["timed"])
        T13["timed"][:] = [t for t in T13["timed"] if t["id"] != args[0]]
        return (len(T13["timed"]) < before), "Done. I've dropped that."

    def conn_toggle(dev, d):
        CALLS13["toggle"].append(dict(d))
        c = next((x for x in T13["conns"] if x["id"] == d.get("id")), None)
        if not c:
            return 404, {"error": "not_found", "message": "That connection is not there."}
        if c.get("refuse"):
            return 500, {"error": "failed", "message": "The connections file could not be written."}
        c["on"] = bool(d.get("on"))
        return 200, {"ok": True, "on": c["on"]}

    def handoff(dev, d):
        CALLS13["handoff"].append(dict(d))
        if d.get("session_id") and d["session_id"] != SESSION["id"]:
            return 404, {"error": "not_found"}
        return 200, {"ok": True, "seq": len(CALLS13["handoff"])}

    luke_tasks.phone_get, luke_tasks.page_post = phone_tasks, task_post
    luke_today.phone_get = today_get
    luke_workbench.phone_get = lambda: {"seq": 1, "jobs": [dict(j) for j in T13["jobs"]]}
    luke_triggers.phone_get = lambda: {"seq": 1, "timed": [dict(t) for t in T13["timed"]], "runs": [dict(r) for r in T13["runs"]]}
    luke_triggers.act = sched_act
    luke_record.view = ledger
    # connections and hand-off are the real ones unless a test asks (t_connect_scope and t_handoff test the real code)
    STUB13["conns"] = lambda: (setattr(luke_remote, "connections", lambda: {"connections": [{k: v for k, v in c.items() if k != "refuse"}
                                                                                             for c in T13["conns"]]}),
                               setattr(luke_remote, "connection_toggle", conn_toggle))
    STUB13["handoff"] = lambda: setattr(P, "handoff_from_phone", handoff)


STUB13 = {}


def stub_connections_and_handoff():
    """For the web app's page test: the connections list and hand-off answered by stand-ins too (after start)."""
    STUB13["conns"]()
    STUB13["handoff"]()
