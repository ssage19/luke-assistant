"""Acceptance check of hands-free sessions: notes for CLAUDE.md and README.md (appended; CRLF kept)."""
from pathlib import Path

CLAUDE = Path(r"D:\LUKE\CLAUDE.md")
README = Path(r"D:\LUKE\interface\README.md")
MARK = "## Acceptance check of hands-free sessions (2026-12-14, 22:30-23:15)"

SECTION = MARK + """
A last look with fresh eyes: real windows in a new scratch project (`eval\\handsfree_build\\scratch\\Heron Yard`, removed
afterwards with its transcripts), through the real page in a browser, `/session_start` and `/session_send` real for that
folder only. Scripts, window screens, originals: `eval\\handsfree_build\\accept\\` (`dry.py`, `fake_conv.py`, `hook_event.py`,
`closewin.py`, `t_channel_after_edit.py`, `t_tellwords.js`, `playwright\\setup.js` = the init script, `run\\`, `backups\\`).
The page is still rebuilt from the original: `build_page.sh` now ends with `patch_page_accept.py`.
- **Seen.** A real conversation was told a fact and closed; a later `claude -p` run in the same folder was the decoy
  (newer, so `--continue` would have picked it; the board row showed its id). "tell Heron Yard …" opened a window with no
  click on `--resume <the original's id>`; the answer gave the fact; the message was in the original's transcript once,
  the decoy's file was untouched and no new transcript appeared. Ask on: one spoken yes. Ask off (switched by voice): no
  question, `Sent to Heron Yard: “…”`. With the conversation open in an unlinked window of the test's own: "… is busy in
  a window I can’t reach. Send “…” to a linked copy beside it?"; "no" opened nothing; "yes" opened `--fork-session`, and
  the original transcript was byte for byte unchanged. A conversation that cannot be reopened: "Heron Yard closed again
  before it linked. I’ve kept your message.", nothing sent; "try again" delivered it once. "did it get that?" and "does it
  have the context from before?" were answered correctly by Claude from the record. A permission request and its notice,
  sent through `luke_hook.py` as the hook sends them, gave the PERMISSION row and one spoken line, with no ANSWER.
- **Every real open still stops at Claude Code's "Loading development channels" warning** until Enter is pressed in that
  window (the test pressed it). This is the one thing left between the user and hands-free; it is his decision.
- **The window takes the keyboard.** During the test a few characters typed elsewhere ("5.9") landed in the input line
  of a window Luke had just opened. Not changed (opening it without focus means the Enter needs a click first).
- **Fixed here** (`patch_page_accept.py`, page only):
  1. A message kept after a failed open was offered again ("X is linked. To X: “…” Send it?") four seconds after the
     same message had been delivered through "try again": a yes would have sent it twice. `dropKept()` lets the kept
     copy go when the same words go to the same project (`deliver`), and when a new request takes them over (`openFor`).
  2. A tell the model wrote opened a window at once when the user had only named the project in a question ("how is
     Heron Yard doing?"). `runActions` now opens without a question only when the user's words also ask for something to
     be passed on or opened (`TELL_WORDS`, `OPEN_WORDS`); otherwise "X isn’t linked to me. Open it and send “…”?".
  3. The record line "X has been working since it took that message" was written for a session that had answered and
     stopped; it now reads "X reacted after it took that message: its conversation has moved on since."
  4. "Luke, what time is it?" was answered "I can’t tell the time from here": `liveContext()` now begins with
     `Now: <weekday, date>, <time> by this PC’s clock.`
  Also `channel\\luke_channel.mjs`: the instructions a session is given no longer say every message was confirmed (with
  Ask off it is not); a real link and send were repeated after the change.
- **Known and left.** A tell the model wrote on its own still raises a question ("To X: “…” Send it?" for a linked
  session), never a send. `system_prompt.md` still gives "it's been working since" as an example answer (it is read at
  server start; not changed). "busy in a window I can’t reach" is said for a window that is merely open while its row
  still reads RUNNING. The builder's page suite `t_page_flow2_run.js` gave 41 of 43 here: two checks allow 0.7 s for a
  send that took about a second in a background browser tab (five of five went straight when timed separately);
  `t_review_page_run.js` 28 + 33, `t_sessions.py` 37, `t_dry.py` 14, `t_review_server.py` 3 (without `--open`).
- **Not tested.** Real speech and a real microphone (turns were typed through `handleHeard`; hold-to-talk and speech over
  his voice used a stand-in tone and a stand-in transcript); the user's own projects; a transcript as large as theirs.
"""

s = CLAUDE.read_bytes().decode("utf-8")
if MARK not in s:
    crlf = "\r\n" in s
    body = s.replace("\r\n", "\n").rstrip("\n") + "\n\n" + SECTION
    CLAUDE.write_bytes((body.replace("\n", "\r\n") if crlf else body).encode("utf-8"))
    print("CLAUDE.md: section added")
else:
    print("CLAUDE.md: already there")

NOTE_MARK = "Checked again on 2026-12-14 (late night)"
NOTE = ("- " + NOTE_MARK + ": a message he had kept after a window failed to open is no longer offered a second time once it "
        "has gone; a project you only mention in a question is not opened on the model's say-so (he asks first); and "
        "\"Luke, what time is it?\" is answered from this PC's clock. Opening a session still stops at Claude Code's own "
        "\"Loading development channels\" warning until Enter is pressed in that window.\n")
r = README.read_bytes().decode("utf-8")
if NOTE_MARK not in r:
    crlf = "\r\n" in r
    body = r.replace("\r\n", "\n").rstrip("\n") + "\n" + NOTE
    README.write_bytes((body.replace("\n", "\r\n") if crlf else body).encode("utf-8"))
    print("README.md: note added")
else:
    print("README.md: already there")
