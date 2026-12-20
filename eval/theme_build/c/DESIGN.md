# COLD LIGHT — LUKE theme, designer C (atmosphere first)

## Concept
LUKE is a lit instrument in a dark room: one cold key light from the upper left, dark-glass panels that catch it
along one edge, and a single signal line that is the only thing allowed to move. Colour temperature is the whole
status language (cold = calm, warm = wants you, hot = wrong), and every status also has a shape and a word, so it
reads without colour. Nothing animates unless LUKE is doing something, so the window can sit open all day.

## Signature details
1. **The cut edge carries its border.** Every chamfered control and panel uses one recipe (`--c`, `--edge`,
   `--fill`); two corner gradients draw the border along the diagonal cut, which the old sheet left open. States
   change only those three values, so every control hovers, presses and lights the same way.
2. **Shape + temperature status marks.** Disc = alive / in order (mint), diamond = wants you (amber), square =
   wrong (red), ring = inert / finished. Used identically on the board, the briefing, the machine pill, alerts,
   toasts, MIC (ring off / disc on) and STOP (square). Each project row also has a 2px temperature rail.
3. **The machine is docked.** THE MACHINE sticks to the foot of the desk and the board scrolls behind it, so the
   five readings are always in view (it was below the fold with six projects).

## Tokens
| Role | Token | Value | Contrast on s0 / s1 / s2 / s3 |
|---|---|---|---|
| Room, wells | `--s0` | #05080f | |
| Panel | `--s1` | #0a111d | |
| Control | `--s2` | #101a2b | |
| Control hover | `--s3` | #18263c | |
| Reading text | `--ink` | #eaf2f9 | 17.7 / 16.7 / 15.4 / 13.4 |
| Secondary text | `--ink-2` | #b4c4d6 | 11.3 / 10.6 / 9.8 / 8.6 |
| Small labels (floor for text) | `--ink-3` | #8a9db3 | 7.2 / 6.8 / 6.3 / 5.5 |
| Decoration only | `--ink-4` | #52647a | 3.3 / 3.1 / 2.9 / 2.5 (never text) |
| Cold: LUKE, calm, selection | `--signal` | #62d8ff | 12.2 / 11.5 / 10.6 / 9.3 |
| Cool: alive now | `--live` | #5df2b6 | 14.2 / 13.4 / 12.3 / 10.7 |
| Outside this PC (Claude) | `--cloud` | #b7a1ff | 9.1 / 8.6 / 7.9 / 6.9 |
| Warm: wants you | `--warm` | #ffb25a | 11.2 / 10.6 / 9.8 / 8.5 |
| Hot: wrong | `--hot` | #ff5c6e | 6.7 / 6.3 / 5.8 / 5.1 |
| Text on a filled colour | `--on-fill` | #03101a | 11.7 signal, 13.6 live, 8.7 cloud, 10.8 warm, 6.4 hot |
| Hairline | `--edge-1` | rgba(126,170,220,.14) | decorative |
| Panel edge | `--edge-2` | rgba(126,170,220,.26) | decorative |
| Control boundary | `--edge-ctl` | #566e8b | about 3.7 / 3.5 / 3.2 (non-text 3:1) |
| Focus ring | `--focus` | #c9f0ff | 2px, inset on chamfered controls |

- Spacing: 2 · 4 · 8 · 12 · 16 · 20 · 24 · 32 · 48 (`--sp-1..9`). A few optical 6/11/13px values remain in the board rows.
- Type: 10 · 11 · 12.5 · 14 · 16 · 18 · 22 · 32 (`--fs-1..8`); nothing under 10px. Oxanium = labels/controls (caps),
  Exo 2 = sentences, IBM Plex Mono = numbers, time, keys. All three are the fonts already self-hosted; none added.
- Chamfer: 5 / 8 / 14px (`--c-s/m/l`), 18px for the voice-check box. No radii except discs and the emblem.
- Borders: 1px; 2px only for state rails and focus.
- Glow: 6 / 12 / 24px blur (`--glow-1/2/3`).
- Motion: 120 / 200 / 360ms, `cubic-bezier(.2,.7,.2,1)`.
- Contrast figures come from `contrast.py` in this folder. The script-facing names `--glow`, `--warn`, `--crit` are kept as aliases.

## Rules
- **Colour meaning.** Cyan = LUKE and this machine, selection, primary action. Mint = something is alive right now
  (mic open, project running). Amber = wants you (questions, permission, elevated load, the board's ANSWER).
  Red = wrong or stopped. Violet = words that left this PC, and nothing else. Grey = inert.
- **Glow** marks live things only: the signal line, the emblem's centre, the status disc, the cursor, a running
  disc, the voice-check progress head. Buttons, titles and panels never glow. The latest reply gets a light wash
  from its rule instead of a shadow.
- **Emphasis ranking.** 1 filled colour (one primary per group: SEND/ANSWER, the lit mode). 2 coloured edge + tinted
  fill (a toggle that is on). 3 neutral control (edge-ctl on s2). 4 underlined mono text link (details, copy, fix).
  Spent buttons go flat and grey but stay readable (6.8:1) rather than fading to 30%.
- **Motion.** Idle CSS animation: none. Loops exist only inside a state: thinking (emblem arcs, cursor, status
  disc), speaking (emblem centre), listening (MIC disc), model loading (lit segment), a project needing him (its
  diamond, a stepped opacity change on a 7px mark), critical load (its square). No backdrop blur anywhere; one
  static fixed background layer pair. `prefers-reduced-motion` removes every animation and shortens transitions.

## What is not CSS's to fix (flagged)
- The script repaints `canvas#viz` every frame with `shadowBlur`, idle included, and ignores reduced motion. This is
  now the only idle cost on the page. Recommended script change: skip frames when idle (about 10 fps is enough for
  the near-flat line) and stop under reduced motion.
- Most controls are `div`/`span` and cannot take keyboard focus; focus-visible and disabled styles are written and
  will appear once the markup gets `tabindex`/`role`/`aria-disabled`.
- Wording: the hint line is seven items; I force the break before "Hold Right Ctrl" so line one is keyboard and
  line two is voice and mouse. It still ends line one with a stray " · ".

## Self-critique (weakest first)
- **Toast** (`toast`, `critical`): moved under the rail so it no longer covers the composer, but it now sits on top
  of the oldest visible conversation lines with no shadow (clip-path clips it), so text runs into its edges.
- **Asleep / standby**: clean but plain; the page behind is still faintly legible around the centre.
- **900px wide**: the desk is a 32vh strip, so only one and a half projects show and the machine is back in the flow.
- **1280x720**: the four-question row fits exactly above the docked machine with no spare room; a fifth question or
  an open machine card will push it under the dock (the board scrolls).
- **Critical**: with the machine card open the dock takes about 350px and squeezes the board.
- Hover, pressed and focus states are written but could not be screenshotted headlessly; they are unverified by eye.
- The range slider's lit run relies on a Chromium-only `border-image` technique (fine for Edge, untested elsewhere).
- Body type stays Exo 2; it is the least "enterprise" element and I did not replace it.
