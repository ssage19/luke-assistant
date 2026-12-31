"""Where his words go (1.3.1 audit: K2, K3, C3), offline: the real start steps, the real relay and the real learning
code, with recorders where Claude or another service would be asked. Nothing of the user's is read or written.

    python t_who_answers.py        (server-venv's Python)

1. A settings file that could not be read, or that names a provider this version does not know: no reply, no board
   summary and no learning pass goes to anyone until he chooses; setup opens and says why. A missing file, and an
   install from before the file existed, start as they always did.
2. What was said while another service answered is never learned from later.
3. "Share my profile with Claude" is honoured for Claude only (his account or an Anthropic key).
4. A second start of Luke ends before it loads or starts anything.
5. The "if" of a chained instruction is judged by Claude only while Claude answers for Luke; with nobody chosen, no part of
   Luke says or acts as if Claude had been (1.3.1 round 2: B2, B12).
"""
import io
import json
import os
import shutil
import socket
import sys
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
S = HERE / "scratch" / "who_answers"
shutil.rmtree(S, ignore_errors=True)
S.mkdir(parents=True)
os.environ.update(LUKE_PHONE_FILE=str(S / "luke_phone.json"), LUKE_PHONE_PORT="18755", LUKE_FCM_KEY=str(S / "none.json"),
                  LUKE_CONNECT_STORE=str(S / "conn.json"), LUKE_CONNECT_LOG=str(S / "connect.log"),
                  LUKE_EGRESS_LOG=str(S / "egress.jsonl"), LUKE_NO_KEYRING="1")
os.environ.pop("LUKE_LOCAL_MODELS", None)
IFACE = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
import luke_claude as C  # noqa: E402
import luke_connect  # noqa: E402
import luke_egress  # noqa: E402
import luke_learn as L  # noqa: E402
import luke_phone  # noqa: E402
import luke_prefs as P  # noqa: E402
import luke_projects  # noqa: E402
import luke_providers as PV  # noqa: E402
import luke_secrets  # noqa: E402
import luke_server as V  # noqa: E402
import luke_setup as U  # noqa: E402

ok = bad = 0


def check(c, what, extra=""):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what + ("" if c else f"   [{str(extra)[:400]}]"), flush=True)


# ---- stand-ins: no key store, no model server, no Claude Code, no connection
luke_secrets.FILE = S / "secrets.json"
luke_phone.LOG_FILE = S / "phone.log"          # never the real log
V.STATE_FILE = S / "luke_state.json"
V.model_procs = lambda: []
V.port_open = lambda: False
V.model_health = lambda: False
C.why_not = lambda *a: ""
C.available = lambda: True
C.warm = lambda *a, **k: False
C.status = lambda fresh=False: {"available": True, "signed_in": True, "subscription": True, "plan": "max"}
luke_connect.augment = lambda m, *a, **k: (m, {})
EGRESS = []
luke_egress.record = lambda purpose, provider, **k: EGRESS.append((purpose, provider, k))
CALLS = []
DONE = {"model": "m", "effort": "", "first_s": 0, "out": 1, "total_s": 0, "warm": False, "cut": False, "per_s": 1, "in": 1}


def recorder(who):
    def f(*a, **k):
        CALLS.append((who, json.dumps(a[0] if who == "claude" else a[1])))
        yield "text", "ok"
        yield "done", DONE
    return f


C.reply = recorder("claude")
PV.reply = recorder("service")
PROFILE = "PROFILE-TEXT Robin mends boats."
V.load_profile = lambda: {"address": "Robin", "text": PROFILE, "file": "x"}
V.CONFIG["profile"] = V.load_profile()


class Page:
    """The page's end of one request."""
    def __init__(self):
        self.headers, self.wfile, self.code = {}, io.BytesIO(), None
        self.connection, self._other = socket.socketpair()

    def send_response(self, code):
        self.code = code

    def send_header(self, *a):
        pass

    def end_headers(self):
        pass

    def _send(self, code, body, ctype):
        self.code = code
        self.wfile.write(body)

    def _json(self, d, *a):
        self.wfile.write(json.dumps(d).encode())


def ask(share=False, system="You are Luke."):
    CALLS.clear()
    EGRESS.clear()
    h = Page()
    V.claude_relay(h, "POST", json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": "my private words"}],
                                          "claude": {"share": share}}).encode())
    return h.code, list(CALLS), h.wfile.getvalue().decode("utf-8", "replace")


def start(raw, marker=True):
    """Luke's own start steps with this prefs file (None: there is none)."""
    d = S / f"start{start.n}"
    start.n += 1
    d.mkdir()
    f = d / "luke_prefs.json"
    if raw is not None:
        f.write_bytes(raw)
    V.STATE_FILE.write_text("{}") if marker else V.STATE_FILE.unlink(missing_ok=True)
    U._DECIDE["done"] = False
    P.LISTENERS.clear()
    P._MEM.update(on=False, d=None)
    V._MODEL.update(mode="", status="off", own=False, error="")
    P.enable(f, legacy_marker=V.STATE_FILE)
    U.enable(V)
    end = time.time() + 5
    while P.get("setup") == "" and time.time() < end:
        time.sleep(0.02)
    V.apply_provider_config()
    V.ensure_model()
    if V._MODEL["mode"] in ("claude", "api"):
        V.use_claude(V._MODEL["mode"])                        # what a window in use starts
    return f


start.n = 0
LOCAL = dict(P.DEFAULTS, provider="local", local_model="kestrel-7b", learn=False, setup="done")

print("== 1 settings that cannot be read")
for name, raw in (("NUL-filled", b"\0" * 400), ("empty", b""), ("cut off", json.dumps(LOCAL).encode()[:150]),
                  ("a provider from a newer version", json.dumps(dict(LOCAL, provider="local_v2", learn=True)).encode())):
    f = start(raw)
    code, calls, said = ask()
    check(not calls and code == 502 and "Settings, Model" in said, f"{name}: no reply is asked of anyone, and it says what to do", (code, calls, said))
    st = U.state()
    check(st["done"] is False and st["provider"] == "" and "Settings, Model" in st["provider_error"], f"{name}: setup opens, nobody is marked as answering",
          (st["done"], st["provider"], st["provider_error"]))
    check(V._MODEL["status"] == "error" and V._MODEL["error"] and V.CONFIG["provider"] == "", f"{name}: the window is told why", V._MODEL)
    check(not (L.enabled() and L.provider_ok()), f"{name}: nothing is learned")
    CALLS.clear()
    EGRESS.clear()
    text, err = luke_projects.ask_claude("sys", "a session's report")
    check(not CALLS and not EGRESS and text == "" and err, f"{name}: no summary or check goes to Claude either", (CALLS, text, err))
    check(not V.claude_warm("You are Luke.", {}), f"{name}: no Claude is kept waiting")
r = U.post("/setup/provider", {"provider": "claude_code"})
V.use_claude("api")
code, calls, _ = ask()
check(r["ok"] and [c[0] for c in calls] == ["claude"] and P.unchosen() == "", "once he chooses, that one answers", (r, code, calls))
check(P.get("setup") == "done", "…and setup is as he left it")

f = start(None, marker=True)
check((P.get("provider"), P.get("setup"), ask()[1][:1] and ask()[1][0][0]) == ("claude_code", "done", "claude"),
      "no file, an install from before it: Claude, set up, as today", P.load())
f = start(None, marker=False)
check((P.get("provider"), P.get("setup")) == ("claude_code", "open"), "no file, a new install: the wizard, as today")
f = start(json.dumps(LOCAL).encode())
check((P.get("provider"), P.get("setup"), P.get("learn")) == ("local", "done", False), "a good file is taken as it is")

print("\n== 2 learning passes over what another service was told")
L.TURNS, L.MEM_FILE, L.STATE_FILE = S / "turns.jsonl", S / "mem.json", S / "learn.json"
now = time.time()
SENT = []
L.ask_haiku = lambda system, prompt: (SENT.append(prompt), ("[]", ""))[1]
L.in_use = lambda: True
L._announce = lambda e, what: None


def turns(*rows):
    L.TURNS.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def learn_start(cursor):
    L._STATE.update(on=False, cursor=0.0, passes=[], last_turn=0.0)
    L.STATE_FILE.write_text(json.dumps({"cursor": cursor, "passes": []}))
    L.enable(L.STATE_FILE)


start(json.dumps(dict(LOCAL, learn=True)).encode())
turns(*({"t": now - 86400 * 5 + i, "said": f"told the model here {i}", "reply": "ok"} for i in range(5)))
learn_start(now - 86400 * 6)
check(L._STATE["cursor"] >= now - 86400 * 5 + 4, "at start with another service answering: earlier turns are passed over", L._STATE["cursor"])
row = {"t": now - 700, "said": "I keep bees at the harbour", "reply": "Noted."}
turns(row)
L.on_turn(row)
P.put(provider="claude_code")
U._changed("local", "claude_code")
yes, why = L.due(now)
check(not yes and why == "nothing new" and L.run_pass(now) == [] and not SENT, "a turn with the model here is not sent after a switch to Claude", (why, SENT))
turns(row, {"t": time.time() - 0.5, "said": "written while switching", "reply": "ok"})
check(L.run_pass(time.time()) == [] and not SENT, "…nor one from the moment before the switch", SENT)
later = time.time() + 5
turns(row, {"t": later, "said": "I like short answers", "reply": "Understood."})
L.run_pass(later + 300)
check(len(SENT) == 1 and "short answers" in SENT[0] and "bees" not in SENT[0], "what is said to Claude afterwards is", SENT)
L._STATE["on"] = False

print("\n== 3 the profile is shared with Claude only")
SYSTEM = "You are Luke. " + PROFILE
want = {"claude_code": True, "anthropic_api": True, "openai_api": False, "gemini_api": False, "openai_compatible": False}
for prov, shared in want.items():
    P.put(provider=prov, compat_kind="openrouter" if prov == "openai_compatible" else "")
    V.apply_provider_config()
    V._MODEL.update(mode="claude" if prov in PV.CLAUDE_PROVIDERS else "api", status="ready")
    _, calls, _ = ask(True, SYSTEM)
    check(calls and ("PROFILE-TEXT" in calls[0][1]) is shared, f"{prov}: sharing on, the profile is " + ("sent" if shared else "withheld"), calls)
    check(EGRESS and EGRESS[-1][2].get("profile") is shared, f"{prov}: the record says the same", EGRESS)
    _, calls, _ = ask(False, SYSTEM)
    check(calls and "PROFILE-TEXT" not in calls[0][1], f"{prov}: sharing off, withheld")
    check(V.may_share_profile(True) is shared and V.may_share_profile(False) is False, f"{prov}: may_share_profile() is the one rule")
P.put(provider="openai_compatible", compat_kind="ollama", compat_model="kestrel")
V._MODEL.update(mode="api", status="ready")
_, calls, _ = ask(False, SYSTEM)
check(calls and "PROFILE-TEXT" in calls[0][1], "a model server on this PC still gets the page's words as they are")

print("\n== 5 the \"if\" of a chained instruction, and nobody chosen")
import luke_fix  # noqa: E402
import luke_remote  # noqa: E402
import luke_today  # noqa: E402
import luke_triggers  # noqa: E402
import luke_wrapup  # noqa: E402

VERDICT = {"text": "YES"}


def judge_reply(msgs, *a, **k):
    CALLS.append(("claude", json.dumps(msgs)))
    yield "text", VERDICT["text"]
    yield "done", DONE


keep, C.reply = C.reply, judge_reply
for prov, asks in (("claude_code", True), ("anthropic_api", True), ("openai_api", False), ("gemini_api", False), ("openai_compatible", False),
                   ("local", False)):
    P.put(provider=prov)
    CALLS.clear()
    EGRESS.clear()
    v = luke_triggers.check("the tests passed", "PRIVATE REPORT: all tests passed")
    check((bool(CALLS), v) == (asks, "yes" if asks else "unknown"), f"{prov}: the report " + ("is judged by Claude" if asks else "goes to nobody, and the answer is 'unknown'"),
          (v, CALLS))
    check(bool(EGRESS) is asks, f"{prov}: the record says the same", EGRESS)
for name, raw in (("a damaged file", b"\0" * 40), ("a provider from a newer version", b'{"provider": "local_v2", "setup": "done"}')):
    start(raw)
    CALLS.clear()
    EGRESS.clear()
    check(luke_triggers.check("the tests passed", "PRIVATE REPORT") == "unknown" and not CALLS and not EGRESS, f"{name}: nobody is asked", CALLS)
    pi = luke_remote.provider_info()
    check((pi["id"], pi["label"], pi["model"]) == ("", "Nobody yet", "") and "Claude" not in json.dumps(pi), f"{name}: the phone is told nobody answers", pi)
    check(luke_today._provider() == "", f"{name}: Today does not take Claude for chosen", luke_today._provider())
    b = luke_today.brief(luke_today.build(now=time.time()))
    check(b["use_model"] is False and b["plain"], f"{name}: the brief is the plain one", b)
    g = luke_wrapup.gather(time.time(), [{"name": "Heron Yard", "state": "needs_you", "questions": ["Merge?"]}], {"repos": [], "items": []})
    check(g["facts"] and g["use_model"] is False, f"{name}: so is the wrap-up", g)
    st = luke_connect.state()
    check(st["provider"] == "", f"{name}: Connections does not say Claude", st["provider"])
    leaves, label, note = luke_connect.where_note("", "allowed", P.load())
    check("Claude" not in label + note and "Nobody" in note, f"{name}: nor does a connection's test read", (label, note))
    rows = {r["id"]: r for r in st["builtins"]}
    check(rows["model"]["ok"] is False and "Settings, Model" in rows["model"]["fix"], f"{name}: its Model row says what to do", rows["model"])
f = start(None, marker=False)
check(luke_remote.provider_info()["label"] == "Claude (your account)", "no settings file yet: Claude, as ever")
C.reply = keep
F_KEEP = {k: getattr(luke_fix, k) for k in ("HERE", "_listeners", "_describe", "_answers", "_model_answers", "_hooks_problem", "_guard_problem", "_gh_problem")}
luke_fix.HERE = S
luke_fix._listeners = lambda port: [77] if port == 8080 else []
luke_fix._describe = lambda pid: ("llama-server.exe", ["llama-server.exe"])
luke_fix._answers = luke_fix._model_answers = lambda: True
luke_fix._hooks_problem = luke_fix._guard_problem = luke_fix._gh_problem = lambda: ""
for raw, offered in ((b"\0" * 40, False), (b'{"provider": "local_v2"}', False), (b'{"provider": ""}', False), (b'{"provider": "local"}', False),
                     (b'\xef\xbb\xbf{"provider": "openai_api"}', True), (b'{"provider": "claude_code"}', True), (None, True)):
    (S / "luke_prefs.json").unlink(missing_ok=True)
    if raw is not None:
        (S / "luke_prefs.json").write_bytes(raw)
    got = [o["id"] for o in luke_fix.find(in_server=True)]
    check(("stale_model" in got) is offered, f"his model loaded, settings {raw!r}: " + ("another answers, so stopping it is offered" if offered else "it is not called left over"), got)
for k, v in F_KEEP.items():
    setattr(luke_fix, k, v)

print("\n== 4 a second start")


class Stop(BaseException):
    """Raised by whatever main() would do first; nothing after it runs."""


did = []


def tripped(name):
    def f(*a, **k):
        did.append(name)
        raise Stop(name)
    return f


V.PiperVoice = V.PiperVoice or object
V.get_voice = tripped("voice")
V.dir_index = lambda: None
V.luke_prefs = types.SimpleNamespace(enable=tripped("settings"), get=P.get, load=P.load)
first = V.QuietServer(("127.0.0.1", 0), V.Handler)
V.PORT = first.server_address[1]
try:
    second = V.QuietServer(("127.0.0.1", V.PORT), V.Handler)
    second.server_close()
    check(False, "two servers cannot hold one port")
except OSError:
    check(True, "two servers cannot hold one port")
out, real, code = io.StringIO(), sys.stdout, "ran on"
sys.stdout = out
try:
    V.main()
except SystemExit as e:
    code = e.code
except Stop as e:
    code = f"reached {e}"
finally:
    sys.stdout = real
check(code in (0, None) and not did, "main() with the port taken: ends at once, nothing loaded or started", (code, did))
check("already" in out.getvalue(), "…and says so", out.getvalue())
first.server_close()

made = []
V.QuietServer = lambda addr, handler: made.append(addr) or types.SimpleNamespace(server_close=lambda: None)
try:
    V.main()
except Stop:
    pass
except SystemExit as e:
    check(False, "main() with the port free goes on", e.code)
check(made == [("127.0.0.1", V.PORT)] and did == ["voice"], "main() takes the port before anything else", (made, did))

shutil.rmtree(S, ignore_errors=True)
print(f"\n{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
