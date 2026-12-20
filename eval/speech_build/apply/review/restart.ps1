# Restarts LUKE's server: stops only the owner of port 8750, starts it as CLAUDE.md says.
$c = Get-NetTCPConnection -LocalPort 8750 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique
foreach ($id in $c) { $p = Get-Process -Id $id; if ($p.ProcessName -in "python","pythonw") { Stop-Process -Id $id -Force; "stopped $($p.ProcessName) $id" } }
Start-Sleep -Seconds 2
Start-Process -FilePath "D:\LUKE\interface\server-venv\Scripts\pythonw.exe" -ArgumentList "D:\LUKE\interface\luke_server.py" -WorkingDirectory "D:\LUKE\interface"
Start-Sleep -Seconds 7
"now on 8750: " + (Get-NetTCPConnection -LocalPort 8750 -State Listen | Select-Object -ExpandProperty OwningProcess)
"on 8080: " + (Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue | Measure-Object).Count
