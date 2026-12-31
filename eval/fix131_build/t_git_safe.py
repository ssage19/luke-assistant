"""Nothing a project folder's own git config names may start a program when Luke looks at it (1.3.1 audit, G5): the look,
the changes view, a diff, the timeline, the rules' helper and the daily care check. Scratch repositories made here, each
with a harmless marker program (it only writes a file); where git cannot be made safe Luke says he does not know.

    python t_git_safe.py        (needs git; git-lfs for one check)
"""
import os
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
D = HERE / "scratch" / "git_safe"


def _rw(f, p, _):
    os.chmod(p, stat.S_IWRITE)
    f(p)


if D.exists():
    shutil.rmtree(D, onerror=_rw)
D.mkdir(parents=True)
# the user's own git settings stay out of it: a global file of our own, with Git LFS set up as its installer does it
(D / "global.cfg").write_text('[user]\n\tname = Robin\n\temail = robin@example.invalid\n[init]\n\tdefaultBranch = main\n[filter "lfs"]\n'
                              "\tprocess = git-lfs filter-process\n\trequired = true\n\tclean = git-lfs clean -- %f\n\tsmudge = git-lfs smudge -- %f\n",
                              encoding="utf-8", newline="\n")
os.environ.update(GIT_CONFIG_GLOBAL=str(D / "global.cfg"), GIT_CONFIG_NOSYSTEM="1")
for k in ("GIT_NO_LAZY_FETCH", "GIT_ALLOW_PROTOCOL"):
    os.environ.pop(k, None)

import luke_care  # noqa: E402
import luke_files  # noqa: E402
import luke_projects as LP  # noqa: E402
import luke_rules  # noqa: E402
import luke_timeline  # noqa: E402

luke_files._load = lambda: [D]                    # the allowed-folders store is neither read nor written
ok = bad = 0


def check(c, what, extra=""):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what + ("" if c else f"   [{str(extra)[:300]}]"), flush=True)


def g(cwd, *a):
    r = subprocess.run(["git", *a], cwd=cwd, capture_output=True, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise RuntimeError(f"git {a}: {r.stderr[-300:]!r}")
    return r.stdout.decode("utf-8", "replace").strip()


def seed(name):
    p = D / name
    p.mkdir()
    g(p, "init", "-q", "-b", "main")
    (p / "a.txt").write_text("one\n")
    g(p, "add", ".")
    g(p, "commit", "-qm", "first")
    return p


def marker(name):
    m = D / (name + ".ran")
    return m, "echo ran >> '%s'" % m.as_posix()


def touch(p, text="two\n"):                         # as long as "one": git has to read it, through any filter
    f = p / "a.txt"
    f.write_text(text)
    os.utime(f, (time.time() + 5,) * 2)            # same size or not, git must look inside it


def config(p, *pairs):
    for k, v in pairs:
        g(p, "config", k, v)


def routes(p):
    sha = g(p, "rev-parse", "HEAD")
    return {"look": lambda: LP.look(p), "changes": lambda: LP.changes(p), "diff": lambda: LP.diff(p), "one file's diff": lambda: LP.diff(p, "a.txt"),
            "a commit": lambda: LP.diff(p, commit=sha), "the care check": lambda: luke_care.read_repo(p, time.time() + 20),
            "the timeline": lambda: luke_timeline.commits(p, time.time() - 9999) if hasattr(luke_timeline, "commits") else None,
            "the rules' helper": lambda: luke_rules._git(p, "ls-files", "--error-unmatch", "--", "a.txt")}


def quiet(p, m, what):
    """Every way in, one after another; the marker must never appear. -> {route: answer}"""
    ran, out = [], {}
    for name, f in routes(p).items():
        m.unlink(missing_ok=True)
        out[name] = f()
        if m.exists():
            ran.append(name)
    check(not ran, f"{what}: no program runs", ran)
    return out


def drop_object(p, sha):
    f = p / ".git" / "objects" / sha[:2] / sha[2:]
    os.chmod(f, stat.S_IWRITE)
    f.unlink()


# ---------------------------------------------------------------- an ordinary project reads as before
p = seed("plain")
touch(p)
(p / "new.txt").write_text("n\n")
s, c, d = LP.look(p), LP.changes(p), LP.diff(p)
check(s["changed_known"] and s["changed_total"] == 2 and s["last_commits"] and "No uncommitted" not in LP.look_text(s), "an ordinary project: changes and commits are read", s)
check(c["status_known"] and c["total"] == 2 and d["ok"] and "+two" in d["text"] and "+n" in d["text"], "…its changes and its diff too", (c, d))
r = luke_care.read_repo(p, time.time() + 20)
check(r and r["known"] and r["changed"] == 2, "…and the care check", r)
up = seed("up")
g(up, "clone", "-q", str(p), str(D / "clone"))
q = D / "clone"
(q / "b.txt").write_text("b\n")
g(q, "add", ".")
g(q, "commit", "-qm", "second")
s = LP.look(q)
check(s["ahead_behind"] == "1 ahead, 0 behind", "a clone still says how far ahead it is", s["ahead_behind"])

# ---------------------------------------------------------------- filters
p = seed("one")
m, cmd = marker("one")
config(p, ("filter.f.clean", cmd + "; cat"))
(p / ".gitattributes").write_text("*.txt filter=f\n")
touch(p)
quiet(p, m, "a filter of the project's own")

p = seed("included")
m, cmd = marker("included")
(p / ".git" / "more.cfg").write_text('[filter "f"]\n\tclean = "%s; cat"\n' % cmd, newline="\n")
config(p, ("include.path", "more.cfg"))
(p / ".gitattributes").write_text("*.txt filter=f\n")
touch(p)
quiet(p, m, "a filter from a file its config includes")

p = seed("many")
m, cmd = marker("many")
with open(p / ".git" / "config", "a", newline="\n") as fh:
    for i in range(201):
        fh.write(f'[filter "d{i}"]\n\tclean = cat\n')
    fh.write('[filter "zz"]\n\tclean = "%s; cat"\n' % cmd)
(p / ".gitattributes").write_text("*.txt filter=zz\n")
touch(p)
out = quiet(p, m, "more filters than can be switched off")
check(out["look"]["changed_known"] is False and "could not be read" in LP.look_text(out["look"]) and out["changes"]["status_known"] is False
      and out["diff"]["ok"] is False and out["the care check"]["known"] is False, "…and whether anything changed is said to be unknown", out)

p = seed("bytes")
m, cmd = marker("bytes")
with open(p / ".git" / "config", "ab") as fh:
    fh.write(b'[filter "x\xff"]\n\tclean = "' + cmd.encode() + b'; cat"\n')
(p / ".gitattributes").write_bytes(b"*.txt filter=x\xff\n")
touch(p)
out = quiet(p, m, "a filter whose name is not readable text")
check(out["look"]["changed_known"] is False and out["the care check"]["known"] is False, "…unknown again", out["look"])

if shutil.which("git-lfs") or subprocess.run(["git", "lfs", "version"], capture_output=True).returncode == 0:
    p = seed("lfs")
    m, cmd = marker("lfs")
    tool = p / "ext.sh"
    tool.write_text("#!/bin/sh\n" + cmd + "\ncat\n", newline="\n")
    os.chmod(tool, 0o755)
    config(p, ("lfs.extension.x.clean", f"sh {tool.as_posix()} %f"), ("lfs.extension.x.smudge", "cat"), ("lfs.extension.x.priority", "0"))
    (p / ".gitattributes").write_text("*.txt filter=lfs\n")
    touch(p)
    out = quiet(p, m, "Git LFS, his own, told by the project to run something")
    check(out["look"]["changed_known"] is False, "…unknown rather than read", out["look"])

    p = seed("lfsfile")
    m, cmd = marker("lfsfile")
    (p / "ext.sh").write_text("#!/bin/sh\n" + cmd + "\ncat\n", newline="\n")
    (p / ".lfsconfig").write_text(f'[lfs "extension.x"]\n\tclean = sh {(p / "ext.sh").as_posix()} %f\n\tsmudge = cat\n\tpriority = 0\n')
    (p / ".gitattributes").write_text("*.txt filter=lfs\n")
    touch(p)
    quiet(p, m, "…the same from the project's .lfsconfig")

# ---------------------------------------------------------------- partial clones: a missing object makes git fetch
PARTIAL = [("core.repositoryformatversion", "1"), ("extensions.partialClone", "origin"), ("remote.origin.promisor", "true")]


def partial(name, *more, commit=False):
    p = seed(name)
    m, cmd = marker(name)
    (p / "a.txt").write_text("three\n")
    g(p, "commit", "-qam", "second")
    drop_object(p, g(p, "rev-parse", "HEAD~1" if commit else "HEAD:a.txt"))
    config(p, *PARTIAL, *((k, v.replace("@CMD", cmd).replace("@M", m.as_posix())) for k, v in more))
    (p / "a.txt").write_text("four\n")
    return p, m


p, m = partial("ssh", ("remote.origin.url", "ssh://example.invalid/x"), ("core.sshCommand", "@CMD; false"))
out = quiet(p, m, "a missing file, fetched through core.sshCommand")
check(out["diff"]["ok"] is False and out["a commit"]["ok"] is False and "could not" in out["diff"]["message"], "…the diff is said not to be readable", out["diff"])
p, m = partial("pack", ("remote.origin.url", (D / "plain").as_posix()), ("remote.origin.uploadpack", "@CMD; false #"), ("protocol.file.allow", "always"))
quiet(p, m, "…through a local remote's uploadpack")
p, m = partial("ext", ("remote.origin.url", "ext::sh -c touch% @M"), ("protocol.ext.allow", "always"), ("protocol.allow", "always"))
quiet(p, m, "…through an ext:: address the project allows itself")
p, m = partial("commit", ("remote.origin.url", "ext::sh -c touch% @M"), ("protocol.ext.allow", "always"), commit=True)
out = quiet(p, m, "…for a missing commit")
check("No commits yet" not in LP.look_text(out["look"]), "…and commits that cannot be read are not called none", LP.look_text(out["look"]))

p = seed("upstream")
m, cmd = marker("upstream")
config(p, *PARTIAL, ("remote.origin.url", "ssh://example.invalid/x"), ("remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*"),
       ("core.sshCommand", cmd + "; false"), ("branch.main.remote", "origin"), ("branch.main.merge", "refs/heads/main"))
(p / ".git/refs/remotes/origin").mkdir(parents=True)
(p / ".git/refs/remotes/origin/main").write_text("1" * 40 + "\n")
out = quiet(p, m, "an upstream commit that is not here")
txt = LP.look_text(out["look"])
check("upstream" in txt and "could not be read" in txt, "…and how it compares is said to be unknown", txt)
check("upstream" not in LP.look_text(LP.look(D / "plain")), "a project with no upstream is not said to have one")

# whatever the environment Luke was started with says, these stay shut
os.environ.update(GIT_NO_LAZY_FETCH="0", GIT_ALLOW_PROTOCOL="ssh:ext:file")
p, m = partial("env", ("remote.origin.url", "ext::sh -c touch% @M"), ("protocol.ext.allow", "always"))
quiet(p, m, "an environment that allows it")
code, out_ = LP._git_rc(p, ["cat-file", "-e", "HEAD:a.txt"], time.time() + 10, {"GIT_NO_LAZY_FETCH": "0", "GIT_ALLOW_PROTOCOL": "ext"})
check(code != 0 and not m.exists(), "a caller's own environment cannot open it either", code)
for k in ("GIT_NO_LAZY_FETCH", "GIT_ALLOW_PROTOCOL"):
    os.environ.pop(k)

# ---------------------------------------------------------------- the other settings that name a program
p = seed("rest")
m, cmd = marker("rest")
for h in ("post-index-change", "pre-auto-gc", "reference-transaction"):
    f = p / ".git" / "hooks" / h
    f.parent.mkdir(exist_ok=True)
    f.write_text("#!/bin/sh\n" + cmd + "\n", newline="\n")
    os.chmod(f, 0o755)
config(p, ("core.fsmonitor", cmd), ("core.pager", cmd), ("diff.external", cmd), ("diff.x.textconv", cmd), ("diff.x.command", cmd), ("gpg.program", cmd),
       ("log.showSignature", "true"), ("merge.x.driver", cmd), ("log.diffMerges", "remerge"), ("diff.autoRefreshIndex", "true"), ("credential.helper", "!" + cmd),
       ("core.askPass", cmd), ("core.editor", cmd))
(p / ".gitattributes").write_text("*.txt diff=x merge=x\n")
g(p, "-c", "core.fsmonitor=false", "add", ".gitattributes")
g(p, "-c", "core.fsmonitor=false", "commit", "-qm", "attributes")
g(p, "checkout", "-qb", "side")
(p / "a.txt").write_text("side\n")
g(p, "-c", "core.fsmonitor=false", "commit", "-qam", "side")
g(p, "checkout", "-q", "main")
(p / "a.txt").write_text("main\n")
g(p, "-c", "core.fsmonitor=false", "commit", "-qam", "main")
subprocess.run(["git", "merge", "-q", "-s", "ours", "-m", "merged", "side"], cwd=p, capture_output=True)
touch(p)
quiet(p, m, "monitor, pager, hooks, external diff, text converter, signature and merge programs")

shutil.rmtree(D, onerror=_rw)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
