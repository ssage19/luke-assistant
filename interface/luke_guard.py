"""Luke's away guard: a Claude Code PreToolUse hook for Bash and PowerShell (installed by install_away_guard.py).

While away mode is on (interface\\luke_away.json, switched from the phone or Luke's window), a command that could do
lasting damage is sent to the permission prompt even in auto mode ({"permissionDecision": "ask"}): the session waits,
the prompt shows on the phone, and the user answers it there or at the PC. Everything else, and everything while away
mode is off, gets no answer from this hook at all, so the session's own permission rules decide as before.
Standard library only; run as  python -I -S -B luke_guard.py  so nothing from the project folder is ever loaded.
Never fails closed by accident: any error prints nothing and exits 0.

How a command is judged (1.3.1): it is split into its words as the shell would split them (quotes, continued lines,
$( ), here-documents, pipes), and the program, its subcommand and its options are looked at wherever they stand:
"git -C x push -fu", "rm build -rf", "ri build -r". Words that are only text (a commit message, a search, a note
written to a file) are not commands. It is a list of known commands, not a sandbox: a script that deletes, or a
delete made some other way, passes. What cannot be split, or takes too long to judge, falls back to the plain patterns in
RISKY: Claude Code gives this hook 5 seconds and lets the command through after that.
"""
import json
import os
import re
import sys
import time

AWAY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "luke_away.json")
LOGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")     # the record (1.3): timeline.jsonl

# The plain patterns: for text that cannot be split into words, and for luke_rules (which never offers a rule for these)
RISKY = [
    (r"\bgit\s+push\b[^\n;&|]*(?:\s-f\b|--force\b|--force-with-lease\b|--delete\b|\s:\S)", "a force push or a deleted remote branch"),
    (r"\bgit\s+reset\s+[^\n;&|]*--hard\b", "a hard reset (throws away changes)"),
    (r"\bgit\s+clean\s+[^\n;&|]*-[a-z]*f", "git clean (deletes untracked files)"),
    (r"\bgit\s+branch\s+[^\n;&|]*-D\b", "a forced branch delete"),
    (r"\bgit\s+(?:checkout|restore)\s+(?:--\s+)?\.(?:\s|$)", "discarding all uncommitted changes"),
    (r"\bgit\s+filter-(?:branch|repo)\b|\bgit\s+rebase\b[^\n;&|]*\s(?:main|master)\b", "rewriting history"),
    (r"\brm\s+(?:-[a-zA-Z]*[rR][a-zA-Z]*\s|--recursive\b)", "a recursive delete"),
    (r"\bRemove-Item\b[^\n;|]*-Recurse\b|\b(?:rd|rmdir)\s+/s\b|\bdel\s+[^\n]*?/s\b", "a recursive delete"),
    (r"\b(?:npm|pnpm|yarn)\s+publish\b|\btwine\s+upload\b|\bcargo\s+publish\b|\bgh\s+release\s+create\b|\bvsce\s+publish\b",
     "publishing a package or release"),
    (r"\bgh\s+repo\s+(?:delete|archive|edit\s[^\n]*--visibility)\b", "changing or deleting a GitHub repository"),
    (r"\bDROP\s+(?:TABLE|DATABASE|SCHEMA)\b|\bTRUNCATE\s+TABLE\b", "dropping database data"),
    (r"\b(?:curl|wget|iwr|irm|Invoke-WebRequest|Invoke-RestMethod)\b[^\n]*\|\s*(?:sh|bash|iex|Invoke-Expression)\b",
     "running a script straight from the internet"),
    (r"\bshutdown(?:\.exe)?\s+[/-][srhpf]\b|\b(?:Stop-Computer|Restart-Computer|Clear-Disk|Format-Volume|diskpart)\b|\bformat\s+[A-Za-z]:",
     "shutting down or formatting a drive"),
]

# ---------------------------------------------------------------- splitting a command into words
# mode: "sh" (Bash and the like), "ps" (PowerShell), "cmd" (what cmd /c is given)
_RUN = re.compile(r"[^\s\\'\"`$|&;(){}<>#@^]+")                # nothing in here means anything to a shell
_DQ_RUN = re.compile(r"[^\"\\$`]+")
_DOC = re.compile(r"<<(-?)[ \t]*(?:'([^'\n]+)'|\"([^\"\n]+)\"|\\?([^\s;|&()<>'\"]+))")
_ANSI = re.compile(r"'((?:[^'\\]|\\.)*)'", re.S)
_TICKS = re.compile(r"((?:[^`\\]|\\.)*)`", re.S)
_PS_TEXT = re.compile(r"@(['\"])[ \t]*\r?\n")
DEEP = 12
SECONDS = 2.0                        # for judging a command; then the plain patterns decide
SPOTS = 20                           # programs looked at along one command's words; with more, the patterns are asked too
_JOB = {"end": 0.0, "seen": {}, "cut": False}      # the command being judged: its time limit, what is judged already


class _Slow(Exception):
    """Judging took longer than SECONDS."""


class _Cmd:
    """One simple command: its words, which of them were quoted, the commands inside $( ) and the like, and what it is
    given to read (<<EOF, <<<) and the file its output goes to."""
    __slots__ = ("words", "quoted", "nested", "stdin", "out")

    def __init__(self):
        self.words, self.quoted, self.nested, self.stdin, self.out = [], [], [], "", ""


class _Reader:
    """all: every pipeline in the text, the nested ones included, each a list of _Cmd. ok: False when it did not split
    cleanly (a quote or bracket left open)."""

    def __init__(self, text, mode):
        if mode == "ps":                              # PowerShell takes the typographic quotes as quotes
            text = re.sub("[\u2018\u2019\u201a\u201b]", "'", re.sub("[\u201c\u201d\u201e]", '"', text))
        self.s, self.mode, self.all, self.ok = text, mode, [], True

    def nest(self, i, stop, cmd, depth):
        """The commands inside a bracket that opened just before i: read, and noted as belonging to cmd."""
        start = len(self.all)
        i = self.read(i, stop, depth + 1)
        cmd.nested += self.all[start:]
        return i

    def ticks(self, i, cmd, depth):
        """`...` in Bash. i is just after the first one."""
        m = _TICKS.match(self.s, i)
        if not m or depth >= DEEP:
            self.ok = False
            return len(self.s)
        r = _Reader(re.sub(r"\\([\\`$])", r"\1", m.group(1)), "sh")
        r.read(0, "", depth + 1)
        self.ok = self.ok and r.ok
        self.all += r.all
        cmd.nested += r.all
        return m.end()

    def dquote(self, i, word, cmd, depth):
        """The rest of a "..." that opened just before i."""
        s, n, mode = self.s, len(self.s), self.mode
        while i < n:
            m = _DQ_RUN.match(s, i)
            if m:
                word.append(m.group())
                i = m.end()
                continue
            c, d = s[i], s[i + 1:i + 2]
            if c == '"':
                if mode == "ps" and d == '"':
                    word.append('"')
                    i += 2
                    continue
                return i + 1
            if c == "\\" and mode == "sh" and d:
                word.append("" if d == "\n" else d if d in "\"\\$`" else c + d)
                i += 2
            elif c == "`" and mode == "ps" and d:
                word.append(d)
                i += 2
            elif c == "`" and mode == "sh":
                i = self.ticks(i + 1, cmd, depth)
            elif c == "$" and d == "(" and mode != "cmd":
                word.append("$()")
                i = self.nest(i + 2, ")", cmd, depth)
            else:
                word.append(c)
                i += 1
        self.ok = False
        return n

    def body(self, i, cmd, delim, tabs):
        """A here-document's lines from i, given to cmd. -> where they end."""
        m = re.compile(r"^" + (r"\t*" if tabs else "") + re.escape(delim) + r"\r?$", re.M).search(self.s, i)
        if not m:
            self.ok = False
            cmd.stdin += self.s[i:]
            return len(self.s)
        cmd.stdin += self.s[i:m.start()]
        return m.end()

    def read(self, i=0, stop="", depth=0):
        """Commands from i up to the closing bracket `stop` (or the end). -> where it stopped."""
        s, n, mode = self.s, len(self.s), self.mode
        if depth > DEEP:
            self.ok = False
            return n
        esc = {"sh": "\\", "ps": "`", "cmd": "^"}[mode]
        pipe, cmd, docs = [], _Cmd(), []
        word, quoted, target, piped = None, False, "", False

        def end_word():
            nonlocal word, quoted, target
            if word is not None:
                w = "".join(word)
                if target == "read":
                    cmd.stdin += w + "\n"
                elif target == "out":
                    cmd.out = w
                elif not target:
                    cmd.words.append(w)
                    cmd.quoted.append(quoted)
                target = ""
            word, quoted = None, False

        def end_cmd(link=False):
            nonlocal cmd, pipe, target, piped
            end_word()
            target, piped = "", link
            if cmd.words or cmd.nested or cmd.stdin:
                pipe.append(cmd)
                cmd = _Cmd()
            if not link and pipe:
                self.all.append(pipe)
                pipe = []

        while i < n:
            m = _RUN.match(s, i)
            if m:
                word = word if word is not None else []
                word.append(m.group())
                i = m.end()
                continue
            c, d = s[i], s[i + 1:i + 2]
            if c == "\n":
                if not (piped and word is None and not cmd.words):      # "a |" goes on on the next line
                    end_cmd()
                i += 1
                for doc in docs:
                    i = self.body(i, *doc)
                docs = []
            elif c.isspace():
                end_word()
                i += 1
            elif c == esc:
                if s.startswith(("\n", "\r\n"), i + 1):                 # a line that goes on on the next one
                    if mode == "ps":
                        end_word()
                    i += 2 if d == "\n" else 3
                else:
                    # \rm and C:\tools\rm keep their backslash (the program's name is what comes after it)
                    word = word if word is not None else []
                    word.append(c + d if mode == "sh" and d.isalnum() else d)
                    i += 2
            elif c == "'" and mode != "cmd":
                j = s.find("'", i + 1)
                self.ok = self.ok and j >= 0
                word, quoted = (word if word is not None else []), True
                word.append(s[i + 1:j if j >= 0 else n])
                i = j + 1 if j >= 0 else n
            elif c == '"':
                word, quoted = (word if word is not None else []), True
                i = self.dquote(i + 1, word, cmd, depth)
            elif c == "`" and mode == "sh":
                word = word if word is not None else []
                word.append("$()")
                i = self.ticks(i + 1, cmd, depth)
            elif c == "$":
                word = word if word is not None else []
                m = _ANSI.match(s, i + 1) if mode == "sh" and d == "'" else None
                if m:
                    word.append(m.group(1))
                    quoted, i = True, m.end()
                elif d == "(" and mode != "cmd":
                    word.append("$()")
                    i = self.nest(i + 2, ")", cmd, depth)
                elif d == "{" and mode != "cmd":
                    j = s.find("}", i)
                    self.ok = self.ok and j >= 0
                    word.append(s[i:j + 1 if j >= 0 else n])
                    i = j + 1 if j >= 0 else n
                else:
                    word.append(c)
                    i += 1
            elif c in ")}" and c == stop:
                end_cmd()
                return i + 1
            elif c == "(" and mode != "cmd" or c == "{" and mode == "ps":
                word = word if word is not None else []
                word.append("()" if c == "(" else "{}")
                i = self.nest(i + 1, ")" if c == "(" else "}", cmd, depth)
            elif c in "()" or word is None and (c == "}" or c == "{" and (not d or d.isspace())):
                end_cmd()
                i += 1
            elif c == "#" and word is None and mode != "cmd":
                j = s.find("\n", i)
                i = j if j >= 0 else n
            elif c == "@" and mode == "ps" and word is None and _PS_TEXT.match(s, i):
                m = _PS_TEXT.match(s, i)
                j = s.find("\n" + m.group(1) + "@", m.end() - 1)
                self.ok = self.ok and j >= 0
                word, quoted = [s[m.end():j if j >= 0 else n]], True
                i = j + 3 if j >= 0 else n
            elif c == "|":
                end_cmd(link=d != "|")
                i += 2 if d in ("|", "&") and d else 1
            elif c == "&" and d == ">" and mode == "sh":
                end_word()
                i += 1
            elif c in "&;":
                end_cmd()
                i += 2 if c == "&" and d == "&" else 1
            elif c in "<>" and d == "(" and mode == "sh":
                word = word if word is not None else []
                word.append("<()")
                i = self.nest(i + 2, ")", cmd, depth)
            elif c == "<" and d == "#" and mode == "ps":
                j = s.find("#>", i)
                i = j + 2 if j >= 0 else n
            elif c in "<>":
                if word is not None and re.fullmatch(r"\d|\*", "".join(word)):       # 2>file
                    word = None
                end_word()
                m = _DOC.match(s, i) if c == "<" and mode == "sh" and not s.startswith("<<<", i) else None
                if m:
                    docs.append((cmd, m.group(2) or m.group(3) or m.group(4), bool(m.group(1))))
                    i = m.end()
                elif s.startswith("<<<", i) and mode == "sh":
                    target, i = "read", i + 3
                else:
                    target, i = "out" if c == ">" else "in", i + 1
                    while i < n and s[i] in ">&|":
                        i += 1
            else:
                word = word if word is not None else []
                word.append(c)
                i += 1
        end_cmd()
        if stop:
            self.ok = False
        return n


# ---------------------------------------------------------------- what the words say
SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
PWSH = {"powershell", "pwsh"}
INTERP = {"python", "python3", "py", "node", "perl", "ruby", "php"}
EVALS = {"eval", "iex", "invoke-expression", "source", "."}
FETCH = {"curl", "wget", "iwr", "irm", "invoke-webrequest", "invoke-restmethod"}
DB = {"psql", "mysql", "mariadb", "sqlite3", "sqlcmd", "duckdb", "cockroach", "clickhouse-client"}
DELETERS = {"rm", "ri", "remove-item", "del", "erase", "rd", "rmdir"}
PUBLISH = {"npm": "publish", "pnpm": "publish", "yarn": "publish", "bun": "publish", "lerna": "publish", "cargo": "publish",
           "poetry": "publish", "uv": "publish", "vsce": "publish", "ovsx": "publish", "twine": "upload"}
# npm and the like: options followed by a value (pnpm's -w has none), so "--prefix a run publish" is a run
VALUED = {"npm": ("--prefix", "-C", "-w", "--workspace"), "pnpm": ("-C", "--dir", "-F", "--filter"), "yarn": ("--cwd",), "bun": ("--cwd", "--filter")}
# what follows these is a name or a search ("--filter 'git push --force'"); the short ones only once a test runner is named,
# since -t and -k are plain switches elsewhere (watch -t 'rm -rf x')
NAMING, NAMING_TESTS = ("--filter", "--grep", "--name"), ("-t", "-k", "-g")
TESTERS = {"test", "pytest", "unittest", "jest", "vitest", "mocha", "ava", "playwright"}
POWER = {"stop-computer", "restart-computer", "clear-disk", "format-volume", "diskpart"}
HALT = {"reboot", "poweroff", "halt"}
# a program further along in the words ("sudo rm", "docker exec c rm", "find -exec rm") is looked at too
HOT = SHELLS | PWSH | INTERP | DB | DELETERS | set(PUBLISH) | POWER | {"git", "gh", "cmd", "ssh", "format", "shutdown", "iex",
                                                                        "invoke-expression", "eval", "git-filter-repo"}
WRAP = {"sudo", "doas", "env", "time", "nohup", "nice", "exec", "command", "timeout", "xargs", "then", "do", "else", "if",
        "elif", "while", "until", "!"}
SEARCH = {"grep", "egrep", "fgrep", "rg", "ag", "findstr", "sed", "awk", "echo", "printf"}   # behind xargs, if, find … too
# what these are given is text, never a command
TEXT = {"echo", "printf", "grep", "egrep", "fgrep", "rg", "ag", "findstr", "select-string", "sls", "write-output",
        "write-host", "write", "cat", "type", "head", "tail", "less", "more", "sed", "awk", "jq", "wc", "man", "help",
        "get-help", "which", "where", "get-command", "gcm", "whatis", "tldr", "touch", "mkdir", "ls", "dir", "test", "[", "[[",
        "tee", "code", "claude", "test-path", "set-content", "add-content", "out-file", "new-item", "get-content", "export", "alias",
        "declare", "local", "readonly", "set", "unset"}
NAMES = {"remove-item": "Remove-Item", "ri": "Remove-Item", "invoke-expression": "Invoke-Expression",
         "stop-computer": "Stop-Computer", "restart-computer": "Restart-Computer", "clear-disk": "Clear-Disk",
         "format-volume": "Format-Volume", ".": "source"}
_ASSIGN = re.compile(r"[A-Za-z_]\w*\+?=|\$[\w:]+=")
_SQL = re.compile(r"\bdrop\s+(?:table|database|schema)\b|\btruncate\s+table\b", re.I)
_SQL_LOUD = re.compile(r"\bDROP\s+(?:TABLE|DATABASE|SCHEMA)\b|\bTRUNCATE\s+TABLE\b")
_TEXTS = re.compile(r"'([^'\n]{4,400})'|\"([^\"\n]{4,400})\"")     # the texts in a line of Python and the like
_NET = re.compile(r"\.download(?:string|data|file)\b", re.I)


def _name(w):
    """A program's name as the lists above have it: no folder, no .exe, small letters."""
    return re.sub(r"\.(?:exe|cmd|bat|com|ps1)$", "", re.split(r"[\\/]", w)[-1].lower()) if w != "." else w


def _short(a, want, takes=""):
    """Is one of the letters in `want` among the short options (-fu, -v -rf)? `takes`: the ones followed by a value."""
    skip = False
    for w in a:
        if skip:
            skip = False
        elif w == "--":
            return False
        elif len(w) > 1 and w[0] == "-" and w[1] != "-":
            for k, c in enumerate(w[1:], 1):
                if c in want:
                    return True
                if c in takes:
                    skip = k == len(w) - 1
                    break
    return False


def _long(a, option, least):
    """Is the long option there, whole or shortened to at least `least` characters?"""
    for w in a:
        if w == "--":
            return False
        w = w.split("=", 1)[0]
        if len(w) >= least and option.startswith(w):
            return True
    return False


def _plain(a, takes=()):
    """The words that are not options, and not the value of one in `takes`."""
    out, skip, rest = [], False, False
    for w in a:
        if skip:
            skip = False
        elif rest or not w.startswith("-") or w == "-":
            out.append(w)
        elif w == "--":
            rest = True
        else:
            skip = w in takes
    return out


ALL = {".", "./", ":/", ":", "*", "./*", ".\\"}


def _git(a, depth):
    i, conf = 0, ""
    while i < len(a) and a[i].startswith("-"):
        if a[i] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--super-prefix", "--attr-source"):
            conf += " " + (a[i + 1].lower() if i + 1 < len(a) else "")
            i += 1
        i += 1
    if i >= len(a):
        return None
    sub, a = a[i].lower(), a[i + 1:]
    what = ""
    if sub == "push":
        specs = _plain(a, ("-o", "--push-option", "--repo", "--receive-pack", "--exec"))
        if not (_short(a, "n", "o") or "--dry-run" in a) and (
                _short(a, "fd", "o") or any(w.startswith("--force") for w in a) or _long(a, "--delete", 4)
                or _long(a, "--mirror", 3) or _long(a, "--prune", 5) or any(re.match(r"\+|:.", w) for w in specs)):
            what = "a force push or a deleted remote branch"
    elif sub == "reset" and _long(a, "--hard", 4):
        what = "a hard reset (throws away changes)"
    elif sub == "clean" and not (_short(a, "n", "e") or "--dry-run" in a) and (
            _short(a, "f", "e") or _long(a, "--force", 3) or "clean.requireforce=" in conf):
        what = "git clean (deletes untracked files)"
    elif sub == "branch" and (_short(a, "D", "u") or (_short(a, "d", "u") or _long(a, "--delete", 5)) and (_short(a, "f", "u") or _long(a, "--force", 4))):
        what = "a forced branch delete"
    elif sub == "checkout" and (_short(a, "f", "bB") or _long(a, "--force", 4) or ALL & set(_plain(a, ("-b", "-B")))) \
            or sub == "switch" and (_short(a, "f", "cC") or _long(a, "--force", 4) or _long(a, "--discard-changes", 4)) \
            or sub == "restore" and ALL & set(_plain(a, ("-s", "--source"))) and (
                _short(a, "W", "s") or _long(a, "--worktree", 3) or not (_short(a, "S", "s") or _long(a, "--staged", 4))):
        what = "discarding all uncommitted changes"
    elif sub in ("filter-branch", "filter-repo") or sub == "rebase" and {"main", "master"} & set(a):
        what = "rewriting history"
    elif sub == "rm" and _short(a, "r") and not _long(a, "--cached", 3):
        what = "a recursive delete"
    elif sub == "submodule" and "foreach" in a:
        rest = a[a.index("foreach") + 1:]
        while rest and rest[0].startswith("-"):
            rest = rest[1:]
        return judge(" ".join(rest), "sh", depth + 1)
    return (what, "git " + sub) if what else None


def _delete(name, a, mode):
    unix = name == "rm" and (_short(a, "rR") if mode == "sh" else any(re.fullmatch(r"-[rRfFvi]*[rR][rRfFvi]*", w) for w in a))
    ps = (mode == "ps" or name in ("remove-item", "ri")) and any(
        w[0] == "-" and len(w) > 1 and "recurse".startswith(w[1:].split(":")[0]) and not w.endswith(":$false") for w in (x.lower() for x in a if x))
    dos = name in ("rd", "rmdir", "del", "erase") and any(re.fullmatch(r"(?:/[a-z])+", w) and "/s" in w for w in (x.lower() for x in a))
    return unix or ps or dos or name == "rm" and _long(a, "--recursive", 3)


def _given(a):
    """The program an interpreter is given on its command line (python -c "…"); "" when it runs a script or a module."""
    for k, w in enumerate(a):
        if re.fullmatch(r"-[A-Za-z]*[ceEpr]|--eval|--print", w):
            return a[k + 1] if k + 1 < len(a) else ""
        if w == "-m" or not w.startswith("-") and (k == 0 or a[k - 1] not in ("-W", "-X")):
            return ""
    return ""


def _named(w):
    """The places of words that only name or search for something: a test's name, a filter."""
    out, tests = set(), False
    for k, x in enumerate(w):
        if x in NAMING or tests and x in NAMING_TESTS:
            out.add(k + 1)
        tests = tests or _name(x).split(":")[0] in TESTERS
    return out


def _code(text, depth):
    """A program written on the command line (python -c "…"): the commands and the database statements in its texts."""
    for m in _TEXTS.finditer(text):
        t = m.group(1) or m.group(2)
        hit = judge(t, "sh", depth + 1, True) if " " in t else None        # one word alone is a word, not a command
        if hit:
            return hit
    return None


def _program(name, a, cmd, mode, depth):
    """One program and the words after it. -> (what it is, its name for the record), or None."""
    shown = NAMES.get(name, name)
    if name == "git":
        return _git(a, depth)
    if name in DELETERS:
        return ("a recursive delete", shown) if _delete(name, a, mode) else None
    if name in PUBLISH:
        words, verb = [w.lower() for w in _plain(a, VALUED.get(name, ()))], PUBLISH[name]
        dry = any(w in ("--dry-run", "--dry-run=true") for w in a) or name == "cargo" and "-n" in a
        idle = ("run", "run-script", "install", "i", "add", "remove", "uninstall", "view", "info", "show", "search", "docs",
                "exec", "test", "init", "create", "help", "why", "config")
        return ("publishing a package or release", f"{name} {verb}") if verb in words and not dry and words[0] not in idle else None
    if name == "gh":
        words = [w.lower() for w in _plain(a, ("-R", "--repo", "--hostname"))][:2]
        if words == ["release", "create"]:
            return "publishing a package or release", "gh release create"
        if words in (["repo", "delete"], ["repo", "archive"]) or words == ["repo", "edit"] and any(w.startswith("--visibility") for w in a):
            return "changing or deleting a GitHub repository", "gh " + " ".join(words)
        return None
    if name == "git-filter-repo":
        return "rewriting history", "git filter-repo"
    if name == "shutdown":
        go = any(re.match(r"[/-][srhpfg]", w, re.I) for w in a) or any(re.fullmatch(r"now|\+\d+|\d\d?:\d\d", w) for w in a)
        return ("shutting down or formatting a drive", name) if go and not {"-c", "-a", "/a", "-k"} & set(a) else None
    if name in POWER or name in HALT or name.startswith("mkfs") or name == "format" and any(re.fullmatch(r"[A-Za-z]:\\?", w) for w in a):
        return "shutting down or formatting a drive", "mkfs" if name.startswith("mkfs") else shown
    # ---- programs that run what they are given
    if (name in SHELLS or name in PWSH or name in EVALS) and _fetches(cmd.nested):
        return "running a script straight from the internet", shown
    if name in SHELLS:
        for k, w in enumerate(a):
            if re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", w):
                return judge(a[k + 1], "sh", depth + 1) if k + 1 < len(a) else None
            if not w.startswith(("-", "+")) and (k == 0 or a[k - 1] not in ("-o", "+o", "-O", "--rcfile", "--init-file")):
                return None
        return judge(cmd.stdin, "sh", depth + 1)
    if name in PWSH:
        for k, w in enumerate(a):
            w = w.lower()
            if len(w) > 1 and w[0] in "-/" and "command".startswith(w[1:]):
                return judge(" ".join(a[k + 1:]) if a[k + 1:] != ["-"] else cmd.stdin, "ps", depth + 1)
            if len(w) > 1 and w[0] in "-/" and "file".startswith(w[1:]):
                return None
        takes = ("-executionpolicy", "-ep", "-ex", "-version", "-windowstyle", "-w", "-workingdirectory", "-wd")
        rest = list(a)
        while rest and rest[0].startswith("-"):
            rest = rest[2 if rest[0].lower() in takes else 1:]
        return judge(" ".join(rest) or cmd.stdin, "ps", depth + 1)
    if name == "cmd":
        k = next((k for k, w in enumerate(a) if re.fullmatch(r"//?[ck]", w, re.I)), -1)
        return judge(" ".join(a[k + 1:]), "cmd", depth + 1) if k >= 0 else None
    if name == "ssh":
        words = _plain(a, tuple("-" + c for c in "BbcDEeFIiJLlmOopQRSWw"))
        at = a.index(words[0]) if words else 0
        return judge(" ".join(a[at + 1:]) or cmd.stdin, "sh", depth + 1) if words else None
    if name in ("eval", "iex", "invoke-expression"):
        return judge(" ".join(a), "sh" if name == "eval" else "ps", depth + 1)
    if name in INTERP:
        for k, w in enumerate(a):
            if w == "-m" and k + 1 < len(a) and name.startswith("py"):
                sub = _name(a[k + 1])
                return _program(sub, a[k + 2:], cmd, mode, depth) if sub in HOT else None
            if w in ("-c", "-e", "-r", "-p", "-E", "--eval", "--print"):
                return _code(a[k + 1], depth) if k + 1 < len(a) else None
            if not w.startswith("-"):
                return None
        return _code(cmd.stdin, depth)
    return None


def _parts(cmd):
    """A command's words from the program on: (words, which were quoted). Values set before it are left out."""
    w, q, i = list(cmd.words), cmd.quoted, 0
    while i < len(w):
        m = _ASSIGN.match(w[i])
        if m and w[i][0] == "$" and not q[i] and m.end() < len(w[i]):      # PowerShell: $out=git push
            w[i] = w[i][m.end():]
        elif m:
            i += 1
        elif w[i][:1] == "$" and w[i + 1:i + 2] in (["="], ["+="]):        # $out = git push
            i += 2
        else:
            break
    return w[i:], q[i:]


def _spots(w, strict=False):
    """Where in the words a program may stand: the first, and known ones further on when the first may run them."""
    if not w:
        return []
    first = _name(w[0])
    if first in TEXT or first in ("git", "gh") or strict and first not in WRAP:
        return [0]
    more = HOT | HALT if first in WRAP else HOT
    out = [0] + [k for k in range(1, len(w)) if _name(w[k]) in more]
    _JOB["cut"] = _JOB["cut"] or len(out) > SPOTS
    return out[:SPOTS]


def _fetches(pipes):
    """Does one of these commands download something?"""
    for pipe in pipes:
        for cmd in pipe:
            w = _parts(cmd)[0]
            if any(_name(w[k]) in FETCH for k in _spots(w)) or any(_name(x) in FETCH for x in w[1:] if w and _name(w[0]) in WRAP) \
                    or any(_NET.search(x) for x in w):
                return True
    return False


def _pipe(pipe, mode, depth, strict):
    got, fed = False, ""                         # got: something downloaded comes down the pipe; fed: text that does
    for cmd in pipe:
        w, quoted = _parts(cmd)
        spots = _spots(w, strict)
        first = _name(w[0]) if w else ""
        for k in spots:
            name = _name(w[k])
            hit = _program(name, w[k + 1:], cmd, mode, depth)
            if hit:
                return hit
            bare = all(x.startswith("-") and x not in ("-c", "-m", "-e") for x in w[k + 1:])
            if got and (name in SHELLS or name in EVALS or name in PWSH or name in INTERP and bare):
                return "running a script straight from the internet", NAMES.get(name, name)
            if fed and (name in SHELLS or name in ("iex", "invoke-expression")) and bare:
                hit = judge(fed, "sh" if name in SHELLS else "ps", depth + 1)
                if hit:
                    return hit
            if name in DB and _SQL.search(" ".join(w[k + 1:]) + "\n" + cmd.stdin + "\n" + fed):
                return "dropping database data", name
            if name in INTERP and _SQL.search(_given(w[k + 1:]) + "\n" + cmd.stdin):      # not a script's own arguments
                return "dropping database data", name
        # "xargs grep -l 'rm -rf'", "if grep -q …", "find … -exec grep …": the search is the command, its words only text
        inner = next((n for n in map(_name, w[1:]) if n in SEARCH or n in HOT), "") if first in WRAP or first == "find" else ""
        if first not in TEXT and first not in ("git", "gh") and not strict and not (inner in SEARCH and cmd is pipe[-1]):
            names = _named(w)
            if _SQL_LOUD.search(" ".join(x for k, x in enumerate(w) if k not in names)):
                return "dropping database data", "a command"
            for k, (x, q) in enumerate(zip(w, quoted)):       # "su -c '…'", "watch '…'": a quoted text that is a command itself
                if k and q and " " in x and k not in names:
                    hit = judge(x, "sh" if mode == "cmd" else mode, depth + 1, True)
                    if hit:
                        return hit
        got = got or _fetches([[cmd]]) or _fetches(cmd.nested)
        fed = (" ".join(w[1:]) + "\n" + cmd.stdin) if first in ("echo", "printf", "cat", "write-output") else ""
    return None


def _written(pipes, depth):
    """A script written in this same command and then run (cat > x.sh <<EOF ... EOF; bash x.sh): what it says counts."""
    files = {}
    for pipe in pipes:
        for cmd in pipe:
            w = _parts(cmd)[0]
            for k in _spots(w) if files else ():
                name = _name(w[k])
                run = _plain(w[k + 1:])[:1] if name in SHELLS or name in INTERP or name in ("source", ".") else [w[k]]
                body = files.get(_name(run[0])) if run else None
                hit = body and (_code(body, depth) if name in INTERP else judge(body, "sh", depth + 1))
                if hit:
                    return hit
            to = cmd.out or (_plain(w[1:]) or [""])[0] if w and _name(w[0]) in ("cat", "tee") else ""
            if to and cmd.stdin:
                files[_name(to)] = cmd.stdin
    return None


def _patterns(text):
    """The plain patterns, over pieces of a long text (their time grows with the square of a line's length)."""
    end = time.perf_counter() + 1
    for i in range(0, len(text), 3500):
        if time.perf_counter() > end:
            return "a command too long to check", "a command"
        part = text[i:i + 4000]
        for pat, what in RISKY:
            if re.search(pat, part, re.I):
                return what, "a command"
    return None


def judge(text, mode="sh", depth=0, strict=False):
    """-> (what it is, the program's name for the record) for a command that waits for a yes, else None. The name is
    always one this file knows, never a word taken from the command. strict: `text` may be plain words, so only what
    begins as a command counts."""
    if not text or not text.strip() or depth > DEEP:
        return None
    if depth:
        if time.perf_counter() > _JOB["end"]:
            raise _Slow
        key = (text, mode, strict)                    # the same words come up again and again in "eval x eval x …"
        if key not in _JOB["seen"]:
            _JOB["seen"][key] = _look(text, mode, depth, strict)
        return _JOB["seen"][key]
    _JOB.update(end=time.perf_counter() + SECONDS, seen={}, cut=False)
    try:
        hit = _look(text, mode, depth, strict)
    except _Slow:
        return _patterns(text)
    return hit or (_patterns(text) if _JOB["cut"] and not strict else None)


def _look(text, mode, depth, strict):
    """judge() itself, for one text."""
    try:
        r = _Reader(text, mode)
        r.read()
        for pipe in r.all:
            hit = _pipe(pipe, mode, depth, strict)
            if hit:
                return hit
        hit = _written(r.all, depth) if not strict else None
        if hit:
            return hit
        clean = r.ok
    except (RecursionError, IndexError, ValueError):
        clean = False
    return None if clean or strict else _patterns(text)


def main():
    try:
        raw = sys.stdin.read()
    except Exception:  # noqa: BLE001
        return
    try:
        with open(AWAY, encoding="utf-8") as fh:
            if not json.load(fh).get("on"):
                return
    except (OSError, ValueError):
        return
    try:
        ev = json.loads(raw or "{}")
    except ValueError:
        return
    tool = ev.get("tool_name")
    if tool not in ("Bash", "PowerShell"):
        return
    cmd = str((ev.get("tool_input") or {}).get("command") or "")
    hit = judge(cmd, "ps" if tool == "PowerShell" else "sh")
    if hit:
        sys.stdout.write(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "ask",
            "permissionDecisionReason": f"Luke's away mode: this is {hit[0]}, so it waits for your answer."}}))
        sys.stdout.flush()
        _ledger(hit[1], str(ev.get("cwd") or ""))


def brief(cmd, mode="sh"):
    """The program and, where it has one, its subcommand: "git push". Never the rest of the command line, and never a
    word that is not a program this file knows."""
    hit = judge(cmd, mode)
    if hit:
        return hit[1]
    r = _Reader(str(cmd or ""), mode)
    r.read()
    w = _parts(r.all[0][0])[0] if r.all else []
    return known(_name(w[0])) if w else "a command"


def known(label):
    """`label` when it is a program (and subcommand) of the lists above, else "a command"."""
    words = str(label or "").split()
    prog = words[0].lower() if words else ""
    fine = prog in HOT or prog in TEXT or prog in FETCH or prog in HALT or prog in WRAP or prog in ("source", "mkfs", "cd", "npx", "docker", "find")
    return label if fine and all(re.fullmatch(r"[a-z][a-z-]{0,20}", x) for x in words[1:]) else "a command"


def _ledger(name, cwd):
    """The record (1.3): one line in logs\\timeline.jsonl beside this file. Never fails the hook."""
    try:
        import secrets
        where = os.path.basename(os.path.normpath(cwd)) if cwd else ""
        line = f"Away mode held “{name}”" + (f" in {where}" if where else "") + " for your yes"
        e = {"t": round(time.time(), 1), "kind": "act", "action": "guard", "id": "a" + secrets.token_hex(5),
             "line": line[:140], "who": "system", "said": "", "folder": cwd[:400], "name": where[:80], "result": "asked",
             "undo": None, "undone": False}
        os.makedirs(LOGS, exist_ok=True)
        with open(os.path.join(LOGS, "timeline.jsonl"), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        pass


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001
        pass
    sys.exit(0)
