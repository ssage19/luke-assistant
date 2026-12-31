"""The phone's routes for luke_phone.py: the /phone/... handler on its own listener (127.0.0.1:8755) and
the page's /phonelink/... routes on Luke's port.

Moved out of luke_phone.py on 2026-12-17 without change; luke_phone re-exports every name here and still starts the
listener (start()). Everything else it uses it reads through P (the luke_phone module, set by it when it imports this
one)."""
import json
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import luke_phone_web
import luke_webpush

P = None                                  # the luke_phone module (set by it when it imports this one)


# ------------------------------------------------------------------------------------------------ the listener
class Handler(BaseHTTPRequestHandler):
    server_version = "LUKE-phone/1"
    sys_version = ""
    protocol_version = "HTTP/1.1"
    timeout = 60

    def log_message(self, *a):
        pass

    def _out(self, code, obj=None, ctype="application/json; charset=utf-8", raw=None, extra=None):
        body = raw if raw is not None else (b"" if obj is None else json.dumps(obj, ensure_ascii=False).encode("utf-8"))
        extra = dict(extra or {})
        try:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", extra.pop("Cache-Control", "no-store"))
            self.send_header("X-Content-Type-Options", extra.pop("X-Content-Type-Options", "nosniff"))
            for k, v in extra.items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(body)))
            unread = self._unread()
            if code in (403, 413) or unread:
                self.send_header("Connection", "close")
                self.close_connection = True
            self.end_headers()
            self.wfile.write(body)
            if unread:
                self._discard()
        except OSError:
            pass
        dev = getattr(self, "_dev", None)
        P.log(f"{dev['device_id'] if dev else '-'} {self.command} {urlparse(self.path).path[:60]} {code} in={getattr(self, '_n', 0)} "
            f"out={len(body)} {round((time.time() - self._t0) * 1000)}ms")

    def _unread(self):
        """Was this request answered with its body still on the connection? Kept open, those bytes would be read as the
        start of the next request, which behind the proxy may be another phone's (2026-12-21): such an answer closes it."""
        sizes = {v.strip() for v in self.headers.get_all("Content-Length") or []}
        return bool(self.headers.get("Transfer-Encoding")) or len(sizes) > 1 or (not self._took and bool(sizes - {"0"}))

    def _discard(self):
        """Read and drop what is left of that body, at most 64 KB in at most a second: closing over unread bytes can reset
        the connection before the other side has read the answer. Never a whole body: it may come from anyone."""
        left, end = 65536, time.time() + 1.0
        if not self.headers.get("Transfer-Encoding"):
            try:
                left = min(left, max(0, int(self.headers.get("Content-Length") or 0)))
            except ValueError:
                pass
        while left > 0 and time.time() < end:
            self.connection.settimeout(0.3)
            got = self.rfile.read1(min(left, 8192))
            if not got:
                break
            left -= len(got)

    def _nobody(self, code):
        return self._out(code, raw=b"", ctype="text/plain")

    def _gate(self):
        self._t0, self._dev, self._n, self._took = time.time(), None, 0, False
        if self.client_address[0] not in ("127.0.0.1", "::1"):
            self._nobody(403)
            return False
        path = urlparse(self.path).path
        # Browsers only from Luke's own origin (the web app); the Android app sends neither header (luke_phone_web.py).
        if not luke_phone_web.browser_ok(self.headers, self.command, path == "/phone/app" or path.startswith(luke_phone_web.PREFIX)):
            self._out(403, {"error": "origin", "message": "Only Luke's own web app may call this from a browser."})
            return False
        if not path.startswith("/phone/") and path != "/phone/app":
            self._nobody(404)
            return False
        h = self.headers.get("Authorization") or ""
        self._dev = P._device_by_token(h[7:].strip()) if h.startswith("Bearer ") else None
        if self._dev:
            self._dev["last_seen"] = round(time.time())
            P._save_soon()
        return True

    def _body(self, limit):
        if self.headers.get("Transfer-Encoding"):          # chunked, or anything else that hides where the body ends
            return None
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return None
        self._n = n
        if n < 0 or n > limit:
            return None
        b = self.rfile.read(n) if n else b""
        self._took = True
        return b

    def _json_body(self):
        b = self._body(P.JSON_MAX)
        if b is None:
            return None
        try:
            v = json.loads(b.decode("utf-8") or "{}")
            return v if isinstance(v, dict) else {}
        except (ValueError, UnicodeDecodeError):
            return {}

    def _slow(self, retry=10):
        return self._out(429, {"error": "slow_down", "retry_s": retry, "message": "Too many requests. Wait a moment."})

    def do_GET(self):
        if not self._gate():
            return
        u = urlparse(self.path)
        q = parse_qs(u.query)
        path = u.path
        st = luke_phone_web.static(path)
        if st is not None:                                           # the web app's own files: no token needed
            peer = self.client_address[0] + "|" + (self.headers.get("X-Forwarded-For") or "")[:60]
            if not P.rate_ok(peer, "static", 600):
                return self._slow(5)
            code, body, ctype, hdr = st
            if code == 200 and hdr.get("ETag") and self.headers.get("If-None-Match") == hdr["ETag"]:
                return self._out(304, raw=b"", ctype=ctype, extra=hdr)
            return self._out(code, raw=body, ctype=ctype, extra=hdr)
        if path == "/phone/hello":
            key = self._dev["device_id"] if self._dev else "peer:" + self.client_address[0]
            if not P.rate_ok(key, "read", P.LIMITS["read"]):
                return self._slow(5)
            return self._out(200, {"name": "LUKE", "api": P.API, "paired": bool(self._dev)})
        if path not in ("/phone/board", "/phone/feed", "/phone/turn", "/phone/speak", "/phone/prefs", "/phone/sessions", "/phone/session",
                        "/phone/inbox", "/phone/changes", "/phone/diff", "/phone/digest", "/phone/projects", "/phone/status",
                        "/phone/webpush/key", "/phone/folders", "/phone/connections", "/phone/tasks",
                        "/phone/today", "/phone/ledger", "/phone/workbench", "/phone/schedule"):
            return self._nobody(404)
        if not self._dev:
            return self._out(401, {"error": "unpaired", "message": "This phone is not paired."})
        did = self._dev["device_id"]
        if path == "/phone/webpush/key":
            if not P.rate_ok(did, "small", 60):
                return self._slow()
            key = luke_webpush.public_key()
            return self._out(200, {"key": key, "subscribed": bool(self._dev.get("webpush"))}) if key else \
                self._out(503, {"error": "no_key", "message": "Luke has no push key."})
        if path == "/phone/speak":
            if not P.rate_ok(did, "speak", P.LIMITS["speak"]):
                return self._slow()
            try:
                wav = P.speak_wav(self._dev, (q.get("turn") or [""])[0][:40])
            except Exception as e:  # noqa: BLE001
                P.log(f"{did} speak failed: {type(e).__name__}")
                return self._out(500, {"error": "voice", "message": "His voice could not be made."})
            if wav is None:
                return self._out(404, {"error": "unknown_turn", "message": "That reply is not ready."})
            if not wav:
                return self._nobody(204)
            return self._out(200, raw=wav, ctype="audio/wav")
        if path == "/phone/prefs":
            if not P.rate_ok(did, "small", 60):
                return self._slow()
            return self._out(200, dict(P.PREFS_DEFAULT, **(self._dev.get("prefs") or {})))
        if not P.rate_ok(did, "read", P.LIMITS["read"]):
            return self._slow(5)
        if path == "/phone/board":
            rows = P.board_rows()
            P.note_shown(did, rows)                                  # an older app's reply names no question: this is the one it saw
            return self._out(200, {"updated": round(time.time(), 1), "projects": rows})
        if path == "/phone/sessions":
            return self._out(200, {"sessions": P.phone_sessions()})
        if path == "/phone/session":
            try:
                n = max(10, min(200, int((q.get("n") or ["40"])[0])))
            except ValueError:
                n = 40
            code, body = P.phone_session((q.get("id") or [""])[0][:80], n)
            return self._out(code, body)
        import luke_remote
        one = lambda k: (q.get(k) or [""])[0]
        if path == "/phone/inbox":
            items = luke_remote.inbox()
            P.note_told(did, items)
            return self._out(200, {"items": items, "away": luke_remote.away_state()})
        if path == "/phone/changes":
            code, body = luke_remote.changes(one("project_id")[:40])
            return self._out(code, body)
        if path == "/phone/diff":
            code, body = luke_remote.diff(one("project_id")[:40], one("path")[:400], one("commit")[:40])
            return self._out(code, body)
        if path == "/phone/digest":
            try:
                since = float(one("since") or 0)
            except ValueError:
                since = 0.0
            return self._out(200, luke_remote.digest(since))
        if path == "/phone/projects":
            return self._out(200, luke_remote.projects())
        if path == "/phone/folders":                             # 1.2.0: browse under "Where new projects go"
            import luke_newproj
            try:
                return self._out(200, luke_newproj.browse(one("root")[:40], one("path")[:200]))
            except luke_newproj.Refused as e:
                return self._out(404, {"error": "not_found", "message": str(e)})
        if path == "/phone/status":
            return self._out(200, luke_remote.status(did))
        if path == "/phone/tasks":                               # 1.3: the list and the last reminders
            import luke_tasks
            return self._out(200, luke_tasks.phone_get())
        if path == "/phone/ledger":                              # 1.3: the record, read only (no Undo from the phone)
            import luke_record
            return self._out(200, luke_record.view(q, phone=True))
        if path == "/phone/schedule":                            # 1.3 item 15: timed instructions and scheduled runs
            import luke_triggers
            return self._out(200, luke_triggers.phone_get())
        if path == "/phone/workbench":                           # 1.3: workbench jobs, names only (copy back is PC only)
            import luke_workbench
            return self._out(200, luke_workbench.phone_get())
        if path == "/phone/today":                               # 1.3: the Today document and the plain brief
            import luke_today
            return self._out(200, luke_today.phone_get(fresh=(q.get("fresh") or [""])[0] == "1"))
        if path == "/phone/connections":                         # 1.3: names and switches only, never settings
            return self._out(200, luke_remote.connections())
        if path == "/phone/feed":
            try:
                since = max(0, int((q.get("since") or ["0"])[0] or 0))
                wait = min(25, max(0, int((q.get("wait") or ["0"])[0] or 0)))
            except ValueError:
                return self._out(400, {"error": "bad_request", "message": "since and wait are numbers."})
            f = P.feed_since(since, wait)
            P.note_told(did, f["items"])
            return self._out(200, f)
        try:
            after = max(0, int((q.get("after") or ["0"])[0] or 0))
        except ValueError:
            after = 0
        part = P.turn_part(self._dev, (q.get("id") or [""])[0][:40], after)
        if part is None:
            return self._out(404, {"error": "unknown_turn", "message": "That reply is no longer here."})
        return self._out(200, part)

    def do_POST(self):
        try:                                       # the record (1.3): what a phone request does is the phone's doing
            import luke_timeline
            ctx = luke_timeline.acting("phone", "")
        except Exception:  # noqa: BLE001
            import contextlib
            ctx = contextlib.nullcontext()
        with ctx:
            return self._do_post()

    def _do_post(self):
        if not self._gate():
            return
        path = urlparse(self.path).path
        known = ("/phone/pair", "/phone/unpair", "/phone/chat", "/phone/voice", "/phone/send/prepare", "/phone/send",
                 "/phone/fcm_token", "/phone/prefs", "/phone/session/send", "/phone/session/answer", "/phone/reply",
                 "/phone/session/interrupt", "/phone/session/end", "/phone/access", "/phone/new", "/phone/away", "/phone/session/upload",
                 "/phone/memory/forget", "/phone/webpush/subscribe", "/phone/webpush/unsubscribe", "/phone/folder/new",
                 "/phone/connections/toggle", "/phone/task", "/phone/handoff", "/phone/schedule/drop")
        if path not in known:
            return self._nobody(404)
        if path == "/phone/pair":
            peer = self.client_address[0] + "|" + (self.headers.get("X-Forwarded-For") or "")[:60]
            if not P.rate_ok(peer, "pair", 10, 600):
                return self._out(429, {"error": "locked", "message": "Too many tries. Wait ten minutes."})
            d = self._json_body()
            if d is None:
                return self._out(413, {"error": "too_large"})
            code, body = P.pair(d)
            return self._out(code, body)
        if not self._dev:
            return self._out(401, {"error": "unpaired", "message": "This phone is not paired."})
        dev, did = self._dev, self._dev["device_id"]
        if path == "/phone/voice":
            if not P.rate_ok(did, "voice", P.LIMITS["voice"]):
                return self._slow()
            b = self._body(P.VOICE_MAX)
            if b is None:
                return self._out(413, {"error": "too_large", "message": "At most 30 seconds."})
            ok, why = P.wav_check(b)
            if not ok:
                return self._out(400 if "30" not in why else 413, {"error": "bad_audio", "message": why})
            try:
                res = P.SRV.transcribe(b)                    # in memory only; never written anywhere
            except Exception as e:  # noqa: BLE001
                P.log(f"{did} voice: recogniser failed ({type(e).__name__})")
                return self._out(503, {"error": "stt", "message": "Speech recognition is not available."})
            finally:
                b = None
            heard = P._clean((res or {}).get("text"), P.TEXT_MAX)
            if not heard:
                return self._out(200, {"heard": "", "turn": None})
            tid = P.start_turn(dev, heard, "voice", bool((res or {}).get("repaired") or (res or {}).get("fixed")))
            if not tid:
                return self._out(409, {"error": "busy", "message": "Luke is still answering."})
            return self._out(200, {"heard": heard, "turn": tid})
        if path == "/phone/session/upload":
            import luke_remote
            if not P.rate_ok(did, "send", P.LIMITS["send"]):
                return self._slow()
            b = self._body(luke_remote.UPLOAD_MAX)
            if b is None:
                return self._out(413, {"error": "too_large", "message": "At most 12 MB."})
            q = parse_qs(urlparse(self.path).query)
            code, body = luke_remote.upload(dev, (q.get("id") or [""])[0][:80], (q.get("name") or [""])[0][:120],
                                            (q.get("caption") or [""])[0][:1500], b)
            return self._out(code, body)
        d = self._json_body()
        if d is None:
            return self._out(413, {"error": "too_large", "message": "Too long."})
        if path in ("/phone/reply", "/phone/session/interrupt", "/phone/session/end", "/phone/access", "/phone/new", "/phone/away",
                    "/phone/connections/toggle"):
            import luke_remote
            if not P.rate_ok(did, "act", P.LIMITS["act"]):            # quick actions: their own allowance (2026-12-16)
                return self._slow()
            if path == "/phone/reply":
                code, body = luke_remote.reply(dev, d)
            elif path == "/phone/session/interrupt":
                code, body = luke_remote.interrupt(dev, d)
            elif path == "/phone/session/end":
                code, body = luke_remote.end(dev, d)
            elif path == "/phone/access":
                code, body = luke_remote.allow(dev, d)
            elif path == "/phone/new":
                code, body = luke_remote.new_task(dev, d)
            elif path == "/phone/connections/toggle":
                code, body = luke_remote.connection_toggle(dev, d)
            else:
                st = luke_remote.set_away(d.get("on") if isinstance(d.get("on"), bool) else None,
                                          d.get("stay_awake") if isinstance(d.get("stay_awake"), bool) else None)
                code, body = 200, dict(st, ok=True)
            return self._out(code, body)
        if path == "/phone/handoff":                            # 1.3: "Continue on the PC" {to:"pc", session_id?, project_id?, draft?}
            if not P.rate_ok(did, "act", P.LIMITS["act"]):
                return self._slow()
            code, body = P.handoff_from_phone(dev, d)
            return self._out(code, body)
        if path == "/phone/task":                               # 1.3: {op, id?, text?, when?, minutes?, seq?} (a tap is his own)
            import luke_tasks
            if not P.rate_ok(did, "act", P.LIMITS["act"]):
                return self._slow()
            if str(d.get("op") or "") not in ("add", "done", "snooze", "drop", "undo", "ack"):
                return self._out(400, {"error": "bad_request", "message": "Unknown op."})
            r = luke_tasks.page_post(d, "phone")
            P.log(f"{did} task {d.get('op')}: {'ok' if r.get('ok') else 'refused'}")
            return self._out(200 if r.get("ok") else 409, r)
        if path == "/phone/schedule/drop":                      # 1.3 item 15: {id}: one timed instruction taken out (his tap)
            import luke_triggers
            if not P.rate_ok(did, "act", P.LIMITS["act"]):
                return self._slow()
            wid = str(d.get("id") or "")[:12]
            ok, text = luke_triggers.act("unwhen", [wid], "phone") if re.fullmatch(r"[0-9a-f]{10}", wid) else (False, "")
            P.log(f"{did} schedule drop: {'ok' if ok else 'refused'}")
            return self._out(200 if ok else 404, {"ok": ok, "text": text or "There is no such instruction."})
        if path == "/phone/folder/new":                         # 1.2.0: a new project folder under a chosen place
            import luke_newproj
            if not P.rate_ok(did, "act", P.LIMITS["act"]) or not P.rate_ok(did, "mkdir", 10, 3600.0):
                return self._slow()
            try:
                r = luke_newproj.create(str(d.get("root") or "")[:40], str(d.get("path") or "")[:200],
                                        str(d.get("name") or "")[:80], d.get("git") is not False, d.get("github") is True)
            except luke_newproj.Refused as e:
                return self._out(409, {"error": "refused", "message": str(e)})
            P.log(f"{did} new folder: {r['name']}" + (" (git)" if r["git"] else "") + (" (GitHub)" if r["github_url"] else ""))
            P.add_feed({"kind": "event", "event": "folder", "name": r["name"],
                        "text": f"Made a new folder, {r['name']}, from your phone"
                                + (", with a private GitHub repo: " + r["github_url"] if r["github_url"]
                                   else " (a git repository)." if r["git"] else ".")})
            return self._out(200, r)
        if path == "/phone/memory/forget":                     # Undo on a "Noted: …" line: only a learned memory, by id
            import luke_learn
            if not P.rate_ok(did, "act", P.LIMITS["act"]):
                return self._slow()
            mid = str(d.get("id") or "")[:16]
            gone = luke_learn.forget(mid, learned_only=True)[0] if mid else None
            if gone:
                P.add_feed({"kind": "event", "event": "forgot", "memory_id": mid, "text": "Forgotten: " + gone.rstrip(".") + "."})
            return self._out(200 if gone else 404, {"ok": bool(gone)} if gone else {"error": "unknown", "message": "Nothing to undo."})
        if path == "/phone/chat":
            if not P.rate_ok(did, "chat", P.LIMITS["chat"]):
                return self._slow()
            text = P._clean(d.get("text"), P.TEXT_MAX)
            if not text:
                return self._out(400, {"error": "empty", "message": "There is nothing to say."})
            tid = P.start_turn(dev, text)
            if not tid:
                return self._out(409, {"error": "busy", "message": "Luke is still answering."})
            return self._out(202, {"turn": tid})
        if path == "/phone/send/prepare":
            if not P.rate_ok(did, "prepare", P.LIMITS["prepare"]):
                return self._slow()
            code, body = P.prepare(dev, d)
            return self._out(code, body)
        if path == "/phone/send":
            if not P.rate_ok(did, "send", P.LIMITS["send"]):
                return self._slow()
            code, body = P.send(dev, d)
            return self._out(code, body)
        if path == "/phone/session/send":
            if not P.rate_ok(did, "send", P.LIMITS["send"]):
                return self._slow()
            code, body = P.phone_session_send(dev, d)
            return self._out(code, body)
        if path == "/phone/session/answer":
            if not P.rate_ok(did, "act", P.LIMITS["act"]):
                return self._slow()
            code, body = P.phone_session_answer(dev, d)
            return self._out(code, body)
        if not P.rate_ok(did, "small", P.LIMITS["small"]):
            return self._slow()
        if path == "/phone/fcm_token":
            tok = str(d.get("token") or "").strip()
            if len(tok) > 4096 or not re.fullmatch(r"[A-Za-z0-9_:\-.]*", tok):
                return self._out(400, {"error": "bad_token", "message": "That is not a push token."})
            with P._LOCK:
                dev["fcm"] = tok
                P._save()
            P.log(f"{did} push token {'set …' + tok[-6:] if tok else 'cleared'}")
            return self._out(200, {"ok": True})
        if path == "/phone/webpush/subscribe":
            code, body = luke_webpush.subscribe(dev, d)
            return self._out(code, body)
        if path == "/phone/webpush/unsubscribe":
            code, body = luke_webpush.unsubscribe(dev)
            return self._out(code, body)
        if path == "/phone/prefs":
            with P._LOCK:
                pr = dict(P.PREFS_DEFAULT, **(dev.get("prefs") or {}))
                for k in P.PREFS_DEFAULT:
                    if isinstance(d.get(k), bool):
                        pr[k] = d[k]
                dev["prefs"] = pr
                P._save()
            return self._out(200, pr)
        if path == "/phone/unpair":
            P.remove_device(did, "unpaired from the phone")
            return self._out(200, {"ok": True})
        return self._nobody(404)


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            return
        P.log(f"listener error: {type(sys.exc_info()[1]).__name__}")


# ------------------------------------------------------------------------------------------------ the page's routes (/phonelink/ on 8750)
def page_get(h, path, q):
    import luke_term
    if not luke_term.check(h, path):
        return luke_term._deny(h)
    if path == "/phonelink/state":
        return luke_term._json(h, P.state())
    if path == "/phonelink/feed":
        try:
            since = int((q.get("since") or ["0"])[0] or 0)
        except ValueError:
            since = 0
        return luke_term._json(h, P.page_feed(since))
    if path == "/phonelink/inbox":
        import luke_remote
        return luke_term._json(h, {"items": luke_remote.inbox(), "away": luke_remote.away_state()})
    if path == "/phonelink/roots":                       # Settings > Phones > Where new projects go (1.2.0)
        import luke_newproj
        return luke_term._json(h, {"roots": luke_newproj.roots()})
    if path == "/phonelink/handoff":                     # 1.3: a hand-off from the phone waiting for this window
        return luke_term._json(h, {"handoff": P.handoff_pending()})
    if path == "/phonelink/gist":
        return luke_term._json(h, reply_gist((q.get("folder") or [""])[0][:600], (q.get("sid") or [""])[0][:40]))
    return luke_term._json(h, {"error": "not found"}, 404)


def reply_gist(folder, sid=""):
    """For the PC page: a session's latest answer, summed up as for the phone ("report back" instead of "X has
    answered.", 2026-12-16). {name, text} or {} when there is nothing to say."""
    row = P._row_for_folder(folder) if folder else None
    sid = re.sub(r"[^0-9a-fA-F-]", "", sid or str((row or {}).get("sid") or ""))[:36]
    if not sid:
        return {}
    try:
        d = P.SRV.session_detail(sid[:8])
    except Exception as e:  # noqa: BLE001
        P.log(f"gist: {type(e).__name__}")
        return {}
    if not d.get("reply"):
        return {}
    name = (row or {}).get("name") or Path(folder).name
    return {"name": name, "text": P._plain(P._phone_summary(name, d["reply"], "gist"))}


def page_post(h, path):
    import luke_term
    if not luke_term.check(h, path) or "application/json" not in (h.headers.get("Content-Type") or ""):
        return luke_term._deny(h)
    try:
        n = int(h.headers.get("Content-Length") or 0)
    except ValueError:
        n = -1
    if n < 0 or n > 64000:
        return luke_term._json(h, {"ok": False, "error": "too large"}, 413)
    try:
        d = json.loads(h.rfile.read(n) or b"{}") if n else {}
    except ValueError:
        d = {}
    d = d if isinstance(d, dict) else {}
    if path == "/phonelink/roots":
        import luke_newproj
        add, rem = str(d.get("add") or "")[:600].strip(), str(d.get("remove") or "")[:600].strip()
        ok, msg, roots = luke_newproj.set_roots(add or None, rem or None)
        return luke_term._json(h, {"ok": ok, "message": msg, "roots": roots})
    if path == "/phonelink/handoff/take":                # 1.3: the page has opened it (once)
        seq = d.get("seq")
        return luke_term._json(h, {"ok": type(seq) is int and P.handoff_take(seq)})
    if path == "/phonelink/handoff":                     # 1.3: "Take this with me" {to:"phone", session_id?, project_id?}
        code, body = P.handoff_to_phone(d)
        return luke_term._json(h, body, code)
    if path == "/phonelink/code":
        made = P.make_code()
        return luke_term._json(h, dict(made, ok=True, links=P.pair_links(made["code"], P.serve_address())))
    if path == "/phonelink/cancel":
        P.cancel_code()
        return luke_term._json(h, {"ok": True})
    if path == "/phonelink/remove":
        return luke_term._json(h, {"ok": P.remove_device(str(d.get("device_id") or "")[:40]), "devices": P.devices_public()})
    if path == "/phonelink/settings":
        if d.get("push_content") in ("full", "ping"):
            with P._LOCK:
                P._DB["settings"]["push_content"] = d["push_content"]
                P._save()
            P.log(f"settings: push content {d['push_content']}")
        return luke_term._json(h, {"ok": True, "push": P.state()["push"]})
    if path == "/phonelink/lines":
        return luke_term._json(h, {"ok": True, "took": P.page_lines(d.get("items"))})
    if path == "/phonelink/page":
        P.page_prefs(d)
        return luke_term._json(h, {"ok": True})
    if path in ("/phonelink/answer", "/phonelink/reply", "/phonelink/away", "/phonelink/interrupt"):
        import luke_remote
        pc = {"device_id": "pc"}
        if path == "/phonelink/answer":
            code, body = P.phone_session_answer(pc, d, watch=False)
        elif path == "/phonelink/reply":
            code, body = luke_remote.reply(pc, d)
        elif path == "/phonelink/away":
            code, body = 200, dict(luke_remote.set_away(d.get("on") if isinstance(d.get("on"), bool) else None,
                                                        d.get("stay_awake") if isinstance(d.get("stay_awake"), bool) else None,
                                                        who="PC"), ok=True)
        else:
            code, body = 200, {"ok": True, "text": luke_remote.interrupt_project(str(d.get("project") or "")[:120])}
        return luke_term._json(h, body, code)
    return luke_term._json(h, {"error": "not found"}, 404)
