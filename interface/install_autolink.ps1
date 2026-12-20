# Makes every Claude Code session you start by typing "claude" in PowerShell link to Luke automatically.
#
#   install_autolink.ps1              add (or refresh) the block in your PowerShell profile(s)
#   install_autolink.ps1 -WhatIf      show what would change; change nothing
#   install_autolink.ps1 -Remove      take the block out again, leaving the rest of the profile exactly as it was
#
# It adds ONE marked block (BEGIN LUKE AUTOLINK ... END LUKE AUTOLINK) that defines a function named "claude".
# The function runs the real Claude Code program with Luke's channel added, the same way channel\claude_luke.ps1
# does, and passes everything you typed through unchanged. It steps aside (runs claude untouched) for -p/--print,
# --version, --help, subcommands such as "claude mcp", when --mcp-config, --bare or --safe-mode is given, when
# LUKE_NO_LINK is set, when Luke's files are missing, and when input or output is not an interactive terminal.
# Claude Code still asks you to confirm the development channel in each session; nothing answers that for you.
#
# Profiles: Windows PowerShell 5.1 always; PowerShell 7 only if its Documents\PowerShell folder exists.
# Other switches: -ProfilePath <file[]> (work on these files instead; used by the tests), -PrintBlock (write the
# block to the output and change nothing), -ChannelDir <folder> (where luke.mcp.json lives; default .\channel).
[CmdletBinding(SupportsShouldProcess = $true)]
param(
  [switch]$Remove,
  [string[]]$ProfilePath,
  [switch]$PrintBlock,
  [string]$ChannelDir
)
$ErrorActionPreference = 'Stop'
$scriptPath = $MyInvocation.MyCommand.Path
$scriptDir = Split-Path -Parent $scriptPath
if (-not $ChannelDir) { $ChannelDir = Join-Path $scriptDir 'channel' }

$BEGIN = '# >>> BEGIN LUKE AUTOLINK'
$END = '# <<< END LUKE AUTOLINK'

# The function, written for Windows PowerShell 5.1. __CHANNEL_DIR__ is filled in below.
$body = @'
# Links every Claude Code session you start here to Luke. Skip it once with:  $env:LUKE_NO_LINK = 1
function claude {
  $lukeDir = '__CHANNEL_DIR__'
  # The real program, never this function: an .exe, or npm's claude.cmd (and then the program it forwards to).
  $real = $null
  foreach ($c in @(Get-Command claude -CommandType Application -ErrorAction SilentlyContinue)) {
    if ($c.Source -match '\.exe$') { $real = $c.Source; break }
    if ($c.Source -match '\.cmd$') {
      $inner = Join-Path (Split-Path -Parent $c.Source) 'node_modules\@anthropic-ai\claude-code\bin\claude.exe'
      if (Test-Path -LiteralPath $inner) { $real = $inner } else { $real = $c.Source }
      break
    }
  }
  if (-not $real) {
    foreach ($p in (Join-Path $env:APPDATA 'npm\node_modules\@anthropic-ai\claude-code\bin\claude.exe'),
                   (Join-Path $env:APPDATA 'npm\claude.cmd')) {
      if (Test-Path -LiteralPath $p) { $real = $p; break }
    }
  }
  if (-not $real) { Write-Error 'claude: the Claude Code program (claude.exe or claude.cmd) was not found.'; return }

  # Reasons to run claude exactly as typed, without Luke's channel.
  $why = $null
  $subs = 'mcp','auth','doctor','update','upgrade','install','plugin','plugins','agents','attach','logs','rm','stop',
          'kill','respawn','purge','setup-token','import','gateway','auto-mode','ultrareview'
  $plain = '-p','--print','--version','-v','--help','-h','--mcp-config','--bare','--safe-mode'
  $cfg = Join-Path $lukeDir 'luke.mcp.json'
  if ($env:LUKE_NO_LINK) { $why = 'LUKE_NO_LINK is set' }
  elseif ($args.Count -gt 0 -and $subs -ccontains ([string]$args[0])) { $why = 'subcommand ' + [string]$args[0] }
  else {
    foreach ($a in $args) {
      $s = [string]$a
      if ($plain -ccontains $s -or $s.StartsWith('--mcp-config=')) { $why = 'argument ' + $s; break }
    }
  }
  if (-not $why) {
    if (-not (Test-Path -LiteralPath $cfg) -or -not (Test-Path -LiteralPath (Join-Path $lukeDir 'luke_channel.mjs'))) {
      $why = 'Luke''s channel files are missing'
    }
  }
  if (-not $why) {
    $piped = $MyInvocation.ExpectingInput -or ($MyInvocation.PipelinePosition -lt $MyInvocation.PipelineLength)
    if (-not $piped -and -not $env:LUKE_LINK_ASSUME_TTY) {     # that variable exists only for the tests
      try { $piped = [Console]::IsInputRedirected -or [Console]::IsOutputRedirected } catch { $piped = $true }
    }
    if ($piped) { $why = 'not an interactive terminal' }
  }

  $run = New-Object System.Collections.ArrayList
  if ($why) { foreach ($a in $args) { [void]$run.Add($a) } }
  else {
    # Luke's two options go after your own arguments (each takes a list, so a prompt placed after them would be
    # read as part of the list), and before a bare "--" if there is one.
    $extra = @('--mcp-config', $cfg, '--dangerously-load-development-channels', 'server:luke')
    $placed = $false
    foreach ($a in $args) {
      if (-not $placed -and ([string]$a) -ceq '--') { $run.AddRange($extra); $placed = $true }
      [void]$run.Add($a)
    }
    if (-not $placed) { $run.AddRange($extra) }
  }

  if ($env:LUKE_LINK_DRYRUN) {
    $shown = @($run | ForEach-Object { '"' + [string]$_ + '"' }) -join ' '
    if ($why) { $mode = 'plain (' + $why + ')' } else { $mode = 'linked' }
    Write-Output ('LUKE-DRYRUN ' + $mode + ': "' + $real + '" ' + $shown).TrimEnd()
    return
  }
  if ($MyInvocation.ExpectingInput) { $input | & $real @run } else { & $real @run }
}
'@
$body = $body.Replace('__CHANNEL_DIR__', $ChannelDir.Replace("'", "''"))

function New-Block([string]$nl, [int]$sep, [int]$created) {
  $first = "$BEGIN (sep=$sep;created=$created) - added by $scriptPath ; remove with:  powershell -ExecutionPolicy Bypass -File `"$scriptPath`" -Remove"
  $lines = @($first) + ($body -split "`r?`n") + @($END)
  return ($lines -join $nl)
}

if ($PrintBlock) { New-Block "`r`n" 0 0; return }

function Read-Profile([string]$path) {
  # Returns the text and how to write it back the same way (encoding, and whether it had a byte order mark).
  $bytes = [IO.File]::ReadAllBytes($path)
  $enc = $null; $skip = 0
  if ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF) { $enc = New-Object Text.UTF8Encoding($false); $skip = 3 }
  elseif ($bytes.Length -ge 2 -and $bytes[0] -eq 0xFF -and $bytes[1] -eq 0xFE) { $enc = New-Object Text.UnicodeEncoding($false, $false); $skip = 2 }
  elseif ($bytes.Length -ge 2 -and $bytes[0] -eq 0xFE -and $bytes[1] -eq 0xFF) { $enc = New-Object Text.UnicodeEncoding($true, $false); $skip = 2 }
  else {
    try { $strict = New-Object Text.UTF8Encoding($false, $true); [void]$strict.GetString($bytes); $enc = New-Object Text.UTF8Encoding($false) }
    catch { $enc = [Text.Encoding]::Default }
  }
  $bom = New-Object byte[] $skip
  [Array]::Copy($bytes, 0, $bom, 0, $skip)
  return @{ Text = $enc.GetString($bytes, $skip, $bytes.Length - $skip); Enc = $enc; Bom = $bom }
}

function Write-Profile([string]$path, $info, [string]$text) {
  $data = $info.Enc.GetBytes($text)
  $out = New-Object byte[] ($info.Bom.Length + $data.Length)
  [Array]::Copy($info.Bom, 0, $out, 0, $info.Bom.Length)
  [Array]::Copy($data, 0, $out, $info.Bom.Length, $data.Length)
  [IO.File]::WriteAllBytes($path, $out)
}

function Find-Block([string]$text) {
  # Where the block is: start of its first line, end after its last line's newline, and its flags.
  $b = $text.IndexOf($BEGIN)
  if ($b -lt 0) { return $null }
  $e = $text.IndexOf($END, $b)
  if ($e -lt 0) { throw "found '$BEGIN' without '$END'; fix the file by hand first" }
  $bodyEnd = $e + $END.Length
  $stop = $bodyEnd
  if ($stop -lt $text.Length -and $text[$stop] -eq "`r") { $stop++ }
  if ($stop -lt $text.Length -and $text[$stop] -eq "`n") { $stop++ } elseif ($stop -ne $bodyEnd) { $stop = $bodyEnd }
  $sep = 0; $created = 0
  $lineEnd = $text.IndexOf("`n", $b); if ($lineEnd -lt 0) { $lineEnd = $text.Length }
  $m = [regex]::Match($text.Substring($b, $lineEnd - $b), '\(sep=(\d+);created=(\d+)\)')
  if ($m.Success) { $sep = [int]$m.Groups[1].Value; $created = [int]$m.Groups[2].Value }
  return @{ Start = $b; BodyEnd = $bodyEnd; Stop = $stop; Sep = $sep; Created = $created }
}

# Which profiles.
$targets = @()
if ($ProfilePath) { $targets = @($ProfilePath) }
else {
  $docs = [Environment]::GetFolderPath('MyDocuments')     # follows a Documents folder moved into OneDrive
  $targets += Join-Path $docs 'WindowsPowerShell\Microsoft.PowerShell_profile.ps1'
  if (Test-Path -LiteralPath (Join-Path $docs 'PowerShell')) { $targets += Join-Path $docs 'PowerShell\Microsoft.PowerShell_profile.ps1' }
  else { Write-Host "PowerShell 7: no $(Join-Path $docs 'PowerShell') folder, skipped." }
}

foreach ($path in $targets) {
  $path = [IO.Path]::GetFullPath($path)
  $exists = Test-Path -LiteralPath $path -PathType Leaf

  if ($Remove) {
    if (-not $exists) { Write-Host "$path : no such file, nothing to remove."; continue }
    $info = Read-Profile $path
    $blk = Find-Block $info.Text
    if (-not $blk) { Write-Host "$path : no LUKE AUTOLINK block, left alone."; continue }
    $start = $blk.Start
    # Take back the line break that was added in front of the block, if one was.
    $n = [Math]::Min($blk.Sep, $start)
    if ($n -gt 0 -and $info.Text.Substring($start - $n, $n) -match '^\r?\n$') { $start -= $n }
    $rest = $info.Text.Remove($start, $blk.Stop - $start)
    if ($rest.Length -eq 0 -and $blk.Created -ge 1) {
      if ($PSCmdlet.ShouldProcess($path, 'Delete the profile file (it held only the LUKE AUTOLINK block and did not exist before)')) {
        Remove-Item -LiteralPath $path -Force
        $dir = Split-Path -Parent $path
        if ($blk.Created -ge 2 -and -not (Get-ChildItem -LiteralPath $dir -Force)) { Remove-Item -LiteralPath $dir -Force }
        Write-Host "$path : block removed; the file did not exist before, so it was deleted."
      }
    }
    elseif ($PSCmdlet.ShouldProcess($path, 'Remove the LUKE AUTOLINK block')) {
      Write-Profile $path $info $rest
      Write-Host "$path : block removed; everything else is as it was."
    }
    continue
  }

  if (-not (Test-Path -LiteralPath (Join-Path $ChannelDir 'luke.mcp.json'))) {
    throw "luke.mcp.json is not in $ChannelDir; nothing installed."
  }

  if ($exists) {
    $info = Read-Profile $path
    $text = $info.Text
    $blk = Find-Block $text
    if ($text.Contains("`r`n") -or -not $text.Contains("`n")) { $nl = "`r`n" } else { $nl = "`n" }
    if ($blk) {
      $new = New-Block $nl $blk.Sep $blk.Created
      $old = $text.Substring($blk.Start, $blk.BodyEnd - $blk.Start)
      if ($old -ceq $new) { Write-Host "$path : already installed, nothing to do."; continue }
      if ($PSCmdlet.ShouldProcess($path, 'Refresh the LUKE AUTOLINK block')) {
        Write-Profile $path $info ($text.Remove($blk.Start, $blk.BodyEnd - $blk.Start).Insert($blk.Start, $new))
        Write-Host "$path : block refreshed."
      }
      continue
    }
    $sepText = ''
    if ($text.Length -gt 0 -and -not $text.EndsWith("`n")) { $sepText = $nl }
    $new = New-Block $nl $sepText.Length 0
    if ($PSCmdlet.ShouldProcess($path, 'Back the file up beside it, then add the LUKE AUTOLINK block at the end')) {
      $backup = "$path.before-luke-autolink.bak"
      if (Test-Path -LiteralPath $backup) { $backup = "$path.before-luke-autolink.$(Get-Date -Format yyyyMMdd-HHmmss).bak" }
      Copy-Item -LiteralPath $path -Destination $backup
      Write-Profile $path $info ($text + $sepText + $new + $nl)
      Write-Host "$path : block added (backup: $backup)."
    }
  }
  else {
    $dir = Split-Path -Parent $path
    $created = 1
    if (-not (Test-Path -LiteralPath $dir)) { $created = 2 }
    $new = New-Block "`r`n" 0 $created
    if ($PSCmdlet.ShouldProcess($path, 'Create the profile file with the LUKE AUTOLINK block')) {
      if ($created -eq 2) { [void](New-Item -ItemType Directory -Path $dir -Force) }
      # Plain ASCII needs no byte order mark; anything else gets one so Windows PowerShell 5.1 reads it correctly.
      $bom = New-Object byte[] 0
      if ($new -match '[^\x00-\x7F]') { $bom = [byte[]](0xEF, 0xBB, 0xBF) }
      Write-Profile $path @{ Enc = (New-Object Text.UTF8Encoding($false)); Bom = $bom } ($new + "`r`n")
      Write-Host "$path : created with the block (there was no profile before)."
    }
  }
}

if (-not $Remove -and -not $WhatIfPreference) {
  $policy = Get-ExecutionPolicy
  if ($policy -eq 'Restricted' -or $policy -eq 'AllSigned') {
    Write-Warning "Your execution policy is $policy, so PowerShell will not load an unsigned profile and the link will not take effect. Nothing was changed about the policy."
  }
  Write-Host 'New PowerShell windows pick this up; windows already open keep working as before.'
}
