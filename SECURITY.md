# Security

LUKE is a voice-controlled assistant that can send messages to Claude Code sessions, press keys on their permission
prompts and write permission rules. That deserves a plain statement of what it protects, what it does not, and how to
report a problem.

## Reporting a vulnerability

Please use GitHub's **private vulnerability reporting** on this repository (Security → Report a vulnerability). Do not
open a public issue for anything that could let someone else act through Luke. Expect an answer within a week; this is
a small project with one maintainer.

## What is protected, and how

| Threat | Protection |
|---|---|
| **Another machine on the network** | Every listener is on 127.0.0.1 only (8750 page, 8751 session host, 8755 phone API). The phone API is reached only through the user's own tailnet with `tailscale serve`; requests through `tailscale funnel` (the public internet) are refused. |
| **A web page in your browser** | Every route on 8750 refuses a Host other than 127.0.0.1 / localhost, an Origin other than Luke's own, and a browser request whose `Sec-Fetch-Site` is anything but `same-origin` or `none` (so another site's `<img>`, form or no-cors fetch is refused). The routes that act on sessions, the brain, setup and phones (`/term/*`, `/brain/*`, `/setup/*`, `/phonelink/*`) also need a key that changes on every start and is handed only to a same-origin request. Older page routes (`/board`, `/briefing`, `/memory`, `/session_send`, …) rely on the Host, Origin and Sec-Fetch-Site checks. Every answer carries `X-Frame-Options: DENY` and `Content-Security-Policy: frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'none'`, so no page can show Luke in a frame. The phone API accepts browsers only from its own origin, with a bearer token (no cookies, so no cross-site request can act). DNS rebinding arrives with the wrong Host and Origin. |
| **Another program on this PC** | The session host needs a secret readable only by this Windows/POSIX user; session events (`/session_event`) and the channel program (`/channel/poll`) each need a key readable only by this user, and are refused when no key is in force. These files are made private before anything is written into them; if their rights cannot be set, the key is not used. A program running as the same user can still read those files: Luke does not defend against your own account being compromised. `doctor.py` warns when other users of the PC may change Luke's folder (they could then run code as you). |
| **A lost or stolen phone** | Pairing is a 6-digit, single-use, 5-minute code with lockout; tokens are stored hashed and removed from Settings → Phones. The Android app can require the phone's own lock; answers from notifications need the phone unlocked. |
| **Someone else talking (TV, another person)** | Requests need his name or the talk key; a "yes" said over his own voice never confirms anything; on new installs he asks before sending, opening or pressing anything ("Hands-free" turns that off). Speaker verification is not built. |
| **Text inside a project steering him** | Session output, file contents and transcripts are shown to Claude as data (a session's report on the phone is fenced and marked as not instructions). Turns the page worded itself run no actions. An action Claude chooses that presses a prompt's key, closes or stops a session, writes a permission rule or arms a chained instruction is carried out without a question only when the user's own words that turn name the project, and a message (a tell, on the PC and the phone, or a chained tell) only when most of its words are his; otherwise he is asked once. The page checks this, and the server checks it again (`luke_brain.ask_first`, the phone's `_act`). Nothing is ever typed into a session for the model, the phone or a chained instruction if it begins with `!` (Claude Code's shell mode) or a `/command`, and control characters are removed from typed text. This lowers prompt-injection risk but cannot remove it: a model can be persuaded by text it reads, and words the user did say can be reused. Keep Hands-free off if you open untrusted repositories. |
| **An email, event or note steering him** | Connections (1.2.2) are read only: IMAP mailboxes are opened with EXAMINE and messages fetched with BODY.PEEK (nothing is marked read, moved or deleted), calendars are fetched over https (plain http only to this PC), notes folders follow the file-reading rules, and an MCP server's tool is offered only when it declares `readOnlyHint` or the user marks it. Everything they return reaches the model fenced as data, never instructions; any action in a reply that used a connection asks first on the PC, and on the phone such a reply can never write a memory. Claude's look-ups run through Luke's own MCP server in a `claude -p` with no built-in tools and no user hooks, plugins or skills (`--tools "" --setting-sources project --strict-mcp-config`). Connection passwords are kept in the credential store (`luke_secrets`), never in `luke_connections.json`. An MCP server you add runs as you, with whatever it can reach: add only ones you trust. |
| **Over-broad permission rules** | Always-allow rules are offered only after three approvals of the same narrow shape, written only for an open offer or when the user says "always allow" himself, never for compound commands, shells, interpreters, deletes, pushes, publishing, installs, builds or `make`/`go run`/`cargo run`, and never into a settings file that git tracks. Away mode adds a guard hook that sends risky commands to a prompt. |
| **Files** | File reading is limited to folders the user allowed; secret files (`.env*`, keys, credentials) and folders (`.ssh`, `.claude`, `.git`, …) are never read. |
| **A tampered or forged update** | Since 1.1.2 every release's `manifest.json` is signed (Ed25519, `manifest.json.sig`) with a key that never leaves the maintainer's PC; the updater carries the public key (`luke_update.SIGNING_KEYS`, checked by the standard-library `luke_sign.py`) and refuses an unsigned or wrongly signed release, then checks the package against the manifest's SHA-256 and size. Download addresses must be the repository's own release assets, redirects only to GitHub's download hosts, and the zip is unpacked with nothing landing outside its folder. The one-line installers check the SHA-256 but not the signature (they come from the same repository). A git checkout is fast-forwarded to the release tag from its own origin. |
| **Credentials** | Luke never reads, copies or stores the Claude login; it runs the official `claude` CLI. Firebase and VAPID keys stay in git-ignored files restricted to this user. |

## Not protected

- A compromised user account on the PC (everything Luke has, that account has).
- A model that follows instructions planted in text it is shown (see above).
- Anyone with the unlocked phone that is paired.
- Speech recognition errors: a misheard instruction can be carried out when Hands-free is on.
- Scripts inside Luke's own page: it is one built file with inline scripts, so its Content-Security-Policy does not yet
  restrict `script-src` (future work: move the inline head script out and add a nonce or hashes).

## Logs and data

Logs, the turn record, notes, paired phones and voice-check recordings live in git-ignored files under `interface/`.
The phone log records routes, sizes and outcomes, never tokens, codes, message text or recordings.
