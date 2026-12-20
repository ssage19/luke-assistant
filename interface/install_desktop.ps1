# Installs Luke as a desktop app for this Windows account. Nothing here needs administrator rights.
#
#   .\install_desktop.ps1            add the shortcuts
#   .\install_desktop.ps1 -Remove    take them away again
#
# What it adds (three shortcuts, nothing else):
#   Desktop\Luke.lnk                       opens Luke in his own window
#   Start Menu\Programs\Luke.lnk           the same, so he shows up in Start and search
#   Start Menu\Programs\Startup\Luke (background).lnk
#                                          starts his server when you sign in, with no window. The model is NOT loaded
#                                          then: it loads when his window opens. The server is what listens for the
#                                          summon key (Ctrl+Alt+L by default; change "hotkey" in luke_state.json).
param([switch]$Remove)
$ErrorActionPreference = "Stop"
$iface   = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonw = Join-Path $iface "server-venv\Scripts\pythonw.exe"
$icon    = Join-Path $iface "ui\luke.ico"
$links = @{
  (Join-Path ([Environment]::GetFolderPath('Desktop'))  "Luke.lnk")              = @{ Args = "`"$iface\luke_app.pyw`"";    Desc = "Open Luke" }
  (Join-Path ([Environment]::GetFolderPath('Programs')) "Luke.lnk")              = @{ Args = "`"$iface\luke_app.pyw`"";    Desc = "Open Luke" }
  (Join-Path ([Environment]::GetFolderPath('Startup'))  "Luke (background).lnk") = @{ Args = "`"$iface\luke_server.py`""; Desc = "Luke's server: listens for the summon key; loads no model until his window opens" }
}
if ($Remove) {
  foreach ($path in $links.Keys) { if (Test-Path $path) { Remove-Item $path; Write-Host "removed $path" } }
  Write-Host "Luke's shortcuts are gone. His files in $iface are untouched."
  exit 0
}
if (-not (Test-Path $pythonw)) { Write-Host "Missing $pythonw" -ForegroundColor Red; exit 1 }
$shell = New-Object -ComObject WScript.Shell
foreach ($path in $links.Keys) {
  $l = $shell.CreateShortcut($path)
  $l.TargetPath = $pythonw
  $l.Arguments = $links[$path].Args
  $l.WorkingDirectory = $iface
  $l.Description = $links[$path].Desc
  if (Test-Path $icon) { $l.IconLocation = "$icon,0" }
  $l.Save()
  Write-Host "added   $path"
}
Write-Host "`nLuke is installed. Open him from the Desktop or Start, or press the summon key once his server is running."
