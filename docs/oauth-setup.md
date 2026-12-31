# Sign In With Microsoft or Google: setting up the sign-in apps

Luke can read a Microsoft or Google account's mail headers and calendar after you sign in through the provider's own
page, with no app password or pasted link. For that, Luke needs a **sign-in app** registered with Microsoft or
Google: an ID that tells their sign-in page which program is asking. Luke ships without one. Until you paste one in,
the Sign In buttons stay hidden and email (app password) and calendars (pasted link) work as before.

This page covers creating each app, the privacy policy page Google asks for, what review each permission needs, and
where to paste the IDs. Facts and sources: `eval/signin_research/facts.json` (researched 2026-12-21).

> Nothing here has been tried against the real Google or Microsoft services yet: Luke's tests run against stand-ins
> on this PC. Expect wording in the consoles to differ a little from the clicks below.

## What Luke asks for, and what it reads

| Provider  | Permission (scope)                                   | What Luke reads                                                | Never |
|-----------|------------------------------------------------------|----------------------------------------------------------------|-------|
| Microsoft | `Mail.ReadBasic`                                     | Inbox: sender, recipients, subject, date, read or not; Sent: recipients only | the body, the preview, attachments |
| Microsoft | `Calendars.Read`                                     | main calendar: title, start, end, place                        | notes, attendees |
| Microsoft | `openid`, `email`, `offline_access`                  | which account; a lasting sign-in (refresh token)               | |
| Google    | `https://www.googleapis.com/auth/gmail.metadata`     | Inbox headers (From, To, Cc, Subject, Date, list markers); Sent: recipients only | the body (the scope cannot return one) |
| Google    | `https://www.googleapis.com/auth/calendar.readonly`  | primary calendar: title, start, end, place                     | descriptions (Luke asks only for those fields) |
| Google    | `openid`, `email`                                    | which account                                                  | |

Luke asks only for what you add: Email asks for mail, Calendar for the calendar. Microsoft lets an app ask for more
later. Google does not do that for desktop apps, so adding Gmail after Google Calendar asks again for both.

Every connection stays read-only. Only headers and event titles are ever handed to the model, and only when a request
needs them. With a cloud model they go to that model's company with the request; with a model on this PC they stay
here. Tokens are kept in this PC's credential store (Windows Credential Manager, the macOS Keychain or the Secret
Service; else a file only your user can read). Disconnect revokes the sign-in at Google. Microsoft has no way for an
app to give up its own access, so Luke forgets its tokens and tells you where to remove the consent.

## Who owns the app: three ways

1. **Your own, for yourself (recommended today).** You create the app below with your own account. Google: choose the
   *Personal* audience if your console offers it (only the account that made the project can sign in; no review, no
   warning screen, no 7-day expiry). Otherwise choose *External*, leave it in *Testing* and add yourself as a test
   user: it works with no review, but Google shows an "unverified app" screen and **the sign-in lapses after 7 days**
   (sign in again from the connection's row). Microsoft: a personal registration works for your own accounts with no
   review.
2. **One shared Luke app for everyone.** Someone registers one app and ships its ID. Google then needs verification:
   sensitive scopes (the calendar) need brand verification, a demo video, a justification and Limited Use compliance;
   restricted scopes (`gmail.metadata`) also need a yearly CASA security assessment whenever restricted data is "stored
   on or transmitted to servers". Sending Gmail subjects and senders to Anthropic, OpenAI or Google at your request
   plausibly counts; no official exemption for a local client was found, and only a verification submission gives a
   binding answer. Until verified, a Google app is capped at 100 users for the project's lifetime. Microsoft: publisher
   verification needs a Microsoft AI Cloud Partner Program account and an app registered with a work or school
   account; without it, tenants that turn on risk-based step-up consent block the app.
3. **Calendar only.** Leaving Gmail out avoids the restricted scope entirely; the calendar scope is sensitive, not
   restricted (verification without CASA).

Not decided for Luke yet. The client IDs are settings (`oauth_google_client`, `oauth_microsoft_client`,
`oauth_microsoft_tenant` in `interface\luke_prefs.json`), empty by default.

## Google: create the project and the desktop client

1. Open <https://console.cloud.google.com/> signed in with the Google account whose mail and calendar Luke should read.
2. Project picker (top bar) › **New Project**. Name it, for example `Luke for Robin`. **Create**, then select it.
3. **APIs & Services › Library**. Search **Gmail API** › **Enable**. Back to the Library, **Google Calendar API** ›
   **Enable**. (Skip Gmail if you want the calendar only.)
4. **Google Auth Platform** (in older consoles: *APIs & Services › OAuth consent screen*) › **Get started**:
   - App name: `Luke`. User support email: your address. **Next**.
   - Audience: **Personal** if offered; otherwise **External**. **Next**.
   - Contact information: your address. **Next**, agree, **Create**.
5. **Audience** (only for External): under *Test users*, **Add users**, add your own address, **Save**. Leave the
   publishing status on *Testing*.
6. **Data Access** › **Add or remove scopes**. Under *Manually add scopes* paste, one per line:
   ```
   openid
   https://www.googleapis.com/auth/userinfo.email
   https://www.googleapis.com/auth/calendar.readonly
   https://www.googleapis.com/auth/gmail.metadata
   ```
   **Add to table**, **Update**, **Save**. The console marks calendar.readonly *sensitive* and gmail.metadata
   *restricted*; that only matters for publishing (see above). Leave out gmail.metadata for the calendar only.
7. **Clients** › **Create client**. Application type: **Desktop app**. Name: `Luke desktop`. **Create**.
8. Copy the **Client ID** (it ends in `.apps.googleusercontent.com`). The dialog also shows a client secret: Google
   treats a desktop client's secret as not secret, and Luke uses PKCE instead. Paste it into Luke only if a sign-in
   fails with "invalid_client" without it. No redirect address needs registering: desktop clients accept
   `http://127.0.0.1` on any port.

## Microsoft: register the application

1. Open <https://entra.microsoft.com/> (or <https://portal.azure.com/> › **Microsoft Entra ID**). A personal Microsoft
   account works: it gets a directory of its own the first time.
2. **Applications › App registrations › New registration**.
   - Name: `Luke`.
   - Supported account types: **Accounts in any organizational directory and personal Microsoft accounts** (Luke's
     setting "Personal, work and school") or **Personal Microsoft accounts only** ("Personal only").
   - Redirect URI: leave empty for now. **Register**.
3. **Manifest** (left menu). Add the loopback address as a desktop (public client) redirect address. In the
   Microsoft Graph manifest format:
   ```json
   "publicClient": { "redirectUris": [ "http://127.0.0.1" ] }
   ```
   In the older AAD Graph format the same entry is
   `"replyUrlsWithType": [ { "url": "http://127.0.0.1", "type": "InstalledClient" } ]`. **Save**. Microsoft ignores the port for loopback addresses, so Luke's random port matches. The portal's text box
   does not accept `http://127.0.0.1`, which is why it goes in the manifest; `[::1]` is not supported.
4. **Authentication**: check that `http://127.0.0.1` now shows under *Mobile and desktop applications*. No client
   secret or certificate: a desktop app is a public client and must not use one.
5. **API permissions › Add a permission › Microsoft Graph › Delegated permissions**. Tick **Mail.ReadBasic**,
   **Calendars.Read**, **offline_access**, **openid** and **email**. **Add permissions**. None needs an
   administrator's consent; you approve them yourself at the first sign-in. You may remove the default `User.Read`.
6. **Overview**: copy the **Application (client) ID** (it looks like `1234abcd-12ab-34cd-56ef-1234567890ab`).

## Paste the IDs into Luke

Settings › Connections › **Add a Connection** › **Email** (or **Calendar**) › **Sign-In Apps…**:

- **Google client ID**: the ID from step 7 (and the client secret only if needed).
- **Microsoft application (client) ID**: the ID from step 6.
- **Microsoft accounts**: match what you chose at registration (*Personal, work and school*, *Personal only* or
  *Work and school only*).

**Save Sign-In Apps**. The form then shows **Sign In With Microsoft** and/or **Sign In With Google**. Press one: your
browser opens the provider's page; sign in and allow. The tab then says to go back to Luke, and the connection appears
in the list, already tested. An Outlook.com address typed in the Email form offers the sign-in there too.

To stop using a sign-in app, clear its ID and save: the buttons go away; connections already made keep working
until their sign-in lapses (they then say "Sign in again", which needs the ID back).

## A privacy policy page

Google asks for a privacy policy link when an app is published or verified (not for Personal or Testing use). A page
along these lines, hosted wherever you like (a GitHub Pages site works), covers what Luke does:

> **Luke: privacy policy**
>
> Luke is a voice assistant that runs on your own computer. When you connect a Google or Microsoft account, Luke reads
> only: the sender, recipients, subject and date of messages in your Inbox (and the recipients of messages you sent,
> to tell people you write to from bulk mail), and the title, time and place of events in your main calendar. It never
> reads message bodies, previews, attachments or event descriptions, and it never sends, moves, deletes, replies to or
> changes anything.
>
> This information is read on your computer. It is shown to you, and when you ask Luke something that needs it, the
> relevant headers or event titles go with your request to the AI model you chose in Luke's settings (for example
> Anthropic's Claude); with a model on your own computer nothing leaves it. Luke has no server of its own and its
> author receives none of your data. Nothing is sold, used for advertising or used to train AI models.
>
> Sign-in tokens are kept in your computer's credential store. Disconnecting in Luke removes them and revokes Google's
> access; for Microsoft, also remove Luke at account.live.com/consent/Manage or myapps.microsoft.com. Luke's use of
> information received from Google APIs adheres to the Google API Services User Data Policy, including the Limited Use
> requirements.

## Open questions

- Whether CASA applies to a local client sending `gmail.metadata` data to an AI provider at the user's request (only a
  verification submission gives a binding answer).
- The current class of `calendar.readonly` against `calendar.events.readonly` in the console (check the Data Access
  page).
- Whether Google's token endpoint accepts a Desktop client with no client secret in practice (Luke sends one only if
  pasted).
- Whether Microsoft limits consent to unverified apps for personal accounts at all (no source found).
