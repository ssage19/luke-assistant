"""Sign-in connections (1.3.1), offline: Sign In With Microsoft / Google (luke_oauth) against a stand-in authorization
server and stand-in Graph, Gmail and Calendar APIs on 127.0.0.1 (standin.py), and the readers (luke_connect_cloud)
through luke_connect's fetch, tools, calendar_events and Today's headers path. Nothing reaches the network; secrets and
prefs stay in memory; the stores are under scratch/.

    interface\\server-venv\\Scripts\\python.exe eval\\signin_build\\t_signin.py
"""
import datetime as dt
import http.client
import json
import os
import shutil
import sys
import time
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = next(p / "interface" for p in HERE.parents if (p / "interface" / "luke_oauth.py").exists())
sys.path.insert(0, str(IFACE))
sys.path.insert(0, str(HERE))
SCRATCH = HERE / "scratch" / f"run-{os.getpid()}"
SCRATCH.mkdir(parents=True, exist_ok=True)
os.environ["LUKE_CONNECT_STORE"] = str(SCRATCH / "connections.json")
os.environ["LUKE_CONNECT_LOG"] = str(SCRATCH / "connect.log")
os.environ["LUKE_OAUTH_STORE"] = str(SCRATCH / "oauth.json")
os.environ.pop("LUKE_OAUTH_STANDIN", None)

import luke_connect as C  # noqa: E402
import luke_connect_cloud as CLOUD  # noqa: E402
import luke_oauth as O  # noqa: E402
import luke_prefs  # noqa: E402
import luke_secrets  # noqa: E402
import standin  # noqa: E402

ok, fails = 0, []


def check(cond, what):
    global ok
    if cond:
        ok += 1
        print("ok   " + what, flush=True)
    else:
        fails.append(what)
        print("FAIL " + what, flush=True)


SECRETS = {}
luke_secrets.get = lambda n: (luke_secrets._check_name(n), SECRETS.get(n, ""))[-1]
luke_secrets.put = lambda n, v: (luke_secrets._check_name(n), SECRETS.__setitem__(n, v), "file")[-1]
luke_secrets.forget = lambda n: SECRETS.pop(n, None) is not None
check(not luke_prefs._MEM["on"], "prefs stay in memory (enable() never called)")

OPENED = []
O.OPEN["fn"] = lambda url: (OPENED.append(url), "browser")[-1]
MS_ID = "1234abcd-12ab-34cd-56ef-1234567890ab"
G_ID = "123456789012-abcdefghijklmnopqrstuvwx12345678.apps.googleusercontent.com"


def wait(fn, t=8.0):
    end = time.time() + t
    while time.time() < end:
        if fn():
            return True
        time.sleep(0.05)
    return False


def hit(url, host=None):
    """The browser following the redirect to Luke's listener -> (status, body)."""
    u = urllib.parse.urlsplit(url)
    c = http.client.HTTPConnection(u.hostname, u.port, timeout=5)
    c.putrequest("GET", (u.path or "/") + ("?" + u.query if u.query else ""), skip_host=True)
    c.putheader("Host", host or f"{u.hostname}:{u.port}")
    c.endheaders()
    r = c.getresponse()
    body = r.read().decode("utf-8", "replace")
    c.close()
    return r.status, body, dict(r.getheaders())


def flow():
    return O.public_flow() or {}


# ---------------------------------------------------------------- 1. nothing until a client ID is set
st = O.public_state()
check(not st["providers"]["microsoft"]["ready"] and not st["providers"]["google"]["ready"], "no client ID: no Sign In buttons")
check(luke_prefs.DEFAULTS["oauth_google_client"] == "" and luke_prefs.DEFAULTS["oauth_microsoft_client"] == "", "client IDs empty by default")
r = O.start("microsoft", ["mail"])
check(not r["ok"] and "isn't set up" in r["error"] and not OPENED, f"a sign-in without a client ID is refused, nothing opened ({r})")
check("signin" in C.state() and C.state()["signin"]["providers"]["google"]["ready"] is False, "/connect/state carries the sign-in state")

# ---------------------------------------------------------------- 2. the apps' IDs
r = O.set_clients({"microsoft_client": "not-a-guid"})
check(not r["ok"] and r["field"] == "microsoft_client", "a wrong Microsoft ID is refused")
r = O.set_clients({"google_client": "1234.apps.googleusercontent.com.evil.example"})
check(not r["ok"] and "googleusercontent" in r["error"], "a wrong Google ID is refused")
r = O.set_clients({"microsoft_tenant": "everyone"})
check(not r["ok"], "an unknown Microsoft tenant is refused")
r = O.set_clients({"google_secret": "has spaces in it"})
check(not r["ok"] and not SECRETS, "a malformed Google client secret is refused and not kept")
ok_p, why = luke_prefs.check("oauth_microsoft_client", "nope")
check(not ok_p, "prefs refuse a wrong client ID too (/brain/prefs)")
r = O.set_clients({"microsoft_client": MS_ID, "google_client": G_ID, "microsoft_tenant": "consumers"})
check(r["ok"] and r["providers"]["microsoft"]["ready"] and r["providers"]["google"]["ready"], "good IDs: both buttons offered")
check(r["clients"]["microsoft_tenant"] == "consumers" and r["clients"]["google_secret_set"] is False, "tenant kept; no secret set")
r = O.set_clients({"google_secret": "GOCSPX-abcdefghijklmnop"})
check(r["ok"] and SECRETS.get("oauth_google_secret") == "GOCSPX-abcdefghijklmnop" and r["clients"]["google_secret_set"]
      and "GOCSPX" not in json.dumps(r), "a Google client secret goes to the credential store; the page only learns it is set")
O.set_clients({"google_secret": ""})
check("oauth_google_secret" not in SECRETS, "an empty secret forgets it")

# ---------------------------------------------------------------- 3. where requests may go
check(O.url_ok("microsoft", "https://login.microsoftonline.com/common/oauth2/v2.0/token"), "Microsoft's own https host is allowed")
check(O.url_ok("google", "https://gmail.googleapis.com/gmail/v1/users/me/messages"), "Gmail's own https host is allowed")
check(not O.url_ok("google", "http://oauth2.googleapis.com/token"), "plain http to a provider host is refused")
check(not O.url_ok("microsoft", "https://graph.microsoft.com.evil.example/v1.0/me"), "a look-alike host is refused")
check(not O.url_ok("microsoft", "https://gmail.googleapis.com/x"), "another provider's host is refused for this one")
check(not O.url_ok("google", "https://user:pw@oauth2.googleapis.com/token"), "credentials in the address are refused")
check(not O.url_ok("google", "https://oauth2.googleapis.com:8443/token"), "another port is refused")
check(not O.url_ok("google", "http://127.0.0.1:9/google/token"), "loopback is refused while no stand-in is set")
for bad in ("https://evil.example", "http://10.0.0.1:80", "http://localhost:8000", "http://127.0.0.1", "http://127.0.0.1:99/x"):
    check(not O.use_standin(bad), f"use_standin refuses {bad}")
try:
    O.request("google", "GET", "https://evil.example/x")
    check(False, "a request to another host raises")
except ValueError:
    check(True, "a request to another host raises before anything is sent")

S = standin.Stand()
check(O.use_standin(S.base), "the loopback stand-in is taken")
try:
    st0, _ = O.request("microsoft", "GET", S.base + "/api/microsoft/redirect-me")
    check(st0 == 302 and not any(c["path"] == "/steal" for c in S.calls), "a redirect is never followed")
except OSError as e:
    check(False, f"a redirect is never followed ({e})")

# ---------------------------------------------------------------- 4. Sign In With Microsoft (mail and calendar)
OPENED.clear()
r = O.start("microsoft", ["mail", "calendar"])
check(r["ok"] and r["flow"]["state"] == "waiting" and len(OPENED) == 1, "the sign-in page opens in the browser")
auth = OPENED[-1]
u = urllib.parse.urlsplit(auth)
q = dict(urllib.parse.parse_qsl(u.query))
check(u.path == "/microsoft/authorize", "it opens the authorize endpoint")
check(q["code_challenge_method"] == "S256" and len(q["code_challenge"]) == 43, "PKCE S256 written out")
check(q["redirect_uri"].startswith("http://127.0.0.1:") and q["redirect_uri"].count("/") == 2, f"redirect to 127.0.0.1 on a random port ({q['redirect_uri']})")
check(len(q["state"]) >= 40 and q["client_id"] == MS_ID, "a long random state and the client ID")
sc = q["scope"].split()
check({"openid", "offline_access", "Mail.ReadBasic", "Calendars.Read"} <= set(sc), f"Mail.ReadBasic, Calendars.Read, offline_access ({sc})")
check(not any(s in sc for s in ("Mail.Read", "Mail.ReadWrite", "Mail.Send", "Calendars.ReadWrite")), "no wider mail or calendar scope")
check("client_secret" not in auth and "code_verifier" not in auth, "no secret and no verifier in the address")
port = int(q["redirect_uri"].rsplit(":", 1)[1])
s, body, hdr = hit(f"http://127.0.0.1:{port}/?code=x&state=wrong")
check(s == 400 and flow()["state"] == "waiting", "a wrong state is refused and the sign-in keeps waiting")
check("frame-ancestors 'none'" in hdr.get("Content-Security-Policy", "") and hdr.get("X-Frame-Options") == "DENY", "its page can't be framed")
s, body, _ = hit(f"http://127.0.0.1:{port}/?code=x&state={q['state']}", host="evil.example")
check(s == 400 and flow()["state"] == "waiting", "another Host is refused (DNS rebinding)")
s, body, _ = hit(f"http://127.0.0.1:{port}/favicon.ico")
check(s == 404, "only / is answered")
back, _ = S.consent(auth)
s, body, _ = hit(back)
check(s == 200 and "close this tab" in body, "the right answer: the tab says to go back to Luke")
check(wait(lambda: flow().get("state") == "done"), f"the sign-in finishes ({flow()})")
fl = flow()
check(fl["account"] == "robin@tern-quay.example" and fl["added"] == ["Outlook mail", "Outlook calendar"]
      and "Signed in as robin@tern-quay.example" in fl["msg"], f"signed in as the account, both added ({fl['msg']})")
check(fl["url"] == "", "the sign-in address is no longer handed out")
try:
    hit(back)
    check(False, "the listener closed after the one answer")
except OSError:
    check(True, "the listener closed after the one answer (the code is taken once)")
tok_post = [c for c in S.calls if c["path"] == "/microsoft/token"][-1]["form"]
check(tok_post.get("code_verifier") and "client_secret" not in tok_post and tok_post["redirect_uri"] == q["redirect_uri"],
      "the code is exchanged with the verifier, no secret (a public client)")
gs = O.grants()
check(len(gs) == 1, "one sign-in kept")
gid, g = next(iter(gs.items()))
check(g["provider"] == "microsoft" and g["services"] == ["calendar", "mail"] and g["tenant"] == "consumers", f"the grant ({g})")
stored = json.loads(SECRETS.get("conn_" + gid) or "{}")
check(stored.get("r", "").startswith("RT-") and stored.get("a", "").startswith("AT-"), "the refresh token is in the credential store as conn_<id>")
raw = (SCRATCH / "oauth.json").read_text(encoding="utf-8") + (SCRATCH / "connections.json").read_text(encoding="utf-8")
check("RT-" not in raw and "AT-" not in raw, "no token in Luke's own files")
cs = C.conns()
mail = next(c for c in cs if c["kind"] == "mail")
cal = next(c for c in cs if c["kind"] == "calendar")
check(mail["cfg"]["how"] == "microsoft" and mail["cfg"]["grant"] == gid and mail["cfg"]["user"] == "robin@tern-quay.example"
      and not mail.get("secret"), "the mail connection points at the sign-in")
check(cal["cfg"]["how"] == "microsoft" and "url" not in cal["cfg"], "the calendar connection too")
pub = C.public(mail)
check(pub["signin"] == {"provider": "microsoft", "name": "Microsoft", "account": "robin@tern-quay.example", "needs_signin": False},
      f"the page sees who it is signed in as ({pub.get('signin')})")
check(mail["last"]["ok"] and "1 unread in the Inbox" in mail["last"]["msg"], f"tested before it was kept ({mail['last']})")

# ---------------------------------------------------------------- 5. reading: headers only
S.calls.clear()
block, used = C.fetch("what's in my inbox?", {mail["id"]: "mail"})
check("Kestrel Forge invoice" in block and "Weekly digest" in block and used == [mail["name"]], f"fetch hands over the subjects ({block[-400:]!r} {used})")
block, _ = C.fetch("any new emails?", {mail["id"]: "mail"})
check("Kestrel Forge invoice" in block and "Weekly digest" not in block, "\"new emails\" means unread, as with IMAP")
check("SECRET" not in block, "never a body or a preview")
check("Draft in another folder" not in block, "only the Inbox")
sel = [c["q"].get("$select", [""])[0] for c in S.calls if c["path"].startswith("/api/microsoft/me/mailFolders/inbox/messages")]
check(sel and all("body" not in s.lower() and "preview" not in s.lower() for s in sel), f"every mail request names its fields, none a body ({sel})")
check(all(c["auth"].startswith("Bearer AT-") and not any("token" in k.lower() for k in c["q"]) for c in S.calls if c["path"].startswith("/api/")),
      "the token travels only in the Authorization header")
block, _ = C.fetch("show me the latest email", {mail["id"]: "mail"})
check("never the message itself" in block and "SECRET" not in block, "the newest 'in full' is still only its headers")
specs = C.tool_specs([mail["id"], cal["id"]])
names = [s[0] for s in specs]
check({"search_mail", "read_mail", "calendar_events"} <= set(names), f"tools offered ({names})")
out = C.run_tool("search_mail", {"sender": "kestrel"}, specs)
check("Kestrel Forge invoice" in out and "Weekly digest" not in out, "search by sender, matched on the headers")
out = C.run_tool("search_mail", {"text": "digest"}, specs)
check("Weekly digest" in out and "Kestrel" not in out, "search by words in the subject")
out = C.run_tool("search_mail", {"unread": True}, specs)
check("Kestrel" in out and "digest" not in out, "unread only")
out = C.run_tool("read_mail", {"id": "AAMkAD-msg-0001="}, specs)
check("Subject: Kestrel Forge invoice" in out and "SECRET" not in out and "never the message itself" in out, "read_mail gives headers, never the body")
out = C.run_tool("read_mail", {"id": "AAMkAD-msg-0003="}, specs)
check("outside what you allowed" in out, "a message outside the Inbox is refused by id")
out = C.run_tool("read_mail", {"id": "../../me/sendMail"}, specs)
check("not a message id" in out, "an id that is not one is refused")
C.save_conn({"id": mail["id"], "cfg": {"block": ["@wren-mill.example"]}})
specs = C.tool_specs([mail["id"], cal["id"]])
out = C.run_tool("search_mail", {}, specs)
check("digest" not in out and "Kestrel" in out, f"the block list applies to signed-in mail ({out!r})")
mail = C.get(mail["id"])
check(mail["cfg"]["how"] == "microsoft" and mail["cfg"]["grant"] == gid and mail["cfg"]["block"] == ["@wren-mill.example"],
      "editing keeps the sign-in and changes only what the form may")
r = C.save_conn({"id": mail["id"], "cfg": {"how": "google", "grant": "0" * 12, "user": "x@evil.example", "host": "imap.evil.example"}})
mail = C.get(mail["id"])
check(mail["cfg"]["how"] == "microsoft" and mail["cfg"]["grant"] == gid and mail["cfg"]["user"] == "robin@tern-quay.example",
      "the page can't point a signed-in connection at another sign-in or account")
r = C.save_conn({"kind": "mail", "name": "Fake", "cfg": {"how": "microsoft", "grant": gid, "user": "x"}})
check(not r["ok"] and "Sign In" in r["error"], "a signed-in connection can't be made by /connect/save")
r = C.save_conn({"kind": "calendar", "name": "Fake", "cfg": {"how": "google", "grant": gid}})
check(not r["ok"], "nor a signed-in calendar")

import luke_today  # noqa: E402
items = luke_today._mail_one(C.get(mail["id"]), 2)
check(items and items[0]["subject"] == "Kestrel Forge invoice" and items[0]["tier"] == "person" and items[0]["from_addr"] == "sam@kestrel-forge.example",
      f"Today reads the headers and knows who he wrote to from Sent ({[(i['subject'], i['tier']) for i in items]})")
check(any(c["path"].endswith("/sentitems/messages") and c["q"]["$select"] == ["toRecipients,ccRecipients"] for c in S.calls),
      "Sent: only recipients are asked for")

now = dt.datetime.now().astimezone()
evs = C.calendar_events(now - dt.timedelta(hours=1), now + dt.timedelta(days=4), max_age_s=0)
titles = [e["title"] for e in evs]
check("Stand-up at Heron Yard" in titles and "Tern Quay holiday" in titles and "Cancelled thing" not in titles, f"calendar_events reads Outlook ({titles})")
hol = next(e for e in evs if e["title"] == "Tern Quay holiday")
check(hol["all_day"] and hol["start"].astimezone().hour == 0 and (hol["end"] - hol["start"]).days == 1, "an all-day event is one local day")
su = next(e for e in evs if e["title"] == "Stand-up at Heron Yard")
check(su["where"] == "Room 2" and su["start"].tzinfo is not None, "time and place, aware")
cv = [c for c in S.calls if c["path"] == "/api/microsoft/me/calendarView"]
check(cv and "body" not in cv[-1]["q"]["$select"][0] and cv[-1]["prefer"] == 'outlook.timezone="UTC"', "calendarView names its fields; times in UTC")
block, _ = C.fetch("what's on this week?", {cal["id"]: "calendar"})
check("Stand-up at Heron Yard" in block and "SECRET" not in block, "fetch hands over titles, never the agenda")

# ---------------------------------------------------------------- 6. refresh, rolling tokens, a sign-in refused
old = json.loads(SECRETS["conn_" + gid])
SECRETS["conn_" + gid] = json.dumps(dict(old, e=time.time() - 5))
t = O.access_token(gid)
new = json.loads(SECRETS["conn_" + gid])
check(t != old["a"] and new["r"] != old["r"] and new["r"].startswith("RT-"), "an expired token is refreshed; Microsoft's refresh token rolls")
rf = [c for c in S.calls if c["path"] == "/microsoft/token"][-1]["form"]
check(rf["grant_type"] == "refresh_token" and "Mail.ReadBasic" in rf.get("scope", ""), "the refresh asks for the same scopes")
S.access.clear()
out = C.run_tool("search_mail", {}, specs)
check("Kestrel" in out, "a 401 gets one retry with a fresh token")
check(O.grant(gid)["client"] == MS_ID and O.grant(gid)["tenant"] == "consumers", "the grant keeps the app and tenant it was made with")
saved_prefs = dict(luke_prefs._MEM["d"] or {})
luke_prefs._MEM["d"] = {}                                    # as in `luke_connect.py mcp`, which never loads the prefs
SECRETS["conn_" + gid] = json.dumps(dict(json.loads(SECRETS["conn_" + gid]), e=0))
try:
    O.access_token(gid)
    rf = [c for c in S.calls if c["path"] == "/microsoft/token"][-1]["form"]
    check(rf["client_id"] == MS_ID, "a refresh without the prefs uses the sign-in's own app (Claude's tools process)")
except OSError as e:
    check(False, f"a refresh without the prefs uses the sign-in's own app ({e})")
luke_prefs._MEM["d"] = saved_prefs
S.fail_refresh = "invalid_grant"
S.access.clear()
SECRETS["conn_" + gid] = json.dumps(dict(json.loads(SECRETS["conn_" + gid]), e=0))
r = C.test(mail["id"])
check(not r["ok"] and "Sign in again" in r["error"], f"a refused refresh says sign in again ({r})")
check(O.broken(gid) and C.public(C.get(mail["id"]))["signin"]["needs_signin"], "the sign-in is marked; the page shows Sign In Again")
n = len(S.calls)
C.test(cal["id"])
check(len(S.calls) == n, "a broken sign-in is not tried again")
S.fail_refresh = ""
OPENED.clear()
O.start("microsoft", ["mail"])
back, q2 = S.consent(OPENED[-1])
check("Calendars.Read" not in q2["scope"] and "Mail.ReadBasic" in q2["scope"], "Microsoft asks only for what is added now (incremental)")
hit(back)
check(wait(lambda: flow().get("state") == "done"), f"signing in again works ({flow().get('msg')})")
check(len(O.grants()) == 1 and not O.broken(gid) and O.grant(gid)["services"] == ["calendar", "mail"], "the same account reuses its grant, mended")
check(len([c for c in C.conns() if c["kind"] == "mail"]) == 1, "no second mail connection")

# ---------------------------------------------------------------- 7. Google: calendar first, then mail (no incremental consent)
OPENED.clear()
r = O.start("google", ["calendar"])
gq = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(OPENED[-1]).query))
check("calendar.readonly" in gq["scope"] and "gmail" not in gq["scope"], f"calendar only: no Gmail scope ({gq['scope']})")
check(gq["access_type"] == "offline" and gq["prompt"] == "consent" and gq["code_challenge_method"] == "S256", "offline access, consent, PKCE S256")
check("include_granted_scopes" not in gq, "no incremental flag (not supported for installed apps)")
back, _ = S.consent(OPENED[-1], deny=True)
s, body, _ = hit(back)
check(wait(lambda: flow().get("state") == "failed") and "didn't allow" in flow()["msg"], "Cancel at Google: nothing added, said plainly")
check(not any(g["provider"] == "google" for g in O.grants().values()), "no Google grant kept")
OPENED.clear()
O.start("google", ["calendar"])
back, _ = S.consent(OPENED[-1])
hit(back)
check(wait(lambda: flow().get("state") == "done") and flow()["added"] == ["Google Calendar"], f"Google Calendar added ({flow()})")
ggid = next(k for k, g in O.grants().items() if g["provider"] == "google")
gcal_conn = next(c for c in C.conns() if (c.get("cfg") or {}).get("grant") == ggid)
evs = C.calendar_events(now - dt.timedelta(hours=1), now + dt.timedelta(days=3), max_age_s=0)
gt = [e["title"] for e in evs if e["conn_id"] == gcal_conn["id"]]
check("Yarrow Panel review" in gt and "Stone Under Harbor day" in gt, f"Google events read ({gt})")
gcall = [c for c in S.calls if c["path"] == "/api/gcal/calendars/primary/events"][-1]
check("description" not in gcall["q"]["fields"][0] and gcall["q"]["singleEvents"] == ["true"], "fields= keeps descriptions out; repeats expanded")
OPENED.clear()
O.start("google", ["mail"])
gq = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(OPENED[-1]).query))
check("gmail.metadata" in gq["scope"] and "calendar.readonly" in gq["scope"] and "gmail.readonly" not in gq["scope"],
      "adding mail asks again for both (Google), with gmail.metadata, never gmail.readonly")
S.grant_scope = "openid email https://www.googleapis.com/auth/calendar.readonly"
back, _ = S.consent(OPENED[-1])
hit(back)
check(wait(lambda: flow().get("state") == "failed") and "didn't allow" in flow()["msg"], "Gmail box unticked: no mail connection, said")
S.grant_scope = None
OPENED.clear()
O.start("google", ["mail"])
back, _ = S.consent(OPENED[-1])
hit(back)
check(wait(lambda: flow().get("state") == "done") and flow()["added"] == ["Gmail"], f"Gmail added ({flow()})")
check(len([g for g in O.grants().values() if g["provider"] == "google"]) == 1 and O.grant(ggid)["services"] == ["calendar", "mail"],
      "one Google grant for both")
gmail = next(c for c in C.conns() if c["kind"] == "mail" and c["cfg"].get("how") == "google")
S.calls.clear()
block, _ = C.fetch("what's in my inbox?", {gmail["id"]: "mail"})
check("Saltmarsh survey results" in block and "This week at Atlas" in block and "Re: survey" not in block and "SECRET" not in block,
      f"Gmail: Inbox headers only, never the body, not Sent ({block[-500:]!r})")
check(not any("q" in c["q"] for c in S.calls) and all(c["q"].get("format") == ["metadata"] for c in S.calls if "/messages/" in c["path"]),
      "never `q` (gmail.metadata refuses it), always format=metadata")
gspecs = C.tool_specs([gmail["id"]])
check("Saltmarsh" in C.run_tool("search_mail", {"sender": "orrin"}, gspecs), "Gmail search by sender on the headers")
check("outside what you allowed" in C.run_tool("read_mail", {"id": "18c0000000000003"}, gspecs), "a Sent message is refused by id")
gi = luke_today._mail_one(gmail, 2)
tiers = {i["subject"]: i["tier"] for i in gi}
check(tiers.get("Saltmarsh survey results") == "person" and tiers.get("This week at Atlas") == "fyi", f"Today's tiers from Gmail headers ({tiers})")

# ---------------------------------------------------------------- 8. Disconnect
S.revoked.clear()
r = C.remove(gmail["id"])
check(r["ok"] and not S.revoked and O.grant(ggid), "removing Gmail keeps the sign-in while Google Calendar uses it")
grt = json.loads(SECRETS["conn_" + ggid])["r"]
r = C.remove(gcal_conn["id"])
check(r["ok"] and r.get("revoked") and S.revoked == [grt], "the last Google connection revokes the refresh token at Google")
check(not O.grant(ggid) and "conn_" + ggid not in SECRETS, "its tokens and grant are gone")
r = C.remove(cal["id"])
check(r["ok"] and O.grant(gid) and "note" not in r, "Outlook calendar removed; the mail still uses the sign-in")
r = C.remove(mail["id"])
check(r["ok"] and not r.get("revoked") and "account.live.com/consent/Manage" in r.get("note", ""), "Microsoft: no revoke endpoint, the note says where")
check(not O.grants() and not [k for k in SECRETS if k.startswith("conn_")], "nothing left behind")

# ---------------------------------------------------------------- 9. cancel, timeout, no refresh token, client secret
OPENED.clear()
O.start("google", ["calendar"])
gq = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(OPENED[-1]).query))
gport = int(gq["redirect_uri"].rsplit(":", 1)[1])
r = O.cancel()
check(r["flow"]["state"] == "cancelled", "Cancel stops the sign-in")


def closed(p):
    try:
        hit(f"http://127.0.0.1:{p}/?state=x")
        return False
    except OSError:
        return True


check(wait(lambda: closed(gport)), "Cancel closes the listener's port")
O.start("google", ["calendar"])
O._FLOW["cur"]["t"] -= O.FLOW_S + 1
check(flow()["state"] == "failed" and "five minutes" in flow()["msg"], "a sign-in nobody finishes stops after five minutes")
S.no_refresh_token = True
OPENED.clear()
O.start("microsoft", ["calendar"])
back, _ = S.consent(OPENED[-1])
hit(back)
check(wait(lambda: flow().get("state") == "failed") and "no lasting sign-in" in flow()["msg"] and not O.grants(),
      "no refresh token: nothing kept, said")
S.no_refresh_token = False
S.google_secret = "GOCSPX-abcdefghijklmnop"
O.set_clients({"google_secret": "GOCSPX-abcdefghijklmnop"})
OPENED.clear()
O.start("google", ["calendar"])
back, _ = S.consent(OPENED[-1])
hit(back)
check(wait(lambda: flow().get("state") == "done"), "a Google client secret, when pasted, goes with the exchange")
check("GOCSPX" not in OPENED[-1], "never in the browser's address")
O.start("google", ["calendar"])
r = O.start("nobody", ["mail"])
check(not r["ok"], "an unknown provider is refused")
r = O.start("google", ["notes"])
check(not r["ok"] and "Choose" in r["error"], "only mail and calendar")
check(flow()["state"] == "waiting", "(a new sign-in ended the old)")
O.cancel()

# ---------------------------------------------------------------- 10. routes and the log
r = C.post("/connect/signin/state", {})
check(r["ok"] and "providers" in r and "flow" in r, "POST /connect/signin/state")
r = C.post("/connect/signin/apps", {"microsoft_client": ""})
check(r["ok"] and not r["providers"]["microsoft"]["ready"], "clearing the Microsoft ID hides its button")
r = C.post("/connect/signin", {"provider": "microsoft", "services": ["mail"]})
check(not r["ok"], "and refuses its sign-in")
log = (SCRATCH / "connect.log").read_text(encoding="utf-8")
check("signin" in log and "RT-" not in log and "AT-" not in log and "robin@" not in log and "Kestrel" not in log,
      "connect.log: steps and times, never a token, an address or a subject")
import luke_connect_mail as M  # noqa: E402
check(M.problem({"how": "google", "grant": "abcdefabcdef"}) == "That sign-in is gone. Sign in again.", "a connection whose sign-in is gone says so")
check(CLOUD.signed({"how": "microsoft"}) and not CLOUD.signed({"how": "ics"}), "signed() tells them apart")

S.close()
O.use_standin("")
shutil.rmtree(SCRATCH, ignore_errors=True)
print(f"\n{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
