# bash/zsh version of the PowerShell block added by install_autolink.ps1: makes "claude" link to Luke.
# Works in Git Bash on Windows and in bash or zsh on Linux and macOS.
# NOT installed anywhere. To use it, add this one line to ~/.bashrc (or ~/.zshrc) yourself:
#     source /path/to/luke/interface/channel/luke_autolink.sh
# Skip it once with LUKE_NO_LINK=1. LUKE_LINK_DRYRUN=1 prints the command instead of running it.
# luke.mcp.json beside this file is written by Luke's server when it starts (it needs Node.js for the channel).
if [ -n "${ZSH_VERSION-}" ]; then eval '_luke_src=${(%):-%x}'; else _luke_src=${BASH_SOURCE[0]}; fi
if _LUKE_CHANNEL_DIR="$(cd "$(dirname "$_luke_src")" && pwd -W 2>/dev/null)"; then
  _LUKE_SEP='\'                                     # Git Bash: Claude Code is a Windows program, give it a Windows path
else
  _LUKE_CHANNEL_DIR="$(cd "$(dirname "$_luke_src")" && pwd)"
  _LUKE_SEP='/'
fi
unset _luke_src
claude() {
  local dir="$_LUKE_CHANNEL_DIR" why='' a
  local cfg="$dir${_LUKE_SEP}luke.mcp.json"
  if [ -n "$LUKE_NO_LINK" ]; then why='LUKE_NO_LINK is set'
  else
    case "${1-}" in
      mcp|auth|doctor|update|upgrade|install|plugin|plugins|agents|attach|logs|rm|stop|kill|respawn|purge|setup-token|import|gateway|auto-mode|ultrareview)
        why="subcommand $1" ;;
    esac
    if [ -z "$why" ]; then
      for a in "$@"; do
        case "$a" in
          -p|--print|--version|-v|--help|-h|--mcp-config|--mcp-config=*|--bare|--safe-mode) why="argument $a"; break ;;
        esac
      done
    fi
  fi
  if [ -z "$why" ] && { [ ! -f "$cfg" ] || [ ! -f "$dir${_LUKE_SEP}luke_channel.mjs" ]; }; then why="Luke's channel files are missing"; fi
  if [ -z "$why" ] && [ -z "$LUKE_LINK_ASSUME_TTY" ] && { [ ! -t 0 ] || [ ! -t 1 ]; }; then why='not an interactive terminal'; fi
  if [ -n "$why" ]; then
    if [ -n "$LUKE_LINK_DRYRUN" ]; then printf 'LUKE-DRYRUN plain (%s): claude' "$why"; [ $# -gt 0 ] && printf ' "%s"' "$@"; echo; return 0; fi
    command claude "$@"
  else
    # Luke's two options go after your own arguments: each takes a list and would swallow a prompt placed after it.
    set -- "$@" --mcp-config "$cfg" --dangerously-load-development-channels server:luke
    if [ -n "$LUKE_LINK_DRYRUN" ]; then printf 'LUKE-DRYRUN linked: claude'; printf ' "%s"' "$@"; echo; return 0; fi
    command claude "$@"
  fi
}
