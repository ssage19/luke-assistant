"""1.3.1 review fix: a hosted MCP server's address is looked up ONCE, checked to be public, and the request connects to
that very address (luke_connect_mcp_remote._http). A name that answers public for the check and private for the
request (DNS rebinding, TTL 0) must never reach the private address.
Stand-ins only: socket.getaddrinfo is replaced for the run, a listener on 127.0.0.1 counts any connection that
reaches it, and the "public" address is never really dialled (the connect is replaced by a recorder).
    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe t_rebind.py
"""
import os
import socket
import sys
import threading

IFACE = next(p for p in __import__("pathlib").Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
os.environ.pop("LUKE_MCP_HTTP_LOOPBACK", None)
import luke_connect_mcp_remote as R  # noqa: E402

ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


# a private listener that counts what reaches it
lst = socket.socket()
lst.bind(("127.0.0.1", 0))
lst.listen(8)
PORT = lst.getsockname()[1]
HITS = []


def _accept():
    while True:
        try:
            c, _ = lst.accept()
        except OSError:
            return
        HITS.append(1)
        c.close()


threading.Thread(target=_accept, daemon=True).start()

PUBLIC = "93.184.216.34"
CALLS = []
real_gai = socket.getaddrinfo


def rebinding_gai(host, port, *a, **k):
    """The first answer is public, every later one is this PC (what a TTL-0 rebinding name does)."""
    if host != "rebind.example":
        return real_gai(host, port, *a, **k)
    CALLS.append(host)
    ip = PUBLIC if len(CALLS) == 1 else "127.0.0.1"
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port))]


DIALLED = []


def recording_pinned(addrs, timeout):
    DIALLED.append([sa[0] for _f, sa in addrs])
    raise OSError("stand-in: not dialled")


socket.getaddrinfo = rebinding_gai
real_pinned = R._pinned_socket
R._pinned_socket = recording_pinned
try:
    for method, kind in (("POST", "a tool call"), ("GET", "a metadata read")):
        CALLS.clear()
        DIALLED.clear()
        try:
            R._http(method, f"https://rebind.example:{PORT}/mcp", {"Authorization": "Bearer stand-in"}, b"{}" if method == "POST" else None, timeout=3)
            raised = False
        except R.McpError:
            raised = True
        check(len(CALLS) == 1, f"{kind}: the name is looked up once ({len(CALLS)})")
        check(DIALLED == [[PUBLIC]], f"{kind}: it connects to the checked public address only ({DIALLED})")
        check(raised, f"{kind}: no answer is reported as an error")
    import time
    time.sleep(0.3)
    check(not HITS, f"nothing reached the private address ({len(HITS)} connections)")

    # a token request (the code, the PKCE verifier) goes the same way
    CALLS.clear()
    DIALLED.clear()
    try:
        R._form(f"https://rebind.example:{PORT}/token", {"grant_type": "authorization_code", "code": "x", "code_verifier": "y"})
    except R.McpError:
        pass
    check(len(CALLS) == 1 and DIALLED == [[PUBLIC]], f"a token request: one lookup, the checked address ({CALLS}, {DIALLED})")
finally:
    R._pinned_socket = real_pinned

# a name that answers private straight away is refused before any connection
socket.getaddrinfo = lambda host, port, *a, **k: ([(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.7", port))]
                                                  if host == "private.example" else real_gai(host, port, *a, **k))
try:
    R._http("GET", "https://private.example/mcp")
    check(False, "a private answer is refused")
except R.McpError as e:
    check("private network" in str(e), f"a private answer is refused ({e})")
# one public and one private answer: refused as a whole
socket.getaddrinfo = lambda host, port, *a, **k: ([(socket.AF_INET, socket.SOCK_STREAM, 6, "", (PUBLIC, port)),
                                                   (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port))]
                                                  if host == "mixed.example" else real_gai(host, port, *a, **k))
why, addrs = R._checked_addrs("https://mixed.example/mcp")
check(bool(why) and not addrs, f"a public and a private answer together are refused ({why!r})")
socket.getaddrinfo = real_gai

# the TLS check names the host, not the address; no proxy is used
conn = R._PinnedHTTPS("rebind.example", 443, [(socket.AF_INET, (PUBLIC, 443))], timeout=3)
check(conn.host == "rebind.example" and conn._context.check_hostname and conn._context.verify_mode == __import__("ssl").CERT_REQUIRED,
      "the certificate is checked for the host's name")
check(not hasattr(R, "_OPENER"), "no urllib opener left (it would resolve the name again, and could go through a proxy)")

lst.close()
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
