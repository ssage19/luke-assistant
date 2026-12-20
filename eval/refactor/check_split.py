"""Checks for the 2026-12-17 split of luke_server.py and luke_phone.py (split_server.py, split_phone.py).

    python eval/refactor/check_split.py              names only: both modules import, and every name other modules
                                                    and the test suites reach for is still an attribute of them
    python eval/refactor/check_split.py --base polish   also: the code is the same as at that git revision

1. Names. luke_server is reached as SRV (luke_phone, luke_term), _srv() (luke_projects) and `import luke_server as X`
   in the suites; luke_phone as P / _P() (luke_brain, luke_remote, luke_persist) and `import luke_phone as X` in the
   suites. Every such name must still be an attribute of the module. Run with the server venv's Python.
2. Same code (--base). For each owner (luke_server, luke_phone): the top-level statements at the base revision, compared
   as syntax trees (comments, module docstrings and line numbers do not count), must be exactly the owner's statements now (less the
   lines that import the new modules and set their SRV / P, and imports that are no longer used) plus the statements
   of the new modules once `SRV.x` / `P.x` is read back as `x` (less their own imports and their SRV / P line).
"""
import ast
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists())
IFACE = ROOT / "interface"
OWNERS = {"luke_server": "SRV", "luke_phone": "P"}
NEW = {"luke_server": ["luke_speak", "luke_hear", "luke_transcripts", "luke_folders", "luke_channels", "luke_launch"],
       "luke_phone": []}
PHONE_NEW = ["luke_phone_chat", "luke_phone_push", "luke_phone_http"]
fails = []


def check(ok, what, detail=""):
    print(("ok   " if ok else "FAIL ") + what + (f"  {detail}" if detail and not ok else ""))
    if not ok:
        fails.append(what)


def suites():
    """The Python suites tests/run.py lists."""
    t = (ROOT / "tests" / "run.py").read_text(encoding="utf-8")
    out = []
    for f in re.findall(r'"((?:eval|tests|interface)/[^" ]+\.py)', t):
        if (ROOT / f).exists():
            out.append(ROOT / f)
    return out


def used_names():
    """{module: {name: [where]}} of attributes other code reads from luke_server and luke_phone."""
    out = {"luke_server": {}, "luke_phone": {}}

    def add(mod, name, where):
        if name.startswith("__"):
            return
        out[mod].setdefault(name, []).append(where)
    for f in sorted(IFACE.glob("*.py")):
        if f.stem == "luke_server":
            continue
        t = f.read_text(encoding="utf-8")
        # SRV is luke_server in luke_phone, luke_term, luke_brain, luke_remote and in luke_server's own new modules
        for n in re.findall(r"\bSRV\)?\.(\w+)", t) + re.findall(r'getattr\([\w().]*SRV, "(\w+)"', t):
            add("luke_server", n, f.name)
        for n in re.findall(r"\b_srv\(\)\.(\w+)", t):
            add("luke_server", n, f.name)
        if f.stem == "luke_term":                                    # L = SRV
            for n in re.findall(r"\bL\.(\w+)", t):
                add("luke_server", n, f.name)
        if f.stem in ("luke_brain", "luke_remote", "luke_persist") or f.stem in PHONE_NEW:   # P / _P() are luke_phone
            for n in re.findall(r"(?<![\w.])(?:P|_P\(\))\.(\w+)", t):
                add("luke_phone", n, f.name)
    for f in suites():
        tree = ast.parse(f.read_text(encoding="utf-8"))
        alias = {}
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    if a.name in OWNERS:
                        alias[a.asname or a.name] = a.name
        for n in ast.walk(tree):
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in alias:
                add(alias[n.value.id], n.attr, f.name)
    return out


def names_check():
    sys.path.insert(0, str(IFACE))
    import luke_server
    import luke_phone
    mods = {"luke_server": luke_server, "luke_phone": luke_phone}
    for mod, names in used_names().items():
        missing = {n: w for n, w in names.items() if not hasattr(mods[mod], n)}
        check(not missing, f"{mod}: all {len(names)} names other modules and the suites use are attributes", missing)
    check(all(getattr(sys.modules.get(m), "SRV", None) is luke_server for m in NEW["luke_server"]
              if hasattr(sys.modules.get(m), "SRV")), "luke_server's new modules read through luke_server itself")
    check(all(getattr(sys.modules.get(m), "P", None) is luke_phone for m in PHONE_NEW
              if m in sys.modules and hasattr(sys.modules[m], "P")), "luke_phone's new modules read through luke_phone itself")


class Unprefix(ast.NodeTransformer):
    def __init__(self, owner):
        self.owner = owner

    def visit_Attribute(self, node):
        self.generic_visit(node)
        if isinstance(node.value, ast.Name) and node.value.id == self.owner:
            return ast.copy_location(ast.Name(id=node.attr, ctx=node.ctx), node)
        return node


def git_show(rev, path):
    return subprocess.run(["git", "show", f"{rev}:{path}"], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8")


def no_doc(body):
    """A module's statements without its docstring (the owners' docstrings now say where their parts went)."""
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
        return body[1:]
    return body


def same_code(base):
    for owner, alias in OWNERS.items():
        new_mods = NEW[owner] if owner == "luke_server" else [m for m in PHONE_NEW if (IFACE / f"{m}.py").exists()]
        old = Counter(ast.dump(s) for s in no_doc(ast.parse(git_show(base, f"interface/{owner}.py")).body))
        now_tree = ast.parse((IFACE / f"{owner}.py").read_text(encoding="utf-8"))
        now, glue = Counter(), []
        for s in no_doc(now_tree.body):
            if isinstance(s, ast.ImportFrom) and s.module in new_mods:
                glue.append(s)
            elif isinstance(s, ast.Import) and all(a.name in new_mods for a in s.names):
                glue.append(s)
            elif isinstance(s, ast.Assign) and all(isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name)
                                                    and t.value.id in new_mods and t.attr == alias for t in s.targets):
                glue.append(s)
            else:
                now[ast.dump(s)] += 1
        moved = Counter()
        for m in new_mods:
            for s in no_doc(ast.parse((IFACE / f"{m}.py").read_text(encoding="utf-8")).body):
                if isinstance(s, (ast.Import, ast.ImportFrom)):
                    continue
                if isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name) \
                        and s.targets[0].id == alias and isinstance(s.value, ast.Constant) and s.value.value is None:
                    continue
                moved[ast.dump(Unprefix(alias).visit(s))] += 1
        gone = old - now                    # in the old owner, not in the new one
        extra = now - old                   # in the new owner, not in the old one
        check(not extra, f"{owner}: nothing new in it but the lines that import the new modules ({len(glue)} statements)",
              [x[:160] for x in extra])
        not_moved = gone - moved
        not_old = moved - gone
        unused_imports = [x for x in not_moved if x.startswith(("Import(", "ImportFrom("))]
        check(not (not_moved - Counter(unused_imports)), f"{owner}: every statement that left it is in a new module",
              [x[:200] for x in (not_moved - Counter(unused_imports))])
        check(not not_old, f"{owner}: the new modules hold only statements that left it (as they were, less the {alias}. prefix)",
              [x[:200] for x in not_old])
        print(f"     {owner}: {sum(moved.values())} statements moved, unused imports dropped: "
              + ", ".join(re.findall(r"name='([\w.]+)'", "".join(unused_imports))))


def no_shadow():
    """3. No SRV.x / P.x in a new module stands for what was a local x (an argument, a variable, a loop or comprehension
    target of an enclosing function): those must have stayed bare."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from split_tool import _bound_in, SCOPES
    for owner, alias in OWNERS.items():
        for m in (NEW["luke_server"] if owner == "luke_server" else PHONE_NEW):
            tree = ast.parse((IFACE / f"{m}.py").read_text(encoding="utf-8"))
            bad = []

            def walk(n, bound):
                if isinstance(n, SCOPES):
                    bound = bound | _bound_in(n)[0]
                if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == alias and n.attr in bound:
                    bad.append(f"line {n.lineno}: {alias}.{n.attr}")
                for c in ast.iter_child_nodes(n):
                    walk(c, bound)
            walk(tree, frozenset())
            check(not bad, f"{m}: no {alias}.x where x is a local name", bad)


def main():
    names_check()
    no_shadow()
    if "--base" in sys.argv:
        same_code(sys.argv[sys.argv.index("--base") + 1])
    print(f"\n{'all checks passed' if not fails else str(len(fails)) + ' failed'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
