"""Check 6 (1.3 validation): eval/redesign_build/contrast.py (the PC page's token pairs) plus every text and graphic
pair the 1.3 stylesheets add that it does not list yet (17-tasks.css, 18-record.css, 19-workbench.css, the 1.3 parts of
15-connections.css and 07-cards.css). Same method; read from the page's tokens. The computed check of the live page
is pc_a11y13.py; this is the token table, so a token change shows here without a browser.

    python contrast13.py        exit 1 if any text pair is under 4.5:1 or any graphic under 3:1
"""
import contextlib
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "redesign_build"))
sys.stdout.reconfigure(encoding="utf-8")
import contrast as C  # noqa: E402

NEW_TEXT = [
    # Record (18-record.css)
    ("--label", ["--bg-2"], "Record: the summary sentence (.recsum)"),
    ("--accent-text", ["--bg-2"], "Record: Back (.recback, 390 px)"),
    ("--label", ["--bg-2", "--segment-track"], "Record: an unchosen tab / day (.recseg, .recdays)"),
    ("--label", ["--bg-2", "--segment-track", "--segment-selected"], "Record: the chosen tab / day"),
    ("--label", ["--bg-cell"], "Record: a line (.recline)"),
    ("--label-2", ["--bg-cell"], "Record: time, meta, source, your words (.recwhen, .recmeta, .recsaid, .recstate)"),
    ("--orange-text", ["--bg-cell"], "Record: 'Waited for your yes' (.recheld)"),
    ("--red-text", ["--bg-cell"], "Record: a failed action's line (.r-failed)"),
    ("--label", ["--bg-cell", "--fill-2"], "Record: a chip (.recchip)"),
    ("--accent-text", ["--bg-cell"], "Record: Undo, 'n items' (.recundo, .recitems)"),
    ("--accent-text", ["--bg-cell", "--fill-3"], "Record: Undo under the pointer"),
    ("--label", ["--bg-cell", "--fill-3"], "Record: the item ids (.recids, mono)"),
    ("--label", ["--sheet-cell"], "Connections: a switch's label (.cnflag span)"),
    ("--accent-text", ["--sheet"], "Connections: 'See what left this PC' (.cnreclink)"),
    ("--accent-text", ["--sheet-cell"], "Connections: 'See what left this PC' if it sits in a cell"),
    # Test Read and the scope form (15-connections.css, 1.3)
    ("--label-2", ["--sheet-cell", "--fill-3"], "Test Read: the status line (.cnreadst)"),
    ("--label", ["--sheet-cell", "--fill-3"], "Test Read: the note (.cnreadnote)"),
    ("--label", ["--sheet-cell", "--fill-3", "--fill-2"], "Test Read: the sample question typed (.cnreadq input)"),
    ("--placeholder", ["--sheet-cell", "--fill-3", "--fill-2"], "Test Read: the sample question's placeholder"),
    ("--label", ["--sheet-cell", "--fill-3", "--fill-2"], "Test Read: Read (.cnreadq .prev)"),
    ("--label", ["--sheet-cell"], "Test Read: the block as the model gets it (.cnblock, own --sheet-cell)"),
    ("--label", ["--sheet-cell", "--fill-2"], "scope form: a list field's words (.cnform textarea)"),
    ("--placeholder", ["--sheet-cell", "--fill-2"], "scope form: a list field's example"),
    ("--label", ["--sheet-cell", "--fill-2"], "scope form: Cancel (.cnpbtns .askbtn, --label since 2026-12-21)"),
    # Reminders (17-tasks.css)
    ("--accent-text", ["--bg-2"], "a reminder card's word (.k-reminder .lcw)"),
    ("--accent-text", ["--bg-2", "--fill-2"], "a reminder card's Snooze / Later… (.cbtn)"),
    ("--label-2", ["--sheet-cell"], "quiet hours: 'from' / 'to' (.quiettimes label)"),
    ("--label", ["--sheet-cell", "--fill-2"], "quiet hours: a time (.quiettimes input)"),
    ("--label-2", ["--sheet-cell"], "Scheduled: ✕ (.schedx)"),
    ("--red-text", ["--sheet-cell"], "Scheduled: ✕ under the pointer (no tint since 2026-12-21)"),
    ("--label-2", ["--bg-cell"], "Today › Results: a run's state word (.tdrunst)"),
    ("--orange-text", ["--bg-cell"], "Today › Results: 'Needs you'"),
    ("--green-text", ["--bg-cell"], "Today › Results: 'Finished'"),
    ("--red-text", ["--bg-cell"], "Today › Results: 'Failed', 'Stopped'"),
    ("--accent-text", ["--bg-cell", "--fill-2"], "Today › Results: Copy back… / Open (.tdacts .cbtn)"),
    # Workbench (19-workbench.css)
    ("--green-text", ["--bg-2"], "a result card's word (.k-result .lcw)"),
    ("--label", ["--sheet"], "Copy back: the heading"),
    ("--label-2", ["--sheet"], "Copy back: the lead (.wblead)"),
    ("--accent-text", ["--sheet-cell"], "Copy back: 'New' (.wbact)"),
    ("--orange-text", ["--sheet-cell"], "Copy back: 'Replace' (.a-overwrite .wbact)"),
    ("--label-2", ["--sheet-cell"], "Copy back: 'Skip', a reason, a size (.wbsub, .wbsize)"),
    ("--label", ["--sheet-cell"], "Copy back: where it goes (.wbto, mono)"),
    # Hand-off (07-cards.css, 50-handoff.js)
    ("--accent-text", ["--bg", "--fill-2"], "Take This With Me (.tsbtn) on the session line"),
    ("--accent-text", ["--term-bg", "--fill-2"], "Take This With Me if the line sits on the terminal's colour"),
    ("--accent-text", ["--bg-elevated", "--fill-2"], "the hand-off toast's Use / Dismiss (.tact)"),
    ("--label", ["--bg-elevated"], "the hand-off toast's words"),
]
NEW_GRAPHICS = [
    ("--accent", ["--bg-2"], "a reminder card's rail (.k-reminder)"),
    ("--green-text", ["--bg-2"], "a result card's rail (.k-result, --green-text since 2026-12-21)"),
    ("--accent", ["--bg"], "a list change's dot (.qline.qtask::before)"),
    ("--red", ["--sheet-cell", "--fill-2"], "quiet hours: a time that is not valid (inset ring)"),
    ("--ring", ["--bg-2", "--segment-track"], "focus ring on a Record tab / day"),
    ("--ring", ["--sheet"], "focus ring on the Copy back sheet"),
    ("--ring", ["--sheet-cell", "--fill-3"], "focus ring on the Test Read field and block"),
]


def main():
    have = {(fg, tuple(l)) for fg, l, _ in C.PAIRS}
    gh = {(fg, tuple(l)) for fg, l, _ in C.GRAPHICS}
    added_t = [p for p in NEW_TEXT if (p[0], tuple(p[1])) not in have]
    added_g = [p for p in NEW_GRAPHICS if (p[0], tuple(p[1])) not in gh]
    missing = []
    for t in (C.LIGHT, C.DARK):
        for fg, layers, where in added_t + added_g:
            for k in [fg] + layers:
                if k.startswith("--") and k not in t:
                    missing.append((k, where))
    if missing:
        print("tokens not found (pair left out):", sorted(set(missing)))
        added_t = [p for p in added_t if all(not k.startswith("--") or (k in C.LIGHT and k in C.DARK) for k in [p[0]] + p[1])]
        added_g = [p for p in added_g if all(not k.startswith("--") or (k in C.LIGHT and k in C.DARK) for k in [p[0]] + p[1])]
    C.PAIRS += added_t
    C.GRAPHICS += added_g
    print(f"contrast.py lists {len(C.PAIRS) - len(added_t)} text and {len(C.GRAPHICS) - len(added_g)} graphic pairs; "
          f"1.3 adds {len(added_t)} text and {len(added_g)} graphic pairs (the others were already listed)\n")
    buf = io.StringIO()
    code = 0
    with contextlib.redirect_stdout(buf):
        try:
            C.main()
        except SystemExit as e:
            code = e.code or 0
    out = buf.getvalue()
    print(out)
    new_low = [l for l in out.splitlines() if "LOW" in l and any(w in l for _, _, w in added_t + added_g)]
    print("1.3 pairs under the bar:", len(new_low))
    for l in new_low:
        print("  " + l.strip())
    sys.exit(code)


if __name__ == "__main__":
    main()
