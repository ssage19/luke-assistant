"""Docs for LUKE on the phone: CLAUDE.md, interface/README.md, android/README.md, android/API.md. Run once."""
from pathlib import Path


def edit(path, fn):
    p = Path(path)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = fn(raw.replace("\r\n", "\n"))
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", path)


def once(s, old, new):
    assert s.count(old) == 1, (old[:60], s.count(old))
    return s.replace(old, new)


SETUP = """1. **PC: Tailscale.** Install Tailscale for Windows (tailscale.com/download) and sign in.
2. **Phone: Tailscale.** Install Tailscale from the Play Store, sign in with the same account, switch it on.
3. **Admin console** (login.tailscale.com/admin) > DNS: **MagicDNS** on, then **Enable HTTPS** (certificates).
4. **PC, once** (PowerShell; Luke must be running):
   `tailscale serve --bg --https=443 http://127.0.0.1:8755`
   `tailscale serve status` shows the address, `https://<pc-name>.<tailnet>.ts.net`. It stays set across restarts;
   `tailscale serve --https=443 off` removes it. Never `tailscale funnel` (that is the public internet).
5. **Install the app:** copy `D:\\LUKE\\android\\LUKE-debug.apk` to the phone and open it (allow "Install unknown apps"
   for whatever you opened it with), or with USB debugging: `adb install -r D:\\LUKE\\android\\LUKE-debug.apk`.
6. **Pair:** Luke's Settings > Phones > **PAIR A PHONE** shows six digits for five minutes. In the app enter the
   address from step 4 and the code, press PAIR. Settings > Phones then lists the phone with REMOVE.
7. **Push (optional):** Firebase project + `android\\app\\google-services.json` + rebuild the app; then the service
   account key saved as `D:\\LUKE\\interface\\phone\\firebase-service-account.json` and Luke restarted (android\\README.md,
   "Firebase push", has every click). Without it the app checks while open and every 15 minutes."""

CLAUDE = """
## LUKE on the phone: the server side (2026-12-15)
Files: `interface\\luke_phone.py` (new), `luke_server.py` (import, `/phonelink/*` dispatch, `/phone/*` 404 on 8750, `phone` in
`/stats`, `luke_phone.start()` in `main()`), `ui\\index.html` (Settings > Phones and the conversation hooks), the app's
`push\\LukeMessagingService.kt` + `notify\\PollWorker.kt` (ping pushes). Build, tests, screenshots, backups:
`eval\\phone_build\\` (`patch_server.py`, `patch_page.py` = always rebuilt from `backups\\index.html.before-phone` with
`page_block_phone.js`, `install` copies it; `patch_docs.py`; `tests\\`; `shots\\`; `backups\\` incl. pip freeze before/after and
JSON hashes). The contract is `android\\API.md`; where this section and it differ, this section says why.
- **Listener.** A `ThreadingHTTPServer` thread on `127.0.0.1:8755` (`LUKE_PHONE_PORT`; `LUKE_NO_PHONE=1` switches it off),
  never any other address; published only with `tailscale serve --bg --https=443 http://127.0.0.1:8755` (the user runs
  it; nothing here runs tailscale). Serves `/phone/...` only (404 empty for anything else), refuses a non-loopback peer,
  any `Origin` or `Sec-Fetch-Site` header (403), chunked bodies; 8 KB JSON, 1 MB / 30 s voice; HTTP/1.1, no-store.
  On 8750 `/phone/*` answers 404. The emulator reaches it as `http://10.0.2.2:8755` (loopback on the PC).
- **Devices** in `interface\\luke_phone.json` (new; restricted to this Windows user with icacls on creation): sha256 of the
  token, device id, name, app version, created, last_seen (written at most once a minute), FCM token, prefs; plus
  `settings.push_content` ("full" default | "ping") and `told` (event keys already announced, 7 days). Pairing code: 6
  digits from `secrets`, 5 minutes, single use, one at a time, destroyed after 5 wrong tries; 10 tries / 10 min per peer.
- **Page routes** `/phonelink/state|feed` (GET), `/phonelink/code|cancel|remove|settings|lines|page` (POST): `luke_term.check`
  (loopback, Luke's Host/Origin, same-origin fetch, the per-launch `X-Luke-Key`), JSON only. Settings > Phones
  (`#phoneSet`): PAIR A PHONE, the code with a countdown and CANCEL, "Paired: <name>", the list with REMOVE (asks once),
  the push-content select.
- **The conversation reaches the server** by the page posting what it shows: `saveHistory()` calls `phoneLines()`, which
  posts history entries newer than the page's start and not from the phone, only while a phone is paired. A reply
  built from a file or a project look is marked `fx` in `send()` and goes in as one fixed line ("(a reply about files —
  open Luke on the PC to see it)"). Chosen over server-side recording because the page is where file text, local
  commands and spoken-only lines are told apart. The server adds what it knows itself: phone turns, sends, and board
  events. The feed is in memory only (500 items) and is dropped when the last phone is removed; lost on restart.
  The page pulls phone items (`/stats.phone.seq` -> `/phonelink/feed`) and shows them marked "from your phone" / "to your
  phone"; they go into its history (`ph:1`, so the model sees them) and are never spoken or acted on.
- **Chat turns** (`/phone/chat`, `/phone/voice`): built on the server, not the page: persona = `system_prompt.md` +
  notes, the profile only by the page's own rule (Claude mode and "share" off: only the form of address; the page posts
  its share/voice/rate/Claude model/effort/length to `/phonelink/page`), a live context from the board (labels, purpose,
  standing, questions, linked names; no paths), a phone note (no files, modes, sleep, notes or sessions from here; a
  tell is reviewed on the phone), the last 14 feed lines as history. Claude via `luke_claude.reply` (Claude is brought
  up if asleep: nothing loads); a local model only if it is already loaded; never loads one. Every `[[do: …]]` is
  stripped; a tell becomes the `offer` (project matched by name to one board row); any other verb adds "That has to be
  done at the PC." Nothing is sent or started. One turn per device at a time; kept 10 minutes. Voice: 16 kHz mono
  16-bit WAV checked, `transcribe()` in memory, never written. Speak: `synth_wav` with the page's voice and rate.
- **Board** (`board_rows`): `luke_projects.board()` (cached 2 s) cut to the contract's fields, `folder` = last name only.
  `can_send` = `target_of(row)`: no `wait`; exactly one live channel whose cwd is the row's folder (`_same_folder`);
  if the row's conversation id and the channel's are both known they must agree; a hosted session (`host:<id>`) must be
  at its input box (`prompt` -> permission_wait, `working` -> `not_ready`, a code the contract did not list).
- **Send**: prepare re-resolves the target, checks `ask_id` (any change -> `stale`), stores `{device, project, channel id,
  text, t}` under a 24-hex `c_` id; send consumes it on the first attempt, then checks age (120 s), device, byte-identical
  text, the same single channel, no wait; delivers through `session_send(channel id, text)` (channels wait for the ack;
  hosted ones are typed in). `sent` goes to the feed and the PC page.
- **Push**: `_watch` looks at the board when `luke_events` or the host's seq moves, or every 8 s, only while a phone is
  paired. Events once per key (`perm:<id>:<ask_id>` for a confirmed permission wait, `win:` for a form in its window,
  `ny:<id>:<ask_id>`, `fin:<finished.id>` for runs of 3 minutes or more, `st:` stalled with a reason = feed only); what is
  already old when first seen (15 min; finished 5 min) is kept quiet. `luke` push: a page line while no window is in
  use (12 s), not when it repeats a project just pushed, pref off by default. FCM HTTP v1 (`fcm.googleapis.com/v1/
  projects/<id>/messages:send`, scope `firebase.messaging`) with an RS256 JWT exchanged at the key's `token_uri`
  (only `oauth2.googleapis.com` accepted), via `cryptography` (installed into server-venv for this, 51.0.1). Data-only,
  `high` for needs_you/permission, ttl 3600 s. "ping": `{kind, seq, ping:"1"}` only (collapse key `luke`); the app then
  runs `PollWorker.ping` (fetch the feed, show what is new). `UNREGISTERED`/404 clears that phone's token. Only when
  `interface\\phone\\firebase-service-account.json` exists (or `LUKE_FCM_KEY`); the key is re-read when it changes.
- **Log** `logs\\phone.log`: device id, method, route, status, bytes in/out, ms; pairing events, revocations, sends (name,
  characters, result), pushes (kind, project name, status, last 6 of the token). Never tokens, codes, text, recordings.
- **Tests.** `tests\\t_phone_unit.py` 96/96 (the module against a stand-in server on port 18755 with a temp device file:
  the mock's contract checks adapted, can_send for every case, prepare/send mismatch/used/expired/other device/changed
  target, permission and hosted prompts refused, two channels refused, chat runs no action and keeps the profile back,
  redaction, long poll, events once only, push body full/ping, JWT signature checked with the key's public half,
  UNREGISTERED clears, lockout, rate limits, revoke, log content, not reachable on the LAN addresses).
  `tests\\t_live.py` 29/29 through the running Luke (+9 with `--session`: a scratch hosted session in
  `eval\\phone_build\\scratch\\Lark Field`, prepare, mismatch refused, send, reused id refused, message in its transcript).
  `test_mock.py` itself cannot run against real data (it sends to the mock's ids); its checks are section 1 of the unit test.
  Emulator (Medium_Phone_API_36.1, headless, `tests\\emu.py`, screenshots `shots\\`): paired with a code from the real
  Settings > Phones, the real board, a real Claude reply, "Tell Lark Field to …" -> offer -> REVIEW -> SEND -> delivered,
  the session answered "emulator"; a PC turn appeared on the phone; a real Write permission prompt showed as PERMISSION,
  read only, with one feed line; unpaired; `luke_phone.json` has no devices. Protected JSON files byte-identical.
- **Not tested.** Real Tailscale (serve, MagicDNS, HTTPS), real Firebase (no project or key exists), a physical phone,
  the phone's microphone (the voice route was fed a synthesized WAV), the app's ping path on a device.
- **Setup for the user:**
""" + SETUP + "\n"


def claude_md(s):
    return s.rstrip("\n") + "\n" + CLAUDE


README = """
## LUKE on your phone (2026-12-15)

The Android app in `D:\\LUKE\\android` talks to Luke over your own Tailscale network. From the phone you can talk to him
(typed or held-to-talk; your recording is transcribed here), read the board and the conversation, hear his replies in
his own voice, and answer a session: Luke shows exactly what will be sent and to which project, and nothing goes until
you press SEND (the confirmation lasts two minutes and works once). The phone can never allow a permission, open or
resume a session, read files, change the mode or put him to sleep; asked to, he says it has to be done at the PC.
What you say on the phone appears in his window here, marked "from your phone", and his lines here appear on the phone
(a reply about a file shows only "(a reply about files — open Luke on the PC to see it)").

**Set up once**

""" + SETUP + """

**Settings > Phones** lists paired phones with REMOVE (the phone is cut off at once) and how notifications carry
text: "show the line" (default; the project name and question pass through Google) or "show no text" (the push
only says something happened; the phone fetches the line from Luke over Tailscale).

Files: `luke_phone.py` (the phone's API on `127.0.0.1:8755`, nothing else listens), `luke_phone.json` (paired phones:
a fingerprint of each key, never the key), `phone\\firebase-service-account.json` (only if you set up push; keep it
private), `logs\\phone.log` (requests, never what was said).
"""


def readme(s):
    return once(s, "\n## Layout of the LUKE folder\n", README + "\n## Layout of the LUKE folder\n")


ANDROID_SERVER = """## The server side (built 2026-12-15)

Luke's server now has it: `interface\\luke_phone.py` listens on `127.0.0.1:8755` and serves only `/phone/…` as in
[API.md](API.md). Settings > Phones on the PC makes the pairing code and lists paired phones with REMOVE. Push goes
through Firebase HTTP v1 once the service-account key is in place (B above); Luke's Settings > Phones also chooses
whether the push carries the line ("full", default) or nothing but a nudge ("ping"; the app then fetches the line
from Luke). On the emulator use `http://10.0.2.2:8755` (plain http is for testing only).

## Exact steps

""" + SETUP + "\n"


def android_readme(s):
    i = s.index("## For the server (next step)")
    return s[:i] + ANDROID_SERVER


def api_md(s):
    return once(s, "An FCM `UNREGISTERED`/`NOT_FOUND` answer clears that device's token.\n",
                "An FCM `UNREGISTERED`/`NOT_FOUND` answer clears that device's token.\n\n"
                "With Luke's setting `push_content: \"ping\"` (Settings > Phones, \"show no text\") the data is only\n"
                "`{\"kind\":\"needs_you\",\"seq\":\"412\",\"ping\":\"1\"}` (collapse key `luke`); the app then fetches the feed itself and shows\n"
                "what is new. Nothing about the project passes through Google in that mode.\n"
                "Server answers the contract did not list: `409 {\"error\":\"not_ready\"}` (a session in Luke's own window that is\n"
                "busy, not at its input box), `400 {\"error\":\"bad_audio\"}`, `503 {\"error\":\"stt\"}`; every error carries `message`.\n")


edit(r"D:\LUKE\CLAUDE.md", claude_md)
edit(r"D:\LUKE\interface\README.md", readme)
edit(r"D:\LUKE\android\README.md", android_readme)
edit(r"D:\LUKE\android\API.md", api_md)
