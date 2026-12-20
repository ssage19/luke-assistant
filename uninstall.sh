#!/bin/sh
# Removes Luke from this computer (2026-12-19): interface/luke_uninstall.py says every step and asks first.
#
#   ./uninstall.sh                 stop Luke, take out his Claude Code hooks, keep your data in a dated folder in your
#                                  home folder (asked), remove the program
#   ./uninstall.sh --dry-run       say what it would do, change nothing
#   ./uninstall.sh --delete-data   delete your profile, settings and memories instead of keeping them
#   ./uninstall.sh --yes           do not ask (your data is kept unless --delete-data)
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1
py=""
cfg="$root/interface/server-venv/pyvenv.cfg"
if [ -f "$cfg" ]; then
  home=$(sed -n 's/^home[[:space:]]*=[[:space:]]*//p' "$cfg" | head -n 1)
  for n in python3 python3.11 python; do
    [ -n "$home" ] && [ -x "$home/$n" ] && { py="$home/$n"; break; }
  done
fi
[ -n "$py" ] || py=$(command -v python3.11 || command -v python3) || {
  echo "Python 3 is needed to remove Luke cleanly, and none was found. Delete $root by hand."
  exit 1
}
cd "$HOME" || exit 1
exec "$py" "$root/interface/luke_uninstall.py" "$@"
