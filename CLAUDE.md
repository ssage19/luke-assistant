# LUKE

A voice assistant ("Local Unified Knowledge Executive") that runs on the user's PC and manages their Claude Code
sessions: it passes instructions to the right session, turns permission prompts and questions into cards, keeps a
project board, and has a phone app over Tailscale. Speech in and out runs locally; Luke's own replies come from the
provider chosen in the setup wizard (Claude through Claude Code, an API key, OpenRouter, Ollama, LM Studio or a local
GGUF model). User documentation: `README.md` and `interface/README.md`; how the parts fit: `ARCHITECTURE.md`; security
model: `SECURITY.md`. Read them before changing behaviour.

## Layout

- `interface/` — the server and everything it serves.
  - `luke_server.py` (127.0.0.1:8750): the page, speech, board, briefings, notes, file reading, the relay to the model,
    session messages. Split modules (`luke_speak`, `luke_hear`, `luke_transcripts`, `luke_folders`, `luke_channels`,
    `luke_launch`) re-export every name they took and read what stayed behind through `SRV.x` at call time. Never
    rebind a module global with `global` in one of them.
  - `luke_brain.py` + `system_prompt.md`: what the model is shown each turn and the actions it may take
    (`[[do: verb | args]]` lines, carried out by the page and the server).
  - `luke_claude.py` (Claude via `claude -p`), `luke_providers.py` (the API providers), `luke_setup.py` (the wizard's
    routes), `luke_secrets.py` (keys in the OS credential store).
  - `luke_host.py` (127.0.0.1:8751, the session host: pseudo-terminals that survive server restarts), `luke_term.py`
    (the server's side), `luke_screen.py` (reads a session's screen into a state).
  - `luke_phone*.py`, `luke_remote.py`, `luke_webpush.py` (the phone API on 127.0.0.1:8755), `phone_web/` (the web
    phone app, no build step).
  - `luke_events.py` + `luke_hook.py` (session events from Claude Code hooks), `luke_rules.py` (always-allow rules),
    `luke_triggers.py` (chained instructions), `luke_learn.py` (automatic memory), `luke_update.py` (updates),
    `luke_uninstall.py`, `doctor.py` (health report), `setup.py` (environment and speech models), `luke_ctl.py`
    (start, stop, status by port), `luke_platform.py` (everything that differs between Windows, Linux and macOS).
  - `ui/src/` — the page's source; `ui/index.html` is generated.
- `android/` — the Android app (Kotlin, Compose); `android/API.md` is the phone API contract.
- `tests/run.py` — the list of kept-current suites. The suites themselves live in `eval/<change>/` beside the change
  they were written for.
- `docs/` — `design.md` (the design language), `setup-contract.md` (wizard and providers).
- `scripts/release.py` — builds a release (VERSION must match CHANGELOG.md's newest entry).

## Running

- Start: `interface\luke.ps1` (Windows, with a console) or `interface/luke.sh` (Linux, macOS); both call
  `python interface/luke_ctl.py start|stop|restart|status`. Stop: `interface\stop_luke.ps1` or `interface/luke.sh stop`.
- Never stop processes by name: other programs and Claude Code sessions share the machine. `luke_ctl.py` stops only
  what holds Luke's ports, and leaves the session host running so sessions survive.
- The server runs without a console on Windows: any console program it launches needs `CREATE_NO_WINDOW`
  (`luke_platform.NO_WINDOW`), or a window flashes.
- An open Luke window reloads itself when `ui/index.html` changes.

## The page

Edit files in `interface/ui/src` (`page.html`, `css/NN-*.css`, `js/NN-*.js`), then run
`python interface/ui/build_page.py` (`--check` fails when `index.html` is stale). Never edit `ui/index.html` by hand.
The JS files share one scope and are joined in name order; keep the number prefixes, `99-init.js` stays last, and the
narrow-layout CSS (`11-layout.css`) must come after the files it overrides.

## Tests

- `python tests/run.py` — offline suites (no running Luke, no Claude, no browser). `--all` adds the live ones (a
  running Luke, real Claude, Playwright with Edge); `--list` says what each needs; words filter by name.
- `LUKE_PY` / `LUKE_BROWSER_PY` choose the interpreters (default: `interface/server-venv` / `python`).
- `LUKE_PAGE_FILE=<path to index.html>` makes the browser suites load that page as Luke's root document (use it to
  test a worktree's page against a running Luke).
- A behaviour change needs a test that fails without it. Add new suites to `SUITES` in `tests/run.py`.
- Verify page changes in a real browser (Playwright) with spoken replies off, by calling the page's own functions
  (`send`, `handleHeard`). Tests use synthesized voices and scratch projects only.
- `ruff check interface tests` must pass (`ruff.toml`; one-line statements such as `if x: return y` are allowed).
- `eval/brain_build/bench.py` runs the prompt through real Claude on recorded cases: run it after changing
  `system_prompt.md` or the actions.

## Rules Luke is built on

- **He does not invent.** Folders, files, sessions and machine readings are checked by the server and handed to the
  model as verified text. A made-up answer is a bug to fix at the source, not with prompt wording.
- **The model has no tools.** File reading (allowed folders only, read-only), notes, briefings, settings and messages
  to sessions are done by the page and the server, after checking each action.
- **Messages to sessions are the user's words.** An action that sends, opens, presses a prompt key, ends a session,
  writes a rule or arms a chained instruction runs without a question only when the user's own words that turn name
  the project (and, for a message, most of its words are theirs); otherwise Luke asks once. The page checks this and
  the server checks it again (`luke_brain.ask_first`). Turns the page worded itself run no actions. A "yes" said over
  Luke's own voice never confirms anything. New installs ask before sending; Hands-free turns that off.
- **Prompts are pressed only when read with certainty**, and the screen is read again before each key press.
- **Never use a Claude subscription token directly.** Luke holds no Claude credentials and never reads Claude Code's
  stored login. For the Claude account it starts the unmodified `claude` program (`-p`, no tools, no MCP servers, safe
  mode, an empty working folder). Copying the subscription's token or calling the API with it is not allowed by
  Anthropic's terms; do not build that. Codex CLI and Gemini CLI sign-ins are not offered for the same reason.
- **Small models take prompt wording literally.** Put structure in the data handed to the model, not in instructions.
- **Every listener is on 127.0.0.1.** Page routes check Host, Origin and `Sec-Fetch-Site`; session, brain, setup and
  phone-link routes also need the per-start page key. Keep it that way for new routes (see `SECURITY.md`).

## Conventions

- Edit files with the editor tools or a script file, not shell heredocs: heredocs lose backslashes, which corrupts
  regexes and Windows paths.
- Keep personal data out of tracked files: no real names, e-mail addresses, user folders, machine or tailnet names,
  phone serials, or real project names. Tests, benches and examples use made-up projects (The Anchored, Yarrow Panel,
  Heron Yard, Kestrel Forge, Wren Mill).
- Everything Luke learns or keeps (profile, `interface/*.json`, keys, logs, voice-check recordings, `host/`, `phone/`)
  is git-ignored. Check `git status` before committing.
- Plain, clear English in user-facing text; sentence case for status words, title case for buttons. Follow
  `docs/design.md` for anything visual.
- A user-visible change gets a line in `CHANGELOG.md` under the next version.
