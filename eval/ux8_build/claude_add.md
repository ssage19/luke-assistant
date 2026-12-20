
## Luke presses the channel Enter; eight UX items (2026-12-14, near midnight)
Where this section and earlier ones disagree, this one is current (it replaces "The one key press left" and "the
window takes the keyboard"). Files: `eval\ux8_build\` (`patch_server_enter.py`, `patch_page_ux8.py` + `page_block_ux8.js`,
`patch_prompt_ux8.py`, `build_page.sh` = the hands-free chain then ux8, `install` copies it in; `backups\*.before-ux8`;
`orig_json\`; tests in `tests\` and `shots\`; screenshots `shots\*.png`).
- **The Enter (user's approval, 2026-12-14).** `interface\luke_console.py` (stdlib only, run by the server with the base
  Python, `DETACHED_PROCESS`, never inside the server: closing that console would kill the attached process).
  `watch <shell pid> <creation time>`: refuses a pid whose creation time differs (reuse) or that is not PowerShell;
  every 0.4 s AttachConsole, read the visible screen (ReadConsoleOutputCharacterW), FreeConsole; `classify()` gives
  `warning` only when the bottom of the screen is exactly the warning (head, the fixed paragraph in any wrapping,
  `Channels: server:luke` and nothing else, `❯ 1. I am using this for local development` selected, `2. Exit`, the
  footer as the last line, nothing after the options) and Claude Code is attached to that console; it re-reads 0.4 s
  later and only then writes VK_RETURN down/up into that console's CONIN$ (WriteConsoleInputW). At most one press per
  window, then it stops. Anything else (`other`) is never answered; after ~3 s of it the window is shown for him.
  Server: `_watch_console()` after each Popen in `session_start` (`_STARTS[tag]` gains `created`, `enter`, `screen`),
  log lines in the server log and `logs\channel_enter.log`; `/session_started` has `auto_enter`, `screen`, `entered`;
  `CONFIG.channelEnter`; off with env `LUKE_NO_CHANNEL_ENTER=1`.
- **Focus.** The window is started with `STARTUPINFO` `SW_SHOWMINNOACTIVE` (7): minimised, not activated; Windows then
  keeps it in the classic conhost instead of handing it to Windows Terminal (seen: with SW_SHOWNOACTIVATE or none it
  went to WT). After the press (or on another prompt, or after 150 s) the helper restores it with `SW_SHOWNOACTIVATE`
  and `SetWindowPos` just below the foreground window. Measured: foreground window unchanged in both real runs. Not
  reproduced: the original theft needs the launching process to hold foreground rights, which a test cannot get
  without injecting a global key; the guarantee rests on the two no-activate flags.
- **Tests.** `tests\t_classify.py` 15/15 (real saved screens and altered copies); `tests\t_helper_fake.py` 18/18 (stand-in
  prompts from `fake_prompt.js` in console windows of its own: press only at the warning, the key reached that console
  and not a decoy showing the same warning, refused on a wrong creation time, no key for option 2 selected / resume /
  trust, window shown); `tests\t_enter_real.py` (real `/session_start` in `scratch\Wren Mill`: pressed 3.9 s after
  open, cleared, linked at 9.3 s, window iconic until the press, foreground unchanged). End to end through the page:
  "start a session in …\Wren Mill and tell it to reply with just the word ready" → yes → sent 1 s → "Wren Mill has
  answered." 5 s → "what did it say?" answered from the transcript ("ready"). Window closed by pid, transcripts removed.
- **Page (`patch_page_ux8.py`, block before `boot()`).** (1) `runActions` rewritten: a gated open with a claim or no text
  asks "I spoke too soon: nothing is open yet. Open X?" (`startCommand` `opt.lead`); other gated verbs become
  `pendingDo` questions (`askDo`, `doNow`, `DO_ASK`); `claimKind` catches mode/sleep/remember/voice/clear claims;
  a third action says "I did the first two of those and left the rest."; a failed note is said, not a toast; ACKS no
  longer say "Consider it done". (2) `watchReply`/`checkReplied` after each board read: "X has answered." once
  (marks `finSeen`, silent when the row is NEEDS YOU); `WHAT_SAID_RE` + `refTarget`/`replyBlock` → `/session_detail`
  now returns `reply` (last assistant text, 700 head + 1600 tail). (3) In `localCommand`'s pendingSend: `READBACK_RE`,
  `amendOf` (AMEND_RE/AMEND2_RE), `ADD_RE`, a continuation within 9 s, else `parkSend` (2 min, re-offered by
  `parkedTick` after 1.8 s of quiet, or 20 s after he asked something). Long messages are spoken short (`sendSpoken`,
  `localReply(…, spokenAs)`). (4) `focusP` (`setFocus`, `noteFocus` in `send`, `FOCUS_RE`, `FOCUS_OFF_RE`, `TELL_IT_RE`
  always asks, 15 min idle, `#focusTag`, `.prow.focus`, a line in `liveContext`). (5) `compose` (`DICTATE_RE`, tell with
  no message, `VAD.endBlocks` 78 while composing, `open` in `transcribeUtterance`, `DONE_RE`, `DONE_TAIL_RE`,
  `SCRATCH_RE`, `COMPOSE_CANCEL_RE`, idle 6 s; `pendingFor` "Who is that for?"); `tellStart` + `TELL_MORE_MS` 1.5 s with
  `holdHalf`. (6) `CARRY_RE`, `VOICE_OFF_RE`/`VOICE_ON_RE`, `CLEAR_RE` (asks), verbs `voice`/`clear`/`carry_on` in
  `DO_GATE` and `system_prompt.md`, `alertsCtx()` in the live context, the pickup warning is said once quiet (never only
  the bell). (7) `#statusLine` (the `.hint` div) from `statusNow()` every 400 ms; `plate()` shows WAITING FOR YOUR YES /
  TAKING THIS DOWN (`.dot.wait`) when idle; keys in Settings `#keysSet`; chips hidden; "Listening"; no "say …" wording.
  (8) `boardDense` (5+ rows) → `.prow.compact` one-line rows except NEEDS YOU, the open row and (above 980 px) the focus
  row; at ≤980 px the desk is 40vh and closed rows drop their purpose line. Also: "busy in a window I can't reach" is
  gone (always "open in a window…"); the waiting line is not said while he is about to press, and says "has a Claude
  Code prompt open that needs you there" when the screen is something else.
- **Page tests** (Playwright, isolated context, stubs before navigation, BroadcastChannel removed so no other Luke window
  goes to standby): `shots\t_logic.js` 49 of 51 (the two misses were timing of the check, re-checked by hand and right),
  plus voice-path checks with a stand-in `whisper`: a tell held 1.6 s and joined with its second half; dictation pieces
  taken without his name. Measured board: 1280x720 all 7 rows visible (106, 104, then 30 px each), machine card at y=590;
  900x700 5 of 7 fully visible in a 280 px desk (was 1).
- **Not done / not tested.** Real speech and a real microphone; the user's own projects; a real trust or resume prompt
  (only stand-ins); the hover/expand of compact rows (click only); folding old rows into "N more"; the audit's ideas
  9-12 (log density, cold start, long-day trimming, window placement).
