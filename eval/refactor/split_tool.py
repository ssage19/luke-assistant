"""Move whole top-level statements out of a large module into a new one, with no change of behaviour.

Used for the 2026-12-17 split of luke_server.py and luke_phone.py (driven by split_server.py and split_phone.py here).

How a moved name is resolved, so the code does exactly what it did:
  * A name the moved code used that is still defined in the old module ("the owner") is read through the owner at call
    time: `OWNER.name` (OWNER is SRV for luke_server, P for luke_phone; the owner sets it when it imports the new module).
    That is how a module global was looked up before, so a value a test or another module puts on the owner is still seen.
  * A name the owner got from a plain top-level `import` is imported the same way by the new module.
  * Names in `force` (ones the tests replace on the owner) are read through the owner even when they move too.
  * Scoping is respected: a local variable, argument or comprehension target with the same name is left alone.
The owner gets `import new; new.OWNER = sys.modules[__name__]; from new import <every top-level name moved>  # noqa`,
so every old name is still an attribute of the owner.

Refuses (and changes nothing) when a range cuts a statement, when moved code rebinds an owner global (`global x`), or
when a name the moved code needs while the module is being imported is not defined yet at the place the import goes.
Line endings are kept (CRLF in, CRLF out).
"""
import ast
import sys
from pathlib import Path


CRLF = "\r\n"


class SplitError(Exception):
    pass


def _byte_to_char(line, col):
    return len(line.encode("utf-8")[:col].decode("utf-8"))


def _stmt_start(s):
    decos = getattr(s, "decorator_list", None) or []
    return min([s.lineno] + [d.lineno for d in decos])


def _defined_top(s):
    """Names a top-level statement binds in the module."""
    out = set()
    if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return {s.name}

    def walk(n):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
            return
        if isinstance(n, ast.Lambda) or isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            return
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                out.add((a.asname or a.name).split(".")[0])
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            out.add(n.id)
        if isinstance(n, ast.ExceptHandler) and n.name:
            out.add(n.name)
        for c in ast.iter_child_nodes(n):
            walk(c)
    walk(s)
    return out


SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


def _bound_in(scope):
    """Names bound locally in a function / lambda / comprehension scope (not descending into nested scopes)."""
    out, glob = set(), set()
    if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
        a = scope.args
        for x in a.posonlyargs + a.args + a.kwonlyargs:
            out.add(x.arg)
        if a.vararg: out.add(a.vararg.arg)
        if a.kwarg: out.add(a.kwarg.arg)
        body = scope.body if isinstance(scope.body, list) else [scope.body]
    else:
        body = [g.target for g in scope.generators]
        for g in scope.generators:
            for n in ast.walk(g.target):
                if isinstance(n, ast.Name):
                    out.add(n.id)
        return out, glob

    def walk(n):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
            for d in n.decorator_list:
                walk(d)
            if not isinstance(n, ast.ClassDef):
                for d in n.args.defaults + [d for d in n.args.kw_defaults if d is not None]:
                    walk(d)
            return
        if isinstance(n, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            if not isinstance(n, ast.Lambda):
                walk(n.generators[0].iter)
            return
        if isinstance(n, ast.Global) or isinstance(n, ast.Nonlocal):
            glob.update(n.names)
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for x in n.names:
                out.add((x.asname or x.name).split(".")[0])
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            out.add(n.id)
        if isinstance(n, ast.ExceptHandler) and n.name:
            out.add(n.name)
        if isinstance(n, ast.NamedExpr):
            pass
        for c in ast.iter_child_nodes(n):
            walk(c)
    for b in body:
        walk(b)
    return out - glob, glob


def _free_names(stmt):
    """(Name node, deferred) for every load of a module-level name in stmt. deferred: evaluated only when a function
    runs, not while the module is imported."""
    res = []

    def visit(n, scopes, deferred):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for d in n.decorator_list:
                visit(d, scopes, deferred)
            for d in n.args.defaults + [d for d in n.args.kw_defaults if d is not None]:
                visit(d, scopes, deferred)
            for x in n.args.posonlyargs + n.args.args + n.args.kwonlyargs + [n.args.vararg, n.args.kwarg]:
                if x is not None and x.annotation is not None:
                    visit(x.annotation, scopes, deferred)
            if n.returns is not None:
                visit(n.returns, scopes, deferred)
            bound, glob = _bound_in(n)
            if glob:
                res.append(("GLOBAL", n, sorted(glob)))
            for b in n.body:
                visit(b, scopes + [bound], True)
            return
        if isinstance(n, ast.Lambda):
            for d in n.args.defaults + [d for d in n.args.kw_defaults if d is not None]:
                visit(d, scopes, deferred)
            bound, _ = _bound_in(n)
            visit(n.body, scopes + [bound], True)
            return
        if isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            visit(n.generators[0].iter, scopes, deferred)
            bound, _ = _bound_in(n)
            inner = scopes + [bound]
            for i, g in enumerate(n.generators):
                if i:
                    visit(g.iter, inner, deferred)
                for c in g.ifs:
                    visit(c, inner, deferred)
            if isinstance(n, ast.DictComp):
                visit(n.key, inner, deferred)
                visit(n.value, inner, deferred)
            else:
                visit(n.elt, inner, deferred)
            return
        if isinstance(n, ast.ClassDef):
            for d in n.decorator_list + n.bases + [k.value for k in n.keywords]:
                visit(d, scopes, deferred)
            # a class body is its own scope, but methods do not see it; names assigned in it shadow globals only there
            cls_bound = set()
            for b in n.body:
                cls_bound |= _defined_top(b)
            for b in n.body:
                if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    visit(b, scopes, deferred)
                else:
                    visit(b, scopes + [cls_bound], deferred)
            return
        if isinstance(n, ast.Name):
            if not any(n.id in s for s in scopes):
                res.append((n.ctx.__class__.__name__, n, deferred))
            return
        for c in ast.iter_child_nodes(n):
            visit(c, scopes, deferred)
    visit(stmt, [], False)
    return res


def split(src, new, owner, owner_mod, ranges, doc, force=(), via_owner_from=(), place_after=None, note="", dry=False):
    """Move the top-level statements in `ranges` (1-based inclusive line numbers of src) to the new module `new`.
    owner: the name the new module uses for the old one (SRV / P). via_owner_from: modules whose names (imported into
    the owner with `from m import x`) the moved code reads through the owner instead of importing them itself.
    place_after: line of src after which the owner's import block goes (default: where the first range was)."""
    src, newf = Path(src), Path(src).parent / f"{new}.py"
    if newf.exists():
        raise SplitError(f"{newf} exists already")
    raw = src.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    nl = "\r\n" if crlf else "\n"
    lines = raw.splitlines(keepends=True)
    tree = ast.parse(raw)

    def in_ranges(a, b):
        for lo, hi in ranges:
            if lo <= a and b <= hi:
                return True
            if not (b < lo or a > hi):
                raise SplitError(f"statement at lines {a}-{b} is cut by range {lo}-{hi}")
        return False

    moved, kept = [], []
    for s in tree.body:
        (moved if in_ranges(_stmt_start(s), s.end_lineno) else kept).append(s)
    if not moved:
        raise SplitError("nothing to move")
    moved_defs = set().union(*[_defined_top(s) for s in moved])
    owner_defs, simple_imports, from_owner_imports = set(), {}, {}
    for s in kept:
        d = _defined_top(s)
        owner_defs |= d
        if isinstance(s, ast.Import):
            for a in s.names:
                simple_imports[(a.asname or a.name).split(".")[0]] = ("import", a.name, a.asname)
        elif isinstance(s, ast.ImportFrom) and s.level == 0:
            for a in s.names:
                key = a.asname or a.name
                if s.module in via_owner_from:
                    from_owner_imports[key] = s.module
                else:
                    simple_imports[key] = ("from", s.module, a.name, a.asname)
    both = moved_defs & owner_defs
    if both:
        raise SplitError(f"defined both in the moved code and in the owner: {sorted(both)}")
    force = set(force)

    edits, imports, owner_refs, problems = [], {}, {}, []
    for s in moved:
        for kind, node, deferred in _free_names(s):
            if kind == "GLOBAL":
                problems.append(f"`global {', '.join(deferred)}` in {node.name} (line {node.lineno})")
                continue
            name = node.id
            owner_name = name in owner_defs and name not in moved_defs
            if not owner_name and name not in force:
                continue
            if kind != "Load":
                if owner_name:
                    problems.append(f"{kind} of owner name {name} at line {node.lineno}")
                continue
            if owner_name and name in simple_imports and name not in force:
                imports[name] = simple_imports[name]
                continue
            edits.append((node.lineno, node.col_offset, name))
            owner_refs.setdefault(name, []).append((node.lineno, deferred))
    if problems:
        raise SplitError("; ".join(problems))

    # where the owner's import goes, and what the moved code needs from the owner while it is being imported
    first = min(_stmt_start(s) for s in moved)
    anchor = place_after if place_after is not None else first - 1
    defined_before = set()
    for s in kept:
        if s.end_lineno <= anchor:
            defined_before |= _defined_top(s)
    early = sorted({n for n, refs in owner_refs.items() for (ln, deferred) in refs if not deferred and n not in defined_before})
    if early:
        raise SplitError(f"needed while importing but not yet defined at line {anchor}: {early}")

    # apply the owner prefixes, right to left on each line
    lines = list(lines)
    by_line = {}
    for ln, col, name in edits:
        by_line.setdefault(ln, []).append((col, name))
    for ln, items in by_line.items():
        text = lines[ln - 1]
        for col, name in sorted(items, reverse=True):
            c = _byte_to_char(text, col)
            if text[c:c + len(name)] != name:
                raise SplitError(f"line {ln}: expected {name!r} at column {c}: {text!r}")
            text = text[:c] + owner + "." + text[c:]
        lines[ln - 1] = text

    # the moved text, range by range, comments and blank lines with it
    chunks = []
    for lo, hi in ranges:
        chunk = "".join(lines[lo - 1:hi]).strip("\r\n")
        chunks.append(chunk)
    body = (nl * 3).join(chunks)

    imp_lines = []
    order = []
    for s in tree.body:
        if isinstance(s, ast.Import):
            for a in s.names:
                order.append((a.asname or a.name).split(".")[0])
        elif isinstance(s, ast.ImportFrom):
            for a in s.names:
                order.append(a.asname or a.name)
    plain = [n for n in order if n in imports and imports[n][0] == "import"]
    froms = {}
    for n in order:
        if n in imports and imports[n][0] == "from":
            froms.setdefault(imports[n][1], []).append(imports[n])
    std = [n for n in plain if not imports[n][1].startswith("luke_")]
    own = [n for n in plain if imports[n][1].startswith("luke_")]
    for n in std:
        _, mod, asn = imports[n]
        imp_lines.append(f"import {mod}" + (f" as {asn}" if asn else ""))
    for mod, items in froms.items():
        names = ", ".join(i[2] + (f" as {i[3]}" if i[3] else "") for i in items)
        imp_lines.append(f"from {mod} import {names}")
    if own:
        imp_lines.append("")
    for n in own:
        _, mod, asn = imports[n]
        imp_lines.append(f"import {mod}" + (f" as {asn}" if asn else ""))
    head = [f'"""{doc.strip()}"""']
    if imp_lines:
        head += imp_lines
    if owner_refs:
        head += ["", f"{owner} = None                                   # the {owner_mod} module (set by it when it imports this one)"]
    head_text = "\n".join(head).replace("\r\n", "\n").replace("\n", nl)     # the header is written here with \n
    text = head_text + nl * 3 + body + nl

    # the owner: the moved lines go, the import block comes
    names = sorted(moved_defs, key=lambda x: (x.lstrip("_").lower(), x))
    block = ([f"# {note}"] if note else []) + [f"import {new}  # noqa: E402"]
    if owner_refs:
        block.append(f"{new}.{owner} = sys.modules[__name__]")
    row, rows = [], []
    for n in names:
        if sum(len(x) + 2 for x in row) + len(n) > 96 and row:
            rows.append(row)
            row = []
        row.append(n)
    if row:
        rows.append(row)
    lead = f"from {new} import ("
    for i, r in enumerate(rows):
        pre = lead if i == 0 else " " * len(lead)
        post = ")" if i == len(rows) - 1 else ","
        block.append(f"{pre}{', '.join(r)}{post}  # noqa: E402,F401")
    drop = set()
    for lo, hi in ranges:
        drop.update(range(lo, hi + 1))
    pieces, cur, cut = [], [], False
    for i, ln in enumerate(lines, 1):
        if i in drop:
            if not cut:
                pieces.append(cur)
                cur, cut = [], True
            if i == anchor:
                pieces.append("BLOCK")
            continue
        cut = False
        cur.append(ln)
        if i == anchor:
            pieces.append(cur)
            pieces.append("BLOCK")
            cur = []
    pieces.append(cur)
    if anchor == 0:
        pieces.insert(0, "BLOCK")
    # join the pieces; where lines were taken out, leave two blank lines. A block placed among the imports goes in as is.
    res, prev = "", None
    for pc in pieces:
        part = nl.join(block) + nl if pc == "BLOCK" else "".join(pc)
        if not part:
            continue
        if not res:
            res, prev = part, pc
            continue
        if place_after is not None and "BLOCK" in (pc, prev):
            res += part
        else:
            res = res.rstrip(CRLF) + nl * 3 + part.lstrip(CRLF)
        prev = pc
    joined = res
    if dry:
        return {"moved": names, "imports": sorted(imports), "via_owner": sorted(owner_refs), "new": str(newf),
                "owner_text": joined, "new_text": text}
    newf.write_bytes(text.encode("utf-8"))
    src.write_bytes(joined.encode("utf-8"))
    return {"moved": names, "imports": sorted(imports), "via_owner": sorted(owner_refs), "new": str(newf)}


if __name__ == "__main__":
    print(__doc__)
    sys.exit(0)
