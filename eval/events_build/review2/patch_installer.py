"""Review 2: the hook no longer forwards the whole event with curl. It runs interface\\luke_hook.py, which cuts the
event down to the few fields Luke uses before anything is sent. StopFailure is added (a turn ended by an API error)."""
import sys
sys.path.insert(0, r"D:\LUKE\eval\events_build\review2")
from patchlib import patch

P = r"D:\LUKE\interface\install_session_events.ps1"
patch(P, [
    ("""# What it adds: under "hooks" in  %USERPROFILE%\\.claude\\settings.json , one entry for each of SessionStart,
# UserPromptSubmit, PermissionRequest, Notification, Stop and SessionEnd. Each entry runs one small command that
# hands the event to Luke on this PC (127.0.0.1:8750) and nothing else. The command prints nothing, always reports
# success, gives up after one second, and is silent when Luke is not running; all but the last run in the
# background, so a session never waits for it. It cannot answer a permission prompt and does not try.
# Luke's entries are recognised by the words LUKE-session-events in their command.
""",
     """# What it adds: under "hooks" in  %USERPROFILE%\\.claude\\settings.json , one entry for each of SessionStart,
# UserPromptSubmit, PermissionRequest, Notification, Stop, StopFailure and SessionEnd. Each entry runs one small
# command: Luke's own  interface\\luke_hook.py . Claude Code hands a hook the whole event (what you typed, what the
# session answered, the full input of a tool). luke_hook.py cuts that down first and posts only this to
# 127.0.0.1:8750 on this PC: the session's id, the event's name, the folder, the transcript's file name, the tool's
# name, the kind of notice, and for a permission request the program's name or the file's name. What you typed, the
# reply, command lines and file contents are never sent. Whatever is posted is read by whichever program holds
# port 8750, which is Luke only while Luke is running; that is why so little is posted.
# The command prints nothing, always reports success, gives up after about a second, and sends into nothing when
# Luke is not running; all but the last run in the background, so a session never waits for it. It cannot answer
# a permission prompt and does not try.
# Luke's entries are recognised by the words LUKE-session-events in their command.
"""),
    ("""$EVENTS = 'SessionStart', 'UserPromptSubmit', 'PermissionRequest', 'Notification', 'Stop', 'SessionEnd'
""",
     """$EVENTS = 'SessionStart', 'UserPromptSubmit', 'PermissionRequest', 'Notification', 'Stop', 'StopFailure', 'SessionEnd'
"""),
    ("""# cmd.exe and curl.exe both come with Windows. cmd is there only so that the result is "success" whatever happens.
$sys = Join-Path $env:SystemRoot 'System32'
$cmdExe = Join-Path $sys 'cmd.exe'
$curlExe = Join-Path $sys 'curl.exe'
if (-not (Test-Path -LiteralPath $cmdExe) -or -not (Test-Path -LiteralPath $curlExe)) {
  throw "cmd.exe or curl.exe was not found in $sys. Nothing was changed."
}
if ($curlExe -match '[\\s&|<>^%"()]') { $curlExe = 'curl.exe' }       # an odd Windows folder: let cmd find it
$line = "$curlExe -s -m 1 --connect-timeout 0.25 -o NUL -A $MARK/1 -H Content-Type:application/json -H Expect: " +
        "--data-binary @- http://127.0.0.1:$Port$ROUTE >NUL 2>&1 & exit /b 0"
""",
     """# cmd.exe comes with Windows and is there only so that the result is "success" whatever happens. The work is done by
# luke_hook.py beside this script, run by the Python that Luke's own server runs on (the one its venv was made
# from: it starts faster than the venv's launcher). It reads the event, keeps the few plain fields Luke uses and
# posts those; the rest never leaves the process. -I -S -B: no environment, no site packages, nothing written.
$sys = Join-Path $env:SystemRoot 'System32'
$cmdExe = Join-Path $sys 'cmd.exe'
if (-not (Test-Path -LiteralPath $cmdExe)) { throw "cmd.exe was not found in $sys. Nothing was changed." }
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$hookPy = Join-Path $here 'luke_hook.py'
$python = $null
$cfg = Join-Path (Join-Path $here 'server-venv') 'pyvenv.cfg'
if (Test-Path -LiteralPath $cfg) {
  foreach ($l in [IO.File]::ReadAllLines($cfg)) {
    if ($l -match '^\\s*home\\s*=\\s*(.+?)\\s*$') { $cand = Join-Path $Matches[1] 'python.exe'; if (Test-Path -LiteralPath $cand) { $python = $cand } }
  }
}
if (-not $python) { $cand = Join-Path (Join-Path (Join-Path $here 'server-venv') 'Scripts') 'python.exe'; if (Test-Path -LiteralPath $cand) { $python = $cand } }
if (-not $Remove) {
  if (-not (Test-Path -LiteralPath $hookPy)) { throw "luke_hook.py was not found beside this script. Nothing was changed." }
  if (-not $python) { throw "The Python that Luke runs on (interface\\server-venv) was not found. Nothing was changed." }
  # The command line goes through cmd.exe unquoted: a path it could misread is refused rather than guessed at.
  foreach ($p in $python, $hookPy) {
    if ($p -match '[\\s&|<>^%"()!;,=]') { throw "The path '$p' has a space or a character the hook command cannot carry. Nothing was changed." }
  }
}
$line = "$python -I -S -B $hookPy $MARK/2 http://127.0.0.1:$Port$ROUTE >NUL 2>&1 & exit /b 0"
"""),
])
