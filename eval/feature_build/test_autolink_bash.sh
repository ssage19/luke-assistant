#!/usr/bin/env bash
# Dry-run checks of the Git Bash function. Starts nothing interactive.
source /d/LUKE/interface/channel/luke_autolink.sh
pass=0; fail=0
T='"--mcp-config" "D:\LUKE\interface\channel\luke.mcp.json" "--dangerously-load-development-channels" "server:luke"'
check() { # name expected actual
  if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "PASS  $1"; else fail=$((fail+1)); echo "FAIL  $1"; echo "   want: $2"; echo "   got:  $3"; fi
}
export LUKE_LINK_DRYRUN=1 LUKE_LINK_ASSUME_TTY=1
check 'no args'        "LUKE-DRYRUN linked: claude $T"                         "$(claude)"
check '-c'             "LUKE-DRYRUN linked: claude \"-c\" $T"                  "$(claude -c)"
check 'prompt'         "LUKE-DRYRUN linked: claude \"fix the bug\" \"--model\" \"opus\" $T" "$(claude 'fix the bug' --model opus)"
check '-p hi'          'LUKE-DRYRUN plain (argument -p): claude "-p" "hi"'      "$(claude -p hi)"
check 'mcp list'       'LUKE-DRYRUN plain (subcommand mcp): claude "mcp" "list"' "$(claude mcp list)"
check '--version'      'LUKE-DRYRUN plain (argument --version): claude "--version"' "$(claude --version)"
check '--mcp-config=x' 'LUKE-DRYRUN plain (argument --mcp-config=x): claude "--mcp-config=x"' "$(claude --mcp-config=x)"
check 'LUKE_NO_LINK'   'LUKE-DRYRUN plain (LUKE_NO_LINK is set): claude'        "$(LUKE_NO_LINK=1 claude)"
unset LUKE_LINK_ASSUME_TTY
check 'not a terminal' 'LUKE-DRYRUN plain (not an interactive terminal): claude' "$(claude)"
unset LUKE_LINK_DRYRUN
v="$(claude --version)"
case "$v" in *'(Claude Code)'*) pass=$((pass+1)); echo "PASS  real --version through the function: $v" ;; *) fail=$((fail+1)); echo "FAIL  real --version: $v" ;; esac
echo "---- bash: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
