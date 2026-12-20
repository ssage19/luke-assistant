"""The 2026-12-17 split of interface\\luke_phone.py: whole sections move into new modules, unchanged
(split_tool.py says how names are resolved). `python split_phone.py` shows what would move; `--apply` does it.
Each step refuses to run twice (the new module must not exist yet).

Everything the moved code reads from luke_phone it reads as P.<name> at call time, exactly as a module global was read
before, so the suites that replace luke_phone's functions and values (P._post, P._save, P.SRV, P.LOG_FILE ...) still
reach the moved code. Names the suites replace that move themselves (`FORCE`) are also called through P."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from split_tool import split  # noqa: E402

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists())
SRC = ROOT / "interface" / "luke_phone.py"
RULE = "# ------------------------------------------------------------------------------------------------ "
# what the offline suites put on luke_phone in place of the real thing (eval\phone_build, phone_open_build, takecharge_build,
# persist_build): read through P wherever it ends up
FORCE = ("_post", "_save", "_channels", "_hosted_now", "_pick_open", "phone_session_answer", "_reply_loop", "FCM_KEY",
         "LOG_FILE", "DB_FILE", "SRV", "OPEN_WAIT_S", "SEND_WAIT_S")


def lines_now():
    return SRC.read_bytes().decode("utf-8").splitlines()


def find(lines, marker, after=0):
    hits = [i for i, ln in enumerate(lines, 1) if i > after and ln.startswith(marker)]
    if not hits:
        raise SystemExit(f"marker not found: {marker!r}")
    return hits[0]


def span(start, end=None):
    """From the line starting with `start` to the last non-blank line before the one starting with `end` (or the end)."""
    lines = lines_now()
    lo = find(lines, start)
    hi = find(lines, end, lo) - 1 if end else len(lines)
    while not lines[hi - 1].strip():
        hi -= 1
    return lo, hi


def anchor():
    """After luke_phone's settings and state, before its first section ("store and log")."""
    lines = lines_now()
    i = find(lines, RULE + "store and log") - 1
    while not lines[i - 1].strip():
        i -= 1
    return i


STEPS = [
    dict(new="luke_phone_chat", note="a chat turn from the phone (moved here 2026-12-17)",
         ranges=lambda: [span(RULE + "chat turns", RULE + "voice in and out")],
         doc="""A chat turn from the phone, for luke_phone.py: Claude's persona and context for it, the project a message
is about (names, loose names, the user's own words for them), carrying out what the reply asks (a tell, an open, an
answer to a session's prompt) and the turn itself.

Moved out of luke_phone.py on 2026-12-17 without change; luke_phone re-exports every name here. Everything else it uses
it reads through P (the luke_phone module, set by it when it imports this one), so whatever is put on luke_phone in its
place is what this code sees."""),
    dict(new="luke_phone_push", note="push (FCM HTTP v1) and what happened on the board (moved here 2026-12-17)",
         ranges=lambda: [span(RULE + "push (FCM HTTP v1)", RULE + "the listener")],
         doc="""What the phone is told without asking, for luke_phone.py: push through Firebase Cloud Messaging (HTTP v1,
an RS256 token exchanged with Google's token address) and the watcher that sees what happened on the board (a question,
a permission wait, a run that finished, a prompt in Luke's window).

Moved out of luke_phone.py on 2026-12-17 without change; luke_phone re-exports every name here. Everything else it uses
it reads through P (the luke_phone module, set by it when it imports this one); `_post` too, so a stand-in put on
luke_phone is what the push code calls."""),
    dict(new="luke_phone_http", note="the phone's HTTP routes, and the page's /phonelink/ routes (moved here 2026-12-17)",
         ranges=lambda: [span(RULE + "the listener", "def start(srv_module):"),
                         span(RULE + "the page's routes")],
         doc="""The phone's routes for luke_phone.py: the /phone/... handler on its own listener (127.0.0.1:8755) and
the page's /phonelink/... routes on Luke's port.

Moved out of luke_phone.py on 2026-12-17 without change; luke_phone re-exports every name here and still starts the
listener (start()). Everything else it uses it reads through P (the luke_phone module, set by it when it imports this
one)."""),
]


def main():
    apply = "--apply" in sys.argv
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    for st in STEPS:
        if only and st["new"] not in only:
            continue
        if (SRC.parent / f"{st['new']}.py").exists():
            print(f"{st['new']}: already done")
            continue
        r = split(SRC, st["new"], "P", "luke_phone", st["ranges"](), st["doc"], note=st["note"], force=FORCE,
                  via_owner_from=tuple(s["new"] for s in STEPS), place_after=anchor(), dry=not apply)
        print(f"== {st['new']} ({'applied' if apply else 'dry run'})")
        print("   moved:", ", ".join(r["moved"]))
        print("   imports:", ", ".join(r["imports"]))
        print("   via P:", ", ".join(r["via_owner"]))


if __name__ == "__main__":
    main()
