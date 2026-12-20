# Final check, feature 1. Fresh powershell.exe WITH the user's profile. Nothing interactive is started.
function Fresh([string]$cmd) {
  $o = & powershell.exe -ExecutionPolicy Bypass -Command $cmd 2>&1 | Out-String
  return $o.Trim()
}
Write-Output "PROFILE: $PROFILE  exists=$(Test-Path $PROFILE)"
Write-Output "--- what is claude"
Fresh 'Get-Command claude | Format-List CommandType,Name,Source; (Get-Command claude).Definition.Length; ((Get-Command claude).Definition -split "`n" | Select-Object -First 6) -join "`n"'
Write-Output "--- claude --version (real run)"
Fresh 'claude --version; "exit=$LASTEXITCODE"'
Write-Output "--- dry run, as at a terminal: claude"
Fresh '$env:LUKE_LINK_DRYRUN=1; $env:LUKE_LINK_ASSUME_TTY=1; claude'
Write-Output "--- dry run: claude -c"
Fresh '$env:LUKE_LINK_DRYRUN=1; $env:LUKE_LINK_ASSUME_TTY=1; claude -c'
Write-Output "--- dry run: claude -p hi"
Fresh '$env:LUKE_LINK_DRYRUN=1; $env:LUKE_LINK_ASSUME_TTY=1; claude -p hi'
Write-Output "--- dry run WITHOUT assume-tty (this shell is not a terminal): claude"
Fresh '$env:LUKE_LINK_DRYRUN=1; claude'
Write-Output "--- dry run: LUKE_NO_LINK"
Fresh '$env:LUKE_LINK_DRYRUN=1; $env:LUKE_LINK_ASSUME_TTY=1; $env:LUKE_NO_LINK=1; claude'
Write-Output "--- dry run: claude mcp list"
Fresh '$env:LUKE_LINK_DRYRUN=1; $env:LUKE_LINK_ASSUME_TTY=1; claude mcp list'
