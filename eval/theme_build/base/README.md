# LUKE theme base: the offline page designers style

`base.html` is Luke's live page (`D:\LUKE\interface\ui\index.html`, read-only for us) as it was when
`make_base.py` last ran: same markup, same script, same stylesheet. One script (`stub.js`) is placed first in
`<head>`. It answers every request the page makes with stand-in data, hands the page a silent microphone, speaks
nothing, and forces a named state from the URL. It opens from disk (`file://`) with no server and no network.

Nothing here touches `D:\LUKE\interface`.

## Files

| File | What it is |
|---|---|
| `base.html` | The offline page with the current look. Generated: do not hand-edit. |
| `current.css` | The live stylesheet exactly as it is now. Copy it to start a theme. |
| `stub.js` | The stand-in data, the state switches. Inlined into `base.html` by `make_base.py`. |
| `make_base.py` | Rebuilds `base.html` + `current.css` from the live page (run again if the live page changes). |
| `build_theme.py` | `theme.css` in, `themed.html` out. |
| `shoot.py` | Headless Edge screenshots of every state. |
| `fonts\` | The self-hosted fonts, with `fonts.css` rewritten to relative URLs. |
| `shots\` | Reference screenshots of the CURRENT look. |

## Build a theme

```
copy D:\LUKE\eval\theme_build\base\current.css D:\LUKE\eval\theme_build\mytheme\theme.css
python D:\LUKE\eval\theme_build\base\build_theme.py D:\LUKE\eval\theme_build\mytheme\theme.css
   -> D:\LUKE\eval\theme_build\mytheme\themed.html      (-o other.html to name it)
```

`build_theme.py` replaces exactly what lies between `<!-- THEME START -->` and `<!-- THEME END -->` with
`<style>` + your CSS + `</style>`, and re-points the one `fonts/fonts.css` link so it still reaches
`base\fonts`. `theme.css` is plain CSS, no `<style>` tags. URLs you write inside it (your own `@font-face`
files) are relative to the output html. `fonts.css` is a separate `<link>` and stays loaded, so the five
existing families are always available without redeclaring them.

## Screenshot

```
python shoot.py                                   # base.html -> base\shots\  (the reference set)
python shoot.py ..\mytheme\themed.html            # the same set -> ..\mytheme\shots\
python shoot.py ..\mytheme\themed.html --only idle,opened --sizes 1500x900,900x700
python shoot.py ..\mytheme\themed.html --one "state=opened&row=2" --name opened-row2
```

By hand (what `shoot.py` runs; it adds `&still=1` and a throw-away `--user-data-dir`):

```
"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --headless=new --disable-gpu --hide-scrollbars
  --user-data-dir=%TEMP%\luke_shot --window-size=1500,900 --virtual-time-budget=4000
  --screenshot=out.png "file:///D:/LUKE/eval/theme_build/base/base.html?state=idle&still=1"
```

The stub sets `data-stub-ready="1"` on `<html>` when the state is in place (`"error"` if something in the
stub failed; `window.__stub.error` and `window.__stub.unknown` say what). Storage is wiped and re-seeded on
every load, so every load starts the same.

## States (`?state=`)

The ten asked for:

| State | What you get |
|---|---|
| `idle` | Online, CLAUDE mode, mic off, full stand-in conversation, six-project board. The default. |
| `listening` | Hands-free on and armed: green emblem ring, green dot, green moving line, MIC lit, "● Listening — go ahead". |
| `thinking` | A question asked, an empty reply with the block cursor, THINKING on the plate, travelling pulse, STOP shown, earlier button rows spent. |
| `speaking` | A reply being spoken: SPEAKING, STOP, the line moving with his voice (violet in CLAUDE mode, cyan otherwise). |
| `asleep` | The "LUKE IS ASLEEP" overlay, plate ASLEEP with the red dot. |
| `settings` | The settings drawer open (scrim behind). |
| `tune` | "Tune to my voice", intro step. |
| `opened` | A board row opened to its panel with its action buttons. `&row=1..6` picks the row (default 1). |
| `critical` | Machine load critical: red line, red bars, CRITICAL pill, the reasons line, bell badge, a crit toast. The machine card is opened and the desk scrolled to it. |
| `claudeoff` | Claude mode off: FAST is the lit segment (cyan), "ON THIS PC" in the telemetry, meta line "FAST · 1.3s". |

Extra states, because those components exist and need styling too:

| State | What you get |
|---|---|
| `empty` | First run: no history, one greeting, the four quick-prompt chips. |
| `holding` | Hold-to-talk held: "HOLD · LISTENING", MIC in its held look. |
| `standby` | "LUKE IS OPEN IN ANOTHER WINDOW" overlay. |
| `settings-adv` | Settings with ADVANCED open and scrolled to it (config table, system message, notes, folders, names, corrections, integrations). |
| `tune-line` | Voice check mid-way: step counter, progress bar, a large line to read, the level meter with its bar mark. |
| `tune-result` | Voice check findings list with USE THESE / KEEP AS IS. `&nums=1` shows the small evidence lines. |
| `toast` | A toast with an action (UNDO). `&toast=good|info|warn|crit` picks the kind. |
| `alerts` | The bell's "NEEDS ATTENTION" drop-down with a crit and a warn row (×2 count). |

Modifiers, combinable with any state:

| Modifier | Effect |
|---|---|
| `&mode=fast|deep|claude` | Which mode is lit (default claude; `claudeoff` = fast). |
| `&machine=open` | THE MACHINE card expanded (chart, legend, small readings). `&machine=elevated` gives the amber ELEVATED load. |
| `&desk=bottom` | Scroll the right-hand column to its end. |
| `&board=empty` / `&board=N` | No projects ("None of your projects has moved in the last day.") / only the first N. |
| `&idle=1` | Adds a linked session with nothing said in it yet (a seventh row, tag IDLE). |
| `&note=1` | Shows the `.snote` line under the board ("No live reports yet…"). |
| `&toast=good|info|warn|crit` | A toast on top of any state. |
| `&log=top` / `&log=N` | Scroll the conversation to the top / to N px. |
| `&drawer=N` | Scroll the settings drawer to N px. |
| `&still=1` | Entrance animations and transitions jump to their end (for screenshots). Endless ones keep running. |

The page is live, not a picture: hover, focus, click MIC/VOICE/the mode switch (a mode change shows LOADING
for 2.5 s, then the divider and toast), type and press Enter (a canned reply streams in with the cursor and
the meta line), open rows, use ANSWER, add notes/folders/names in Advanced. Nothing leaves the page.

## Reference screenshots (`shots\`, current look)

Every state at 1500x900: `idle listening thinking speaking asleep settings tune opened critical claudeoff
empty holding standby settings-adv tune-line tune-result toast alerts` (`<state>_1500x900.png`).
Idle at `1920x1080`, `1280x720`, `900x700`. Also `conversation-tall_1500x2600.png` (the whole stand-in
conversation and the whole desk in one image), `opened-row2`, `opened-row3-permission`, `machine-open`,
`idle-mode-deep`.

## The stand-in conversation (top to bottom)

1. YOU, typed. 2. LUKE, three sentences with **bold** and `inline code`. 3. YOU, by voice (has the `fix`
control on hover). 4. LUKE, permission question with ALLOW READING / NOT NOW in the spent (`.askrow.done`)
look. 5. Divider "earlier conversation". 6. LUKE, one sentence (greeting). 7. YOU "Brief me." 8. The
briefing card. 9. LUKE, two sentences. 10. YOU by voice. 11. LUKE confirmation with SEND / CANCEL (live).
12. YOU typed. 13. LUKE three sentences with code and the meta line under it. 14. LUKE needs-you
announcement with ANSWER / LATER (live). Under the log: the heard line with the mended word
("▸ … (heard "your panel")") and the "▸ carry on" control. The toast is its own state because it covers the hint line.

Not shown anywhere: the start-session confirmation (`.sendtext` path box + START / CANCEL, same `.askrow`),
the "which one?" pick row (plain `.askbtn`s), the correction field (`textarea.fixin`, `#heardFix`; click
`fix` or the heard line to see it), `pre` code blocks and lists in a reply, `.msg.sys`.

## Components: class names and ids

Layout: `.app#app` is a 2-column grid (`minmax(0,1fr) 362px`), rows `auto / 1fr`. State classes on `.app`:
`thinking`, `speaking`, `listening`, `holding`. Under 980 px it becomes one column and `.desk` goes below, max 32vh.

**Header** `header.top` > `.toprow` + `.strip`
- Core emblem: `.brand > .core` with four empty `<i>` (1 dashed outer ring, 2 arc ring, 3 disc, 4 bright centre). Reacts to `.app.thinking/.speaking/.listening`.
- Wordmark plates: `h1.mark#subtitle > span.w > b` (the initial, on its plate) `+ span.rest` (rest of the word). `.rest` is hidden under 1180 px, leaving L U K E.
- `.rule`: the hatched filler between mark and controls (hidden under 980 px).
- Mode switch: `.seg#modeSeg` (`.show`, `.loading`) > `div[data-mode=fast|deep|claude]`; lit one has `.on`; the Claude one also has `.cloud`.
- Toggles: `.toggles` > `.tbtn` : `#stopBtn.stop` (`.show` only while busy/speaking), `#micBtn.mic` (`.on`, `.hold`; dot is `::before`), `#voiceBtn` (`.active`; text "◉ VOICE" / "○ VOICE"), `#clearBtn` (hidden under 980 px).
- Icon buttons: `.iconbtn#bellBtn` (`.has` when alerts exist) with `.badge#bellBadge` (`.show`); `.iconbtn#gearBtn`. Inline SVG, `stroke=currentColor`.
- Strip: `.strip` > `canvas#viz` (the moving line, absolutely filling the strip), `.status` (status plate) > `.dot#dot` (`.on`, `.off`) + `#statetext`, and `.tele#tele` (date · time · VIA CLAUDE / ON THIS PC · TOK/S). `.strip::before/::after` are the two bright end-caps.

**Conversation** `section.conv`
- `.log#log` (scrolls) holds `.msg.user` / `.msg.assistant` (/ `.msg.sys`), `.divider`, `.brief`.
- Row: `.msg` grid > `.who` (`span` name, `.tm` time, `.copy` on assistant rows, `.fix` on voice rows; both show on hover only) + `.body` (+ `.meta`). `.body.cursor` adds the block cursor. Inside `.body`: `b`, `code`, `pre`, `ul/li`, `.sendtext`, `.askrow`.
- All but the last two rows are dimmed: `.log > .msg:not(:nth-last-child(-n+2)) .body`.
- Buttons in a reply: `.askrow` (`.done` = spent) > `.askbtn` (secondary) / `.askbtn.yes` (primary).
- Briefing card: `.brief` > `.bh` (two spans) + `.brow` rows > `.bpill.waiting|running|finished|stopped`, `.bn`, `.bg`. Shares the corner-bracket rule with `.card`.
- `.scrollbtn#scrollBtn` (`.show`): "↓ latest".
- Composer: `.composer` > `.chips#chips` > `.chip`; `.heard#heard` (`.fixable`; `span.was`); `#carryOn.askbtn` (inserted after `.heard`); `.inputrow` > `textarea#in` + `button.send#send`; `.hint` (`b` = key names, `#holdHint`).

**Desk** `aside.desk`
- Board card: `.card.work` > `.mhead` (`.ttl` + `.pill#sessCount`, `.pill.needs` when something needs you) + `.sess#sessList`; optional `.snote#sessNote`; empty text `.sempty`.
- Row: `.prow` + state class `needs_you | running | done | stalled | idle`, plus `perm`, `hasq`, `open`. Inside: `.pmeta` > `.ptag` (state label, dot is `::before`) + `.pright` > `.plive` (LIVE), `.plink` (LINKED; `.off` = NOT LINKED), `.pago`; then `.pname`, `.ppurp`, `.pstand`, `.pq` (`.multi` > `.pqi` > `.pqn` + `.pqt`), `.pwant` (what a permission prompt wants), `.pacts` > `.pbtn` (`.pbtn.go` = ANSWER). Closed rows clamp lines; `.hasq:not(.open)` hides `.pstand`. Rows are focusable (`tabindex=0`, `:focus-visible`).
- Machine card: `.card.machine#machineCard` (`.open`) > `.mhead` (`.ttl`, `.more#machineMore`, `.pill#statePill.nominal|elevated|critical`), five `.metric` (`.lab`, `.track > .fill#f-*`, `.val#v-*`), `.reasons#reasons`, `.extra` > `.gpuname`, `canvas.spark#spark`, `.sparklegend`, `.subgrid`.
- `.srow/.sdot/.sinfo/.stag` rules are in the stylesheet but no longer produced by the script (dead CSS).

**Settings** `aside.drawer#drawer` (`.open`) over `.scrim#scrim` (`.open`)
- `.close#closeBtn`, `h2`, `.note`; `.set` > `label` (+ `.cur` value, `.prev` small button) + `input[type=range]` / `select`, `.rangeends`, `.tunedef` links; `.sw` switch rows > `span` + `.toggle` (`.on`); `button.reset`; `.advtoggle#advToggle`; `.adv#advBody` (`.open`) > `.advlbl`, `.kv`, `textarea.advsys`, `.listrow` / `.listempty`, `.addrow` (`input` + `.askbtn`), `.sw.int` with `.pillon` / `.pillsoon`.

**Overlays**: `.standby#asleep`, `.standby#standby` (`.show`; `h3`, `.sleephint`, `.askbtn`). `.tune#tune` (`.show`) > `.tunebox` > `.tunehead` (`.tunetitle`, `.tunestep`, `.tunex`), `.tuneprog > i`, `.tunehint` (`.ok`, `.warn`), `.tuneline` (`.small`, `.dim`), `.tunemeter` (`i` level, `b` bar mark), `.tunelist` (`.show`, `.nums`) > `.tuneitem` (`.change`; `.mk`, `small`), `.tunerow` (`.askbtn`, `.tlink`, `.sp`), `.tunenote`.

**Toast** `.toast#toast` (`.show` + `good|info|warn|crit`; `.tact` action). **Alerts** `.alertdrop#alertDrop` (`.open`) > `.adhead` (`#adclear`), `.adlist` > `.aitem.crit|warn|good` (`.ic`, `.tx`, `.tm`), `.adempty`.

**Buttons, all kinds**: `.tbtn`, `.seg div`, `.iconbtn`, `.askbtn` / `.askbtn.yes`, `.pbtn` / `.pbtn.go`, `.chip`, `button.send`, `button.reset`, `.prev`, `.toggle`, text links `.more`, `.tlink`, `.tunedef`, `.copy`, `.fix`, `#adclear`, `.advtoggle`, `.close`, `.tunex`, `.scrollbtn`, `.listrow b` (✕).

## Fonts available (self-hosted, `fonts\`, declared in `fonts\fonts.css`)

| Family | Files | Weights | Used now for |
|---|---|---|---|
| Oxanium | `Oxanium-normal-300_800.woff2` (variable) | 300–800 | `--display`: labels, buttons, wordmark |
| Exo 2 | `Exo2-normal-300_700.woff2`, `Exo2-italic-300_700.woff2` (variable) | 300–700, italic | `--body`: conversation, board text |
| IBM Plex Mono | `IBMPlexMono-normal-400.woff2`, `-500.woff2` | 400, 500 | `--mono`: telemetry, meta, hints |
| Newsreader | `Newsreader-normal-300_700.woff2`, `-italic-` (variable) | 300–700, italic | unused (the rejected editorial look) |

Any other face must be downloaded from its official source into your own folder, licence permitting
self-hosting, and declared in your `theme.css`. No network fonts.

## What limits a pure-CSS restyle

Colours the stylesheet cannot reach
- `canvas#viz` (the moving line) is drawn by script with fixed colours: cyan `98,216,255`, green `93,242,182` (listening), violet `183,161,255` (speaking in Claude mode), red `255,92,110` (critical). Line width 1.6, glow blur 5/12, ruler ticks every 13 px, baseline 1.5 px above the strip's bottom edge. CSS can size, place, `opacity`, `filter` (e.g. `hue-rotate`) or `mix-blend-mode` the canvas, nothing more. A different signal colour needs a script change.
- `canvas#spark` likewise: GPU `#62d8ff`, CPU `#ffb25a`, memory grey; the three legend swatches (`.sparklegend i`) carry the same colours as inline `style`.
- Meter fills get an inline `background` of `var(--crit)`, `var(--warn)` or `var(--glow)`. **A theme must keep those three custom-property names** (or override with `!important`). Fill width is inline too.
- The favicon is a fixed data-URI.

Inline styles set by script (need `!important` to override)
- `#carryOn`: `display:inline-block; padding:5px 10px; margin:0 0 6px; font-size:10px` plus a computed `margin-left` that comes out as 0, so it sits at the gutter, 84 px left of the text column, and its font size is off the type scale. Visible in `idle_1500x900.png`.
- `#t-wake` gets `opacity:.35` when voice wake is unavailable (its only "disabled" look).
- `textarea#in` and `.fixin` heights; `#chips` display; `.seg div` display; several `style="margin-top:…"` in Advanced; "(stopped)" uses an inline `opacity:.4` span.

Markup
- Almost every control is a `div` or `span` with a click handler, not a `button`: `.tbtn`, `.seg div`, `.iconbtn`, `.askbtn`, `.pbtn`, `.chip`, `.toggle`, `.prev`, `.more`, `.close`, `.tunex`, `.advtoggle`, `.tlink`. They cannot take keyboard focus, so `:focus-visible` can be written but will never show on them, and there is no `:disabled`. Real focusable elements are only `textarea#in`, `button.send`, `button.reset`, the `select`s, range inputs, text inputs and `.prow`. Focus and disabled states for the rest need `tabindex`/`role`/`aria-*` in the markup (a script change, not CSS).
- State is said by class only: `.on`, `.active`, `.show`, `.done`, `.open`, `.has`. No `aria-pressed`, `aria-expanded`, `aria-disabled` to hook on.
- Status marks are pseudo-elements on text (`.ptag::before`, `.pill::before`, `.bpill::before`, `.tbtn.mic::before`); they can be reshaped but not given different glyphs per state without more selectors. The state is also in words beside each, so nothing is said by colour alone there. The meter bars and the toast kind (left border colour) ARE colour-only; `.reasons` text and the toast wording carry the meaning.
- The wordmark's initials are separate `b` elements and the script rebuilds `#subtitle` from `/config` at boot, keeping the same `span.w > b + span.rest` shape.
- VOICE's ◉/○ and the arrows/✕ glyphs (`▸ carry on`, `▶ TRY VOICE`, `▸ ADVANCED SETTINGS`, `↓ latest`, `✕`) are text characters in the markup/script; a theme's font must have them or they fall back.
- The emblem is four `i` elements; a different emblem has to be made from those four boxes and their pseudo-elements.
- Chamfers are `clip-path`, which also clips `box-shadow` and `outline`: outer glow and focus rings on chamfered controls are cut off (use `filter:drop-shadow` on a wrapper, inset shadows, or a background-drawn edge).
- `.card`/`.brief` corner brackets use both `::before` and `::after`, so those pseudo-elements are taken.
- Toast is `position:fixed; left:50%` of the window, not of the conversation column, and sits over the composer's hint line and lower edge (see `toast_1500x900.png`, `critical_1500x900.png`). CSS can move it.
- With six projects the board fills the desk and THE MACHINE is below the fold at 900 px height (`idle_1500x900.png`); the desk scrolls. Reordering or pinning the machine card is possible in CSS (`order`, `position:sticky`).
- The hint line wraps to two lines at 1500 px and below; at 900 px the header drops CLEAR and the rule, and `.mark .rest` is gone below 1180 px.

Cost when idle (matters for "open all day")
- `draw()` repaints `canvas#viz` on every animation frame, always, including the idle near-flat line, with a canvas `shadowBlur`. CSS cannot stop it. Worth a script change (draw only when the state or level changes, or drop to a few frames a second when idle).
- Endless CSS animations in the current sheet: two spinning emblem rings and a pulsing centre, blinking dots (`.tbtn.mic.on::before`, `.prow.needs_you .ptag::before`, `.pill.critical`, `.cursor`), plus `backdrop-filter` on scrim and tune overlay, and two full-window fixed gradient/grid layers on `body`. All of these are the theme's to decide.
- `prefers-reduced-motion` currently only removes CSS animations; the canvas line keeps moving.

Wording the styling cannot rescue (flagged, not changed)
- The hint line is one long sentence of seven items (`Enter send · Shift+Enter newline · Esc stop · / focus · Hold Right Ctrl talk · MIC hands-free: say "Luke, …" · click a project for its actions`) and wraps at most widths.
- The mode buttons FAST / DEEP / CLAUDE and MIC / VOICE give no hint of what they are without hovering for the title.
- "details" / "less" on the machine card and "copy" / "fix" in the margin are lower-case links among upper-case labels.

## What the stub does, exactly

- `fetch` is replaced; nothing reaches a network. Answered: `/config /voices /stats /v1/models /v1/chat/completions /sessions /channels /board /projects /briefing /memory /access /vocab /model /sleep /wake_listen /speak /speak_cancel /speak_warm /transcribe /session_send /session_start /session_started /session_target /session_detail /project_look /project_activity /fs_check /fs_lookup /voice_check /voice_check/*`. Anything else returns `{ok:false}` and is listed in `window.__stub.unknown`.
- `XMLHttpRequest`, `WebSocket`, `EventSource` throw; `BroadcastChannel` is removed (two copies side by side never put each other to rest).
- `getUserMedia` returns a silent stream made in the page; speech recognition is removed; `/speak` answers 204 so nothing is ever spoken; media elements never play.
- `localStorage`/`sessionStorage` keys `luke.*` are wiped and seeded each load (settings, four history lines, "already told" marks so he announces nothing by himself).
- After the page's own boot the stub calls the page's own functions (`addMsg`, `briefing`, `sendRow`, `askRow`, `answerRow`, `markVoice`, `offerCarryOn`, `toggleRow`, `openDrawer`, `tuneOpen`, `tuneResult`, `goToSleep`, `notify`, `showToast` …), so what is on screen is drawn by the page. Only the meta line, the heard line and the forced `thinking/speaking/listening/holding` flags are set by hand.
- Differences from the live file, all made by `make_base.py`: the stub script; the two THEME comments; `/fonts/fonts.css` → `fonts/fonts.css`; the `/luke.ico` link removed.
