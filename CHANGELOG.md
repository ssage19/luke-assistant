# Changelog

Versions follow [semantic versioning](https://semver.org): the number is in `VERSION`, and the phone app takes its
version from it.

## 1.3.1 — 2026-12-31

### Today

- **He remembers yesterday.** The day's first brief opens with what happened since you left: which projects finished
  or stopped partway (and when), the last thing you had asked each of them, and what a chained instruction did for you
  while you were away. Today shows it as its own section. It is said once; everything in it is worked out on this PC,
  and a model's wording is checked against it like the rest of the brief.
- **Wrap up the day.** "Luke, wrap up" (or "I'm done for today"): commits you haven't pushed, sessions still working,
  anything waiting on you, unsaved work and what's left on your list, then "What are your top three for tomorrow?". Your
  answer becomes three tasks for tomorrow morning, each with Undo; the morning brief opens with them, and if you never
  hear the brief they are said once, together. If you say something else instead (a message for a session, "no
  thanks", "hold on", a question), nothing is kept and Luke does what you said. "…and go to sleep" puts Luke to sleep
  afterwards; he never offers it.
- **Guard your unsaved work.** Once a day at most, a quiet card: a project with commits unpushed for two days or more,
  changes left uncommitted since yesterday or earlier, or a disk over 90% full. The same lines are in Today ("Look
  after") and in the phone's Today. Everything is read on this PC, read-only.
- **Getting set up.** Today shows a card until you're done: Phone · Calendar · Email · Phone notifications, each with one
  button that takes you to it (Connect Your Phone opens the Connect My Phone steps). Hide puts it away; Settings ›
  General has a switch to bring it back, and another for the once-a-day Look after card.
- **"Waiting on you" only when it is.** Today, the brief and the wrap-up say a session is waiting for you to allow
  something only once Claude Code has confirmed the prompt is on screen, so a prompt you have just answered is not
  read out.
- **Tidier Today and its neighbours.** On a narrow window Today's footer no longer sits on top of the list. Getting set
  up shows each line in full with its button underneath, and only the first thing still to do has the filled button.
  Task rows are one line high with the check beside the words; "Work in progress" fits on one line; project and job names
  read as names. When Today can't be read he says so and offers Try Again. The changes view's header has its own look
  back (Today had restyled it). Smaller touches: "Your words:" in the Record, "Copy 2 Files Back", a result card's dot
  matching its word.

### Setup

- **"Add my calendar", "connect my email".** Said to Luke, they open Settings › Connections at that form, ready to fill
  in, and he says the next step in one short line as each happens: your mail server found from the address, the pasted
  calendar link read (or which link to copy instead), the connection saved. Nothing is saved until you press Save &
  Test. "Set up Luke on my phone" opens the phone steps the same way.
- **The doctor fixes what it safely can, after a yes.** Settings › Advanced › Check This PC (and `doctor.py --fix`): a
  stuck or leftover model server, missing session hooks, the model on this PC not running, and, from the command line, an
  old copy of Luke holding his port. Each fix waits for your press or your y; an expired GitHub sign-in says what to type.
- **Settings search, tidier.** Searching for a section's name ("phones") shows that section alone, and Check This PC
  can be found by what it does ("fix", "doctor"). Every row in Connections and Advanced has its one-line note.

### Connections

- **Email from just the address.** In Settings › Connections, type your email address and the mail server, port and
  security fill themselves (from a list of the big providers, Thunderbird's database of mail providers, your domain's own
  settings file or its DNS). Only the part after the @ is looked up. For Gmail, iCloud, Yahoo and the like a button opens
  the page where you make an app password, with two lines on what to do; Outlook.com says plainly that a password won't
  work there.
- **A calendar from one pasted link.** Buttons show where Google, Outlook and iCloud keep the private calendar link; a
  pasted link is named by its provider and read at once, with a plain word when it is the wrong link (Outlook's web-view
  link, Google's page link) or shows only when you're busy. The link is kept like a password: it goes into your
  system's credential store instead of Luke's settings file, and the page never shows it again (when you edit that
  calendar, leave the field empty to keep it). Links saved before are moved there the next time Luke starts, and keep
  working.
- **Sign in with Microsoft or Google.** Once a sign-in app is set up (Settings › Connections › Add a Connection ›
  Sign-In Apps…, steps in `docs/oauth-setup.md`), Email and Calendar get Sign In With Microsoft and Sign In With Google
  buttons: your browser opens the provider's own page, you allow it, and the connection appears already tested. No
  app password, and Outlook.com works too. Luke reads only who sent what and when (never a message itself) and your
  main calendar's event titles, times and places; it asks only for what you add. The row says which account it is,
  Sign In Again when the provider stops accepting it, and Disconnect, which revokes the sign-in at Google and tells you
  where to remove it at Microsoft. Without a sign-in app nothing changes.
- **Connect a service.** Settings › Connections lists hosted services Luke can read from with one Connect button each
  (Notion, Linear, Sentry, Atlassian, Vercel, PostHog, Stripe, Supabase), plus Other for any hosted MCP server's https
  address. Connect opens the service's own sign-in page in your browser; nothing is typed into Luke. Luke keeps the
  sign-in in this PC's credential store, renews it by himself, and offers his model only the tools the service marks as
  read-only (or that you tick). Disconnect signs Luke out and asks the service to forget the sign-in where it can;
  a service that turns Luke away shows Sign In Again. Linear is reached through its read-only address. Luke talks only
  to services on the internet, and connects to the very address he checked.

### Voice and requests

- **More settings by asking, several at once.** Quiet hours (on, from, to), saying reminders aloud, the morning and
  evening brief times, waking the PC for scheduled work, the workbench folder, how models use your connections, each
  connection's "on", "shown in Today" and "in the spoken brief", the Look after card, Getting set up, updating
  automatically and what phone notifications show can now be changed by asking Luke. "Make your replies shorter, use
  the light theme and keep quiet from 10 pm" is one request (up to six settings): done at once with one line and one
  Undo, or, if any part of it makes Luke less careful (or you said it over him), read back as one list with that part
  marked, and one yes does them all. Read back first: turning quiet hours off or making them shorter, waking the PC, a
  new workbench folder (checked first, like Settings), letting a model on this PC call tools, switching a connection
  back on, stopping automatic updates, and no longer being told when a project needs you. Anything he has no setting
  for is said as not done.
- **Several things in one request.** "Remind me at 5 to call the garage and tomorrow at 9 to ring the dentist", "tell
  Heron Yard and Kestrel Forge to run the tests", "add milk, eggs and bread to my list": Luke now does up to six things
  from one request (it was two), on the PC and from the phone. Each part is still checked on its own against your own
  words, exactly as before. Where more than one part needs your yes, they are asked together as one short list that one
  yes carries out (and one no leaves). Afterwards he says, part by part, what was done, what was left and why, in a
  short list on screen and a sentence or two aloud.
- **Lists look like lists.** When the answer is a set of things (your list, what's coming up, what's waiting on you),
  Luke says one sentence and shows the items as a tidy list on the PC and in the web phone app; the list is shown, not
  read out. Numbered lists are drawn as such too.
- **Quicker answers in a few common moments.** When you talk over Luke or press Stop, your next words no longer wait for
  Claude to start from cold (about a second sooner with Sonnet). After you add or forget a note, or change a setting
  Claude sees, Luke gets Claude ready for the new instructions straight away instead of on the next turn. When you name
  a project, what it last said and the rest of what Luke shows Claude are now fetched side by side, not one after the
  other.

### Phone

- **"Luke, connect my phone": Tailscale set up for you.** One guided flow in the setup wizard's Phone step and in
  Settings › Phones (Connect My Phone) instead of eight steps: Luke installs Tailscale after your press (winget on
  Windows, Homebrew on a Mac; on Linux he shows the two commands to type), opens its sign-in in your browser, opens the
  one Tailscale page where secure addresses are switched on and notices when they are, then shares himself with your
  phones on your own Tailscale network after your press (never the internet, and never over something else already
  shared there). Each step ticks itself off; it ends in the pairing code, with the App Store and Google Play links for
  Tailscale on the phone. Say "Luke, connect my phone" and he opens it and tells you the next step as each one is done.
  The phone's pairing page now says what to do the first time.
- **The phone says where a permission can be given.** For a session in Luke's window the line now says you can allow
  it in Sessions on the phone; "Allow it at the PC" is kept for sessions in a window of their own.

### Fixes and safety

- **Your answer reaches the question you saw.** An answer from a card, Alerts, the phone or your voice goes only to the
  question or permission prompt that was in front of you. If the project asks something else by then, nothing is sent or
  pressed, Luke says so once, and what you typed is kept. A reply that couldn't be delivered says so instead of "Answered".
- **A no is a no.** "Cancel", "never mind", "ok wait", "ok skip it" and "not now" are taken at once, on the PC and on the
  phone; "yes, but make it six" is not a plain yes; "no, tell Kestrel Forge to run the tests" drops the question and does
  the rest. "Don't allow that" never presses Yes.
- **Fewer questions.** A question you didn't answer ends after two minutes, or once you have moved on, with one quiet
  line; Luke no longer brings it up again. He asks before switching away mode off or dropping what he is waiting to do only
  if you didn't ask for it yourself. Permission cards show the whole command.
- **Your profile goes only to Claude**, and only with "Share my profile with Claude" on. If you had sharing on with
  OpenAI, Gemini or another service on the internet, they no longer get it, from the PC or from the phone.
- **Nothing goes elsewhere without your say.** Luke never switches to the browser's speech service by himself; when the
  microphone is missing or in use he says so and tries again when it is back. If his settings file is damaged he keeps a
  copy and nobody answers until you choose a model again (before, he went back to Claude). Checking a key for another
  service no longer changes who answers. The "if" of a chained instruction is checked only while Claude answers for Luke.
- **Away mode tells the truth.** It catches risky commands however they are written, stops fewer harmless ones, and says
  plainly when its check isn't installed in Claude Code, with an Install button only while it is missing.
- **"When X finishes, tell Y…" waits for the finish.** It no longer goes off while X is only waiting for your permission,
  it acts on the very project you meant, and work whose window closed is reported as stopped, not finished.
- **Zoom.** From 67 to 200 percent the message box, Settings' Done and the setup buttons stay on screen, and with a
  session open the side panel makes way for it until you ask for it.
- **Setup and updates.** When Continue can't go on, the reason is beside the button. Reset to Defaults also resets the zoom
  and puts the safer switches back. A failed update no longer holds back the next one. Starting Luke twice no longer
  leaves two of him running.
- **Safer project folders and reports.** A project folder's own git settings can't start a program when Luke looks at the
  project, passwords typed in front of a command stay out of the record, and Copy Diagnostics keeps only Luke's own
  wording, versions and counts.
- **The doctor runs on Linux again.** Without `notify-send` installed it stopped with an error instead of its report.
- **If you go back to 1.3.0** (Roll Back), calendars added with a link stay empty there until you update again or paste
  the link again, because 1.3.1 keeps the link in the credential store.
- **Luke picks himself up.** If part of him stops on its own (listening for "Luke, wake up", the reminders and timed
  instructions, his link to the sessions in his window, the phone connection, the model on this PC, or a Kokoro voice),
  he starts it again by himself, waiting longer between tries if it keeps stopping. Your sessions are never restarted
  to do it. While a Kokoro voice is being reloaded, the standard voice speaks at once.
- **Luke's window runs only his own scripts.** His pages now tell the browser to run nothing but Luke's own files and
  the exact scripts built into each page: if anything he shows ever carried a script into the page, the browser would
  refuse to run it. The pop-out session window and the old looks work as before.
- **What he read can ask for one thing only.** A reply built on your email, calendar, notes or a connected service
  still asks about one thing, and that now holds for settings too: it can ask to change one setting, never a list, and
  the question says it came from what he read.
- **A full day in the Record is readable.** Once the list was longer than the side panel, its rows were squeezed to one
  height and longer lines ran over the ones below, in Actions and in Sent out. Each row now keeps its own height.
- **Several Luke windows can load at once.** When many requests came in the same moment, Windows could turn some away and
  a page was slow to load or missed something. They now wait their turn.
- **Remove buttons keep their names.** A screen reader hears "Remove D:\Projects" on the ✕ beside a place in Settings ›
  Phones › Where new projects go, as it was meant to, instead of the button's tooltip, which a moment after the list
  appeared had replaced it.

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
