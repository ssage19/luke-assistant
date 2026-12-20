"""Contrast of the text/background pairs the Android app uses (docs/design.md tokens), both schemes.
Semi-transparent colours are blended onto what is beneath them first (web-build.md > Verify)."""

LIGHT = dict(bg="#ffffff", grouped="#f2f2f7", cell="#ffffff", cell2="#f2f2f7", bg2="#f2f2f7",
             label=("#000000", 1), label2=((60, 60, 67), .73), placeholder=((60, 60, 67), .76),
             accentText="#0062ce", accentFill="#0071ec", orangeText="#a15c00", greenText="#1f7a35",
             redText="#c4170c", purpleText="#8a2fb6", orange="#ff9500", red="#ff3b30", accent="#007aff", fill2=((120, 120, 128), .12), tint=((120, 120, 128), .12),
             core="#0a8fa3", coreText="#087a8b", listen="#b86e00",
             bubble=((0, 122, 255), .10), away=((255, 149, 0), .10), railEnd="#088aba")
DARK = dict(bg="#000000", grouped="#000000", cell="#1c1c1e", cell2="#2c2c2e", bg2="#1c1c1e",
            label=("#ffffff", 1), label2=((235, 235, 245), .6), placeholder=((235, 235, 245), .6),
            accentText="#3f9eff", accentFill="#0974df", orangeText="#ff9f0a", greenText="#30d158",
            redText="#ff453a", purpleText="#bf5af2", orange="#ff9f0a", red="#ff453a", accent="#0a84ff", fill2=((120, 120, 128), .24), tint=((10, 132, 255), .12),
            core="#45e0f5", coreText="#45e0f5", listen="#ff9f0a",
            bubble=((10, 132, 255), .20), away=((255, 159, 10), .18), railEnd="#36c9f7")


def rgb(v):
    if isinstance(v, tuple) and isinstance(v[0], str):
        v = v[0]
    if isinstance(v, str):
        v = v.lstrip("#"); return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4)), 1.0
    return v


def over(fg, bg):
    (c, a), (b, _) = rgb(fg), rgb(bg)
    return tuple(round(a * x + (1 - a) * y) for x, y in zip(c, b)), 1.0


def wash(color, bg, dark):
    c, _ = rgb(color)
    return over((c, .09 if dark else .10), bg)


def lum(c):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(x) for x in rgb(c)[0])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(fg, bg):
    fg = over(fg, bg) if isinstance(fg, tuple) and not isinstance(fg[0], str) else fg
    a, b = lum(fg), lum(bg)
    return (max(a, b) + .05) / (min(a, b) + .05)


def main():
    worst = gworst = 99
    for name, T in (("light", LIGHT), ("dark", DARK)):
        orange_card = wash(T["orange"], T["cell"], name == "dark")
        red_card = wash(T["red"], T["cell"], name == "dark")
        fill2_on_cell = over(T["fill2"], T["cell"])
        fill2_on_bg2 = over(T["fill2"], T["bg2"])
        pairs = [
            ("label on bg", "label", T["bg"]), ("label on cell", "label", T["cell"]), ("label on grouped", "label", T["grouped"]),
            ("label2 on cell", "label2", T["cell"]), ("label2 on grouped", "label2", T["grouped"]), ("label2 on bg2 (bars)", "label2", T["bg2"]),
            ("label2 on bg", "label2", T["bg"]),
            ("accentText on cell", "accentText", T["cell"]), ("accentText on bg2 (tab, top bar)", "accentText", T["bg2"]),
            ("accentText on tint/cell (tinted button)", "accentText", over(T["tint"], T["cell"])), ("accentText on tint/grouped", "accentText", over(T["tint"], T["grouped"])),
            ("white on accentFill (filled button)", "#ffffff", T["accentFill"]),
            ("orangeText on cell", "orangeText", T["cell"]), ("orangeText on bg2", "orangeText", T["bg2"]),
            ("orangeText on orange wash card", "orangeText", orange_card), ("label on orange wash card", "label", orange_card),
            ("label2 on orange wash card", "label2", orange_card), ("accentText on tint over orange card", "accentText", over(T["tint"], orange_card)),
            ("greenText on cell", "greenText", T["cell"]), ("redText on cell", "redText", T["cell"]),
            ("redText on red wash card", "redText", red_card), ("label on red wash card", "label", red_card),
            ("purpleText on cell", "purpleText", T["cell"]), ("purpleText on bg", "purpleText", T["bg"]),
            ("label on fill2 (field, exact words)", "label", fill2_on_cell), ("placeholder on fill2 over bg2 (composer)", "placeholder", fill2_on_bg2),
            ("label on cell2 (question block)", "label", T["cell2"]), ("orangeText on cell2", "orangeText", T["cell2"]),
            ("redText on bg2 (talk caption)", "redText", T["bg2"]),
            # the HUD character (2026-12-18): the selected tab and the state word in cyan, white capitals on the tiles
            ("coreText on bg2 (selected tab, state word)", "coreText", T["bg2"]), ("coreText on cell", "coreText", T["cell"]),
            ("purpleText on bg2 (state word, speaking)", "purpleText", T["bg2"]), ("white on a wordmark tile", "#ffffff", "#0d2f63"),
            # the PC's message style and the simpler header (2026-12-19)
            ("label in your bubble (accent tint over bg)", "label", over(T["bubble"], T["bg"])),
            ("label2 over your bubble (time) on bg", "label2", T["bg"]),
            ("LUKE label (accentText) on bg", "accentText", T["bg"]),
            ("updates row: label on fill2 over bg", "label", over(T["fill2"], T["bg"])),
            ("updates row: Show (accentText) on fill2 over bg", "accentText", over(T["fill2"], T["bg"])),
            ("n more waiting (accentText) on fill2 over bg", "accentText", over(T["fill2"], T["bg"])),
            ("Away chip (orangeText) on its tint (over white in light, the bar in dark)", "orangeText", over(T["away"], T["cell"] if name == "light" else T["bg2"])),
        ]
        graphics = [
            ("core on cell (row indicator, focus ring)", "core", T["cell"]), ("core on grouped", "core", T["grouped"]),
            ("core on bg2 (the line, the emblem)", "core", T["bg2"]), ("core on core wash (focused row)", "core", wash(T["core"], T["cell"], name == "dark")),
            ("listen on bg2 (recording line)", "listen", T["bg2"]), ("core cap on a tile", "core", "#0d2f63"),
            ("tile edge on bg2", "#2f6ab8", T["bg2"]),
            ("Luke's rail, top (accent) on bg", "accent", T["bg"]), ("Luke's rail, bottom (75 % core) on bg", "railEnd", T["bg"]),
        ]
        print(f"== {name}")
        for label, fg, bg in pairs:
            f = T.get(fg, fg)
            r = ratio(f, bg)
            worst = min(worst, r)
            print(f"  {r:5.2f}:1  {'OK ' if r >= 4.5 else 'LOW'}  {label}")
        for label, fg, bg in graphics:
            r = ratio(T.get(fg, fg), bg)
            gworst = min(gworst, r)
            print(f"  {r:5.2f}:1  {'OK ' if r >= 3 else 'LOW'}  (graphic) {label}")
    print(f"lowest text {worst:.2f}:1, lowest graphic {gworst:.2f}:1")


if __name__ == "__main__":
    main()
