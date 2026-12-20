DESIGN JUDGEMENT: LUKE theme, three directions

Winner: B, "CUT / RULE" (49/60). A "INSTRUMENT" 44, C "COLD LIGHT" 40.

Basis: I viewed idle, speaking, row-open, settings, asleep, 900x700 and 1920x1080 for all three plus the current look. For B I also viewed listening, critical, 1280x720, empty, thinking at 900, tune-result and toast-warn; for A and C also critical. I recalculated contrast from the token values and counted animations in each stylesheet. I did not re-shoot anything, and hover, active and focus states are unseen in all three (headless).

## Scores (1-10)

| Criterion | A | B | C |
|---|---|---|---|
| 1 Polish / enterprise | 8 | 9 | 6 |
| 2 Cyberpunk feel, no imitation | 7 | 8 | 7 |
| 3 Legibility / glanceability | 8 | 8 | 7 |
| 4 Fit with his stated likes | 6 | 7 | 9 |
| 5 Robustness across widths and states | 7 | 8 | 5 |
| 6 Idle cost | 8 | 9 | 6 |
| Total | 44 | 49 | 40 |

**A**
1. Polish 8: very consistent, with an unbroken drawn chamfer and a clean scale. The board card is a bare bracketed box with no header band, and "details" stays lower-case among caps.
2. Cyberpunk 7: yellow plates on cold black read instantly, but yellow with cyan is the closest of the three to the game's own signature palette, and with no glow it is the flattest.
3. Legibility 8: the solid yellow NEEDS YOU tags are the most glanceable board state of the three. Struck-through spent buttons (speaking shot) look like an error.
4. Fit 6: it removes the cyan glow he said he likes, and it is the quietest direction when he has already rejected "quiet".
5. Robustness 7: 900x700 is good and the board fades at the fold. The hint line splits a key from its word at 1100, the toast touches the first line (critical), and only two rows show at 1280x720.
6. Idle 8: no CSS loops at idle, but the canvas still repaints every frame.

**B**
1. Polish 9: one primitive used everywhere. Notched, hatched panel headers give the board and THE MACHINE real title bars, and settings is the best of the three (solid slider tracks, boxed close button).
2. Cyberpunk 8: the hardest-edged and most original. The bracketed diamond emblem, 45-degree hatch and amber on cyan owe nothing to the game.
3. Legibility 8: every status has a shape, and the critical machine is the clearest (crosses on labels, striped elevated bar). The amber NEEDS YOU text tags are weaker than A's solid plates.
4. Fit 7: HUD, chamfers and the plate wordmark (now with a cyan cap line) are kept, and glow stays on the emblem core, status mark and signal line. It drops violet for Claude and swaps Exo 2 for IBM Plex Sans.
5. Robustness 8: the only one that re-lays the desk at 900 (board and machine side by side), and 1920 is clean. It fails on the toast, the hint wrap at 1280 and rows sliced at the fold.
6. Idle 9: the only one that actually stops the idle canvas repaint (script patch); no CSS loops at idle, asleep or listening.

**C**
1. Polish 6: closest to the current look. ANSWER is cyan in the conversation but amber on the board in the same shot (opened), and the docked machine has no card edge, so rows run into it.
2. Cyberpunk 7: atmospheric, but soft gradients read as "nice dark theme" more than hard-edged.
3. Legibility 7: fine, but the primary action is the same cyan as everything else, so "your move" does not stand out in the conversation.
4. Fit 9: keeps the most glow and the existing palette.
5. Robustness 5: at 900x700 the header controls are stranded mid-row with a gap on the right. Text is half-cut under the strip at the top of the log (idle and speaking at 1500). The hint is always two lines with a stray dot. The critical toast sits on top of message text.
6. Idle 6: nine infinite animations, including a blinking diamond that runs whenever any project needs him (most of the day), two fixed background layers, and the canvas repaint untouched.

## Contrast check (my own calculation, WCAG 2.x)

All three pass 4.5:1 for every text colour on every surface.

| Theme | Lowest text colour on its surfaces | Other values |
|---|---|---|
| A | `--mute` 5.9 / 5.7 / 5.4 / 4.9 | text on yellow 14.9 |
| B | `--ink-3` 7.2 / 6.8 / 6.3 / 5.6 | `--crit` 6.7 to 5.2; text on amber 9.7, on cyan 12.6, on red 6.7; wordmark 13.1 |
| C | `--ink-3` 7.2 / 6.8 / 6.3 / 5.5 | `--hot` 6.7 to 5.1 |

- B's clickable outline `--line-3` is 3.5 / 3.4 / 3.1 / 2.8, so it drops under 3:1 on the hover surface.
- A's button outline is only 2.0:1, which A admitted.
- Not covered by tokens: B's spent buttons put `--ink-3` text over hatching, and the hatch lines cross the glyphs (speaking shot). That is a legibility defect.

## Graft into B

From A (`D:\LUKE\eval\theme_build\a\theme.css`):
1. **Board fold fade**: the mask on `.card.work .sess` inside `@media (min-width:981px)` (about line 376). B slices rows mid-glyph at the fold (critical 1500, idle 900, 1280x720).
2. **Solid NEEDS YOU / PERMISSION tag and 2px row rail**: `.ptag` and its needs-you variants (about line 304 on), recoloured to B's amber `#ffa630` with `--on-hot` text. This is the most glanceable board cue of the three; keep B's diamond inside it.
3. **Violet for Claude only**: `.seg div.cloud.on` (line 189) with `--cloud #b9a6ff` and its on-cloud text, plus A's viz colour `185,166,255`. B's ice-white plate with an amber foot weakens the "these words left this PC" cue and misuses amber, which should mean him.
4. **Asleep / standby treatment**: A's dimmed page behind a chamfered panel (asleep shot). B's full-window hatch is harsh and hides the board.
5. **Short-window machine**: A's compact label-and-number machine under 780px tall (the block after line 378), so the board keeps more than three rows at 1280x720.
6. **Key caps**: `white-space:nowrap` from `.hint b` (line 276).

From C (`D:\LUKE\eval\theme_build\c\theme.css`):
7. **Latest-reply wash**: the soft gradient from the rule on LUKE's newest message (`.msg.luke` latest-reply rule; visible in C's speaking shot). It restores some of the cyan glow he likes without a text shadow.
8. **Hint line break**: the forced break before "Hold Right Ctrl" (C's `.hint` rules), applied only below about 1400px and without the trailing dot.
9. **Slider thumb glow**: optional. One small step of glow (`--glow-1`, 6px) on the slider thumb and the lit segment of the active toggle would lift B's glow slightly.

## Defects in B to fix before it ships

1. **Toast** (critical_1500x900, toast-warn): the critical toast is two lines tall, covers the signal line and overlaps the first conversation line. Between about 980 and 1300px it covers the date and time. Cap it to one line with ellipsis inside the strip height, or drop it below the strip with a solid fill and a gap. Fix in `.toast` (line 472) and its narrow-width override (line 575).
2. **Log top edge**: text and the LUKE label are sliced under the strip with no fade (idle 1500, 1280x720, 1920 briefing row). Add a 24px fade as a non-scrolling gradient overlay at the top of the conversation column, not a mask on the scroller.
3. **Board fold**: rows are cut mid-text with no fade (graft 1).
4. **Spent buttons**: hatch runs through the label (`.askrow.done .askbtn`, line 257). Confine the hatch to a corner band or drop it to a flat fill with `--ink-3` text; do not strike through.
5. **Hint line** at 1280 breaks between "Hold Right Ctrl" and "talk" (grafts 6 and 8).
6. **Inline code** breaks across lines as two boxes at 1280 ("npm run build -- --" / "release"). Set `white-space:nowrap` on `.msg .body code` (line 240) for short commands, with `overflow-wrap:anywhere` as the fallback.
7. **Asleep / standby**: a 14px full-window hatch (`.standby`, line 421, and the sleep overlay); see graft 4. WAKE HIM is a weak outline button and should be the solid primary there.
8. **Amber overload**: your move, hot mic, the heard-you line and the elevated meter are all amber. In the listening shot the emblem, status, MIC, line, heard text and three board rows are amber at once. Keep amber for "your move" and the open mic, and make the "heard" line `--ink-2` with an amber marker only.
9. **Empty state** (empty_1500x900): a large void between the greeting and the chips. Anchor the chips directly under the greeting.
10. **Clickable outline** `--line-3` is 2.8:1 on `--bg-3` (hover). Raise it to about `#587a96`, or switch to the cyan outline on hover as designed and verify.
11. **Unverified states**: hover, active, focus-visible, `pre`, lists, `.msg.sys`, the correction field and the start-session path box have never been seen. They need a forced-state pass before going live.
12. **900x700**: the conversation is only about 190px tall. That is layout and acceptable, but a collapsible desk is the real fix (markup).

## Markup and script changes B needs

No markup changes. `D:\LUKE\eval\theme_build\b\build.py` applies these to the script:
1. **`canvas#viz` colours**: critical `255,92,110` to `255,92,108`; listening `93,242,182` to `255,166,48`; Claude speaking `183,161,255` to `226,242,248`; default `98,216,255` to `69,224,245`. If graft 3 is taken, use `185,166,255` for Claude speaking instead.
2. **Idle repaint**: `draw()` returns early when nothing has changed, and `sizeCanvas()` resets the check. This is a behaviour change in the live script, so the team that owns `D:\LUKE\interface` must apply and test it. Without it the idle-cost score falls to A's level.
3. **`canvas#spark`**: grid `rgba(110,200,255,.10)` to `rgba(74,106,132,.35)`; memory `rgba(163,184,204,.6)` to `rgba(138,157,172,.8)`; CPU `#ffb25a` to `#ffa630`; GPU `#62d8ff` to `#45e0f5`. Legend swatches are overridden in CSS with `!important`.
4. **Fonts**: copy the four IBM Plex Sans woff2 files and `LICENSE.txt` (SIL OFL 1.1) from `D:\LUKE\eval\theme_build\b\fonts\` into the live fonts folder and add their `@font-face` rules. The live folder currently holds Exo 2 (normal, italic), IBM Plex Mono 400 and 500, Newsreader (normal, italic), Oxanium and `fonts.css`.
5. **CSS-only behaviour changes to be aware of**: the board scrolls inside its panel with the machine pinned; under 980px the board and machine sit side by side; the toast moves into the strip; `#carryOn` inline styles are overridden with `!important`; the full wordmark shows down to 1240px.
6. **Recommended, not required**: `tabindex`, `role` and `aria-pressed` on the div and span controls so focus rings can appear, and honouring `prefers-reduced-motion` in the canvas.

Wording the styling cannot rescue: the seven-item hint line; FAST / DEEP / CLAUDE and MIC / VOICE explained only by tooltip. B already upper-cases "details", "copy", "fix" and "dismiss all".

Out of scope for this step: letting Enter start the session is a behaviour change in the live page; nothing here addresses it.

## The winning look, to read to the user

"LUKE now looks like a machined control panel. Everything, from buttons to cards to the settings drawer, is the same flat dark plate with one corner cut at 45 degrees and a fine drawn edge. Your wordmark is unchanged in spirit: each initial on its dark blue plate with the rest in small white caps, now with a thin cyan cap line. Cyan means Luke and the machine; a single hot amber means you. A solid amber button is the one thing waiting on your decision, and the header turns amber when your mic is open. Red is only for failure and STOP. The project board and THE MACHINE each get a proper notched title bar, the machine stays pinned in view, and every status has its own shape as well as its colour. Diagonal hatching always means 'not in play'. Glow is kept to the emblem, the status light and the moving signal line, and nothing animates while Luke is idle, so it can sit open all day."

## Winner's four screenshots (copied)

- D:\LUKE\eval\theme_build\winner\1_idle_1500x900.png
- D:\LUKE\eval\theme_build\winner\2_board-row-open_1500x900.png
- D:\LUKE\eval\theme_build\winner\3_settings_1500x900.png
- D:\LUKE\eval\theme_build\winner\4_machine-critical_1500x900.png (best machine card; it also shows the toast defect in item 1)

Winner source: D:\LUKE\eval\theme_build\b\theme.css, D:\LUKE\eval\theme_build\b\themed.html, D:\LUKE\eval\theme_build\b\build.py, D:\LUKE\eval\theme_build\b\DESIGN.md