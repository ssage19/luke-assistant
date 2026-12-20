# LUKE theme B — "CUT / RULE" (geometry first)

## Concept

Everything on the page is built from one primitive, the plate: a flat surface with a 1 px outline and its
bottom-right corner cut at 45 degrees, the cut edge drawn. Two signal colours carry one meaning each: cold cyan
is Luke and his machine, hot amber is you (your open mic, your turn, your decision). The same 45 degrees is
used a third time as hatching, which always means "not in play".

## Signature details

1. **The cut.** One corner, one angle, on every control, field, card, toast and overlay, in three sizes
   (6 / 10 / 16 px). The diagonal carries its own line, so a plate reads as a machined part, not a clipped box.
2. **Cold is Luke, hot is you.** A solid amber button is the one thing he is waiting for you to decide. When the
   mic is open the emblem, the status mark, the MIC button and the moving line all turn amber: a hot mic.
3. **Hatched means spent.** Answered buttons, empty panel headers, the header filler, an unavailable switch and
   a sleeping window are all hatched out with the same diagonal.

Also: panel headers are a notched tab (dark tab with a cold bar, the rest of the band hatched), and every
status has its own shape as well as its colour (diamond = needs you, triangle = running / elevated, cross =
failed, hollow square = done, dash = idle).

## Tokens

| Role | Token | Value | Contrast on bg-0 / bg-1 / bg-2 / bg-3 |
|---|---|---|---|
| Page | `--bg-0` | `#05080c` | |
| Header, desk, panels, drawer | `--bg-1` | `#0a1017` | |
| Controls, header tabs, opened rows | `--bg-2` | `#101923` | |
| Hover / pressed | `--bg-3` | `#172433` | |
| Reading text, values | `--ink` | `#e8f1f5` | 17.5 / 16.7 / 15.5 / 13.7 |
| Secondary text, your lines | `--ink-2` | `#b6c5cf` | 11.4 / 10.8 / 10.0 / 8.9 |
| Labels, micro-type (smallest text allowed) | `--ink-3` | `#8a9dac` | 7.2 / 6.8 / 6.3 / 5.6 |
| Never text: ticks, empty cells | `--ink-4` | `#4d6072` | 3.1 / 2.9 / 2.7 / 2.4 |
| COLD: Luke, machine, selected, focus | `--glow` | `#45e0f5` | 12.7 / 12.0 / 11.2 / 9.9 |
| HOT: you, your move, elevated load | `--warn` | `#ffa630` | 10.3 / 9.8 / 9.1 / 8.0 |
| Failure, critical, STOP only | `--crit` | `#ff5c6c` | 6.7 / 6.4 / 5.9 / 5.2 |
| Text on cold / hot / red fills | `--on-cold` `--on-hot` `--on-crit` | `#05080c` `#1a0e00` `#12040a` | 12.7 / 9.7 / 6.7 on their fill |
| Wordmark plate | `--plate` | `#0d2f63` | white on it 13.1 |
| Row hairline (decoration) | `--line` | `#1b2a38` | 1.4 |
| Panel outline | `--line-2` | `#2e4558` | 2.0 |
| Outline of anything clickable | `--line-3` | `#4a6a84` | 3.5 on bg-0, 3.1 on bg-2 |

Ratios were calculated with `contrast.py` (WCAG 2.x relative luminance). Every piece of text is 5.2:1 or better.

| Scale | Values |
|---|---|
| Spacing (4 px base) | 4 · 8 · 12 · 16 · 24 · 32 · 48 (`--s1` … `--s7`) |
| Type (px) | 10 micro · 11 label · 12 meta · 13 small · 14 UI · 16 body · 18 reading · 20 title · 32 hero |
| Families | Oxanium (labels, buttons, wordmark; caps, tracked .14em) · IBM Plex Sans (reading) · IBM Plex Mono (numbers, keys, code) |
| Control heights | 28 · 36 · 48 |
| Cut | 6 · 10 · 16 px, always 45 degrees, always bottom-right; radius 0 everywhere |
| Border weights | 1 hairline · 2 rule (state rules, header caps) · 3 bar (tab bars) |
| Glow | none · `0 0 6px` (a lit mark) · `0 0 14px` (the emblem core only) |
| Motion | 90 ms colour · 180 ms entering · 280 ms drawer; `cubic-bezier(.2,.8,.2,1)` |

Fonts: Oxanium and IBM Plex Mono were already self-hosted. IBM Plex Sans (400, 500, 600, 400 italic) was
downloaded from the official IBM/plex repository into `b\fonts\` with its licence (SIL OFL 1.1, self-hosting
allowed). Exo 2 and Newsreader are no longer used. No network fonts.

## Rules

**Colour**
- Cold cyan: Luke's name and latest words, the machine at normal load, a running project, the lit mode, VOICE on, focus rings, links.
- Hot amber: the open mic and what he heard you say, NEEDS YOU / PERMISSION rows and their questions, the bell when alerts wait, the solid primary button (SEND, ANSWER, USE THESE), an elevated meter.
- Red: critical load, a stalled project, offline, STOP. Never decoration.
- CLAUDE lit is an ice-white plate with an amber foot, not cyan: those words are made away from this PC. His voice line is ice-white in that mode for the same reason.
- Nothing is said by colour alone: each state also has a word and a shape; an elevated meter is striped, a critical one puts a cross on its label and reddens its value.

**Glow** is allowed on three things only: the emblem core, the status mark, and the moving line (drawn by the script). Never on surfaces, borders or body text.

**Emphasis, strongest first**
1. Solid amber plate: decide this now.
2. Solid cyan / ice plate: what is selected.
3. A 2 px coloured rule on the left edge: this block is live (Luke's latest reply, a row that needs you).
4. Outlined plate: something you can press.
5. Plain text in ink, then ink-2, then ink-3.
6. Hatched: spent or unavailable.

**States for every control:** rest (outline `--line-3`), hover (cyan outline, lighter fill, ink text), active (cyan-tinted fill, 1 px down), focus-visible (2 px cyan ring drawn inside the plate, because a clip cuts off outlines), disabled (hatched, `--ink-3`, no pointer).

## Layout changes made in CSS (no markup)

- The board scrolls inside its own panel, so its header and THE MACHINE are always in sight (before, the machine was below the fold with six projects).
- Under 980 px the board and the machine sit side by side under the conversation.
- The toast moved from over the composer into the instrument strip, straight after the status plate.
- `#carryOn` is pulled back onto the text column and the type scale (the script sets it inline).
- The full wordmark now shows down to 1240 px (was 1180), LUKE alone below that.

## Changes outside the stylesheet (themed.html only, applied by `build.py`)

No markup was changed. Five string replacements in the script:

1. `canvas#viz` colours: critical `255,92,110` → `255,92,108`; listening `93,242,182` → `255,166,48`; speaking in Claude mode `183,161,255` → `226,242,248`; default `98,216,255` → `69,224,245`.
2. Idle cost: `draw()` now returns before clearing when nothing has changed (not speaking, listening or thinking, same colour and size); `sizeCanvas()` resets that check. The idle line therefore sits still instead of breathing by about one pixel.
3. `canvas#spark`: grid `rgba(110,200,255,.10)` → `rgba(74,106,132,.35)`; memory `rgba(163,184,204,.6)` → `rgba(138,157,172,.8)`; CPU `#ffb25a` → `#ffa630`; GPU `#62d8ff` → `#45e0f5`. The three legend swatches are overridden in CSS.

## Idle cost

- No CSS animation runs when Luke is idle, asleep, or listening with the mic open. Loops exist only while he is thinking (emblem brackets, status mark, cursor), speaking (emblem core) or loading a mode (lit segment).
- No `backdrop-filter`, no fixed full-window gradient layers, no masks on large areas.
- With change 2 above the canvas is not repainted at idle; the `requestAnimationFrame` callback still fires and exits after a class check. Without that change the script repaints a blurred line 60 times a second forever, and no stylesheet can stop it.
- `prefers-reduced-motion` removes every animation and transition. The canvas line still moves with speech; that needs a script change.

## Self-critique

- **Weakest: 900 x 700.** The conversation is left about 190 px tall above the composer, and the board shows one and a half projects. It is tidy but cramped; the stacked layout wants a collapsible desk, which is markup.
- **Empty (first run).** One greeting, a large void, then the chips. The styling does nothing to make the first screen feel intended.
- **Asleep / standby.** A full-window hatch with a small panel is on-concept but plain, and WAKE HIM is an outlined button while USE HIM HERE is solid amber; that follows the markup (`.askbtn` vs `.askbtn.yes`), not a design choice.
- **Amber does three jobs** (your move, your mic, elevated load). They share "look here", but a hot-mic header next to a NEEDS YOU board is a lot of amber at once.
- **Claude mode is quieter than before.** Ice-white instead of violet keeps the scheme to two colours, but the "this leaves the PC" cue is weaker; VIA CLAUDE in the telemetry carries it in words.
- **The toast covers the date and time** for its few seconds between roughly 980 and 1300 px wide, and covers the first lines of the log under 980 px.
- **Not verified in a screenshot:** hover, active and focus-visible states, the correction field, `pre` blocks, lists, `.msg.sys`, the start-session path box, and `.snote`. They are written to the same rules but I only saw the states the stub can force.
- **Focus rings will not appear on most controls** until the markup gives the `div` buttons a `tabindex`; the CSS is ready for it.
- The hint line still wraps to two lines below about 1400 px; it is balanced and the keys are keycaps, but it is seven items long.
- Lower-case words in the script ("details", "copy", "fix", "dismiss all", "ago") are forced to upper case by the theme, except "ago" and the hint line.
