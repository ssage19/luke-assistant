# Proves the terminal check with no test override: in a process that owns a real (hidden) console window the
# function chooses "linked"; LUKE_LINK_DRYRUN=1 means nothing is started. Result is written to a file and read back.
param([string]$Block, [string]$ProfileMode)
$ErrorActionPreference = 'Stop'
$out = Join-Path $env:TEMP ('luke_autolink_console_' + [Guid]::NewGuid().ToString('N').Substring(0, 8) + '.txt')
if ($ProfileMode) {
  # the user's real profile is loaded (no -NoProfile); nothing is dot-sourced
  $cmd = "`$env:LUKE_LINK_DRYRUN='1'; `$r = claude -c; Set-Content -LiteralPath '$out' -Value (@((Get-Command claude).CommandType, `$r) -join ' :: ')"
  $argList = @('-ExecutionPolicy', 'Bypass', '-Command', $cmd)
}
else {
  $cmd = "`$env:LUKE_LINK_DRYRUN='1'; . '$Block'; `$r = claude -c; Set-Content -LiteralPath '$out' -Value `$r"
  $argList = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', $cmd)
}
$p = Start-Process powershell.exe -ArgumentList $argList -WindowStyle Hidden -PassThru -Wait
if (Test-Path -LiteralPath $out) { Get-Content -LiteralPath $out; Remove-Item -LiteralPath $out } else { "no output file (exit $($p.ExitCode))" }
