"""Security checks against the running server (8750) and session host (8751). Opens nothing outside scratch.
python t_security.py"""
import base64, http.client, json, os, socket, sys, time
sys.path.insert(0, r"D:\LUKE\interface")
import luke_term

ok = fail = 0
EVIL = "http://evil.example"


def check(name, cond, extra=""):
    global ok, fail
    if cond:
        ok += 1
        print("ok  ", name)
    else:
        fail += 1
        print("FAIL", name, extra)


def req(method, path, headers=None, body=None, host="127.0.0.1:8750"):
    c = http.client.HTTPConnection("127.0.0.1", 8750, timeout=10)
    h = {"Host": host}
    h.update(headers or {})
    c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, data


st, data = req("GET", "/term/key")
KEY = json.loads(data)["key"]
check("same-origin page gets the key", st == 200 and len(KEY) >= 40)
GETS = ["/term/key", "/term/state", "/term/since?id=000000000000&t=0"]
POSTS = ["/term/open", "/term/answer", "/term/send", "/term/close", "/term/forget", "/term/notify", "/term/host"]
for p in GETS:
    s1, _ = req("GET", p, {"Origin": EVIL, "X-Luke-Key": KEY})
    s2, _ = req("GET", p, {"Sec-Fetch-Site": "cross-site", "X-Luke-Key": KEY})
    s3, _ = req("GET", p, {"X-Luke-Key": KEY}, host="evil.example:8750")
    check(f"GET {p}: other origin / cross-site / foreign Host refused", (s1, s2, s3) == (403, 403, 403), (s1, s2, s3))
for p in GETS[1:]:
    s, _ = req("GET", p)
    check(f"GET {p}: no key refused", s == 403, s)
for p in POSTS:
    body = {"folder": r"D:\LUKE\eval\sessions_build\scratch\Kestrel Forge", "id": "000000000000", "key": "sec-test", "restart": True}
    s1, _ = req("POST", p, {"Origin": EVIL, "X-Luke-Key": KEY, "Content-Type": "application/json"}, body)
    s2, _ = req("POST", p, {"Content-Type": "application/json"}, body)
    s3, _ = req("POST", p, {"X-Luke-Key": KEY, "Content-Type": "text/plain"}, body)      # what a cross-site form could send
    s4, _ = req("POST", p, {"X-Luke-Key": "x" * 43, "Content-Type": "application/json"}, body)
    check(f"POST {p}: other origin / no key / form type / wrong key refused", (s1, s2, s3, s4) == (403, 403, 403, 403), (s1, s2, s3, s4))
# preflight gets no CORS permission
c = http.client.HTTPConnection("127.0.0.1", 8750, timeout=5)
c.request("OPTIONS", "/term/open", headers={"Origin": EVIL, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "x-luke-key,content-type"})
r = c.getresponse(); r.read()
check("preflight answers with no Access-Control-Allow-Origin", r.getheader("Access-Control-Allow-Origin") is None)


def ws(origin, key, sid="000000000000", host="127.0.0.1:8750"):
    s = socket.create_connection(("127.0.0.1", 8750), timeout=5)
    k = base64.b64encode(os.urandom(16)).decode()
    hdr = f"GET /term/ws HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {k}\r\nSec-WebSocket-Version: 13\r\n"
    if origin:
        hdr += f"Origin: {origin}\r\n"
    s.sendall((hdr + "\r\n").encode())
    resp = s.recv(4096).decode("latin-1")
    code = int(resp.split(" ")[1])
    if code != 101:
        s.close()
        return code, ""
    payload = json.dumps({"k": key, "id": sid}).encode()
    mask = os.urandom(4)
    frame = bytes([0x81, 0x80 | len(payload)]) + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    s.sendall(frame)
    time.sleep(0.5)
    try:
        got = s.recv(4096)
    except OSError:
        got = b""
    s.close()
    return code, got.decode("latin-1", "replace")


code, _ = ws(EVIL, KEY)
check("WebSocket from another origin refused", code == 403, code)
code, _ = ws(None, KEY)
check("WebSocket without an Origin refused", code == 403, code)
code, _ = ws("http://127.0.0.1:8750", KEY, host="evil.example:8750")
check("WebSocket with a foreign Host refused", code == 403, code)
code, got = ws("http://127.0.0.1:8750", "wrong-key-" + "x" * 33)
check("WebSocket with a wrong key gets 'key' and is closed", code == 101 and '"error": "key"' in got, (code, got[:80]))

# the session host: no secret, wrong secret, not JSON
def host_raw(line):
    s = socket.create_connection(("127.0.0.1", luke_term.HOST_PORT), timeout=6)
    s.sendall(line)
    try:
        got = s.recv(4096)
    except OSError:
        got = b"(timeout)"
    s.close()
    return got


check("host: no secret -> closed without a word", host_raw(b'{"op":"list"}\n') == b"")
check("host: wrong secret -> closed without a word", host_raw(b'{"op":"list","secret":"' + b"a" * 64 + b'"}\n') == b"")
check("host: garbage -> closed", host_raw(b"GET / HTTP/1.1\r\n\r\n") == b"")
check("host: start without secret -> closed", host_raw(json.dumps({"op": "start", "folder": "C:\\", "mode": "new"}).encode() + b"\n") == b"")
# with the secret: only claude, only checked arguments, only real folders
H = luke_term.host_req
r = H({"op": "start", "folder": r"D:\LUKE\eval\sessions_build\scratch\Kestrel Forge", "mode": "shell"})
check("host: unknown mode refused", r and not r["ok"], r)
r = H({"op": "start", "folder": r"D:\LUKE\eval\sessions_build\scratch\Kestrel Forge", "mode": "resume", "session": "--dangerously-skip-permissions"})
check("host: an argument in place of an id refused", r and not r["ok"], r)
r = H({"op": "start", "folder": r"D:\LUKE\eval\sessions_build\scratch\Kestrel Forge", "mode": "resume", "session": "11111111-1111-1111-1111-111111111111 --x"})
check("host: id with extra words refused", r and not r["ok"], r)
for f in ["C:\\", r"C:\Windows\System32", r"D:\no such folder here", "relative\\path", "", r"\\?\C:\Windows"]:
    r = H({"op": "start", "folder": f, "mode": "new"})
    check(f"host: folder {f!r} refused", r and not r["ok"], r)
r = H({"op": "start", "folder": r"D:\LUKE\eval\sessions_build\scratch\Kestrel Forge", "mode": "new", "argv": ["cmd.exe"], "exe": "cmd.exe", "args": ["/c", "calc"]})
started = r and r.get("ok")
check("host: extra argv/exe/args fields are ignored (it starts claude only)", started, r)
if started:
    import psutil
    p = psutil.Process(r["pid"])
    check("host: the started program is claude.exe with no arguments", p.name().lower() == "claude.exe" and p.cmdline()[1:] == [], (p.name(), p.cmdline()))
    time.sleep(2)
    H({"op": "stop", "id": r["id"]})
    time.sleep(1)
    H({"op": "forget", "id": r["id"]})
src = open(r"D:\LUKE\interface\luke_host.py", encoding="utf-8").read()
check("host source: PtyProcess.spawn is called once, with [exe] + args", src.count("PtyProcess.spawn(") == 1 and "PtyProcess.spawn([exe] + args" in src)
# the server's /term/open with a hostile folder
for f in ["C:\\", r"C:\Windows", "", "relative", r"D:\LUKE\eval\sessions_build\scratch\nope"]:
    s, d = req("POST", "/term/open", {"X-Luke-Key": KEY, "Content-Type": "application/json"}, {"folder": f})
    check(f"server /term/open {f!r} refused", s == 200 and not json.loads(d)["ok"], d[:120])
s, d = req("POST", "/term/answer", {"X-Luke-Key": KEY, "Content-Type": "application/json"}, {"id": "../../x", "sig": "x", "n": 1})
check("server /term/answer with a bad id refused", not json.loads(d)["ok"])
# secret file: only this user
import subprocess
out = subprocess.run(["icacls", str(luke_term.SECRET_FILE)], capture_output=True, text=True).stdout
lines = [l for l in out.splitlines() if ":(" in l]
check("secret file: one entry, this user, no inheritance", len(lines) == 1 and os.environ["USERNAME"].lower() in lines[0].lower() and "(I)" not in lines[0], out)
s = socket.socket()
try:
    s.settimeout(1)
    s.connect(("192.168.255.254", luke_term.HOST_PORT))
    external = True
except OSError:
    external = False
s.close()
import psutil
binds = [c.laddr.ip for c in psutil.net_connections("tcp") if c.laddr and c.laddr.port in (8750, luke_term.HOST_PORT) and c.status == "LISTEN"]
check("8750 and the host port listen on 127.0.0.1 only", binds and all(b == "127.0.0.1" for b in binds), binds)
print(f"\n{ok} passed, {fail} failed")
sys.exit(1 if fail else 0)
