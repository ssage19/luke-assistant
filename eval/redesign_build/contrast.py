"""WCAG 2.x contrast of every text colour on every surface it is used on, in both schemes, read from the page's
tokens (interface/ui/src/css/00-tokens.css). Method: apple-design-skill's web-build.md > Verify (blend a
translucent colour onto what is beneath it, linearise, relative luminance, ratio).

    python eval\\redesign_build\\contrast.py            prints every pair; exit 1 if any is under 4.5:1
"""
import re
import sys
from pathlib import Path

CSS = (Path(__file__).resolve().parents[2] / "interface" / "ui" / "src" / "css" / "00-tokens.css").read_text(encoding="utf-8")


def block(sel_re):
    m = re.search(sel_re + r"\s*\{(.*?)\n\s*\}", CSS, re.S)
    return dict(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", m.group(1)))


LIGHT = block(r":root")
DARK = dict(LIGHT, **block(r":root\[data-theme=\"dark\"\]"))
for _t in (LIGHT, DARK):                                       # var(--x) aliases, such as --ring: var(--core)
    for _k, _v in list(_t.items()):
        while _v.strip().startswith("var(--"):
            _v = _t[_v.strip()[4:-1]]
        _t[_k] = _v


def parse(c):
    c = c.strip()
    if c.startswith("#"):
        h = c[1:]
        if len(h) == 3:
            h = "".join(x * 2 for x in h)
        return [int(h[i:i + 2], 16) for i in (0, 2, 4)] + [1.0]
    p = [float(x) for x in re.findall(r"[\d.]+", c)]
    return p[:3] + [p[3] if len(p) > 3 else 1.0]


def over(fg, bg):
    a = fg[3]
    return [a * fg[i] + (1 - a) * bg[i] for i in range(3)] + [1.0]


def lum(c):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(x) for x in c[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def surface(t, *layers):
    """An opaque colour from the bottom layer up: surface(t, '--bg-cell', '--orange-tint')."""
    c = parse(t[layers[0]])
    for l in layers[1:]:
        c = over(parse(t[l] if l.startswith("--") else l), c)
    return c


# (text token, surface layers bottom-up, where it is used)
PAIRS = [
    ("--label", ["--bg"], "conversation, toolbar"),
    ("--label-2", ["--bg"], "captions, times, status line, tele"),
    ("--accent-text", ["--bg"], "Copy, links"),
    ("--orange-text", ["--bg"], "a waiting status line"),
    ("--placeholder", ["--bg", "--fill-2"], "the composer hint"),
    ("--label", ["--bg", "--fill-2"], "typed words, mono message blocks"),
    ("--accent-text", ["--bg", "--fill-2"], "tinted buttons (Later, Ask)"),
    ("--on-accent", ["--accent-fill"], "prominent buttons, the mic, send"),
    ("--label", ["--bg-2"], "inspector headings, cards with structure"),
    ("--label-2", ["--bg-2"], "inspector captions"),
    ("--accent-text", ["--bg-2"], "Clear Done, Details"),
    ("--orange-text", ["--bg-2"], "'2 need you'"),
    ("--label", ["--bg-cell"], "project names, standing lines"),
    ("--label-2", ["--bg-cell"], "purpose lines, ages, Linked"),
    ("--green-text", ["--bg-cell"], "Running, Live"),
    ("--orange-text", ["--bg-cell"], "Needs you, Permission"),
    ("--red-text", ["--bg-cell"], "Stalled, deny options"),
    ("--accent-text", ["--bg-cell"], "In focus, links in rows"),
    ("--label", ["--bg-cell", "--orange-tint"], "a project's question"),
    ("--orange-text", ["--bg-cell", "--orange-tint"], "question numbers"),
    ("--label", ["--bg-cell", "--focus-tint"], "the row in focus"),                  # one accent (2026-12-19)
    ("--label-2", ["--bg-cell", "--focus-tint"], "captions on the row in focus"),
    ("--orange-text", ["--bg-cell", "--focus-tint"], "status of the row in focus"),
    ("--green-text", ["--bg-cell", "--focus-tint"], "'Running' on the row in focus"),
    ("--accent-text", ["--bg-cell", "--focus-tint"], "'In focus'"),
    ("--label", ["--bg-cell", "--fill-3"], "an open row"),
    ("--label-2", ["--bg-cell", "--fill-3"], "captions of an open row"),
    ("--accent-text", ["--bg-cell", "--fill-2"], "row buttons"),
    ("--label", ["--bg-cell", "--fill-2"], "More, command blocks"),
    ("--label", ["--sheet"], "settings sidebar"),
    ("--label-2", ["--sheet"], "settings group headers"),
    ("--accent-text", ["--sheet"], "Done"),
    ("--label", ["--sheet-cell"], "settings rows"),
    ("--label-2", ["--sheet-cell"], "settings footnotes"),
    ("--accent-text", ["--sheet-cell"], "Try Voice, Show More"),
    ("--red-text", ["--sheet-cell"], "Reset to Defaults"),
    ("--green-text", ["--sheet-cell"], "a field that checks out"),
    ("--label", ["--sheet-cell", "--fill-2"], "pop-up menus, fields"),
    ("--placeholder", ["--sheet-cell", "--fill-2"], "field hints in settings"),
    ("--label", ["--bg-elevated"], "banner, palette, popovers"),
    ("--label-2", ["--bg-elevated"], "palette hints, banner times"),
    ("--accent-text", ["--bg-elevated", "--fill-2"], "the banner's Undo"),
    ("--label", ["--bg", "--accent-tint"], "since-you-looked strip"),
    ("--accent-text", ["--bg", "--accent-tint"], "'Since 11:40'"),
    ("--label", ["--bg", "--orange-tint"], "usage strip, inbox"),
    ("--orange-text", ["--bg", "--orange-tint"], "'Usage limit', inbox title"),
    ("--label", ["--bg-2", "--fill"], "selected settings section"),
    ("--accent-text", ["--bg", "--accent-tint"], "diff hunk headers"),
    ("--green-text", ["--bg", "rgba(52,199,89,.14)"], "diff added lines"),
    ("--red-text", ["--bg", "--red-tint"], "diff removed lines"),
    ("#ffffff", ["--red-fill"], "badges"),
    ("--purple-text", ["--bg"], "Claude in the mode switch"),
    ("--red-text", ["--bg-2"], "a critical reading on This PC"),
    ("--red-text", ["--bg", "--red-tint"], "Stop, in the toolbar"),
    ("--label", ["--sheet-cell", "--fill-2"], "✕ buttons in Settings lists"),
    ("--label", ["--bg-cell", "--fill-2"], "✕ on a finished row"),
    ("--accent-text", ["--bg-2", "--fill-2"], "live card buttons (Deny's neighbours, Reply…, Open)"),        # live cards (2026-12-18)
    ("--red-text", ["--bg-2", "--fill-2"], "Deny on a live card"),
    ("--label", ["--bg-2", "--fill-2"], "commands on a live card"),
    ("--green-text", ["--bg-2"], "'Done' on a finished card"),
    ("--label-2", ["--bg", "--glass-bg"], "the state word beside his voice line (Thinking, Listening…)"),       # one-row header (2026-12-19)
    ("--orange-text", ["--bg", "--orange-tint"], "the header's Away control"),
    ("--label", ["--bg-elevated", "--fill-3"], "inbox items in the Alerts popover"),
    ("--label-2", ["--bg-elevated", "--fill-3"], "inbox notes in the Alerts popover"),
    ("--label", ["--bg-elevated", "--fill-3", "--fill-2"], "inbox options in the Alerts popover"),
    ("--label", ["--bg-cell"], "a reply box on a live card"),
    ("--placeholder", ["--sheet-cell", "--fill-2"], "a floating label resting in an empty Settings field"),      # motion (2026-12-19)
    ("--label", ["--sheet-cell", "--fill-2"], "a floating label floated up in a Settings field"),
    ("--placeholder", ["--bg", "--fill-2"], "a floating label resting in an empty wizard field"),
    ("--label", ["--bg", "--fill-2"], "a floating label floated up in a wizard field"),
    ("--placeholder", ["--sheet", "--fill-2"], "a floating label resting in a field of the wizard opened as a sheet"),
    ("--label", ["--sheet", "--fill-2"], "a floating label floated up in the wizard opened as a sheet"),
    ("--label", ["--sheet-cell", "--accent-tint", "--fill-2"], "the pairing code's digit boxes in Settings"),
    ("--label", ["--bg", "--fill-2"], "the pairing code's digit boxes in the wizard"),
    # plain descriptions in setup and Settings (2026-12-19, 14-setup-help.css)
    ("--label-2", ["--bg-cell"], "a wizard card's 'Your words go to …'"),
    ("--accent-text", ["--bg-cell"], "a wizard card's 'why recommended' line"),
    ("--accent-text", ["--bg-cell", "--accent-tint"], "'why recommended' on the chosen card"),
    ("--accent-text", ["--bg-cell"], "'Recommended for you' (its own --bg-cell, also on the chosen card)"),
    ("--label", ["--bg-2", "--fill-3"], "How? steps in a wizard panel"),
    ("--label", ["--bg-2", "--fill-3", "--fill-2"], "a command in the How? steps"),
    ("--accent-text", ["--bg-2"], "How? in a wizard panel"),
    ("--accent-text", ["--bg"], "How? on the Phone step"),
    ("--label-2", ["--bg"], "skip line, progress words, 'why we ask' leads"),
    ("--bg", ["--label"], "a dot's step name"),
    ("--placeholder", ["--sheet", "--fill-2"], "the Settings search field's hint"),
    ("--label", ["--sheet", "--fill-2"], "words typed in the Settings search"),
    ("--label-2", ["--sheet-cell"], "a Settings row's description"),
    ("--label-2", ["--sheet"], "descriptions under list headings and buttons"),
    # Settings › Connections (1.2.2, 2026-12-20, 15-connections.css)
    ("--orange-text", ["--sheet-cell"], "a builtin's fix line"),
    ("--label", ["--sheet-cell", "--fill-2"], "a connection's Test / Edit / Tools buttons"),
    ("--red-text", ["--sheet-cell"], "'Remove It? Press Again' (its own --sheet-cell, a red edge)"),
    ("--label", ["--sheet-cell", "--fill-3"], "an MCP tool's name, 'I know this only reads'"),
    ("--label-2", ["--sheet-cell", "--fill-3"], "an MCP tool's description"),
    ("--green-text", ["--sheet-cell"], "'Reads only' badge (its own --sheet-cell)"),
    ("--label", ["--sheet-cell", "--fill-3"], "a kind card's name"),
    ("--label-2", ["--sheet-cell", "--fill-3"], "a kind card's line"),
    ("--label", ["--sheet-cell", "--accent-tint"], "the chosen kind card's name"),
    ("--label", ["--sheet-cell", "--accent-tint"], "the chosen kind card's line"),
    ("--label-2", ["--bg"], "'Used: …' under a reply"),
    # Today (1.3, 16-today.css)
    ("--label", ["--bg-2", "--segment-track", "--segment-selected"], "the side panel's chosen segment (Today | Work in progress)"),
    ("--label", ["--bg-2", "--segment-track"], "the side panel's other segment"),
    ("--label-2", ["--bg-2"], "a Today section heading, the footer and its sources"),
    ("--accent-text", ["--bg-2"], "Today's Record link"),
    ("--label", ["--bg-cell"], "a Today row's title"),
    ("--label-2", ["--bg-cell"], "a Today row's time, subject, source caption; a past event"),
    ("--accent-text", ["--bg-cell"], "the next event's countdown"),
    ("--green-text", ["--bg-cell"], "'Now' while the next event is on"),
    ("--orange-text", ["--bg-cell"], "'Overlaps …' and 'Needs you' on Today"),
    ("--red-text", ["--bg-cell"], "an overdue task, a source that couldn't be read"),
    ("--label-2", ["--bg-cell", "--fill-3"], "a Today project row under the pointer"),
    ("--label", ["--bg-2", "--fill-2"], "the Add field's words"),
    ("--placeholder", ["--bg-2", "--fill-2"], "the Add field's placeholder"),
    ("--on-accent", ["--accent-fill"], "the Add button"),
    # easier setup (1.3.1, 24-easier-setup.css)
    ("--label", ["--sheet-cell"], "what the address or a calendar link found"),
    ("--label-2", ["--sheet-cell"], "its two lines of help"),
    ("--green-text", ["--sheet-cell"], "found / read: it works"),
    ("--red-text", ["--sheet-cell"], "found nothing / a link that cannot work"),
    ("--orange-text", ["--sheet-cell"], "found, but a password won't work"),
    ("--label", ["--sheet-cell", "--fill-2"], "Open the App Password Page on its box"),
    ("--accent-text", ["--bg-2"], "Today: Hide on Getting set up"),
    ("--green-text", ["--bg-cell"], "Today: Getting set up, a done item's check"),
    ("--label", ["--bg-cell", "--fill-2"], "Today: a Getting set up button that waits (before its opacity)"),
    ("--green-text", ["--sheet-cell"], "Check This PC: a fix that worked"),
    ("--red-text", ["--sheet-cell"], "Check This PC: a fix that didn't"),
    ("--accent-text", ["--bg-cell", "--fill-2"], "Today: a Getting set up button after the first, plain (polish 1.3.1)"),
    ("--accent-text", ["--bg-cell", "--fill-2"], "Today: Try Again when Today could not be read (polish 1.3.1)"),
    ("--label-2", ["--bg-cell"], "Today: the words when Today could not be read (polish 1.3.1)"),
]


# graphics (not text): 3:1 against what they sit on (WCAG 1.4.11)
GRAPHICS = [
    ("--core", ["--bg"], "the voice line, idle and thinking (the only use of --core)"),
    ("--listen", ["--bg"], "the voice line while he listens"),
    ("--purple", ["--bg"], "the voice line while Claude speaks"),
    ("--red", ["--bg"], "the voice line when the machine is critical"),
    ("--ring", ["--bg"], "the focus ring"),
    ("--ring", ["--bg-cell"], "the focus ring on rows"),
    ("--ring", ["--bg-2"], "the focus ring in the inspector"),
    ("--ring", ["--sheet-cell"], "the focus ring in Settings"),
    ("--ring", ["--sheet"], "the focus ring in the settings sidebar"),
    ("--ring", ["--bg", "--fill-2"], "the composer field's ring"),
    ("--ring", ["--bg-elevated"], "the focus ring in the Alerts popover"),
    ("--accent", ["--bg-cell", "--focus-tint"], "the accent rail of the row in focus"),
    ("--accent", ["--bg", "--fill"], "the active session tab's underline"),
    ("--accent-text", ["--bg-2", "--fill"], "the active rail tab's edge"),
    ("--accent", ["--sheet-cell", "--accent-tint"], "the chosen kind card's ring (Connections)"),
    ("--red", ["--sheet-cell", "--fill-2"], "a Connections field that needs fixing"),
    ("--accent-text", ["--sheet-cell", "--fill-2"], "a connection's kind icon"),
    ("--label-2", ["--bg-cell"], "a Today task's check button (1.3)"),
    ("--accent", ["--bg-cell"], "the unread dot on a Today mail row (with the word in its row's name)"),
    ("--green-text", ["--bg-cell"], "a result card's dot, beside its word Result (polish 1.3.1)"),
    # a session tab's status dot (green, amber, grey, red, hollow) is not the only carrier: the state is in its
    # accessible name and tooltip, as on the board rows, whose dots are the same system colours
]


def main():
    bad = 0
    for name, t in (("light", LIGHT), ("dark", DARK)):
        print(f"\n{name} (graphics, 3:1)")
        for fg, layers, where in GRAPHICS:
            s = surface(t, *layers)
            r = ratio(parse(t[fg]), s)
            bad += r < 3
            print(f"  {'ok ' if r >= 3 else 'LOW'} {r:5.2f}:1  {fg:14} on {' + '.join(layers):34} {where}")
        print(f"\n{name} (text, 4.5:1)")
        for fg, layers, where in PAIRS:
            s = surface(t, *layers)
            f = parse(fg) if fg.startswith("#") else parse(t[fg])
            r = ratio(over(f, s), s)
            ok = r >= 4.5
            bad += not ok
            print(f"  {'ok ' if ok else 'LOW'} {r:5.2f}:1  {fg:14} on {' + '.join(layers):34} {where}")
    print(f"\n{bad} pairs under 4.5:1")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
