"""Add the sessions-inside-Luke sections to interface\\README.md and D:\\LUKE\\CLAUDE.md. Run once."""
import sys
from pathlib import Path

R = Path(r"D:\LUKE\interface\README.md")
C = Path(r"D:\LUKE\CLAUDE.md")
r = R.read_text(encoding="utf-8")
c = C.read_text(encoding="utf-8")
if "Sessions inside Luke" in r or "Sessions inside Luke" in c:
    sys.exit("already added")

README_SECTION = """### Sessions inside Luke (2026-12-15)

Claude Code sessions now live in Luke's own window, in a pane beside your conversation with him. It is Claude Code's
own screen, not a copy of it: type in a tab and it goes straight to that session.

- **Opening one.** Click a project on the board, or say "go to Yarrow Panel". Its session opens in a tab beside the
  conversation, on its own earlier conversation (reopened by its id, the same choice as before); a new conversation
  only when you ask for one or there is none. If that conversation is open in a window elsewhere he asks before
  opening a copy. "Tell X …" opens it here too when it needs opening. No separate window, no channel warning to press.
- **One workspace.** The board row, the tab and the project in focus are one thing: switching tabs puts that project
  in focus, and a project you name comes to the front. The pane can be widened (drag its left edge; double-click
  resets), collapsed to a thin rail (⟩), or popped into its own window (POP OUT; close that window to bring it back).
- **Prompts as cards.** When a session asks for permission (or to trust a folder, approve a plan, answer a question),
  a card above the terminal shows exactly what it wants to run and every option on its screen. Click one, or say
  "allow Yarrow Panel's command" (or "deny …"): he reads the command back and presses the key only after your yes.
  He never answers a prompt by himself, and a prompt he cannot read with certainty says "open the tab to answer it".
- **Since you last looked.** Coming back to a tab shows one line: what it did (commands run, files edited), what it is
  waiting on, and uncommitted files when you have allowed him to read that folder. Said aloud once when you switch by voice.
- **Talking into a session.** Hold the talk key while a session tab is in front and the words are for that session,
  with the usual "Send it?" (Settings, "Ask before sending"). Start with "Luke, …" to talk to him instead.
- **When his window is not in front** a project that needs you gives one quiet Windows notification (never repeated
  for the same question or prompt), and his title and icon show how many need you.
- **They keep running.** The terminals belong to a small separate program, the session host (`luke_host.py`, on
  127.0.0.1:8751). Restarting or updating Luke's server, reloading the page or closing his window ends nothing; the
  tab reconnects. If the session host itself ends, its sessions end with it: he says so, and each tab offers to
  reopen its conversation by its id. Closing a tab (✕) asks first, then ends that session with `/exit`.
- **Sessions you start yourself** in a terminal (the `claude` auto-link in PowerShell) work as before, through the
  channel; Luke still presses Enter at its warning there.
- **Off switch:** start his server with `LUKE_NO_HOST=1` and he opens windows with his channel as before.
- **Safety.** Only Luke's own page can use these routes (loopback, his page's Host and Origin, a key that changes
  with every server start); the session host answers only Luke's server (a secret in `interface\\host\\host.secret`,
  readable by your Windows user only) and can start nothing but Claude Code itself, in a folder that exists.

"""

r = r.replace("## Layout of the LUKE folder\n", README_SECTION + "## Layout of the LUKE folder\n", 1)
r = r.replace("| `luke_sessions.py` |",
              "| `luke_host.py`, `host/` | The session host: owns the terminals of the sessions shown in his window (survives server restarts). `host/host.secret` (your user only), `host/host.log`, `host/sessions.json` (what was open, for reopening by id) |\n"
              "| `luke_term.py` | The server's side of it: `/term/*` routes, the WebSocket for each tab, \"since you last looked\", notifications |\n"
              "| `luke_screen.py` | Reads a session's screen: input box, working, or a prompt (and exactly what it asks) |\n"
              "| `ui/vendor/` | xterm.js 6.0.0 and its fit addon 0.11.0 (MIT, licences beside them), served locally |\n"
              "| `ui/term.html` | A session popped out into its own window |\n"
              "| `luke_sessions.py` |", 1)
r = r.replace("`misaki` with `spacy`)", "`misaki` with `spacy`, `pywinpty` and `pyte` for the session host)", 1)
R.write_text(r, encoding="utf-8")

CLAUDE_SECTION = """
## Sessions inside Luke (2026-12-15)
Where this section and earlier ones disagree, this one is current (sessions Luke opens no longer use a window, his
channel or the channel Enter). Files: `eval\\sessions_build\\` (`patch_server.py`, `patch_page_sessions.py` = always
rebuilt from `backups\\index.html.before-sessions` with `page_sessions.css` + `page_block_sessions.js`, `install` copies it
in; `patch_docs.py`; tests in `tests\\`; screenshots `shots\\`; `backups\\` incl. pip freeze before/after and the JSON hashes).
- **Session host** `interface\\luke_host.py` (pythonw from server-venv, detached + own process group + breakaway from job,
  started by `luke_term.ensure_host()` on first need; ends itself after 30 min with no session and no client). Owns one
  ConPTY per session (pywinpty 3.1.2, `PtyProcess.spawn([claude.exe] + args)`), keeps a 512 KB output ring for replay and
  a pyte 0.8.2 screen. Listens on 127.0.0.1:`LUKE_HOST_PORT` (8751); first JSON line of every connection must carry
  `interface\\host\\host.secret` (created by luke_term, icacls: this user only, no inheritance) or it is closed silently.
  Ops: hello, list, start {folder, mode new|resume|fork, session}, send (bracketed paste + Enter, refused at a prompt or
  an unknown screen), answer {id, sig, n} (presses the digit only if the prompt's sig still matches), resize, stop
  (`/exit` at the input box, force after 6 s), forget, screen, shutdown (refused with live sessions unless force),
  attach (snapshot then stream), watch (pushes state). Starts only claude.exe (found beside the npm launcher), args only
  `--resume <uuid>` [`--fork-session`]; extra request fields are ignored (tested: cmdline was claude.exe alone). No channel
  flag, so no warning. `host\\sessions.json` lists what was open; a new host shows those as `lost` with their ids.
  The conversation id is read from `~\\.claude\\sessions\\<pid>.json` for the pty's pid.
- **Screen reading** `luke_screen.classify(lines)`: prompt / working / input / unknown. A prompt is `sure` only with a
  numbered list from 1 with exactly one ❯ line, a footer ("Esc to cancel…") as the last line, and a question above. Card
  data: title, command (between the ╌ rules), detail (tips and their wrapped lines dropped), options, the raw lines, sig.
  Seen for real (2.1.322): Bash permission (4 options; at 75 columns Claude Code itself drew "4. Nou" and dropped "you"
  from option 3 — the card shows the screen as it is, deny matching uses /^no/), Write ("Create file"). Not seen for
  real: trust, resume, plan, AskUserQuestion (trust is in the unit test as a stand-in).
- **Server** `interface\\luke_term.py`: `/term/key` (same-origin only; `PAGE_KEY` new on every start), `/term/state`,
  `/term/since`, `/term/ws`, `POST /term/open|answer|send|close|forget|notify|host`. `check()`: loopback client, Host
  127.0.0.1/localhost:8750, Origin absent or Luke's, `Sec-Fetch-Site` same-origin/none, `X-Luke-Key`; POSTs also need
  `Content-Type: application/json`. The WebSocket needs Luke's Origin (absent is refused) and the key as its first message.
  A watch thread keeps the host's state (`stats_part()` -> `/stats.term.seq`); when the host is lost while it had live
  sessions it is started again at once. In `luke_server.py`: `/term/*` dispatch at the top of do_GET/do_POST (the place
  `/phone/*` routes can follow), `channels_live()` appends hosted sessions (`id "host:<id>"`, `hosted`, `term`) so the
  board, "tell X" and `/session_send` treat them as linked (`session_send` types into them via the host);
  `session_start()` opens in the host when `CONFIG.sessionsHosted` (pywinpty+pyte present, `LUKE_NO_HOST` unset) and
  `_hosted_started()` answers `/session_started` (linked = input/working screen; waiting = a prompt). Falls back to the
  window + channel when the host will not start. `open_session()`: a plan of `fork` that is only "written in the last
  30 s" for a conversation this host just ended is reopened by id (found in testing: close then REOPEN asked for a copy).
- **Page** (`page_block_sessions.js`): `TERM` state; `termSeen` from `pollStats`; tabs (`.ttab` marks: run cyan triangle,
  need amber diamond, idle square, ended dash, fail red cross), rail when folded, cards (`termCards`, `termPress`),
  foot, ended/lost overlay with REOPEN <id>, since strip (`termSince`, `luke.termLook`, 20 s minimum), `termOpen`
  (row click via `makeRow` -> `termRowClick`; `termVoice` GO_RE "go to X"), `termFocus` from `setFocus` (no since line),
  `termVoice` PERM_RE + `TERM.perm` (read-back, then a yes; a yes over his voice is refused and also listed in the barge
  guard), `termDictate` in `holdTranscribe` (not for "Luke, …"; `offerSend` to `host:<id>` under Ask before sending),
  `termAlerts` (needs-you rows + hosted prompts; `/term/notify` once per key only when `!document.hasFocus()`, keys in
  `luke.toasted`, the ones present at load are never notified; title "LUKE (n)" via `window.__termCount`, canvas favicon
  badge, `setAppBadge`), pop-out `ui\\term.html`, splitter (`--conv-w`, `luke.termConvW`), fold (`luke.termFold`).
  `otherField()` ignores xterm's textarea so the talk key works in a tab; keys typed in a tab do not reach Luke's Esc/"/".
- **Notifications** `luke_term.notify()`: PowerShell WinRT toast, silent audio, AUMID `LUKE.Assistant` registered under
  `HKCU\\Software\\Classes\\AppUserModelId` (DisplayName LUKE, icon `ui\\luke.ico`); text passed in the environment; the
  server also refuses a key it has shown before (`_TOASTED`, in memory).
- **Tests** (scratch only: `scratch\\Kestrel Forge`, `scratch\\Heron Pass`, each with `.claude\\settings.local.json`
  `defaultMode: default` because the user's default is auto mode; transcripts removed afterwards): `t_screen.py` 19/19;
  `t_host.py` (host alone: start, send, real Bash prompt, wrong sig refused, allow, file written); `t_security.py` 42/42;
  browser runs with `tests\\pw_setup.js` (Playwright, isolated context; /board stubbed to scratch rows; /term/open,
  /answer, /send, /close and /session_start|send real only for scratch). Measured: row click -> session at its input box
  3.5 s (resumed by id); typed prompt answered 1.5 s; server restart: same claude pid, new page key (old key 403), tab
  reconnected by itself, next answer 1.0 s; permission card 3.1 s after the request, click Yes -> card gone 0.5 s, file
  written; spoken "deny Kestrel Forge's command" -> read-back -> "yes" -> pressed 4 (No), no file; host killed by pid ->
  restarted by the server in 6 s, "My session host restarted…", tab offered REOPEN 100a3556; plant a code word, END
  SESSION (graceful /exit), REOPEN at once -> resume (not a copy) and the answer was the code word; since strip "ran 1
  command · waiting for your next message" and spoken once on "go to Heron Pass"; held talk key with a stand-in
  transcript -> "To Kestrel Forge: … Send it?" -> yes -> typed in, answered 1.5 s; "tell Kestrel Forge …" with nothing
  open -> /session_start opened it in the host (no window) and the message arrived 4.1 s after the yes; one
  notification with `document.hasFocus` stubbed false, title "LUKE (1)", favicon badge, the same key refused on repeat;
  pop-out window typed and answered, closing it reattached the tab; idle over 30 s: host 0.0 % of a core, server 0.73 %.
- **Not tested / known.** Real speech and microphone (stand-in transcripts); a real unfocused Edge window (focus was
  stubbed); the user's real projects (never touched); trust/plan/AskUserQuestion prompts for real; very large
  transcripts; xterm rendering at other DPI; Edge's `--app` window and `setAppBadge` (the favicon badge is what shows).
  If the session host dies, its Claude Code processes die with it (ConPTY closes): conversations are kept and offered
  again by id. The ring replay after a size change can show stale lines until Claude Code repaints. The `opening` line
  "It goes the moment X links" is still worded for windows.
"""
c = c.rstrip("\n") + "\n" + CLAUDE_SECTION
c = c.replace("- `interface\\` — Luke: `luke_server.py` (port 8750: page,",
              "- `interface\\` — Luke: `luke_host.py` (the session host on 8751: the terminals of sessions in his window) + `luke_term.py` + `luke_screen.py`, `luke_server.py` (port 8750: page,", 1)
C.write_text(c, encoding="utf-8")
print("docs updated")
