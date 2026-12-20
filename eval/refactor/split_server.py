"""The 2026-12-17 split of interface\\luke_server.py: whole sections move into new modules, unchanged
(split_tool.py says how names are resolved). `python split_server.py` shows what would move; `--apply` does it.
Each step refuses to run twice (the new module must not exist yet)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from split_tool import split  # noqa: E402

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists())
SRC = ROOT / "interface" / "luke_server.py"
RULE = "# ---------------------------------------------------------------- "


def find(lines, marker, after=0):
    hits = [i for i, ln in enumerate(lines, 1) if i > after and ln.rstrip("\r\n").startswith(marker)]
    if not hits:
        raise SystemExit(f"marker not found: {marker!r}")
    return hits[0]


def span(start, end):
    """Lines from the one starting with `start` to the last non-blank line before the one starting with `end`."""
    lines = SRC.read_bytes().decode("utf-8").splitlines()
    lo = find(lines, start)
    hi = find(lines, end, lo) - 1
    while not lines[hi - 1].strip():
        hi -= 1
    return lo, hi


def top_anchor():
    """The last line of the import section (before HERE = ...)."""
    lines = SRC.read_bytes().decode("utf-8").splitlines()
    i = find(lines, "HERE = ") - 1
    while not lines[i - 1].strip():
        i -= 1
    return i


STEPS = [
    dict(new="luke_speak", note="speech out: Piper/Kokoro synthesis, trimming, cancel and warm (moved here 2026-12-17)",
         ranges=lambda: [span("def get_voice(name):", RULE + "speech to text (local)")],
         doc="""Luke's speech out, for luke_server.py: Piper and Kokoro voices, the words given to them (luke_say), the
silence kept around each piece, and the cancel / warm requests of the page's windows.

Moved out of luke_server.py on 2026-12-17 without change; luke_server re-exports every name here, so `luke_server.synth_wav`
and the rest still work. Values that stay in luke_server (CONFIG, DEFAULT_VOICE, the Piper classes...) are read through
SRV, which luke_server sets when it imports this module."""),
    dict(new="luke_hear", note="speech in: recognisers, favoured names, corrections, the voice check (moved here 2026-12-17)",
         ranges=lambda: [span(RULE + "speech to text (local)", RULE + "telemetry"),
                         span(RULE + "\"Tune to my voice\"", RULE + "briefing")],
         doc="""Luke's hearing, for luke_server.py: the speech recognisers (Parakeet, Whisper), the names they favour, the
user's corrections (luke_vocab), and the work behind "Tune to my voice" (/voice_check, analysed by luke_tune).

Moved out of luke_server.py on 2026-12-17 without change; luke_server re-exports every name here. Values that stay in
luke_server (CONFIG, the recogniser list and its lock, luke_tune...) are read through SRV, which luke_server sets when it
imports this module."""),
    dict(new="luke_transcripts", note="Claude Code transcripts: tails, gists, sessions, projects, briefing (moved here 2026-12-17)",
         ranges=lambda: [span("NOISE = (", RULE + "folder check"),
                         span(RULE + "briefing", RULE + "http")],
         doc="""Reading Claude Code's own transcripts for luke_server.py (read-only): the human lines at the end of a
session, its gist, the recent sessions and projects, one session's detail, and the briefing (what happened while you
were away).

Moved out of luke_server.py on 2026-12-17 without change; luke_server re-exports every name here. CLAUDE_PROJECTS and the
tail cache stay in luke_server and are read through SRV, which luke_server sets when it imports this module."""),
    dict(new="luke_folders", note="the folder check (names only, read-only) (moved here 2026-12-17)",
         ranges=lambda: [span(RULE + "folder check", RULE + "model server")],
         doc="""The folder check for luke_server.py: which real folder a spoken name means, from an index of folder names
on the fixed drives (names only, nothing is opened or read).

Moved out of luke_server.py on 2026-12-17 without change; luke_server re-exports every name here."""),
    dict(new="luke_channels", note="messages into Claude Code sessions (channels and hosted sessions) (moved here 2026-12-17)",
         ranges=lambda: [span(RULE + "messages into Claude Code sessions", RULE + "starting a linked")],
         doc="""Messages into Claude Code sessions, for luke_server.py: the channels that sessions started with Luke's
channel poll (channel/luke_channel.mjs), the sessions in Luke's own window (luke_term), and handing one of them the
user's words.

Moved out of luke_server.py on 2026-12-17 without change; luke_server re-exports every name here."""),
    dict(new="luke_launch", note="starting a Claude Code session: in Luke's window or a terminal (moved here 2026-12-17)",
         ranges=lambda: [span(RULE + "starting a linked Claude Code session", RULE + "the \"talk now\" key")],
         doc="""Starting a Claude Code session for luke_server.py: which folder a spoken name means, which conversation to
open (luke_sessions.plan), opening it in Luke's own window (luke_term) or in a terminal window with his channel, the
channel warning's Enter (luke_console.py), and whether it has linked yet.

Moved out of luke_server.py on 2026-12-17 without change; luke_server re-exports every name here. Values that stay in
luke_server (CONFIG, CHANNEL_ENTER, CLAUDE_PROJECTS...) are read through SRV, which luke_server sets when it imports
this module."""),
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
        r = split(SRC, st["new"], "SRV", "luke_server", st["ranges"](), st["doc"], note=st["note"],
                  via_owner_from=tuple(s["new"] for s in STEPS), place_after=top_anchor(), dry=not apply)
        print(f"== {st['new']} ({'applied' if apply else 'dry run'})")
        print("   moved:", ", ".join(r["moved"]))
        print("   imports:", ", ".join(r["imports"]))
        print("   via SRV:", ", ".join(r["via_owner"]))


if __name__ == "__main__":
    main()
