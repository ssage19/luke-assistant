# Tests install_autolink.ps1 against temporary copies only (-ProfilePath). Touches no real profile.
$ErrorActionPreference = 'Stop'
$inst = 'D:\LUKE\interface\install_autolink.ps1'
$tmp = Join-Path $env:TEMP ('luke_autolink_test_' + [Guid]::NewGuid().ToString('N').Substring(0, 8))
[void](New-Item -ItemType Directory -Path $tmp)
$script:fail = 0; $script:pass = 0
function Check([string]$name, [bool]$ok, [string]$detail = '') {
  if ($ok) { $script:pass++; Write-Output "PASS  $name $detail" } else { $script:fail++; Write-Output "FAIL  $name $detail" }
}
function Hash([string]$p) { (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash }
function Count([string]$p, [string]$needle) {
  $t = [IO.File]::ReadAllText($p)   # detects a byte order mark
  return ([regex]::Matches($t, [regex]::Escape($needle))).Count
}
function Run([string[]]$more) { & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $inst @more 2>&1 | Out-String }

$u8bom = [byte[]](0xEF, 0xBB, 0xBF)
$cases = @(
  @{ Name = 'utf8bom_crlf_no_final_newline'; Bytes = $u8bom + [Text.Encoding]::UTF8.GetBytes("# my profile`r`nSet-Alias ll Get-ChildItem`r`nfunction hi { 'caf" + [char]0xE9 + "' }") },
  @{ Name = 'utf8_lf_final_newline';         Bytes = [Text.Encoding]::UTF8.GetBytes("# unix style`n`$x = 1`n") },
  @{ Name = 'utf16le_crlf';                  Bytes = [byte[]](0xFF, 0xFE) + [Text.Encoding]::Unicode.GetBytes("# wide`r`n`$y = 2`r`n") },
  @{ Name = 'ansi_with_e9';                  Bytes = [Text.Encoding]::ASCII.GetBytes("# ansi ") + [byte[]](0xE9) + [Text.Encoding]::ASCII.GetBytes("`r`n`$z = 3") },
  @{ Name = 'empty_file';                    Bytes = (New-Object byte[] 0) }
)
foreach ($c in $cases) {
  $n = $c.Name
  $p = Join-Path $tmp "$n\Microsoft.PowerShell_profile.ps1"
  [void](New-Item -ItemType Directory -Path (Split-Path $p))
  [IO.File]::WriteAllBytes($p, [byte[]]$c.Bytes)
  $orig = Hash $p

  [void](Run @('-ProfilePath', $p, '-WhatIf'))
  Check "$n whatif changes nothing" ((Hash $p) -eq $orig -and @(Get-ChildItem (Split-Path $p)).Count -eq 1)

  $o = Run @('-ProfilePath', $p)
  $after1 = Hash $p
  Check "$n install adds one block" ((Count $p 'BEGIN LUKE AUTOLINK') -eq 1 -and (Count $p 'END LUKE AUTOLINK') -eq 1 -and $after1 -ne $orig)
  $bak = "$p.before-luke-autolink.bak"
  Check "$n backup equals original" ((Test-Path $bak) -and (Hash $bak) -eq $orig)
  $now = [IO.File]::ReadAllBytes($p); $was = [byte[]]$c.Bytes; $same = $now.Length -gt $was.Length
  for ($i = 0; $i -lt $was.Length -and $same; $i++) { if ($now[$i] -ne $was[$i]) { $same = $false } }
  Check "$n original bytes kept as prefix" $same

  # the file must still parse and define the function
  $tok = $null; $err = $null
  [void][Management.Automation.Language.Parser]::ParseFile($p, [ref]$tok, [ref]$err)
  Check "$n profile parses" ($err.Count -eq 0) ("errors=" + $err.Count)

  $o2 = Run @('-ProfilePath', $p)
  Check "$n second install is a no-op" ((Hash $p) -eq $after1 -and (Count $p 'BEGIN LUKE AUTOLINK') -eq 1 -and $o2 -match 'already installed' -and @(Get-ChildItem (Split-Path $p)).Count -eq 2)

  [void](Run @('-ProfilePath', $p, '-Remove', '-WhatIf'))
  Check "$n remove -WhatIf changes nothing" ((Hash $p) -eq $after1)

  [void](Run @('-ProfilePath', $p, '-Remove'))
  Check "$n remove restores original bytes" ((Test-Path $p) -and (Hash $p) -eq $orig)
  $o3 = Run @('-ProfilePath', $p, '-Remove')
  Check "$n second remove is a no-op" ((Hash $p) -eq $orig -and $o3 -match 'left alone')
}

# No profile and no folder: created, then removal deletes file and folder again.
$p = Join-Path $tmp 'missing_dir\WindowsPowerShell\Microsoft.PowerShell_profile.ps1'
[void](Run @('-ProfilePath', $p, '-WhatIf'))
Check 'missing whatif creates nothing' (-not (Test-Path (Split-Path $p)))
[void](Run @('-ProfilePath', $p))
Check 'missing created with one block' ((Test-Path $p) -and (Count $p 'BEGIN LUKE AUTOLINK') -eq 1)
$b = [IO.File]::ReadAllBytes($p)
Check 'missing new file is plain ASCII without BOM' ($b[0] -eq 0x23 -and -not ($b | Where-Object { $_ -gt 127 }))
Check 'missing no backup made (nothing to back up)' (@(Get-ChildItem (Split-Path $p)).Count -eq 1)
$h = Hash $p; [void](Run @('-ProfilePath', $p))
Check 'missing second install no-op' ((Hash $p) -eq $h)
[void](Run @('-ProfilePath', $p, '-Remove'))
Check 'missing remove deletes file and the folder it made' (-not (Test-Path $p) -and -not (Test-Path (Split-Path $p)))

# No profile, folder exists: removal deletes the file only.
$p = Join-Path $tmp 'dir_only\Microsoft.PowerShell_profile.ps1'
[void](New-Item -ItemType Directory -Path (Split-Path $p))
[void](Run @('-ProfilePath', $p)); [void](Run @('-ProfilePath', $p, '-Remove'))
Check 'dir_only remove deletes file, keeps folder' (-not (Test-Path $p) -and (Test-Path (Split-Path $p)))

# Created file that the user later adds to: removal keeps their lines and the file.
$p = Join-Path $tmp 'grown\Microsoft.PowerShell_profile.ps1'
[void](New-Item -ItemType Directory -Path (Split-Path $p))
[void](Run @('-ProfilePath', $p))
[IO.File]::AppendAllText($p, "Set-Alias g git`r`n")
[void](Run @('-ProfilePath', $p, '-Remove'))
Check 'grown remove keeps what the user added later' ((Test-Path $p) -and [IO.File]::ReadAllText($p) -ceq "Set-Alias g git`r`n")

# Existing content, user adds lines after the block, then removes.
$p = Join-Path $tmp 'edited\Microsoft.PowerShell_profile.ps1'
[void](New-Item -ItemType Directory -Path (Split-Path $p))
[IO.File]::WriteAllText($p, "# top`r`n`$a = 1")
[void](Run @('-ProfilePath', $p))
[IO.File]::AppendAllText($p, "`$b = 2`r`n")
[void](Run @('-ProfilePath', $p, '-Remove'))
Check 'edited remove leaves original + later lines' ([IO.File]::ReadAllText($p) -ceq "# top`r`n`$a = 1`$b = 2`r`n") ('got=' + ([IO.File]::ReadAllText($p) -replace "`r", '\r' -replace "`n", '\n'))

# Refresh: a different channel folder replaces the block in place; still one block; removal still exact.
$p = Join-Path $tmp 'refresh\Microsoft.PowerShell_profile.ps1'
[void](New-Item -ItemType Directory -Path (Split-Path $p))
[IO.File]::WriteAllText($p, "# keep me`r`n")
$orig = Hash $p
$alt = Join-Path $tmp "alt channel's dir"; [void](New-Item -ItemType Directory -Path $alt)
Copy-Item D:\LUKE\interface\channel\luke.mcp.json $alt
[void](Run @('-ProfilePath', $p))
$o = Run @('-ProfilePath', $p, '-ChannelDir', $alt)
Check 'refresh replaces block in place' ($o -match 'refreshed' -and (Count $p 'BEGIN LUKE AUTOLINK') -eq 1 -and (Count $p "alt channel''s dir") -eq 1)
$tok = $null; $err = $null; [void][Management.Automation.Language.Parser]::ParseFile($p, [ref]$tok, [ref]$err)
Check 'refresh still parses (apostrophe in path escaped)' ($err.Count -eq 0)
[void](Run @('-ProfilePath', $p, '-Remove'))
Check 'refresh remove restores original bytes' ((Hash $p) -eq $orig)

# Two paths in one call.
$p1 = Join-Path $tmp 'two\a.ps1'; $p2 = Join-Path $tmp 'two\b.ps1'
[void](New-Item -ItemType Directory -Path (Split-Path $p1)); [IO.File]::WriteAllText($p1, "1`r`n"); [IO.File]::WriteAllText($p2, "2`r`n")
& powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "& '$inst' -ProfilePath '$p1','$p2'" | Out-Null
Check 'two profiles in one call' ((Count $p1 'BEGIN LUKE AUTOLINK') -eq 1 -and (Count $p2 'BEGIN LUKE AUTOLINK') -eq 1)

Remove-Item -LiteralPath $tmp -Recurse -Force
Write-Output "---- installer: $script:pass passed, $script:fail failed"
if ($script:fail) { exit 1 }
