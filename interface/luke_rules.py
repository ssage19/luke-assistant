"""Always-allow rules (2026-12-18): fewer permission prompts over time.

Luke counts the permission prompts you allow with a plain "Yes" (by voice, a card click, the phone or a notification).
When the same command shape has been allowed OFFER_AFTER times in one project within WINDOW_S, he offers once to make
it a rule; on "always allow it" the rule goes into that project's own `.claude/settings.local.json`
(`permissions.allow`), which Claude Code reloads while sessions run. Rules he added are listed in Settings with an
undo, and in what Claude is shown each turn, so "stop always allowing npm test" works too.

What a rule may be is decided by `rule_for()`: one program (and its subcommand), never a compound command, never
anything the away guard calls risky, never an interpreter or shell that would run anything at all. Claude Code itself
never lets a prefix rule cover `a && b` (every part must be allowed), so a rule is as narrow as it looks.

State: `interface\\luke_rules.json` (git-ignored): approvals, offers made, offers declined, rules added.
Docs used (2026-12-18): code.claude.com/docs/en/permissions.md, /settings.md.
"""
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STORE = HERE / "luke_rules.json"
OFFER_AFTER = 3                  # plain "Yes" answers to the same rule shape in one project ...
WINDOW_S = 14 * 86400            # ... within two weeks
DECLINED_QUIET_S = 30 * 86400    # a "no" to an offer keeps it quiet this long
OFFER_KEEP_S = 2 * 3600          # an offer not taken up is forgotten after this (it is made again on the next approvals)
_LOCK = threading.RLock()
_SEQ = {"n": 0}

# Programs whose "rule" would allow anything at all: shells, interpreters, runners of arbitrary code, privilege.
TOO_BROAD = {
    "bash", "sh", "zsh", "cmd", "cmd.exe", "powershell", "powershell.exe", "pwsh", "pwsh.exe", "wsl", "python", "python3",
    "python.exe", "py", "node", "node.exe", "deno", "bun", "bunx", "npx", "pnpx", "ruby", "perl", "php", "lua", "java",
    "dotnet-script", "sudo", "runas", "start", "start-process", "invoke-expression", "iex", "invoke-command", "icm",
    "env", "xargs", "eval", "exec", "source", ".", "call", "cscript", "wscript", "mshta", "rundll32", "regsvr32", "reg",
    "curl", "wget", "invoke-webrequest", "iwr", "invoke-restmethod", "irm", "ssh", "scp", "rm", "del", "erase", "rd",
    "rmdir", "remove-item", "ri", "mv", "move", "move-item", "set-content", "out-file", "chmod", "chown", "icacls",
    "takeown", "git-filter-repo", "docker", "kubectl", "terraform", "aws", "az", "gcloud",
}
# Programs whose second word names what they do: the rule keeps it ("npm test *", "git status *").
SUBCOMMANDS = {"git", "npm", "pnpm", "yarn", "cargo", "go", "dotnet", "pip", "pip3", "uv", "poetry", "make", "gh",
               "mvn", "gradle", "gradlew", "./gradlew", "flutter", "dart", "rustup", "conda", "bundle", "rake", "mix",
               "composer", "swift", "zig", "cmake", "ctest", "deno"}
# Subcommands that run whatever a project's own scripts say: keep one more word ("npm run build *").
RUNNERS = {("npm", "run"), ("pnpm", "run"), ("yarn", "run"), ("uv", "run"), ("poetry", "run")}
# Subcommands never made into a rule, whatever the count (they publish, rewrite or reach other machines).
NEVER_SUB = {("git", "push"), ("git", "reset"), ("git", "clean"), ("git", "rebase"), ("git", "filter-branch"),
             ("git", "checkout"), ("git", "restore"), ("git", "branch"), ("git", "remote"), ("git", "config"),
             ("npm", "publish"), ("pnpm", "publish"), ("yarn", "publish"), ("cargo", "publish"), ("gh", "release"),
             ("gh", "repo"), ("gh", "api"), ("gh", "secret"), ("npm", "exec"), ("pnpm", "exec"), ("pnpm", "dlx"),
             ("yarn", "dlx"), ("uv", "tool"), ("pip", "uninstall"),
             # (2026-12-19) these fetch and run other people's code (install scripts, build scripts, `go run` of a module),
             # so an "always" for them is as wide as a shell: never offered
             ("pip", "install"), ("pip3", "install"), ("npm", "install"), ("npm", "i"), ("npm", "ci"), ("npm", "add"),
             ("yarn", "install"), ("yarn", "add"), ("pnpm", "install"), ("pnpm", "i"), ("pnpm", "add"), ("uv", "pip"),
             ("uv", "add"), ("poetry", "add"), ("poetry", "install"), ("cargo", "build"), ("cargo", "run"),
             ("cargo", "install"), ("go", "run"), ("go", "install"), ("go", "get"), ("bundle", "install")}
# Programs that run whatever a file in the project says (a Makefile's recipes): never offered (2026-12-19). "python -m pip"
# is already refused: python is in TOO_BROAD.
TOO_BROAD |= {"make", "nmake", "mingw32-make", "gmake"}
WRAPPERS = {"timeout", "time", "nice", "nohup", "stdbuf", "command", "builtin"}
COMPOUND = re.compile(r"&&|\|\||;|\||`|\$\(|\n|(?<![<>0-9])&(?!>)|>|<")


def log(msg):
    srv = sys.modules.get("luke_server") or sys.modules.get("__main__")
    try:
        srv.log("rules: " + msg)
    except Exception:  # noqa: BLE001
        pass


def tool_of(prompt):
    """'Bash' / 'PowerShell' for a command prompt, else None (file edits are allowed per session by Claude Code itself)."""
    title = str((prompt or {}).get("title") or "").lower()
    if not (prompt or {}).get("command"):
        return None
    if "powershell" in title:
        return "PowerShell"
    if "bash" in title or "command" in title:
        return "Bash"
    return None


def _words(command):
    """The command's words, with env assignments and the wrappers Claude Code itself strips taken off the front."""
    w = str(command or "").strip().split()
    while w and (re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=\S*", w[0]) or w[0].lower() in WRAPPERS):
        if w[0].lower() == "timeout" and len(w) > 1 and re.fullmatch(r"[\d.]+[smhd]?", w[1]):
            w = w[2:]
        else:
            w = w[1:]
    return w


def rule_for(tool, command):
    """The rule that would stop this prompt coming back, as Claude Code writes it (`Bash(npm test *)`), or None when no
    rule should ever be offered for it.

    This is the policy at the heart of the feature: how wide a rule may be. Today it is deliberately narrow:
      - one command only: anything compound, piped or redirected gets no rule;
      - nothing the away guard calls risky, no shells, interpreters or deleters (TOO_BROAD), no publishing or history
        rewriting subcommands (NEVER_SUB);
      - the program plus its subcommand when it has one ("git status *", "npm test *"), one more word for script
        runners ("npm run build *"), else the program alone ("ruff *", "Get-ChildItem *").
    """
    if tool not in ("Bash", "PowerShell"):
        return None
    cmd = str(command or "").strip()
    if not cmd or len(cmd) > 300 or COMPOUND.search(cmd):
        return None
    try:
        import luke_guard
        if any(re.search(p, cmd, re.I) for p, _why in luke_guard.RISKY):
            return None
    except Exception:  # noqa: BLE001
        return None                                          # without the guard's list, offer nothing
    w = _words(cmd)
    if not w:
        return None
    prog = w[0].strip("\"'")
    base = os.path.basename(prog.replace("\\", "/")).lower()
    if base in TOO_BROAD or base.endswith((".ps1", ".bat", ".cmd", ".sh", ".py", ".js", ".exe")) and base not in ("gradlew",):
        return None
    if not re.fullmatch(r"[A-Za-z0-9_.\-/]+", prog):
        return None
    words = [prog]
    if base in SUBCOMMANDS:
        if len(w) < 2 or w[1].startswith("-") or not re.fullmatch(r"[A-Za-z0-9_.:\-]+", w[1]):
            return None                                      # "git -C x …", "npm --version": no telling what it does
        if (base, w[1].lower()) in NEVER_SUB:
            return None
        words.append(w[1])
        if (base, w[1].lower()) in RUNNERS:
            if len(w) < 3 or not re.fullmatch(r"[A-Za-z0-9_.:\-]+", w[2]):
                return None
            words.append(w[2])
    return f"{tool}({' '.join(words)} *)"


# ---------------------------------------------------------------- state
# Kept in memory only until the server calls enable(): a test or a tool that imports this module never writes the
# user's state file (the same rule as luke_persist).
_MEM = {"on": False, "d": None}


def enable(path=None):
    global STORE
    if path:
        STORE = Path(path)
    _MEM["on"] = True


def _load():
    if not _MEM["on"]:
        return json.loads(json.dumps(_MEM["d"])) if _MEM["d"] else {"approvals": [], "offers": {}, "declined": {}, "added": []}
    try:
        d = json.loads(STORE.read_text(encoding="utf-8"))
        if isinstance(d, dict):
            for k, v in (("approvals", []), ("offers", {}), ("declined", {}), ("added", [])):
                d.setdefault(k, v)
            return d
    except FileNotFoundError:
        pass
    except Exception as e:  # noqa: BLE001
        log(f"{STORE.name} unreadable ({type(e).__name__}); starting empty")
    return {"approvals": [], "offers": {}, "declined": {}, "added": []}


def _save(d):
    _SEQ["n"] += 1
    if not _MEM["on"]:
        _MEM["d"] = json.loads(json.dumps(d))
        return
    import luke_persist
    luke_persist.write_json(STORE, d, ascii=False)
    luke_persist.restrict(STORE)                     # this Windows user only, like Luke's other state (never raises)


def _fkey(folder):
    return os.path.normcase(os.path.normpath(str(folder or "")))


def _okey(folder, rule):
    return _fkey(folder) + "|" + rule


def seq():
    return _SEQ["n"]


# ---------------------------------------------------------------- counting
def note(folder, prompt, option_text, name="", now=None):
    """A permission prompt in `folder` was answered with `option_text`. -> an offer {folder, name, rule, count, what}
    when this answer is the one that reaches the count, else None."""
    now = now or time.time()
    if not folder or not prompt or prompt.get("kind") != "permission":
        return None
    opt = str(option_text or "").strip()
    if not re.match(r"yes\b", opt, re.I):
        return None
    tool = tool_of(prompt)
    rule = rule_for(tool, prompt.get("command"))
    if not rule:
        return None
    with _LOCK:
        d = _load()
        k = _okey(folder, rule)
        if re.search(r"always|don.?t ask again", opt, re.I):
            d["offers"].pop(k, None)                         # Claude Code wrote its own rule: nothing to offer
            _save(d)
            return None
        d["approvals"] = [a for a in d["approvals"] if now - a.get("t", 0) < WINDOW_S][-500:]
        d["approvals"].append({"folder": str(folder), "rule": rule, "t": round(now)})
        n = sum(1 for a in d["approvals"] if _fkey(a["folder"]) == _fkey(folder) and a["rule"] == rule)
        already = any(_fkey(a["folder"]) == _fkey(folder) and a["rule"] == rule for a in d["added"])
        quiet = k in d["declined"] and now - d["declined"][k] < DECLINED_QUIET_S
        offer = None
        try:
            import luke_prefs
            wanted = luke_prefs.get("ruleOffers")                  # Settings: "Offer always-allow rules"
        except Exception:  # noqa: BLE001
            wanted = True
        if wanted and n >= OFFER_AFTER and not already and not quiet and k not in d["offers"]:
            offer = {"folder": str(folder), "name": name or Path(folder).name, "rule": rule, "count": n,
                     "what": spoken(rule), "t": round(now)}
            d["offers"][k] = offer
            log(f"offer: {offer['name']} {rule} after {n}")
        _save(d)
        return offer


def spoken(rule):
    """`Bash(npm test *)` -> 'npm test'."""
    m = re.fullmatch(r"\w+\((.*?)(?: \*)?\)", rule or "")
    return m.group(1) if m else str(rule or "")


def offers(now=None):
    """Offers still open, newest first."""
    now = now or time.time()
    with _LOCK:
        d = _load()
        keep = {k: o for k, o in d["offers"].items() if now - o.get("t", 0) < OFFER_KEEP_S}
        if len(keep) != len(d["offers"]):
            d["offers"] = keep
            _save(d)
    return sorted(keep.values(), key=lambda o: -o.get("t", 0))


def added():
    with _LOCK:
        return list(_load()["added"])


def _match(items, folder, rule):
    """The items for a project (by folder) and, when given, a rule by its exact text or its spoken words."""
    out = [o for o in items if _fkey(o["folder"]) == _fkey(folder)]
    if rule:
        r = str(rule).strip().strip("`").lower()
        out = [o for o in out if o["rule"].lower() == r or spoken(o["rule"]).lower() == r
               or spoken(o["rule"]).lower().startswith(r)]
    return out


def decline(folder, rule=""):
    with _LOCK:
        d = _load()
        hits = _match(list(d["offers"].values()), folder, rule)
        for o in hits:
            k = _okey(o["folder"], o["rule"])
            d["offers"].pop(k, None)
            d["declined"][k] = round(time.time())
        _save(d)
    return bool(hits)


# ---------------------------------------------------------------- the project's settings file
def _settings_path(folder):
    return Path(folder) / ".claude" / "settings.local.json"


def _git(folder, *args):
    """One read-only git command in a project folder through luke_projects' runner (its _GIT_SAFE switches off what a
    repository's own config could make git run: fsmonitor, hooks, pager). -> .returncode/.stdout, or None."""
    import types
    import luke_projects
    code, out = luke_projects._git_rc(folder, list(args), time.time() + 10)
    return None if code is None else types.SimpleNamespace(returncode=code, stdout=out)


def _tracked(path):
    r = _git(path.parent.parent, "ls-files", "--error-unmatch", "--", str(path))
    return bool(r and r.returncode == 0)


def _exclude(folder):
    """Keep a settings.local.json that Luke created out of the project's commits (Claude Code does the same for the
    one it creates, through the global excludes). Only when the folder is a repository's top."""
    r = _git(folder, "rev-parse", "--show-toplevel", "--git-dir")
    if not r or r.returncode != 0:
        return
    top, gitdir = (r.stdout.strip().splitlines() + ["", ""])[:2]
    if _fkey(top) != _fkey(folder):
        return
    ex = (Path(folder) / gitdir if not os.path.isabs(gitdir) else Path(gitdir)) / "info" / "exclude"
    try:
        old = ex.read_text(encoding="utf-8") if ex.exists() else ""
        if ".claude/settings.local.json" not in old.split("\n"):
            ex.parent.mkdir(parents=True, exist_ok=True)
            ex.write_text(old + ("" if old.endswith("\n") or not old else "\n") + ".claude/settings.local.json\n", encoding="utf-8")
    except OSError as e:
        log(f"exclude: {type(e).__name__}")


def _read_settings(p):
    if not p.exists():
        return {}, ""
    raw = p.read_text(encoding="utf-8-sig")
    if not raw.strip():
        return {}, raw
    d = json.loads(raw)
    if not isinstance(d, dict):
        raise ValueError("not an object")
    return d, raw


def _write_settings(p, d):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".luke-tmp")
    tmp.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def add(folder, rule="", by="pc", name="", user_asked=False):
    """Write a rule into the project's settings.local.json. `rule` may be empty when exactly one offer is open for the
    project, or the spoken words of an offer ("npm test"). A rule with no open offer behind it is written only when
    `user_asked` (he said "always allow …" himself this turn, or yes to the question): never on the model's word alone
    (2026-12-19). -> (ok, line to say)."""
    name = name or Path(str(folder)).name
    with _LOCK:
        d = _load()
        cand = _match(list(d["offers"].values()), folder, rule)
        if rule and not cand and re.fullmatch(r"(?:Bash|PowerShell)\(.+\)", str(rule).strip()):
            if not user_asked:
                return False, f"There's nothing I've offered to always allow in {name}. Say “always allow …” yourself if you want it."
            r0 = str(rule).strip()                             # a rule given in full: it must be one rule_for would make
            tool, body = r0.split("(", 1)
            if rule_for(tool, body[:-1].removesuffix(" *")) != r0:
                return False, f"I won't make “{spoken(r0)}” a rule: it's wider than one plain command."
            cand = [{"folder": str(folder), "rule": r0}]
        if len(cand) != 1:
            return False, (f"There's nothing I've offered to always allow in {name}." if not cand else
                           f"Which one for {name}: " + ", or ".join(f"“{spoken(o['rule'])}”" for o in cand) + "?")
        r = cand[0]["rule"]
        p = _settings_path(folder)
        try:
            if p.exists() and _tracked(p):
                return False, (f"{name}'s .claude/settings.local.json is committed to its repository, and Claude Code "
                               "ignores allow rules in a committed one. Untrack it first.")
            s, _raw = _read_settings(p)
            created = not p.exists()
            perms = s.setdefault("permissions", {})
            if not isinstance(perms, dict):
                return False, f"{name}'s settings file has a permissions entry I can't read, so I left it alone."
            allow = perms.setdefault("allow", [])
            if not isinstance(allow, list):
                return False, f"{name}'s settings file has an allow list I can't read, so I left it alone."
            if r not in allow:
                allow.append(r)
                _write_settings(p, s)
            if created:
                _exclude(folder)
        except (OSError, ValueError) as e:
            log(f"add {name}: {type(e).__name__}: {e}")
            return False, f"I couldn't write {name}'s settings file, so nothing changed."
        d["offers"].pop(_okey(folder, r), None)
        if not any(_fkey(a["folder"]) == _fkey(folder) and a["rule"] == r for a in d["added"]):
            d["added"].append({"folder": str(folder), "name": name, "rule": r, "t": round(time.time()), "by": by})
        _save(d)
    log(f"added: {name} {r} (by {by})")
    try:                                                       # the record (1.3): Undo takes the rule out again
        import luke_timeline
        luke_timeline.record("rule", f"Always allowed now: {spoken(r)}", who=by if by in luke_timeline.WHO else "pc",
                             folder=str(folder), name=name, undo={"kind": "rule", "ref": f"{folder}|{r}"})
    except Exception:  # noqa: BLE001
        pass
    return True, f"Done. {name} won't ask about “{spoken(r)}” again."


def remove(folder, rule="", name="", record=True):
    """Take a rule Luke added out again (only rules he added: the user's own stay theirs). -> (ok, line).
    record: write it in the record (1.3); the record's own Undo writes its line itself."""
    name = name or Path(str(folder)).name
    with _LOCK:
        d = _load()
        hits = _match(d["added"], folder, rule)
        if len(hits) != 1:
            return False, (f"I haven't added an always-allow rule in {name}." if not hits else
                           f"Which one for {name}: " + ", or ".join(f"“{spoken(o['rule'])}”" for o in hits) + "?")
        r = hits[0]["rule"]
        p = _settings_path(folder)
        try:
            s, _raw = _read_settings(p)
            allow = (s.get("permissions") or {}).get("allow")
            if isinstance(allow, list) and r in allow:
                allow.remove(r)
                _write_settings(p, s)
        except (OSError, ValueError) as e:
            log(f"remove {name}: {type(e).__name__}: {e}")
            return False, f"I couldn't change {name}'s settings file."
        d["added"] = [a for a in d["added"] if not (_fkey(a["folder"]) == _fkey(folder) and a["rule"] == r)]
        _save(d)
    log(f"removed: {name} {r}")
    try:
        import luke_timeline
        luke_timeline.mark_undone_ref("rule", f"{folder}|{r}")
        if record:
            luke_timeline.record("rule", f"No longer always allowed: {spoken(r)}", folder=str(folder), name=name)
    except Exception:  # noqa: BLE001
        pass
    return True, f"Done. {name} will ask about “{spoken(r)}” again."


def context_lines():
    """What Claude is shown: open offers and the rules Luke added (so 'always allow it' and 'stop allowing npm test'
    have something to act on)."""
    out = []
    of = offers()
    if of:
        out.append("ALWAYS-ALLOW OFFERS (the user keeps allowing these; on “always allow it” or similar write "
                   "[[do: rule | Project | add | words]]; on “no, keep asking” write [[do: rule | Project | no | words]]): " +
                   "; ".join(f"{o['name']}: “{o['what']}” allowed {o['count']} times" for o in of[:4]) + ".")
    ad = added()
    if ad:
        out.append("ALWAYS-ALLOW RULES YOU ADDED (undo with [[do: rule | Project | remove | words]]): " +
                   "; ".join(f"{a['name']}: “{spoken(a['rule'])}”" for a in ad[-8:]) + ".")
    return out
