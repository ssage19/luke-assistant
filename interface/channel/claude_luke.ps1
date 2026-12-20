# Starts Claude Code in the current folder with Luke's channel attached, so Luke can pass your messages into it.
#
#   cd "D:\Yarrow Panel"
#   <LUKE>\interface\channel\claude_luke.ps1                                   # a new conversation
#   <LUKE>\interface\channel\claude_luke.ps1 --resume <conversation id>        # that conversation, with all it knew
#   <LUKE>\interface\channel\claude_luke.ps1 --resume <id> --fork-session      # a linked copy of it (it is open elsewhere)
#
# Anything after the script name is passed straight to claude. Luke himself always names the conversation by its id
# (luke_sessions.py); he never uses --continue, which reopens "the most recent conversation in the folder" and can
# land in a different or an empty one. Nothing is added to your Claude settings: the channel is loaded for this one
# session only.
#
# It always runs the real Claude Code program, never a PowerShell function or alias named "claude" (the profile
# block added by install_autolink.ps1 defines one), so the two can never call each other in a loop.
#
# When Luke opened this window (LUKE_START_TAG is set) he is told when Claude Code ends, with its exit code and how
# long it ran, so that a window that failed to open is reported at once instead of after a long wait. Only those two
# numbers and the tag are sent, to this machine only.
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$began = Get-Date

function Tell-Luke([int]$code) {
  if (-not $env:LUKE_START_TAG -or $env:LUKE_LINK_DRYRUN) { return }
  try {
    $secs = [math]::Round(((Get-Date) - $began).TotalSeconds, 1)
    $body = '{"tag":"' + ($env:LUKE_START_TAG -replace '[^0-9a-f]', '') + '","code":' + $code + ',"secs":' + $secs.ToString([Globalization.CultureInfo]::InvariantCulture) + '}'
    $req = [System.Net.WebRequest]::Create('http://127.0.0.1:8750/session_exit')
    $req.Method = 'POST'; $req.ContentType = 'application/json'; $req.Timeout = 1500; $req.Proxy = $null
    $bytes = [Text.Encoding]::UTF8.GetBytes($body)
    $req.ContentLength = $bytes.Length
    $s = $req.GetRequestStream(); $s.Write($bytes, 0, $bytes.Length); $s.Close()
    $req.GetResponse().Close()
  } catch { }
}

$real = $null
if ($env:LUKE_CLAUDE_FOR_TEST) { $real = $env:LUKE_CLAUDE_FOR_TEST }      # exists only for the tests
else {
  foreach ($c in @(Get-Command claude -CommandType Application -ErrorAction SilentlyContinue)) {
    if ($c.Source -match '\.exe$') { $real = $c.Source; break }
    if ($c.Source -match '\.cmd$') {
      # npm's claude.cmd only forwards to this program; calling it directly keeps arguments intact.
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
}
if (-not $real -or -not (Test-Path -LiteralPath $real)) {
  Write-Error 'claude_luke: the Claude Code program (claude.exe or claude.cmd) was not found.'
  Tell-Luke 127
  return
}

# Luke's two options go after your own arguments (both take a list, so anything placed after them, such as a
# prompt, would be read as part of the list), and before a bare "--" if there is one.
$extra = @('--mcp-config', (Join-Path $here 'luke.mcp.json'), '--dangerously-load-development-channels', 'server:luke')
$run = New-Object System.Collections.ArrayList
$placed = $false
foreach ($a in $args) {
  if (-not $placed -and ([string]$a) -ceq '--') { $run.AddRange($extra); $placed = $true }
  [void]$run.Add($a)
}
if (-not $placed) { $run.AddRange($extra) }

if ($env:LUKE_LINK_DRYRUN) {
  $shown = @($run | ForEach-Object { '"' + [string]$_ + '"' }) -join ' '
  Write-Output ('LUKE-DRYRUN claude_luke: "' + $real + '" ' + $shown)
  return
}
$global:LASTEXITCODE = 0
& $real @run
$code = $LASTEXITCODE
if ($null -eq $code) { $code = 0 }
Tell-Luke ([int]$code)
