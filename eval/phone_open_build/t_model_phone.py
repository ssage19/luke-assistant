"""What the model writes for phone turns about opening sessions, with the new PHONE_NOTE (real Claude, real board read
locally, read-only). Runs outside Luke's server, so nothing reaches the phone feed and nothing is opened: only the
action lines and what luke_phone makes of them are printed.
    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe t_model_phone.py
"""
import os
import sys
import types

sys.path.insert(0, r"D:\LUKE\interface")
os.environ["LUKE_PHONE_FILE"] = os.path.join(os.environ.get("TEMP", "."), "luke_phone_model_test.json")
import luke_claude     # noqa: E402
import luke_phone as P  # noqa: E402

S = types.ModuleType("srv")
S.CONFIG = {"systemPrompt": open(r"D:\LUKE\interface\system_prompt.md", encoding="utf-8").read(), "profile": {}, "sessionsHosted": True}
S.board_may_use_claude = lambda: False
S.channels_live = lambda: []
S._same_folder = lambda a, b: bool(a and b) and os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))
S._norm = lambda t: "".join(ch for ch in str(t).lower() if ch.isalnum())
S._mentions = lambda text, name: S._norm(name) in S._norm(text)
S.load_notes = lambda: []
P.SRV = S

CASES = [
    ('can you open a new session for the "The Anchored" and have it proceed with Stage Two', "offer", True),
    ("tell The Anchored to proceed with Stage Two", "offer", False),
    ("open The Anchored", "open", False),
    ("start a fresh session in The Anchored", "open", True),
    ("can you not open a new session?", None, None),
]
ok = bad = 0
for said, want, fresh in CASES:
    ctx = P._context() + "\n" + P.PHONE_NOTE + "\n\n" + P.LENGTH["brief"]
    msgs = [{"role": "system", "content": P._persona(True)}, {"role": "user", "content": ctx + "\n\n[The user says:]\n" + said}]
    raw = ""
    for k, v in luke_claude.reply(msgs, luke_claude.DEFAULT_MODEL, 1200, {}, ""):
        if k == "text":
            raw += v
        elif k in ("done", "error"):
            if k == "error":
                print("  error:", v)
            break
    shown, acts = P.split_actions(raw)
    offer, unknown, req = P._offer_for(acts, said)
    got = "offer" if offer else "open" if req else None
    gfresh = (offer or {}).get("fresh") if offer else (req or {}).get("fresh")
    good = want is None or (got == want and gfresh == fresh)
    ok, bad = ok + good, bad + (not good)
    print(("ok  " if good else "FAIL"), repr(said))
    print("      words:", shown.replace("\n", " ")[:200])
    print("      actions:", [(a["verb"], a["args"]) for a in acts], "->", got, "fresh" if gfresh else "")
print(f"\n{ok} as expected, {bad} not")
