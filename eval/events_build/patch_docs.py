"""Adds the session-events sections to interface\\README.md and D:\\LUKE\\CLAUDE.md. Run once."""
import sys
from pathlib import Path

README = Path(r"D:\LUKE\interface\README.md")
CLAUDE = Path(r"D:\LUKE\CLAUDE.md")

# ---------------------------------------------------------------- README (CRLF)
s = README.read_bytes().decode("utf-8")
if "install_session_events" in s:
    sys.exit("README already patched")
assert s.count("\r\n") == s.count("\n")
s = s.replace("\r\n", "\n")

section = '''### Sessions that tell Luke what they are doing (installed 2026-12-14)

`install_session_events.ps1` adds six small entries ("hooks") to your Claude Code settings
(`%USERPROFILE%\\.claude\\settings.json`). From then on every Claude Code session you start tells Luke, the moment it
happens, that it has started, taken your message, is waiting for your permission, has finished its turn, or has been
closed. The board shows that at once and marks the row LIVE.

- **Waiting for your permission.** A session sitting at a permission prompt used to look as if it were working and
  then as if it had stalled. Now its row says PERMISSION, with one plain line ("It is waiting for your permission to
  run a command in its window.") and, under it, what it wants to run or change. If the prompt is still unanswered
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
- **Remove:** `powershell -ExecutionPolicy Bypass -File D:\\LUKE\\interface\\install_session_events.ps1 -Remove`
  takes out Luke's entries and nothing else. Every install or removal first saves the settings file beside itself as
  `settings.json.luke-backup-<date-time>`. `-WhatIf` shows what would change without changing it.
- **Limits.** Once you have given a permission, the row goes back to RUNNING only when the tool has finished (Claude
  Code reports the request, not the answer), so a long command you approved shows PERMISSION until it ends. A session
  whose window was killed without closing properly can stay as it was for up to half an hour (working) or twelve
  hours (a permission wait). A brand-new session appears on the board with its first message, as before.

'''
anchor = "## Layout of the LUKE folder\n"
assert s.count(anchor) == 1
s = s.replace(anchor, section + anchor)

row = "| `luke.ps1`, `stop_luke.ps1` |"
assert s.count(row) == 1
s = s.replace(row, "| `install_session_events.ps1`, `luke_events.py` | Adds or removes the entries in your Claude Code settings that let sessions report to Luke; "
                   "what he keeps of those reports (in memory only). `GET /session_events` shows it. |\n" + row)
old = "| Sessions | Lists only active Claude Code sessions, by what was last asked. Click one for a status summary. He speaks up when one goes quiet. |"
assert s.count(old) == 1
s = s.replace(old, old + "\n| Permission prompts | A session waiting for your permission shows as PERMISSION on the board at once, and he says so in one line. "
                         "You give the permission in that session's window; he cannot. See \"Sessions that tell Luke what they are doing\". |")
README.write_bytes(s.replace("\n", "\r\n").encode("utf-8"))
print("patched", README)

# ---------------------------------------------------------------- CLAUDE.md (mixed line ends: append in CRLF, as its newest sections are)
b = CLAUDE.read_bytes()
if b"install_session_events" in b:
    sys.exit("CLAUDE.md already patched")
add = '''
## Session events: the board hears from the session itself (2026-12-14)
Tests, patches, originals, logs and screenshots: `eval\\events_build\\` (`t_events.py` 86 checks, no Claude call; `t_installer.ps1`
36 checks on copies; `t_hook_cmd.py` runs the installed command by hand; `t_real_interactive.py` drives one real interactive
session of its own through a pseudo-terminal; `capture_server.py` records what Claude Code really sends; `restart_luke.ps1`).
- **Hooks.** `interface\\install_session_events.ps1` adds one entry each for SessionStart, UserPromptSubmit, PermissionRequest,
  Notification (matcher `permission_prompt|idle_prompt|elicitation_dialog|elicitation_url_dialog|agent_needs_input`), Stop and
  SessionEnd to `~\\.claude\\settings.json`. No tool-call event is hooked: PostToolUse would say nothing the transcript's own
  write does not, and nothing reports "permission given". `Interrupt` needs Claude Code 2.1.335 (installed: 2.1.322), so it is
  not used. The entry is exec form (`command` = `C:\\Windows\\System32\\cmd.exe`, `args` = `/d /c "<curl.exe ...> >NUL 2>&1 & exit /b 0"`),
  `async: true` (SessionEnd is not async: an async hook is killed at teardown; it has `timeout: 1`). curl: `-s -m 1
  --connect-timeout 0.25 -o NUL -A LUKE-session-events/1 -H Expect: --data-binary @-`. The `LUKE-session-events` words are how
  the installer recognises its own entries. Measured: 38–50 ms with Luke up, 311 ms with Luke down, exit 0 and no output both
  ways (curl alone 20 ms but exits 28 when Luke is down; Git Bash 79 ms; PowerShell 734 ms).
- **Installer.** Edits the settings as text at the places its entries go (its own small JSON scanner), so nothing else in
  the file moves; refuses anything it cannot read as JSON; proves before writing that taking its entries out again gives the
  settings back; backs the file up beside itself; `-Remove`, `-WhatIf`, `-Print`, `-SettingsPath`, `-Port`. An empty hook
  list left behind by `-Remove` is dropped (the only case where the bytes are not the original's).
- **Server.** `luke_events.py`: `POST /session_event` (loopback, Host checked, any `Origin` refused, always an empty 204; a
  body over 2 MB is searched for its first plain fields instead of parsed), a table in memory by session id
  (`started | working | permission | asking | idle | stopped | ended`), `GET /session_events` to look at it, and
  `"events": {seq}` in `/stats`. `seq` moves only when a session's state changes. Ignored: anything whose cwd is
  `interface\\claude_work` (Luke's own Claude processes; with `--safe-mode` they fire no hooks anyway), anything with an
  `agent_id` except a PermissionRequest, compaction, other notices. Kept: state, times, folder, tool name, one clipped line
  of the command or path. Never kept: the prompt, the reply, file contents. Strings are clipped and defused (`clean()`).
- **Board.** `merge_event()` in `luke_projects.py`: an event newer than the transcript wins, an older one changes nothing.
  Entries gain `live`, `wait` (`permission` | `window` | ""), `wants`, `wait_s`, `finished {id, ran_s, age_s}`. A permission
  wait is over when the transcript of whoever asked (the session, or the helper named by `agent_id`) has moved on, when
  SessionEnd arrives, or after 12 hours. `working` keeps a silent session RUNNING for 30 minutes (`WORKING_MAX_S`). With no
  event for a session, or `luke_events` missing, an entry is field for field what it was (tested).
- **Page.** `evSeen()` in `pollStats` reads the board again when `events.seq` moves (no new connection). `fillRow`: label
  PERMISSION, `.plive`, `.pwant`. `rowActions` gives no ANSWER when `wait` is set. `checkNeedsYou`: a wait is said in one
  line (`waitLine`) once it is 8 s old (`PERM_SAY_S`: the user may be at that window), keyed by `ask_id` (one per wait),
  with no ANSWER row and no `holdAnswer`. `checkFinished`: "X has finished." once per `finished.id`, only with `S.watch`,
  `ran_s` >= 180, and not for anything already finished when the window first looked or more than five minutes ago.
- **Seen for real** (Claude Code 2.1.322, scratch folder `eval\\events_build\\scratch`): `claude -p` sent SessionStart,
  UserPromptSubmit, PermissionRequest (Write), Stop, SessionEnd; an interactive session also sent Notification
  `permission_prompt` ("Claude needs your permission", 5.5 s after the request) and `idle_prompt` ("Claude is waiting for
  your input", 60 s after Stop), and SessionEnd `prompt_input_exit`. Luke's board showed PERMISSION 1 s after the prompt
  appeared and DONE 0.1 s after the turn ended. The hooks left no line in the session's own display (the user's settings
  have `verbose: true`); only the spinner named them for a moment.
- **Not tested.** A real spoken line (speech was off in the test profile); sessions that were open when the hooks were
  installed; a real helper (subagent) asking for permission, a real elicitation form, a session killed without SessionEnd;
  VS Code or desktop sessions; Luke's row for a long command after permission was given (known: it stays PERMISSION until
  the command ends).
'''
CLAUDE.write_bytes(b.rstrip(b"\r\n") + b"\r\n" + add.replace("\n", "\r\n").encode("utf-8"))
print("patched", CLAUDE)
