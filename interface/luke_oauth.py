"""Sign-in connections (1.3.1): a Microsoft or Google account read through the provider's own sign-in page instead of
an app password or a pasted calendar link. Read only, like every connection (luke_connect.py); the readers are in
luke_connect_cloud.py.

Who owns the app registration is the user's choice (docs/oauth-setup.md): the client IDs are prefs
(`oauth_google_client`, `oauth_microsoft_client`, `oauth_microsoft_tenant`) and empty by default. With no client ID
the Sign In buttons stay hidden and the app-password and pasted-link ways stay as they were. Google's Desktop client
secret, if the user pastes one, is kept in luke_secrets as `oauth_google_secret` (Google calls a desktop client public:
the secret protects nothing, PKCE protects the code).

The flow (RFC 8252, a desktop app with the system browser):
  start()   picks a random port on 127.0.0.1, makes a `state` and a PKCE verifier (S256, always written out: Google
            reads a missing method as "plain"), opens the provider's sign-in page in the default browser and waits
            FLOW_S for the one answer. Only a request to that port's "/", with Host 127.0.0.1:<port> and the same
            `state` (compared in constant time), is taken; the code is taken once, then the listener closes.
  _finish() exchanges the code (with the verifier) at the provider's token endpoint, reads the account's address from
            the id_token that came back on that TLS connection, keeps the refresh token in luke_secrets as
            conn_<grant id> (JSON {r, a, e}: refresh, access, expiry) and adds the mail and/or calendar connection.
  access_token(gid)  the cached access token, refreshed when it has under a minute left (Microsoft's refresh tokens
            roll: the new one replaces the old). A refresh the provider refuses marks the sign-in `broken`: the
            connection then says "Sign in again" and nothing more is tried.
  disconnect(gid)    Google: the token is revoked at oauth2.googleapis.com/revoke. Microsoft has no revoke endpoint
            for an app: the tokens are forgotten here and the note says where he removes Luke's access himself.

Scopes, narrowest that work (eval/signin_research/facts.json):
  Microsoft  openid email offline_access + Mail.ReadBasic (no body, no preview, no attachments) and/or Calendars.Read.
             Asked per service: Microsoft lets an app ask for more later.
  Google     openid email + gmail.metadata (headers and labels, never a body) and/or calendar.readonly. Google does not
             do incremental consent for installed apps, so adding mail later asks again for both.

Where requests go: only to the providers' fixed hosts over https (HOSTS), never following a redirect, and a token only
ever in a header. Tests point every endpoint at a stand-in with use_standin("http://127.0.0.1:<port>") or
LUKE_OAUTH_STANDIN; anything but a loopback http address is refused there. Nothing here logs a token, a code, an
address or a subject: logs/connect.log gets the provider, the step and the time taken.

State: interface/luke_oauth.json (git-ignored; LUKE_OAUTH_STORE for tests): the grants, never a token.
"""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets as _secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
STORE = Path(os.environ.get("LUKE_OAUTH_STORE") or HERE / "luke_oauth.json")
FLOW_S = 300                    # how long a sign-in waits for the browser
TIMEOUT = 20
MAX_BODY = 4 * 1024 * 1024
SERVICES = ("mail", "calendar")
TENANTS = ("common", "consumers", "organizations")

PROVIDERS = {
    "microsoft": {
        "name": "Microsoft",
        "authorize": "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/authorize",
        "token": "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token",
        "revoke": "",
        "hosts": ("login.microsoftonline.com", "graph.microsoft.com"),
        "base": ["openid", "email", "offline_access"],
        "scopes": {"mail": ["Mail.ReadBasic"], "calendar": ["Calendars.Read"]},
        "names": {"mail": "Outlook mail", "calendar": "Outlook calendar"},
        "issuer": "",            # per tenant; checked only when the answer carries one (RFC 9207)
        "manage": "Microsoft has no way for an app to give up its own access. To remove Luke's access fully, open "
                  "account.live.com/consent/Manage (a personal account) or myapps.microsoft.com (work or school).",
    },
    "google": {
        "name": "Google",
        "authorize": "https://accounts.google.com/o/oauth2/v2/auth",
        "token": "https://oauth2.googleapis.com/token",
        "revoke": "https://oauth2.googleapis.com/revoke",
        "hosts": ("accounts.google.com", "oauth2.googleapis.com", "www.googleapis.com", "gmail.googleapis.com"),
        "base": ["openid", "email"],
        "scopes": {"mail": ["https://www.googleapis.com/auth/gmail.metadata"],
                   "calendar": ["https://www.googleapis.com/auth/calendar.readonly"]},
        "names": {"mail": "Gmail", "calendar": "Google Calendar"},
        "issuer": "https://accounts.google.com",
        "manage": "",
    },
}
API = {"microsoft": "https://graph.microsoft.com/v1.0", "gmail": "https://gmail.googleapis.com/gmail/v1",
       "gcal": "https://www.googleapis.com/calendar/v3"}
API_OWNER = {"microsoft": "microsoft", "gmail": "google", "gcal": "google"}
GOOGLE_CLIENT_RE = re.compile(r"[0-9]{4,24}-[0-9a-z]{16,48}\.apps\.googleusercontent\.com")
GOOGLE_SECRET_RE = re.compile(r"[A-Za-z0-9_-]{10,100}")
GUID_RE = re.compile(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}")
GID_RE = re.compile(r"[0-9a-f]{12}")
_STANDIN = {"base": ""}
_LOCK = threading.RLock()
_TOK_LOCKS = {}
_FLOW = {"cur": None}


class SignInNeeded(OSError):
    """The provider no longer accepts Luke's sign-in (or it was never finished): he signs in again."""


# ---------- where requests may go ----------
def use_standin(base):
    """Tests: every endpoint at `base`/<provider>/<what>. Only http://127.0.0.1:<port> is taken ("" turns it off).
    -> True when taken."""
    base = str(base or "").rstrip("/")
    if not base:
        _STANDIN["base"] = ""
        return True
    if not re.fullmatch(r"http://127\.0\.0\.1:\d{2,5}", base):
        return False
    _STANDIN["base"] = base
    return True


if os.environ.get("LUKE_OAUTH_STANDIN"):
    use_standin(os.environ["LUKE_OAUTH_STANDIN"])


def tenant():
    t = _pref("oauth_microsoft_tenant") or "common"
    return t if t in TENANTS else "common"


def endpoint(provider, what, tenant_=None):
    """authorize | token | revoke for a provider (Microsoft's under `tenant_`, else the pref); or an API base:
    microsoft | gmail | gcal (provider=None)."""
    b = _STANDIN["base"]
    if provider is None:
        return f"{b}/api/{what}" if b else API[what]
    if b:
        return f"{b}/{provider}/{what}" if (what != "revoke" or PROVIDERS[provider]["revoke"]) else ""
    t = tenant_ if tenant_ in TENANTS else tenant()
    return PROVIDERS[provider][what].replace("{tenant}", t)


def url_ok(provider, url):
    """A request may go to `url` for this provider: https to one of its fixed hosts (default port), or the loopback
    stand-in tests set. Nothing else, ever."""
    try:
        u = urllib.parse.urlsplit(str(url))
        port = u.port
    except ValueError:
        return False
    if u.username or u.password:
        return False
    if u.scheme == "https" and (u.hostname or "") in PROVIDERS[provider]["hosts"] and port in (None, 443):
        return True
    b = _STANDIN["base"]
    return bool(b) and u.scheme == "http" and str(url).startswith(b + "/")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):   # a token never follows a redirect
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def request(provider, method, url, form=None, token="", headers=None):
    """One request to a provider. -> (status, parsed JSON dict or {}). Raises ValueError for an address it may not go
    to, OSError when the provider cannot be reached."""
    if not url_ok(provider, url):
        raise ValueError("refused: not one of the provider's own addresses")
    data = urllib.parse.urlencode(form).encode("ascii") if form is not None else None
    h = {"Accept": "application/json", "User-Agent": "LUKE-signin/1"}
    if data is not None:
        h["Content-Type"] = "application/x-www-form-urlencoded"
    if token:
        h["Authorization"] = "Bearer " + token
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with _OPENER.open(req, timeout=TIMEOUT) as r:
            status, raw = r.status, r.read(MAX_BODY + 1)
    except urllib.error.HTTPError as e:
        status = e.code
        try:
            raw = e.read(MAX_BODY + 1)
        except OSError:
            raw = b""
    if len(raw) > MAX_BODY:
        raise OSError("the answer was too large")
    try:
        body = json.loads(raw.decode("utf-8", "replace")) if raw else {}
    except ValueError:
        body = {}
    return status, body if isinstance(body, dict) else {}


def _log(line):
    try:
        import luke_connect
        luke_connect._log("signin " + line)
    except Exception:  # noqa: BLE001
        pass


# ---------- settings: whose app ----------
def _pref(key):
    try:
        import luke_prefs
        v = luke_prefs.load().get(key)
        return v if isinstance(v, str) else ""
    except Exception:  # noqa: BLE001
        return ""


def client_id(provider):
    v = _pref({"google": "oauth_google_client", "microsoft": "oauth_microsoft_client"}[provider]).strip()
    ok = GOOGLE_CLIENT_RE.fullmatch(v) if provider == "google" else GUID_RE.fullmatch(v)
    return v if ok else ""


def _google_secret():
    try:
        import luke_secrets
        return luke_secrets.get("oauth_google_secret")
    except Exception:  # noqa: BLE001
        return ""


def valid_client(provider, value):
    """-> "" or why it is not a client ID (prefs' check, and the page's form)."""
    v = str(value or "").strip()
    if not v:
        return ""
    if provider == "google" and not GOOGLE_CLIENT_RE.fullmatch(v):
        return "A Google client ID ends in .apps.googleusercontent.com."
    if provider == "microsoft" and not GUID_RE.fullmatch(v):
        return "A Microsoft application (client) ID looks like 1234abcd-12ab-34cd-56ef-1234567890ab."
    return ""


def set_clients(d):
    """POST /connect/signin/apps {google_client?, google_secret?, microsoft_client?, microsoft_tenant?}: whose sign-in
    app Luke uses. Each field given is checked first; nothing is saved when one is wrong. "" clears it."""
    import luke_prefs
    import luke_secrets
    d = d if isinstance(d, dict) else {}
    for prov, key in (("google", "google_client"), ("microsoft", "microsoft_client")):
        if key in d:
            if not isinstance(d[key], str):
                return {"ok": False, "error": "That is not a client ID."}
            why = valid_client(prov, d[key])
            if why:
                return {"ok": False, "error": why, "field": key}
    if "microsoft_tenant" in d and d["microsoft_tenant"] not in TENANTS:
        return {"ok": False, "error": "Accounts are common, consumers or organizations.", "field": "microsoft_tenant"}
    sec = d.get("google_secret")
    if sec is not None and (not isinstance(sec, str) or (sec.strip() and not GOOGLE_SECRET_RE.fullmatch(sec.strip()))):
        return {"ok": False, "error": "That doesn't look like a Google client secret.", "field": "google_secret"}
    if "google_client" in d:
        luke_prefs.set("oauth_google_client", d["google_client"].strip())
    if "microsoft_client" in d:
        luke_prefs.set("oauth_microsoft_client", d["microsoft_client"].strip())
    if "microsoft_tenant" in d:
        luke_prefs.set("oauth_microsoft_tenant", d["microsoft_tenant"])
    if isinstance(sec, str):
        try:
            if sec.strip():
                luke_secrets.put("oauth_google_secret", sec.strip())
            else:
                luke_secrets.forget("oauth_google_secret")
        except (OSError, ValueError, KeyError):
            return {"ok": False, "error": "The client secret couldn't be kept safely on this PC."}
    _log("apps changed " + ",".join(sorted(k for k in d if k in ("google_client", "google_secret", "microsoft_client", "microsoft_tenant"))))
    return {"ok": True, **public_state()}


# ---------- grants (one per signed-in account) ----------
def _load():
    try:
        d = json.loads(STORE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(d):
    import luke_platform
    if not luke_platform.write_private(STORE, json.dumps(d, indent=1)):
        raise OSError("could not save the sign-ins")


def grants():
    g = _load().get("grants")
    return {k: v for k, v in g.items() if GID_RE.fullmatch(str(k)) and isinstance(v, dict)} if isinstance(g, dict) else {}


def grant(gid):
    return grants().get(str(gid or ""))


def _put_grant(gid, rec):
    with _LOCK:
        d = _load()
        g = d.get("grants") if isinstance(d.get("grants"), dict) else {}
        if rec is None:
            g.pop(gid, None)
        else:
            g[gid] = rec
        d["grants"] = g
        _save(d)


def _mark(gid, **kw):
    with _LOCK:
        rec = grant(gid)
        if rec:
            rec.update(kw)
            _put_grant(gid, rec)


def _secret_name(gid):
    return "conn_" + gid


def _tokens(gid):
    import luke_secrets
    try:
        d = json.loads(luke_secrets.get(_secret_name(gid)) or "{}")
    except (ValueError, KeyError):
        d = {}
    return d if isinstance(d, dict) else {}


def _keep_tokens(gid, tok):
    import luke_secrets
    luke_secrets.put(_secret_name(gid), json.dumps(tok))


def scopes(provider, services):
    p = PROVIDERS[provider]
    out = list(p["base"])
    for s in SERVICES:
        if s in services:
            out += p["scopes"][s]
    return out


def account_of(gid):
    return (grant(gid) or {}).get("account") or ""


def broken(gid):
    g = grant(gid)
    return (not g) or bool(g.get("broken"))


# ---------- the sign-in itself ----------
def _b64url(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def challenge(verifier):
    return _b64url(hashlib.sha256(verifier.encode("ascii")).digest())


PAGE = ('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
        '<title>Luke</title><body style="font:17px/1.5 system-ui,sans-serif;margin:12vh auto;max-width:30em;padding:0 16px;'
        'color:#1d1d1f;background:#fff"><h1 style="font-size:22px">{head}</h1><p>{text}</p></body></html>')


class _Catch(BaseHTTPRequestHandler):
    server_version = "LUKE"
    sys_version = ""

    def log_message(self, *a):          # nothing about the request is written anywhere
        pass

    def _page(self, code, head, text):
        body = PAGE.format(head=head, text=text).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; "
                                                    "base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        fl = self.server.flow
        host = (self.headers.get("Host") or "").strip().lower()
        if host != f"127.0.0.1:{self.server.server_port}":
            return self._page(400, "Not for this address", "Luke only answers on 127.0.0.1.")
        u = urllib.parse.urlsplit(self.path)
        if u.path != "/":
            return self._page(404, "Nothing here", "This address only takes Luke's sign-in.")
        q = urllib.parse.parse_qs(u.query, keep_blank_values=True)
        one = lambda k: (q.get(k) or [""])[0]   # noqa: E731
        st = one("state")
        if not st or not hmac.compare_digest(st.encode("utf-8", "replace"), fl["state"].encode("ascii")):
            fl["bad"] += 1
            if fl["bad"] >= 5:
                _end(fl, "failed", "The sign-in got answers Luke didn't start, so he stopped it. Try again.")
            return self._page(400, "Not this sign-in", "This isn't the sign-in Luke started. Go back to Luke and try again.")
        with _LOCK:
            if fl["taken"] or fl["state_now"] not in ("waiting",):
                return self._page(410, "Already used", "Luke has already taken this sign-in. You can close this tab.")
            fl["taken"] = True
        iss = one("iss")
        want = PROVIDERS[fl["provider"]]["issuer"]
        if iss and want and not _STANDIN["base"] and iss != want:
            _end(fl, "failed", "The answer came from somewhere other than " + PROVIDERS[fl["provider"]]["name"] + ".")
            return self._page(400, "Not signed in", "The answer didn't come from the right place. Go back to Luke.")
        if one("error"):
            err = one("error")
            msg = ("You didn't allow it, so nothing was added." if err == "access_denied"
                   else "The sign-in page said no (" + re.sub(r"[^a-z_]", "", err)[:40] + ").")
            _end(fl, "failed", msg)
            return self._page(200, "Not signed in", msg + " You can close this tab.")
        code = one("code")
        if not code or len(code) > 4096:
            _end(fl, "failed", "The sign-in page sent no code.")
            return self._page(400, "Not signed in", "No code came back. Go back to Luke and try again.")
        fl["state_now"] = "exchanging"
        self._page(200, "Luke has it", "You can close this tab and go back to Luke.")
        threading.Thread(target=_finish, args=(fl, code), name="luke-signin", daemon=True).start()


def _close(fl):
    srv = fl.get("srv")
    fl["srv"] = None
    if srv is not None:
        def stop():
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:  # noqa: BLE001
                pass
        threading.Thread(target=stop, daemon=True).start()


def _end(fl, state, msg, **kw):
    with _LOCK:
        if fl["state_now"] in ("done", "failed", "cancelled"):
            return
        fl.update(state_now=state, msg=msg, t_end=time.time(), **kw)
    _close(fl)
    _log(f"{fl['provider']} {state} {int(time.time() - fl['t'])} s")


def _open_browser(url):
    import luke_platform
    return luke_platform.open_page(url, app=False)


OPEN = {"fn": _open_browser}          # tests swap in a stand-in browser


def start(provider, services):
    """POST /connect/signin {provider, services}: open the provider's sign-in page in the default browser. One sign-in
    at a time (a new one ends the old). -> {ok, flow} | {ok: False, error}."""
    if provider not in PROVIDERS:
        return {"ok": False, "error": "Luke can sign in to Microsoft or Google."}
    services = [s for s in SERVICES if isinstance(services, list) and s in services]
    if not services:
        return {"ok": False, "error": "Choose email, calendar or both."}
    cid = client_id(provider)
    if not cid:
        return {"ok": False, "error": f"Sign-in with {PROVIDERS[provider]['name']} isn't set up on this PC yet."}
    want = list(services)
    if provider == "google":                 # no incremental consent for installed apps: ask for all at once
        for g in grants().values():
            if g.get("provider") == "google" and not g.get("broken"):
                want += [s for s in g.get("services") or [] if s in SERVICES and s not in want]
    cancel()
    try:
        srv = HTTPServer(("127.0.0.1", 0), _Catch)
    except OSError:
        return {"ok": False, "error": "Luke couldn't open a port on this PC for the sign-in."}
    port = srv.server_port
    verifier = _secrets.token_urlsafe(64)
    fl = {"id": _secrets.token_hex(6), "provider": provider, "services": services, "asked": want, "state": _secrets.token_urlsafe(32),
          "verifier": verifier, "redirect": f"http://127.0.0.1:{port}", "client": cid, "t": time.time(), "state_now": "waiting",
          "msg": "", "taken": False, "bad": 0, "srv": srv, "account": "", "added": [], "note": "",
          "tenant": tenant() if provider == "microsoft" else ""}
    params = {"client_id": cid, "response_type": "code", "redirect_uri": fl["redirect"], "scope": " ".join(scopes(provider, want)),
              "state": fl["state"], "code_challenge": challenge(verifier), "code_challenge_method": "S256"}
    if provider == "google":
        params.update(access_type="offline", prompt="consent")
    else:
        params.update(response_mode="query", prompt="select_account")
    fl["url"] = endpoint(provider, "authorize") + "?" + urllib.parse.urlencode(params)
    if not url_ok(provider, fl["url"]):
        srv.server_close()
        return {"ok": False, "error": "Refused: the sign-in page isn't at the provider's own address."}
    srv.flow = fl
    srv.timeout = 1
    with _LOCK:
        _FLOW["cur"] = fl
    threading.Thread(target=_serve, args=(fl,), name="luke-signin-listen", daemon=True).start()
    try:
        how = OPEN["fn"](fl["url"])
    except Exception:  # noqa: BLE001
        how = ""
    fl["opened"] = bool(how)
    _log(f"{provider} started {'+'.join(want)}")
    return {"ok": True, "flow": public_flow()}


def _serve(fl):
    srv = fl.get("srv")
    if srv is None:
        return
    try:
        srv.serve_forever(poll_interval=0.25)
    except Exception:  # noqa: BLE001
        pass


def _watch():
    """Ends a sign-in nobody finished within FLOW_S (called from public_flow and the server's polls)."""
    fl = _FLOW["cur"]
    if fl and fl["state_now"] == "waiting" and time.time() - fl["t"] > FLOW_S:
        _end(fl, "failed", "Nothing came back from the browser in five minutes, so Luke stopped waiting.")


def cancel():
    fl = _FLOW["cur"]
    if fl and fl["state_now"] == "waiting":
        _end(fl, "cancelled", "Stopped.")
    return {"ok": True, "flow": public_flow()}


def public_flow():
    _watch()
    fl = _FLOW["cur"]
    if not fl:
        return None
    return {"id": fl["id"], "provider": fl["provider"], "services": list(fl["services"]), "state": fl["state_now"], "msg": fl["msg"],
            "account": fl.get("account") or "", "added": list(fl.get("added") or []), "note": fl.get("note") or "",
            "url": fl["url"] if fl["state_now"] == "waiting" else "", "opened": bool(fl.get("opened")),
            "left_s": max(0, int(FLOW_S - (time.time() - fl["t"]))) if fl["state_now"] == "waiting" else 0}


def _claims(id_token):
    """The id_token's claims. It came straight from the token endpoint over TLS (OpenID Connect Core 3.1.3.7), so it
    is read, not verified; it only names the account."""
    try:
        part = str(id_token).split(".")[1]
        d = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)).decode("utf-8"))
        return d if isinstance(d, dict) else {}
    except (IndexError, ValueError, UnicodeDecodeError):
        return {}


def _token_form(provider, form):
    if provider == "google":
        sec = _google_secret()
        if sec:
            form["client_secret"] = sec
    return form


def _finish(fl, code):
    provider = fl["provider"]
    t0 = time.time()
    try:
        form = _token_form(provider, {"grant_type": "authorization_code", "code": code, "redirect_uri": fl["redirect"],
                                      "client_id": fl["client"], "code_verifier": fl["verifier"]})
        if provider == "microsoft":
            form["scope"] = " ".join(scopes(provider, fl["asked"]))
        status, r = request(provider, "POST", endpoint(provider, "token", fl.get("tenant")), form=form)
        if status != 200 or not r.get("access_token"):
            err = re.sub(r"[^a-z_]", "", str(r.get("error") or ""))[:40]
            _log(f"{provider} exchange refused {status} {err}")
            return _end(fl, "failed", f"{PROVIDERS[provider]['name']} didn't accept the sign-in ({err or status}). Try again.")
        if not r.get("refresh_token"):
            return _end(fl, "failed", f"{PROVIDERS[provider]['name']} gave no lasting sign-in, so Luke would lose access within the hour. Try again.")
        c = _claims(r.get("id_token"))
        if c and c.get("aud") not in (fl["client"], [fl["client"]]):
            return _end(fl, "failed", "The sign-in was for a different app, so Luke didn't keep it.")
        account = str(c.get("email") or c.get("preferred_username") or c.get("upn") or "").strip()[:200]
        granted = str(r.get("scope") or "")
        asked = [s for s in SERVICES if s in fl["asked"]]
        if granted:                          # what he actually allowed (Google lets him untick a box)
            short = lambda s: s.rsplit("/", 1)[-1].lower()   # noqa: E731
            gots = {short(x) for x in granted.split()}
            asked = [s for s in asked if all(short(x) in gots for x in PROVIDERS[provider]["scopes"][s])]
        services = [s for s in fl["services"] if s in asked]
        if not services:
            return _end(fl, "failed", "You signed in but didn't allow Luke to read that, so nothing was added.")
        gid = next((k for k, g in grants().items() if g.get("provider") == provider and account
                    and str(g.get("account") or "").lower() == account.lower()), None) or _secrets.token_hex(6)
        old = grant(gid) or {}
        keep_old = [s for s in old.get("services") or [] if s in asked or provider == "microsoft"]
        rec = {"provider": provider, "account": account, "services": sorted(set(keep_old + asked) & set(SERVICES)),
               "made": old.get("made") or time.time(), "signed": time.time(), "broken": False,
               "client": fl["client"]}       # a refresh must use the app that signed in (also from `luke_connect.py mcp`,
        if provider == "microsoft":          # which never loads the prefs)
            rec["tenant"] = fl.get("tenant") or tenant()
        _keep_tokens(gid, {"r": r["refresh_token"], "a": r["access_token"], "e": time.time() + int(r.get("expires_in") or 3600)})
        _put_grant(gid, rec)
        import luke_connect
        added = luke_connect.add_signed_in(provider, gid, account, services)
        names = [a["name"] for a in added if a.get("ok")]
        bad = [a for a in added if not a.get("ok")]
        who = account or f"your {PROVIDERS[provider]['name']} account"
        msg = f"Signed in as {who}." + (" Added " + " and ".join(names) + "." if names else "")
        if bad:
            msg += " " + " ".join(a.get("error") or "" for a in bad)
        _log(f"{provider} signed in {'+'.join(services)} {int((time.time() - t0) * 1000)} ms")
        _end(fl, "done" if names or not bad else "failed", msg.strip(), account=account, added=names)
    except Exception as e:  # noqa: BLE001  (a sign-in must never take the server down)
        _log(f"{provider} exchange failed {type(e).__name__}")
        _end(fl, "failed", f"The sign-in didn't finish ({type(e).__name__}). Try again.")


# ---------- using a sign-in ----------
def _lock(gid):
    with _LOCK:
        return _TOK_LOCKS.setdefault(gid, threading.Lock())


def access_token(gid, fresh=False):
    """A working access token for this sign-in. Raises SignInNeeded when he must sign in again, OSError when the
    provider can't be reached."""
    g = grant(gid)
    if not g:
        raise SignInNeeded("That sign-in is gone. Sign in again.")
    provider = g.get("provider")
    if provider not in PROVIDERS:
        raise SignInNeeded("That sign-in is gone. Sign in again.")
    if g.get("broken"):
        raise SignInNeeded(f"{PROVIDERS[provider]['name']} no longer accepts Luke's sign-in. Sign in again.")
    with _lock(gid):
        tok = _tokens(gid)
        if not fresh and tok.get("a") and float(tok.get("e") or 0) - 60 > time.time():
            return tok["a"]
        cid = str(g.get("client") or "")       # the app this sign-in was made with
        if not (GOOGLE_CLIENT_RE if provider == "google" else GUID_RE).fullmatch(cid):
            cid = client_id(provider)
        if not cid or not tok.get("r"):
            raise SignInNeeded(f"Sign-in with {PROVIDERS[provider]['name']} isn't set up on this PC any more.")
        form = _token_form(provider, {"grant_type": "refresh_token", "refresh_token": tok["r"], "client_id": cid})
        if provider == "microsoft":
            form["scope"] = " ".join(scopes(provider, g.get("services") or []))
        status, r = request(provider, "POST", endpoint(provider, "token", g.get("tenant")), form=form)
        if status != 200 or not r.get("access_token"):
            err = str(r.get("error") or "")
            _log(f"{provider} refresh refused {status} {re.sub(r'[^a-z_]', '', err)[:40]}")
            if status in (400, 401) and err in ("invalid_grant", "interaction_required", "consent_required", "invalid_client",
                                                 "unauthorized_client", "invalid_scope", ""):
                _mark(gid, broken=True)
                raise SignInNeeded(f"{PROVIDERS[provider]['name']} no longer accepts Luke's sign-in. Sign in again.")
            raise OSError(f"the sign-in service answered {status}")
        new = {"r": r.get("refresh_token") or tok["r"], "a": r["access_token"], "e": time.time() + int(r.get("expires_in") or 3600)}
        _keep_tokens(gid, new)
        return new["a"]


def api_get(gid, url, params=None, headers=None):
    """GET one API address with this sign-in's token (in the header only). One retry with a fresh token on a 401.
    -> the JSON answer. Raises SignInNeeded, or OSError with the status for anything but 200."""
    g = grant(gid) or {}
    provider = g.get("provider")
    if provider not in PROVIDERS:
        raise SignInNeeded("That sign-in is gone. Sign in again.")
    full = url + ("?" + urllib.parse.urlencode(params, doseq=True) if params else "")
    for attempt in (0, 1):
        status, body = request(provider, "GET", full, token=access_token(gid, fresh=bool(attempt)), headers=headers)
        if status == 200:
            return body
        if status == 401 and attempt == 0:
            continue
        err = body.get("error")
        code = (err.get("code") if isinstance(err, dict) else err) or ""
        raise OSError(f"{PROVIDERS[provider]['name']} answered {status}" + (f" ({re.sub(r'[^A-Za-z_]', '', str(code))[:40]})" if code else ""))
    raise OSError("unreachable")


def disconnect(gid):
    """Forget a sign-in: revoke it where the provider allows (Google), forget its tokens and the grant. Never raises.
    -> {ok, revoked, note}."""
    g = grant(gid)
    if not g:
        return {"ok": True, "revoked": False, "note": ""}
    provider = g.get("provider")
    revoked, note = False, ""
    tok = _tokens(gid)
    if provider == "google":
        url = endpoint("google", "revoke")
        t = tok.get("r") or tok.get("a")
        if url and t:
            try:
                status, _ = request("google", "POST", url, form={"token": t})
                revoked = status == 200
            except (OSError, ValueError):
                revoked = False
        if not revoked:
            note = "Google didn't confirm it let go of Luke's access. You can remove it at myaccount.google.com/permissions."
    elif provider == "microsoft":
        note = PROVIDERS["microsoft"]["manage"]
    import luke_secrets
    try:
        luke_secrets.forget(_secret_name(gid))
    except KeyError:
        pass
    with _lock(gid):
        _put_grant(gid, None)
    _log(f"{provider} disconnected revoked={revoked}")
    return {"ok": True, "revoked": revoked, "note": note}


def public_state():
    """What the page sees: which providers have a client ID (the Sign In buttons), the IDs themselves (not secret),
    whether a Google client secret is kept (never the secret), and the sign-in under way."""
    ids = {p: client_id(p) for p in PROVIDERS}
    return {"providers": {p: {"name": PROVIDERS[p]["name"], "ready": bool(ids[p])} for p in PROVIDERS},
            "clients": {"google_client": _pref("oauth_google_client"), "microsoft_client": _pref("oauth_microsoft_client"),
                        "microsoft_tenant": tenant(), "google_secret_set": bool(_google_secret())},
            "flow": public_flow()}
