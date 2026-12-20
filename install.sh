#!/bin/sh
# Luke's installer for Linux and macOS (2026-12-18, docs/setup-contract.md): install.bat's steps with this system's
# tools. Safe to run again: it skips what is already there.
#
#   ./install.sh              check, install what is missing (asking first for anything outside Luke's folder),
#                             set Luke up, start him and open his window
#   ./install.sh --dry-run    say what it would do, change nothing
#   ./install.sh --yes        do not ask (still says what it installs and why)
#
# Outside Luke's folder it only ever installs Python 3.11 (Homebrew on macOS; apt or dnf on Linux, which ask for your
# password through sudo) and Claude Code (Anthropic's official installer, into ~/.local/bin), each after a yes.
# LUKE_INSTALL_PRETEND="python claude" (with --dry-run only) acts as if those were missing: for the tests.
#
# One-line install (2026-12-19), when there is no Luke folder beside this script:
#
#   curl -fsSL https://raw.githubusercontent.com/ssage19/luke-assistant/main/install.sh | bash
#   curl -fsSL .../install.sh | bash -s -- --dir ~/luke --dry-run
#
# finds LUKE's newest GitHub release, downloads luke-<version>.zip, checks it against the SHA-256 the release
# publishes, checks every entry lands inside the folder, unpacks it into ~/.local/share/luke (or --dir / LUKE_DIR) and
# runs that folder's install.sh (the steps below). Options: --dir <folder>, --git (clone at the release tag instead),
# --dry-run, --yes, --version x.y.z (or LUKE_DIR, LUKE_GIT=1, LUKE_DRY_RUN=1, LUKE_YES=1, LUKE_VERSION). Needs curl, and
# sha256sum or shasum, and unzip or python3. Nothing else is downloaded and nothing is piped to a shell.
# Tests only: LUKE_INSTALL_API / LUKE_INSTALL_ASSETS (a stand-in on http://127.0.0.1:<port>).

luke_here() { [ -f "$1/interface/setup.py" ] && [ -f "$1/VERSION" ]; }

luke_bootstrap() {
  repo="ssage19/luke-assistant"; api="https://api.github.com"; assets="https://github.com"
  dir="${LUKE_DIR-}"; usegit="${LUKE_GIT-}"; bdry="${LUKE_DRY_RUN-}"; byes="${LUKE_YES-}"; want="${LUKE_VERSION-}"
  while [ $# -gt 0 ]; do
    case "$1" in
      --dir) dir="$2"; shift ;;
      --git) usegit=1 ;;
      --dry-run) bdry=1 ;;
      --yes|-y) byes=1 ;;
      --version) want="$2"; shift ;;
      -h|--help) echo "install.sh [--dir <folder>] [--git] [--dry-run] [--yes] [--version x.y.z]"; return 0 ;;
      *) echo "unknown option: $1" >&2; return 2 ;;
    esac
    shift
  done
  proto="--proto =https --proto-redir =https"
  if [ -n "${LUKE_INSTALL_API-}" ]; then
    case "$LUKE_INSTALL_API" in http://127.0.0.1:[0-9]*) ;; *) echo "LUKE_INSTALL_API is for the tests only"; return 2 ;; esac
    api="$LUKE_INSTALL_API"; assets="${LUKE_INSTALL_ASSETS:-$api}"; proto=""
    case "$assets" in http://127.0.0.1:[0-9]*) ;; *) echo "LUKE_INSTALL_ASSETS is for the tests only"; return 2 ;; esac
  fi
  [ -n "$dir" ] || dir="${XDG_DATA_HOME:-$HOME/.local/share}/luke"
  case "$dir" in /*) ;; *) dir="$(pwd)/$dir" ;; esac
  [ -n "$bdry" ] && echo "[dry run] Nothing will be installed or changed; each step says what it would do."
  echo "LUKE: installing into $dir"
  echo
  tty_in() { if [ -r /dev/tty ] && (: </dev/tty) 2>/dev/null; then sh "$@" </dev/tty; else sh "$@"; fi; }

  if luke_here "$dir"; then
    echo "LUKE is already in $dir. He updates himself (Settings > Updates); running his installer again to repair."
    [ -n "$bdry" ] && { echo "[dry run] would run: $dir/install.sh"; return 0; }
    tty_in "$dir/install.sh" ${byes:+--yes}
    return $?
  fi
  if [ -d "$dir" ] && [ -n "$(ls -A "$dir" 2>/dev/null)" ]; then
    echo "Stopped: $dir already holds other files. Choose an empty folder with --dir (or LUKE_DIR)."
    return 1
  fi
  command -v curl >/dev/null 2>&1 || { echo "Stopped: curl is needed to download LUKE."; return 1; }
  if command -v sha256sum >/dev/null 2>&1; then sha="sha256sum"
  elif command -v shasum >/dev/null 2>&1; then sha="shasum -a 256"
  else echo "Stopped: sha256sum or shasum is needed to check the download."; return 1; fi

  echo "1. Finding LUKE's newest release on GitHub (github.com/$repo)"
  tmp=$(mktemp -d 2>/dev/null || mktemp -d -t luke) || { echo "Stopped: no temporary folder."; return 1; }
  if [ -n "$want" ]; then url="$api/repos/$repo/releases/tags/v$want"; else url="$api/repos/$repo/releases/latest"; fi
  # shellcheck disable=SC2086
  code=$(curl -sSL $proto -A luke-installer/1 -H "Accept: application/vnd.github+json" -o "$tmp/release.json" -w '%{http_code}' "$url") || code=000
  if [ "$code" = 404 ]; then
    echo "   GitHub has no public release of LUKE to download (the repository may still be private)."
    echo "   If you have access, clone it instead:  git clone https://github.com/$repo.git  then run its install.sh."
    rm -rf "$tmp"; return 1
  elif [ "$code" != 200 ]; then
    echo "   I couldn't reach GitHub (answer: $code). Check the connection and run the line again."
    rm -rf "$tmp"; return 1
  fi
  tag=$(tr -d '\n\r' <"$tmp/release.json" | sed -n 's/.*"tag_name"[[:space:]]*:[[:space:]]*"\(v[0-9]*\.[0-9]*\.[0-9]*\)".*/\1/p')
  [ -n "$tag" ] || { echo "   The release's tag is not a version I understand."; rm -rf "$tmp"; return 1; }
  ver=${tag#v}
  echo "   LUKE $ver"
  echo

  if [ -n "$usegit" ]; then
    if command -v git >/dev/null 2>&1; then
      echo "2. Cloning the repository at $tag (git)"
      rm -rf "$tmp"
      if [ -n "$bdry" ]; then echo "   [dry run] would run: git clone --branch $tag https://github.com/$repo.git $dir"
      else git clone --quiet --branch "$tag" "https://github.com/$repo.git" "$dir" || { echo "   git clone failed (above)."; return 1; }; fi
      luke_setup_step "$dir"
      return $?
    fi
    echo "   git is not installed; using the release package instead."
  fi

  zname="luke-$ver.zip"
  zurl="$assets/$repo/releases/download/$tag/$zname"
  for u in "$zurl" "$zurl.sha256"; do
    grep -F "\"$u\"" "$tmp/release.json" >/dev/null 2>&1 || {
      echo "   The release has no ${u##*/} of $repo's own, so it can't be installed this way. Clone it with git instead."
      rm -rf "$tmp"; return 1; }
  done
  echo "2. Downloading $zname and checking it against the SHA-256 the release publishes"
  # shellcheck disable=SC2086
  if ! curl -fsSL $proto -A luke-installer/1 -o "$tmp/$zname" "$zurl" || ! curl -fsSL $proto -A luke-installer/1 -o "$tmp/$zname.sha256" "$zurl.sha256"; then
    echo "   The download failed. Run the line again."; rm -rf "$tmp"; return 1
  fi
  published=$(tr 'A-F' 'a-f' <"$tmp/$zname.sha256" | awk '{print $1; exit}')
  got=$($sha "$tmp/$zname" | awk '{print $1}')
  if [ "${#published}" -ne 64 ] || [ "$got" != "$published" ]; then
    echo "   Refused: the download does not match its published checksum. Nothing was installed."
    rm -rf "$tmp"; return 1
  fi
  echo "   checksum matches"
  echo

  echo "3. Unpacking into $dir"
  if command -v unzip >/dev/null 2>&1; then
    names=$(unzip -Z1 "$tmp/$zname") || { echo "   The package can't be read."; rm -rf "$tmp"; return 1; }
  elif command -v python3 >/dev/null 2>&1; then
    names=$(python3 -I -c 'import sys,zipfile; print("\n".join(zipfile.ZipFile(sys.argv[1]).namelist()))' "$tmp/$zname") || { echo "   The package can't be read."; rm -rf "$tmp"; return 1; }
  else
    echo "Stopped: unzip or python3 is needed to unpack LUKE."; rm -rf "$tmp"; return 1
  fi
  bad=$(printf '%s\n' "$names" | grep -E '^/|^[A-Za-z]:|\\|(^|/)\.\.(/|$)' | head -n 1)
  if [ -n "$bad" ]; then
    echo "   Refused: the package holds an unsafe entry ($bad). Nothing was installed."; rm -rf "$tmp"; return 1
  fi
  if printf '%s\n' "$names" | grep -v "^luke-$ver/" | grep -q .; then
    echo "   Refused: the package has entries outside luke-$ver/. Nothing was installed."; rm -rf "$tmp"; return 1
  fi
  if [ -n "$bdry" ]; then
    echo "   [dry run] every entry is safe; would unpack $(printf '%s\n' "$names" | grep -c .) entries into $dir"
    rm -rf "$tmp"
    luke_setup_step "$dir"
    return $?
  fi
  parent=$(dirname -- "$dir")
  mkdir -p "$parent" || { rm -rf "$tmp"; return 1; }
  stage="$parent/.luke-unpack-$$"
  rm -rf "$stage"; mkdir -p "$stage"
  if command -v unzip >/dev/null 2>&1; then unzip -q "$tmp/$zname" -d "$stage"
  else python3 -I -c 'import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$tmp/$zname" "$stage"; fi \
    || { echo "   Unpacking failed. Nothing was installed."; rm -rf "$tmp" "$stage"; return 1; }
  luke_here "$stage/luke-$ver" || { echo "   The package is not laid out as LUKE expects."; rm -rf "$tmp" "$stage"; return 1; }
  [ -d "$dir" ] && rmdir "$dir"
  mv "$stage/luke-$ver" "$dir" || { rm -rf "$tmp" "$stage"; return 1; }
  rm -rf "$tmp" "$stage"
  mkdir -p "$dir/interface/update"
  files=$(cd "$dir" && find . -type f | sed 's|^\./||' | LC_ALL=C sort | sed 's/\\/\\\\/g; s/"/\\"/g; s/.*/"&"/' | paste -sd, -)
  printf '{"version": "%s", "files": [%s], "t": %s}\n' "$ver" "$files" "$(date +%s)" >"$dir/interface/update/installed.json"
  echo "   $(cd "$dir" && find . -type f | grep -c .) files"
  echo
  luke_setup_step "$dir"
}

luke_setup_step() {
  echo "4. Setting LUKE up: $1/install.sh (Python 3.11, Claude Code, his libraries and voices; it asks first)"
  if [ -n "$bdry" ]; then
    echo "   [dry run] would run: $1/install.sh${byes:+ --yes}"
    echo
    echo "[dry run] done: nothing was changed."
    return 0
  fi
  tty_in "$1/install.sh" ${byes:+--yes}
  rc=$?
  if [ $rc -eq 0 ]; then echo "LUKE is installed in $1. To remove him later: $1/uninstall.sh"
  else echo "Setup stopped (above). Run $1/install.sh again once that is sorted; finished parts are skipped."; fi
  return $rc
}

here=$(CDPATH= cd -- "$(dirname -- "$0")" 2>/dev/null && pwd)
if [ -z "$here" ] || ! luke_here "$here"; then
  luke_bootstrap "$@"
  exit $?
fi

root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1
iface="$root/interface"
dry=""; yes=""
for a in "$@"; do
  case "$a" in
    --dry-run) dry=1 ;;
    --yes|-y) yes=1 ;;
    -h|--help) echo "install.sh [--dry-run] [--yes]"; exit 0 ;;
    *) echo "unknown option: $a" >&2; exit 2 ;;
  esac
done
pretend=""
[ -n "$dry" ] && pretend="${LUKE_INSTALL_PRETEND-}"

fail() {
  echo
  echo "Luke is not installed yet. Nothing that was finished needs doing again: run ./install.sh once the line above is sorted."
  exit 1
}
ask() {
  [ -n "$yes" ] && return 0
  printf '%s [y/N] ' "$1"
  read -r answer || return 1
  case "$answer" in y|Y|yes|YES) return 0 ;; *) return 1 ;; esac
}
missing() { case " $pretend " in *" $1 "*) return 0 ;; *) return 1 ;; esac; }

[ -n "$dry" ] && echo "[dry run] Nothing will be changed; each step says what it would do."
echo "Luke: installing in $root"
echo

# ---- 1. Python 3.11 ---------------------------------------------------------------------------------------------
echo "1. Python 3.11 (Luke's server runs on it)"
py=""
if ! missing python; then
  for c in python3.11 python3; do
    p=$(command -v "$c" 2>/dev/null) || continue
    if "$p" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 11))' 2>/dev/null; then py=$p; break; fi
  done
fi
if [ -n "$py" ]; then
  echo "   found: $py"
else
  if [ "$(uname -s)" = Darwin ]; then
    cmd="brew install python@3.11"
    have=$(command -v brew)
    why="Homebrew is not installed: get Python 3.11 from https://www.python.org/downloads/ and run ./install.sh again."
  elif command -v apt-get >/dev/null 2>&1; then
    cmd="sudo apt-get install -y python3.11 python3.11-venv"
    have=1
    why=""
  elif command -v dnf >/dev/null 2>&1; then
    cmd="sudo dnf install -y python3.11"
    have=1
    why=""
  else
    cmd=""; have=""
    why="I don't know this system's package manager: install Python 3.11 (with venv), then run ./install.sh again."
  fi
  echo "   not found. Luke needs Python 3.11${cmd:+; this installs it:}"
  [ -n "$cmd" ] && echo "     $cmd"
  if [ -n "$dry" ]; then
    echo "   [dry run] would ask, then run that"
    py=python3.11
  else
    [ -n "$have" ] && [ -n "$cmd" ] || { echo "   $why"; fail; }
    ask "   Install Python 3.11 now?" || { echo "   Stopped: Luke cannot run without Python 3.11."; fail; }
    sh -c "$cmd" || { echo "   The install failed (above). If your system has no python3.11 package, install it another way (for example: uv python install 3.11)."; fail; }
    py=$(command -v python3.11) || { echo "   python3.11 is still not found. Open a new terminal and run ./install.sh again."; fail; }
    echo "   installed"
  fi
fi
echo

# ---- 2. Claude Code ---------------------------------------------------------------------------------------------
echo "2. Claude Code (how Luke reaches Claude with your account or an API key, and the sessions he manages)"
cc=""
if ! missing claude; then
  cc=$(command -v claude 2>/dev/null)
  [ -z "$cc" ] && [ -x "$HOME/.local/bin/claude" ] && cc="$HOME/.local/bin/claude"
fi
if [ -n "$cc" ]; then
  echo "   found: $cc"
else
  echo "   not found. Anthropic's official installer puts it in ~/.local/bin (no administrator rights):"
  echo "     curl -fsSL https://claude.ai/install.sh | bash"
  echo "   You can skip it if Luke will use another model (an OpenAI or Gemini key, or a model on this PC)."
  if [ -n "$dry" ]; then
    echo "   [dry run] would ask, then run that"
  elif ask "   Install Claude Code now?"; then
    if command -v curl >/dev/null 2>&1 && curl -fsSL https://claude.ai/install.sh | bash; then
      echo "   installed. You sign in from Luke's first-run setup."
    else
      echo "   The installer did not finish (curl is needed). Luke's setup can try again later."
    fi
  else
    echo "   skipped: choose another model in Luke's first-run setup, or run ./install.sh again later"
  fi
fi
echo

# ---- 3. Luke's environment and speech models ---------------------------------------------------------------------
echo "3. Luke's environment, libraries and speech models (interface/setup.py; several minutes the first time)"
if [ -n "$dry" ]; then
  echo "   [dry run] would run: $py $iface/setup.py --no-profile"
else
  "$py" "$iface/setup.py" --no-profile || { echo "   Setup stopped with an error (above). Fix that, then run ./install.sh again: finished parts are skipped."; fail; }
fi
echo

# ---- 4. Shortcuts --------------------------------------------------------------------------------------------------
echo "4. Shortcuts: none on this system (the desktop shortcut and global hotkeys are Windows only); interface/luke.sh starts him"
echo

# ---- 5. Start Luke and open his window --------------------------------------------------------------------------
echo "5. Starting Luke and opening his window; his first-run setup takes it from there"
if [ -n "$dry" ]; then
  echo "   [dry run] would run: $iface/luke.sh start"
  echo
  echo "[dry run] done: nothing was changed."
  exit 0
fi
[ -x "$iface/server-venv/bin/python" ] || { echo "   The environment is missing (step 3 did not finish). Run ./install.sh again."; fail; }
sh "$iface/luke.sh" start || { echo "   Luke did not start. $iface/server-venv/bin/python $iface/doctor.py says why."; fail; }
echo
echo "Done. Luke is at http://127.0.0.1:8750"
