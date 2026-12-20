"""A stand-in for Luke on a spare port (default 8799): writes every body POSTed to /session_event to a file, one JSON
line each with the time it arrived, and answers 204 with nothing. Used to see exactly what Claude Code sends.

    python capture_server.py <out.jsonl> [port] [seconds to run] [url to pass each event on to]
"""
import json
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

out = sys.argv[1]
port = int(sys.argv[2]) if len(sys.argv) > 2 else 8799
life = float(sys.argv[3]) if len(sys.argv) > 3 else 600
forward = sys.argv[4] if len(sys.argv) > 4 else ""      # also hand each event on to the real Luke
lock = threading.Lock()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n)
        try:
            body = json.loads(raw.decode("utf-8", "replace"))
        except ValueError:
            body = {"_raw": raw[:2000].decode("utf-8", "replace")}
        with lock, open(out, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"t": round(time.time(), 3), "ua": self.headers.get("User-Agent"), "len": n, "body": body}) + "\n")
        if forward:
            try:
                req = urllib.request.Request(forward, data=raw, headers={"Content-Type": "application/json", "User-Agent": "LUKE-session-events/1"})
                urllib.request.urlopen(req, timeout=1).read()
            except Exception:  # noqa: BLE001
                pass
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()


srv = ThreadingHTTPServer(("127.0.0.1", port), H)
threading.Timer(life, srv.shutdown).start()
srv.serve_forever()
