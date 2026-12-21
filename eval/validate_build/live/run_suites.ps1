# Check 2b: the browser suites that need a running Luke, against the trial on the 1.3 RC, each through run_guarded.py
# (the phone feed held back). Logs -> scratch\suite_<name>.log, summary -> scratch\suites_summary.txt
$ErrorActionPreference = 'Continue'
$env:LUKE_PAGE_FILE = 'D:/LUKE/interface/ui/index.html'
$env:PYTHONIOENCODING = 'utf-8'
$here = 'D:\LUKE\eval\validate_build\live'
$suites = [ordered]@{
  'live cards'  = 'D:\LUKE\eval\ui7_build\t_ui7_page.py'
  'brain page'  = 'D:\LUKE\eval\brain_build\t_brain_page.py'
  'follow-ups'  = 'D:\LUKE\eval\takecharge_build\t_followups.py'
  'onboarding'  = 'D:\LUKE\eval\onboarding_build\t_onboarding_page.py'
  'motion page' = 'D:\LUKE\eval\motion_build\t_motion_page.py'
  'pc inbox'    = 'D:\LUKE\eval\takecharge_build\t_pc_inbox.py'
}
$sum = @()
foreach ($n in $suites.Keys) {
  $log = Join-Path $here ("scratch\suite_" + ($n -replace '[^a-z]', '_') + ".log")
  $t0 = Get-Date
  & python (Join-Path $here 'run_guarded.py') $suites[$n] *> $log
  $code = $LASTEXITCODE
  $okc = (Select-String -Path $log -Pattern '^ok ' -CaseSensitive).Count
  $bad = (Select-String -Path $log -Pattern '^FAIL' -CaseSensitive).Count
  $sum += ("{0}: exit {1}, ok {2}, FAIL {3}, {4:N0} s" -f $n, $code, $okc, $bad, ((Get-Date) - $t0).TotalSeconds)
}
$sum | Set-Content (Join-Path $here 'scratch\suites_summary.txt')
$sum
