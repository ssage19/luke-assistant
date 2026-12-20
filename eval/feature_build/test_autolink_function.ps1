# Tests the claude function's decisions with LUKE_LINK_DRYRUN=1 (prints the command it would run; starts nothing),
# in fresh powershell.exe -NoProfile processes that dot-source the block. Never starts an interactive session.
$ErrorActionPreference = 'Stop'
$inst = 'D:\LUKE\interface\install_autolink.ps1'
$tmp = Join-Path $env:TEMP ('luke_autolink_fn_' + [Guid]::NewGuid().ToString('N').Substring(0, 8))
[void](New-Item -ItemType Directory -Path $tmp)
$block = Join-Path $tmp 'block.ps1'
(& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $inst -PrintBlock) | Set-Content -LiteralPath $block -Encoding ASCII
$script:fail = 0; $script:pass = 0
function Check([string]$name, [bool]$ok, [string]$detail = '') {
  if ($ok) { $script:pass++; Write-Output "PASS  $name`n        $detail" } else { $script:fail++; Write-Output "FAIL  $name`n        $detail" }
}
# Runs one command line in a fresh shell with the block loaded. $envs: hashtable of environment variables.
function Fresh([string]$cmd, $envs, [string]$blk = $block) {
  $set = ''
  foreach ($k in $envs.Keys) { $set += "`$env:$k = '$($envs[$k])'; " }
  $out = & powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$set . '$blk'; $cmd" 2>&1 | Out-String
  return $out.Trim()
}
$dry = @{ LUKE_LINK_DRYRUN = '1'; LUKE_LINK_ASSUME_TTY = '1' }
$exe = [regex]::Escape($env:APPDATA
pm
ode_modules\@anthropic-ai\claude-codein\claude.exe)
$tail = ' "--mcp-config" "D:\\LUKE\\interface\\channel\\luke\.mcp\.json" "--dangerously-load-development-channels" "server:luke"'

$o = Fresh 'claude' $dry
Check 'no args -> linked' ($o -match ('^LUKE-DRYRUN linked: "' + $exe + '"' + $tail + '$')) $o
$o = Fresh 'claude -c' $dry
Check '-c -> linked, -c kept' ($o -match ('^LUKE-DRYRUN linked: "' + $exe + '" "-c"' + $tail + '$')) $o
$o = Fresh 'claude --continue' $dry
Check '--continue -> linked' ($o -match ('^LUKE-DRYRUN linked: .* "--continue"' + $tail + '$')) $o
$o = Fresh 'claude -r abc123' $dry
Check '-r id -> linked' ($o -match ('^LUKE-DRYRUN linked: .* "-r" "abc123"' + $tail + '$')) $o
$o = Fresh 'claude --resume' $dry
Check '--resume -> linked' ($o -match ('^LUKE-DRYRUN linked: .* "--resume"' + $tail + '$')) $o
$o = Fresh "claude 'fix the login bug' --model opus" $dry
Check 'prompt + option -> linked, prompt first and whole' ($o -match ('^LUKE-DRYRUN linked: "' + $exe + '" "fix the login bug" "--model" "opus"' + $tail + '$')) $o
$o = Fresh 'claude -p hi' $dry
Check '-p hi -> plain' ($o -match ('^LUKE-DRYRUN plain \(argument -p\): "' + $exe + '" "-p" "hi"$')) $o
$o = Fresh 'claude --print hi' $dry
Check '--print -> plain' ($o -match '^LUKE-DRYRUN plain \(argument --print\): .* "--print" "hi"$') $o
$o = Fresh "claude 'some prompt' -p" $dry
Check '-p later in the line -> plain' ($o -match '^LUKE-DRYRUN plain \(argument -p\)') $o
$o = Fresh 'claude mcp list' $dry
Check 'mcp list -> plain' ($o -match ('^LUKE-DRYRUN plain \(subcommand mcp\): "' + $exe + '" "mcp" "list"$')) $o
foreach ($s in 'auth', 'doctor', 'update', 'upgrade', 'install', 'plugin', 'plugins', 'agents', 'attach', 'logs', 'rm', 'stop', 'kill', 'respawn', 'purge', 'setup-token', 'import', 'gateway', 'auto-mode', 'ultrareview') {
  $o = Fresh "claude $s x" $dry
  Check "subcommand $s -> plain" ($o -match ('^LUKE-DRYRUN plain \(subcommand ' + $s + '\): .* "' + $s + '" "x"$')) $o
}
$o = Fresh "claude 'mcp is broken, look at it'" $dry
Check 'a prompt that merely starts with a subcommand word -> linked' ($o -match '^LUKE-DRYRUN linked: ') $o
foreach ($f in '--version', '-v', '--help', '-h', '--bare', '--safe-mode') {
  $o = Fresh "claude $f" $dry
  Check "$f -> plain" ($o -match ('^LUKE-DRYRUN plain \(argument ' + $f + '\): "' + $exe + '" "' + $f + '"$')) $o
}
$o = Fresh 'claude --mcp-config other.json' $dry
Check '--mcp-config already given -> plain' ($o -match '^LUKE-DRYRUN plain \(argument --mcp-config\): .* "--mcp-config" "other.json"$') $o
$o = Fresh 'claude --mcp-config=other.json' $dry
Check '--mcp-config=... -> plain' ($o -match '^LUKE-DRYRUN plain \(argument --mcp-config=other.json\)') $o
$o = Fresh 'claude' @{ LUKE_LINK_DRYRUN = '1'; LUKE_LINK_ASSUME_TTY = '1'; LUKE_NO_LINK = '1' }
Check 'LUKE_NO_LINK=1, no args -> plain' ($o -match ('^LUKE-DRYRUN plain \(LUKE_NO_LINK is set\): "' + $exe + '"$')) $o
$o = Fresh 'claude -c' @{ LUKE_LINK_DRYRUN = '1'; LUKE_LINK_ASSUME_TTY = '1'; LUKE_NO_LINK = '1' }
Check 'LUKE_NO_LINK=1, -c -> plain' ($o -match '^LUKE-DRYRUN plain \(LUKE_NO_LINK is set\): .* "-c"$') $o

# Not an interactive terminal: this test process has redirected output, so without the test override it must be plain.
$o = Fresh 'claude' @{ LUKE_LINK_DRYRUN = '1' }
Check 'redirected stdin/stdout -> plain' ($o -match '^LUKE-DRYRUN plain \(not an interactive terminal\)') $o
$o = Fresh 'claude | Out-String' $dry
Check 'in a pipeline even on a terminal -> plain' ($o -match '^LUKE-DRYRUN plain \(not an interactive terminal\)') $o
$o = Fresh "'text' | claude" $dry
Check 'piped input even on a terminal -> plain' ($o -match '^LUKE-DRYRUN plain \(not an interactive terminal\)') $o

# Luke's files missing.
$empty = Join-Path $tmp 'nochannel'; [void](New-Item -ItemType Directory -Path $empty)
Copy-Item D:\LUKE\interface\channel\luke.mcp.json $empty      # the installer insists on this; the function also needs luke_channel.mjs
$block2 = Join-Path $tmp 'block2.ps1'
(& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $inst -PrintBlock -ChannelDir $empty) | Set-Content -LiteralPath $block2 -Encoding ASCII
$o = Fresh 'claude' $dry $block2
Check 'channel program missing -> plain' ($o -match "^LUKE-DRYRUN plain \(Luke's channel files are missing\)") $o

# The function, not the program, answers to "claude"; and the real program still runs through it.
$o = Fresh '(Get-Command claude).CommandType' @{}
Check 'Get-Command claude is the function' ($o -eq 'Function') $o
$o = Fresh 'claude --version' @{}
Check 'claude --version really runs through the function' ($o -match '^\d+\.\d+\.\d+ \(Claude Code\)$') $o
$o = Fresh 'claude --version; [string]$LASTEXITCODE + '' =exit''' @{}
Check 'exit code comes back' ($o -match '(?m)^0 =exit$') ($o -replace "`r?`n", ' | ')
$o = Fresh 'claude mcp get luke-test-no-such-server 2>$null | Out-Null; [string]$LASTEXITCODE + '' =exit''' @{}
Check 'a failing run reports a non-zero exit code' ($o -match '(?m)^[1-9][0-9]* =exit$') ($o -replace "`r?`n", ' | ')

# The launcher: real program, same options, no recursion even with the function defined.
$o = Fresh "& 'D:\LUKE\interface\channel\claude_luke.ps1' --continue" @{ LUKE_LINK_DRYRUN = '1' }
Check 'claude_luke.ps1 uses the real program with the function defined' ($o -match ('^LUKE-DRYRUN claude_luke: "' + $exe + '" "--continue"' + $tail + '$')) $o
$o = Fresh "function claude { throw 'the function was called' }; & 'D:\LUKE\interface\channel\claude_luke.ps1' --version" @{}
Check 'claude_luke.ps1 never calls a function named claude (runs the real --version)' ($o -match '\d+\.\d+\.\d+ \(Claude Code\)' -and $o -notmatch 'the function was called') ($o -replace "`r?`n", ' | ')

Remove-Item -LiteralPath $tmp -Recurse -Force
Write-Output "---- function: $script:pass passed, $script:fail failed"
if ($script:fail) { exit 1 }
