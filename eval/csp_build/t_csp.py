"""Script-src for Luke's own pages (1.3.x cleanup): luke_csp's hashes, and the policy luke_server's Handler sends.

    python t_csp.py        (server-venv's Python: it imports luke_server, as the server does)

1. luke_csp: inline-script hashes as a browser computes them (CRLF/CR read as LF, <script src> skipped, no repeats).
2. Every page in interface/ui that is served (index, term, classic, nightdesk) has every inline script covered, no
   inline event attributes or javascript: links (which a hash cannot allow), and no blob: worklet (script-src governs
   AudioWorklet modules: the capture worklet is ui/cap-worklet.js).
3. luke_server.Handler on a scratch port (never 8750): pages get script-src 'self' plus their own hashes, every other
   answer (JSON, 404, 403, a .js file) gets script-src 'none', and the frame directives stay on all of them.
"""
import base64
import hashlib
import re
import sys
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

IFACE = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
UI = IFACE / "ui"
import luke_csp  # noqa: E402

ok, fails = 0, []


def check(c, what, got=None):
    global ok
    if c:
        ok += 1
        print("ok   " + what)
    else:
        fails.append(what)
        print("FAIL " + what + ("" if got is None else f"  (got {str(got)[:300]!r})"))


def sha(text):
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode()).digest()).decode() + "'"


print("== 1 hashes")
h = luke_csp.inline_hashes(b"<!doctype html><script>a()</script><script src='/x.js'></script><SCRIPT type=\"text/javascript\">b()\r\nc()</SCRIPT >"
                           b"<script>a()</script>")
check(h == [sha("a()"), sha("b()\nc()")], "two inline scripts, CRLF read as LF, src skipped, repeats once", h)
check(luke_csp.inline_hashes(b"<p>no script</p>") == [], "a page with no inline script has no hashes")
pol = luke_csp.page_policy(b"<script>a()</script>")
check(pol.startswith(luke_csp.BASE) and f"script-src 'self' {sha('a()')}" in pol, "page_policy: base, then 'self' and the hash", pol)
check("unsafe-inline" not in pol and "unsafe-eval" not in pol and "blob:" not in pol, "no unsafe-inline, unsafe-eval or blob:")
check(luke_csp.for_page(b"<script>a()</script>") == pol and luke_csp.for_page(b"<script>a()</script>") == pol, "for_page caches the same answer")
check("script-src 'none'" in luke_csp.NOT_A_PAGE and luke_csp.NOT_A_PAGE.startswith(luke_csp.BASE), "other answers run no script")

print("\n== 2 the served pages")
PAGES = ["index.html", "term.html", "classic.html", "nightdesk.html"]
for name in PAGES:
    raw = (UI / name).read_bytes()
    n_inline = sum(1 for m in re.finditer(rb"<script(\s[^>]*)?>", raw, re.I) if not (m.group(1) and b"src" in m.group(1)))
    check(len(luke_csp.inline_hashes(raw)) >= 1 and n_inline >= 1, f"{name}: {n_inline} inline script(s) hashed")
    check(not re.search(rb"<[a-z][^>]*\son[a-z]+\s*=", raw, re.I), f"{name}: no inline event attribute (a hash cannot allow one)")
    check(b"javascript:" not in raw, f"{name}: no javascript: link")
    check(not re.search(rb"addModule\(\s*URL\.createObjectURL", raw), f"{name}: the capture worklet is not a blob: URL")
    if b"CAP_WORKLET" in raw:
        check(b"'/cap-worklet.js'" in raw, f"{name}: the capture worklet is /cap-worklet.js")
wk = (UI / "cap-worklet.js").read_text(encoding="utf-8")
check("registerProcessor('cap',Cap)" in wk and "AudioWorkletProcessor" in wk, "ui/cap-worklet.js registers the 'cap' processor")
src_js = b"".join(p.read_bytes() for p in sorted((UI / "src" / "js").glob("*.js")))
check(not re.search(rb"""['"`][^'"`\n]*<[a-z][^>]*\son(click|load|error|input|change|key\w+|mouse\w+|submit|focus|blur)\s*=""", src_js, re.I),
      "no page script builds markup with an inline event attribute")
check(not re.search(rb"\bnew Function\(|\beval\(|setTimeout\(\s*['\"`]|setInterval\(\s*['\"`]", src_js), "no eval, new Function or string timers")

print("\n== 3 the server's answers (scratch port)")
import luke_server  # noqa: E402

SRV = ThreadingHTTPServer(("127.0.0.1", 0), luke_server.Handler)
threading.Thread(target=SRV.serve_forever, daemon=True).start()
PORT = SRV.server_address[1]


def get(path, extra=None):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", headers={"Host": "127.0.0.1:8750", **(extra or {})})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


def frames(csp):
    return all(d in csp for d in ("frame-ancestors 'none'", "base-uri 'none'", "object-src 'none'", "form-action 'none'"))


for path, name in (("/", "index.html"), ("/index.html", "index.html"), ("/term.html", "term.html"),
                   ("/classic.html", "classic.html"), ("/nightdesk.html", "nightdesk.html")):
    code, hd, body = get(path)
    csps = hd.get_all("Content-Security-Policy") or []
    csp = csps[0] if csps else ""
    want = luke_csp.inline_hashes((UI / name).read_bytes())
    check(code == 200 and len(csps) == 1 and frames(csp), f"GET {path}: 200, one CSP with the frame directives", csps)
    check("script-src 'self'" in csp and all(w in csp for w in want) and "unsafe-inline" not in csp,
          f"GET {path}: script-src 'self' and its {len(want)} hash(es)", csp)
    check(hd.get("X-Frame-Options") == "DENY", f"GET {path}: X-Frame-Options DENY")
for path, extra, want_code in (("/health", None, 200), ("/cap-worklet.js", None, 200), ("/no-such-file.js", None, 404),
                               ("/health", {"Origin": "https://evil.example"}, 403)):
    code, hd, _b = get(path, extra)
    csps = hd.get_all("Content-Security-Policy") or []
    check(code == want_code and csps == [luke_csp.NOT_A_PAGE], f"GET {path} -> {code}: script-src 'none' and the frame directives", csps)
code, hd, _b = get("/health")
check("sha256-" not in (hd.get("Content-Security-Policy") or ""), "a page's hashes never carry over to the next answer")
code, hd, body = get("/cap-worklet.js")
check(hd.get("Content-Type") == "application/javascript" and b"registerProcessor" in body, "the worklet is served as JavaScript")
SRV.shutdown()

print(f"\n{ok} passed, {len(fails)} failed")
for f in fails:
    print("  FAIL", f)
sys.exit(1 if fails else 0)
