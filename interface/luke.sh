#!/bin/sh
# Brings LUKE up on Linux and macOS: his server in the background (log in interface/logs/luke-server.log) and his page.
#
#   interface/luke.sh                 start him (if he is not running) and open the page
#   interface/luke.sh stop            stop him: his server (:8750) and the local model server (:8080), found by port
#   interface/luke.sh restart         stop, then start
#   interface/luke.sh status          is he answering, and what holds his ports
#   interface/luke.sh start --foreground   run the server in this terminal instead (Ctrl+C stops it)
#   options for start: --no-open (do not open the page)
#
# All the work is done by luke_ctl.py (the same on Windows, where luke.ps1 and stop_luke.ps1 call it).
# Never stops anything by name: other programs and sessions share this machine.
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1
py="$here/server-venv/bin/python"
if [ ! -x "$py" ]; then
  echo "server-venv is missing: run  python3.11 $here/setup.py  first." >&2
  py=$(command -v python3 || command -v python) || exit 1
fi
case "${1-}" in
  start|stop|restart|status) action=$1; shift ;;
  *) action=start ;;
esac
exec "$py" "$here/luke_ctl.py" "$action" "$@"
