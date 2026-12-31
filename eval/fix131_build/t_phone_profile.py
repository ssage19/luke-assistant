"""Who gets the user's profile when he writes from the phone (1.3.1: B1, C2), offline: the real server's rule, the real
settings, the real chat turn and the real record of what left this PC, with recorders where a model would be asked.

    python t_phone_profile.py        (server-venv's Python)
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
S = HERE / "scratch" / "phone-server" / f"profile-{os.getpid()}"
S.mkdir(parents=True)
os.environ.update(LUKE_PHONE_FILE=str(S / "luke_phone.json"), LUKE_PHONE_PORT="18756", LUKE_FCM_KEY=str(S / "none.json"),
                  LUKE_CONNECT_STORE=str(S / "conn.json"), LUKE_CONNECT_LOG=str(S / "connect.log"),
                  LUKE_EGRESS_LOG=str(S / "egress.jsonl"), LUKE_NO_KEYRING="1")
os.environ.pop("LUKE_LOCAL_MODELS", None)
IFACE = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
import luke_brain  # noqa: E402
import luke_claude  # noqa: E402
import luke_connect  # noqa: E402
import luke_egress  # noqa: E402
import luke_phone as P  # noqa: E402
import luke_phone_chat as C  # noqa: E402
import luke_prefs  # noqa: E402
import luke_providers  # noqa: E402
import luke_secrets  # noqa: E402
import luke_server as V  # noqa: E402

ok = bad = 0


def check(c, what, extra=""):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what + ("" if c else f"   [{str(extra)[:300]}]"))


PROFILE = "PROFILE-TEXT Robin mends boats."
luke_secrets.FILE = S / "secrets.json"
luke_prefs.enable(S / "luke_prefs.json")
luke_egress.enable(S / "egress.jsonl")
P.SRV = V
P.LOG_FILE = S / "phone.log"
V.CONFIG["profile"] = {"address": "Robin", "text": PROFILE, "file": "x"}
V.load_notes = lambda: []
V.provider_ready = lambda *a: True
P._board_raw = lambda *a, **k: []
P._channels = lambda: []
luke_brain.context = lambda origin="pc", said="", prompts=None: "CONTEXT"
luke_brain.log_turn = lambda row: None
luke_connect.augment = lambda m, *a, **k: (m, {})
GOT = []


def recorder(who, at):
    def f(*a, **k):
        GOT.append((who, json.dumps(a[at])))
        yield "text", "ok"
        yield "done", {}
    return f


luke_claude.reply, luke_providers.reply, C._stream_local = recorder("claude", 0), recorder("service", 1), recorder("local", 0)


def turn(kind, share):
    """One phone turn. -> (who was asked, was the profile in it, was his form of address, the record's profile or None)."""
    GOT.clear()
    C._model_ready = lambda: kind
    P._PAGE_PREFS["share"] = share
    n = len(luke_egress.list(0, 500))
    P._TURNS["t"] = {"device": "d1", "t": time.time(), "state": "thinking", "text": "", "error": "", "offer": None, "busy": True, "mended": False}
    C._run_turn_inner("t", "how are you")
    rows = luke_egress.list(0, 500)
    assert len(GOT) == 1, (GOT, P._TURNS["t"])
    new = max(rows, key=lambda r: r["t"]) if len(rows) > n else None
    return GOT[0][0], PROFILE in GOT[0][1], "Address the user as Robin" in GOT[0][1], new and new["profile"]


for name, kind, prefs, who, on, off, leaves in (
        ("Claude, his account", "claude", {"provider": "claude_code"}, "claude", True, False, True),
        ("Claude, an Anthropic key", "claude", {"provider": "anthropic_api"}, "claude", True, False, True),
        ("OpenAI", "api", {"provider": "openai_api"}, "service", False, False, True),
        ("Gemini", "api", {"provider": "gemini_api"}, "service", False, False, True),
        ("OpenRouter", "api", {"provider": "openai_compatible", "compat_kind": "openrouter"}, "service", False, False, True),
        ("a server elsewhere", "api", {"provider": "openai_compatible", "compat_kind": "custom", "compat_base": "https://models.example.com/v1"}, "service", False, False, True),
        ("Ollama on this PC", "api", {"provider": "openai_compatible", "compat_kind": "ollama"}, "service", True, True, False),
        ("a server on this PC", "api", {"provider": "openai_compatible", "compat_kind": "custom", "compat_base": "http://127.0.0.1:9999/v1"}, "service", True, True, False),
        ("a local model", "local", {"provider": "local"}, "local", True, True, False),
        # the provider was changed while this one was still answering: what counts is where the words go
        ("Claude still answering after a switch to a local model", "claude", {"provider": "local"}, "claude", False, False, None)):
    luke_prefs.put(**prefs)
    for share, want in ((True, on), (False, off)):
        got, profile, address, rec = turn(kind, share)
        say = f"{name}, sharing {'on' if share else 'off'}"
        check(got == who and profile is want, f"{say}: the profile is {'in' if want else 'not in'} the instructions", (got, profile))
        check(address is (not want), f"{say}: {'the profile says' if want else 'only'} how to address him", address)
        if leaves is not None:
            check(rec is (want if leaves else None), f"{say}: the record says {'so' if leaves else 'nothing left this PC'}", rec)

# a server that cannot say (an older one, or a stand-in) keeps the profile back
luke_prefs.put(provider="claude_code")
keep = V.may_share_profile
del V.may_share_profile
check(turn("claude", True)[1] is False, "no rule to ask: kept back")
V.may_share_profile = keep
print(f"{ok} passed, {bad} failed")
luke_prefs._MEM.update(on=False, d=None)
shutil.rmtree(S, ignore_errors=True)
sys.exit(1 if bad else 0)
