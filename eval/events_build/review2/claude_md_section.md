
## Review fixes to session events and the voice check (2026-12-14, morning)
Two reviewers examined the two sections above; this is what changed. Patches (in the order applied), tests and originals:
`eval\events_build\review2\` (`patchlib.py`, `patch_installer.py`, `patch_events.py`, `patch_projects.py`, `patch_tune.py`,
`patch_server.py`, `patch_page.py`, `patch_fix1.py`, `patch_readme.py`), `eval\events_build\backups\review2\*.before-review2`.
Tests: `t_review2.py` (82 checks, no Claude call), `t_hook2.py` (102: what the hook puts on the wire, timing, silence),
`t_events.py` (86) and `t_installer.ps1` (40) with the expectations that changed on purpose, `t_real_interactive2.py`
(two real sessions of our own in `scratch`), `t_review2_setup.js` (the Playwright init script). Screenshots `shots\r2-*.png`.
Where this section and the two before it disagree, this one is current.
- **The hook sends almost nothing.** Claude Code hands a hook the whole event (prompt, reply, full tool input). The entry
  no longer forwards it with curl: it runs `interface\luke_hook.py` (`cmd.exe /d /c "C:\Python311\python.exe -I -S -B
  D:\LUKE\interface\luke_hook.py LUKE-session-events/2 http://127.0.0.1:8750/session_event >NUL 2>&1 & exit /b 0"`; the
  Python is the one `server-venv` was made from, read from `pyvenv.cfg`; a path cmd could misread is refused). `reduce()`
  keeps session id, event name, cwd, the transcript's file name, tool name, notification type, agent id, source, reason,
  error type, `luke_bg {agents, other}` and, for a permission request, `luke_wants` = `brief()`: the program's name (plus
  the subcommand for git/npm/docker and the like), a file's name without its folder, a URL's host. Never the prompt, the
  reply, a message, tool input or a command line. Reason: whatever is posted is read by whoever holds port 8750, which is
  Luke only while Luke runs. Measured: 80 ms with a listener (was 38-50 with curl), 328 ms with none, 578 ms against a
  listener that never answers, exit 0 and no output in every case, 226 bytes on the wire for a 3 MB Write request.
  `luke_events` cuts an old-style full event down the same way (`_wants` calls `luke_hook.brief`), so the row and
  `GET /session_events` show "curl …", never the header with the key. Sessions opened under the earlier entries keep
  sending the full event until they are closed. If Python moves, re-run the installer (the hook then fails silently).
- **StopFailure** is hooked (seven entries now): a turn ended by an API error is `stopped` with `failed` (the error type),
  never `fin`; the board shows STALLED at once with "Stopped by the usage limit." (`_STOPPED_BY`).
- **A permission wait must be confirmed.** Claude Code reports the request, never the answer. `sure` is set by its own
  Notification `permission_prompt`, which it sends about six seconds in and only while nobody has answered (docs, and seen:
  a prompt answered after 2 s for a 25 s command produced none; one left alone was confirmed at 5.9 s). `permission_open()`
  believes an unconfirmed request for `PERMISSION_UNSURE_S` = 10 s only (a timer bumps `seq` at 11 s so the page looks
  again). The board has `wait_sure`; the page says the line only then (`PERM_SAY_S` is gone), only from a board read in
  the last 3 s (`staleBoard`), and once per project in two minutes (`permSaid`, `PERM_QUIET_MS`). Known and left: a prompt
  left more than six seconds and then allowed for a long command keeps the PERMISSION row until the command ends.
- **An idle notice cannot end a wait** (`_note`: ignored while the state is `permission` or `asking`).
- **A closed window.** `_session_alive()` in `luke_projects.py` counts Claude Code processes (name `claude*`, or node/bun
  with claude in the command line) whose folder is the project's, looked up at most every 15 s (psutil; names and folders
  only). A wait older than `DEAD_AFTER_S` = 120 s with none is dropped; when it cannot be told the limit is 2 h
  (`PERMISSION_BLIND_MAX_S`), with a process there 12 h. Another conversation's wait in the same folder no longer takes
  the row when the row's own session has reported since and fewer than two processes are open there.
- **Working without a Stop.** `working` keeps RUNNING for 30 minutes only while the transcript is in the middle of a tool
  (`tool_use`/`tool_result` last) or helpers are still writing; or for five minutes when the event is newer than the
  transcript. With finished text or the user's line last, the transcript decides as before (Esc, the usage limit, a Luke
  restart at that moment). Left: interrupted in the middle of a tool still reads RUNNING for up to 30 minutes.
- **Stop with jobs of its own.** Only helpers, workflows, teammates and cloud sessions (`AGENT_TASKS`, the `type` of
  `background_tasks`) count as `bg` (RUNNING for an hour, then DONE, never STALLED). Shells and monitors are `bg_other`:
  the turn is finished (`fin`) unless its last words say it is waiting (`_BACKGROUND`, `waiting_bg`). `session_crons` are
  not counted. A prompt always starts a new piece of work (`work_since`), so a dev server left up no longer stretches `ran_s`.
- **"X has finished." only when he was not watching.** `finished.away` is true once the session's `idle_prompt` has come,
  or for a run that closed within `HEADLESS_END_S` = 5 s of its Stop with a reason other than `prompt_input_exit`, `clear`,
  `logout` (`claude -p`: the `ended` branch now passes `finished` through). The page says it when `away` or when
  `document.hasFocus()` (Luke's own window is in front); otherwise it waits, and gives up quietly after five minutes.
- **He does not speak over the user.** `sayBusy()` includes `hearingYou()`: an open utterance (`vad.utt`), `sttPending`,
  the talk key (`hold.on/opening`), the voice check (`tune.on/open/starting`). Both announcements and the older question
  path use it; nothing is marked as said until it is said.
- **Other.** `clean()` collapses any run of brackets. `_bump_later()` keeps at most `MAX_TIMERS` = 8 timers. `/stats`
  `events` has `received` and `hooks` (Luke's marker is in `~\.claude\settings.json`; only that file, only that marker);
  with hooks installed and nothing received the board shows one line (`evNote`, `#sessNote`). The table is still in memory
  only: a restart of Luke forgets it (not changed).
- **Voice check, analysis** (`luke_tune.py`). The bar goes up only when the room is really noisy (`room_loud`: two false
  turns, or over the bar for a fifth of the sample) and the higher bar loses nothing the current one hears; one stray
  noise is named and left. The wait is lengthened only on repetition (`pick_end`, `MIN_LINES_END` = 8: the first step needs
  two lines cut in two and 15 percent, and must save two; each further step two more). The talk bar is raised only to a
  value the user's own voice over his still passes (`ech["blocked"]` otherwise). "1 false turn". `new_run(keep)` removes
  runs that never reached `result.json`.
- **Voice check, page.** The check ends itself after 60 s at AGAIN / SKIP, 8 minutes in all, or 20 s with no block from
  the microphone (`TUNE.askMs/maxMs/deadMs`, the one-second watch), with a toast. `pagehide` deletes the run with
  `sendBeacon` (the route never looked at the content type); a failed start deletes its folder; the page does not reload
  itself during a check. "redo last line" (`tuneRedo`) re-records the line before. `tuneApply` keeps `S.listenPrev =
  {was, set}`; UNDO on the toast (`showToast(text, level, act)`, 10 s) or "put back what I had" in Settings (`tuneUndo`)
  returns each value the check set and the user has not changed since. The other link ("undo the voice check's settings",
  `listenDefaults`) resets only `TUNE_OWN` (micBar, leadIn, talkBar) and shows only when those differ from the defaults.
  The intro says the lines are only sounds and never the required wording.
- **Not done.** Leaving a misread line out of the cut/split counts on the server (the repetition rule makes one such
  line harmless); replacing the command-shaped lines to read; keeping the event table across a restart; a secret on
  `/session_event` (a local program can still forge an event: the worst it gets is one fixed spoken line per project
  in two minutes). Never tested: a real spoken line, the user's voice, a real helper's permission prompt, a session
  hosted by VS Code or the desktop app, a window killed at a real prompt, Claude Code started as administrator (its
  folder cannot be read, so the 2 h limit applies).
