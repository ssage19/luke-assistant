# LUKE phone API (`/phone/…`) — contract v1

This is what Luke's server must expose for the Android app in `android\app`. The stand-in implementation is
`mock\mock_phone.py` (Python standard library only); the app is tested against it.

## 1. Where it listens

- A **second listener**, separate from the page's `127.0.0.1:8750`, serving **only** the routes below. Anything else
  (including every route of the page: `/board`, `/session_send`, `/project_look`, `/memory`, `/access`, `/v1/...`,
  `/speak`, files, fonts) answers `404` with an empty body. The page's listener does not answer `/phone/…` at all.
- Port 8755 (8750 is the page, 8751 is `luke_host.py`, 8080 the model server). Recommended: bind it to `127.0.0.1:8755` and publish it on the tailnet only with
  `tailscale serve --bg --https=443 http://127.0.0.1:8755`. The phone then uses `https://<pc>.<tailnet>.ts.net`
  (a real certificate from Tailscale; nothing is reachable from the internet — do **not** use `tailscale funnel`).
- Alternative: bind directly to the PC's Tailscale address (`100.x.y.z:8755`) and use `http://100.x.y.z:8755` from the
  phone (the traffic is still encrypted by WireGuard). Never bind `0.0.0.0`.
- Optional extra check: refuse a connection whose peer address is not loopback (serve case) or not in
  `100.64.0.0/10` / `fd7a:115c:a1e0::/48` (direct case).
- Every response: `Content-Type: application/json; charset=utf-8` unless stated, `Cache-Control: no-store`,
  no CORS headers. A request carrying `Origin` or `Sec-Fetch-Site` (a browser) is refused `403 {"error":"origin"}`
  unless it comes from the web app's own origin (§8, since 2026-12-18); the Android app sends neither header.

## 2. Authentication

- Every route except `POST /phone/pair` and `GET /phone/hello` needs `Authorization: Bearer <token>`.
- Missing / unknown / revoked token → `401 {"error":"unpaired"}`. The app then shows the Pair screen.
- Tokens: 32 random bytes, base64url (43 chars). The server stores only `sha256(token)` with
  `{device_id, name, created, last_seen, fcm_token}` in `interface\luke_phone.json` (not in the page's files).
- Revoking (PC Settings "Phones": a list with REMOVE) deletes the entry; the next call gets `401`.

### Pairing

1. The user presses **PAIR A PHONE** in Luke's Settings on the PC. The server makes a 6-digit code (cryptographic
   random, `000000`–`999999`), valid **5 minutes**, single use, and the page shows it large with a countdown. Only one
   code exists at a time; making a new one cancels the old.
2. The phone sends `POST /phone/pair`:
   ```json
   {"code": "482913", "device_name": "Pixel 8", "app_version": "1.0"}
   ```
   → `200 {"token":"…","device_id":"d_3f9a…","server_name":"LUKE","api":1}`
   → `403 {"error":"bad_code","tries_left":4}` · `410 {"error":"no_code"}` (none active or expired) ·
   `429 {"error":"locked"}` after **5 wrong codes**: the code is destroyed and a new one must be made on the PC.
3. The PC page shows "Paired: Pixel 8" and closes the code.

**The pairing QR code (2026-12-18).** Beside the six digits the PC shows a QR code (made on the PC, nothing fetched).
When `tailscale serve status` shows the https address that proxies to this listener (or `LUKE_PHONE_ADDRESS` names it)
it holds the web app's link `https://<pc>.<tailnet>.ts.net/phone/app/#pair=NNNNNN` (opening it pairs that browser at
once; the code leaves the address bar first), and the PC can switch it to the Android app's
`luke-pair://<pc>.<tailnet>.ts.net?code=NNNNNN` (an intent filter: the app fills in the address, https for a name, and
pairs). Without the address it holds the six digits alone. The code is the same code: single use, five minutes, five
tries. The page gets the links from `POST /phonelink/code` (and `/phonelink/state` while the code is open) as
`links: {address, web, app, qr}`.

`GET /phone/hello` (no token): `{"name":"LUKE","api":1,"paired":false}`; with a valid token `"paired":true`.
The app calls it to check a base URL before asking for the code. It reveals nothing else.

`POST /phone/unpair` (token): deletes this device. `200 {"ok":true}`.

## 3. Routes

All times are Unix seconds (float allowed). All text is plain UTF-8, already clipped by the server.

### `GET /phone/board`
What the page's WORK IN PROGRESS card shows, nothing more.
```json
{"updated": 1765720000.5,
 "projects": [
  {"id": "a1b2c3d4",              // board row id (8 hex, the page's `id`)
   "name": "Yarrow Panel",
   "folder": "Yarrow Panel",        // LAST folder name only, never the full path
   "state": "needs_you",          // needs_you | running | done | stalled | idle   (board `state`)
   "wait": "",                    // "" | "permission" | "window"
   "wait_sure": false,
   "wants": "",                   // permission waits: short program name as the page shows it ("npm run build …")
   "age_s": 1920, "wait_s": 0,
   "purpose": "Checking the Yarrow Panel controller module…",
   "standing": "Both versions pass every check; four small fixes are proposed.",
   "questions": ["Do you approve the four fixes…?"],
   "ask_id": "9f2e…",              // changes when a new report asks
   "linked": true,                 // exactly the page's `linked`
   "can_send": true,               // server's verdict: exactly one linked channel in this folder AND wait == ""
   "send_note": "",                // why not, in words, when can_send is false
   "finished": {"ran_s": 840, "age_s": 60} }   // or null
 ]}
```
The app labels: `wait=="permission"` → PERMISSION (read only, "allow it at the PC"); `state=="needs_you"` → NEEDS YOU;
`running` → RUNNING; `done` → DONE; `stalled` → STALLED; `idle` → QUIET.
**Not included:** full folder paths, `sid`, `chan_id`, `chans`, transcripts, file names, commit subjects, project look,
notes, the user's profile, machine stats.

### `GET /phone/feed?since=<seq>&wait=<0..25>`
Luke's lines and session updates, newest last. `since` is the last `seq` the phone has (0 = the last 50 items).
With `wait>0` the server holds the request up to that many seconds until something new exists (long poll).
```json
{"seq": 412,
 "items": [
  {"seq": 410, "t": 1765720001, "kind": "luke",  "text": "Yarrow Panel has finished.", "turn": "t_88"},
  {"seq": 411, "t": 1765720002, "kind": "you",   "text": "What is Yarrow Panel waiting for?", "via": "phone"},
  {"seq": 412, "t": 1765720003, "kind": "event", "event": "needs_you", "project_id": "a1b2c3d4",
   "name": "Yarrow Panel", "text": "Yarrow Panel has a question: “Do you approve the four fixes?”", "ask_id": "9f2e…"}
 ]}
```
`kind`: `luke` (a line Luke said or wrote, on the PC or to the phone), `you` (what the user said or typed, `via`
`pc|phone`), `event` with `event` in `needs_you | permission | finished | stalled | sent | answered`.
Only lines the page itself displays go in the feed (Luke's replies, the needs-you lines, "X has finished", "X has answered",
"sent to X"). File contents Luke read aloud are **not** put in the feed: a reply built from `/fs_*` or `/project_look`
text goes in as `"text": "(a reply about files — open Luke on the PC to see it)"`.

### `POST /phone/chat`
```json
{"text": "What is Yarrow Panel waiting for?", "speak": false}
```
→ `202 {"turn":"t_89"}`. The server runs the turn exactly as the page would (same mode, same prompt, same verified
data), with three differences: (1) **no `[[do: …]]` action is carried out**; (2) a `tell`/answer the model proposes is
returned as an `offer` (below), never sent; (3) file reading, `ALLOW READING`, mode switch, sleep, notes are refused in
words ("do that at the PC"). The user's line and the reply are also added to the feed and the PC page's conversation.

### `GET /phone/turn?id=t_89&after=<chars>`
Polling for the reply (the app polls every 400 ms; `after` = characters already received).
```json
{"turn":"t_89","state":"thinking|writing|done|error","text":" …new characters only…","length":214,
 "error":"", "offer": null}
```
`offer`, when the model proposed a message to a session:
`{"project_id":"a1b2c3d4","name":"Yarrow Panel","text":"go ahead with option two"}` — the app shows it with a
PREPARE button that leads into the two-step send below. Turns are kept 10 minutes.

### `POST /phone/voice`
Body: `audio/wav`, 16 kHz mono 16-bit PCM, at most 30 s / 1 MB. Query: `?speak=0|1`.
→ `200 {"heard":"tell yarrow panel to go ahead","turn":"t_90"}` — transcribed on the PC with Luke's own recogniser
(`luke_stt.py`, the same name favouring and vocabulary fixes), then treated exactly like `/phone/chat`.
→ `200 {"heard":"","turn":null}` when nothing was understood. The recording is deleted after transcription and
never written to `voice_check` or any training set.

### `GET /phone/speak?turn=t_89`
→ `200 audio/wav` of the finished reply in Luke's current voice (`synth_wav`, same normaliser), `404` if the turn is not
done or unknown, `204` if there is nothing to say. Optional: the app falls back to Android TTS when this fails.

### Two-step send to a session

`POST /phone/send/prepare`
```json
{"project_id":"a1b2c3d4","ask_id":"9f2e…","text":"Yes, make the four fixes."}
```
The server resolves the target **itself** with the page's rule (only a channel whose `cwd` is the project's folder;
exactly one; never by a shared name), refuses permission waits, then answers:
```json
{"confirm_id":"c_5d1e…","expires_in":120,
 "target":{"project_id":"a1b2c3d4","name":"Yarrow Panel","folder":"Yarrow Panel","question":"Do you approve the four fixes…?"},
 "text":"Yes, make the four fixes."}
```
`text` is the exact text that will be delivered (trimmed, clipped to 2000 chars). The app shows `target.name`,
`target.folder`, the question and this `text`, and a SEND button.
Errors: `409 {"error":"permission_wait","message":"Allow it at the PC."}` ·
`409 {"error":"not_linked"|"several_sessions","message":"…"}` · `409 {"error":"stale","message":"That question has changed."}`
(`ask_id` no longer current; the app reloads the board) · `400 {"error":"empty"}`.

`POST /phone/send`
```json
{"confirm_id":"c_5d1e…","text":"Yes, make the four fixes."}
```
Delivered only if: the id exists, belongs to this device, is unused, is under 120 s old, `text` is byte-identical
to the prepared text, and the target is still the same single channel and still not in a permission wait.
→ `200 {"ok":true,"name":"Yarrow Panel"}` (after the channel acknowledged, as `session_send` does) ·
`410 {"error":"expired"}` · `409 {"error":"mismatch"|"used"|"permission_wait"|"not_linked"}` ·
`502 {"error":"no_ack","message":"The session did not confirm it received the message."}`.
The id is consumed by the first attempt whatever the result. A `sent` event goes to the feed and the PC page shows
"Sent from your phone to Yarrow Panel: …".

There is **no** route to allow a permission, read files, change folders' access, change the model, or send without
`confirm_id`.

### Opening a session through a send (server side, 2026-12-15; app 1 unchanged)
A board row that is not open anywhere Luke can type (`not_linked`, and not a permission wait or a question in its own
window) has `can_send: true`, `opens: "open"` and `send_note: "Not open on the PC: sending opens it in Luke first."`,
when Luke's session host is available. `send/prepare` for it plans the open (nothing is opened) and answers as usual,
with `target.folder` = `"<folder> · NOT OPEN: SEND REOPENS IT FIRST"` (or `SEND STARTS A NEW CONVERSATION`, or
`OPEN IN ANOTHER WINDOW: SEND OPENS A LINKED COPY`: the one line app 1 shows that can say it) and, for newer apps,
`target.opens` (`resume` | `new` | `copy`) and `target.note` (a sentence). A newer app may send `"open":"new"|"open"`
(and then an empty `text`); app 1 never does: a NEW conversation is chosen when the device's last chat turn offered
exactly this project and text after the user asked for a new one (kept 10 minutes, per device).
`send` then re-plans and refuses `409 stale` if the conversation it would open changed, opens it through
`luke_server.session_start` in the session host (the project's preset applies; a copy only because the card said so),
waits up to 25 s for the input box and types the text: `200 {"ok":true,"name":…,"opened":"resume"|"fork"|"new"}`.
Not ready in 25 s: `502 {"error":"no_ack","message":"<name> is still opening … Don't send it again."}` and the server
keeps waiting up to 5 minutes; the same text for the same project is refused (`409 used`) meanwhile. Other answers:
`409 cannot_open` (start failed, or it opened in a window because the host would not start: nothing passed in),
`409 not_linked` (closed before it was ready), `429 slow_down` (more than 6 opens an hour). Feed events (also on the PC
page): `opened`, `waiting` (one of Claude Code's own prompts is up), `sent`, `not_sent`.
(2026-12-16) The chat no longer asks "Say yes" or returns an `offer`: a turn's tell or open is carried out at once and
`text` says what was done in one short line ("Sent to X.", "Opening X and passing that in."). With several sessions open
in a folder the one the phone last used (else Luke's own, most recently started) is chosen instead of `several_sessions`.
Answers come back as feed items `{"kind":"luke","event":"reply","project_id","name","text":"X: …"}`; a Claude Code
prompt on the way as `{"kind":"event","event":"asking",…}`.

### Sessions (2026-12-16; app built that day)
`GET /phone/sessions` → `{"sessions":[{"id":"host:…"|"<channel id>","name","folder","state":"input"|"working"|"prompt"|"open",
"hosted":bool,"conv":"<8>","since_s","prompt":{title,question,command,options[]}|null,"project_id","questions":[]}]}`
(sessions that need the user first).
`GET /phone/session?id=<id>` → the same fields plus `"messages":[{"role":"user"|"assistant","text"}]` (the last 40 turns:
what was asked and answered, paragraphs kept; never tool traffic, tool output or harness text) · `404 not_found`.
`POST /phone/session/send {"id","text"}` → typed into that session as written: `200 {"ok":true,"name"}` ·
`200 {"ok":true,"queued":true}` while it works (typed in at its input box) · `409 prompt` while a prompt is on its
screen (answer it with the route below) · `404 not_found` · `400 empty`. Rate: the `send` bucket.
`prompt` (in both routes above) = `{"kind":"ask"|"permission"|"trust"|"plan"|"resume"|"question","title","question",
"command","detail":[],"options":[{"n","label","desc","selected","free","chat"}],"sig","sure"}`.
`POST /phone/session/answer {"id","sig","n","text"?}` → presses option n, only if the screen still shows that `sig` and
was read with certainty; a `free` option ("Type something") takes `text`: `200 {"ok":true,"name","cleared","chose"}` ·
`409 gone|changed|unsure|not_hosted` · `400 no_option|empty` · `404 not_found`. Rate: the `send` bucket.
Messages in `GET /phone/session` may carry `"answer":true`: the user's answer to a question, "question → answer".
`GET /phone/session?id=&n=` takes `n` (10-200 turns, default 40).

### Remote access (2026-12-16)
- `GET /phone/inbox` → `{"items":[{"kind":"prompt"|"question"|"permission","session_id","project_id","name","prompt"?,
  "questions"?,"text"?,"window"?,"age_s"}]}` (oldest first).
- `POST /phone/reply {"project_id","text"}` → `{"ok","text"}` (carried out like a chat tell; opens the project if needed).
  (2026-12-18) The apps' Yes / No on a yes-or-no question (live cards, Projects rows, notifications) send `"Yes."` / `"No."`
  here; a notification's Yes / No first checks that the board's `ask_id` is still the one it showed.
- `POST /phone/session/interrupt {"id"}` (Esc) · `POST /phone/session/end {"id"}` · `409 not_hosted` for a window session.
- `GET /phone/changes?project_id=` → `{"ok","name","git","branch","files":[{"path","code","label"}],"commits":[{"sha","short",
  "subject","when"}]}` or `{"ok":false,"need_access":true}`; `GET /phone/diff?project_id=&path=|&commit=` → `{"ok","title",
  "text","truncated"}`; `POST /phone/access {"project_id"}` allows reading that project.
- `GET /phone/digest?since=<epoch>` → `{"since","now","projects":[{"project_id","name","state","did","standing","questions",
  "stopped_by"}]}` (at most three days back).
- `GET /phone/projects` → `{"projects":[{"key","name","folder","project_id","state","preset":{model,effort,mode}}],"models",
  "efforts","modes"}`; `POST /phone/new {"key","model","effort","mode","prompt"}` → `{"ok","name","session_id"}`.
- `GET /phone/status` → `{"away":{"on","stay_awake"},"power":{"awake","why"},"wol":[{"adapter","mac","ip","broadcast","wifi",
  "magic"}],"pc","provider","focus"}`; `POST /phone/away {"on"?,"stay_awake"?}`.
  (2026-12-18) `provider` = `{"id":"claude_code"|"anthropic_api"|"openai_api"|"gemini_api"|"openai_compatible"|"local",
  "label":"Claude (your account)","name":"Claude","model":"Sonnet"|"" (the Claude model the PC page uses, the service's
  model, or a local model's id or file name; "" = its default),"via":"via Claude"|"on this PC","leaves_pc":bool}` — read
  only: the phone shows it and never changes it. `focus` = `{"project_id","name"}` of the project this device's
  conversation is about (the chat's 15-minute focus), or `null`.
- `POST /phone/session/upload?id=&name=&caption=` (raw body, ≤12 MB; jpg/png/pdf/text; more kinds from 1.2.1, below) → `{"ok","saved":".luke_phone/…"}`.
- Feed events: `asking` (`session_id`, `sig`, `options:[{n,label}]`, `free`, `prompt_kind`), `limit`, `away`; `reply` lines.

### New projects: browse and New Folder (1.2.0, 2026-12-20; server `luke_newproj.py`)
The user chooses "Where new projects go" on the PC (Settings › Phones); nothing is browsable until they do. The phone
browses only under those places, two levels deep, sees folder names only, and never sends or receives a whole path.
- `GET /phone/folders?root=<key>&path=<name>` (`root` omitted = the first place; `path` "" or one folder name) →
  `{"roots":[{"key","name","path_hint"}],"root","path","here","here_key","entries":[{"name","key","git","kids"}],
  "can_create","message"?}`. `roots` empty → `message` says to choose a place on the PC. Each entry's `key` is a
  `/phone/new` key (start a task in that folder); `here_key` is the folder being shown (one level down; "" for a place
  that is a drive or a whole home); `git` = it is a repository; `kids` = it has folders to open (only at the top level).
  Hidden, system, private (AppData, .ssh, …), `node_modules`-like folders, files, links and junctions are never listed.
  `404 not_found` with a message for a place that is gone, a path deeper than one name, or anything not a plain child.
- `POST /phone/folder/new {"root","path","name","git":true}` → `{"ok","key","name","git","note"}`. `name`: one folder
  name, 64 characters at most, none of `< > : " / \ | ? *`, not starting with `. $ ~ -`, not ending in a dot or space,
  not a Windows device name. Made in the place (`path` "") or one level down; `git` (default true) runs `git init`
  (`git:false` in the answer and a `note` when git is missing). `409 refused` with a message for a bad or existing
  name, too deep, or a place that is gone. Then start the task with `POST /phone/new {"key": <its key>, …}` as usual.
  Allowance: the quick-action one plus 10 new folders an hour. Feed event `folder` ("Made a new folder, X, from your phone").
- A new folder is untrusted by Claude Code: the first session there shows its folder-trust question, which the phone
  answers like any prompt (session view, `prompt_kind` "trust").
- **1.2.1: a private GitHub repository with the folder.** `GET /phone/folders` answers gain
  `"github": {"ready": bool, "user": "<login>"|"", "why": "<sentence when not ready>"}` (absent from an older server:
  the app then shows no GitHub switch). `POST /phone/folder/new` accepts `"github": true`, sent only together with
  `"git": true` and only when `github.ready`; the answer gains `"github_url": "https://github.com/<user>/<repo>"|""` and
  `"github_note": "<sentence>"|""` (the repo name used, or why GitHub refused). The folder is made even when GitHub
  fails (`github_url` "" and the reason in `github_note`). App: a second switch "Create a private GitHub repo" under
  "Start a git repository", off by default, "As <user> on GitHub." when ready, disabled with `why` when not, turned off
  and disabled while git is off; after success "Made X and a private GitHub repo." with the URL, then `github_note`.
- **1.2.1: more kinds of file.** The app's picker offers images, PDF, text (any extension), JSON, CSV, docx, xlsx, pptx
  and zip (Google Drive and other cloud providers list theirs there). The name sent is the document's display name; a
  Google Doc/Sheet/Slides (a virtual document) is exported as PDF, else its Office type, else plain text, and named with
  that extension. Still ≤12 MB (the app refuses larger itself). The server accepts jpg, png, gif, webp, pdf, UTF-8 text,
  and docx/xlsx/pptx/zip by name; anything else is `415` with a message, which the app shows. "Take Photo" sends a
  camera picture exactly like a library photo (name `photo`, JPEG ≤2048 px). The wire format of the upload is unchanged.

### `POST /phone/fcm_token`
`{"token":"<FCM registration token>"}` → `200 {"ok":true}`. `{"token":""}` turns push off for this device.

### `GET /phone/prefs` / `POST /phone/prefs`
`{"needs_you":true,"permission":true,"finished":true,"luke":false}` — which kinds the server pushes to this device.
The app also filters locally.

## 4. Push (Firebase Cloud Messaging, HTTP v1)

The server sends **data-only** messages (`android.priority = "high"` for `needs_you` and `permission`, `"normal"` otherwise)
with the service account key in `interface\phone\firebase-service-account.json` (path in `LUKE_FCM_KEY`):
```json
{"message":{"token":"<device fcm token>","android":{"priority":"high","ttl":"3600s","collapse_key":"a1b2c3d4"},
 "data":{"kind":"needs_you","project_id":"a1b2c3d4","ask_id":"9f2e…","title":"Yarrow Panel needs you",
         "body":"Do you approve the four fixes…?","seq":"412"}}}
```
`kind`: `needs_you | permission | finished | luke`. Triggers: the same moments the page would say them aloud
(new `ask_id`, a confirmed permission wait, a finish), plus `luke` for a line Luke says while no window is in use.
`body` is clipped to 200 characters. **This text passes through Google.** Nothing else does.
An FCM `UNREGISTERED`/`NOT_FOUND` answer clears that device's token.

With Luke's setting `push_content: "ping"` (Settings > Phones, "show no text") the data is only
`{"kind":"needs_you","seq":"412","ping":"1"}` (collapse key `luke`); the app then fetches the feed itself and shows
what is new. Nothing about the project passes through Google in that mode.
Server answers the contract did not list: `409 {"error":"not_ready"}` (a session in Luke's own window that is
busy, not at its input box), `400 {"error":"bad_audio"}`, `503 {"error":"stt"}`; every error carries `message`.

## 5. Rate limits (per device token; pairing per peer address)

| Route | Limit | Over the limit |
|---|---|---|
| `POST /phone/pair` | 5 wrong codes per code, then locked; 10 attempts / 10 min per address | `429` |
| `GET /phone/board`, `/phone/feed`, `/phone/turn`, `/phone/hello` | 240 / min | `429 {"error":"slow_down","retry_s":n}` |
| `POST /phone/chat` | 20 / min, one turn in progress at a time (`409 {"error":"busy"}`) | `429` |
| `POST /phone/voice` | 10 / min, 1 MB, 30 s | `413` / `429` |
| `GET /phone/speak` | 20 / min | `429` |
| `POST /phone/send/prepare` | 20 / min | `429` |
| `POST /phone/send` | 10 / min | `429` |
| `POST /phone/fcm_token`, `/phone/prefs`, `/phone/unpair` | 10 / min | `429` |
| Request bodies | 8 KB JSON (voice 1 MB) | `413` |

## 6. What is logged (`interface\logs\phone.log`)

One line per request: time, device id (never the token), method, route, status, body size, ms.
Plus: pairing (code made, device paired with its name, wrong code count, lock), revocation, each send
(`device, project name, characters, result` — **not** the text, as `session_send` logs today), push sent/failed (kind,
project, FCM status). Never logged: tokens, codes, message text, chat text, recordings, FCM tokens (only their last 6 chars).

## 7. Guarantees the phone relies on

1. The phone never receives anything the page would not show; no file contents, no full paths.
2. Every message into a session is two requests (`prepare` → user tap → `send`) with a single-use, device-bound,
   120-second id and identical text.
3. A permission wait can never be answered from the phone (prepare and send both refuse; no route exists).
4. A chat turn from the phone carries out no action.

## 8. The web app and Web Push (2026-12-18)

The same listener serves a web phone app (iPhone and Android) at **`/phone/app/`** (sources in `interface/phone_web/`,
plain HTML/CSS/JS, fonts from `interface/ui/fonts`; nothing from a CDN). It uses the routes above exactly as the Android
app does, with `device_name` like `"Web — iPhone"` and `app_version: "web-1"` when pairing; the token is kept in the
browser's `localStorage` and sent as `Authorization: Bearer …` (never a cookie).

**Browser access** (`interface/luke_phone_web.py`, `browser_ok`):
- No `Origin` and no `Sec-Fetch-Site`: judged as before (the Android app, curl).
- Otherwise `Origin`, when present, must be the listener's own origin, and `Sec-Fetch-Site`, when present, must be
  `same-origin`. The own origin is `https://<Host>`. `tailscale serve` passes the browser's Host through unchanged
  (`r.Out.Host = r.In.Host` in Tailscale's `ipn/ipnlocal/serve.go`) and sets `X-Forwarded-Host` to the same name and
  `X-Forwarded-Proto: https`. Only when Host is a loopback name (`127.0.0.1`, `localhost`, `[::1]` with any port: a
  browser on the PC itself, or a proxy that rewrote Host) is `http://<Host>` also accepted, and `X-Forwarded-Host` is
  believed (as `https://<X-Forwarded-Host>`, unless `X-Forwarded-Proto` is `http`). A DNS-rebound page carries its
  own name in Host and an `http://` Origin, so it never matches.
- The app's own files (GET under `/phone/app/`) are also served to `Sec-Fetch-Site: none` (typed address, bookmark,
  home-screen icon) and to a cross-site top-level navigation (`Sec-Fetch-Mode: navigate`, `Sec-Fetch-Dest: document`).
  Every API route and every POST needs same-origin (or no browser headers at all).
- Any request carrying `Tailscale-Funnel-Request` (it came from the public internet through `tailscale funnel`;
  Tailscale sets it and strips client copies) is refused `403`, browser or not.
- The page sends `referrerPolicy: "strict-origin"` on its own fetches: its document policy is `no-referrer`, under which
  the Fetch standard would send a POST's `Origin` as `null`.

**App files** (no token): `/phone/app` → `301 /phone/app/`; `index.html`, `app.js`, `app.css`, `sw.js` (the service
worker, scope `/phone/app/`, `Service-Worker-Allowed: /phone/app/`), `rec-worklet.js`, `manifest.webmanifest`
(`application/manifest+json`), `icons/*.png`, `fonts/*.woff2` (six files mapped from `interface/ui/fonts`). Anything else
is `404`. Headers: `Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self';
img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; worker-src 'self'; manifest-src 'self';
frame-ancestors 'none'; base-uri 'none'; form-action 'none'`, `X-Content-Type-Options: nosniff`,
`Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, `Cross-Origin-Opener-Policy` and
`Cross-Origin-Resource-Policy: same-origin`, `Permissions-Policy` (microphone for itself only), an `ETag`
(`If-None-Match` → `304`); code is `no-cache`, fonts and icons a week. 600 requests a minute per peer.

**Web Push routes** (token required; the `small` bucket):
- `GET /phone/webpush/key` → `200 {"key":"<base64url, 65-byte P-256 point>","subscribed":bool}` (the VAPID
  application server key) · `503 {"error":"no_key"}` if it cannot be made.
- `POST /phone/webpush/subscribe {"endpoint","keys":{"p256dh","auth"}}` (what `PushSubscription.toJSON()` gives) →
  `200 {"ok":true}`; stored per device in `luke_phone.json` as `webpush: {endpoint, p256dh, auth, t}` beside `fcm`.
  `400 {"error":"bad_endpoint"}` unless the endpoint is `https`, port 443, a name (never an IP literal or a local name)
  under a known push service (`.googleapis.com`, `.push.apple.com`, `.push.services.mozilla.com`,
  `.notify.windows.com`; more with the environment variable `LUKE_WEBPUSH_HOSTS`), at most 2048 characters.
  `400 {"error":"bad_keys"}` unless `p256dh` is a valid uncompressed P-256 point and `auth` 16 bytes.
- `POST /phone/webpush/unsubscribe {}` → `200 {"ok":true}`. Unpairing or removing the device drops it too.

**Sending** (`interface/luke_webpush.py`): from the same place and for the same events as FCM
(`luke_phone_push._queue_push`: needs_you, permission, finished, luke; the device's prefs apply). Body: RFC 8291
`aes128gcm` (one record, a fresh P-256 key and salt per message); headers `Content-Encoding: aes128gcm`, `TTL: 3600`,
`Urgency: high` for needs_you/permission else `normal`, `Topic` (the project id; `luke` for "ping"),
`Authorization: vapid t=<ES256 JWT {aud: the endpoint's origin, exp: 12 h, sub}>, k=<public key>` (RFC 8292). The key
pair is made once into `interface/phone/vapid.json` (this Windows user only; `sub` defaults to
`mailto:luke@example.com` and can be changed there). Every address the endpoint's name resolves to must be public
(`is_global`); the connection goes to that checked address with TLS for the name. `404`/`410` clear the subscription;
`401`/`403` drop the cached JWT.
Payload (JSON, the service worker reads it): "full" → `{"kind","seq","title","body","project_id","ask_id"}` plus, for a
prompt on a session (`asking`), `"session_id","sig","free","options":[{n,label}]` (at most two: the notification's
buttons); "ping" → `{"kind","seq","ping":1}` and the phone shows a fixed line with no text from the PC. An option button
opens `/phone/app/#session=<id>&answer=<n>&sig=<sig>`, and the page answers through `POST /phone/session/answer`
(the server checks the sig as always). Logged: device, kind, project name, status, the endpoint's host and last 6
characters. Never the endpoint, the keys or the payload.
