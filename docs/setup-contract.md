# First-run setup, model providers and the installer: the contract (2026-12-18)

Two parts are built in parallel against this file: **server + installer** (Python, `install.bat`) and **page**
(the wizard and Settings > Model). Neither changes the other's files; both follow this.

## Providers

| id | What | How Luke talks to it |
|---|---|---|
| `claude_code` | The user's Claude account (Pro/Max) through Claude Code's own sign-in | `claude -p` as today (`luke_claude.py`); sign-in via `claude auth login` (opens the browser), status via `claude auth status`. Never read or copy the stored login. |
| `anthropic_api` | An Anthropic API key (pay as you go) | `claude -p` as today, with the stored key passed as `ANTHROPIC_API_KEY` in that process's environment only (today `luke_claude._env()` strips it; for this provider it is set from secure storage). The key is created by the user at console.anthropic.com/settings/keys; Luke opens that page, takes the pasted key, checks it (`GET https://api.anthropic.com/v1/models` with `x-api-key`, `anthropic-version: 2023-06-01`), stores it. |
| `local` | A GGUF model run by llama.cpp's `llama-server` on this PC | The existing local path (`MODES`, `model server` on 8080 with `luke_model.key`, `/v1/chat/completions` relay), generalised: any downloaded GGUF in `models/`, not only FAST/DEEP. `CLAUDE_ONLY` becomes "provider is not local". |

### More providers (added 2026-12-18, the user's request)

Other models replace Luke's *brain* (understanding, deciding, answering); the sessions he manages stay Claude Code
sessions. Each is offered only in the ways its maker's current terms allow (checked from the official docs/terms at
build time and cited in CLAUDE.md); where a subscription sign-in through the maker's own CLI is not clearly allowed,
only the API key is offered.

| id | What | How |
|---|---|---|
| `openai_api` | OpenAI API key | OpenAI's Chat Completions/Responses API, streaming, model list from `GET /v1/models`; key from platform.openai.com/api-keys. |
| `openai_codex` | ChatGPT plan through OpenAI's own Codex CLI | `codex exec` non-interactive with no tools, like `claude -p` (only if OpenAI's terms allow a ChatGPT plan to power another app through the official CLI). |
| `gemini_api` | Google AI Studio key | Gemini API (`generativelanguage.googleapis.com`), streaming; key from aistudio.google.com/apikey. |
| `gemini_cli` | Google account through Google's own Gemini CLI | `gemini -p` non-interactive (only if Google's terms allow). |
| `openai_compatible` | Any OpenAI-compatible server: OpenRouter (key), Ollama or LM Studio on this PC (no key), a custom base URL | `/v1/chat/completions` against the base URL; models from `/v1/models` (Ollama: `/api/tags`). |

All of them answer the page through the same `/v1/chat/completions` streaming shape `claude_relay` uses, and keep
Luke's rules: no tools, the action lines (`[[do: …]]`) parsed by the page and server as today, the profile withheld
unless shared. Keys in the OS credential store like the Anthropic key.

### A folder of models

Local provider, "Use models from a folder": `POST /setup/local/scan {path}` (a folder the user picks; refused for system
folders like `luke_files.too_broad`) -> `{ok, models:[{path, name, size_gb, format, quant?, params?, fits}]}`: every
`*.gguf` found (recursively, at most 4 levels, symlinks not followed), plus Ollama's store when the folder is one
(its manifests name the GGUF blobs), with what can be read from the GGUF header (architecture, parameter count,
quantisation) and whether it fits this GPU/RAM. `POST /setup/provider {provider:"local", local_path}` uses one in place
(no copy). The page gets a folder picker (a text field with the OS's common model folders suggested, since a browser
cannot open a native folder dialog for a server path) and the list to choose from.

**Secrets** (API key, Hugging Face token): OS credential store via the `keyring` package (Windows Credential Manager,
macOS Keychain, Secret Service), service name `LUKE`; fallback a file in `interface/` restricted to this user
(`luke_platform.restrict`). Never logged, never sent to the page (the page only ever sees `key_set: true`).

**Chosen provider and model**: `interface/luke_prefs.json` (`luke_prefs.py`): `provider`, `local_model` (a model id
from the list below); the page keeps `claudeModel`/`claudeEffort` as today.

## Routes (on 8750; page routes: `luke_term.check` — loopback, Luke's Origin, the per-start `X-Luke-Key`; POST JSON)

- `GET /setup/state` -> `{done, provider, steps:{profile, model, mic, phone}, hardware:{os, ram_gb, gpu:{name, vram_gb}|null},
  claude_code:{installed, signed_in, plan}, anthropic_api:{key_set}, huggingface:{token_set, user},
  local:{server:{installed, build}, models:[{id, repo, file, size_gb, ready, downloading}], recommended:[{id, repo, file,
  size_gb, min_vram_gb, note}]}}`. `done` is true once `POST /setup/done` was called, or for an existing install
  (a profile with a name and a working provider at the server's first start).
- `POST /setup/provider {provider, local_model?}` -> `{ok, error?}` (switches at once; the page then reloads its config).
- `POST /setup/claude/login` -> starts `claude auth login` (a visible window or the browser it opens), `{ok}`; the page
  polls `/setup/state` until `claude_code.signed_in`.
- `POST /setup/claude/install` -> installs Claude Code with Anthropic's official installer for the OS when missing,
  `{ok, job}`; progress via `GET /setup/job?id=`.
- `POST /setup/anthropic/key {key}` -> `{ok, error?}` (checked, then stored); `POST /setup/anthropic/forget`.
- `POST /setup/hf/token {token}` -> `{ok, user, error?}` (checked with `huggingface_hub` `whoami`, stored);
  `POST /setup/hf/forget`.
- `POST /setup/local/download {repo, file}` -> `{ok, job}`; `GET /setup/job?id=` -> `{state: running|done|error, done_bytes,
  total_bytes, error?}`. Only `*.gguf` files; downloaded into `models/`; the HF token is used when set (gated models).
- `POST /setup/local/server` -> downloads llama.cpp's `llama-server` for this OS/GPU (official GitHub release,
  checksum-checked like setup.py's models) when missing, `{ok, job}`.
- `POST /setup/done` -> `{ok}`; `POST /setup/reset` (Settings > "Run setup again") -> `{ok}`.

## The wizard (page)

Shown on the first start (`/setup/state.done` false), full window, one step at a time, Back/Continue, every step but
the first skippable, never shown again once done (Settings > Model has "Run setup again"):
1. **Hello** — Luke introduces himself; your name; how to greet you (the onboarding of 2026-12-18, as a form, plus voice).
2. **Model** — three cards: *Your Claude account* (recommended; install Claude Code if missing, then Sign In -> the
   browser; shows "Signed in, Max plan" when done), *An API key* (Open the key page -> paste -> checked), *A local model*
   (hardware shown; recommended models that fit the GPU; or "Any Hugging Face model" with a repo + file field; optional
   Hugging Face sign-in by token for gated models; Download with progress; the local server downloaded too).
3. **Microphone** — a short level check and one test phrase (optional; "Tune to my voice" stays in Settings).
4. **Phone** — Pair a Phone (optional).
5. **Done** — a one-line summary of the choices.

## Settings > Model (page; replaces the "Claude" section)

A provider picker (the three above), then only what applies: Claude account / API key -> Claude model, reasoning,
share profile, the sign-in or key status with Sign Out / Forget Key; local -> the model in use (downloaded list,
Download Another…), temperature, reply length ceiling, the server status. Voice: "use my Claude account", "switch to the
local model" through `SET_REG` (`provider`, a select).

## The installer

`install.bat` at the repo root (and `install.sh` for Linux/macOS doing the same with the platform's tools): checks and,
with a clear line each, installs what is missing — Python 3.11 (winget on Windows), Claude Code (Anthropic's official
installer) — then runs `interface/setup.py` (environment, libraries, speech models), creates the desktop shortcut,
starts Luke and opens his window, where the wizard takes over. Re-running it is safe. It never installs anything
without saying what and why; it stops with a plain message when something fails.
