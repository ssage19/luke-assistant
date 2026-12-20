"""Contrast of every text pair the web phone app uses (interface/phone_web/app.css, 2026-12-18), both schemes, by the
steps of apple-design-skill's web-build.md > Verify: blend a translucent colour onto what is under it, linearise,
relative luminance, ratio. Every pair must reach 4.5:1.

    python contrast.py
"""


def rgb(c):
    c = c.strip()
    if c.startswith("#"):
        return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) + (1.0,)
    nums = [float(x) for x in c[c.index("(") + 1:-1].split(",")]
    return tuple(nums[:3]) + (nums[3] if len(nums) > 3 else 1.0,)


def over(fg, bg):
    """fg (maybe translucent) over an opaque bg -> opaque (r, g, b)."""
    f, b = rgb(fg) if isinstance(fg, str) else fg, rgb(bg) if isinstance(bg, str) else bg
    a = f[3]
    return tuple(a * f[i] + (1 - a) * b[i] for i in range(3)) + (1.0,)


def lum(c):
    def lin(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2])


def ratio(fg, *layers):
    """fg on layers (top first, the last opaque)."""
    base = rgb(layers[-1])
    for layer in reversed(layers[:-1]):
        base = over(layer, base)
    f = over(fg, base)
    a, b = lum(f), lum(base)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


L = dict(cell="#ffffff", grouped="#f2f2f7", label="#000000", label2="rgba(60,60,67,.73)", ph="rgba(60,60,67,.76)",
         fill2="rgba(120,120,128,.12)", accent_text="#0062ce", accent_fill="#0071ec", green="#1f7a35", orange="#a15c00",
         red="#c4170c", purple="#8a2fb6", badge="#c4170c", bar="rgba(249,249,251,.82)", white="#ffffff")
D = dict(cell="#1c1c1e", grouped="#000000", label="#ffffff", label2="rgba(235,235,245,.6)", ph="rgba(235,235,245,.6)",
         fill2="rgba(120,120,128,.24)", accent_text="#3f9eff", accent_fill="#0974df", green="#30d158", orange="#ff9f0a",
         red="#ff6961", purple="#d08bf5", badge="#d70015", bar="rgba(22,22,24,.82)", white="#ffffff")
PAIRS = [
    ("primary text on a cell", "label", "cell"), ("primary text on the grouped background", "label", "grouped"),
    ("secondary text on a cell", "label2", "cell"), ("secondary text on the grouped background", "label2", "grouped"),
    ("secondary text on a tinted block in a cell", "label2", "fill2", "cell"),
    ("placeholder in a field on a cell", "ph", "cell"), ("placeholder in a tinted field on grouped", "ph", "fill2", "grouped"),
    ("blue text on a cell", "accent_text", "cell"), ("blue text on grouped", "accent_text", "grouped"),
    ("blue text on a tinted button on a cell", "accent_text", "fill2", "cell"),
    ("blue text on a tinted button on grouped", "accent_text", "fill2", "grouped"),
    ("white on the prominent button", "white", "accent_fill"), ("white on the badge / recording", "white", "badge"),
    ("Running (green) on a cell", "green", "cell"), ("Running on grouped", "green", "grouped"),
    ("Needs you (orange) on a cell", "orange", "cell"), ("Needs you on grouped", "orange", "grouped"),
    ("Needs you on the bar", "orange", "bar", "grouped"),
    ("Stalled / errors (red) on a cell", "red", "cell"), ("errors on grouped", "red", "grouped"),
    ("Claude (purple) on a cell", "purple", "cell"), ("Claude on grouped", "purple", "grouped"),
    ("tab label on the bar", "label2", "bar", "grouped"), ("selected tab on the bar", "accent_text", "bar", "grouped"),
    ("primary text on the bar", "label", "bar", "grouped"),
    # the HUD character (2026-12-18): the selected tab's word is cyan, the wordmark's capitals are white on deep blue
    ("selected tab (cyan) on the bar", "core_text", "bar", "grouped"), ("white capital on a wordmark tile", "white", "tile"),
    # the PC's message style and the simpler header (2026-12-19)
    ("your words in the bubble (accent tint) on grouped", "label", "tint", "grouped"),
    ("the bubble's time / state line on grouped", "label2", "grouped"),
    ("LUKE label (blue) over his rail on grouped", "accent_text", "grouped"),
    ("updates row: count on its fill on grouped", "label", "fill2", "grouped"),
    ("updates row: Show (blue) on its fill on grouped", "accent_text", "fill2", "grouped"),
    ("Away chip (orange) on its tint on the bar", "orange", "away", "bar", "grouped"),
    ("n more waiting (blue) on its fill on grouped", "accent_text", "fill2", "grouped"),
]
# graphics (indicators, rings, the line): 3:1 against what is next to them
for T, core, core_text, listen in ((L, "#0a8fa3", "#087a8b", "#b86e00"), (D, "#45e0f5", "#45e0f5", "#ff9f0a")):
    T.update(core=core, core_text=core_text, listen=listen, tile="#0d2f63", tile_edge="#2f6ab8")
L.update(tint="rgba(0,122,255,.1)", away="rgba(255,149,0,.1)", accent="#007aff", rail_end="#088aba")
D.update(tint="rgba(10,132,255,.2)", away="rgba(255,159,10,.18)", accent="#0a84ff", rail_end="#36c9f7")
GRAPHICS = [
    ("open row's cyan indicator on a cell", "core", "cell"), ("focus ring (cyan) on a cell", "core", "cell"),
    ("focus ring (cyan) on grouped", "core", "grouped"), ("voice line (cyan) on the bar", "core", "bar", "grouped"),
    ("voice line recording (amber) on the bar", "listen", "bar", "grouped"),
    ("cyan cap line on a wordmark tile", "core", "tile"), ("tile edge against the bar", "tile_edge", "bar", "grouped"),
    # (2026-12-19) Luke's rail, blue at the top into his cyan at the bottom (75 % core), on the conversation's background
    ("Luke's rail, top (accent) on grouped", "accent", "grouped"), ("Luke's rail, bottom (core mix) on grouped", "rail_end", "grouped"),
]
worst = 99
gworst = 99
for name, T in (("light", L), ("dark", D)):
    print(f"--- {name}")
    for p in PAIRS:
        r = ratio(T[p[1]], *[T[k] for k in p[2:]])
        worst = min(worst, r)
        print(f"{r:5.2f}:1  {'ok ' if r >= 4.5 else 'LOW'}  {p[0]}")
    for p in GRAPHICS:
        r = ratio(T[p[1]], *[T[k] for k in p[2:]])
        gworst = min(gworst, r)
        print(f"{r:5.2f}:1  {'ok ' if r >= 3 else 'LOW'}  (graphic) {p[0]}")
print(f"lowest text {worst:.2f}:1, lowest graphic {gworst:.2f}:1")
