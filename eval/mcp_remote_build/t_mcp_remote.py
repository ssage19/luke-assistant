"""Hosted MCP servers with sign-in (1.3.1), offline: a stand-in MCP server and authorization server on 127.0.0.1
(standin.py) and a stand-in browser. Address rules, discovery (401 header, well-known fallback), Dynamic Client
Registration, PKCE S256, the loopback answer (state, iss), tokens in the secret store only, Streamable HTTP with SSE,
refresh with rotation, signed out on a refused refresh, Disconnect and Remove revoking, every refusal, the read-only
offer, and the routes. Nothing reaches the network; secrets and prefs are kept in memory.

    interface\\server-venv\\Scripts\\python.exe eval\\mcp_remote_build\\t_mcp_remote.py
"""
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = next(p / "interface" for p in HERE.parents if (p / "interface" / "luke_connect.py").exists())
sys.path.insert(0, str(IFACE))
sys.path.insert(0, str(HERE))
SCRATCH = HERE / "scratch" / f"run-{os.getpid()}"
SCRATCH.mkdir(parents=True, exist_ok=True)
os.environ["LUKE_CONNECT_STORE"] = str(SCRATCH / "connections.json")
os.environ["LUKE_CONNECT_LOG"] = str(SCRATCH / "connect.log")
os.environ["LUKE_MCP_HTTP_LOOPBACK"] = "1"

import luke_connect as C  # noqa: E402
import luke_connect_mcp as MCP  # noqa: E402
import luke_connect_mcp_remote as R  # noqa: E402
import luke_prefs  # noqa: E402
import luke_secrets  # noqa: E402
from standin import Standin  # noqa: E402

ok, fails = 0, []


def check(cond, what):
    global ok
    if cond:
        ok += 1
    else:
        fails.append(what)
        print("FAIL:", what, flush=True)


SECRETS = {}
luke_secrets.get = lambda n: (luke_secrets._check_name(n), SECRETS.get(n, ""))[-1]
luke_secrets.put = lambda n, v: (luke_secrets._check_name(n), SECRETS.__setitem__(n, v), "file")[-1]
luke_secrets.forget = lambda n: SECRETS.pop(n, None) is not None
PREFS = dict(luke_prefs.DEFAULTS)
luke_prefs.load = lambda: dict(PREFS)
luke_prefs.set = lambda k, v: (PREFS.__setitem__(k, v), (True, ""))[-1]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


OPENER = urllib.request.build_opener(NoRedirect, urllib.request.ProxyHandler({}))
BROWSER = {"tamper": None, "opened": [], "answers": []}


def browser(url):
    """A stand-in browser: follow the sign-in page's redirect to the loopback answer (the stand-in approves at once)."""
    BROWSER["opened"].append(url)

    def go():
        try:
            OPENER.open(url, timeout=10)
            return
        except urllib.error.HTTPError as e:
            if e.code not in (301, 302, 303, 307):
                BROWSER["answers"].append(("authorize", e.code))
                return
            loc = e.headers.get("Location")
        if BROWSER["tamper"]:
            loc = BROWSER["tamper"](loc)
        try:
            r = OPENER.open(loc, timeout=10)
            BROWSER["answers"].append(("callback", r.status, r.headers.get("Content-Security-Policy") or "", r.read().decode()))
        except urllib.error.HTTPError as e:
            BROWSER["answers"].append(("callback", e.code, e.headers.get("Content-Security-Policy") or "", e.read().decode()))
    threading.Thread(target=go, daemon=True).start()
    return "browser"


R.OPEN = browser


def wait_job(jid, t=15):
    end = time.time() + t
    while time.time() < end:
        j = R.job(jid)
        if j.get("state") in ("done", "failed", "cancelled"):
            return j
        time.sleep(0.05)
    return R.job(jid)


S = Standin()
BASE = S.base
MCP_URL = BASE + "/mcp"

# ---------------------------------------------------------------- 1. addresses
check(R.url_problem("https://mcp.heron-yard.example/mcp") == "", "https is accepted")
check("https://" in R.url_problem("http://mcp.heron-yard.example/mcp"), "plain http elsewhere is refused")
check(R.url_problem(MCP_URL) == "", "http to 127.0.0.1 with a port only under the test switch")
check(R.url_problem("http://127.0.0.1/mcp") != "", "loopback http without a port is refused")
check("user name" in R.url_problem("https://robin:pw@mcp.heron-yard.example/mcp"), "a user name in the address is refused")
check("#" in R.url_problem("https://mcp.heron-yard.example/mcp#x"), "a # part is refused")
check(R.url_problem("javascript:alert(1)") != "" and R.url_problem("") != "" and R.url_problem("https://a b/") != "", "not addresses")
os.environ.pop("LUKE_MCP_HTTP_LOOPBACK")
check(R.url_problem(MCP_URL) != "", "without the test switch http to 127.0.0.1 is refused too")
check("private" in R._host_problem("https://127.0.0.1:8750/") and "private" in R._host_problem("https://10.1.2.3/mcp")
      and "private" in R._host_problem("https://192.168.4.5/") and "private" in R._host_problem("https://169.254.169.254/"),
      "loopback, private and link-local servers are refused")
os.environ["LUKE_MCP_HTTP_LOOPBACK"] = "1"
check(R.canonical("HTTPS://MCP.Example.com/mcp/") == "https://mcp.example.com/mcp", "canonical resource: lower host, no trailing slash")
check(R.www_auth('Bearer resource_metadata="https://x.example/.well-known/oauth-protected-resource", scope="read write"')
      == {"resource_metadata": "https://x.example/.well-known/oauth-protected-resource", "scope": "read write"}, "WWW-Authenticate is read")
check(R.www_auth('Basic realm="x"') == {}, "a non-Bearer challenge gives nothing")
v, ch = R.pkce()
check(43 <= len(v) <= 128 and len(ch) == 43 and "=" not in ch, "PKCE verifier and S256 challenge are the right shape")

# ---------------------------------------------------------------- 2. the known services
kn = R.known_public([])
check(len(kn) == 8 and all(k["url"].startswith("https://") for k in kn), "eight known services, all https")
check({k["id"] for k in kn} == {"notion", "linear", "sentry", "atlassian", "vercel", "posthog", "stripe", "supabase"},
      "only services that need no app registered (no GitHub, Asana, Figma)")
check(next(k for k in kn if k["id"] == "linear")["url"].endswith("/mcp/readonly"), "Linear through its read-only address")
check(all(k["reads"] and k["about"] for k in kn), "each says what it reads")
check("services" in C.state() and len(C.state()["services"]) == 8, "/connect/state lists them")

# ---------------------------------------------------------------- 3. a full sign-in
r = C.post("/connect/remote/start", {"url": MCP_URL, "name": "Heron Yard wiki", "about": "wiki pages plans"})
check(r.get("ok") and r.get("job"), f"start answers at once with a job ({r})")
j = wait_job(r["job"])
check(j["state"] == "done", f"the sign-in finishes ({j.get('state')}: {j.get('error')})")
check(BROWSER["opened"] and BROWSER["opened"][0].startswith(BASE + "/as/authorize?"), "the browser was sent to the sign-in page")
q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(BROWSER["opened"][0]).query))
check(q.get("code_challenge_method") == "S256" and q.get("resource") == MCP_URL and q.get("scope") == "read"
      and q.get("redirect_uri", "").startswith("http://127.0.0.1:") and q["redirect_uri"].endswith("/callback") and len(q.get("state", "")) >= 24,
      f"S256, the resource, the scope from the 401, a 127.0.0.1 redirect and a long state ({q})")
check(j.get("auth_url") == BROWSER["opened"][0], "the job carries the sign-in address for an Open button")
cb = [a for a in BROWSER["answers"] if a[0] == "callback"][-1]
check(cb[1] == 200 and "Signed in." in cb[3] and "default-src 'none'" in cb[2], "the loopback page says so, with a locked-down CSP")
reg = [b for (m, p, a, b) in S.seen if p == "/as/register"]
check(len(reg) == 1 and reg[0]["token_endpoint_auth_method"] == "none" and reg[0]["redirect_uris"] == [q["redirect_uri"]]
      and reg[0]["client_name"] == "LUKE", "Dynamic Client Registration as a public client with that redirect")
tokreq = [b for (m, p, a, b) in S.seen if p == "/as/token"][-1]
check(tokreq.get("grant_type") == "authorization_code" and tokreq.get("code_verifier") and tokreq.get("resource") == MCP_URL
      and not tokreq.get("client_secret"), "the code is exchanged with the verifier and the resource, no secret")
conn = j["conn"]
cid = conn["id"]
check(conn["remote"] and conn["auth"] and conn["signed_in"] and conn["name"] == "Heron Yard wiki" and conn["cfg"]["url"] == MCP_URL,
      "kept as a hosted connection, signed in")
check(conn["cfg"]["command"] == "" and conn["cfg"]["about"] == "wiki pages plans", "with its words and no command")
offered = {t["name"]: t["offered"] for t in conn["tools"]}
check(offered == {"search_pages": True, "delete_page": False, "create_page": False}, f"only the read-only tool is offered ({offered})")
blob = json.loads(SECRETS.get("conn_" + cid) or "{}")
check(blob.get("access", "").startswith("at-") and blob.get("refresh", "").startswith("rt-") and blob.get("client_id", "").startswith("client-")
      and blob.get("resource") == MCP_URL and blob.get("token_endpoint") == BASE + "/as/token", "tokens and client kept in the secret store")
store = Path(os.environ["LUKE_CONNECT_STORE"]).read_text(encoding="utf-8")
check("at-" not in store and "rt-" not in store and blob["access"] not in store, "no token in luke_connections.json")
pub = json.dumps(C.public(C.get(cid)))
check(blob["access"] not in pub and blob["refresh"] not in pub and "client-" not in pub, "the page never sees a token or the client id")
mcp_auth = [a for (m, p, a, b) in S.seen if p == "/mcp" and a]
check(mcp_auth and all(a == "Bearer " + blob["access"] for a in mcp_auth), "the token goes only in the Authorization header")
check(not any(a for (m, p, a, b) in S.seen if p.startswith("/.well-known") or p.startswith("/as/")),
      "no token is ever sent to the metadata or sign-in server")
check(any(b.get("method") == "notifications/initialized" for (m, p, a, b) in S.seen if p == "/mcp" and isinstance(b, dict)),
      "the session is started properly (initialize, then initialized)")
check(C.state()["services"] and all(s["conn"] == "" for s in C.state()["services"]), "a pasted server is not one of the known ones")

# ---------------------------------------------------------------- 4. tools: read-only offer, SSE, untrusted text
specs = C.tool_specs()
names = [s[0] for s in specs]
check(names == ["heron_yard_wiki__search_pages"], f"the model is offered the read-only tool only ({names})")
check(C.relevant("what does the wiki say about the plans?") == {cid: "mcp"}, "its words make it relevant")
out = C.run_tool("heron_yard_wiki__search_pages", {"query": "plan"}, specs)
check("Kestrel Forge plan" in out, f"a tool result comes back through server-sent events ({out[:80]})")
check(any(isinstance(b, dict) and b.get("id") == 999 and "error" in b for (m, p, a, b) in S.seen if p == "/mcp"),
      "a request from the server (sampling) is answered with an error, never carried out")
check(S.calls and S.calls[-1] == {"name": "search_pages", "arguments": {"query": "plan"}}, "the call reached the server as asked")
C.set_allow(cid, "create_page", True)
check(sorted(s[0] for s in C.tool_specs()) == ["heron_yard_wiki__create_page", "heron_yard_wiki__search_pages"],
      "a tool the user ticked is offered too, as with stdio servers")
C.set_allow(cid, "create_page", False)
S.mode["sse"] = False
check("Kestrel Forge plan" in C.run_tool("heron_yard_wiki__search_pages", {"query": "plan"}), "plain JSON answers work too")
S.mode["sse"] = True

# ---------------------------------------------------------------- 5. refresh: on a 401, and before expiry, with rotation
old = json.loads(SECRETS["conn_" + cid])
S.access[old["access"]] = 0                                  # the server lets the token lapse
out = C.run_tool("heron_yard_wiki__search_pages", {"query": "plan"})
new = json.loads(SECRETS["conn_" + cid])
check("Kestrel Forge plan" in out, f"an expired token is renewed and the call goes through ({out[:60]})")
check(new["access"] != old["access"] and new["refresh"] != old["refresh"], "the new refresh token replaces the spent one")
rf = [b for (m, p, a, b) in S.seen if p == "/as/token" and b.get("grant_type") == "refresh_token"]
check(rf and rf[-1].get("resource") == MCP_URL and rf[-1].get("client_id") == old["client_id"], "the refresh carries the resource")
n_before = len(rf)
new["exp"] = time.time() + 5                                 # about to expire: renewed before use
SECRETS["conn_" + cid] = json.dumps(new)
C.run_tool("heron_yard_wiki__search_pages", {"query": "x"})
rf = [b for (m, p, a, b) in S.seen if p == "/as/token" and b.get("grant_type") == "refresh_token"]
check(len(rf) == n_before + 1, "a token about to expire is renewed before it is used")
cur = json.loads(SECRETS["conn_" + cid])
SECRETS["conn_" + cid] = json.dumps({**cur, "access": "at-from-the-other-process"})
check(R.refresh(cid, cur["access"])["access"] == "at-from-the-other-process", "a token another process renewed is used, not renewed again")
SECRETS["conn_" + cid] = json.dumps(cur)

# ---------------------------------------------------------------- 6. a refused refresh signs out
S.mode["refresh_fails"] = True
S.access[cur["access"]] = 0
out = C.run_tool("heron_yard_wiki__search_pages", {"query": "plan"})
check("signed out" in out, f"a refused refresh says signed out ({out[:80]})")
check("conn_" + cid not in SECRETS, "and its tokens are forgotten")
check(C.public(C.get(cid))["signed_in"] is False and C.tool_specs() == [], "shown signed out, and offers the model nothing")
S.mode["refresh_fails"] = False

# ---------------------------------------------------------------- 7. sign in again (the well-known fallback this time)
S.mode["prm_header"] = False
BROWSER["opened"].clear()
r = C.post("/connect/remote/start", {"id": cid})
j = wait_job(r.get("job"))
check(j["state"] == "done" and j["conn"]["id"] == cid and j["conn"]["signed_in"], f"Sign In Again keeps the same connection ({j.get('error')})")
check(any(p == "/.well-known/oauth-protected-resource/mcp" for (m, p, a, b) in S.seen), "found through the well-known address")
check(len(C.conns()) == 1 and C.get(cid)["name"] == "Heron Yard wiki", "no second connection; its name kept")
S.mode["prm_header"] = True

# ---------------------------------------------------------------- 8. edit: the address never changes, no typed secret
r = C.save_conn({"id": cid, "cfg": {"about": "wiki notes", "url": "https://elsewhere.example/mcp", "command": "evil"}, "secret": "typed"})
check(r.get("ok") and r["conn"]["cfg"]["url"] == MCP_URL and r["conn"]["cfg"]["command"] == "" and r["conn"]["cfg"]["about"] == "wiki notes",
      f"an edit changes its words only ({r})")
check(json.loads(SECRETS["conn_" + cid]).get("access", "").startswith("at-"), "a typed password never replaces its tokens")
r = C.save_conn({"kind": "mcp", "name": "X", "cfg": {"url": "https://mcp.heron-yard.example/mcp"}})
check(not r["ok"] and "Connect a Service" in r["error"], "a server address can't be added without its sign-in")

# ---------------------------------------------------------------- 9. Disconnect revokes and forgets
tok = json.loads(SECRETS["conn_" + cid])
r = C.post("/connect/remote/disconnect", {"id": cid})
check(r.get("ok") and r.get("revoked"), f"Disconnect answers ({r})")
check(tok["refresh"] in S.revoked and tok["access"] in S.revoked, "both tokens are revoked at the service")
check("conn_" + cid not in SECRETS and C.get(cid) and C.public(C.get(cid))["signed_in"] is False, "forgotten here; the connection stays, signed out")
check(not C.post("/connect/remote/disconnect", {"id": "000000000000"})["ok"], "Disconnect of an unknown connection is refused")

# ---------------------------------------------------------------- 10. Remove revokes too
j = wait_job(C.post("/connect/remote/start", {"id": cid})["job"])
tok = json.loads(SECRETS["conn_" + cid])
S.revoked.clear()
check(C.remove(cid)["ok"] and tok["refresh"] in S.revoked and "conn_" + cid not in SECRETS and C.get(cid) is None,
      "Remove revokes the tokens, forgets them and the connection")

# ---------------------------------------------------------------- 11. every refusal


def refused(mode, want, url=MCP_URL, tamper=None):
    saved = dict(S.mode)
    S.mode.update(mode)
    BROWSER["tamper"] = tamper
    n_secrets, n_conns = len(SECRETS), len(C.conns())
    try:
        r = C.post("/connect/remote/start", {"url": url, "name": "Wren Mill"})
        j = wait_job(r["job"], 8) if r.get("ok") else {"state": "failed", "error": r.get("error")}
        check(j["state"] == "failed" and want.lower() in (j.get("error") or "").lower(), f"{mode or url}: refused with “{want}” ({j})")
        check(len(SECRETS) == n_secrets and len(C.conns()) == n_conns, f"{mode or url}: nothing kept")
    finally:
        S.mode.clear()
        S.mode.update(saved)
        BROWSER["tamper"] = None


refused({"s256": False}, "PKCE S256")
refused({"iss": "wrong"}, "wrong server")
refused({"iss": "absent"}, "without saying which server")
refused({"deny": True}, "didn't allow")
refused({"dcr": False}, "app registered")
refused({"prm_resource": "http://127.0.0.1:1/other"}, "another address")
refused({"issuer_override": "http://127.0.0.1:1/as"}, "another issuer")
refused({"redirect_mcp": True}, "another address")
refused({}, "https://", url="http://mcp.heron-yard.example/mcp")
check(not any(p == "/steal" for (m, p, a, b) in S.seen), "a redirect is never followed")
S.mode["iss"] = "absent"
S.mode["iss_supported"] = False
j = wait_job(C.post("/connect/remote/start", {"url": MCP_URL, "name": "Tern Quay"})["job"])
check(j["state"] == "done", "no iss is fine from a server that never sends one")
C.remove(j["conn"]["id"])
S.mode["iss"], S.mode["iss_supported"] = "ok", True

# a tampered answer (wrong state) is turned away and the sign-in keeps waiting; Cancel stops it
BROWSER["tamper"] = lambda loc: loc.replace("state=", "state=x")
r = C.post("/connect/remote/start", {"url": MCP_URL, "name": "Saltmarsh"})
end = time.time() + 6
while time.time() < end and not any(a[0] == "callback" and a[1] == 400 for a in BROWSER["answers"]):
    time.sleep(0.05)
check(any(a[0] == "callback" and a[1] == 400 for a in BROWSER["answers"]), "an answer with the wrong state is turned away")
check(R.job(r["job"])["state"] == "waiting", "and the sign-in still waits for the real one")
check(C.post("/connect/remote/cancel", {"job": r["job"]})["ok"] and wait_job(r["job"])["state"] == "cancelled", "Cancel stops it")
BROWSER["tamper"] = None
check(not C.post("/connect/remote/job", {"job": "nope"})["ok"], "an unknown job is said to have ended")
check(not C.post("/connect/remote/start", {"id": "000000000000"})["ok"], "Sign In Again of an unknown connection is refused")

# ---------------------------------------------------------------- 12. a server that needs no sign-in; one without initialize
j = wait_job(C.post("/connect/remote/start", {"url": BASE + "/open", "name": "Open wiki"})["job"])
check(j["state"] == "done" and j["conn"]["auth"] is False and j["conn"]["signed_in"] and "conn_" + j["conn"]["id"] not in SECRETS,
      f"a server with no sign-in connects with no tokens ({j.get('error')})")
open_id = j["conn"]["id"]
check(not any(a for (m, p, a, b) in S.seen if p == "/open"), "and nothing is sent to it as a token")
S.mode["no_initialize"] = True
MCP.drop(open_id)
c = MCP.get(C.get(open_id))
check(c.version == R.NEW_PROTOCOL, "a server that doesn't know initialize is spoken to the 2026-07-28 way")
c.tools()
last = [b for (m, p, a, b) in S.seen if p == "/open" and isinstance(b, dict) and b.get("method") == "tools/list"][-1]
check(last["params"].get("_meta", {}).get("io.modelcontextprotocol/protocolVersion") == R.NEW_PROTOCOL, "with the version in _meta")
S.mode["no_initialize"] = False
MCP.drop(open_id)
C.remove(open_id)

# ---------------------------------------------------------------- 13. routes and the log
check(not C.post("/connect/remote/start", {"url": "ftp://x"})["ok"], "a bad address is refused at start")
check(C.post("/connect/remote/nope", {})["error"] == "not_found", "unknown hosted routes are not found")
log = Path(os.environ["LUKE_CONNECT_LOG"]).read_text(encoding="utf-8")
check("remote signin" in log and "at-" not in log and "rt-" not in log and "code=" not in log and "state=" not in log,
      "the log names steps only: no token, code or state")

S.close()
print(f"{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
