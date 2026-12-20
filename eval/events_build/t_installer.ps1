# Tests interface\install_session_events.ps1 against COPIES of settings files (never the real one).
#   powershell -NoProfile -ExecutionPolicy Bypass -File t_installer.ps1
$ErrorActionPreference = 'Stop'
$inst = 'D:\LUKE\interface\install_session_events.ps1'
$work = 'D:\LUKE\eval\events_build\work\installer'
if (Test-Path $work) { Remove-Item -Recurse -Force $work }
[void](New-Item -ItemType Directory -Force $work)
$real = Join-Path $env:USERPROFILE '.claude\settings.json'
$realBefore = [Convert]::ToBase64String([IO.File]::ReadAllBytes($real))
$script:pass = 0; $script:fail = 0
function Check([string]$name, [bool]$ok, $evidence = '') {
  if ($ok) { $script:pass++; "PASS  $name" } else { $script:fail++; "FAIL  $name   [$evidence]" }
}
function B64([string]$p) { return [Convert]::ToBase64String([IO.File]::ReadAllBytes($p)) }
function Run([string]$file, [string[]]$more) {
  $ErrorActionPreference = 'Continue'
  $out = & powershell -NoProfile -ExecutionPolicy Bypass -File $inst -SettingsPath $file @more 2>&1 | Out-String
  return @{ Out = $out; Code = $LASTEXITCODE }
}
function Parse([string]$p) { return (Get-Content -Raw -LiteralPath $p -Encoding UTF8 | ConvertFrom-Json) }
function Write-Text([string]$p, [string]$t, [bool]$bom = $false) { [IO.File]::WriteAllBytes($p, (New-Object Text.UTF8Encoding($bom)).GetPreamble() + (New-Object Text.UTF8Encoding($false)).GetBytes($t)) }
function Count-Lukes([string]$p) { return ([regex]::Matches([IO.File]::ReadAllText($p), 'LUKE-session-events')).Count }
function Backups([string]$p) { return @(Get-ChildItem -LiteralPath (Split-Path -Parent $p) -Filter ((Split-Path -Leaf $p) + '.luke-backup-*')).Count }
$EV = 'SessionStart', 'UserPromptSubmit', 'PermissionRequest', 'Notification', 'Stop', 'StopFailure', 'SessionEnd'
$pristine = 'D:\LUKE\eval\events_build\backups\claude_settings.json.before-events'      # the user's settings before Luke's hooks existed
$oldInst = 'D:\LUKE\eval\events_build\backups\review2\install_session_events.ps1.before-review2'

"== 1. a copy of the real settings file (no hooks of its own) =="
$f = Join-Path $work 'real_copy.json'
Copy-Item -LiteralPath $pristine -Destination $f
$orig = B64 $f
$before = Parse $f
$r = Run $f @('-WhatIf')
Check '-WhatIf changes nothing' ((B64 $f) -eq $orig -and (Backups $f) -eq 0) $r.Out
$r = Run $f @()
$after = Parse $f
Check 'install: exit 0, the file parses as JSON' ($r.Code -eq 0 -and $null -ne $after) $r.Out
Check 'it says sessions already open may need restarting, and how to remove' ($r.Out -match 'already open' -and $r.Out -match '-Remove') $r.Out
Check 'all seven events have exactly one Luke entry' ((Count-Lukes $f) -eq 7 -and @($EV | Where-Object { @($after.hooks.$_).Count -eq 1 }).Count -eq 7) (Count-Lukes $f)
$keep = $true
foreach ($p in $before.PSObject.Properties) { if (($p.Value | ConvertTo-Json -Depth 30 -Compress) -ne ($after.($p.Name) | ConvertTo-Json -Depth 30 -Compress)) { $keep = $false; "   differs: $($p.Name)" } }
Check 'every existing setting has the same value' ($keep -and @($after.PSObject.Properties).Count -eq @($before.PSObject.Properties).Count + 1)
$h = $after.hooks.Stop[0].hooks[0]
Check 'the entry: a direct command (cmd.exe + Luke''s own filter, no curl), in the background, 2 s limit' ($h.type -eq 'command' -and $h.command -match 'cmd\.exe$' -and $h.args[0] -eq '/d' -and $h.args[1] -eq '/c' -and $h.args[2] -match '^\S+python\.exe -I -S -B D:\\LUKE\\interface\\luke_hook\.py LUKE-session-events/2 http://127\.0\.0\.1:8750/session_event >NUL 2>&1 & exit /b 0$' -and $h.args[2] -notmatch 'curl' -and $h.async -eq $true -and $h.timeout -eq 2) ($h | ConvertTo-Json -Compress)
$h = $after.hooks.SessionEnd[0].hooks[0]
Check 'SessionEnd is not left running in the background and has a 1 s limit' ($null -eq $h.PSObject.Properties['async'] -and $h.timeout -eq 1) ($h | ConvertTo-Json -Compress)
Check 'Notification is limited to the notices that mean "waiting"' ($after.hooks.Notification[0].matcher -eq 'permission_prompt|idle_prompt|elicitation_dialog|elicitation_url_dialog|agent_needs_input')
Check 'no tool-call event is hooked' ($null -eq $after.hooks.PSObject.Properties['PreToolUse'] -and $null -eq $after.hooks.PSObject.Properties['PostToolUse'])
Check 'one backup was made, byte for byte the original' ((Backups $f) -eq 1 -and (B64 (Get-ChildItem -LiteralPath $work -Filter 'real_copy.json.luke-backup-*')[0].FullName) -eq $orig)
$inst1 = B64 $f
$r = Run $f @()
Check 'a second install changes nothing (same bytes, no new backup)' ((B64 $f) -eq $inst1 -and (Backups $f) -eq 1 -and $r.Out -match 'already installed') $r.Out
$r = Run $f @('-Remove')
Check '-Remove gives back the original file, byte for byte' ((B64 $f) -eq $orig) $r.Out
$r = Run $f @('-Remove')
Check 'a second -Remove changes nothing' ((B64 $f) -eq $orig -and $r.Out -match "Nothing of Luke") $r.Out

"== 1b. upgrade: settings that hold the earlier entries (curl, six events) =="
$f = Join-Path $work 'upgrade.json'
Copy-Item -LiteralPath $pristine -Destination $f
$ErrorActionPreference = 'Continue'
$oldPs1 = Join-Path $work 'old_installer.ps1'; Copy-Item -LiteralPath $oldInst -Destination $oldPs1      # -File needs the .ps1 name
$null = & powershell -NoProfile -ExecutionPolicy Bypass -File $oldPs1 -SettingsPath $f 2>&1 | Out-String
$ErrorActionPreference = 'Stop'
$t = [IO.File]::ReadAllText($f)
Check 'the earlier installer wrote six curl entries' ((Count-Lukes $f) -eq 6 -and $t -match 'curl\.exe' -and $t -notmatch 'luke_hook') (Count-Lukes $f)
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

"== 2. a file that already has hooks of its own =="
$own = @'
{
  "model": "opus",
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          { "type": "command", "command": "echo \"mine [ { } ]\" >> C:\\temp\\x.log" }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          { "type": "command", "command": "my-stop.cmd", "timeout": 5 }
        ]
      }
    ],
    "Notification": []
  },
  "permissions": { "allow": ["Bash(git status)", "Read(//c/**)"] },
  "note": "braces } ] and \"quotes\" , in a string"
}
'@
$f = Join-Path $work 'own_hooks.json'
Write-Text $f ($own -replace "`r`n", "`n")
$orig = B64 $f; $before = Parse $f
$r = Run $f @()
$after = Parse $f
Check 'install beside existing hooks: exit 0, parses' ($r.Code -eq 0 -and $null -ne $after) $r.Out
Check 'the user''s PreToolUse hook is untouched' (($after.hooks.PreToolUse | ConvertTo-Json -Depth 20 -Compress) -eq ($before.hooks.PreToolUse | ConvertTo-Json -Depth 20 -Compress))
Check 'the user''s Stop hook is still first, Luke''s is added after it' (@($after.hooks.Stop).Count -eq 2 -and $after.hooks.Stop[0].hooks[0].command -eq 'my-stop.cmd' -and $after.hooks.Stop[0].hooks[0].timeout -eq 5 -and $after.hooks.Stop[1].hooks[0].args[2] -match 'LUKE-session-events')
Check 'the other settings are the same' ($after.model -eq 'opus' -and $after.note -eq $before.note -and ($after.permissions | ConvertTo-Json -Compress) -eq ($before.permissions | ConvertTo-Json -Compress))
$text = [IO.File]::ReadAllText($f)
Check 'the text outside Luke''s entries is unchanged (the file is not re-formatted)' ($text.Contains('          { "type": "command", "command": "echo \"mine [ { } ]\" >> C:\\temp\\x.log" }') -and $text.Contains('  "permissions": { "allow": ["Bash(git status)", "Read(//c/**)"] },') -and -not $text.Contains("`r"))
$inst1 = B64 $f
$r = Run $f @()
Check 'idempotent' ((B64 $f) -eq $inst1) $r.Out
$r = Run $f @('-Remove')
$back = Parse $f
Check '-Remove: the user''s hooks and settings are all there, none of Luke''s' ((Count-Lukes $f) -eq 0 -and ($back.hooks.PreToolUse | ConvertTo-Json -Depth 20 -Compress) -eq ($before.hooks.PreToolUse | ConvertTo-Json -Depth 20 -Compress) -and ($back.hooks.Stop | ConvertTo-Json -Depth 20 -Compress) -eq ($before.hooks.Stop | ConvertTo-Json -Depth 20 -Compress) -and $back.note -eq $before.note)
$same = ((B64 $f) -eq $orig)
$equiv = (($back | ConvertTo-Json -Depth 30 -Compress) -eq ($before | ConvertTo-Json -Depth 30 -Compress))
Check "-Remove: byte for byte the original ($same) or the same JSON apart from the empty Notification list ($equiv)" ($same -or $equiv -or ($null -eq $back.hooks.PSObject.Properties['Notification'] -and @($before.hooks.Notification).Count -eq 0))

"== 3. Luke's entry inside a group that also holds a hook of the user's =="
$f = Join-Path $work 'shared_group.json'
Copy-Item -LiteralPath (Join-Path $work 'real_copy.json') -Destination $f
[void](Run $f @())
$t = [IO.File]::ReadAllText($f)
$i = $t.IndexOf('"Stop"'); $j = $t.IndexOf('"hooks": [', $i) + '"hooks": ['.Length
$t = $t.Insert($j, ' { "type": "command", "command": "user-added.cmd" },')
Write-Text $f $t
[void](Parse $f)
$r = Run $f @('-Remove')
$back = Parse $f
Check 'only Luke''s hook is taken out of a shared group; the user''s stays' ((Count-Lukes $f) -eq 0 -and $back.hooks.Stop[0].hooks[0].command -eq 'user-added.cmd' -and @($back.hooks.PSObject.Properties).Count -eq 1) $r.Out

"== 4. odd files =="
$f = Join-Path $work 'crlf_bom_tabs.json'
Write-Text $f "{`r`n`t`"model`": `"opus`",`r`n`t`"hooks`": {`r`n`t`t`"Stop`": [`r`n`t`t`t{ `"hooks`": [ { `"type`": `"command`", `"command`": `"x`" } ] }`r`n`t`t]`r`n`t}`r`n}`r`n" $true
$orig = B64 $f
$r = Run $f @()
$b = [IO.File]::ReadAllBytes($f); $t = [IO.File]::ReadAllText($f)
Check 'CRLF, tabs and a byte order mark are kept' ($r.Code -eq 0 -and $b[0] -eq 0xEF -and $b[1] -eq 0xBB -and -not ($t -replace "`r`n", '').Contains("`n") -and $t.Contains("`t`t`t{`r`n`t`t`t`t`"hooks`": [") -and $null -ne (Parse $f)) $r.Out
$r = Run $f @('-Remove')
Check '... and -Remove gives back the bytes' ((B64 $f) -eq $orig) $r.Out

$f = Join-Path $work 'one_line.json'
Write-Text $f '{"model":"opus","hooks":{"Stop":[{"hooks":[{"type":"command","command":"x"}]}]}}'
$orig = B64 $f
$r = Run $f @()
Check 'a one-line file stays one line and parses' ($r.Code -eq 0 -and -not [IO.File]::ReadAllText($f).Contains("`n") -and (Count-Lukes $f) -eq 7 -and (Parse $f).hooks.Stop[0].hooks[0].command -eq 'x') $r.Out
$r = Run $f @('-Remove')
Check '... and -Remove gives back the bytes' ((B64 $f) -eq $orig) $r.Out

$f = Join-Path $work 'empty_object.json'
Write-Text $f "{}`n"
$r = Run $f @()
Check 'an empty settings file gets the entries' ($r.Code -eq 0 -and (Count-Lukes $f) -eq 7 -and $null -ne (Parse $f).hooks.Stop) $r.Out
$r = Run $f @('-Remove')
Check '... and is empty again' ([IO.File]::ReadAllText($f) -eq "{}`n") ([IO.File]::ReadAllText($f))

$f = Join-Path $work 'missing.json'
$r = Run $f @('-Remove')
Check 'no file, -Remove: nothing is created' (-not (Test-Path $f)) $r.Out
$r = Run $f @()
Check 'no file, install: one is created with only Luke''s entries' ((Test-Path $f) -and @((Parse $f).PSObject.Properties).Count -eq 1 -and (Count-Lukes $f) -eq 7) $r.Out

foreach ($case in @(@('broken.json', '{ "model": "opus", '), @('comments.json', "{ // a comment`n  `"model`": `"opus`" }"), @('array.json', '[1, 2]'),
                    @('hooks_not_object.json', '{ "hooks": [] }'), @('event_not_list.json', '{ "hooks": { "Stop": {} } }'))) {
  $f = Join-Path $work $case[0]
  Write-Text $f $case[1]
  $orig = B64 $f
  $r = Run $f @()
  Check "$($case[0]): refused, untouched, no backup, says nothing was changed" ($r.Code -ne 0 -and (B64 $f) -eq $orig -and (Backups $f) -eq 0 -and $r.Out -match 'Nothing was changed') $r.Out
}

"== 5. the real settings file =="
Check 'the real settings file was not touched by these tests' ((B64 $real) -eq $realBefore)
""
"$($script:pass) of $($script:pass + $script:fail) passed"
if ($script:fail) { exit 1 }
