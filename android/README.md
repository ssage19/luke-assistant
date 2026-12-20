# LUKE on the phone

A native Android app (Kotlin, Jetpack Compose) that talks to Luke on the PC over your private Tailscale network:

- **Luke** tab — the conversation: Luke's lines, what you said (on the PC or the phone), and session news. Type to him,
  or **hold to talk** (the recording is transcribed on the PC by Luke's own recogniser). His replies can be spoken by
  the phone's voice or in his own voice from the PC (Settings > Luke's replies).
- **Board** tab — the WORK IN PROGRESS list: NEEDS YOU, PERMISSION, RUNNING, DONE, STALLED, QUIET, with each project's
  questions. **ANSWER** → type → **REVIEW** (Luke checks the target and fixes the exact text) → a confirm screen showing
  the project, folder, question and the exact text → **SEND**. Nothing reaches a session without that last tap.
  Permission waits are shown read-only: "allow it at the PC". The phone can never approve one.
- **Settings** — connection, notifications on/off per kind, how replies are spoken, unpair.
- **Notifications** in four channels: Needs you, Permission waits, Finished, Luke. Tapping one opens the project; the
  "Answer" action opens the answer screen (it never sends).

What it needs from the PC is the `/phone/` API described in [API.md](API.md). Until Luke's server has it, the app can be
tried against the stand-in server in `mock\`.

## Files

| Path | What |
|---|---|
| `API.md` | The contract Luke's server must implement |
| `mock\mock_phone.py` | Stand-in server (Python, standard library only) |
| `app\` | The app (`app.luke.phone`) |
| `build.ps1` | Tests + debug APK → `LUKE-debug.apk` |
| `shots\` | Screenshots from the emulator against the mock |
| `licenses\` | The ISC licence of the Lucide icons the app draws (it uses the platform font, no bundled fonts); the same text ships in the APK under `app\src\main\assets\licenses\` |

## Build

```powershell
cd android
.\build.ps1            # unit tests, then LUKE-debug.apk
.\build.ps1 -NoTests   # APK only
```

It uses Android Studio's bundled JDK 21 (`C:\Program Files\Android\Android Studio\jbr`) for this build only — the system
Java (11) is not touched — the Gradle wrapper (Gradle 9.9.4, checksum pinned) and the SDK in
`%LOCALAPPDATA%\Android\Sdk`. Versions: AGP 9.5.3, Kotlin 2.5.0, Compose BOM 2026.12.00, minSdk 26, target 36.
The app's version comes from the repository's `VERSION` file (`1.0.0`); versionCode = major×10000 + minor×100 + patch.

### Release builds

A release build is signed with Luke's own release key, kept outside the repository in `%USERPROFILE%\.luke\`:
`luke-release.jks` (the key) and `signing.properties` (where it is and its passwords; another location can be given in
the environment variable `LUKE_SIGNING`). Both are readable by this Windows user only.

- **Back up both files** somewhere safe and private. If the key is lost, an installed copy of the app can never be
  updated again: Android only installs an update signed with the same key, so it would have to be uninstalled (and
  paired again).
- **Build:** set `JAVA_HOME` as `build.ps1` does, then `.\gradlew.bat assembleRelease`. The APK is
  `app\build\outputs\apk\release\app-release.apk` (copy it to `LUKE-release.apk`). Check it with
  `apksigner verify --print-certs` (SDK build-tools): the signer is `CN=LUKE, O=LUKE`, schemes v2 and v3.
- **Without `signing.properties`** (a fresh clone, another PC) the build still works: debug builds as always, and
  `assembleRelease` gives an unsigned `app-release-unsigned.apk`, which Android will not install until it is signed.
- The release key and the debug key are different, so a release build cannot install over a debug build (or the other
  way round). Switching a phone from one to the other means uninstalling first.

## Install on the phone

The APK is a debug build signed with this PC's debug key. Either:

- **USB:** enable Developer options > USB debugging on the phone, plug it in, then
  `%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe install -r android\LUKE-debug.apk` (from the repository folder)
- **File:** copy `LUKE-debug.apk` to the phone (USB, cloud drive), open it, allow "Install unknown apps" for the app
  you opened it with.

A later build installs over the earlier one as long as it is built on this PC (same debug key).

## Tailscale (once)

1. **PC:** install Tailscale for Windows from tailscale.com/download, sign in. Note the PC's name in the admin console
   (Machines), e.g. `my-pc`.
2. **Phone:** install Tailscale from the Play Store, sign in with the **same** account. Turn it on.
3. In the admin console > DNS, make sure **MagicDNS** is on, and enable **HTTPS certificates**.
4. On the PC, once Luke's server listens for the phone on `127.0.0.1:8755` (see "For the server", below):
   ```powershell
   tailscale serve --bg --https=443 http://127.0.0.1:8755
   ```
   The phone then reaches Luke at `https://my-pc.<your-tailnet>.ts.net` (the exact name is shown by
   `tailscale serve status`). Never use `tailscale funnel`: that would put Luke on the public internet.
   Alternative without `serve`: let the server listen on the PC's Tailscale address and use `http://100.x.y.z:8755`.

## Pairing

1. On the PC, Luke's Settings > **PAIR A PHONE** shows a six-digit code for five minutes.
2. On the phone: open LUKE, enter the address (`https://my-pc.<tailnet>.ts.net`) and the code, press **PAIR**.
3. The phone gets its own long-lived key, kept encrypted under an Android Keystore key. Five wrong codes destroy the
   code. Remove a phone at any time from Luke's Settings on the PC, or with Settings > UNPAIR on the phone.

## Firebase push (optional, for instant notifications)

Without it the app still works: it reads news while open, checks once about 30 seconds after you leave it, and then
about every 15 minutes in the background (Android's minimum; the phone may stretch it when it is idle). With it, notifications arrive within seconds. You do these steps; nothing is created for you.

**A. Create the project and the Android app**
1. Go to https://console.firebase.google.com and sign in with the Google account you want to use.
2. **Create a project** (or "Add project"), name it e.g. `luke-phone`. Google Analytics: **off** (not needed).
3. In the project overview press the **Android** icon ("Add app").
4. **Android package name:** `app.luke.phone` (exactly). App nickname: `LUKE`. Leave the SHA-1 empty. **Register app**.
5. **Download `google-services.json`** and save it as **`android\app\google-services.json`**. Skip the
   remaining "add the SDK" steps: the app already has them.
6. Rebuild: `.\build.ps1`. The build prints "Firebase on"; reinstall the APK. Settings on the phone then says push is set up.

**B. Let Luke's server send pushes (a service-account key)**
1. In the Firebase console: the gear icon > **Project settings** > **Service accounts** tab.
2. **Generate new private key** > **Generate key**. A JSON file downloads.
3. Save it as **`interface\phone\firebase-service-account.json`** (create the `phone` folder). Treat it like a
   password: it lets whoever holds it send pushes to your phone. Do not put it in the app or the `android` folder.
4. Restart Luke. The server sends through the FCM HTTP v1 API with that key.

Cloud Messaging is free; no billing account is needed.

## What passes where

| Goes through | What |
|---|---|
| **Tailscale only** (phone ↔ your PC, end-to-end encrypted) | Everything else: pairing, the board, the conversation, recordings, Luke's voice, answers you send to sessions |
| **Google (Firebase Cloud Messaging)** | Only the push itself: its kind, the project name, a line of text up to 200 characters (e.g. the question), ids. Only if you set up Firebase. |

The phone is never given file contents, full folder paths, your notes or your profile, and it has no route to read
files, start sessions, change modes or allow permissions. See API.md section 7.

## Testing against the mock

```powershell
python android\mock\mock_phone.py --code 123456 --tick 30
```
In the emulator use `http://10.0.2.2:8765` and code `123456`. On a real phone over Tailscale: start it with
`--host <PC's 100.x address>` and use `http://100.x.y.z:8765`. The mock answers "tell Yarrow Panel to …" with a send
offer, refuses The Anchored (permission wait), and turns any recording into "what needs me". `mock	est_mock.py`
checks the contract against a fresh mock (23 checks). A test-only hook, `POST /mock/event` from 127.0.0.1, adds a feed
item (used to test notifications); it is not part of the API.

## The server side (built 2026-12-15)

Luke's server now has it: `interface\luke_phone.py` listens on `127.0.0.1:8755` and serves only `/phone/…` as in
[API.md](API.md). Settings > Phones on the PC makes the pairing code and lists paired phones with REMOVE. Push goes
through Firebase HTTP v1 once the service-account key is in place (B above); Luke's Settings > Phones also chooses
whether the push carries the line ("full", default) or nothing but a nudge ("ping"; the app then fetches the line
from Luke). On the emulator use `http://10.0.2.2:8755` (plain http is for testing only).

## Exact steps

1. **PC: Tailscale.** Install Tailscale for Windows (tailscale.com/download) and sign in.
2. **Phone: Tailscale.** Install Tailscale from the Play Store, sign in with the same account, switch it on.
3. **Admin console** (login.tailscale.com/admin) > DNS: **MagicDNS** on, then **Enable HTTPS** (certificates).
4. **PC, once** (PowerShell; Luke must be running):
   `tailscale serve --bg --https=443 http://127.0.0.1:8755`
   `tailscale serve status` shows the address, `https://<pc-name>.<tailnet>.ts.net`. It stays set across restarts;
   `tailscale serve --https=443 off` removes it. Never `tailscale funnel` (that is the public internet).
5. **Install the app:** copy `android\LUKE-debug.apk` to the phone and open it (allow "Install unknown apps"
   for whatever you opened it with), or with USB debugging: `adb install -r android\LUKE-debug.apk`.
6. **Pair:** Luke's Settings > Phones > **PAIR A PHONE** shows six digits for five minutes. In the app enter the
   address from step 4 and the code, press PAIR. Settings > Phones then lists the phone with REMOVE.
7. **Push (optional):** Firebase project + `android\app\google-services.json` + rebuild the app; then the service
   account key saved as `interface\phone\firebase-service-account.json` and Luke restarted (android\README.md,
   "Firebase push", has every click). Without it the app checks while open and every 15 minutes.
