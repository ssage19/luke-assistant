# Brings LUKE up by hand, with a visible console: his server + the browser. (Day to day: Ctrl+Alt+L or the Luke shortcut.)
# Everything is pre-configured — no settings to touch.
# The work is done by luke_ctl.py (the same on Linux and macOS, where interface/luke.sh calls it): it starts his
# server on :8750 in a PowerShell console you can watch (if it is not running yet), waits for it, and opens the HUD.
# The model is not loaded here: it loads when his page opens and is released ten minutes after the last page closes.
$ErrorActionPreference = "Stop"
$iface = $PSScriptRoot                     # the folder this script is in
& "$iface\server-venv\Scripts\python.exe" "$iface\luke_ctl.py" start @args
exit $LASTEXITCODE
