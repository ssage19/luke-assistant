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
