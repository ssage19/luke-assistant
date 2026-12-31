"""Hosted MCP servers as Luke's connections (1.3.1): a Model Context Protocol server on the internet (Notion, Linear,
Sentry…), reached over Streamable HTTP, with the MCP sign-in (OAuth 2.1 for a public client).

Sign-in, in the order the MCP authorization spec gives it:
  1. The server is asked without a token; its 401 names its Protected Resource Metadata (RFC 9728) in WWW-Authenticate,
     else the well-known addresses are tried (path first, then the root).
  2. The authorization server's metadata (RFC 8414, then OpenID discovery), whose `issuer` must be the one named.
     A server that does not list S256 under code_challenge_methods_supported is refused (no plain PKCE, ever).
  3. A client id: a Client ID Metadata Document when Luke has one published (CIMD_URL, empty for now) and the server
     takes them, else Dynamic Client Registration (a public client: token_endpoint_auth_method "none"), else refused
     ("needs an app registered first": GitHub, Asana, Figma).
  4. The browser opens the sign-in page; the answer comes back to a one-time listener on 127.0.0.1 at a random port.
     `state` must match; `iss` (RFC 9207) must be the issuer when present, and must be present when the server says it
     sends it. The `resource` (RFC 8707) is sent in the sign-in and in every token request.
  5. Tokens are kept in luke_secrets as conn_<id> (JSON), never in luke_connections.json, never logged. A token goes
     only in the Authorization header to the server it was made for; Luke never follows a redirect (a redirect could
     carry the header elsewhere). An expired token is refreshed (the new refresh token replaces the old one); a refused
     refresh signs the connection out. Disconnect revokes (RFC 7009, when the server has an endpoint) and forgets.

Addresses: https only. Every name must resolve to public addresses (no private, loopback or link-local server and no
metadata pointing at one), and the request connects to the very address that was checked (no second lookup, no
proxy). Plain http to 127.0.0.1 is accepted only with LUKE_MCP_HTTP_LOOPBACK=1 (the tests' stand-in).
Tools: the model is offered only tools the server marks readOnlyHint, or that the user ticked (luke_connect.tool_specs).

This module carries its own small OAuth flow. luke_oauth.py (Google and Microsoft sign-in, built in parallel) may take
over the shared parts (PKCE, loopback listener, token store) later: keep the two in step until they are merged.
"""
import base64
import hashlib
import hmac
import http.client
import ipaddress
import json
import os
import re
import secrets
import socket
import ssl
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import luke_connect_mcp as M

PROTOCOL = "2025-11-25"            # the handshake revision every hosted server above answers
NEW_PROTOCOL = "2026-07-28"        # no initialize: the version travels in _meta and the header (used when initialize is unknown)
TIMEOUT = 30
MAX_META = 64_000
MAX_BODY = 2_000_000
SIGNIN_S = 300
JOB_KEEP_S = 900
CIMD_URL = ""                      # https URL of a Client ID Metadata Document Luke publishes; empty = DCR only
UA = "LUKE"

# Hosted servers a desktop client can sign in to without an app registered first (eval/signin_research/facts.json,
# 2026-12-21). Linear's read-only address is used: its server refuses writes whatever the tools say.
KNOWN = [
    {"id": "notion", "name": "Notion", "url": "https://mcp.notion.com/mcp", "reads": "Your pages and databases",
     "about": "notion pages databases wiki docs"},
    {"id": "linear", "name": "Linear", "url": "https://mcp.linear.app/mcp/readonly", "reads": "Issues, projects and cycles (its read-only address)",
     "about": "linear issues issue tickets ticket projects cycles"},
    {"id": "sentry", "name": "Sentry", "url": "https://mcp.sentry.dev/mcp", "reads": "Errors, issues and releases",
     "about": "sentry errors error crashes crash issues releases"},
    {"id": "atlassian", "name": "Atlassian", "url": "https://mcp.atlassian.com/v2/mcp", "reads": "Jira issues and Confluence pages",
     "about": "atlassian jira confluence tickets ticket issues pages"},
    {"id": "vercel", "name": "Vercel", "url": "https://mcp.vercel.com", "reads": "Projects, deployments and their logs",
     "about": "vercel deployments deployment deploys builds"},
    {"id": "posthog", "name": "PostHog", "url": "https://mcp.posthog.com/mcp", "reads": "Product analytics, insights and feature flags",
     "about": "posthog analytics insights events flags"},
    {"id": "stripe", "name": "Stripe", "url": "https://mcp.stripe.com", "reads": "Payments, customers and invoices",
     "about": "stripe payments payment customers invoices revenue"},
    {"id": "supabase", "name": "Supabase", "url": "https://mcp.supabase.com/mcp", "reads": "Projects, tables and logs",
     "about": "supabase database tables projects logs"},
]
SIGNED_OUT = "signed out: sign in again in Settings › Connections"


class McpError(M.McpError):
    pass


def _log(line):
    try:
        import luke_connect
        luke_connect._log(line)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------------------------------------- addresses
def _loopback_ok():
    return os.environ.get("LUKE_MCP_HTTP_LOOPBACK") == "1"


def url_problem(url):
    """'' when Luke may talk to this address, else a sentence saying why not."""
    if not isinstance(url, str) or not url.strip():
        return "Paste the server's address."
    url = url.strip()
    if len(url) > 800 or re.search(r"[\s\x00-\x1f\x7f]", url):
        return "That isn't a server address."
    try:
        u = urllib.parse.urlsplit(url)
        port = u.port
    except ValueError:
        return "That isn't a server address."
    if u.username or u.password or "@" in u.netloc:
        return "The address must not carry a user name or password."
    if u.fragment:
        return "The address must not have a # part."
    host = (u.hostname or "").lower()
    if not host:
        return "That isn't a server address."
    if u.scheme == "https":
        return ""
    if u.scheme == "http" and _loopback_ok() and host in ("127.0.0.1", "localhost") and port:
        return ""
    return "The address must start with https://."


def _checked_addrs(url):
    """('', [(family, sockaddr), …]) when every address the host resolves to is public (or it is the test loopback),
    else (why not, []). The request then connects to these very addresses (_http): resolving the name a second time
    would let a name that answered public for the check answer private for the request (DNS rebinding)."""
    u = urllib.parse.urlsplit(url)
    host = (u.hostname or "").lower().rstrip(".")
    port = u.port or (443 if u.scheme == "https" else 80)
    loop = _loopback_ok() and host in ("127.0.0.1", "localhost")
    try:
        infos = socket.getaddrinfo("127.0.0.1" if loop else host, port, type=socket.SOCK_STREAM)
    except OSError:
        return f"Luke couldn't find {host}.", []
    addrs = []
    for fam, _t, _p, _c, sa in infos:
        try:
            ip = ipaddress.ip_address(sa[0].split("%")[0])
        except ValueError:
            return "That server's address isn't usable.", []
        if loop:
            if not ip.is_loopback:
                return "That server's address isn't usable.", []
        elif not ip.is_global or ip.is_multicast:
            return "That server is on a private network; Luke only signs in to services on the internet.", []
        addrs.append((fam, sa))
    if not addrs:
        return f"Luke couldn't find {host}.", []
    return "", addrs


def _host_problem(url):
    """'' when every address the host resolves to is public (or the test loopback is allowed), else why not."""
    return _checked_addrs(url)[0]


def _pinned_socket(addrs, timeout):
    """A TCP connection to the first checked address that answers; never a fresh name lookup."""
    err = None
    for fam, sa in addrs:
        s = socket.socket(fam, socket.SOCK_STREAM)
        s.settimeout(timeout)
        try:
            s.connect(sa)
            return s
        except OSError as e:
            s.close()
            err = e
    raise err or OSError("no address")


class _PinnedHTTP(http.client.HTTPConnection):
    def __init__(self, host, port, addrs, **kw):
        super().__init__(host, port, **kw)
        self._addrs = addrs

    def connect(self):
        self.sock = _pinned_socket(self._addrs, self.timeout)


class _PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, port, addrs, **kw):
        super().__init__(host, port, context=ssl.create_default_context(), **kw)
        self._addrs = addrs

    def connect(self):
        raw = _pinned_socket(self._addrs, self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)   # the certificate is the host's
        except OSError:
            raw.close()
            raise


def canonical(url):
    """The server's resource identifier (RFC 8707 / MCP): scheme and host in lower case, no fragment, no trailing /."""
    u = urllib.parse.urlsplit(url.strip())
    path = u.path.rstrip("/")
    return urllib.parse.urlunsplit((u.scheme.lower(), u.netloc.lower(), path, u.query, ""))


def _origin(url):
    u = urllib.parse.urlsplit(url)
    return f"{u.scheme.lower()}://{u.netloc.lower()}"


# ---------------------------------------------------------------------------------------------- HTTP
class _Resp:
    def __init__(self, status, headers, fp, conn=None):
        self.status, self.headers, self.fp, self._conn = status, headers, fp, conn

    def read(self, limit=MAX_META):
        data = self.fp.read(limit + 1) if self.fp else b""
        if len(data) > limit:
            raise McpError("the server's answer was too large")
        return data

    def json(self, limit=MAX_META):
        try:
            d = json.loads(self.read(limit) or b"null")
        except ValueError as e:
            raise McpError("the server's answer wasn't readable") from e
        return d

    def close(self):
        try:
            if self.fp:
                self.fp.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            if self._conn:
                self._conn.close()
        except Exception:  # noqa: BLE001
            pass


def _http(method, url, headers=None, body=None, timeout=TIMEOUT):
    """One request to an address checked to be public, connected to that same address (the TLS name is the host's),
    no proxy and no redirect followed (a followed redirect would carry the Authorization header). -> _Resp (any
    status). Raises McpError for a refused address or no answer."""
    why = url_problem(url)
    addrs = []
    if not why:
        why, addrs = _checked_addrs(url)
    if why:
        raise McpError(why)
    u = urllib.parse.urlsplit(url)
    https = u.scheme == "https"
    cls = _PinnedHTTPS if https else _PinnedHTTP
    conn = cls(u.hostname, u.port or (443 if https else 80), addrs, timeout=timeout)
    path = (u.path or "/") + (("?" + u.query) if u.query else "")
    h = {"User-Agent": UA, **(headers or {})}
    try:
        conn.request(method, path, body=body, headers=h)
        r = conn.getresponse()
        return _Resp(r.status, r.headers, r, conn)
    except (OSError, http.client.HTTPException, ValueError) as e:
        conn.close()
        raise McpError(f"couldn't reach {u.hostname} ({type(e).__name__})") from e


def _get_json(url):
    r = _http("GET", url, {"Accept": "application/json"})
    try:
        if r.status != 200:
            return None
        d = r.json()
        return d if isinstance(d, dict) else None
    finally:
        r.close()


def _form(url, fields, headers=None):
    """POST a form to a token, registration or revocation endpoint. -> (status, dict)."""
    r = _http("POST", url, {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json", **(headers or {})},
              urllib.parse.urlencode({k: v for k, v in fields.items() if v not in (None, "")}).encode())
    try:
        try:
            d = r.json()
        except McpError:
            d = {}
        return r.status, d if isinstance(d, dict) else {}
    finally:
        r.close()


# ---------------------------------------------------------------------------------------------- discovery
def www_auth(value):
    """WWW-Authenticate: Bearer resource_metadata="…", scope="…", error="…" -> dict of its parameters."""
    out = {}
    v = str(value or "")
    if not re.match(r"(?i)\s*bearer\b", v):
        return out
    for k, val in re.findall(r'([A-Za-z_]+)\s*=\s*"([^"]*)"', v):
        out[k.lower()] = val
    return out


def _init_msg(mid=1, version=PROTOCOL):
    return {"jsonrpc": "2.0", "id": mid, "method": "initialize",
            "params": {"protocolVersion": version, "capabilities": {}, "clientInfo": {"name": "LUKE", "version": "1"}}}


def probe(url):
    """Ask the server without a token. -> {"auth": False} when it answers, or {"auth": True, "hdr": {...}} on a 401."""
    r = _http("POST", url, {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                            "MCP-Protocol-Version": PROTOCOL}, json.dumps(_init_msg()).encode())
    try:
        if r.status == 401:
            return {"auth": True, "hdr": www_auth(r.headers.get("WWW-Authenticate"))}
        if 300 <= r.status < 400:
            raise McpError("the server sent Luke to another address; paste that address instead")
        if r.status in (200, 202):
            return {"auth": False}
        raise McpError(f"the server answered {r.status}")
    finally:
        r.close()


def resource_metadata(url, hdr):
    """The server's Protected Resource Metadata (RFC 9728), checked to be about this server. -> dict."""
    tries = []
    if hdr.get("resource_metadata"):
        tries.append(hdr["resource_metadata"])
    u = urllib.parse.urlsplit(url)
    path = u.path.rstrip("/")
    if path:
        tries.append(_origin(url) + "/.well-known/oauth-protected-resource" + path)
    tries.append(_origin(url) + "/.well-known/oauth-protected-resource")
    for t in tries:
        if url_problem(t):
            continue
        d = _get_json(t)
        if d is None:
            continue
        res = d.get("resource")
        if res is not None:
            if not isinstance(res, str) or url_problem(res):
                raise McpError("the server's sign-in details are not valid")
            mine, theirs = canonical(url), canonical(res)
            if not (mine == theirs or (_origin(mine) == _origin(theirs) and mine.startswith(theirs + "/"))):
                raise McpError("the server's sign-in details name another address")
        return d
    return {}


def auth_server_metadata(issuer):
    """RFC 8414, then OpenID discovery, in the MCP spec's order; `issuer` in the answer must be the one asked for."""
    if url_problem(issuer):
        raise McpError("the sign-in server's address is not https")
    o, path = _origin(issuer), urllib.parse.urlsplit(issuer).path.rstrip("/")
    tries = ([o + "/.well-known/oauth-authorization-server" + path, o + "/.well-known/openid-configuration" + path,
              issuer.rstrip("/") + "/.well-known/openid-configuration"] if path else
             [o + "/.well-known/oauth-authorization-server", o + "/.well-known/openid-configuration"])
    for t in tries:
        d = _get_json(t)
        if d is None:
            continue
        if str(d.get("issuer") or "").rstrip("/") != issuer.rstrip("/"):
            raise McpError("the sign-in server's details name another issuer")
        for k in ("authorization_endpoint", "token_endpoint"):
            if not isinstance(d.get(k), str) or url_problem(d[k]):
                raise McpError("the sign-in server's details are missing an https address")
        for k in ("registration_endpoint", "revocation_endpoint"):
            if d.get(k) is not None and (not isinstance(d[k], str) or url_problem(d[k])):
                d.pop(k, None)
        if "S256" not in (d.get("code_challenge_methods_supported") or []):
            raise McpError("the sign-in server doesn't offer the safe kind of sign-in Luke uses (PKCE S256)")
        return d
    raise McpError("Luke couldn't find the sign-in server's details")


def discover(url):
    """Everything a sign-in needs. -> {"auth": False} or {"auth": True, "as": metadata, "resource", "scope"}."""
    p = probe(url)
    if not p["auth"]:
        return {"auth": False}
    prm = resource_metadata(url, p["hdr"])
    servers = [s for s in prm.get("authorization_servers") or [] if isinstance(s, str) and not url_problem(s)]
    issuer = servers[0] if servers else _origin(url)          # before RFC 9728 the server's own origin was the issuer
    asm = auth_server_metadata(issuer)
    scope = p["hdr"].get("scope") or " ".join(s for s in prm.get("scopes_supported") or [] if isinstance(s, str))
    return {"auth": True, "as": asm, "resource": canonical(prm["resource"]) if isinstance(prm.get("resource"), str) else canonical(url),
            "scope": scope[:400]}


def register(asm, redirect):
    """A client id for this sign-in. -> {"client_id", "client_secret"?, "auth_method"}."""
    if CIMD_URL and asm.get("client_id_metadata_document_supported") is True:
        return {"client_id": CIMD_URL, "auth_method": "none"}
    ep = asm.get("registration_endpoint")
    if not ep:
        raise McpError("this service needs an app registered with it first, which Luke can't do yet")
    r = _http("POST", ep, {"Content-Type": "application/json", "Accept": "application/json"},
              json.dumps({"client_name": "LUKE", "redirect_uris": [redirect], "grant_types": ["authorization_code", "refresh_token"],
                          "response_types": ["code"], "token_endpoint_auth_method": "none"}).encode())
    try:
        d = r.json() if r.status in (200, 201) else None
    finally:
        r.close()
    if not isinstance(d, dict) or not isinstance(d.get("client_id"), str) or not d["client_id"]:
        raise McpError("the service didn't accept Luke as an app")
    out = {"client_id": d["client_id"][:400], "auth_method": str(d.get("token_endpoint_auth_method") or "none")}
    if isinstance(d.get("client_secret"), str) and d["client_secret"]:
        out["client_secret"] = d["client_secret"][:400]
    return out


def pkce():
    verifier = secrets.token_urlsafe(64)[:96]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def _client_auth(tok, fields):
    """Client authentication for a token, refresh or revoke request -> extra headers (fields changed in place)."""
    fields["client_id"] = tok["client_id"]
    sec = tok.get("client_secret")
    if sec and tok.get("auth_method") == "client_secret_basic":
        raw = urllib.parse.quote(tok["client_id"], safe="") + ":" + urllib.parse.quote(sec, safe="")
        return {"Authorization": "Basic " + base64.b64encode(raw.encode()).decode()}
    if sec and tok.get("auth_method") == "client_secret_post":
        fields["client_secret"] = sec
    return {}


def _tokens_from(d, old=None):
    """A token endpoint's answer -> the stored token fields; raises McpError when it isn't a Bearer token."""
    if not isinstance(d.get("access_token"), str) or not d["access_token"]:
        raise McpError("the service didn't give Luke a token")
    if str(d.get("token_type") or "Bearer").lower() != "bearer":
        raise McpError("the service gave a kind of token Luke can't use")
    try:
        exp = time.time() + max(0, int(d.get("expires_in"))) if d.get("expires_in") is not None else 0
    except (TypeError, ValueError):
        exp = 0
    out = {"access": d["access_token"], "exp": exp,
           "refresh": d.get("refresh_token") if isinstance(d.get("refresh_token"), str) and d.get("refresh_token") else (old or {}).get("refresh", "")}
    if isinstance(d.get("scope"), str):
        out["scope"] = d["scope"][:400]
    return out


# ---------------------------------------------------------------------------------------------- the token store
def _secret_name(cid):
    return "conn_" + cid


def load_tokens(cid):
    import luke_secrets
    try:
        raw = luke_secrets.get(_secret_name(cid))
    except KeyError:
        return None
    try:
        d = json.loads(raw) if raw else None
    except ValueError:
        return None
    return d if isinstance(d, dict) and d.get("access") else None


def save_tokens(cid, tok):
    import luke_secrets
    luke_secrets.put(_secret_name(cid), json.dumps(tok, separators=(",", ":")))


def forget_tokens(cid):
    import luke_secrets
    try:
        return luke_secrets.forget(_secret_name(cid))
    except KeyError:
        return False


_RLOCKS = {}
_RLOCK = threading.Lock()


def _lock_for(cid):
    with _RLOCK:
        return _RLOCKS.setdefault(cid, threading.Lock())


def refresh(cid, used_access=""):
    """A new access token. Another process (the Claude bridge) may have refreshed already: then that one is used.
    -> tokens; raises McpError(SIGNED_OUT) when the service refuses the refresh (the tokens are forgotten)."""
    with _lock_for(cid):
        tok = load_tokens(cid)
        if not tok:
            raise McpError(SIGNED_OUT)
        if tok["access"] != used_access and (not tok.get("exp") or tok["exp"] - time.time() > 60):
            return tok
        if not tok.get("refresh"):
            forget_tokens(cid)
            _log(f"remote {cid} signed out (no refresh token)")
            raise McpError(SIGNED_OUT)
        fields = {"grant_type": "refresh_token", "refresh_token": tok["refresh"], "resource": tok.get("resource")}
        hdr = _client_auth(tok, fields)
        status, d = _form(tok["token_endpoint"], fields, hdr)
        if status in (400, 401) and str(d.get("error") or "") in ("invalid_grant", "invalid_client", "unauthorized_client", ""):
            forget_tokens(cid)
            _log(f"remote {cid} signed out (refresh refused)")
            raise McpError(SIGNED_OUT)
        if status != 200:
            raise McpError(f"the service couldn't renew the sign-in just now ({status})")
        tok.update(_tokens_from(d, tok))
        save_tokens(cid, tok)
        _log(f"remote {cid} refreshed")
        return tok


def revoke(cid):
    """Tell the service to forget Luke's tokens (when it has a revocation endpoint), then forget them here.
    -> {"ok", "revoked"}. Never raises."""
    tok = load_tokens(cid)
    revoked = False
    if tok and tok.get("revocation_endpoint"):
        for kind in ("refresh", "access"):
            if not tok.get(kind):
                continue
            fields = {"token": tok[kind], "token_type_hint": kind + "_token"}
            try:
                hdr = _client_auth(tok, fields)
                status, _d = _form(tok["revocation_endpoint"], fields, hdr)
                revoked = revoked or status == 200
            except Exception:  # noqa: BLE001
                pass
    gone = forget_tokens(cid)
    M.drop(cid)
    _log(f"remote {cid} disconnected{' (revoked)' if revoked else ''}")
    return {"ok": True, "revoked": revoked, "had": bool(tok) or gone}


def signed_in(conn):
    """A hosted connection that needed a sign-in has its tokens; one that didn't is always 'signed in'."""
    if not (conn.get("cfg") or {}).get("url"):
        return True
    if not conn.get("auth"):
        return True
    return load_tokens(conn["id"]) is not None


# ---------------------------------------------------------------------------------------------- the client
def _sse_events(fp, limit=MAX_BODY):
    """Server-sent events from a response -> JSON messages, in order."""
    got, data = 0, []
    for raw in fp:
        got += len(raw)
        if got > limit:
            raise McpError("the server's answer was too large")
        line = raw.decode("utf-8", "replace").rstrip("\r\n")
        if line.startswith("data:"):
            data.append(line[5:].lstrip(" ") if line[5:6] == " " else line[5:])
        elif line == "":
            if data:
                try:
                    yield json.loads("\n".join(data))
                except ValueError:
                    pass
                data = []
    if data:
        try:
            yield json.loads("\n".join(data))
        except ValueError:
            pass


class Client:
    """One hosted server, the same face as luke_connect_mcp.Client: tools(), call(name, args), close(), dead()."""

    def __init__(self, conn):
        self.cid = conn["id"]
        self.url = (conn.get("cfg") or {}).get("url") or ""
        self.auth = bool(conn.get("auth"))
        self.lock = threading.RLock()          # _rpc -> _post -> (session gone) _initialize takes it again
        self.n = 0
        self.used = time.time()
        self.session = ""
        self.version = PROTOCOL
        self.info = {}
        why = url_problem(self.url)
        if why:
            raise McpError(why)
        self._initialize()

    def dead(self):
        return False

    def _token(self):
        if not self.auth:
            return ""
        tok = load_tokens(self.cid)
        if not tok:
            raise McpError(SIGNED_OUT)
        if tok.get("exp") and tok["exp"] - time.time() < 60 and tok.get("refresh"):
            tok = refresh(self.cid, tok["access"])
        return tok["access"]

    def _headers(self, token):
        h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "MCP-Protocol-Version": self.version}
        if self.session:
            h["Mcp-Session-Id"] = self.session
        if token:
            h["Authorization"] = "Bearer " + token
        return h

    def _post(self, msg, timeout=TIMEOUT, retried=False):
        """POST one JSON-RPC message. -> (status, the response message for its id or None, headers)."""
        token = self._token()
        r = _http("POST", self.url, self._headers(token), json.dumps(msg).encode(), timeout=timeout)
        try:
            if r.status == 401 and self.auth and not retried:
                r.close()
                refresh(self.cid, token)
                return self._post(msg, timeout, True)
            if r.status == 401:
                raise McpError(SIGNED_OUT if self.auth else "the server now asks for a sign-in; remove it and connect it again")
            if r.status == 403:
                hdr = www_auth(r.headers.get("WWW-Authenticate"))
                raise McpError("the service refused: Luke's sign-in doesn't cover that" if hdr.get("error") == "insufficient_scope"
                               else "the service refused that")
            if r.status == 404 and self.session and not retried and msg.get("method") != "initialize":
                r.close()
                self.session = ""
                self._initialize()
                return self._post(msg, timeout, True)
            if 300 <= r.status < 400:
                raise McpError("the server sent Luke to another address")
            if r.status == 202 or "id" not in msg:
                return r.status, None, r.headers
            if r.status != 200:
                raise McpError(f"the server answered {r.status}")
            ctype = (r.headers.get("Content-Type") or "").lower()
            if "text/event-stream" in ctype:
                for m in _sse_events(r.fp):
                    if not isinstance(m, dict):
                        continue
                    if m.get("id") == msg["id"] and ("result" in m or "error" in m):
                        return r.status, m, r.headers
                    if "method" in m and "id" in m:        # a request from the server (sampling, roots…): not supported
                        try:
                            self._post({"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32601, "message": "not supported"}})
                        except McpError:
                            pass
                raise McpError("the server ended its answer without one")
            d = r.json(MAX_BODY)
            for m in d if isinstance(d, list) else [d]:
                if isinstance(m, dict) and m.get("id") == msg["id"]:
                    return r.status, m, r.headers
            raise McpError("the server's answer was for something else")
        finally:
            r.close()

    def _initialize(self):
        with self.lock:
            self.n += 1
            status, m, hdrs = self._post(_init_msg(self.n, PROTOCOL))
            if m and "error" in m and (m["error"] or {}).get("code") == -32601:
                self.version = NEW_PROTOCOL                # a server without the handshake (MCP 2026-07-28)
                return
            if not m or "error" in m:
                raise McpError(str(((m or {}).get("error") or {}).get("message") or "the server didn't start a session")[:200])
            res = m.get("result") or {}
            self.info = res.get("serverInfo") or {}
            v = res.get("protocolVersion")
            if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
                self.version = v
            sid = hdrs.get("Mcp-Session-Id") if hdrs else None
            if sid and re.fullmatch(r"[\x21-\x7e]{1,200}", sid):
                self.session = sid
            self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _rpc(self, method, params, timeout=TIMEOUT):
        with self.lock:
            self.n += 1
            params = dict(params or {})
            if self.version == NEW_PROTOCOL:
                params["_meta"] = {**(params.get("_meta") or {}), "io.modelcontextprotocol/protocolVersion": NEW_PROTOCOL}
            _s, m, _h = self._post({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params}, timeout)
            self.used = time.time()
            if not m:
                raise McpError("the server didn't answer that")
            if "error" in m:
                raise McpError(str((m["error"] or {}).get("message") or "error")[:200])
            return m.get("result") or {}

    def tools(self):
        out, cursor = [], None
        for _ in range(10):
            res = self._rpc("tools/list", {"cursor": cursor} if cursor else {})
            out += [t for t in res.get("tools") or [] if isinstance(t, dict) and t.get("name")]
            cursor = res.get("nextCursor")
            if not cursor:
                break
        return out

    def call(self, name, arguments):
        return M.result_text(self._rpc("tools/call", {"name": name, "arguments": arguments or {}}, timeout=60))

    def close(self):
        self.session = ""


# ---------------------------------------------------------------------------------------------- the sign-in
OPEN = None              # tests replace this: fn(url) instead of opening the browser


def _open(url):
    if OPEN is not None:
        return OPEN(url)
    try:
        import luke_platform
        return luke_platform.open_page(url, app=False)
    except Exception:  # noqa: BLE001
        return ""


DONE_PAGE = (b"<!doctype html><meta charset=utf-8><title>LUKE</title><body style=\"font:16px system-ui;margin:3em\">"
             b"<h1 style=\"font-size:20px\">%s</h1><p>You can close this tab and go back to Luke.</p>")


class _Callback:
    """A one-time listener on 127.0.0.1 at a random port for the sign-in's answer."""

    def __init__(self, state):
        self.state = state
        self.params = None
        self.got = threading.Event()
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                u = urllib.parse.urlsplit(self.path)
                q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query, keep_blank_values=True).items()}
                if u.path != "/callback" or outer.got.is_set() or not hmac.compare_digest(str(q.get("state") or ""), outer.state):
                    return self._answer(400, b"This sign-in link is not the one Luke is waiting for.")
                outer.params = q
                outer.got.set()
                ok = "code" in q and "error" not in q
                self._answer(200, b"Signed in." if ok else b"The sign-in was not finished.")

            def _answer(self, code, title):
                body = DONE_PAGE % title
                self.send_response(code)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'")
                self.end_headers()
                self.wfile.write(body)

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True).start()

    @property
    def redirect(self):
        return f"http://127.0.0.1:{self.port}/callback"

    def close(self):
        try:
            self.srv.shutdown()
            self.srv.server_close()
        except Exception:  # noqa: BLE001
            pass


JOBS = {}
_JLOCK = threading.Lock()


def _job_public(j):
    out = {k: j.get(k) for k in ("job", "state", "error", "url", "name", "auth_url", "conn", "test")}
    out["ok"] = True
    return out


def job(jid):
    with _JLOCK:
        j = JOBS.get(str(jid or ""))
        return _job_public(j) if j else {"ok": False, "error": "That sign-in has ended."}


def cancel(jid):
    with _JLOCK:
        j = JOBS.get(str(jid or ""))
        if j and j["state"] in ("starting", "waiting"):
            j["cancel"].set()
            j["state"], j["error"] = "cancelled", "Stopped."
    return {"ok": bool(j)}


def start(url, name="", about="", cid=None):
    """Begin connecting a hosted server (POST /connect/remote/start). -> {ok, job} at once; the work goes on in a
    thread (job() says how far). `cid` signs an existing connection in again."""
    url = (url or "").strip() if isinstance(url, str) else ""
    why = url_problem(url)
    if why:
        return {"ok": False, "error": why}
    now = time.time()
    with _JLOCK:
        for k in [k for k, j in JOBS.items() if now - j["t"] > JOB_KEEP_S]:
            JOBS.pop(k, None)
        live = [j for j in JOBS.values() if j["state"] in ("starting", "waiting", "finishing")]
        for j in live:
            if canonical(j["url"]) == canonical(url):
                j["cancel"].set()
                j["state"], j["error"] = "cancelled", "A newer sign-in replaced this one."
        if sum(1 for j in live if j["state"] != "cancelled") >= 2:
            return {"ok": False, "error": "Finish the sign-in already open first."}
        jid = secrets.token_hex(8)
        j = {"job": jid, "state": "starting", "error": "", "url": url, "name": name, "about": about, "auth_url": "", "conn": None,
             "test": "", "t": now, "cid": cid, "cancel": threading.Event()}
        JOBS[jid] = j
    threading.Thread(target=_run, args=(j,), daemon=True, name="luke-mcp-signin").start()
    return {"ok": True, "job": jid}


def _set(j, **kw):
    with _JLOCK:
        if j["state"] == "cancelled":
            return False
        j.update(kw)
        return True


def _run(j):
    import luke_connect
    cid = j["cid"] or secrets.token_hex(6)
    cb = None
    new_tokens = False
    try:
        d = discover(j["url"])
        tok = None
        if d["auth"]:
            asm = d["as"]
            cb = _Callback(secrets.token_urlsafe(24))
            client = register(asm, cb.redirect)
            verifier, challenge = pkce()
            q = {"response_type": "code", "client_id": client["client_id"], "redirect_uri": cb.redirect, "code_challenge": challenge,
                 "code_challenge_method": "S256", "state": cb.state, "resource": d["resource"]}
            if d["scope"]:
                q["scope"] = d["scope"]
            ep = asm["authorization_endpoint"]
            auth_url = ep + ("&" if "?" in ep else "?") + urllib.parse.urlencode(q)
            if not _set(j, state="waiting", auth_url=auth_url):
                return
            _log(f"remote signin {cid} waiting for the browser")
            _open(auth_url)
            end = time.time() + SIGNIN_S
            while not cb.got.wait(0.25):
                if j["cancel"].is_set():
                    return
                if time.time() > end:
                    raise McpError("no sign-in came back within five minutes")
            p = cb.params or {}
            if p.get("error"):
                raise McpError("you didn't allow it" if p["error"] == "access_denied" else "the service stopped the sign-in")
            iss = p.get("iss")
            if iss is not None and iss.rstrip("/") != str(asm.get("issuer") or "").rstrip("/"):
                raise McpError("the sign-in came back from the wrong server")
            if iss is None and asm.get("authorization_response_iss_parameter_supported") is True:
                raise McpError("the sign-in came back without saying which server sent it")
            if not p.get("code"):
                raise McpError("the sign-in came back without a code")
            if not _set(j, state="finishing"):
                return
            tok = {**client, "token_endpoint": asm["token_endpoint"], "revocation_endpoint": asm.get("revocation_endpoint") or "",
                   "issuer": asm.get("issuer") or "", "resource": d["resource"]}
            fields = {"grant_type": "authorization_code", "code": p["code"], "redirect_uri": cb.redirect, "code_verifier": verifier,
                      "resource": d["resource"]}
            hdr = _client_auth(tok, fields)
            status, td = _form(asm["token_endpoint"], fields, hdr)
            if status != 200:
                raise McpError("the service didn't finish the sign-in")
            tok.update(_tokens_from(td))
            save_tokens(cid, tok)
            new_tokens = True
        else:
            if not _set(j, state="finishing"):
                return
        r = luke_connect.keep_hosted(cid, j["name"], {"url": j["url"], "about": j["about"]}, bool(d["auth"]))
        if not r.get("ok"):
            raise McpError(r.get("error") or "the server didn't answer properly")
        _set(j, state="done", conn=r["conn"], test=r.get("test") or "")
        _log(f"remote signin {cid} ok")
    except McpError as e:
        if new_tokens and not j["cid"]:
            forget_tokens(cid)
        _set(j, state="failed", error=_sentence(str(e)))
        _log(f"remote signin {cid} failed")
    except Exception as e:  # noqa: BLE001  (never take the server down)
        if new_tokens and not j["cid"]:
            forget_tokens(cid)
        _set(j, state="failed", error="That didn't work (" + type(e).__name__ + ").")
        _log(f"remote signin {cid} failed {type(e).__name__}")
    finally:
        if cb:
            cb.close()


def _sentence(s):
    s = (s or "that didn't work").strip()
    s = s[0].upper() + s[1:]
    return s if s.endswith((".", "!", "?")) else s + "."


def known_public(conns=None):
    """The 'Connect a service' list for the page: each known server, and the connection already made to it, if any."""
    have = {}
    for c in conns or []:
        u = (c.get("cfg") or {}).get("url")
        if c.get("kind") == "mcp" and u:
            have[canonical(u)] = c["id"]
    return [{"id": k["id"], "name": k["name"], "url": k["url"], "reads": k["reads"], "about": k["about"],
             "conn": have.get(canonical(k["url"]), "")} for k in KNOWN]
