# How LUKE fits together

One page for a newcomer. `CHANGELOG.md` lists what changed in each version; `CLAUDE.md` holds the working notes for
Claude Code sessions in this repository; `interface/README.md` describes how Luke behaves.

```
 you ── voice / typing ──▶ the page (browser, interface/ui)          phone (web app or Android) ── tailnet HTTPS ─┐
                               │  speech in: microphone → /transcribe                                              │
                               │  speech out: /speak → audio                                                       ▼
                               ▼                                                                   luke_phone*.py :8755
                       luke_server.py :8750  ◀───────────────────────────────────────────────────────────┘
                        │        │        │                      ▲
          claude -p ────┘        │        └── luke_host.py :8751 ── pseudo-terminals ── Claude Code sessions
   (the brain: one reply)        │                                   (their screens read by luke_screen.py)
                                 │
                 hooks in ~/.claude/settings.json ── luke_hook.py ── session events (/session_event)
```

## The parts

| Part | Files | What it does |
|---|---|---|
| **Page** | `interface/ui/src/` → `build_page.py` → `ui/index.html` | Everything you see and hear: the conversation, the project board, the sessions pane (xterm.js), settings, the microphone (voice activity detection in an AudioWorklet), speaking replies. Built from `page.html`, `css/NN-*.css` and `js/NN-*.js`, which share one scope. |
| **Server** | `luke_server.py` (+ `luke_speak`, `luke_hear`, `luke_transcripts`, `luke_folders`, `luke_channels`, `luke_launch`) | HTTP on 127.0.0.1:8750: the page, speech in and out, the board, briefings, notes, file reading (allowed folders only), the relay to Claude, session messages. Every route checks the Host (127.0.0.1 / localhost), that any Origin is Luke's own, and that any `Sec-Fetch-Site` is `same-origin` or `none`; every answer carries `X-Frame-Options: DENY` and `frame-ancestors 'none'`, and a page only `script-src 'self'` plus its own inline scripts' hashes (`luke_csp.py`). On top of that, the `/term/*`, `/brain/*`, `/phonelink/*` and `/setup/*` routes need a loopback client and the per-start page key; `/session_event` and `/session_exit` refuse any Origin, and `/session_event` and `/channel/poll` each need their own key file readable only by this user. The older page routes (`/board`, `/briefing`, `/memory`, `/session_send`, …) rely on the Host / Origin / Sec-Fetch-Site checks alone. |
| **Brain** | `luke_brain.py`, `system_prompt.md` | Builds what Claude is shown each turn (projects, what each session's screen shows, open questions, settings) and carries out the actions Claude writes as `[[do: verb \| args]]` lines. Claude decides; the server checks. |
| **Claude** | `luke_claude.py` | Runs the unmodified `claude` CLI in print mode (`-p`, stream JSON, no tools, an empty folder) with the user's own sign-in. Keeps one process waiting so the next reply starts fast. Never reads or stores credentials. |
| **Other providers** | `luke_providers.py`, `luke_setup.py`, `luke_secrets.py`, `luke_gguf.py` | When the user picks another model in the setup wizard: OpenAI, Gemini, OpenRouter, Ollama, LM Studio or a local GGUF model through `llama-server`, answered in the same stream shape as Claude. No tools in any request; keys live in the OS credential store and go only to their own provider. |
| **Session host** | `luke_host.py`, `luke_term.py`, `luke_screen.py` | Hosts Claude Code sessions in pseudo-terminals (ConPTY on Windows, ptyprocess elsewhere), survives server restarts, reads each screen into a state (input, working, a prompt with its options), presses keys only on the user's instruction and only on a prompt read with certainty. |
| **Session events** | `luke_hook.py`, `luke_events.py`, `install_session_events.*` | Claude Code hooks report session state (started, working, permission, stopped, ended) to the server; the hook sends almost nothing (no prompts, replies or tool input) and needs a key only this user can read. |
| **Away mode** | `luke_guard.py`, `install_away_guard.py` | A Claude Code hook that, while away mode is on, sends the risky commands on its list to a permission prompt. A list, not a sandbox. |
| **Board** | `luke_projects.py` | One row per project from transcripts and events; Haiku sums a project up in a sentence or two (only while a window is in use). |
| **Rules and instructions** | `luke_rules.py`, `luke_triggers.py` | Always-allow offers and the rules they write into a project's `.claude/settings.local.json`; chained instructions ("when X finishes, tell Y…") watched and carried out once; timed instructions and scheduled sessions ("every night at 2 run the tests in Heron Yard") and their runs. |
| **Settings** | page `luke.settings` (browser), `luke_prefs.py` (server) | What the user can change in Settings or by voice; changes that loosen safety are read back first. |
| **Phone** | `luke_phone.py` (+ `_chat`, `_push`, `_http`, `_web`), `luke_webpush.py`, `luke_remote.py`, `phone_web/`, `android/` | The phone API on 127.0.0.1:8755, published only to the user's own tailnet with `tailscale serve`. Pairing by a 6-digit code, bearer tokens stored hashed, Web Push (VAPID) or FCM. |
| **Speech** | `luke_stt.py` (Parakeet), `luke_wake.py` (Whisper wake phrase), `luke_voice.py` / `luke_say.py` (Kokoro, Piper, how text is spoken), `luke_tune.py` | All on the PC; audio is never written to disk except the user's own voice-check recordings. |
| **Memory** | `luke_learn.py` | Notes the user asked for, and lasting facts found in the user's own recent words (Claude Haiku, only with a Claude provider), each shown once with Undo. |
| **Connections** | `luke_connect.py` + `luke_connect_mail.py`, `_cal.py`, `_notes.py`, `_mcp.py` | Read-only email (IMAP, or a Microsoft or Google sign-in through `luke_oauth.py` with headers only: `luke_connect_cloud.py`), calendars (iCal/CalDAV, or the same sign-in), notes folders and MCP servers. Luke fetches what a request needs and fences it as data, or a tool-capable model looks things up itself (Claude through Luke's own MCP server). |
| **Times and quiet** | `luke_when.py`, `luke_quiet.py` | Every time Luke uses is worked out here ("at five", "every weekday at 8:30", "24 Dec"), never by the model; whether he may speak now (quiet hours, a calendar event). |
| **Tasks and reminders** | `luke_tasks.py` | The user's list and reminders (`luke_tasks.json`): due times, snooze, undo, what came due while Luke was off; fired by the one watcher thread in `luke_triggers.py`, which also runs timed instructions and scheduled runs. |
| **Today and the brief** | `luke_today.py` | The Today document (calendar, mail headers, tasks, projects, results) and the brief's facts; checks a model's wording of the brief against them (`/brain/today*`, `/phone/today`). |
| **Record** | `luke_timeline.py`, `luke_egress.py`, `luke_record.py` | The action ledger (what Luke did, with Undo) and the log of what left the PC (counts and ids only), shown in Record (`/brain/record`, `/phone/ledger`). |
| **Workbench** | `luke_workbench.py` | Jobs on copies of the user's files in `~/LUKE Workbench/<date> <name>`, a session per job, and a Copy Back that shows every write first. |
| **Setup, updates and health** | `setup.py`, `luke_update.py`, `luke_uninstall.py`, `doctor.py`, `requirements.txt`, `install.*`, `uninstall.*` | First-time setup with checksummed model downloads; updates from GitHub releases (signed manifest and SHA-256 checked, applied while idle, rolled back on any error); removal; a read-only health report, and the fixes it offers (`luke_fix.py`), each only after a yes. |

## A turn, end to end

1. The microphone's voice activity detector cuts an utterance; the page posts it to `/transcribe` (Parakeet, project names
   favoured) and shows the words.
2. The page builds the turn: Luke's persona, the live context (`/brain/context` plus its own), the conversation.
3. `/v1/chat/completions` → `claude -p` (or the chosen provider) → a stream of text; sentences are spoken as they complete.
4. Action lines are taken out of the reply and run: by the page (tell, open, go, settings…) or by the server
   (`/brain/act`: answer a prompt, end, interrupt, away, rules, instructions). Turns the page worded itself run none.
5. The turn is logged locally (`logs/turns.jsonl`) with its timing, for the friction report and the decision bench.

## Where to start reading

`interface/luke_brain.py` (what Claude sees and does), `interface/ui/src/js/19-commands.js` (how the page runs a turn and
its actions), `interface/luke_screen.py` (reading Claude Code's screen), `tests/run.py` (what is tested and how).
