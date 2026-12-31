# LUKE

**LUKE** (*Local Unified Knowledge Executive*) is a voice assistant that runs on your PC and works alongside your
[Claude Code](https://code.claude.com/docs) sessions. You say what you want done and he passes it to the right
session. When a session asks a question or wants permission, he tells you and takes your answer by voice, in his
window or from your phone. When the work is finished, he says what happened. Speech recognition and his voice run on
your PC; the thinking is done by the model you choose.

- *"Luke, tell Kestrel Forge to rerun the migration tests."* The message goes to that project's session, which is
  reopened with its history if it was closed.
- *"Is there anything I need to do for Heron Yard?"* A short spoken answer, or he asks the session and reads back its
  reply.
- *"Give Heron Yard permission, whatever it's asking for."* He answers its permission prompt.

![LUKE's window in dark mode: the conversation with live cards above the message box (a permission request from Kestrel Forge with Allow, Deny and Open; a question from Heron Yard), the Kestrel Forge session in a terminal tab showing the same permission prompt as a card, the Work in progress list with Needs you, Permission, Done, Idle and Running rows, and the This PC bar along the bottom](docs/screenshots/main-dark.png)

<sub>Made-up projects and stand-in data. More in [Screenshots](#screenshots).</sub>

## Features

- **Voice, kept on your PC.** Speech recognition (NVIDIA Parakeet), a wake phrase ("Luke, wake up"), hold-to-talk and
  natural voices (Kokoro, Piper) all run locally. The recogniser is primed with your project names. The microphone is
  optional: typing works the same way.
- **Claude Code sessions inside Luke.** Sessions run as real terminals in a pane of his window, one tab each, and keep
  running when Luke restarts. He reopens a project's own conversation with its history rather than starting afresh.
- **Live cards for what needs you.** A permission prompt or a question from Claude shows as a card above the message
  box (Allow / Deny, the question's own options, or Yes / No / Reply) and in the session's tab. Answer with a click, by
  voice ("give Heron Yard permission") or from your phone. He reads the screen again before pressing anything.
- **A project board.** Work in progress lists every project with a session: what it is for, what it is doing, and
  whether it needs you, is running, done or stalled. "Brief me" gives a short spoken summary.
- **Instructions in your own words.** The model sees your projects and what every session's screen shows, and decides
  what to do: "tell it to proceed", "stop Heron Yard", "what did it say?". By default he asks once before sending,
  opening or pressing anything; Settings › General › **Hands-free: act without asking** turns those questions off
  (he still asks when he is unsure which project you mean, or when the words were said over his voice).
- **Chained instructions and rules.** "When Kestrel Forge finishes, tell Heron Yard to pull its changes" waits for that
  and acts once. After you allow the same narrow command three times in a project he offers once to make it an
  always-allow rule for that project. **Away mode** makes risky commands (force pushes, recursive deletes, publishing)
  in every session wait for your answer. Its check is a small Claude Code hook you add once, with Settings › Advanced ›
  **Check This PC** or `python interface/doctor.py --fix` (Linux and macOS: `python3`); without it, away mode stops
  nothing. It knows a list of risky commands and is not a sandbox: a script that deletes files, say, still runs.
- **Today and a spoken brief.** One view of your next event (with a countdown), today's calendar and its clashes, the
  mail that matters (senders and subjects, never bodies), your list, projects that need you and finished results.
  "Brief me", or a morning and evening brief at times you choose; every number and time in it is checked against the
  facts worked out on your PC.
- **Wrap up the day, and pick up where you left off.** "Luke, wrap up" lists commits you haven't pushed, sessions still
  working, anything waiting on you, unsaved work and what's left on your list, then asks for your top three for
  tomorrow; the morning brief opens with them. The day's first brief starts with what happened since you left. At most
  once a day a quiet **Look after** card points out commits unpushed for days, changes left uncommitted or a nearly
  full disk.
- **Tasks and reminders.** "Remind me at five to call the garage", "add milk to my list", "every weekday at 8:30 …".
  Reminders are cards with Done and Snooze, said aloud except in quiet hours or a calendar event, and sent to your phone.
  One request can hold up to six things ("add milk, eggs and bread", "tell Heron Yard and Kestrel Forge to run the
  tests"): each is checked on its own, anything that needs your yes is asked as one list, and he says what was done.
- **Scheduled work and workbench jobs.** "Every night at 2 run the tests in Heron Yard" starts a session at that time,
  asking before every change. "Make a budget from my bank statements" works on copies in a folder of its own; nothing
  goes back until you have seen every file it would write.
- **One record.** What Luke did (with your words and Undo) and everything that left your PC (which service, why, which
  items, never the content). Any connection can be set to never leave this PC.
- **A phone app over Tailscale.** A web app (iPhone and Android) and an Android app: talk to Luke, see the live cards
  and the board, read and type into sessions, answer prompts, get notifications, and start a new task, even in a new
  project folder it makes for you; Today, reminders and "Continue on PC" hand-off. Pairing is a QR code or six digits.
  Nothing is opened to the internet.
- **Your choice of model.** Your Claude account through Claude Code's own sign-in, an Anthropic, OpenAI or Gemini API
  key, OpenRouter, Ollama, LM Studio, or a GGUF model running on your PC.
- **Connections, read only.** Your email (IMAP), calendar (iCal link or CalDAV), notes folders and MCP servers, so
  "what's on tomorrow?" or "any emails from Dan?" are answered from your own data. With a model on your PC, nothing
  Luke reads leaves it. Settings › Connections, or say "add my calendar" or "connect my email": type your address
  and the mail server fills itself; paste a calendar's private link and it is checked at once and kept in your
  credential store. Hosted services (Notion, Linear, Sentry and others) connect with one button and their own sign-in
  page in your browser; Luke offers his model only their read-only tools. Microsoft and Google accounts sign in the
  same way once a sign-in app is set up (`docs/oauth-setup.md`); Luke then reads only who sent what and your
  calendar's event titles, never a message itself.
- **Automatic memory.** With a Claude provider he notes lasting facts from your own words ("Dan reviews the layouts")
  and shows each as a quiet "Noted: …" line with Undo. "Remember that …" and "forget …" work too; Settings › Memory
  lists everything and has the "Learn automatically" switch.
- **Automatic updates.** New releases are downloaded, checked and installed while you are not using him, with a
  one-click roll back.

## Talking to Luke

- **Type** in the message box, or **speak**: click the microphone for hands-free listening and start with his name
  ("Luke, …"), or hold **Right Ctrl** (or F9) while his window is in front. On Windows, **Ctrl+Alt+Space** talks to him
  from anywhere and **Ctrl+Alt+L** brings his window up or tucks it away.
- **"Luke, go to sleep"** closes his window; **"Luke, wake up"** brings it back (the only phrase he listens for while
  asleep; it can be switched off in Settings › Listening).
- Talking over him makes him stop and listen. **Ctrl+K** opens a list of everything he can do.
- Settings › Listening › **Tune to my voice** measures your voice and room and suggests listening settings.

The [user guide](interface/README.md) has the details.

## Screenshots

| | |
|---|---|
| ![LUKE's window in light mode: the same conversation, permission card, session tab and Work in progress list](docs/screenshots/main-light.png) | ![The Settings sheet with its sidebar and the search box: "learn" finds the Learn automatically switch and what he has learned](docs/screenshots/settings.png) |
| Light appearance (Settings › General › Appearance) | Settings, with search |
| ![The first-run setup wizard's Model step: your Claude account recommended and signed in, then Claude with an API key, ChatGPT, Gemini, OpenRouter, a model on this PC, and Ollama or LM Studio, each with its cost](docs/screenshots/setup-model.png) | ![The phone web app: the Luke tab with a permission card and a question card above the conversation, and the Projects tab with Kestrel Forge's question open and Yes, No and Reply buttons](docs/screenshots/phone.png) |
| First-run setup: choosing who does Luke's thinking | The phone web app: the Luke tab and Projects |

<sub>All made with made-up projects and stand-in data by `eval/demo/shoot_readme.py`.</sub>

## Requirements

- **Windows 11 or 10** is the main platform. **Linux** (x86_64) and **macOS** (Apple silicon) are supported, with
  these limits: no global hotkeys or desktop shortcut, sessions open only inside Luke's own window, and macOS has not
  yet been tried on a real Mac (CI runs the offline tests there).
- **Python 3.11.** The installer offers to install it for you (winget on Windows, Homebrew on macOS, apt or dnf on Linux).
- **Claude Code**, which runs the sessions Luke manages. The installer offers to install it with Anthropic's official
  installer, and the first-run setup signs you in.
- A few gigabytes of disk for the program and speech models (the models are about 1.2 GB), more for a local model.
  A graphics card is not needed: speech runs on the processor.
- Optional: a microphone; [Tailscale](https://tailscale.com) on the PC and phone for the phone app.

## Install

**One line.** It downloads the newest release, checks it against the SHA-256 published with it, unpacks it and runs
the installer. The installer asks before it installs anything outside Luke's folder.

```powershell
# Windows (PowerShell). Installs into %LOCALAPPDATA%\LUKE
irm https://raw.githubusercontent.com/ssage19/luke-assistant/main/install.ps1 | iex
```

```sh
# Linux and macOS. Installs into ~/.local/share/luke
curl -fsSL https://raw.githubusercontent.com/ssage19/luke-assistant/main/install.sh | bash
```

Options: another folder with `$env:LUKE_DIR="<folder>"` before the line (Windows) or `| bash -s -- --dir <folder>`;
a git clone instead of the package with `LUKE_GIT=1` / `--git`; a preview that changes nothing with
`LUKE_DRY_RUN=1` / `--dry-run`.

**From a clone.**

```powershell
git clone https://github.com/ssage19/luke-assistant.git luke
luke\install.bat                 # add --dry-run to see the plan first
```

```sh
git clone https://github.com/ssage19/luke-assistant.git luke
./luke/install.sh                # add --dry-run to see the plan first
```

The installer checks for Python 3.11 and Claude Code, runs `interface/setup.py` (a Python environment with pinned
packages, and the speech models, each file checked against a recorded checksum), adds a desktop shortcut on Windows,
then starts Luke and opens his window. Running it again is safe.

**Starting and stopping later.** Windows: the Luke shortcut, or `interface\luke.ps1`; stop with
`interface\stop_luke.ps1`. Linux and macOS: `interface/luke.sh` (`start`, `stop`, `status`). Both call
`interface/luke_ctl.py`, which finds Luke's own processes by port and never stops other programs. His window is
`http://127.0.0.1:8750`.

## First run

A setup wizard opens the first time:

1. **Hello.** How he should address you.
2. **Model.** Who answers for him (see below). He recommends one for your PC and helps you install, sign in or add a key.
3. **Microphone.** A short test of your microphone and of what the recogniser hears. You can skip it.
4. **Phone.** Pair a phone with a six-digit code or a QR code. You can skip it.
5. **Done.** A summary, and Luke greets you.

Settings › Model › Run Setup Again opens it later. Until you have set up a phone, a calendar, email and phone
notifications, Today shows a **Getting set up** card with one button for each; **Hide** puts it away.

## Choosing a model

The model you choose answers for Luke himself. The sessions he manages are always Claude Code sessions, on the Claude
account or key that Claude Code uses.

| Provider | Cost | Where your words go |
|---|---|---|
| Your Claude account (through Claude Code's sign-in) | Your Claude Pro or Max plan; counts against its usage limits | Anthropic |
| Anthropic API key | Pay per use | Anthropic |
| OpenAI API key | Pay per use | OpenAI |
| Gemini API key | Pay per use | Google |
| OpenRouter | Pay per use | OpenRouter and the model's provider |
| Ollama or LM Studio on this PC | Free | Stays on this PC |
| A GGUF model on this PC (llama.cpp) | Free; needs disk space and ideally a graphics card | Stays on this PC |

Luke never reads or copies your Claude login: with the Claude account he runs the unmodified `claude` program.
API keys are kept in your system's credential store (Windows Credential Manager, macOS Keychain, the Secret Service on
Linux) and never shown or logged. Using a ChatGPT plan through Codex CLI or a Google account through Gemini CLI is not
offered, because their makers' terms do not clearly allow another application to use them.

## Phone

The easy way: say "Luke, connect my phone", or press **Connect My Phone** in Settings › Phones (it is also the setup
wizard's Phone step). Luke installs Tailscale after your press, opens its sign-in, opens the one page where secure
addresses are switched on, shares himself on your own Tailscale network after your press, and ends at the pairing
code. Each step ticks itself off and he tells you the next one. By hand:

1. Install [Tailscale](https://tailscale.com/download) on the PC and the phone and sign in to the same account.
2. In the Tailscale admin console, under DNS, turn on **MagicDNS** and **HTTPS certificates**.
3. On the PC, with Luke running: `tailscale serve --bg --https=443 http://127.0.0.1:8755`
   (never `tailscale funnel`, which would publish it to the internet; Luke refuses requests that come that way).
4. In Luke, Settings › Phones › **Pair a Phone**. Scan the QR code with the phone's camera to open the web app, or type
   the six digits. On iPhone, add the web app to the home screen to get notifications.
5. Optional: to start new projects from the phone, add a parent folder (such as `D:\Projects`) under Settings › Phones ›
   **Where new projects go**. The phone's New Task can then browse its folders, make a new one (with `git init`, and a
   private GitHub repo if the GitHub CLI `gh` is signed in on the PC) and start a session there. It sees folder names
   only, and nothing outside the folders you add.

The Android app is attached to each [release](https://github.com/ssage19/luke-assistant/releases) as an APK. Details,
including Android push notifications, are in [interface/README.md](interface/README.md#phone) and
[android/README.md](android/README.md).

## Updates

Luke checks his GitHub releases every six hours. When a new one is out he downloads it, checks its SHA-256 and the release's
signature (a key that never leaves the maintainer's PC), and installs it once he has not been used for five minutes. Your profile, settings, memories, keys and models are never
touched, and anything that fails is put back. Settings › Updates has **Check Now**, **What's New**, **Roll Back** and
the **Update automatically** switch (on by default). A git clone is fast-forwarded to the release tag only when it has
no changes of its own.

## Uninstall

Run `uninstall.bat` (Windows) or `./uninstall.sh` in Luke's folder; add `--dry-run` to see each step first. It stops
Luke, removes what he added outside his folder (his Claude Code hooks, shortcuts and PowerShell profile block), moves
your data to a dated "LUKE backup" folder in your home folder unless you choose to delete it (`--delete-data`), and
removes the program. In a git clone it keeps your source tree.

## Troubleshooting

- `python interface/doctor.py` (Linux and macOS: `python3`) checks everything Luke depends on and prints the fix for
  anything wrong. `--verify` also re-checks the model files. `--fix` (or Settings › Advanced › **Check This PC**) offers
  the fixes it can make safely, each only after you say yes.
- Settings › Advanced › **Copy Diagnostics** (or `python interface/doctor.py --report`) gives a report for a
  [bug report](https://github.com/ssage19/luke-assistant/issues/new/choose). It keeps Luke's own wording, versions and
  counts. Of his log it gives only which part of him wrote a line and the kind of error; what the line says, and the
  names, folders and addresses in it, are left out. Read it before you post it, and don't attach the log itself: it can
  name your projects.
- Security problems: please report them privately, as [SECURITY.md](SECURITY.md) describes.

## Privacy

Stays on your PC:
- Your voice, while Luke's own speech recognition is in use (it is unless you change it). Audio is transcribed locally
  and not saved, apart from recordings you make yourself in Settings › Listening › Tune to my voice.
- Your profile, notes, memories, settings, paired phones, logs and the record of turns, all in files that git ignores.
- Everything, when you choose Ollama, LM Studio or a local GGUF model for Luke (the Claude Code sessions he manages still
  talk to Anthropic, as they always do). That includes what he reads from your connections (email, calendar, notes).

Leaves your PC:
- What you say to Luke and the context he builds (project names, their status, what session screens show) go to the
  provider you chose. Your profile goes only to Claude (your Claude account or an Anthropic key), and only if you
  turn on "Share my profile with Claude"; OpenAI, Gemini and other services on the internet never get it. With a cloud
  provider, the emails, events or notes Luke reads for a request go with that request.
- Your voice, only if you choose the browser's speech service in Settings › Listening. That service belongs to the
  browser's maker and gets the sound itself. When Luke's own speech recognition can't start he says so and doesn't listen.
- With a Claude provider: short project summaries for the board, the session's report when a chained instruction has an
  "if" to check and, when "Learn automatically" is on, your own recent words for finding things to remember (Claude
  Haiku, on your Claude account or key).
- The phone talks to Luke only through your own tailnet. The web app's notifications pass through your phone's push
  service (Apple, Google, Mozilla or Microsoft), encrypted for that phone; the Android app's go through a Firebase
  project of your own, if you set one up. With "Notifications show no text" in Settings › Phones a push carries only
  its kind.
- Update checks ask `api.github.com` for the latest release.

Every listener is on 127.0.0.1. [SECURITY.md](SECURITY.md) lists what is checked and what is not protected.

## Development

- **Layout.** `interface/` is the server and the page, `interface/phone_web/` the web phone app, `android/` the Android
  app, `tests/run.py` the test list, `eval/` the suites and benches beside the change each was written for.
  [ARCHITECTURE.md](ARCHITECTURE.md) explains how the parts fit together.
- **The page** is built from `interface/ui/src` (`page.html`, `css/*.css`, `js/*.js`, joined in name order). Never edit
  `interface/ui/index.html` by hand:
  ```sh
  python interface/ui/build_page.py           # writes ui/index.html
  python interface/ui/build_page.py --check   # fails if index.html is out of date
  ```
- **Tests.**
  ```sh
  python tests/run.py           # offline suites: no running Luke, no Claude, no browser
  python tests/run.py --all     # also the live suites (a running Luke, real Claude, Playwright)
  python tests/run.py --list    # what each suite covers and needs
  ```
  CI runs the offline suites on Windows, Linux and macOS, plus `ruff check interface tests`, and the Android unit tests when the app changes.
- [CONTRIBUTING.md](CONTRIBUTING.md) has the conventions; [docs/design.md](docs/design.md) is the design language.

## License

[MIT](LICENSE). Third-party parts keep their own licences; see [NOTICE.md](NOTICE.md).

LUKE is an independent project, not affiliated with or endorsed by Anthropic, OpenAI or Google.
