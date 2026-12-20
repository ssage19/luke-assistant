"""Acceptance 1b: run the hook command exactly as it stands in the user's settings (program + argument list, no shell)
with sample JSON on stdin. Luke up; a port with nothing on it; a listener that records; a listener that never answers."""
import json, os, subprocess, time, statistics, socket, threading, sys

S = json.load(open(os.path.expanduser(r"~\.claude\settings.json"), encoding="utf-8-sig"))
H = S["hooks"]["PermissionRequest"][0]["hooks"][0]
ARGV = [H["command"]] + H["args"]
print("entry:", ARGV)

def argv_for(port):
    return [ARGV[0]] + [a.replace(":8750/", ":%d/" % port) for a in ARGV[1:]]

SECRET = "sk-SECRET-TOKEN-12345"
def sample(ev="PermissionRequest", cwd=r"D:\LUKE\interface\claude_work", big=0):
    d = {"session_id": "acc00000-0000-4000-8000-00000000a1a1",
         "transcript_path": r"C:\Users\someone\.claude\projects\X\acc00000-0000-4000-8000-00000000a1a1.jsonl",
         "cwd": cwd, "permission_mode": "default", "hook_event_name": ev,
         "prompt": "my private prompt " + SECRET, "last_assistant_message": "private reply " + SECRET,
         "tool_name": "Bash", "tool_input": {"command": "curl -H 'Authorization: Bearer %s' https://api.example.com/x" % SECRET,
                                             "description": "private " + SECRET}}
    if big:
        d["tool_name"] = "Write"
        d["tool_input"] = {"file_path": r"C:\Users\someone\secret folder\notes.txt", "content": (SECRET + " ") * (big // 22)}
    return json.dumps(d).encode()

def run(port, data, n):
    ts, codes, out, err = [], set(), 0, 0
    for _ in range(n):
        t0 = time.perf_counter()
        p = subprocess.run(argv_for(port), input=data, capture_output=True, creationflags=0x08000000)
        ts.append((time.perf_counter() - t0) * 1000)
        codes.add(p.returncode); out += len(p.stdout); err += len(p.stderr)
    return "runs %d  exit codes %s  stdout %d bytes  stderr %d bytes  median %.0f ms  fastest %.0f  slowest %.0f" % (
        n, sorted(codes), out, err, statistics.median(ts), min(ts), max(ts))

def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

import urllib.request
def stats():
    return json.load(urllib.request.urlopen("http://127.0.0.1:8750/session_events", timeout=5))["stats"]

b = stats()
print("1. Luke up (8750), event from Luke's own folder (ignored by design):", run(8750, sample(), 20))
a = stats()
print("   Luke's counters before", b, "after", a)

dead = free_port()
print("2. nothing listening (port %d):" % dead, run(dead, sample(), 10))

# a listener that records what arrives
got = []
def serve(sock, answer):
    while True:
        try:
            c, _ = sock.accept()
        except OSError:
            return
        c.settimeout(2)
        buf = b""
        try:
            while True:
                x = c.recv(65536)
                if not x: break
                buf += x
                if b"\r\n\r\n" in buf:
                    head, body = buf.split(b"\r\n\r\n", 1)
                    L = [l for l in head.split(b"\r\n") if l.lower().startswith(b"content-length")]
                    if L and len(body) >= int(L[0].split(b":")[1]): break
        except OSError:
            pass
        got.append(buf)
        if answer:
            try: c.sendall(b"HTTP/1.1 204 No Content\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            except OSError: pass
            c.close()
        else:
            time.sleep(3); c.close()

for label, answer, data in (("3. recording listener, Bash request with a key in the command line", True, sample()),
                            ("4. recording listener, 3 MB Write request", True, sample(big=3_000_000)),
                            ("5. recording listener, Stop with prompt and reply", True, sample("Stop")),
                            ("6. listener that never answers", False, sample())):
    sk = socket.socket(); sk.bind(("127.0.0.1", 0)); sk.listen(8); port = sk.getsockname()[1]
    got.clear()
    threading.Thread(target=serve, args=(sk, answer), daemon=True).start()
    r = run(port, data, 5 if answer else 4)
    time.sleep(0.3 if answer else 3.5)
    sk.close()
    print(label + ":", r)
    if got:
        w = got[0]
        body = w.split(b"\r\n\r\n", 1)[1] if b"\r\n\r\n" in w else b""
        print("   stdin %d bytes -> on the wire %d bytes (body %d). secret present: %s  'private' present: %s  folder 'secret folder' present: %s"
              % (len(data), len(w), len(body), SECRET.encode() in w, b"private" in w, b"secret folder" in w))
        if answer: print("   body:", body.decode("utf-8", "replace")[:600])
# bad input
for label, data in (("7. not JSON on stdin", b"this is not json"), ("8. empty stdin", b"")):
    print(label + ":", run(8750, data, 3))
