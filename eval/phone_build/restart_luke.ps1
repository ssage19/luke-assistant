# Restarts Luke's server only: stops the owner of port 8750 if (and only if) it is python running luke_server.py,
# then starts it the way CLAUDE.md says. -StopOnly leaves it down (for the "Luke is not running" hook test).
param([switch]$StopOnly, [switch]$StartOnly)
if (-not $StartOnly) {
  $c = Get-NetTCPConnection -LocalPort 8750 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($c) {
    $p = Get-CimInstance Win32_Process -Filter "ProcessId=$($c.OwningProcess)"
    if ($p.Name -in 'python.exe', 'pythonw.exe' -and $p.CommandLine -match 'luke_server\.py') { Stop-Process -Id $p.ProcessId -Force; "stopped $($p.Name) $($p.ProcessId)" }
    else { "port 8750 is owned by something that is not Luke ($($p.Name)): left alone"; exit 1 }
  } else { "nothing was listening on 8750" }
  Start-Sleep -Milliseconds 800
}
if ($StopOnly) { exit 0 }
Start-Process -FilePath "D:\LUKE\interface\server-venv\Scripts\pythonw.exe" -ArgumentList '"D:\LUKE\interface\luke_server.py"' -WorkingDirectory "D:\LUKE\interface"
$ok = $false
foreach ($i in 1..40) { try { Invoke-RestMethod -Uri http://127.0.0.1:8750/health -TimeoutSec 2 | Out-Null; $ok = $true; break } catch { Start-Sleep -Milliseconds 500 } }
$s = Invoke-RestMethod -Uri http://127.0.0.1:8750/stats -TimeoutSec 15
"up: $ok   mode: $($s.model.mode) ($($s.model.status))   events: $($s.events | ConvertTo-Json -Compress)"
$n = @(Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue).Count
"listeners on 8080: $n"
exit 0
