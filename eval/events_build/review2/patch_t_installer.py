"""Review 2: t_installer.ps1 for seven entries and the filtered command, starting from the settings as they were
before any hooks, plus the upgrade from the earlier (curl) entries."""
import sys
sys.path.insert(0, r"D:\LUKE\eval\events_build\review2")
from patchlib import patch

P = r"D:\LUKE\eval\events_build\t_installer.ps1"
patch(P, [
    ("""$EV = 'SessionStart', 'UserPromptSubmit', 'PermissionRequest', 'Notification', 'Stop', 'SessionEnd'
""",
     """$EV = 'SessionStart', 'UserPromptSubmit', 'PermissionRequest', 'Notification', 'Stop', 'StopFailure', 'SessionEnd'
$pristine = 'D:\\LUKE\\eval\\events_build\\backups\\claude_settings.json.before-events'      # the user's settings before Luke's hooks existed
$oldInst = 'D:\\LUKE\\eval\\events_build\\backups\\review2\\install_session_events.ps1.before-review2'
"""),
    ("""Copy-Item -LiteralPath $real -Destination $f
$orig = B64 $f""",
     """Copy-Item -LiteralPath $pristine -Destination $f
$orig = B64 $f"""),
    ("""Check 'all six events have exactly one Luke entry' ((Count-Lukes $f) -eq 6 -and @($EV | Where-Object { @($after.hooks.$_).Count -eq 1 }).Count -eq 6) (Count-Lukes $f)""",
     """Check 'all seven events have exactly one Luke entry' ((Count-Lukes $f) -eq 7 -and @($EV | Where-Object { @($after.hooks.$_).Count -eq 1 }).Count -eq 7) (Count-Lukes $f)"""),
    ("""Check 'the entry: a direct command (cmd.exe + curl.exe), in the background, 2 s limit' ($h.type -eq 'command' -and $h.command -match 'cmd\\.exe$' -and $h.args[0] -eq '/d' -and $h.args[1] -eq '/c' -and $h.args[2] -match 'curl\\.exe -s -m 1 ' -and $h.args[2] -match 'exit /b 0$' -and $h.async -eq $true -and $h.timeout -eq 2)""",
     """Check 'the entry: a direct command (cmd.exe + Luke''s own filter, no curl), in the background, 2 s limit' ($h.type -eq 'command' -and $h.command -match 'cmd\\.exe$' -and $h.args[0] -eq '/d' -and $h.args[1] -eq '/c' -and $h.args[2] -match '^\\S+python\\.exe -I -S -B D:\\\\LUKE\\\\interface\\\\luke_hook\\.py LUKE-session-events/2 http://127\\.0\\.0\\.1:8750/session_event >NUL 2>&1 & exit /b 0$' -and $h.args[2] -notmatch 'curl' -and $h.async -eq $true -and $h.timeout -eq 2)"""),
    ("""Check 'a second -Remove changes nothing' ((B64 $f) -eq $orig -and $r.Out -match "Nothing of Luke") $r.Out
""",
     """Check 'a second -Remove changes nothing' ((B64 $f) -eq $orig -and $r.Out -match "Nothing of Luke") $r.Out

"== 1b. upgrade: settings that hold the earlier entries (curl, six events) =="
$f = Join-Path $work 'upgrade.json'
Copy-Item -LiteralPath $pristine -Destination $f
$ErrorActionPreference = 'Continue'
$null = & powershell -NoProfile -ExecutionPolicy Bypass -File $oldInst -SettingsPath $f 2>&1 | Out-String
$ErrorActionPreference = 'Stop'
$t = [IO.File]::ReadAllText($f)
Check 'the earlier installer wrote six curl entries' ((Count-Lukes $f) -eq 6 -and $t -match 'curl\\.exe' -and $t -notmatch 'luke_hook') (Count-Lukes $f)
$r = Run $f @()
$t = [IO.File]::ReadAllText($f)
$after = Parse $f
Check 'the new installer replaces them: seven entries, the filter, no curl left' ($r.Code -eq 0 -and (Count-Lukes $f) -eq 7 -and $t -notmatch 'curl' -and $t -notmatch 'LUKE-session-events/1' -and @($EV | Where-Object { @($after.hooks.$_).Count -eq 1 }).Count -eq 7) $r.Out
$keep = $true
$was = Parse $pristine
foreach ($p in $was.PSObject.Properties) { if (($p.Value | ConvertTo-Json -Depth 30 -Compress) -ne ($after.($p.Name) | ConvertTo-Json -Depth 30 -Compress)) { $keep = $false; "   differs: $($p.Name)" } }
Check '... every other setting has the same value' ($keep -and @($after.PSObject.Properties).Count -eq @($was.PSObject.Properties).Count + 1)
$r = Run $f @('-Remove')
Check '... and -Remove gives back the settings as they were before any hooks, byte for byte' ((B64 $f) -eq (B64 $pristine)) $r.Out
"""),
    ("""(Count-Lukes $f) -eq 6 -and (Parse $f).hooks.Stop[0].hooks[0].command -eq 'x') $r.Out""",
     """(Count-Lukes $f) -eq 7 -and (Parse $f).hooks.Stop[0].hooks[0].command -eq 'x') $r.Out"""),
    ("""($r.Code -eq 0 -and (Count-Lukes $f) -eq 6 -and $null -ne (Parse $f).hooks.Stop) $r.Out""",
     """($r.Code -eq 0 -and (Count-Lukes $f) -eq 7 -and $null -ne (Parse $f).hooks.Stop) $r.Out"""),
    ("""@((Parse $f).PSObject.Properties).Count -eq 1 -and (Count-Lukes $f) -eq 6) $r.Out""",
     """@((Parse $f).PSObject.Properties).Count -eq 1 -and (Count-Lukes $f) -eq 7) $r.Out"""),
])
