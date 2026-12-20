# LUKE design brief (2026-12-18)

The one design language for every LUKE surface: the PC page (`interface/ui`), the web phone app (`interface/phone_web`)
and the Android app (`android/`). It replaces the "CUT / RULE" HUD entirely. It follows Apple's Human Interface
Guidelines as distilled by [apple-design-skill](https://github.com/dickwu/apple-design-skill) (MIT); the token values
below are that skill's, credited in `NOTICE.md`. Values marked *suggestion* are the skill's or ours, not Apple's.

## Thesis and signature

- **What LUKE is for:** you speak; your Claude Code sessions do the work; he tells you only what needs you. Every screen
  serves *what needs me, and what did they do* — the conversation and the work list carry the page; everything else is
  quiet.
- **Signature element (the one thing to remember it by): his voice line.** A single thin line under his name that is
  flat when idle, breathes while he thinks, follows the microphone level (in the accent) while he listens, and follows
  his own voice while he speaks. It is the only animated element on screen and the only place the brand is loud.
  Everything around it uses system components and system type. Reduced motion: the line holds still and a text label
  ("Listening", "Thinking", "Speaking") carries the state.
- **The line keeps the HUD's DNA (the user's wish, 2026-12-18).** It has its own colour, a cyan **core** (`--core`:
  dark `#45e0f5`, light `#0a8fa3`, ≥ 3:1 against its background as a graphic), used *only* by the voice line and the
  small core beside his name — never a second UI accent; buttons and links keep `--accent` blue. HUD texture, kept
  small: a faint ruler of tick marks under the line, a soft glow on the trace in dark mode only (none in light mode),
  and the travelling pulse while he thinks; an amber trace while he listens to the microphone (the user's move, as on
  the HUD), violet while Claude speaks. The small animated core beside his name stays, at most 20 px, in `--core`,
  moving only while he thinks or speaks and still under reduced motion. Reduced motion: the line holds still with its
  state word; no glow pulsing.
- **More HUD character on the PC page (the user's choice after seeing it live, 2026-12-18; supersedes the narrower
  wording above where they differ):**
  1. *A bolder voice line:* a 28 px band under the toolbar, always gently alive — at rest a soft breathing glow (dark)
     or wash (light), drawn at no more than 10 frames a second and stopped while the window is hidden, asleep or in
     standby; a fuller waveform (trace, half-height echo, a wash beneath) while he listens (amber, `--listen`) or
     speaks (violet); the ruler ticks plainly visible. Still the one animated element; idle CPU stays under 1 %.
  2. *The HUD wordmark, in the toolbar only:* L·U·K·E as deep-blue tiles (`--plate` `#0d2f63`, edge `--plate-edge`
     `#2f6ab8`) with a cyan (`--core`) cap line, the expansion "Local Unified Knowledge Executive" beside them in small
     capitals with each word's initial larger (below ~1120 px only the tiles), and the animated core ring beside them.
  3. *Cyan accents for focus:* the keyboard focus ring (`--ring` = `--core`), the project row in focus (`--core-tint`
     and a cyan rail, "In focus" in `--core-text`) and the active session tab (a cyan underline) use the core's cyan
     instead of Apple blue; buttons and links stay `--accent` blue. Rings and indicators ≥ 3:1, text ≥ 4.5:1.
- **A one-row header (the user's request, 2026-12-19; supersedes items 1-3 above on the PC page).** The user kept the
  "frequency" his voice draws and the right-hand controls, and dropped the rest. The header is one 52 px row:
  `[logo] ── the voice line ── date · Away · Voice · Clear · Alerts · Settings`. The voice line fills the middle,
  vertically centred, **without a ruler**: a calm thin line at rest (breathing very softly, at most 10 frames a second),
  the travelling pulse while he thinks, and a waveform mirrored about the centre (trace, fainter reflection, half-height
  echo, a wash between) while he listens (amber) or speaks (violet). The logo stands alone (the expansion is its
  accessible name and tooltip); no tiles, no core ring, no chips. "Ready" is never shown: the state word appears beside
  the line only when it says something (Listening, Thinking, Speaking, Offline, Asleep…). **One accent:** focus rings,
  the active session tab, the row in focus and every button and link are `--accent` blue; `--core` is the voice line's
  alone. Session tabs are a name and one status dot (green running, amber needs you, grey idle, red failed, hollow
  ended). Regions are separated by space and at most one shade (the side panel on `--bg-2`), with one soft hairline
  only where two regions of the same colour meet (the conversation and the sessions pane).
- **Restraint:** no glows (except on the voice line in dark mode), no hatching, no bracketed panels, no chamfers, no
  all-caps labels (the wordmark's small capitals are the one exception), no monospace for ordinary text. Monospace only
  for commands, file paths and the exact words of a message to a session.

## Tokens

**PC page: dark by default, with a setting** (the user's choice, 2026-12-18, overriding `dark-mode › Best practices`,
which advises against an in-app appearance switch): Settings > General > Appearance — Dark (default) / Follow the
system / Light, stored as `appearance` in `luke.settings`, changeable by voice ("Luke, switch to light mode"), applied
as `data-theme` on `<html>` before the first paint. Light stays fully supported. Elsewhere: light is the default and
dark follows `prefers-color-scheme` (Android: `isSystemInDarkTheme()`).

| Token | Light | Dark | Use |
|---|---|---|---|
| `--bg` | `#ffffff` | `#000000` | window background |
| `--bg-2` | `#f2f2f7` | `#1c1c1e` | secondary background, sidebars |
| `--bg-grouped` | `#f2f2f7` | `#000000` | behind grouped lists (settings, board) |
| `--bg-cell` | `#ffffff` | `#1c1c1e` | rows and cards in grouped lists |
| `--label` | `#000000` | `#ffffff` | primary text |
| `--label-2` | `rgba(60,60,67,.73)` | `rgba(235,235,245,.6)` | secondary text (≥ 4.5:1 on cell and grouped) |
| `--label-3` | `rgba(60,60,67,.3)` | `rgba(235,235,245,.3)` | disabled only, never for text that must be read |
| `--placeholder` | `rgba(60,60,67,.76)` | `rgba(235,235,245,.6)` | field hints |
| `--separator` | `rgba(60,60,67,.29)` | `rgba(84,84,88,.6)` | hairlines between rows |
| `--fill` / `--fill-2` | `rgba(120,120,128,.2)` / `.12` | `.36` / `.24` | control fills, field fill |
| `--accent` | `#007aff` | `#0a84ff` | focus ring, the voice line, icons, selected state |
| `--accent-fill` | `#0071ec` | `#0974df` | prominent button background (white text ≥ 4.5:1) |
| `--accent-text` | `#0062ce` | `#3f9eff` | blue text and links (≥ 4.5:1) |
| `--green` | `#34c759` (text: `#1f7a35`) | `#30d158` | running, done well |
| `--orange` | `#ff9500` (text: `#a15c00`) | `#ff9f0a` | needs you, waiting for your yes |
| `--red` | `#ff3b30` (text: `#c4170c`) | `#ff453a` | failed, stop, deny |
| `--purple` | `#af52de` (text: `#8a2fb6`) | `#bf5af2` | Claude is speaking / thinking (only beside its label) |
| `--core` | `#0a8fa3` | `#45e0f5` | the voice line (PC page: nothing else, since 2026-12-19; the phone apps also use it for their core and selected tab) |
| `--core-text` | `#06717f` | `#45e0f5` | phone apps only (the selected tab's word); gone from the PC page on 2026-12-19 |


The "(text: …)" values are darker variants for coloured *text* on light backgrounds (≥ 4.5:1; verify with the
contrast steps in the skill's `web-build.md › Verify` when you change any). **Colour never carries meaning alone:**
every status has its word (Running, Needs you, Done, Stalled, Permission) and, where space allows, a small icon.

Type: the system stack — `-apple-system, BlinkMacSystemFont, "Segoe UI Variable Text", "Segoe UI", system-ui, Roboto,
"Helvetica Neue", Arial, sans-serif`; mono `ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace`.
No font files are embedded (`typography › Using system fonts`). Android uses the platform default (Roboto) with the
same scale.

| Style | Size / line | Weight | Use |
|---|---|---|---|
| Large title | 34/41 | 700 | phone screen titles only |
| Title 2 | 22/28 | 700 | his name in the toolbar |
| Title 3 | 20/25 | 600 | section titles on phone |
| Headline | 17/22 | 600 | project names, row titles |
| Body | 17/22 (phone) · 15/20 (desktop) | 400 | conversation, standing lines |
| Subhead | 15/20 | 400 | purpose lines, secondary |
| Footnote | 13/18 | 400 | times, counts, captions under rows |
| Caption 1 | 12/16 | 500 | status words beside dots |

Desktop body is 15 px (macOS default text is 13 pt; Luke is read at a distance and spoken — *suggestion*). Never below
11 px. No Light/Thin weights for small text.

Spacing 4 · 8 · 12 · 16 · 20 · 24 · 32. Radii 10 (controls) · 14 (cards, rows groups) · 22 (sheets, phone cards);
concentric inside containers. Motion 0.15 s (fast) / 0.35 s `cubic-bezier(0.32, 0.72, 0, 1)` (sheets); nothing on
frequent interactions except the voice line. Hit targets: 44×44 on phone layouts, 28×28 (min 20) on desktop.

## Layout

**Wide (≥ 900 px, macOS-like):** a toolbar on top — his name with the voice line, the state word, then controls
(microphone, voice, settings) on the right. Content: the conversation in the main column (messages as plain rows, not
bubbles: *you* in `--label` with a small "You" caption, *Luke* in `--label` on `--bg-2` cards only when a reply has
structure; a message bound for a session shows the exact words in mono on a `--fill-2` block with the project name).
A right-hand inspector (sidebar, hideable) with **Work in progress** as a grouped list (one row per project: name in
Headline, a status dot + word, the standing line in Subhead, age in Footnote; questions as a numbered list; actions as
plain-style buttons, at most one prominent), then **This PC** (the machine meters as thin bars with values in text).
The sessions pane (terminals) is a tab view below or beside the conversation as today; terminal colours stay the
terminal's.

**Narrow (< 900 px, iOS-like):** a bottom tab bar — Luke (conversation), Projects, Sessions, Settings. Tabs navigate,
never act; never hidden or disabled (`tab-bars › Best practices`).

**Settings:** grouped lists in a sheet (desktop: a centered window-like sheet with a sidebar of sections; phone: a
pushed screen). Toggles are switches, two-to-five equal options are segmented controls, longer choices are pop-up
menus. Every row has a one-line footnote saying what it does.

**Feedback lives in the interface, not in alerts:** toasts become a small banner at the top of the content with at
most one action (Undo). Destructive actions (End session, Remove phone) get a Cancel.

## Motion and interaction (ten principles, 2026-12-18)

Functional motion only, 0.15–0.35 s, never blocking the next action, all of it off under `prefers-reduced-motion`
(state then changes instantly and the words carry it). These sit beside the voice line, which stays the one
continuous animation.

1. **Pulse to confirm.** The element that took an action gives one short pulse (scale 1 → 1.04 → 1, 0.2 s, or an accent
   ring fade): a row when its message was sent or its prompt answered, a switch when flipped, the talk button when the
   recording is taken.
2. **Expand the same element.** A board row grows in place into its detail and actions (height + content, 0.3 s) instead
   of opening elsewhere; on the phone a row becomes its session view with a shared-element style transition.
3. **Crossfade icons with blur.** Icon state swaps (microphone ↔ stop, speaking ↔ paused, expand ↔ collapse) cross-fade
   with a 2–4 px blur and a slight scale, 0.18 s; never a hard swap.
4. **Rubber band past the edge.** Phone lists and sheets stretch slightly at their ends and spring back (native
   overscroll on Android; a damped translate on the web app's sheets and the conversation when dragged). Desktop keeps
   the platform's own scrolling.
5. **Reveal with masks.** New content wipes in behind a mask (`clip-path`/gradient mask, 0.25 s): his newest reply line,
   a new question on a row, the "Send it?" confirmation, a fired chained instruction.
6. **Stage the focus.** When something needs the user — a permission card, his open question, a sheet — the rest of the
   screen dims (a `--bg` scrim at ~35–45 %) and the one thing stays lit; the scrim lifts when it is answered.
7. **Fitts's law.** Frequent and important targets are large and close: the talk button is the largest control (phone:
   bottom centre, ≥ 64 px); Answer / Allow sit directly under the question they answer; destructive actions are smaller
   and away from them.
8. **Hick's law.** Few choices at once: at most one prominent and two plain actions per row, everything else under a
   "More" menu; settings grouped into a few sections with the common ones first; the palette shows the top 6 matches.
9. **Frequency of use.** The more often something happens, the less it animates. Every-few-seconds events (a message
   shown, a row refreshing, the talk button pressed, a send confirmed) get at most a 0.15 s opacity change or nothing;
   the pulse and mask reveals are for occasional moments (a prompt answered, a chained instruction firing, a new
   question arriving); an entrance with real motion only for rare ones (pairing a phone, the first run). The voice line
   is the exception because it is information, not decoration.
10. **Doherty threshold (< 400 ms).** Every input answers within 400 ms even when the real work takes longer: a visible
   "Heard" state the moment speech ends, the typed message shown at once, optimistic "Sent"/"Answered" states that
   correct themselves if the server disagrees, skeleton rows while the board loads. Claude's first word (~1.1 s) is the
   floor, so the interface must acknowledge before he speaks.

In the source video's words, for tone: "Expand the same element — don't swap it out, grow it so your eye never loses
it"; "a hard swap looks like a glitch, a blur looks like a morph"; "a hard stop feels broken, resistance feels real";
"fades are fine but a wipe makes it a real entrance"; "if everything's loud nothing is; dim the rest"; "big and close
beats tiny and far"; "every extra choice slows people down; cut the menu"; "respond in under 400 ms or it feels broken".

## Everyday UX (ten rules, 2026-12-18)

1. **Sticky action bar.** The talk / type bar stays pinned at the bottom of the conversation; on the phone the talk
   button never scrolls away; a session view's input stays pinned.
2. **One primary button.** One filled (prominent) button per view; everything else plain or bordered.
3. **Say the cost upfront.** Before acting, show what it will do: a message "goes straight in", "waits until it is free"
   or "reopens its conversation first"; how close a session is to its usage limit; "End session — the conversation is
   kept"; a model choice that uses more of the plan says so.
4. **Live preview.** Settings apply as they change (no Save); changing the voice or speed plays a short sample; what you
   say appears as you say it.
5. **Forgiving search.** The command palette, project names and settings search are typo-tolerant (a letter or two off,
   words run together: "heron yrd", "kestrelforge").
6. **Icons need labels.** A visible text label under or beside every icon (tab bar, toolbar, row actions); icon-only only
   where space forces it, and then with a tooltip and an accessible name.
7. **Inline validation.** Fields are checked as each is finished (the pairing code, a folder path, the phone address),
   never as a wall of errors after submit.
8. **Autocomplete.** Typing part of a project or folder name completes it (palette, new-task sheet, "open a session in …").
9. **Smart defaults.** New task preselects the project you are on and its preset; a new install starts safe (asks before
   acting) with the recommended voice.
10. **Recently viewed.** A "Recent" group: the last sessions and projects opened, one tap away (palette top, phone
   sessions list top).

## Icons

Inline SVG from **Lucide** (ISC licence; credit in `NOTICE.md`), 1.75 px stroke at 20 px, `currentColor`, each with an
accessible name. No SF Symbols on the web, no Apple logo or product images, no Apple trademarks in names.

## Copy

Buttons start with a verb in title-style capitalization ("Answer", "Open Session", "Clear Done"); status words in
sentence case ("Needs you"). No all-caps. Errors say what happened and what to do, without apologising. The name
stays LUKE in the wordmark; elsewhere "Luke".

## Checks before any redesign is called done

Both colour schemes; 360 px and 1400 px wide; keyboard focus visible everywhere (`:focus-visible` ring in
`--accent`); reduced motion and increased contrast respected; every text pair ≥ 4.5:1 (report the pairs checked);
every icon-only control labelled; no console errors.
