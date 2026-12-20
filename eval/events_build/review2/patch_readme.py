"""Review 2: README.md says what the hooks really send and how the changed behaviour works."""
import sys
sys.path.insert(0, r"D:\LUKE\eval\events_build\review2")
from patchlib import patch

patch(r"D:\LUKE\interface\README.md", [
    ("""`install_session_events.ps1` adds six small entries ("hooks") to your Claude Code settings
""",
     """`install_session_events.ps1` adds seven small entries ("hooks") to your Claude Code settings
"""),
    ("""happens, that it has started, taken your message, is waiting for your permission, has finished its turn, or has been
closed. The board shows that at once and marks the row LIVE.
""",
     """happens, that it has started, taken your message, is waiting for your permission, has finished its turn, was stopped
by an error (the usage limit, for one), or has been closed. The board shows that at once and marks the row LIVE.
"""),
    ("""  run a command in its window.") and, under it, what it wants to run or change. If the prompt is still unanswered
  after about eight seconds Luke says one line, once: "Yarrow Panel is waiting for your permission in its window."
  There is no ANSWER button: a permission can only be given in that session's own window. Luke cannot give it and
  never will.
- **Finished.** A row turns DONE as soon as the session says its turn is over. If the work ran for more than three
  minutes Luke says "Yarrow Panel has finished." once. Only with "Tell me when a project needs me" on in Settings,
  never for a helper a session started, never for something that ended before his window was looking.
- **Working.** A session that took your message and has not said it stopped is shown RUNNING for up to half an hour
  of silence (a long build), instead of STALLED after ten minutes.
- **What is sent, and where.** Each entry runs one Windows command (`cmd.exe` starting `curl.exe`) that hands the
  event to Luke on this PC (`127.0.0.1:8750/session_event`) and nowhere else. It prints nothing, always reports
  success, gives up after one second, and does nothing at all when Luke is not running. It cannot answer a prompt
  or change what a session does. Luke keeps only: which session, its folder, its state, which tool wants permission
  and one line of what for. He does not keep what you typed or what the session replied, and nothing is written to
  disk.
- **Cost.** About 40–50 ms of a background process per event (measured); the session does not wait for it. Only
  when a session closes does it wait, for at most that long (about 0.3 s if Luke is not running).
- **Sessions that were already open** when this was installed may not report until they are closed and started
  again. A session with no report behaves on the board exactly as before.
""",
     """  run a command in its window.") and, under it, the name of the program or file it is about ("npm run …",
  "notes.txt"): never the rest of the command line, which can hold a password or a key.
  Luke says one line, once, "Yarrow Panel is waiting for your permission in its window.", only when Claude Code itself
  has confirmed that the prompt is still unanswered (its own notice, about six seconds in). A prompt you answer
  straight away is never announced, and its row goes back to RUNNING about ten seconds after it appeared. While you
  work through several prompts of one project he says it once in two minutes, not once per prompt.
  There is no ANSWER button: a permission can only be given in that session's own window. Luke cannot give it and
  never will.
- **Finished.** A row turns DONE as soon as the session says its turn is over. If the work ran for more than three
  minutes Luke says "Yarrow Panel has finished." once, and only when you were not sitting at it: after the session's
  own notice that it has been left alone for a minute, at once for a run with no window (`claude -p`), or at once
  when Luke's own window is the one in front. Only with "Tell me when a project needs me" on in Settings, never for
  a helper a session started, never for something that ended before his window was looking.
  A session that leaves a dev server running is still DONE; one whose helpers are still at work is RUNNING.
- **Stopped by an error.** A turn ended by the usage limit or a fault of Claude's service shows STALLED at once with
  "Stopped by the usage limit." It is not called finished.
- **Working.** A session that is in the middle of a tool (a long build) and has not said it stopped is shown
  RUNNING for up to half an hour of silence, instead of STALLED after ten minutes. When its last line is finished
  text or your own message, the transcript decides as it always did (DONE after five minutes, STALLED after ten):
  a turn can end without any report, for instance when you press Esc.
- **He does not speak over you.** Neither line is said while you are talking to him, while a sentence of yours is
  being written out, while the talk key is held, or during "Tune to my voice"; he says it afterwards.
- **What is sent, and where.** Claude Code hands every hook the whole event: what you typed, what the session
  answered, the full input of a tool. Luke's entry runs his own small filter, `luke_hook.py`, which cuts that down
  before anything is sent and posts only this to `127.0.0.1:8750/session_event` on this PC: the session's id, the
  event's name, the folder, the transcript's file name, the tool's name, the kind of notice, how many helpers are
  still going, and for a permission request the program's name or the file's name. What you typed, the reply,
  command lines and file contents are never sent. Whatever is posted is read by whichever program is listening on
  port 8750: that is Luke while he is running, and with Luke stopped it would be any other program on this PC that
  took that port, which is why so little is posted. It prints nothing, always reports success, gives up after
  about a second, and cannot answer a prompt or change what a session does. Luke keeps what he is sent, in memory
  only; nothing is written to disk. `GET /session_events` shows it to any program on this PC.
- **Cost.** About 80 ms of a background process per event (measured, was 40–50 ms before the filter); the session
  does not wait for it. Only when a session closes does it wait, for at most that long (about 0.3 s if Luke is not
  running, 0.6 s if something else holds the port and does not answer).
- **Sessions that were already open** when this was installed do not report until they are closed and started
  again, and Luke forgets what he was told when his own server restarts. A session with no report behaves on the
  board exactly as before (no LIVE mark). While no session has reported yet, one line under the board says so.
"""),
    ("""- **Limits.** Once you have given a permission, the row goes back to RUNNING only when the tool has finished (Claude
  Code reports the request, not the answer), so a long command you approved shows PERMISSION until it ends. A session
  whose window was killed without closing properly can stay as it was for up to half an hour (working) or twelve
  hours (a permission wait). A brand-new session appears on the board with its first message, as before.
""",
     """- **Limits.** Claude Code reports the request for a permission, never your answer. If you let a prompt sit for more
  than six seconds and then allow a long command, the row keeps saying PERMISSION until that command ends (he has
  already said his one line by then, truthfully). A prompt whose window you closed is dropped two minutes later,
  once no Claude Code is running in that folder; if that cannot be told, after two hours. A session interrupted in
  the middle of a tool can still read RUNNING for up to half an hour. A brand-new session appears on the board with
  its first message, as before.
"""),
    ("""between lines; if a line was not heard he offers AGAIN and SKIP. The ✕, "stop" or Esc ends it at any time and throws away
what was recorded so far.
""",
     """between lines; if a line was not heard he offers AGAIN and SKIP, and "redo last line" reads the one before again
(a cough, a stumble). The lines are only sounds to him: you never have to word things that way. The ✕, "stop" or Esc
ends it at any time and throws away what was recorded so far; so does closing the window. Left alone at AGAIN / SKIP
for a minute, or after eight minutes in all, the check ends itself and he listens again.
"""),
    ("""press **USE THESE**; **KEEP AS IS** leaves everything as it was. "restore listening defaults" under the Settings row
  puts his listening back (RESET TO DEFAULTS does too).
""",
     """press **USE THESE**; **KEEP AS IS** leaves everything as it was. After USE THESE, **UNDO** on the confirmation (ten
  seconds) or "put back what I had" under the Settings row returns every value the check changed to what you had,
  your own Pause and engine choices included. RESET TO DEFAULTS still resets everything.
- **How cautious it is.** One stray noise in the five quiet seconds does not raise the bar, and the bar is never
  raised if that would lose something you said. One hesitation while reading does not lengthen the pause: it takes
  at least two lines cut in two (and eight lines read). The bar for interrupting him is raised only to a level your
  own voice over his still passes.
"""),
    ("""| Permission prompts | A session waiting for your permission shows as PERMISSION on the board at once, and he says so in one line. You give the permission in that session's window; he cannot. See "Sessions that tell Luke what they are doing". |""",
     """| Permission prompts | A session waiting for your permission shows as PERMISSION on the board at once; if it is still unanswered after about six seconds he says so in one line. You give the permission in that session's window; he cannot. See "Sessions that tell Luke what they are doing". |"""),
    ("""| `install_session_events.ps1`, `luke_events.py` | Adds or removes the entries in your Claude Code settings that let sessions report to Luke; what he keeps of those reports (in memory only). `GET /session_events` shows it. |""",
     """| `install_session_events.ps1`, `luke_hook.py`, `luke_events.py` | Adds or removes the entries in your Claude Code settings that let sessions report to Luke; the filter those entries run (it decides what is sent); what he keeps of those reports (in memory only). `GET /session_events` shows it. |"""),
])
