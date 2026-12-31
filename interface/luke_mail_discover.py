"""Find an email account's IMAP server from the address alone (1.3.1, roadmap item 31). Read-only lookups, in order:

  1. a small table of the big providers (Gmail, Outlook.com, iCloud, Yahoo, AOL, Fastmail, Zoho, Proton Mail Bridge)
  2. Mozilla's ISPDB (Thunderbird's database): GET https://autoconfig.thunderbird.net/v1.1/<domain>
  3. the domain's own autoconfig: https://autoconfig.<domain>/mail/config-v1.1.xml, then
     https://<domain>/.well-known/autoconfig/mail/config-v1.1.xml
  4. the domain's MX record (Google Workspace, Microsoft 365, or a host whose base domain is in 1-3)
  5. the domain's _imaps._tcp SRV record (RFC 6186), only when its target is inside the domain or the MX base domain

What leaves this PC: the domain only (never the address, never the part before the @): Thunderbird's own
?emailaddress= is not sent. https only (plain http only to 127.0.0.1, for tests), no redirects, short timeouts, at most
64 KB read. DNS through the system's nslookup (stdlib has no MX/SRV lookup); none when it is missing.

Everything found is untrusted: a config may name only an SSL or STARTTLS server with a real host name (never an IP
address, never "plain"); the page shows what was found before any password is sent, and the connection's own test
(luke_connect.save_conn) checks the server's certificate against that name.

    discover(address) -> {ok, host, port, tls, user, source, provider, name, password_ok, app_password_url,
                          help: [two lines], note} | {ok: False, error}

Results are cached by domain (6 h; a miss for 10 min). Tests point ISPDB / OWN_URLS at stand-in servers on 127.0.0.1
and replace _nslookup.
"""
import concurrent.futures as cf
import re
import shutil
import ssl
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ISPDB = "https://autoconfig.thunderbird.net/v1.1/"
OWN_URLS = ("https://autoconfig.{d}/mail/config-v1.1.xml", "https://{d}/.well-known/autoconfig/mail/config-v1.1.xml")
TIMEOUT = 6
DNS_TIMEOUT = 5
MAX_BYTES = 64 * 1024
TTL_HIT, TTL_MISS = 6 * 3600, 600
MAX_CACHE = 200
LOOP = ("127.0.0.1", "localhost", "::1")
_CACHE = {}
_LOCK = threading.Lock()
STATS = {"fetched": [], "dns": []}          # what was asked (urls, names): the tests read it; never the address

_LABEL = r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)"
_HOST = re.compile(rf"^{_LABEL}(?:\.{_LABEL})*\.(?:[a-z]{{2,63}}|xn--[a-z0-9-]{{1,59}})$")
_LOCAL = re.compile(r"^[A-Za-z0-9!#$%&'*+/=?^_`{|}~.-]{1,64}$")

APPLE_PW = "https://account.apple.com/account/manage"
PROVIDERS = {
    "gmail": {"name": "Gmail", "host": "imap.gmail.com", "port": 993, "tls": "ssl", "user": "%EMAILADDRESS%",
              "app_password_url": "https://myaccount.google.com/apppasswords",
              "help": ["Gmail needs an app password: turn on 2-Step Verification, then make one on the page that opens.",
                       "Paste it as the password below. Your usual Google password won't work here."]},
    "google_workspace": {"name": "Google Workspace", "host": "imap.gmail.com", "port": 993, "tls": "ssl", "user": "%EMAILADDRESS%",
                         "app_password_url": "https://myaccount.google.com/apppasswords",
                         "help": ["A work Google account needs an app password, if your organisation allows them.",
                                  "If the page says they aren't available, ask whoever runs your email."]},
    "outlook": {"name": "Outlook.com", "host": "outlook.office365.com", "port": 993, "tls": "ssl", "user": "%EMAILADDRESS%",
                "password_ok": False,
                "help": ["Outlook.com only lets mail programs in through a Microsoft sign-in, which Luke can't do yet.",
                         "A password, even an app password, is refused."]},
    "microsoft365": {"name": "Microsoft 365", "host": "outlook.office365.com", "port": 993, "tls": "ssl", "user": "%EMAILADDRESS%",
                     "password_ok": False,
                     "help": ["Microsoft 365 mail only lets mail programs in through a Microsoft sign-in, which Luke can't do yet.",
                              "A password is refused unless your organisation has turned basic sign-in back on."]},
    "icloud": {"name": "iCloud Mail", "host": "imap.mail.me.com", "port": 993, "tls": "ssl", "user": "%EMAILLOCALPART%",
               "app_password_url": APPLE_PW,
               "help": ["iCloud needs an app-specific password: Sign-In and Security, then App-Specific Passwords.",
                        "The user name is the part of your address before the @."]},
    "yahoo": {"name": "Yahoo Mail", "host": "imap.mail.yahoo.com", "port": 993, "tls": "ssl", "user": "%EMAILADDRESS%",
              "app_password_url": "https://login.yahoo.com/account/security",
              "help": ["Yahoo needs an app password: on the page that opens, choose to make one and name it Luke.",
                       "Paste it as the password below. Your usual Yahoo password won't work here."]},
    "aol": {"name": "AOL Mail", "host": "imap.aol.com", "port": 993, "tls": "ssl", "user": "%EMAILADDRESS%",
            "app_password_url": "https://login.aol.com/account/security",
            "help": ["AOL needs an app password: on Account Security, choose Generate app password.",
                     "Paste it as the password below. Your usual AOL password won't work here."]},
    "fastmail": {"name": "Fastmail", "host": "imap.fastmail.com", "port": 993, "tls": "ssl", "user": "%EMAILADDRESS%",
                 "app_password_url": "https://www.fastmail.com/help/articles/360058752854",
                 "help": ["Fastmail needs an app password: Settings, Privacy & Security, Manage app passwords.",
                          "Give it mail access. Basic plans don't include IMAP."]},
    "zoho": {"name": "Zoho Mail", "host": "imap.zoho.com", "port": 993, "tls": "ssl", "user": "%EMAILADDRESS%",
             "app_password_url": "https://accounts.zoho.com/home#security/app_password",
             "help": ["With two-step sign-in on, Zoho needs an app password: Security, then App Passwords.",
                      "Paste it as the password below."]},
    "proton": {"name": "Proton Mail", "host": "127.0.0.1", "port": 1143, "tls": "starttls", "user": "%EMAILADDRESS%",
               "app_password_url": "https://proton.me/mail/bridge",
               "help": ["Proton Mail needs Proton Mail Bridge running on this PC.",
                        "Use the port and password Bridge shows, not your Proton password."]},
}
KNOWN = {**dict.fromkeys(("gmail.com", "googlemail.com"), "gmail"),
         **dict.fromkeys(("outlook.com", "hotmail.com", "live.com", "msn.com", "hotmail.co.uk", "live.co.uk",
                          "outlook.co.uk", "hotmail.fr", "hotmail.de", "hotmail.it", "hotmail.es"), "outlook"),
         **dict.fromkeys(("icloud.com", "me.com", "mac.com"), "icloud"),
         **dict.fromkeys(("yahoo.com", "ymail.com", "rocketmail.com", "yahoo.co.uk", "yahoo.fr", "yahoo.de",
                          "yahoo.ca", "yahoo.com.au"), "yahoo"),
         **dict.fromkeys(("aol.com", "aim.com"), "aol"),
         **dict.fromkeys(("fastmail.com", "fastmail.fm"), "fastmail"),
         **dict.fromkeys(("zoho.com", "zohomail.com"), "zoho"),
         **dict.fromkeys(("proton.me", "protonmail.com", "protonmail.ch", "pm.me"), "proton")}
MX_KNOWN = {"google.com": "google_workspace", "googlemail.com": "google_workspace", "outlook.com": "microsoft365",
            "icloud.com": "icloud", "yahoodns.net": "yahoo", "messagingengine.com": "fastmail", "zoho.com": "zoho"}
TWO_LEVEL = {"co.uk", "org.uk", "ac.uk", "gov.uk", "me.uk", "com.au", "net.au", "org.au", "co.nz", "co.jp", "com.br",
             "co.za", "co.in", "com.mx", "com.sg", "com.tr", "co.kr"}


# ---------------------------------------------------------------- the address
def split_address(address):
    """'Robin <robin@Heron-Yard.example>' or 'robin@heron-yard.example' -> (local part, lowercase ASCII domain), or
    ("", "") when it is not one address."""
    a = str(address or "").strip()
    m = re.fullmatch(r"[^<>]*<([^<>]+)>", a)
    if m:
        a = m.group(1).strip()
    if a.count("@") != 1 or len(a) > 254:
        return "", ""
    local, dom = a.split("@")
    dom = dom.strip().rstrip(".").lower()
    try:
        dom = dom.encode("idna").decode("ascii")
    except (UnicodeError, ValueError):
        return "", ""
    if not _LOCAL.match(local) or not _HOST.match(dom) or len(dom) > 253:
        return "", ""
    return local, dom


def base_domain(host):
    """mx1.mail.hoster.co.uk -> hoster.co.uk; aspmx.l.google.com -> google.com (no public suffix list: a short one)."""
    parts = host.lower().rstrip(".").split(".")
    n = 3 if len(parts) >= 3 and ".".join(parts[-2:]) in TWO_LEVEL else 2
    return ".".join(parts[-n:])


def _inside(host, dom):
    host = host.lower().rstrip(".")
    return host == dom or host.endswith("." + dom)


# ---------------------------------------------------------------- fetching
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):          # a redirect could lead to http or anywhere: none are followed
        return None


def _allowed(url):
    u = urllib.parse.urlsplit(url)
    return u.scheme == "https" or (u.scheme == "http" and (u.hostname or "") in LOOP)


def _get(url, timeout=None):
    """GET -> bytes (at most MAX_BYTES), or None for anything but a 200."""
    if not _allowed(url):
        return None
    STATS["fetched"].append(url)
    opener = urllib.request.build_opener(_NoRedirect, urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    req = urllib.request.Request(url, headers={"User-Agent": "LUKE-mail-setup/1", "Accept": "application/xml, text/xml, */*"})
    try:
        with opener.open(req, timeout=timeout or TIMEOUT) as r:
            if getattr(r, "status", 200) != 200:
                return None
            data = r.read(MAX_BYTES + 1)
    except Exception:  # noqa: BLE001  (URLError, OSError, http.client errors: all mean "nothing here")
        return None
    return data if len(data) <= MAX_BYTES else None


def parse_config(data):
    """Thunderbird's config-v1.1 XML -> the first usable IMAP server {host, port, tls, user, password_ok, oauth_only},
    or None. Usable: type imap, socketType SSL or STARTTLS (never plain), a real host name, a port 1..65535. An entry
    that offers only OAuth2 is kept but marked (Luke has no OAuth sign-in)."""
    if not data or re.search(rb"<!(?:DOCTYPE|ENTITY)", data[:4096], re.I):
        return None
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return None
    best = None
    for srv in root.iter("incomingServer"):
        if (srv.get("type") or "").lower() != "imap":
            continue
        host = (srv.findtext("hostname") or "").strip().lower().rstrip(".")
        sock = (srv.findtext("socketType") or "").strip().upper()
        try:
            port = int((srv.findtext("port") or "").strip())
        except ValueError:
            continue
        if sock not in ("SSL", "STARTTLS") or not _HOST.match(host) or not 1 <= port <= 65535:
            continue
        auths = [(a.text or "").strip().lower() for a in srv.findall("authentication")]
        pw = any(a in ("password-cleartext", "plain", "password-encrypted", "secure") for a in auths) or not auths
        one = {"host": host, "port": port, "tls": "ssl" if sock == "SSL" else "starttls",
               "user": (srv.findtext("username") or "%EMAILADDRESS%").strip()[:200], "password_ok": pw}
        if pw:
            return one
        best = best or one
    return best


def _ispdb(dom):
    return parse_config(_get(ISPDB.rstrip("/") + "/" + urllib.parse.quote(dom)))


def _own(dom):
    for tpl in OWN_URLS:
        got = parse_config(_get(tpl.format(d=dom)))
        if got:
            return got
    return None


def _by_config(dom):
    """ISPDB and the domain's own autoconfig, asked at the same time; ISPDB wins when both answer."""
    with cf.ThreadPoolExecutor(2) as ex:
        a, b = ex.submit(_ispdb, dom), ex.submit(_own, dom)
        ra, rb = a.result(), b.result()
    if ra:
        return ra, "ispdb"
    if rb:
        return rb, "autoconfig"
    return None, ""


# ---------------------------------------------------------------- DNS (nslookup)
def _nslookup(kind, name):
    """-> nslookup's output for one record type, or "" (none here, or no answer in DNS_TIMEOUT)."""
    exe = shutil.which("nslookup")
    if not exe:
        return ""
    STATS["dns"].append((kind, name))
    try:
        import luke_platform
        flags = luke_platform.NO_WINDOW
    except Exception:  # noqa: BLE001
        flags = 0
    try:
        p = subprocess.run([exe, f"-type={kind}", name + "."], capture_output=True, text=True, timeout=DNS_TIMEOUT,
                           creationflags=flags, stdin=subprocess.DEVNULL, encoding="utf-8", errors="replace")
        return p.stdout or ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def mx_hosts(dom):
    """The domain's mail exchangers, best first."""
    out = []
    for ln in _nslookup("MX", dom).splitlines():
        m = (re.search(r"MX preference\s*=\s*(\d+),\s*mail exchanger\s*=\s*(\S+)", ln, re.I)
             or re.search(r"mail exchanger\s*=\s*(\d+)\s+(\S+)", ln, re.I))
        if m:
            h = m.group(2).rstrip(".").lower()
            if _HOST.match(h):
                out.append((int(m.group(1)), h))
    return [h for _, h in sorted(out)]


def srv_imaps(dom):
    """_imaps._tcp.<domain> -> [(priority, port, target)] (a target of "." means no service: left out)."""
    text, out = _nslookup("SRV", "_imaps._tcp." + dom), []
    for m in re.finditer(r"service\s*=\s*(\d+)\s+\d+\s+(\d+)\s+(\S+)", text, re.I):         # Linux, macOS
        out.append((int(m.group(1)), int(m.group(2)), m.group(3).rstrip(".").lower()))
    for m in re.finditer(r"priority\s*=\s*(\d+)\s+weight\s*=\s*\d+\s+port\s*=\s*(\d+)\s+svr hostname\s*=\s*(\S+)", text, re.I):
        out.append((int(m.group(1)), int(m.group(2)), m.group(3).rstrip(".").lower()))
    return sorted(x for x in out if _HOST.match(x[2]) and 1 <= x[1] <= 65535)


# ---------------------------------------------------------------- the lookup
def _provider(key, source):
    p = PROVIDERS[key]
    return {"host": p["host"], "port": p["port"], "tls": p["tls"], "user": p["user"], "password_ok": p.get("password_ok", True),
            "provider": key, "source": source}


def _find(dom):
    """-> a template (the user still has %EMAIL…% in it) or None. Network and DNS, no address."""
    if dom in KNOWN:
        return _provider(KNOWN[dom], "known")
    got, src = _by_config(dom)
    if got:
        return dict(got, provider="", source=src)
    mx = mx_hosts(dom)
    mx_base = base_domain(mx[0]) if mx else ""
    if mx_base and mx_base != dom:
        if mx_base in MX_KNOWN:
            return _provider(MX_KNOWN[mx_base], "mx")
        if mx_base in KNOWN:
            return _provider(KNOWN[mx_base], "mx")
        got, _ = _by_config(mx_base)
        if got:
            return dict(got, provider="", source="mx")
    for _prio, port, target in srv_imaps(dom):
        if _inside(target, dom) or (mx_base and _inside(target, mx_base)):
            return {"host": target, "port": port, "tls": "ssl", "user": "%EMAILADDRESS%", "password_ok": True,
                    "provider": "", "source": "srv"}
    return None


def _cached(dom):
    now = time.time()
    with _LOCK:
        hit = _CACHE.get(dom)
        if hit and now - hit[0] < (TTL_HIT if hit[1] else TTL_MISS):
            return True, hit[1]
    return False, None


def _remember(dom, v):
    with _LOCK:
        _CACHE[dom] = (time.time(), v)
        if len(_CACHE) > MAX_CACHE:
            for k in sorted(_CACHE, key=lambda k: _CACHE[k][0])[:len(_CACHE) - MAX_CACHE]:
                _CACHE.pop(k, None)


def forget_cache():
    with _LOCK:
        _CACHE.clear()


def _user(tpl, local, dom):
    u = tpl.replace("%EMAILADDRESS%", f"{local}@{dom}").replace("%EMAILLOCALPART%", local).replace("%EMAILDOMAIN%", dom)
    u = u.replace("%REALNAME%", "")
    return u if "%" not in u and u.strip() else f"{local}@{dom}"


SOURCE_WORDS = {"known": "", "ispdb": "Found in Thunderbird's list of mail providers.",
                "autoconfig": "Found in your mail provider's own settings file.",
                "mx": "Found from where your domain's mail goes.", "srv": "Found in your domain's DNS records."}


def discover(address):
    local, dom = split_address(address)
    if not dom:
        return {"ok": False, "error": "That doesn't look like an email address."}
    seen, tpl = _cached(dom)
    if not seen:
        try:
            tpl = _find(dom)
        except Exception:  # noqa: BLE001  (a lookup must never take the server down)
            tpl = None
        _remember(dom, tpl)
    if not tpl:
        return {"ok": False, "domain": dom,
                "error": f"I couldn't find the mail server for {dom}. Type it below; your provider's help pages give it."}
    p = PROVIDERS.get(tpl.get("provider") or "", {})
    out = {"ok": True, "domain": dom, "host": tpl["host"], "port": tpl["port"], "tls": tpl["tls"],
           "user": _user(tpl["user"], local, dom), "source": tpl["source"], "provider": tpl.get("provider") or "",
           "name": p.get("name") or "", "password_ok": bool(tpl.get("password_ok", True)),
           "app_password_url": p.get("app_password_url") or "", "help": list(p.get("help") or []),
           "note": SOURCE_WORDS.get(tpl["source"], "")}
    if not out["password_ok"] and not out["help"]:
        out["help"] = ["This server only lets mail programs in through a sign-in page, which Luke can't do yet.",
                       "Ask your provider whether it offers app passwords."]
    return out
