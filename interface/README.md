# LUKE user guide

How Luke behaves, in more detail than the [main README](../README.md). Paths are relative to the LUKE folder (the
folder you installed him into). Project names here (Heron Yard, Kestrel Forge, Yarrow Panel) are examples.

## Starting, stopping, waking

- **Windows.** The installer adds a Luke shortcut to the Desktop and Start menu, and starts his server when you sign
  in (no window, nothing loaded). **Ctrl+Alt+L** brings his window up from anywhere and tucks it away again.
  `interface\luke.ps1` starts him by hand with a console you can watch; `interface\stop_luke.ps1` stops him.
  `interface\install_desktop.ps1 -Remove` removes the shortcuts.
- **Linux and macOS.** `interface/luke.sh` starts him in the background and opens his page (as an app window when
  Chrome, Chromium, Edge or Brave is installed); `interface/luke.sh stop` and `interface/luke.sh status`. There is no
  sign-in start, shortcut or global hotkey: open `http://127.0.0.1:8750`.
- Both use `interface/luke_ctl.py start|stop|restart|status`, which stops only the programs that hold Luke's ports.
  The session host (the program that owns the session terminals) keeps running, so your sessions survive a restart.
- **"Luke, go to sleep"** closes his window. **"Luke, wake up"** brings it back: while the window is closed the
  microphone is opened only for short utterances, examined on this PC, and only that phrase does anything. Switch it
  off in Settings › Listening and the microphone stays closed while the window is.

## Talking to him

- Turn the microphone on (the big button by the message box) and start with his name: "Luke, …". Or hold
  **Right Ctrl** (or F9; Settings › Listening) while his window is in front, or **Ctrl+Alt+Space** anywhere (Windows).
  Typing in the box works the same way.
- Talking over him makes him stop and listen. A short word ("wait") only quietens him; "carry on" resumes.
- **Ctrl+K** opens a list of everything he can do: go to a session, open a project, a new session, focus, what
  happened today, changed files, presets, settings.
- Each sentence goes to the model with a picture of your work: your projects, what every session's screen shows, and
  any question of his still waiting. That is how "tell it to proceed", "deny that" or a misheard project name still
  work. When a phrase only sounds like a project ("the hair on yard"), the model is told, and decides from the
  sentence whether you meant it.
- "It" and "that session" mean the project in focus: the one you last named, sent to, or switched to. It lapses after
  fifteen minutes.

## First-run setup and choosing a model

The setup wizard opens the first time (Settings › Model › Run Setup Again opens it later): your name, the model, a
microphone test, a phone, done. Each step says why it asks; every step after the first can be skipped.

The model answers for Luke himself. The sessions he manages are always Claude Code sessions.

| Choice | What you need | Where your words go |
|---|---|---|
| Claude account | Claude Code signed in with a Pro or Max plan (the wizard installs it and opens the sign-in) | Anthropic |
| Anthropic API key | Claude Code and a key from the Anthropic Console (pay per use) | Anthropic |
| OpenAI or Gemini API key | A key from OpenAI or Google AI Studio | OpenAI / Google |
| OpenRouter, or any OpenAI-compatible server | An OpenRouter key, or the server's address | OpenRouter and the model's provider, or that server |
| Ollama or LM Studio | The program running on this PC | Stays on this PC |
| A model on this PC | A GGUF model and llama.cpp's `llama-server`, both downloaded by the wizard | Stays on this PC |

- **Keys** are checked with the provider before they are kept, stored in your system's credential store (or a file only
  your user can read when there is none), sent only to their own provider, and never shown or logged.
- **The Claude account** is used by running the unmodified `claude` program for each reply, with no tools, in an
  empty folder. Luke never reads or copies your Claude login. Replies count against your plan's limits.
- **Local models.** The wizard lists recommended models that fit your graphics card, any GGUF file on Hugging Face, or
  a folder of your own (Ollama's store included); it downloads `llama-server` for your system and checks every
  download's SHA-256. The model loads when his window opens and is released ten minutes after the last one closes.
- **Not offered:** a ChatGPT plan through Codex CLI and a Google account through Gemini CLI. OpenAI recommends API
  keys for programmatic use of Codex, and Google's terms call using Gemini CLI's sign-in from third-party software a
  violation; neither clearly allows another application to use them.
- **Your profile** (`My Assistant Profile.md`: how to address you, your work) is read before every reply. Off
  this PC it goes only to Claude (your Claude account or an Anthropic key), and only when Settings › Model › "Share my
  profile with Claude" is on. Otherwise, and always with OpenAI, Gemini or another service, only the form of address
  goes.
- **A settings file he can't read** is set aside as a copy beside it, and nobody answers until you choose a model
  again in Settings › Model: Luke does not guess, because the guess could send your words somewhere you had not chosen.

## Sessions inside Luke

Claude Code sessions run in a pane beside the conversation, one tab each. It is Claude Code's own screen: type in a
tab and it goes straight to that session.

- **Opening one.** Click a project on the board, say "go to Heron Yard", or "tell Heron Yard …" when it is not open.
  Luke reopens the project's own conversation by its id, with everything it knew. A new conversation is started only
  when you ask for one ("start a new session in Heron Yard") or there is none. If that conversation is already open in
  a window Luke cannot reach, he asks before opening a copy beside it, and never opens the same conversation twice.
- **Prompts as cards.** A permission prompt, a question from Claude or a folder-trust check shows as a card with exactly
  what it wants to run and every option on the screen. Click one or answer by voice. Luke reads the screen again
  before pressing anything, and never answers a prompt he cannot read with certainty.
- **Presets.** Per project: model, effort, permission mode and an optional starting prompt, used every time Luke opens
  a session there (the project's row, PRESET, or Ctrl+K).
- **They keep running.** The terminals belong to the session host (`luke_host.py`, 127.0.0.1:8751). Restarting Luke's
  server or reloading the page ends nothing. If the session host itself ends, its sessions end too; each tab then
  offers to reopen its conversation.
- **The pane** can be widened, folded to a rail, or popped out into its own window; a one-line summary above the
  terminal says what the session is doing ("Working · … · nothing needs you"). Closing a tab ends that session with
  `/exit`; the conversation is kept.
- **When his window is not in front**, a project that needs you gives one quiet system notification, and his title and
  icon show how many need you.

## Messages to sessions

- "Tell Kestrel Forge to rerun the migration tests." The message goes to the session open in that project, is queued
  until a busy session is free, or opens the project's conversation first. When the session answers, Luke says what
  it said in a line or two; "what did it say?" gets the longer version.
- **He asks first by default.** New installs read the message back ("To Kestrel Forge: … Send it?") and wait for a yes,
  and ask before opening a session or pressing a prompt. Settings › General › **Hands-free** turns those questions off
  ("Luke, take charge" does too). Even then he asks when the words were said over his voice, when it is not clear
  which project you mean, or when the model worded a message that is mostly not yours.
- **Settings by asking.** "Talk a bit faster", "keep quiet from 10 pm", "leave my work calendar out of the brief", or
  several at once ("shorter replies, the light theme and quiet from 10"): done at once with one line and one Undo.
  Anything that makes him less careful (quiet hours off or shorter, hands-free, waking the PC, a new workbench folder,
  stopping automatic updates…) is read back first, as one list with that part marked, and waits for your yes.
- **An answer goes only to the conversation that asked**, never to another session in the same folder.
- A "yes" said over his own voice never confirms anything (a TV, another person, or the end of his own question heard
  back). Say it when he is quiet, or with his name.
- "No, wait, cancel" calls back a message that has not gone yet.
- **Long instructions:** "take this down for Heron Yard" starts dictation; pauses do not end it, "scratch that" removes
  the last part, "that's it" ends it.

## The board and live cards

- **Work in progress** lists your projects: NEEDS YOU, PERMISSION, RUNNING, DONE, STALLED. Open a row for its purpose,
  activity (sessions, turns, messages, commits), changed files and diffs (only in folders you allowed him to read),
  and its preset. A DONE row has ✕, and **Clear Done** hides them all; a row comes back when the project moves again.
- **Live cards** above the message box show what needs you right now, one card per project: a permission prompt with
  Allow / Deny, a question with its options or Yes / No / Reply, a usage-limit notice, a finished run. A card changes
  in place and, when the thing is over, leaves one quiet line in the conversation ("Heron Yard — allowed 1:42 PM").
- **"Brief me"** gives a short spoken summary of what happened while you were away: what waits on you, what finished,
  what is still running.
- Session updates in the conversation are kept quiet: three or more in a row fold into "n updates from your sessions".

## Your day

- **Getting set up.** Until each is done, Today shows a card with Phone · Calendar · Email · Phone notifications, each
  with one button that takes you there. **Hide** puts it away; Settings › General brings it back.
- **Setting things up by asking.** "Luke, connect my phone" (or "set up Luke on my phone") opens the Connect My Phone
  steps; "add my calendar" and "connect my email" open Settings › Connections ready to fill in. Luke says the next step
  in one short line as each one is done: the mail server found from your address, the pasted calendar link read, the
  connection saved. Nothing is saved until you press **Save & Test**. A pasted calendar link is kept in your system's
  credential store, like a password, and never shown again; when you edit that calendar, leave the field empty to keep it.
- **Since you left.** The day's first brief opens with what happened while you were away: which projects finished or
  stopped partway (and when), the last thing you had asked each of them, and what a chained instruction did for you.
  Today shows it as its own section. It is said once, and worked out on this PC.
- **Wrap up.** "Luke, wrap up" (or "I'm done for today") lists commits you haven't pushed, sessions still working,
  anything waiting on you, unsaved work and what's left on your list, then asks "What are your top three for
  tomorrow?". Your answer becomes three tasks for tomorrow morning, each with Undo, and the morning brief opens with
  them. Say something else instead and nothing is kept. "…and go to sleep" puts Luke to sleep afterwards.
- **Look after.** At most once a day a quiet card names a project with commits unpushed for two days or more, changes
  left uncommitted since yesterday or earlier, or a disk over 90% full. The same lines are in Today and the phone's
  Today. Everything is read on this PC, read only; Settings › General switches the card off.

## Reading files, memory and names

- **Files.** "Read the README in Yarrow Panel." The first time a folder comes up he asks; once allowed he may read
  plain-text files there, read-only. Never: `.env` files, keys, certificates, anything named like passwords, secrets
  or tokens, or anything under `.ssh`, `.git`, `.claude` and similar. Allowed folders are listed in Settings ›
  Advanced.
- **Memory.** With Settings › Memory › **Learn automatically** on (the default, with a Claude provider), Luke looks at
  your own recent words when you pause for a few minutes and keeps the few lasting facts in them ("Dan reviews the
  layouts"), each shown as a quiet "Noted: …" line with Undo. Guesses, passwords, keys, card or account numbers
  are never kept. "Remember that …" and "forget …" work at any time. Everything is listed under Settings › Memory with
  ✕ to forget it.
- **Your names for projects.** "When I say the API I mean Kestrel Forge" is kept, and the recogniser favours your
  project names and those words.

## Rules, chained instructions, away mode

- **Always allow.** After you approve the same narrow command three times in a project ("npm test", "git status"),
  Luke offers once to make it a rule, written into that project's `.claude/settings.local.json`. Never for compound
  commands, shells, interpreters, deletes, pushes, publishing, installs or builds, and never into a settings file git
  tracks. Rules he added are listed in Settings › Memory with ✕ to remove them.
- **Chained instructions.** "When Kestrel Forge finishes, tell Heron Yard to pull its changes." · "If the tests fail,
  let me know." Luke watches for a session finishing, needing you or stopping, checks an "if" against its report, acts
  once, and tells you. They survive a restart and are dropped after twelve hours. Only Claude checks an "if": while
  another model answers for Luke, the report goes nowhere, he does nothing and tells you to have a look.
- **Away mode** (Settings › General, the phone, or "turn on away mode"): risky commands in every Claude Code session
  (force pushes, hard resets, recursive deletes, publishing, dropping a database, running a script straight from the
  internet) stop at a permission prompt that reaches your phone. It is a list of known commands, not a sandbox: a script
  that deletes, or a delete made some other way, still runs. The check is a Claude Code hook that is not installed for
  you: Settings › Advanced › Check This PC or `python interface/doctor.py --fix` puts it in, and so does
  `py interface\install_away_guard.py` (Linux and macOS: `python3 interface/install_away_guard.py`; `--remove` takes it
  out). Until then away mode stops nothing, and Luke says so. With away mode off the hook does nothing. An orange "Away"
  button in the header turns it off.

## Sessions started outside Luke

- **Session events.** `interface/install_session_events.py` (Windows also `install_session_events.ps1`) adds entries
  to `~/.claude/settings.json` so every Claude Code session on the PC reports to Luke when it starts, takes a message,
  waits for permission, finishes or stops. The board shows it at once. The hook (`luke_hook.py`) sends only the
  session id, event name, folder, tool name and, for a permission request, the program's or file's name; never your
  prompt, the reply, a command line or file contents. It needs a key only your user can read. Each install or removal
  backs up the settings file; `--remove` (`-Remove`) takes out Luke's entries and nothing else; `--what-if` shows the
  change.
- **Linking terminals you start yourself** (optional, needs Node.js): on Windows `interface\install_autolink.ps1` adds
  a block to your PowerShell profile so `claude` sessions you start there can receive Luke's messages
  (`$env:LUKE_NO_LINK = 1` skips it once, `-Remove` takes it out); on Linux and macOS, source
  `interface/channel/luke_autolink.sh` in your shell's rc file. These use Claude Code's research-preview channels,
  which show a "Loading development channels" warning on every start.

## Tune to my voice

Settings › Listening › **Tune to my voice**: about two minutes of reading short lines aloud, then a few quiet seconds
and one line while he talks. Luke measures your voice, your room and your pauses, replays every listening setting over
the recordings, and suggests changes in plain sentences. Nothing changes until you press **Use These**, and **Undo**
puts back what you had. The recordings stay in `interface/voice_check/` and never leave the PC.

## Phone

Two clients talk to Luke over your own [Tailscale](https://tailscale.com) network:

- **The web app** at `https://<your PC>.<your tailnet>.ts.net/phone/app/`, for iPhone and Android, served by Luke
  himself. Its notifications use Web Push and need no extra setup (on iPhone, add it to the home screen first; iOS
  16.4 or later).
- **The Android app** (an APK attached to each release, or built from `android/`).

From the phone you can talk to Luke (typed or hold-to-talk; your recording is transcribed on the PC), see the live
cards and the board, open a session and type into it, answer its prompts, stop it, switch away mode, and get
notifications for what needs you. The Android app can also end a session, show changed files and diffs, send a photo or
file to a session, start a new task, and wake the PC. A message to a project that is not open opens
it on the PC first.

**Set up once**

The easy way: say "Luke, connect my phone", or press **Connect My Phone** in Settings › Phones (it is also the setup
wizard's Phone step). Luke walks through the steps below and checks each one himself: he installs Tailscale after your
press (winget on Windows, Homebrew on a Mac; on Linux he shows the commands to type, including the one-time
`sudo tailscale set --operator=$USER`), opens its sign-in, opens Tailscale's DNS page for HTTPS and notices when it is
on, and runs the `tailscale serve` command below after your press. He never runs `tailscale funnel`, and never replaces
something else you already share on port 443. By hand:

1. Install Tailscale on the PC and the phone and sign in to the same account.
2. In the Tailscale admin console › DNS, turn on **MagicDNS** and **HTTPS certificates**.
3. On the PC, with Luke running: `tailscale serve --bg --https=443 http://127.0.0.1:8755`.
   `tailscale serve status` shows the address; `tailscale serve --https=443 off` removes it. Never use
   `tailscale funnel`, which publishes to the internet; Luke refuses requests that arrive that way.
4. In Luke, Settings › Phones › **Pair a Phone**. Scan the QR code with the phone's camera (it opens the web app with
   the code filled in), or type the six digits into either app. A code works once, for five minutes.
5. Android push notifications (optional) need a Firebase project of your own: see
   [android/README.md](../android/README.md). Without it the Android app checks while open and every 15 minutes.

Settings › Phones lists paired phones with Remove (cut off at once), and whether notifications show the line or no
text. The phone's log records routes, sizes and outcomes, never tokens, codes, what was said or recordings.

## Settings

Sections: General (appearance, Hands-free, Ask before sending, away mode), Voice, Listening (microphone, wake by voice,
talk key, Tune to my voice), Model (provider, model, reasoning, profile sharing, local model), Connections, Phones, Memory, Updates,
Advanced (allowed folders, the system prompt, Copy Diagnostics, reset). Every row has a one-line note; the search box
at the top finds a setting by its name, options or note. Many settings can also be changed by voice ("speak faster",
"use the light appearance"); anything that loosens safety is read back first.

## Updates, removing him, diagnostics

- **Updates** install themselves when he has been idle for five minutes (Settings › Updates: Check Now, What's New,
  Roll Back, Update automatically). Never touched: your profile, `interface/*.json` and keys, logs, voice-check
  recordings, models and the Python environment. Command line: `python interface/luke_update.py status|check`.
- **Uninstall:** `uninstall.bat` / `./uninstall.sh` in the LUKE folder (`--dry-run`, `--delete-data`, `--yes`).
- **Health:** `python interface/doctor.py` (`--verify`, `--json`, `--report`). Settings › Advanced › Copy Diagnostics
  copies the `--report` version, which keeps only Luke's own wording, versions and counts: names, folders, addresses and
  what his log lines say are left out. Don't post the log itself; it can name your projects. `--fix` and Settings ›
  Advanced › Check This PC offer the fixes it can make safely (a stuck model server, missing session hooks, away mode's
  check, the model on this PC not running; `--fix` also an old copy of Luke holding his port), each after a yes.

## Files

| Path | What it is |
|---|---|
| `My Assistant Profile.md` | Your profile (git-ignored) |
| `interface/luke_server.py` | The server on 127.0.0.1:8750 |
| `interface/luke_host.py`, `host/` | The session host and its secret, log and list of open sessions |
| `interface/luke_phone*.py`, `phone_web/` | The phone API (127.0.0.1:8755) and the web app |
| `interface/system_prompt.md` | Luke's character and rules (editable in Settings › Advanced) |
| `interface/ui/src/`, `ui/index.html` | The page's source and the page built from it |
| `interface/voice/` | Speech models: Parakeet (hearing), Whisper base.en (wake phrase), Kokoro and Piper voices |
| `interface/luke_say_names.json` | Optional: how names are spoken (`{"as written": "as said"}`) |
| `interface/*.json` | Settings, memories, allowed folders, presets, paired phones, rules (all git-ignored) |
| `interface/logs/` | Server log, the turn record (`turns.jsonl`), phone log, update log |
| `interface/update/` | Staged releases and backups for roll back |
| `interface/server-venv/` | Luke's Python environment (made by `setup.py`) |
| `models/`, `tools/llama.cpp/` | Local models and `llama-server`, when you use them |

Luke works out where he is from his own location; after moving the folder on Windows, run
`interface\install_desktop.ps1` once to repoint the shortcuts.
