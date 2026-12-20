# LUKE theme A: INSTRUMENT

## Concept

LUKE is the instrument panel of an expensive machine: cold near-black surfaces in four steps, hairlines, cut corners
and dense small type, with nothing lit that is not live. Cyan is LUKE working; one hot yellow is kept for a single
meaning, "this is waiting for you", so the eye lands on it from across the room. The futurism is in the geometry and
the type, not in glow: no text shadow anywhere, no background wash, and nothing moves while nothing is happening.

## Signature details

1. **The cut corner with a drawn edge.** Every chamfered thing (buttons, mode switch, status plate, input, switches,
   overlay panels, toast, the wordmark plates) uses one rule: `clip-path` cuts top-left and bottom-right, two corner
   gradients draw the outline back along the cut, so the hairline never breaks. A component sets only `--edge`,
   `--fill` and a cut size; every state changes those two colours and nothing else.
2. **The yellow plate.** Solid yellow with near-black type appears only on what needs him: the NEEDS YOU / PERMISSION
   tag and the 2px rail on a board row, the primary button of a question (SEND, ANSWER, ALLOW, USE THESE), the bell
   when it has something. Everything else on the page is cyan, grey or white.
3. **The pinned machine.** The board scrolls inside its own card (rows fade at the fold) and THE MACHINE stays in
   sight at the foot of the desk as five ruled meters with numbers in a fixed column. In a window under 780px tall
   it folds to label and number pairs.

Smaller ones: the emblem is a still dial (bezel ticks, two arcs, a live centre) that only turns while he thinks; state
marks differ by shape as well as colour (disc = running, hollow square = done, hollow diamond = stalled or asleep,
filled plate = needs you); key names in the hint line are key caps.

## Tokens

| Role | Token | Value | Contrast on bg / s1 / s2 / s3 |
|---|---|---|---|
| Window, wells | `--bg` | `#06090d` | |
| Header, desk, drawer | `--s1` | `#0a0f15` | |
| Cards, controls at rest | `--s2` | `#0f151d` | |
| Hover, toast, raised | `--s3` | `#172029` | |
| Reading text, values | `--ink` | `#e9eff5` | 17.2 / 16.6 / 15.8 / 14.2 |
| Secondary text | `--silver` | `#b3c0cd` | 10.8 / 10.4 / 9.9 / 8.9 |
| Labels, control text | `--steel` | `#8fa0b2` | 7.5 / 7.2 / 6.8 / 6.2 |
| Times, hints (the floor) | `--mute` | `#7c8ea1` | 5.9 / 5.7 / 5.5 / 4.9 |
| Cyan: LUKE, on, working | `--glow` | `#5cd3f2` | 11.5 / 11.0 / 10.5 / 9.5 |
| Yellow: waiting for you | `--warn` | `#f5e04a` | 14.9 / 14.3 / 13.7 / 12.3 |
| Green: live, running, mic open | `--good` | `#58e0a6` | 12.0 / 11.6 / 11.0 / 9.9 |
| Red: failed, critical, stop | `--crit` | `#ff6b78` | 7.2 / 7.0 / 6.7 / 6.0 |
| Violet: words that left this PC | `--cloud` | `#b9a6ff` | 9.5 / 9.1 / 8.7 / 7.8 |
| Focus ring | `--focus` | `#c4f1ff` | 16.5 / 15.9 / 15.2 / 13.6 |
| Text on yellow / cyan / violet / red plate | `--on-*` | `#141200` `#03161c` `#0d0824` `#1a0306` | 14.0 / 10.6 / 9.3 / 7.2 |
| Wordmark plate | `--plate`, `--plate-ink` | `#0f2c57`, `#f2f8ff` | 12.9 |
| Divider (decorative) | `--line` | `#1b2530` | |
| Button outline | `--edge-c` | `#33475a` | 2.0 on s1 (the label names the button) |
| Input and switch outline | `--edge-in` | `#5d7286` | 3.9 on s1, 4.0 on bg |

All ratios are calculated by `contrast.py` (WCAG 2.x). `--glow`, `--warn` and `--crit` keep their old names because
the script paints the meter fills with them.

| Scale | Values |
|---|---|
| Spacing | 4 · 8 · 12 · 16 · 20 · 24 · 32 · 40 px (`--sp1`..`--sp8`) |
| Type sizes | 10 · 11 · 12 · 13 · 14 · 16 · 18 · 22 · 32 px (`--f10`..`--f32`); nothing under 10 |
| Faces | Oxanium (labels, buttons, titles; upper-case, tracked .16em, titles .24em) · Exo 2 (sentences) · IBM Plex Mono (numbers, times, paths, key names). All three already self-hosted; nothing downloaded. Newsreader is not used. |
| Chamfer | 5px (switch, small button) · 8px (controls) · 16px (overlay panels). No rounded corners except marks that are circles by meaning. |
| Borders | 1px everywhere; 2px only for the board row rail, the rule beside his words, and focus |
| Control heights | 32 (header), 36 (buttons, selects, fields), 28 (board buttons), 50 (composer) |
| Glow | none by default · `--glow-1` `0 0 6px` on a live mark (status dot, cursor, emblem centre) · the moving line (canvas) |
| Motion | 90ms press · 140ms hover and state · 240ms panels · `cubic-bezier(.2,.7,.2,1)` |

## Rules

**What each colour means**
- Cyan: LUKE himself and anything switched on or working on this PC (his name, the rule beside his latest words, the lit mode, VOICE on, switches, sliders, links, the line).
- Yellow: it wants you. Board rows that need an answer or a permission, the primary button of a pending question, the bell with alerts, the ELEVATED machine state. Never decoration, never a chart series.
- Green: something is live (mic open, session running, LIVE). Red: failed or critical, and STOP. Violet: only the CLAUDE mode plate and his voice line when the words came from Claude.
- White and greys carry everything else. Earlier conversation steps back by colour (silver, steel), never by opacity, so it stays above 4.5:1.

**When glow is allowed.** Only on a mark that is live this second: the status dot, the typing cursor, the emblem centre, the canvas line. No text shadow, no glowing borders, no background gradients beyond one 3.5% wash behind the conversation.

**How emphasis is ranked.** 1 yellow plate (one decision) · 2 solid cyan or violet plate (the lit mode) · 3 tinted fill with coloured text (a toggle that is on) · 4 outline button · 5 text link (underlines on hover). Text: white ink for what is being read now, silver for secondary, steel for labels, mute for times and hints.

**States.** Every control: rest, hover (edge and text lift, surface to s3), active (surface drops to bg, 90ms), focus-visible (2px ring; inner ring on chamfered controls because clip-path cuts an outline), spent or disabled (no fill, divider-coloured edge, mute text, struck through for spent question buttons).

**Nothing by colour alone.** State marks differ in shape; switches move and fill; the lit mode is a solid plate with bolder type; toasts and meters still rely on their words (`.reasons`, the toast text) beside the colour.

## Idle cost

With LUKE online and nothing happening the stylesheet runs **no animation at all**: the emblem is still, no blinking dots, no fixed full-window layers, no `backdrop-filter` (scrim and voice-check overlay are flat colour). Animations exist only while he thinks (arc spin, dot and cursor blink), speaks (centre pulse), a mode is loading, or for six blinks when the machine turns critical. Reduced motion removes all animation and transitions.

What still runs and CSS cannot stop: the page script repaints `canvas#viz` on every animation frame, with a canvas shadow blur, even for the flat idle line. That needs a script change (draw only when state or level changes, or a few frames a second when idle), and reduced motion does not stop it either.

## Changes outside the stylesheet (themed.html only, applied by `build.py`)

No markup changes. Three script colour swaps:
- `canvas#viz` line: critical `255,92,110` to `255,107,120`; listening `93,242,182` to `88,224,166`; speaking via Claude `183,161,255` to `185,166,255`; default `98,216,255` to `92,211,242`.
- `canvas#spark` grid: `rgba(110,200,255,.10)` to `rgba(143,160,178,.14)`.
- `canvas#spark` series: memory `rgba(163,184,204,.6)` to `rgba(124,142,161,.9)`; CPU `#ffb25a` width 1.3 to `#e9eff5` width 1.2; GPU `#62d8ff` to `#5cd3f2`. The legend swatches are inline styles and are overridden in CSS with `!important`.

Inline styles overridden with `!important`: `#carryOn` (padding, margin, font size, display) so it sits on the text column and the type scale.

Layout behaviour changed by CSS alone: the board scrolls inside its card and the machine card is pinned at the foot of the desk (above 980px wide); the toast drops from the strip over the conversation instead of sitting on the composer; `.mark .rest` hides below 1240px instead of 1180px so the header cannot overflow when STOP is showing.

## Honest self-critique

- **Weakest: idle at 1280x720.** With the machine pinned, the board shows two projects before the fold (three at 1500x900, five at 1920x1080). All six are reachable by scrolling and the ones that need him sort first, but the old whole-desk scroll showed more rows. If he prefers rows over a visible machine, delete the `@media (min-width:981px)` block in section 8.
- **900x700.** The base layout puts the desk under the conversation at 32vh; the theme is clean there but only one message and one and a half projects are visible. That is layout, not styling.
- **Yellow is busier than "sparingly" in the stand-in data**: three rows need him and two questions are open, so seven yellow elements are on screen at once. Each is correct by the rule, but with that much pending the signal loses some force. ELEVATED machine load also uses yellow, which stretches "waiting for you" to "wants your attention".
- **Toast** now covers the top 32px of the conversation for a few seconds (usually just padding, but it can touch the first visible line, see `critical_1500x900.png`). Better than covering the composer; not perfect.
- **Hint line** fits on one line from 1280px up; between 981 and about 1270px it wraps and can split a key from its word (`idle_1100x800.png`). Seven items in one sentence is wording the styling cannot rescue.
- **Hover, active and disabled states are written but only focus was screenshot-checked** (`focus-visible-send`, `focus-visible-board-row`); headless Edge cannot hover. Most controls are `div`s without `tabindex`, so the focus styles written for them will not show until the markup gives them focus.
- Spent question buttons are struck through; clear, but a little blunt. The emblem is the least original element. Violet for CLAUDE is the one colour that sits slightly outside the cyan and yellow pairing.
- Wording flagged, not changed: lower-case `details` / `less` / `copy` / `fix` / `dismiss all` among upper-case labels; FAST / DEEP / CLAUDE and MIC / VOICE explain themselves only by tooltip.
