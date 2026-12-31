"""The Content-Security-Policy on every answer of 8750 (the PC page's server).

Every answer carries `BASE` (no frames, no base address, no plugins, no form posts). A page from `ui\\` (index.html,
term.html, classic.html, nightdesk.html) also gets `script-src 'self'` plus the SHA-256 of each of its own inline
scripts, so only Luke's own files and exactly the inline scripts the page was built with may run: an injected
`<script>`, an `onclick=` attribute or a `javascript:` link is refused by the browser. Every other answer (JSON, files,
errors) gets `script-src 'none'`.

The hashes are taken from the bytes being served (cached by their digest), so a rebuilt page (`ui\\build_page.py`) or
an edited old look is covered at once and can never go out with stale hashes. The HTML parser turns CRLF and CR into
LF before the browser hashes a script, so the text is normalised the same way here.

What stays open on purpose: `style-src` (the pages and xterm set inline styles), `connect-src` (the page's own fetches
and its WebSocket are same-origin anyway), `img-src`/`media-src` (speech is played from blob: URLs). The microphone's
AudioWorklet, which script-src governs, is a file of its own (`ui\\cap-worklet.js`), not a blob: URL.
"""
import base64
import hashlib
import re
import threading

BASE = "frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'none'"
NOT_A_PAGE = BASE + "; script-src 'none'"

_SCRIPT = re.compile(rb"<script(\s[^>]*)?>(.*?)</script\s*>", re.I | re.S)
_SRC = re.compile(rb"\ssrc\s*=", re.I)
_CACHE = {}
_LOCK = threading.Lock()


def inline_hashes(html):
    """The CSP source expressions ('sha256-…') of the inline scripts in `html` (bytes), in page order, no repeats."""
    out = []
    for m in _SCRIPT.finditer(html):
        if m.group(1) and _SRC.search(m.group(1)):
            continue                                   # <script src=…>: covered by 'self'
        body = m.group(2).replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        h = "'sha256-" + base64.b64encode(hashlib.sha256(body).digest()).decode() + "'"
        if h not in out:
            out.append(h)
    return out


def page_policy(html):
    """The whole policy for a page whose bytes are `html`."""
    return " ".join([BASE + "; script-src 'self'"] + inline_hashes(html))


def for_page(html):
    """page_policy(), remembered for the last few page versions served."""
    key = hashlib.sha256(html).digest()
    with _LOCK:
        got = _CACHE.get(key)
    if got is None:
        got = page_policy(html)
        with _LOCK:
            if len(_CACHE) > 16:
                _CACHE.clear()
            _CACHE[key] = got
    return got
