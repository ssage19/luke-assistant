"""The screen reader (luke_screen.classify) against real Claude Code screens, one folder per Claude Code version
(saved by capture.py). For each screen, `expected.json` says what Luke must read: the state, and for a prompt its kind,
whether it is read with certainty, the command and the option texts. Offline.
    python t_screens.py                    check every saved version
    python t_screens.py --write 2.1.322    (re)write that version's expected.json from the reader as it is now; read it
                                           before committing: it is the statement of what is right
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
import luke_screen  # noqa: E402


def read(path):
    lines = path.read_text(encoding="utf-8").split("\n")
    res = luke_screen.classify(lines)
    p = res.get("prompt") or {}
    out = {"state": res.get("state")}
    if p:
        out.update(kind=p.get("kind"), sure=bool(p.get("sure")), command=p.get("command") or "",
                   options=[o.get("text") for o in p.get("options") or []])
    return out


def versions():
    return sorted(d for d in HERE.iterdir() if d.is_dir() and d.name[:1].isdigit())


if len(sys.argv) > 2 and sys.argv[1] == "--write":
    d = HERE / sys.argv[2]
    exp = {f.stem: read(f) for f in sorted(d.glob("*.txt"))}
    (d / "expected.json").write_text(json.dumps(exp, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(exp, indent=1, ensure_ascii=False))
    sys.exit(0)

ok = bad = 0
for d in versions():
    ef = d / "expected.json"
    if not ef.exists():
        print(f"FAIL {d.name}: no expected.json (run t_screens.py --write {d.name} and read it)")
        bad += 1
        continue
    exp = json.loads(ef.read_text(encoding="utf-8"))
    for name, want in exp.items():
        f = d / f"{name}.txt"
        got = read(f) if f.exists() else {"missing": True}
        if got == want:
            ok += 1
        else:
            bad += 1
            print(f"FAIL {d.name}/{name}: want {want}\n     got  {got}")
print(f"{ok} passed, {bad} failed ({len(versions())} Claude Code version{'s' if len(versions()) != 1 else ''})")
sys.exit(1 if bad else 0)
