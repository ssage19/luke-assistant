"""Check 6 (1.3 validation): eval/redesign_build/contrast_phone.py (the web phone app's colour pairs) plus the pairs the
1.3 part of interface/phone_web/app.css adds: Today, the list, reminder and result cards, results, the brief, the
Record, the connections' "couldn't read". Same method and the same token values (contrast_phone.py's L and D), plus
the 1.3 tokens read here from app.css (--label-3, --green, --core-text). A past event is drawn at opacity .55: its
colours are composited at .55 over the cell, as the browser does.

    python contrast_phone13.py      exit 1 if any 1.3 text pair is under 4.5:1 or any 1.3 graphic under 3:1
"""
import contextlib
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "redesign_build"))
sys.stdout.reconfigure(encoding="utf-8")
with contextlib.redirect_stdout(io.StringIO()):
    import contrast_phone as CP  # noqa: E402  (it prints its own table on import)

L, D = dict(CP.L), dict(CP.D)
L.update(label3="rgba(60,60,67,.3)", green_fill="#34c759")
D.update(label3="rgba(235,235,245,.3)", green_fill="#30d158")


def past(T, fg):
    """fg drawn inside a row at opacity .55 over a cell: (fg over cell) at alpha .55 over the cell."""
    c = CP.over(T[fg], T["cell"])
    return f"rgba({c[0]:.0f},{c[1]:.0f},{c[2]:.0f},.55)"


TEXT = [
    ("Today: the countdown to what is next (.td-in, --core-text) on a cell", "core_text", "cell"),
    ("Today: a time (.td-time) on a cell", "label2", "cell"),
    ("Today: a past event's time (.td-row.past .td-time; no opacity since 2026-12-21)", "label2", "cell"),
    ("Today: a past event's title (.td-row.past .t, --label-2 since 2026-12-21)", "label2", "cell"),
    ("Today: 'Overlaps …' (.td-warn) on a cell", "orange", "cell"),
    ("Today: 'Couldn't read …' (.td-bad) on a cell", "red", "cell"),
    ("Today: 'Couldn't read …' as a footnote on grouped", "red", "grouped"),
    ("Today: 'Now' (.td-now) on a cell", "green", "cell"),
    ("Today: a result's state word (.word) on a cell", "label2", "cell"),
    ("Today: 'Finished' (.word.run)", "green", "cell"), ("Today: 'Needs you' (.word.hot)", "orange", "cell"),
    ("Today: 'Failed' (.word.bad)", "red", "cell"),
    ("Today: the brief (.brief) on a cell", "label", "cell"),
    ("Today: a list change's line (.tdline) on grouped", "label2", "grouped"),
    ("Today: Undo (.qundo, blue) on grouped", "accent_text", "grouped"),
    ("Today: the footer (.tdfoot) on grouped", "label2", "grouped"),
    ("Today / Record: the lede on grouped", "label2", "grouped"),
    ("Record: a line (.rec-row .l) on a cell", "label", "cell"),
    ("Record: time and details (.rec-row .when, .s) on a cell", "label2", "cell"),
    ("Settings: 'Couldn't read' (.conn-last.bad) on a cell", "red", "cell"),
    ("Settings: Record (#recordBtn) on a cell", "label", "cell"),
    ("a reminder / result card's words on a cell", "label", "cell"),
    ("a reminder card's buttons (blue on a tinted button)", "accent_text", "fill2", "cell"),
]
GRAPHICS = [
    ("a reminder card's rail (accent) on a cell", "accent", "cell"),
    ("a result card's rail (--green-text since 2026-12-21) on a cell", "green", "cell"),
    ("the brief's rail (accent) on a cell", "accent", "cell"),
    ("a task's check circle (label-2 ring) on a cell", "label2", "cell"),
    ("a task's check, done (--green-text fill since 2026-12-21) on a cell", "green", "cell"),
    ("Record's chevron (label-2 since 2026-12-21) on a cell", "label2", "cell"),
]


def r(T, fg, *layers):
    f = past(T, fg[5:]) if fg.startswith("PAST:") else T[fg]
    return CP.ratio(f, *[T[k] for k in layers])


def main():
    bad = 0
    for name, T in (("light", L), ("dark", D)):
        print(f"--- {name}")
        for p in TEXT:
            v = r(T, p[1], *p[2:])
            bad += v < 4.5
            print(f"{v:5.2f}:1  {'ok ' if v >= 4.5 else 'LOW'}  {p[0]}")
        for p in GRAPHICS:
            v = r(T, p[1], *p[2:])
            bad += v < 3
            print(f"{v:5.2f}:1  {'ok ' if v >= 3 else 'LOW'}  (graphic) {p[0]}")
    print(f"{bad} 1.3 pairs under the bar")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
