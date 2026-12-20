"""The web phone app (2026-12-18): which browser requests the /phone/ listener takes, and the app's own files.

Until now any request carrying Origin or Sec-Fetch-Site was refused, to keep browsers out. The web app at /phone/app/
is served by the same listener, so a browser is now let in narrowly (`browser_ok`):

- A request with neither header (the Android app, curl) is judged as before.
- Otherwise `Origin`, when present, must be this listener's own origin, and `Sec-Fetch-Site`, when present, must be
  `same-origin`. The own origin is `https://<Host>`: `tailscale serve` passes the browser's Host (pc.tailnet.ts.net)
  through unchanged and adds X-Forwarded-Host (the same name) and X-Forwarded-Proto https (ipn/ipnlocal/serve.go:
  `r.Out.Host = r.In.Host`, `addProxyForwardedHeaders`). Only when Host is a loopback name (127.0.0.1, localhost,
  [::1]: a browser on this PC, or a proxy that rewrote Host) is `http://<Host>` also its own, and X-Forwarded-Host is
  believed (as `https://<X-Forwarded-Host>`, unless X-Forwarded-Proto says http). A page from anywhere else cannot
  carry such a Host: DNS rebinding gives its own name, and its Origin would then be http://, never https://.
- The app's files (GET under /phone/app/) are also served to a navigation the user started (`Sec-Fetch-Site: none`, a
  bookmark or the home-screen icon) and to a top-level link from elsewhere (`navigate` + `document`). Nothing else
  cross-site: never an API route, never a POST.
- Auth stays the bearer token in the Authorization header (no cookies exist), so no other site can act as the phone.
- A request that came through `tailscale funnel` (the public internet; Tailscale sets Tailscale-Funnel-Request and
  strips any copy a client sends) is refused outright.
"""
import hashlib
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP_DIR = HERE / "phone_web"

PREFIX = "/phone/app/"
LOOPBACK = ("127.0.0.1", "localhost", "[::1]")
HOST_RE = re.compile(r"(\[[0-9a-f:]+\]|[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*)(:\d{1,5})?")

TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".webmanifest": "application/manifest+json", ".png": "image/png", ".svg": "image/svg+xml"}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; "
       "media-src 'self' blob:; connect-src 'self'; worker-src 'self'; manifest-src 'self'; frame-ancestors 'none'; "
       "base-uri 'none'; form-action 'none'")
HEADERS = {"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
           "X-Frame-Options": "DENY", "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Resource-Policy": "same-origin",
           "Permissions-Policy": "microphone=(self), camera=(), geolocation=(), payment=(), usb=()"}


# ------------------------------------------------------------------------------------------------ who may come in
def _host(v):
    v = (v or "").strip().lower()
    return v if v and len(v) <= 260 and HOST_RE.fullmatch(v) else ""


def _name(host):
    return host.rsplit(":", 1)[0] if not host.endswith("]") and ":" in host else host


def own_origins(h):
    """The origins this request may come from: https://<Host>; on a loopback Host also http://<Host> and the
    X-Forwarded-Host a local proxy names."""
    host = _host(h.get("Host"))
    if not host:
        return set()
    if _name(host) in LOOPBACK:
        out = {"http://" + host}
        xfh = _host((h.get("X-Forwarded-Host") or "").split(",")[0])
        if xfh and (h.get("X-Forwarded-Proto") or "https").strip().lower() == "https":
            out.add("https://" + (xfh[:-4] if xfh.endswith(":443") else xfh))
        return out
    return {"https://" + (host[:-4] if host.endswith(":443") else host)}


def browser_ok(h, method, static):
    """True when this request may go on (see the top). h: the request headers (case-insensitive .get)."""
    if h.get("Tailscale-Funnel-Request") is not None:
        return False
    origin, site = h.get("Origin"), h.get("Sec-Fetch-Site")
    if origin is None and site is None:
        return True
    if origin is not None and origin.strip().lower() not in own_origins(h):
        return False
    site = (site or "").strip().lower()
    if site in ("", "same-origin"):
        return True
    if static and method in ("GET", "HEAD") and origin is None:
        if site == "none":
            return True
        if (h.get("Sec-Fetch-Mode") or "").lower() == "navigate" and (h.get("Sec-Fetch-Dest") or "").lower() == "document":
            return True
    return False


# ------------------------------------------------------------------------------------------------ the app's files
_CACHE = {}


def _files():
    """published path (after /phone/app/) -> source file. Only the app folder's own files of known types and its
    icons/. No font files: the app uses the system font stack (docs/design.md)."""
    out = {}
    if APP_DIR.is_dir():
        for p in list(APP_DIR.iterdir()) + (list((APP_DIR / "icons").iterdir()) if (APP_DIR / "icons").is_dir() else []):
            if p.is_file() and p.suffix in TYPES:
                out[p.relative_to(APP_DIR).as_posix()] = p
    out[""] = APP_DIR / "index.html"
    return out


def static(path):
    """-> (status, body, content type, headers) for GET <path>, or None when path is not under /phone/app."""
    if path == "/phone/app":
        return 301, b"", "text/plain", {"Location": PREFIX}
    if not path.startswith(PREFIX):
        return None
    rel = path[len(PREFIX):]
    src = _files().get(rel)
    if src is None or not src.is_file():
        return 404, b"", "text/plain", {}
    try:
        st = src.stat()
        got = _CACHE.get(src)
        if not got or got[0] != (st.st_mtime_ns, st.st_size):
            body = src.read_bytes()
            got = ((st.st_mtime_ns, st.st_size), body, '"' + hashlib.sha256(body).hexdigest()[:20] + '"')
            _CACHE[src] = got
    except OSError:
        return 404, b"", "text/plain", {}
    hdr = dict(HEADERS)
    hdr["ETag"] = got[2]
    long = src.suffix == ".png"
    hdr["Cache-Control"] = "public, max-age=604800" if long else "no-cache"
    if rel == "sw.js":
        hdr["Service-Worker-Allowed"] = PREFIX
    return 200, got[1], TYPES[src.suffix], hdr
