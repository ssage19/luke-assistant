# Lets every Claude Code session tell Luke what it is doing, the moment it happens: started, working, waiting for
# your permission, finished, closed. Luke's board then shows it at once instead of working it out from the session's
# transcript later.
#
#   install_session_events.ps1            add (or refresh) Luke's entries in your Claude Code settings
#   install_session_events.ps1 -WhatIf    show what would change; change nothing
#   install_session_events.ps1 -Remove    take Luke's entries out again and leave everything else as it was
#
# What it adds: under "hooks" in  %USERPROFILE%\.claude\settings.json , one entry for each of SessionStart,
# UserPromptSubmit, PermissionRequest, Notification, Stop, StopFailure and SessionEnd. Each entry runs one small
# command: Luke's own  interface\luke_hook.py . Claude Code hands a hook the whole event (what you typed, what the
# session answered, the full input of a tool). luke_hook.py cuts that down first and posts only this to
# 127.0.0.1:8750 on this PC: the session's id, the event's name, the folder, the transcript's file name, the tool's
# name, the kind of notice, and for a permission request the program's name or the file's name. What you typed, the
# reply, command lines and file contents are never sent. Whatever is posted is read by whichever program holds
# port 8750, which is Luke only while Luke is running; that is why so little is posted.
# The command prints nothing, always reports success, gives up after about a second, and sends into nothing when
# Luke is not running; all but the last run in the background, so a session never waits for it. It cannot answer
# a permission prompt and does not try.
# Luke's entries are recognised by the words LUKE-session-events in their command.
#
# Every other setting and every hook of your own is left exactly as it is: the file is edited as text, only at
# the places Luke's entries go. A copy of the file is saved beside it first (settings.json.luke-backup-<time>).
# Sessions that are already open may need to be closed and started again before they report.
#
# Other switches: -SettingsPath <file> (work on this file instead; used by the tests), -Port <n> (Luke's port),
# -Print (write Luke's entries to the output as JSON and change nothing).
[CmdletBinding(SupportsShouldProcess = $true)]
param(
  [switch]$Remove,
  [string]$SettingsPath,
  [int]$Port = 8750,
  [switch]$Print
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2
if (-not $SettingsPath) { $SettingsPath = Join-Path (Join-Path $env:USERPROFILE '.claude') 'settings.json' }

$MARK = 'LUKE-session-events'
$ROUTE = '/session_event'
$EVENTS = 'SessionStart', 'UserPromptSubmit', 'PermissionRequest', 'Notification', 'Stop', 'StopFailure', 'SessionEnd'
$NOTICES = 'permission_prompt|idle_prompt|elicitation_dialog|elicitation_url_dialog|agent_needs_input'

# ---------------------------------------------------------------- the command
# cmd.exe comes with Windows and is there only so that the result is "success" whatever happens. The work is done by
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
    if ($l -match '^\s*home\s*=\s*(.+?)\s*$') { $cand = Join-Path $Matches[1] 'python.exe'; if (Test-Path -LiteralPath $cand) { $python = $cand } }
  }
}
if (-not $python) { $cand = Join-Path (Join-Path (Join-Path $here 'server-venv') 'Scripts') 'python.exe'; if (Test-Path -LiteralPath $cand) { $python = $cand } }
if (-not $Remove) {
  if (-not (Test-Path -LiteralPath $hookPy)) { throw "luke_hook.py was not found beside this script. Nothing was changed." }
  if (-not $python) { throw "The Python that Luke runs on (interface\server-venv) was not found. Nothing was changed." }
  # The command line goes through cmd.exe unquoted: a path it could misread is refused rather than guessed at.
  foreach ($p in $python, $hookPy) {
    if ($p -match '[\s&|<>^%"()!;,=]') { throw "The path '$p' has a space or a character the hook command cannot carry. Nothing was changed." }
  }
}
$line = "$python -I -S -B $hookPy $MARK/2 http://127.0.0.1:$Port$ROUTE >NUL 2>&1 & exit /b 0"

function New-Group([string]$event) {
  $h = New-Object System.Collections.Specialized.OrderedDictionary
  $h['type'] = 'command'
  $h['command'] = $cmdExe
  $h['args'] = @('/d', '/c', $line)
  if ($event -eq 'SessionEnd') { $h['timeout'] = 1 }                  # a session that is closing cannot leave it running
  else { $h['async'] = $true; $h['timeout'] = 2 }
  $g = New-Object System.Collections.Specialized.OrderedDictionary
  if ($event -eq 'Notification') { $g['matcher'] = $NOTICES }
  $g['hooks'] = @(, $h)
  return $g
}

# ---------------------------------------------------------------- writing JSON
function ConvertTo-JsonString([string]$s) {
  $sb = New-Object System.Text.StringBuilder
  [void]$sb.Append('"')
  foreach ($ch in $s.ToCharArray()) {
    $n = [int]$ch
    if ($ch -eq '"') { [void]$sb.Append('\"') }
    elseif ($ch -eq '\') { [void]$sb.Append('\\') }
    elseif ($n -lt 32) { [void]$sb.Append(('\u{0:x4}' -f $n)) }
    else { [void]$sb.Append($ch) }
  }
  [void]$sb.Append('"')
  return $sb.ToString()
}

# $nl empty: on one line. Otherwise each nested line starts with $indent plus one $unit per level.
function Format-Json($v, [string]$indent, [string]$unit, [string]$nl) {
  if ($v -is [string]) { return ConvertTo-JsonString $v }
  if ($v -is [bool]) { if ($v) { return 'true' } else { return 'false' } }
  if ($v -is [int]) { return [string]$v }
  $inner = $indent + $unit
  if ($v -is [System.Collections.IDictionary]) {
    $parts = @()
    foreach ($k in $v.Keys) { $parts += (ConvertTo-JsonString ([string]$k)) + ': ' + (Format-Json $v[$k] $inner $unit $nl) }
    if (-not $nl) { return '{' + ($parts -join ', ') + '}' }
    return '{' + $nl + $inner + ($parts -join (',' + $nl + $inner)) + $nl + $indent + '}'
  }
  $parts = @()
  foreach ($x in $v) { $parts += Format-Json $x $inner $unit $nl }
  $short = ($parts -join ', ')
  if (-not $nl -or ($short.Length -lt 60 -and $short.IndexOf('{') -lt 0)) { return '[' + $short + ']' }
  return '[' + $nl + $inner + ($parts -join (',' + $nl + $inner)) + $nl + $indent + ']'
}

if ($Print) {
  $all = New-Object System.Collections.Specialized.OrderedDictionary
  foreach ($e in $EVENTS) { $all[$e] = @(, (New-Group $e)) }
  $doc = New-Object System.Collections.Specialized.OrderedDictionary
  $doc['hooks'] = $all
  Format-Json $doc '' '  ' "`r`n"
  return
}

# ---------------------------------------------------------------- reading JSON as text, so nothing else moves
function Skip-Ws([string]$t, [int]$i) {
  while ($i -lt $t.Length -and " `t`r`n".IndexOf($t[$i]) -ge 0) { $i++ }
  return $i
}
function Skip-String([string]$t, [int]$i) {
  $i++
  while ($i -lt $t.Length) {
    $c = $t[$i]
    if ($c -eq '\') { $i += 2; continue }
    if ($c -eq '"') { return ($i + 1) }
    $i++
  }
  throw 'a text value is not closed'
}
function Skip-Value([string]$t, [int]$i) {
  if ($i -ge $t.Length) { throw 'the file ends too soon' }
  $c = $t[$i]
  if ($c -eq '"') { return (Skip-String $t $i) }
  if ($c -eq '{' -or $c -eq '[') {
    $depth = 0
    while ($i -lt $t.Length) {
      $c = $t[$i]
      if ($c -eq '"') { $i = Skip-String $t $i; continue }
      if ($c -eq '{' -or $c -eq '[') { $depth++ }
      elseif ($c -eq '}' -or $c -eq ']') { $depth--; if ($depth -eq 0) { return ($i + 1) } }
      $i++
    }
    throw 'a bracket is not closed'
  }
  $s = $i
  while ($i -lt $t.Length -and ",}] `t`r`n".IndexOf($t[$i]) -lt 0) { $i++ }
  if ($i -eq $s) { throw "a value is missing at character $i" }
  return $i
}
# The members of the object or list that opens at $open: where each starts and ends, and its name in an object.
function Get-Items([string]$t, [int]$open) {
  $isObj = ($t[$open] -eq '{')
  if ($isObj) { $closeCh = '}' } else { $closeCh = ']' }
  $items = New-Object System.Collections.ArrayList
  $i = Skip-Ws $t ($open + 1)
  if ($i -lt $t.Length -and $t[$i] -eq $closeCh) { return @{ Close = $i; Items = $items } }
  while ($true) {
    if ($i -ge $t.Length) { throw 'the file ends too soon' }
    $start = $i; $key = $null
    if ($isObj) {
      if ($t[$i] -ne '"') { throw "a name was expected at character $i" }
      $ke = Skip-String $t $i
      $key = $t.Substring($i + 1, $ke - $i - 2)
      $i = Skip-Ws $t $ke
      if ($i -ge $t.Length -or $t[$i] -ne ':') { throw "a colon was expected at character $i" }
      $i = Skip-Ws $t ($i + 1)
    }
    $vs = $i
    $e = Skip-Value $t $i
    [void]$items.Add(@{ Key = $key; Start = $start; ValStart = $vs; End = $e })
    $i = Skip-Ws $t $e
    if ($i -lt $t.Length -and $t[$i] -eq ',') { $i = Skip-Ws $t ($i + 1); continue }
    if ($i -lt $t.Length -and $t[$i] -eq $closeCh) { return @{ Close = $i; Items = $items } }
    throw "a comma or a closing bracket was expected at character $i"
  }
}
function Find-Key($scan, [string]$name) {
  for ($k = 0; $k -lt $scan.Items.Count; $k++) { if ($scan.Items[$k].Key -ceq $name) { return $k } }
  return -1
}
function Get-LineIndent([string]$t, [int]$i) {
  $ls = 0
  if ($i -gt 0) { $ls = $t.LastIndexOf("`n", $i - 1) + 1 }
  $j = $ls
  while ($j -lt $t.Length -and ($t[$j] -eq ' ' -or $t[$j] -eq "`t")) { $j++ }
  return @{ Indent = $t.Substring($ls, $j - $ls); OwnLine = ($j -eq $i) }
}
# Takes member $idx out of the container that opens at $open, with the comma and space that belonged to it.
function Remove-ItemAt([string]$t, [int]$open, $scan, [int]$idx) {
  $items = $scan.Items; $it = $items[$idx]
  if ($items.Count -eq 1) { return $t.Remove($open + 1, $scan.Close - $open - 1) }
  if ($idx -gt 0) { $from = $items[$idx - 1].End; return $t.Remove($from, $it.End - $from) }
  return $t.Remove($it.Start, $items[1].Start - $it.Start)
}
# Adds a member after the last one of the container that opens at $open. $key is $null for a list.
function Add-Item([string]$t, [int]$open, $scan, $key, $value, [string]$unit, [string]$nl) {
  $lead = ''
  if ($null -ne $key) { $lead = (ConvertTo-JsonString $key) + ': ' }
  if ($scan.Items.Count -gt 0) {
    $last = $scan.Items[$scan.Items.Count - 1]
    $li = Get-LineIndent $t $last.Start
    if ($nl -and $li.OwnLine) { return $t.Insert($last.End, ',' + $nl + $li.Indent + $lead + (Format-Json $value $li.Indent $unit $nl)) }
    return $t.Insert($last.End, ', ' + $lead + (Format-Json $value '' $unit ''))
  }
  if (-not $nl) { return $t.Remove($open + 1, $scan.Close - $open - 1).Insert($open + 1, $lead + (Format-Json $value '' $unit '')) }
  $base = (Get-LineIndent $t $open).Indent
  $inner = $nl + $base + $unit + $lead + (Format-Json $value ($base + $unit) $unit $nl) + $nl + $base
  return $t.Remove($open + 1, $scan.Close - $open - 1).Insert($open + 1, $inner)
}
function Test-Lukes([string]$piece) { return ($piece.Contains($MARK) -and $piece.Contains($ROUTE)) }

# Takes out every entry of Luke's, and a list or "hooks" object that held nothing else.
function Remove-Luke([string]$t) {
  $removed = 0
  while ($true) {
    $top = Skip-Ws $t 0
    if ($top -ge $t.Length -or $t[$top] -ne '{') { throw 'the settings are not a JSON object' }
    $root = Get-Items $t $top
    $hi = Find-Key $root 'hooks'
    if ($hi -lt 0) { break }
    $h = $root.Items[$hi]
    if ($t[$h.ValStart] -ne '{') { break }
    $hs = Get-Items $t $h.ValStart
    $found = $false
    for ($e = 0; $e -lt $hs.Items.Count -and -not $found; $e++) {
      $ev = $hs.Items[$e]
      if ($t[$ev.ValStart] -ne '[') { continue }
      $gs = Get-Items $t $ev.ValStart
      for ($g = 0; $g -lt $gs.Items.Count -and -not $found; $g++) {
        $gi = $gs.Items[$g]
        if ($t[$gi.ValStart] -ne '{') { continue }
        if (-not (Test-Lukes ($t.Substring($gi.Start, $gi.End - $gi.Start)))) { continue }
        $go = Get-Items $t $gi.ValStart
        $li = Find-Key $go 'hooks'
        if ($li -lt 0 -or $t[$go.Items[$li].ValStart] -ne '[') { continue }
        $ls = Get-Items $t $go.Items[$li].ValStart
        for ($x = 0; $x -lt $ls.Items.Count; $x++) {
          $one = $ls.Items[$x]
          if (-not (Test-Lukes ($t.Substring($one.Start, $one.End - $one.Start)))) { continue }
          $found = $true; $removed++
          if ($ls.Items.Count -gt 1) { $t = Remove-ItemAt $t $go.Items[$li].ValStart $ls $x }      # the group has hooks of yours too
          elseif ($gs.Items.Count -gt 1) { $t = Remove-ItemAt $t $ev.ValStart $gs $g }
          elseif ($hs.Items.Count -gt 1) { $t = Remove-ItemAt $t $h.ValStart $hs $e }
          else { $t = Remove-ItemAt $t $top $root $hi }
          break
        }
      }
    }
    if (-not $found) { break }
  }
  return @{ Text = $t; Removed = $removed }
}

function Add-Luke([string]$t, [string]$unit, [string]$nl) {
  $top = Skip-Ws $t 0
  $root = Get-Items $t $top
  if ((Find-Key $root 'hooks') -lt 0) {
    $t = Add-Item $t $top $root 'hooks' (New-Object System.Collections.Specialized.OrderedDictionary) $unit $nl
  }
  foreach ($e in $EVENTS) {
    $root = Get-Items $t $top
    $h = $root.Items[(Find-Key $root 'hooks')]
    if ($t[$h.ValStart] -ne '{') { throw '"hooks" in the settings is not an object' }
    $hs = Get-Items $t $h.ValStart
    $ei = Find-Key $hs $e
    if ($ei -lt 0) { $t = Add-Item $t $h.ValStart $hs $e @(, (New-Group $e)) $unit $nl; continue }
    $ev = $hs.Items[$ei]
    if ($t[$ev.ValStart] -ne '[') { throw "`"$e`" under hooks in the settings is not a list" }
    $t = Add-Item $t $ev.ValStart (Get-Items $t $ev.ValStart) $null (New-Group $e) $unit $nl
  }
  return $t
}

# A second reader, to be sure the result is JSON and says the same as before apart from Luke's entries.
$ser = $null
try { Add-Type -AssemblyName System.Web.Extensions; $ser = New-Object System.Web.Script.Serialization.JavaScriptSerializer; $ser.MaxJsonLength = 64MB; $ser.RecursionLimit = 200 } catch { $ser = $null }
function Get-Canon([string]$t, [switch]$NoEmptyHooks) {
  if ($ser) {
    $o = $ser.DeserializeObject($t)
    # An empty list of hooks means the same as no list: taking Luke's entries out again does not leave one behind.
    if ($NoEmptyHooks -and $o -is [System.Collections.IDictionary] -and $o.ContainsKey('hooks') -and $o['hooks'] -is [System.Collections.IDictionary]) {
      $h = $o['hooks']
      foreach ($k in @($h.Keys)) { if ($h[$k] -is [array] -and $h[$k].Count -eq 0) { [void]$h.Remove($k) } }
      if ($h.Count -eq 0) { [void]$o.Remove('hooks') }
    }
    return $ser.Serialize($o)
  }
  return (ConvertFrom-Json -InputObject $t | ConvertTo-Json -Depth 64 -Compress)
}

# ---------------------------------------------------------------- the file
$utf8 = New-Object System.Text.UTF8Encoding($false, $true)
$exists = Test-Path -LiteralPath $SettingsPath
$bom = $false; $origBytes = $null; $orig = ''
if ($exists) {
  $origBytes = [IO.File]::ReadAllBytes($SettingsPath)
  $skip = 0
  if ($origBytes.Length -ge 3 -and $origBytes[0] -eq 0xEF -and $origBytes[1] -eq 0xBB -and $origBytes[2] -eq 0xBF) { $bom = $true; $skip = 3 }
  try { $orig = $utf8.GetString($origBytes, $skip, $origBytes.Length - $skip) }
  catch { throw "$SettingsPath is not UTF-8 text. Nothing was changed." }
}
$text = $orig
if (-not $text.Trim()) {
  if ($Remove) { Write-Host "Nothing of Luke's is in $SettingsPath."; return }
  $text = "{}`n"
}
try { [void](Get-Canon $text); $clean = Remove-Luke $text }
catch { throw "$SettingsPath could not be read as JSON ($($_.Exception.Message)). Nothing was changed." }

if ($text.Contains("`r`n")) { $nl = "`r`n" } elseif ($text.Contains("`n") -or $text.Trim().Length -le 2) { $nl = "`n" } else { $nl = '' }
$unit = '  '
$m = [regex]::Match($text, '(?m)^([ \t]+)"')
if ($m.Success) { $unit = $m.Groups[1].Value }

# Already there, entry for entry as this script would write them? Then leave the file alone.
function Test-Current([string]$t) {
  if (-not $ser -or $clean.Removed -ne $EVENTS.Count) { return $false }
  $o = $ser.DeserializeObject($t)
  if (-not ($o -is [System.Collections.IDictionary]) -or -not $o.ContainsKey('hooks') -or -not ($o['hooks'] -is [System.Collections.IDictionary])) { return $false }
  foreach ($e in $EVENTS) {
    if (-not $o['hooks'].ContainsKey($e)) { return $false }
    $want = $ser.Serialize($ser.DeserializeObject((Format-Json (New-Group $e) '' '' '')))
    $hit = 0
    foreach ($g in $o['hooks'][$e]) { if ($ser.Serialize($g) -ceq $want) { $hit++ } }
    if ($hit -ne 1) { return $false }
  }
  return $true
}
if (-not $Remove -and (Test-Current $text)) {
  Write-Host "Luke's session events are already installed in $SettingsPath. Nothing to change."
  return
}

if ($Remove) {
  $new = $clean.Text
  $what = "take Luke's $($clean.Removed) session-event entries out"
} else {
  try { $new = Add-Luke $clean.Text $unit $nl }
  catch { throw "$SettingsPath has hooks in a form this cannot add to ($($_.Exception.Message)). Nothing was changed." }
  $what = "add Luke's $($EVENTS.Count) session-event entries"
  # Proof before anything is written: taking them out again gives back exactly what was there.
  $back = Remove-Luke $new
  if ($back.Removed -ne $EVENTS.Count -or (Get-Canon $back.Text -NoEmptyHooks) -cne (Get-Canon $clean.Text -NoEmptyHooks)) {
    throw "The result did not check out (removing Luke's entries again did not give the settings back). Nothing was changed."
  }
}
try { [void](Get-Canon $new) } catch { throw "The result would not be valid JSON ($($_.Exception.Message)). Nothing was changed." }

if ($new -ceq $orig) {
  if ($Remove) { Write-Host "Nothing of Luke's is in $SettingsPath." } else { Write-Host "Luke's session events are already installed in $SettingsPath. Nothing to change." }
  return
}
if (-not $PSCmdlet.ShouldProcess($SettingsPath, $what)) {
  Write-Host "Would $what in $SettingsPath."
  return
}

$dir = Split-Path -Parent $SettingsPath
if (-not (Test-Path -LiteralPath $dir)) { [void](New-Item -ItemType Directory -Force -Path $dir) }
$backup = $null
if ($exists) {
  $backup = "$SettingsPath.luke-backup-" + (Get-Date -Format 'yyyyMMdd-HHmmss')
  [IO.File]::WriteAllBytes($backup, $origBytes)
}
$body = $utf8.GetBytes($new)
if ($bom) { $body = [byte[]](@(0xEF, 0xBB, 0xBF) + $body) }
$tmp = "$SettingsPath.luke-tmp-$PID"
[IO.File]::WriteAllBytes($tmp, $body)
try {
  if ($exists) {
    # Claude Code saves this file itself now and then: if it did so in the last moment, start again rather than lose that.
    $nowBytes = [IO.File]::ReadAllBytes($SettingsPath)
    if ([Convert]::ToBase64String($nowBytes) -cne [Convert]::ToBase64String($origBytes)) {
      throw "$SettingsPath changed while this was running. Nothing was changed; run it again."
    }
    [IO.File]::Replace($tmp, $SettingsPath, [NullString]::Value)
  } else {
    [IO.File]::Move($tmp, $SettingsPath)
  }
} finally {
  if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Force }
}
$check = [IO.File]::ReadAllBytes($SettingsPath)
if ([Convert]::ToBase64String($check) -cne [Convert]::ToBase64String($body)) { throw "$SettingsPath does not hold what was written. Your copy: $backup" }

if ($Remove) {
  Write-Host "Took Luke's $($clean.Removed) session-event entries out of $SettingsPath."
} else {
  Write-Host "Luke's session events are installed in $SettingsPath ($($EVENTS -join ', '))."
  Write-Host "Sessions that are already open may need to be closed and started again before they report."
  if ($new -match '"disableAllHooks"\s*:\s*true') { Write-Host 'Note: "disableAllHooks" is on in these settings, so no hook runs, Luke''s included.' }
  Write-Host "Remove:  powershell -ExecutionPolicy Bypass -File `"$($MyInvocation.MyCommand.Path)`" -Remove"
}
if ($backup) { Write-Host "The settings as they were: $backup" }
