# 1.3.1 validation, step 1: every browser suite that needs a running Luke (plus "latency page" and "connect my phone
# page", which use stand-ins only), each through run_guarded131.py (phone feed and turn record held back), against the
# trial on 8750. Logs -> scratch\suite_<name>.log, summary -> scratch\suites_summary.txt
$ErrorActionPreference = 'Continue'
$env:LUKE_PAGE_FILE = 'D:/LUKE/interface/ui/index.html'
$env:PYTHONIOENCODING = 'utf-8'
$here = 'D:\LUKE\eval\validate131_build\live'
$suites = [ordered]@{
  'updates page'          = 'D:\LUKE\eval\update_build\t_updates_page.py'
  'setup wizard page'     = 'D:\LUKE\eval\wizard_build\t_wizard_page.py'
  'setup help page'       = 'D:\LUKE\eval\setuphelp_build\t_setup_help.py'
  'brain page'            = 'D:\LUKE\eval\brain_build\t_brain_page.py'
  'follow-ups'            = 'D:\LUKE\eval\takecharge_build\t_followups.py'
  'onboarding'            = 'D:\LUKE\eval\onboarding_build\t_onboarding_page.py'
  'live cards'            = 'D:\LUKE\eval\ui7_build\t_ui7_page.py'
  'motion page'           = 'D:\LUKE\eval\motion_build\t_motion_page.py'
  'pc inbox'              = 'D:\LUKE\eval\takecharge_build\t_pc_inbox.py'
  'connect my phone page' = 'D:\LUKE\eval\tailscale_build\t_tailscale_page.py'
  'latency page'          = 'D:\LUKE\eval\latency_build\t_latency_page.py'
  'board close'           = 'D:\LUKE\eval\board_close\t_board_close.py'
  'settings by voice'     = 'D:\LUKE\eval\settings_build\t_settings_page.py'
  'more settings by voice'= 'D:\LUKE\eval\settings_more_build\t_settings_more_page.py'
  'learning page'         = 'D:\LUKE\eval\learn_build\t_learn_page.py'
  'project places page'   = 'D:\LUKE\eval\newproj_build\t_roots_page.py'
  'zoom page'             = 'D:\LUKE\eval\newproj_build\t_zoom_page.py'
  'pairing QR page'       = 'D:\LUKE\eval\phoneux_build\t_pair_qr_page.py'
}
& python (Join-Path $here 'snap_state.py') 'suites_before'
$sum = @()
foreach ($n in $suites.Keys) {
  $log = Join-Path $here ("scratch\suite_" + ($n -replace '[^a-z]', '_') + ".log")
  $t0 = Get-Date
  & python (Join-Path $here 'run_guarded131.py') $suites[$n] *> $log
  $code = $LASTEXITCODE
  $okc = (Select-String -Path $log -Pattern '^\s*(ok|PASS)\b' -CaseSensitive).Count
  $bad = (Select-String -Path $log -Pattern '^\s*(FAIL|fail)\b' -CaseSensitive).Count
  $tail = (Get-Content $log -Tail 3) -join ' | '
  $sum += ("{0}: exit {1}, ok {2}, FAIL {3}, {4:N0} s :: {5}" -f $n, $code, $okc, $bad, ((Get-Date) - $t0).TotalSeconds, $tail)
}
$sum | Set-Content -Encoding utf8 (Join-Path $here 'scratch\suites_summary.txt')
& python (Join-Path $here 'snap_state.py') 'suites_after'
& python (Join-Path $here 'snap_state.py') --diff 'suites_before' 'suites_after'
$sum
