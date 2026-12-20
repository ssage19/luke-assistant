"""Review fixes to hands-free sessions: README.md and CLAUDE.md."""
import sys
sys.path.insert(0, r"D:\LUKE\eval\handsfree_build")
from patchlib import Patch

R = Patch(r"D:\LUKE\interface\README.md", "He asks before he opens a copy")
R.between("- **When that conversation is already open in a window he is not linked to**",
          "- The board buttons follow the same rule:",
          """- **When that conversation is already open in a window he is not linked to**, what he could open is a linked
  *copy* of it (`--resume <id> --fork-session`). He asks before he opens a copy, once and answerable by voice: "Yarrow
  Panel is open in a window I can't reach. Send "…" to a linked copy of it?" (for an answer to a question he first says
  that the session that asked needs the answer in its own window). The reason: a copy is a second session working in
  the same folder, and the old window never hears what he sends. Your yes opens the copy and confirms the message that
  was read out; he then says "Opening a linked copy of Yarrow Panel. Its old window is still open." The board marks such
  a row NOT LINKED. He never opens the same conversation twice (that can lose messages, per Claude Code's own
  documentation), and a window of his that is still coming up is never opened a second time.
- **An answer only ever goes to the conversation that asked.** If another session in the same folder is linked to him
  it is not taken for the one that asked; if he cannot tell which conversation a linked window holds, he asks.
- **A project the model named and you did not** is never opened without a question ("Open Yarrow Panel?").
- "No, wait, cancel" calls back a message that is still waiting for its window to link, also after your yes and with
  "Ask before sending" off. Once it has gone he says so.
- Two messages for a window that is still opening both go, in the order you said them.
- "Luke, stop asking before you send" / "Luke, ask me before sending" switch **Ask before sending to a session** by
  voice. After a few confirmed sends he offers once to stop asking.
""")
R.rep("name, and whenever the project was not named in your own words.",
      "name, whenever the project was not named in your own words, when the model worded the message in words that were\n"
      "  not yours, and when your words begin with two project names at once (\"The Anchored\" / \"The Anchored Web\": he\n"
      "  names both and asks which).")
R.save()

C = Patch(r"D:\LUKE\CLAUDE.md", "Review fixes to hands-free sessions")
C.s = C.s.rstrip("\n") + """

## Review fixes to hands-free sessions (2026-12-14, late night)
Two reviews of the section above; where the two sections disagree, this one is current. Files: `eval\\handsfree_build\\`
`patch_server4.py`, `patch_prompt2.py`, `patch_docs2.py`, `page_block2.js` + `patch_page_review.py` (the page is still rebuilt
from the original: `build_page.sh install` = `patch_page.py`, then `patch_page_review.py`, script check, copy). Tests:
`t_review_server.py` (11; `--open` opens one real window in a scratch folder and closes it by pid), `t_page_flow2_run.js`
(43, the builder's suite with three expectations changed), `t_review_page_run.js` (parts 1 and 2: 28 + 33, nothing real
opened; Playwright only reads scripts under `D:\\OspreyBayModels\\.playwright-mcp`, so copies go to `.playwright-mcp\\hf\\`,
with `t_setup2.js` as the init script). Originals: `backups\\review\\`.
- **An answer goes to the conversation that asked, never to "a session linked in that folder".** `holdAnswer` keeps the
  row's `sid`; `tellCommand`'s `where` branch compares it with each channel's `session` (`/channels`). The asker linked:
  it goes there. Only other conversations linked: none is the target; the asker is reopened (`tellUnlinked` with
  `opt.session`). A linked window whose conversation is unknown: always "Send it?", with "I can't tell whether … is the
  one that asked". `openFor`: mode `linked` is matched by `linked_pid` / `session`, not by folder; with `needsContext` a
  plan for a different conversation than the one asked for is refused. An answer through the name path never goes straight.
- **A copy (fork) needs a yes.** `/session_start` opens a fork only with `fork_ok: true`; otherwise it answers `needs_ok`
  and opens nothing. The page (`askCopy`) says what is so and asks once by voice (`pendingStart` with `forkOk`, `msg`);
  the yes also confirms a message that was read out in the question (`openSession`: `ask` only when `askMsg`). Wording
  depends on the row: "is busy in a window I can't reach" when RUNNING, "The X session that asked … needs your answer
  there. Or shall I send … to a linked copy" for an answer. Board rows: NOT LINKED when `open` and not linked.
- **No window for a project only the model named.** `runActions`: unless `mentions(said, project)`, `start_session` /
  `resume_session` ask "Open X?" and a tell that needs a window asks "X isn't linked to me. Open it and send “…”?"
  (`opt.confirm`). The wide `DO_GATE` stays.
- **Ask off, model-worded tell:** straight only when you named the project AND every word of the message is one you said
  (`saidWords`); its text is used exactly as written (no "to/that" stripping, which is for the spoken path only). A
  read-back that was shortened says so.
- **Never two windows on one conversation.** `_start_in_progress` (server): a start in the same folder, mode and
  conversation whose shell is alive, with no exit and no link, is answered with its own tag (`already: true`); the page
  adopts it. Lost on a server restart (`_STARTS` is in memory). The page keeps `opening` in `sessionStorage`
  (`saveOpening` / `restoreOpening`) so a reload still watches the window and still sends a confirmed message.
- **Messages for a window that is opening** queue: a confirmed one moves to `opening.more` when another is said, and
  all go in order on the link. An unconfirmed one that you talk past is dropped, shown as a toast and written to the
  record (below); `holdTell` keeps everything that was confirmed.
- **Cancel.** `localCommand`, before the model: `CANCEL_RE` with a message waiting for a link (a bare "no" only within
  20 s of his line about it; `CANCEL_FIRM` words any time) clears it: "Understood. Nothing was sent. X's window is still
  opening." Within 10 s of a send that went without the question: "It has already gone to X."
- **The start-up prompt.** Still there on every open and still the user's to press; nothing was built to answer it.
  The line is now "X's window is waiting at Claude Code's start-up prompt. It needs Enter there, then your message goes.",
  never said while a question of his is open or within 8 s of one; a yes given after the prompt is up gets "It goes once
  Enter is pressed in X's window." instead (one line). `exited.secs` > 15 -> "closed again before it linked"; a window
  closed with its X is seen by the server (`_shell_alive`) and reported at once (`exited.closed`); `node`/`bun` count as
  Claude Code for `waiting`. A kept message that expires after ten minutes is announced.
- **Server.** The PowerShell command no longer contains anything from the folder's name (title and launcher path travel
  in `LUKE_WINDOW_TITLE` / `LUKE_LAUNCHER`; typographic apostrophes are quotes to PowerShell). `/session_started` matches
  a link by tag only (the tagless same-folder fallback is gone) and carries `session`.
- **How the words reached him** belongs to the turn: `send()` keeps `myInfo` and hands it to `runActions` ->
  `tellCommand(…, inf)`; `tellCommand` reads `turnInfo` before its first await; `keyTurn` is a flag set around the one
  `handleHeard` call (the 4 s `keyTurnAt` window is gone).
- **Names.** `splitTargets` matches linked and known names together, longest first; when the words begin with two names
  he asks "A, or B?" (`pickName`, `pendingPick` with `byName`) and what follows always waits for "Send it?".
- **New session + message.** start_session + tell with a new/fresh word in your words opens a NEW conversation for the
  message (`opt.fresh`); "start a new session in X and tell it to …" keeps the message (`START_TAIL`).
- **The model.** `liveContext()` no longer says a project must be opened first; it carries `factsText()` (what he opened
  and sent in the last hour: reopened by id / a copy / new; acknowledged; working since; NOT sent), and `system_prompt.md`
  says those lines may be stated plainly. An open that arrived without its tell asks "X is linked. What should I pass on?"
  aloud once it links (`askAfter`). `claimOf()` also catches "I'll open X…", "I've sent that…" up to 40 words.
- **Ask before sending by voice:** `ASK_OFF_RE` / `ASK_ON_RE` (off only on a clean turn, else he asks); after three
  confirmed sends he offers once (`luke.askOffer`, `pendingAskOff`). The default stays on.
- **Seen for real** (scratch only): a folder named `Hale’; Write-Output INJECTED; ’` opened Claude Code normally and ran
  nothing; a second request returned the same tag; closing the window was reported in under 3 s; "tell Pelican Works …"
  through the real page reopened `6e073de0` with the new command line, "Send it?" stayed alone on screen at the prompt,
  the yes got the one Enter line, Enter was pressed by the test, and the answer gave the code word from the earlier
  conversation.
- **Left.** The Enter prompt itself (the user's choice: keep sessions linked from the start with the auto-link, accept the
  Enter, allow that one warning to be confirmed for him, or try an allow-listed channel plugin). The new window still
  takes keyboard focus. The board is still one row per folder: after a copy is opened the old window's question leaves
  the board, and a row can read LINKED when the linked session in that folder is a different conversation (answers are
  safe; the mark is not exact). With Ask on, every send still takes one yes. Not tested: real speech, a server restart
  while a window is coming up, the fork path against a real open window (only through the stubbed route and a dry plan).
"""
C.n += 1
C.rep("""Changed on 2026-12-14 ("Hands-free sessions", at the end): what is opened, when he asks, and what "linked" waits for.""",
      """Changed on 2026-12-14 ("Hands-free sessions" and "Review fixes to hands-free sessions", at the end): what is opened, when he asks, and what "linked" waits for.""")
C.save()
