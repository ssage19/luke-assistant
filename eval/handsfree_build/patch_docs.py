import sys
sys.path.insert(0, r"D:\LUKE\eval\handsfree_build")
from patchlib import Patch

R = Patch(r"D:\LUKE\interface\README.md", "Ask before sending to a session")
R.rep('''| Messages to Claude sessions | "Luke, tell Yarrow Panel to go ahead with option two." He shows the exact words and sends only after you say "send it" (or click SEND). Works for sessions started with `channel\\claude_luke.ps1` (they show as LINKED). Your words are passed on as you said them; the model writes nothing. See the limits below. |''',
      '''| Messages to Claude sessions | "Luke, tell Yarrow Panel to go ahead with option two." If that project has a session linked to him (LINKED on the board) the message goes there. If it has none he opens one himself, at once, on the project's own conversation with everything it knew, waits for it to link, and then passes the message on. He shows the exact words and sends after you say "send it" (or click SEND); switch **Ask before sending to a session** off in Settings and what you dictate with his name goes straight away, and he says back what he sent and to whom. See the limits below. |''')
R.between("- Start a linked session by voice:", "- After sending, Luke watches the session", '''- Open a project by voice: "Luke, open Yarrow Panel" (or "resume the Yarrow Panel session"). He finds the real folder and
  opens a terminal there at once, with no button to press. If the name doesn't match a real folder he offers the
  closest one and waits for your yes (said or clicked).
- **Which conversation he opens** (`luke_sessions.py`): the one the board row shows, by its own id
  (`claude --resume <id>`), so it comes back with everything it knew. He never uses `--continue`, which reopens "the
  most recent conversation in the folder" and can land in a different or an empty one. A new, empty conversation is
  opened only when you ask for a new one ("start a new session in Yarrow Panel", or NEW SESSION on the row) or the
  project has none.
- **When that conversation is already open in a window he is not linked to**, he opens a linked *copy* of it
  (`--resume <id> --fork-session`) and says so: "Yarrow Panel is open in a window I can't reach, so I'm opening a linked
  copy of it." The copy knows everything the original knew up to that moment; the original window is left exactly as
  it was. He does this instead of opening the same conversation twice, which can lose messages (Claude Code's own
  documentation). Two sessions then exist for that project; close the one you no longer want.
- The board buttons follow the same rule: OPEN & LINK reopens that row's conversation (or links a copy), NEW SESSION
  starts an empty one.
- Or by hand: in the project folder run `D:\\LUKE\\interface\\channel\\claude_luke.ps1` (add `--resume <id>` to reopen a
  conversation).
- Or just type `claude` in PowerShell: `install_autolink.ps1` (installed 2026-12-13) adds a marked block to your
  PowerShell profile so every session you start that way is linked. It steps aside for `claude -p`, `--version`,
  `--help`, subcommands such as `claude mcp`, and anything not typed at a terminal. Skip it once with
  `$env:LUKE_NO_LINK = 1`; take it out with `install_autolink.ps1 -Remove`. Sessions started from Git Bash or cmd
  are not linked (for Git Bash there is `channel/luke_autolink.sh` to source by hand).
- **The one key press that is left.** Every time a session starts with Luke's channel, Claude Code shows its own
  warning ("Loading development channels … 1. I am using this for local development") and waits for Enter in that
  window; the first time in a folder it also asks you to trust it. Channels are a research preview and there is no
  setting that skips this. Luke does not press it for you. If the window is still at that prompt after about nine
  seconds he says "…'s window is waiting for you", and your message goes by itself the moment the session links.
  A long conversation reopened after a long break can also ask "Resume this conversation?" there.
- If the window fails to open, or closes again at once, he says so in one line and keeps your message for ten
  minutes; if a session does link in that folder in that time he offers it again.
- Every question he asks can be answered by voice as well as by button: "yes" / "send it" / "go ahead", "no" /
  "cancel", and when two sessions could be meant, "the first", "the second", or a part of the folder only one of
  them has. A yes said over his own voice without his name still confirms nothing.
- With **Ask before sending to a session** off, he still asks when the recogniser had to mend or correct what it
  heard, when it is not clear which session you mean, when the words were said over his own voice or without his
  name, and whenever the project was not named in your own words.
- The startup notice "server:luke · no MCP server configured with that name" in such a window is wrong and can be
  ignored: the channel is loaded from the launcher's own file and messages do arrive. A "SessionStart:startup hook
  error … run-hook.cmd" line there comes from the superpowers plugin (4.3.1), not from Luke; it also appears in
  sessions that have nothing to do with him.
''')
R.rep('''  folders and you choose. An answer is never passed to a new, empty session: if the one that asked is not linked he
  says so, or offers to reopen its conversation once it has gone quiet.''',
      '''  folders and you choose. An answer is never passed to a new, empty session: if the one that asked is not linked he
  reopens that conversation (or links a copy of it) and passes the answer there.''')
R.rep('''name ("Luke, yes, go ahead"), type it, or press ANSWER. He shows your words and sends only after a plain "send it".''',
      '''name ("Luke, yes, go ahead"), type it, or press ANSWER. He shows your words and sends after a plain "send it" (or at
  once, with "Ask before sending to a session" off).''')
R.rep('''| `channel\\claude_luke.ps1`, `channel\\luke_channel.mjs` | Start a Claude Code session Luke can pass your messages to; the small program that session runs |''',
      '''| `channel\\claude_luke.ps1`, `channel\\luke_channel.mjs` | Start a Claude Code session Luke can pass your messages to; the small program that session runs |
| `luke_sessions.py` | Decides which conversation he reopens in a project: by its id, a linked copy when it is open elsewhere, a new one only when asked for or when there is none |''')
R.save()

C = Patch(r"D:\LUKE\CLAUDE.md", "## Hands-free sessions")
C.rep('''## Messages into Claude Code sessions (verified 2026-12-13)
''', '''## Messages into Claude Code sessions (verified 2026-12-13)
Changed on 2026-12-14 ("Hands-free sessions", at the end): what is opened, when he asks, and what "linked" waits for.
''')
C.s = C.s.rstrip("\n") + '''

## Hands-free sessions: he opens the right conversation himself (2026-12-14, night)
Patches (in the order applied), tests, logs, screens and originals: `eval\\handsfree_build\\` (`patchlib.py`, `patch_server.py`,
`patch_projects.py`, `patch_stt.py`, `patch_server2.py`, `patch_server3.py`, `patch_prompt.py`, `patch_docs.py`; the page is
always rebuilt from the original by `build_page.sh` = `patch_page.py` + `page_block.js`, script-checked, then copied in).
Tests: `t_sessions.py` (37, made-up transcripts and the launcher's dry run), `t_dry.py` (15, the real route with `dry`),
`t_page_flow.js` (42, in the browser with nothing real opened), the real runs in `run\\`. Originals: `backups\\*.before-handsfree`.
Where this section and earlier ones disagree, this one is current.
- **What was wrong** (the report of 2026-12-14 21:02, The Anchored). (1) The model said "Reopening / Opening The Anchored
  first" in its own words and asked for `resume_session`; `DO_GATE` dropped it because the user's words ("answer …",
  "send that") held no open/resume word, and the page said nothing. Nothing had been opened. (2) The window the user then
  opened with OPEN & LINK was a new conversation by design (`resume:false`; the log line has no "(continuing)"), and the
  conversation he meant (`96814f46`) was still open in a window of its own started with `claude --continue` outside the
  auto-link, so `--continue` would have made a second writer on one transcript. (3) "server:luke · no MCP server configured
  with that name" is printed although the channel registers and delivers: cosmetic. (4) The `SessionStart:startup hook error
  … run-hook.cmd` is the superpowers plugin's hook (`~\\.claude\\plugins\\cache\\claude-plugins-official\\superpowers\\4.3.1\\hooks\\hooks.json`);
  it appears in a plain session with no Luke channel. Not touched.
- **`luke_sessions.py`** `plan(folder, want, fresh)` -> `resume` (`--resume <id>`), `fork` (`--resume <id> --fork-session`:
  the conversation has a window open), `linked` (that window already has his channel), `new` (asked for, or nothing was
  ever said there). Never `--continue`. Choice: the board row's id (`sid`, new in `/board` rows, with `open`) when it is a
  real conversation held in a window; else the newest such; else the newest `claude -p` run (`entrypoint` `sdk-*`); a
  window opened and closed with nothing said is never chosen. "Open" = Claude Code's own list `~\\.claude\\sessions\\<pid>.json`
  (pid, sessionId, cwd; only `<digits>.json` is read, never the `.key` files beside them, and the process must still
  exist), or the transcript written in the last 30 s, or, when that list cannot be read, the session's own reports.
  The format of that list is Claude Code's own and can change: then everything falls back to the two other signs.
- **Server.** `POST /session_start {folder, session, fresh, context, dry}` (older pages' `{folder, resume}` still mean what
  they did); answers `{mode, session, tag, pid, …}`. `GET /session_started?tag=` -> `linked`, `exited`, `waiting`.
  `POST /session_exit` is the launcher reporting Claude Code's exit code (loopback only, no Origin, tag must be known).
  The channel program passes `LUKE_START_TAG` back so the link is matched to the window. `/channels` rows carry `pid` and
  `session`. An empty or relative `folder` is refused (it used to mean the server's own folder: found by accident here,
  two windows opened in `D:\\LUKE\\interface` and were closed again). `waiting`: Claude Code is running in that window but
  has not listed itself yet, which it does only once its start-up prompts are answered.
- **The one key press left.** Claude Code 2.1.322 shows "WARNING: Loading development channels … 1. I am using this for
  local development" on EVERY start with `--dangerously-load-development-channels` and waits for Enter; the channel does
  not connect before it. There is no documented way to skip it and Luke does not press it (he never answers a prompt of
  Claude Code's). So opening is hands-free up to that Enter; the message then goes by itself. He says once, after 9 s
  (`WAIT_SAY_MS`), "…'s window is waiting for you: Claude Code has a start-up prompt open." Ways out, all the user's
  call and none built: keep sessions open and linked; accept the Enter; or have that one warning confirmed for him.
- **Page.** `openFor()` opens with no START button and no question (`pendingStart` remains only for a folder that was
  not an exact match and for a second, separate session beside a working one); `watchOpening()` polls `/session_started`,
  hands the message over on the link, and on exit / 75 s / 5 min says so and keeps the message (`holdTell` -> `queuedTell`,
  ten minutes). "Send it?" is asked while the window opens; a yes before the link is kept (`opening.confirmed`).
  `tellUnlinked` no longer refuses an answer for a running, unlinked session: it gets a copy. Board: OPEN & LINK
  (`open`, the row's `sid`) and NEW SESSION (`fresh`); RESUME is gone.
- **Ask before sending to a session** (`S.askSend`, default on). Off: `mayGoStraight()` lets a message go without
  "Send it?" and he says back `Sent to X: “…”`. Still asked when `turnInfo` says the words were mended (`repaired` from
  `luke_stt.text(…, info)`, a learned correction, or a turn he cannot match to what was heard), said over his voice
  (`overHim`), said without his name and without the talk key, when the model worded the tell and the project is not in
  the user's own words, for every `pickRow`, and for anything he raises himself.
- **Every question by voice.** `pickRow` now says the candidates ("the first is in …, the second is in …") and
  `pendingPick` takes "the first / second / last / newest / a part of the folder only one has" or a no; it is in every
  list that guards a yes said over his voice.
- **Actions.** `DO_GATE` for start/resume also passes tell/answer/reply/respond/send/message/pass. With a `tell` in the
  same reply the open is skipped (the tell opens what it needs). `start_session` is a new conversation only when the
  user's words say so (`NEW_RE`). A short reply that claims an open or a send with nothing behind it is taken back in
  one line ("I spoke too soon: …", `SAYS_DOING`). `system_prompt.md`: a tell is all it takes, with no words beside it.
- **Seen for real** (scratch project `eval\\handsfree_build\\scratch\\Pelican Works`, Claude Code 2.1.322, Haiku, typed in the
  real page standing in for voice): a conversation that was told a code word was closed; "tell Pelican Works …" opened
  its window with no click (`--resume 6e073de0…`), the message arrived as `← luke: …` and the answer gave the code word
  and date from the earlier conversation; with the setting off there was no "Send it?" and he said back what he sent;
  with the conversation open in an unlinked window a copy (`8aa9871f…`) was opened, answered from the same memory, and
  the original transcript was byte for byte unchanged; a conversation that could not be resumed gave "… didn't open:
  Claude Code closed again as soon as it started. I've kept your message." after 6 s, and nothing was sent. In every
  real run the window sat at the channel warning until Enter was pressed there (by the test, standing in for the user).
- **Not tested.** A real spoken request (speech and the microphone were off); the user's own projects (never touched);
  a very large transcript (resume time, and the "Resume this conversation?" prompt); a session hosted by VS Code or the
  desktop app as "open"; two real linked sessions with one name; the five-minute "never linked" line (only the 75 s
  one). Known and left: a linked session in the folder takes the message even when the board row shows another
  conversation there; the window Luke opens takes the keyboard focus when it appears.
'''
C.n += 1
C.save()
