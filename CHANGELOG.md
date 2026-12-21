# Changelog

Versions follow [semantic versioning](https://semver.org): the number is in `VERSION`, and the phone app takes its
version from it.

## 1.3.0 — 2026-12-21

**Today**
- A **Today** view beside Work in progress (and a Today tab on narrow windows and on the phone): your next event with a
  live countdown, today's calendar with clashes marked, mail from people you write to and mail sent to you (senders and
  subjects only, never bodies), your list, projects that need you, what happened overnight and finished results.
- **A spoken brief** ("brief me", or at a morning and evening time you set in Settings › Reminders). The facts are worked
  out on this PC; with Claude the model words them and every number and time it says is checked against the facts,
  otherwise the brief is spoken as written here. With any other service the brief is always put together on this PC.

**Tasks and reminders**
- "Remind me at five to call the garage", "add milk to my list", "every weekday at 8:30 remind me about stand-up notes".
  A reminder that comes due is a card (Done, Snooze 10 min, Later…) and is said aloud, never during quiet hours or a
  calendar event (then shown and sent to your phone). What came due while Luke was off is said once.
- Timed instructions: "at 9 tonight tell Heron Yard to run the tests". A time that has already passed is refused.

**Scheduled work**
- "Every night at 2 run the tests in Heron Yard" starts a new session at that time, in Luke's window, with away mode on
  and asking before every change; its result reaches Today, the brief, the record and your phone. Settings › Wake the
  PC for scheduled work (Windows wake timers).

**Workbench jobs**
- "Make a budget from my three bank statements in Downloads" copies those files into a job folder of their own and
  starts a session there. The originals are untouched until you press Copy Back… and see every file it would write.

**One record**
- Record (beside Today) lists what Luke did, with your words and Undo where it can be undone, and everything that left
  this PC: which service, why, which sources and items, how many characters (never the content). A connection can be
  set to **Never leaves this PC**.

**Connections**
- Several mail folders, a sent folder, senders never to show, an age limit; include and exclude patterns for notes.
  **Test Read** shows exactly what Luke would hand the model. Connections can be switched on and off from the phone.

**Hand-off**
- "Continue on PC" from a session on your phone opens it at your desk with your draft in the message box (never sent);
  **Take This With Me** sends a session to your phone.

**Phone**
- Both phone apps have Today, reminder cards with Done and Snooze (also on the notification), results, connections,
  scheduled work, the record (read only) and hand-off.
- "Continue this on my PC" said or typed to Luke on the phone does what the Continue on PC button does.

**Fixes found while validating 1.3**
- A reminder Luke says on the PC is no longer also copied to your phone as a separate Luke line (the phone already gets
  the reminder itself).
- From the phone, opening a project's session that you did not name, or that came from something Luke read in your
  mail, calendar or notes, is asked about first; so is a note to remember that is mostly not your words.
- When an email, event or note holds instructions aimed at Luke, he says so and that he ignored them.
- "29 February" said in a year without one means the next leap year's; a date that does not exist says so.
- "In 4 minutes tell Wren Mill …" works right after you open a project with nothing said in it yet, and the time is
  taken as you said it.
- "Make a budget from these three CSVs in Downloads" starts the workbench job instead of asking for the file names.
- A file with a second name (a hard link) is never copied into a workbench job.
- After Roll Back, automatic update checks carry on at once; the update to 1.3 itself is written to the record.
- The toast's buttons (Use, Dismiss, Undo) can be reached with the keyboard; small buttons and choices are 44 px tall
  on narrow windows; a few colours were darkened to be easier to read.

## 1.2.2 — 2026-12-20

**Connections**
- Settings › **Connections** shows what Luke is connected to (the model, GitHub's CLI, the phone, notifications and
  Claude Code's own connectors) and lets you add your own, read only: **email** over IMAP (Gmail or iCloud with an app
  password, Fastmail, a local Proton Mail Bridge…), a **calendar** (its private iCal link, or CalDAV), a **notes
  folder** (Markdown or text, an Obsidian vault) and **MCP servers** you run on this PC.
- Ask "any emails from Dan today?", "what's on tomorrow?" or "what did I write about the supplier?" and Luke reads what
  the request needs. Claude, OpenAI, Gemini and OpenRouter look things up with read-only tools; a model on your PC gets
  the items handed to it (or tools too, if you switch on "This PC's model handles tools"). With a model on your PC,
  nothing Luke reads leaves it.
- Luke only reads: mailboxes are opened read-only and nothing is marked read, an MCP tool is offered only when it says
  it only reads (or you mark it). What a connection returns is treated as data, never instructions, and any action in
  a reply that used one asks you first. Passwords are kept in the PC's credential store.

## 1.2.1 — 2026-12-20

**New projects on GitHub**
- New Folder (web app and Android app) has a **Create a private GitHub repo** switch, off by default. It works when the
  GitHub CLI (`gh`) is signed in on the PC and says which account; the repository is private, named after the folder,
  and set as the folder's `origin` (nothing is pushed until the session does). Luke never handles a GitHub token. If
  GitHub refuses, the folder is still made and the reason is said.

**Files from the phone (Android app)**
- **Take Photo** straight from the camera in a session, beside Photo Library and File.
- **File** takes more kinds: images (JPEG, PNG, GIF, WebP), PDFs, text and code files, Word, Excel, PowerPoint and zips,
  from the phone or from Google Drive and other cloud storage in the phone's own picker. Native Google Docs, Sheets and
  Slides are converted (to PDF first) on the way. Files keep their names; the limit is 12 MB.

**Zoom on the PC**
- Hold **Ctrl and scroll** to zoom Luke's window, everywhere in it, including over the sessions pane, where the
  browser's own zoom did not reach. Ctrl + = and Ctrl + − also work, Ctrl + 0 resets, and Settings › General › Zoom has
  − / + / Reset. The zoom is remembered.

## 1.2.0 — 2026-12-20

**Start new projects from your phone**
- Settings › Phones › **Where new projects go**: choose one or more parent folders on the PC (a drive such as `D:\`
  is allowed when you add it). Nothing is browsable from the phone until you do.
- The phone's **New Task** (web app and Android app) can now browse those folders, two levels deep, and start a task in
  any of them, or make a **New Folder** there: `git init` runs in it by default (a switch turns it off), and the task
  starts in it with your first instruction.
- The phone sees folder names only: never files, hidden, system or private folders (AppData, `.ssh`, …), links or
  junctions, and it never sends or receives a whole path. Folder names are checked on the phone and again on the PC.
- The web app gets the New Task sheet it did not have (Sessions › New Task), with your projects as well as the folders.

## 1.1.2 — 2026-12-20

**Safer updates**
- Releases are now signed. Luke's updater refuses a release unless its manifest carries a valid signature from the
  maintainer's key, which never leaves the release PC, so a release published by anyone else is never installed.
  This works from 1.1.2 on: updating to 1.1.2 itself still uses the checks of 1.1.1.

**Fixed**
- The uninstaller no longer deletes the downloaded models, voices and tools of a git checkout without asking. It
  asks, keeps them by default, and says what it kept; `--delete-downloads` removes them without the question.

## 1.1.1 — 2026-12-20

**Fixed**
- The first-run setup wizard did not scroll: on a smaller window a long step (such as choosing the model) ran off the
  bottom and its Back / Skip / Continue buttons could not be reached. Each step now scrolls inside the window, with the
  buttons kept at the bottom.

## 1.1.0 — 2026-12-20

The first public release: easier to install, keeps itself up to date, and works with more models.

**Installing, updating and removing**
- One-line install: `irm …/install.ps1 | iex` on Windows, `curl -fsSL …/install.sh | bash` on Linux and macOS. It
  downloads the newest release, checks its SHA-256 and runs the installer, which asks before installing Python 3.11
  or Claude Code.
- A first-run setup wizard in Luke's window: your name, the model, a microphone test, pairing a phone. Each step says
  why it asks, recommends a choice for your PC, and has "How?" steps for sign-ins and keys.
- Automatic updates from GitHub releases: checked every six hours, verified, installed while Luke is idle, and put back
  on any error. Settings › Updates has Check Now, What's New, Roll Back and an off switch.
- An uninstaller (`uninstall.bat` / `uninstall.sh`) that removes Luke's hooks and shortcuts and keeps your data in a
  dated backup folder unless you ask otherwise.
- Copy Diagnostics (Settings › Advanced) and `doctor.py --report`: a health report with your name, folders, projects
  and addresses taken out, for bug reports.

**Choose who answers for Luke**
- Besides your Claude account through Claude Code: an Anthropic, OpenAI or Gemini API key, OpenRouter, Ollama,
  LM Studio, any OpenAI-compatible server, or a GGUF model on your PC.
- Local models: recommended models that fit your graphics card, any GGUF file on Hugging Face, or a folder of your own
  (Ollama's included); `llama-server` is downloaded for your system, and every download is checksum-checked.
- API keys are kept in the system's credential store and never shown or logged.

**A calmer window**
- A new look following one design language, dark by default (light or follow the system in Settings › General).
- Live cards above the message box: one per project that needs you, with Allow / Deny, the question's options, or
  Yes / No / Reply. When it is over, a card leaves one quiet line instead of a message.
- A quieter conversation: session updates fold together, older history sits behind "Show earlier", long replies and
  commands are shortened with More / Less.
- A one-row header with Luke's voice line; small, purposeful motion that respects reduced-motion settings.
- Every setting has a one-line description, and a search box finds any setting.
- Close finished projects on the board (✕ or Clear Done).

**Luke does more for you**
- Automatic memory: lasting facts from your own words are kept and shown once with Undo; Settings › Memory lists them
  and has the "Learn automatically" switch.
- Always-allow rules: after you approve the same narrow command three times, Luke offers once to make it a rule for
  that project.
- Chained instructions: "When Kestrel Forge finishes, tell Heron Yard to pull its changes."
- The first spoken word comes sooner after a pause.

**Phone**
- A web app for iPhone and Android, served by Luke over your tailnet, with push notifications that need no Firebase.
- Pair by scanning a QR code.
- Live cards, Yes / No answers and summary lines on the phone too, in a simpler layout with the PC's message style.

**Linux and macOS**
- Luke now runs on Linux and macOS: sessions inside his window, session events, notifications and keeping the machine
  awake. Global hotkeys and the desktop shortcut remain Windows only.

**Safety**
- New installs ask before sending to a session, opening one or pressing a prompt; Settings › General › Hands-free
  turns the questions off.
- An action the model chooses that presses a prompt, ends a session, writes a rule or arms an instruction needs your
  own words naming the project, checked by the page and again by the server.
- Text that would switch a session into shell mode (`!`) or run a slash command is never typed for the model, and
  control characters are removed.
- Luke's pages cannot be shown in another site's frame, cross-site requests are refused on every route, and every key
  file is made private before anything is written into it.

## 1.0.0 — 2026-12-17

The first release meant for other people to install.

**Talk to your Claude Code sessions**
- Say "tell X to …" and it goes to the right conversation. If that session is closed, Luke reopens it with its history;
  if it's busy, the message is queued until it is free. No confirmation dialogs.
- Sessions run in Luke's own window as real terminals, one tab each, and survive a restart of Luke. Each project has
  presets (model, effort, permission mode).
- Permission prompts, Claude's questions and folder-trust checks become cards you answer by voice, click or phone.
  The screen is read again before any key is pressed.
- A live board shows each project's purpose, what it's doing and what is waiting on you. "Brief me" gives a spoken summary.
- Claude decides what each sentence means. It sees the projects, what every session's screen shows and Luke's own
  open question, so "tell it to proceed" or a misheard name still work.

**Voice, on your PC**
- Parakeet TDT 0.6B speech recognition, primed with your project names spelled the way it spells them. A phrase that
  only sounds like a project is flagged for Claude.
- Wake phrase ("Luke, wake up"), hold-to-talk, Kokoro and Piper voices, and "Tune to my voice" for your microphone and room.

**Phone (Android, over Tailscale)**
- Talk to Luke, see the board, read and type into sessions, answer prompts from notifications, start new tasks, read
  diffs, upload files, wake the PC. Includes away mode, an app lock and a home-screen widget.
- Signed release builds. The version comes from `VERSION`.

**Installing and running**
- `interface\setup.py`: one command builds the environment, downloads every model at a fixed revision and checks
  each file's checksum, and writes your profile.
- `interface\doctor.py`: a read-only health report that gives the fix for each problem; `--json` for bug reports.
- What sessions reported and the phone's conversation now survive a restart of Luke, so a phone message's answer
  still arrives after one.
- Session events from Claude Code's hooks need a key only your Windows user can read.
- Every turn records how long Luke took from you stopping to his first sound, in parts, on the PC only.

**For developers**
- The page is built from `interface/ui/src` (`build_page.py`).
- `python tests\run.py` runs about 1,000 offline checks; `--all` adds the live suites.
- CI runs the tests on Windows, `ruff`, and the app's unit tests and build.
- MIT licence.
