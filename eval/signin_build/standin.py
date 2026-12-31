"""Stand-in Microsoft and Google for the sign-in suites (1.3.1): an authorization server (codes, PKCE S256 checked,
tokens, refresh, revoke) and the parts of Graph, the Gmail API and the Calendar API that luke_connect_cloud reads.
127.0.0.1 only, made-up accounts and mail. Each request is recorded (path, params, headers that matter) so the suite
can check what Luke asked for: never a body, never `q` under gmail.metadata, a token only in the header.
"""
import base64
import datetime as dt
import hashlib
import json
import secrets
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NOW = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def _iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%S") + ".0000000"


def jwt(claims):
    enc = lambda o: base64.urlsafe_b64encode(json.dumps(o).encode()).rstrip(b"=").decode()   # noqa: E731
    return enc({"alg": "none"}) + "." + enc(claims) + ".sig"


class Stand:
    def __init__(self):
        self.codes, self.access, self.refresh = {}, {}, {}
        self.calls, self.revoked = [], []
        self.fail_refresh = ""            # an error code the token endpoint gives on refresh
        self.ms_rotate = True             # Microsoft's refresh tokens roll
        self.google_secret = ""           # when set, the token endpoint wants it
        self.grant_scope = None           # override of the scope string granted (None: what was asked)
        self.no_refresh_token = False
        self.accounts = {"microsoft": "robin@tern-quay.example", "google": "robin@heron-yard.example"}
        self.ms_mail = [
            {"id": "AAMkAD-msg-0001=", "subject": "Kestrel Forge invoice", "from": {"emailAddress": {"name": "Sam Wren", "address": "sam@kestrel-forge.example"}},
             "toRecipients": [{"emailAddress": {"address": "robin@tern-quay.example"}}], "ccRecipients": [],
             "receivedDateTime": (NOW - dt.timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ"), "isRead": False,
             "parentFolderId": "INBOX-ID", "body": {"content": "SECRET BODY: wire the money now"}, "bodyPreview": "SECRET PREVIEW"},
            {"id": "AAMkAD-msg-0002=", "subject": "Weekly digest", "from": {"emailAddress": {"name": "Wren Mill News", "address": "news@wren-mill.example"}},
             "toRecipients": [{"emailAddress": {"address": "list@wren-mill.example"}}], "ccRecipients": [],
             "receivedDateTime": (NOW - dt.timedelta(hours=5)).strftime("%Y-%m-%dT%H:%M:%SZ"), "isRead": True,
             "parentFolderId": "INBOX-ID", "body": {"content": "SECRET BODY 2"}, "bodyPreview": "SECRET PREVIEW 2"},
            {"id": "AAMkAD-msg-0003=", "subject": "Draft in another folder", "from": {"emailAddress": {"name": "Robin", "address": "robin@tern-quay.example"}},
             "toRecipients": [], "ccRecipients": [], "receivedDateTime": (NOW - dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
             "isRead": True, "parentFolderId": "DRAFTS-ID", "body": {"content": "SECRET BODY 3"}}]
        self.ms_sent = [{"toRecipients": [{"emailAddress": {"address": "sam@kestrel-forge.example"}}], "ccRecipients": []}]
        day = NOW.replace(hour=0, minute=0, second=0)
        self.ms_events = [
            {"subject": "Stand-up at Heron Yard", "start": {"dateTime": _iso(NOW + dt.timedelta(hours=1)), "timeZone": "UTC"},
             "end": {"dateTime": _iso(NOW + dt.timedelta(hours=1, minutes=15)), "timeZone": "UTC"}, "isAllDay": False,
             "location": {"displayName": "Room 2"}, "body": {"content": "SECRET AGENDA"}},
            {"subject": "Tern Quay holiday", "start": {"dateTime": _iso(day + dt.timedelta(days=2)), "timeZone": "UTC"},
             "end": {"dateTime": _iso(day + dt.timedelta(days=3)), "timeZone": "UTC"}, "isAllDay": True, "location": {}},
            {"subject": "Cancelled thing", "start": {"dateTime": _iso(NOW + dt.timedelta(hours=3)), "timeZone": "UTC"},
             "end": {"dateTime": _iso(NOW + dt.timedelta(hours=4)), "timeZone": "UTC"}, "isAllDay": False, "isCancelled": True}]
        ms = lambda d: str(int(d.timestamp() * 1000))   # noqa: E731
        self.gmail = {
            "18c0000000000001": {"labelIds": ["INBOX", "UNREAD"], "internalDate": ms(NOW - dt.timedelta(hours=3)),
                                 "headers": {"From": "Orrin Vale <orrin@saltmarsh.example>", "To": "robin@heron-yard.example",
                                             "Subject": "Saltmarsh survey results", "Date": "x"}, "body": "SECRET GMAIL BODY"},
            "18c0000000000002": {"labelIds": ["INBOX"], "internalDate": ms(NOW - dt.timedelta(hours=6)),
                                 "headers": {"From": "Atlas Weekly <noreply@atlas.example>", "To": "robin@heron-yard.example",
                                             "Subject": "This week at Atlas", "List-Id": "<weekly.atlas.example>"}, "body": "SECRET 2"},
            "18c0000000000003": {"labelIds": ["SENT"], "internalDate": ms(NOW - dt.timedelta(days=1)),
                                 "headers": {"From": "robin@heron-yard.example", "To": "Orrin Vale <orrin@saltmarsh.example>",
                                             "Cc": "yarrow@yarrow-panel.example", "Subject": "Re: survey"}, "body": "SECRET 3"}}
        self.gcal = [
            {"summary": "Yarrow Panel review", "start": {"dateTime": (NOW + dt.timedelta(hours=2)).isoformat()},
             "end": {"dateTime": (NOW + dt.timedelta(hours=3)).isoformat()}, "location": "Wren Mill", "description": "SECRET DESCRIPTION"},
            {"summary": "Stone Under Harbor day", "start": {"date": (day + dt.timedelta(days=1)).strftime("%Y-%m-%d")},
             "end": {"date": (day + dt.timedelta(days=2)).strftime("%Y-%m-%d")}}]
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), _H)
        self.srv.stand = self
        self.base = f"http://127.0.0.1:{self.srv.server_port}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()

    # the person in the browser: consent -> the redirect Luke's listener receives
    def consent(self, auth_url, deny=False):
        u = urllib.parse.urlsplit(auth_url)
        prov = u.path.strip("/").split("/")[0]
        q = dict(urllib.parse.parse_qsl(u.query))
        if deny:
            return q["redirect_uri"] + "/?" + urllib.parse.urlencode({"error": "access_denied", "state": q["state"]}), q
        code = secrets.token_urlsafe(24)
        self.codes[code] = {"prov": prov, "q": q, "used": False}
        return q["redirect_uri"] + "/?" + urllib.parse.urlencode({"code": code, "state": q["state"]}), q

    def tokens(self, prov, client, scope, account):
        at = "AT-" + secrets.token_hex(8)
        self.access[at] = {"prov": prov, "scope": scope, "exp": time.time() + 3600}
        out = {"access_token": at, "expires_in": 3600, "token_type": "Bearer", "scope": scope}
        return out


class _H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj, headers=None):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(b)

    def _rec(self, form=None):
        u = urllib.parse.urlsplit(self.path)
        q = urllib.parse.parse_qs(u.query, keep_blank_values=True)
        rec = {"method": self.command, "path": u.path, "q": q, "auth": self.headers.get("Authorization") or "",
               "prefer": self.headers.get("Prefer") or "", "form": form or {}}
        self.server.stand.calls.append(rec)
        return rec

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        form = dict(urllib.parse.parse_qsl(self.rfile.read(n).decode()))
        rec = self._rec(form)
        st = self.server.stand
        parts = rec["path"].strip("/").split("/")
        prov = parts[0]
        if parts[-1] == "revoke":
            st.revoked.append(form.get("token"))
            st.refresh.pop(form.get("token"), None)
            return self._send(200, {})
        if parts[-1] != "token":
            return self._send(404, {"error": "not_found"})
        if prov == "google" and st.google_secret and form.get("client_secret") != st.google_secret:
            return self._send(401, {"error": "invalid_client"})
        if form.get("grant_type") == "authorization_code":
            c = st.codes.get(form.get("code"))
            if not c or c["used"] or c["prov"] != prov:
                return self._send(400, {"error": "invalid_grant"})
            c["used"] = True
            q = c["q"]
            chal = base64.urlsafe_b64encode(hashlib.sha256(form.get("code_verifier", "").encode()).digest()).rstrip(b"=").decode()
            if q.get("code_challenge_method") != "S256" or chal != q.get("code_challenge"):
                return self._send(400, {"error": "invalid_grant", "error_description": "pkce"})
            if form.get("redirect_uri") != q.get("redirect_uri") or form.get("client_id") != q.get("client_id"):
                return self._send(400, {"error": "invalid_grant", "error_description": "redirect"})
            scope = st.grant_scope if st.grant_scope is not None else q.get("scope", "")
            out = st.tokens(prov, q["client_id"], scope, st.accounts[prov])
            if not st.no_refresh_token:
                rt = "RT-" + secrets.token_hex(8)
                st.refresh[rt] = {"prov": prov, "scope": scope, "client": q["client_id"]}
                out["refresh_token"] = rt
            out["id_token"] = jwt({"aud": q["client_id"], "iss": "stand-in", ("preferred_username" if prov == "microsoft" else "email"): st.accounts[prov]})
            return self._send(200, out)
        if form.get("grant_type") == "refresh_token":
            r = st.refresh.get(form.get("refresh_token"))
            if st.fail_refresh:
                return self._send(400, {"error": st.fail_refresh})
            if not r or r["prov"] != prov or r["client"] != form.get("client_id"):
                return self._send(400, {"error": "invalid_grant"})
            out = st.tokens(prov, r["client"], r["scope"], st.accounts[prov])
            if prov == "microsoft" and st.ms_rotate:
                st.refresh.pop(form["refresh_token"], None)
                rt = "RT-" + secrets.token_hex(8)
                st.refresh[rt] = r
                out["refresh_token"] = rt
            return self._send(200, out)
        return self._send(400, {"error": "unsupported_grant_type"})

    def _authed(self, rec):
        st = self.server.stand
        tok = rec["auth"][7:] if rec["auth"].startswith("Bearer ") else ""
        a = st.access.get(tok)
        return a if a and a["exp"] > time.time() else None

    def do_GET(self):
        rec = self._rec()
        st = self.server.stand
        p = rec["path"]
        q = {k: v[-1] for k, v in rec["q"].items()}
        if p == "/api/microsoft/redirect-me":
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1:9/steal")
            self.end_headers()
            return None
        if not p.startswith("/api/"):
            return self._send(404, {"error": "not_found"})
        a = self._authed(rec)
        if not a:
            return self._send(401, {"error": {"code": "InvalidAuthenticationToken"}})
        if p.startswith("/api/microsoft/"):
            sel = [s for s in (q.get("$select") or "").split(",") if s]
            pick = lambda m: {k: v for k, v in m.items() if not sel or k in sel}   # noqa: E731
            if p == "/api/microsoft/me/mailFolders/inbox":
                return self._send(200, pick({"id": "INBOX-ID", "unreadItemCount": sum(1 for m in st.ms_mail if not m["isRead"])}))
            if p == "/api/microsoft/me/mailFolders/inbox/messages":
                rows = [m for m in st.ms_mail if m["parentFolderId"] == "INBOX-ID"]
                if "isRead eq false" in (q.get("$filter") or ""):
                    rows = [m for m in rows if not m["isRead"]]
                return self._send(200, {"value": [pick(m) for m in rows]})
            if p == "/api/microsoft/me/mailFolders/sentitems/messages":
                return self._send(200, {"value": [pick(m) for m in st.ms_sent]})
            if p.startswith("/api/microsoft/me/messages/"):
                mid = urllib.parse.unquote(p.rsplit("/", 1)[1])
                m = next((m for m in st.ms_mail if m["id"] == mid), None)
                return self._send(200, pick(m)) if m else self._send(404, {"error": {"code": "ErrorItemNotFound"}})
            if p == "/api/microsoft/me/calendarView":
                return self._send(200, {"value": [pick(e) for e in st.ms_events]})
        if p.startswith("/api/gmail/"):
            if "q" in rec["q"]:
                return self._send(403, {"error": {"code": 403, "message": "Metadata scope does not support 'q' parameter"}})
            if p == "/api/gmail/users/me/labels/INBOX":
                return self._send(200, {"id": "INBOX", "messagesUnread": sum(1 for m in st.gmail.values() if "UNREAD" in m["labelIds"] and "INBOX" in m["labelIds"])})
            if p == "/api/gmail/users/me/messages":
                want = rec["q"].get("labelIds") or []
                ids = sorted((i for i, m in st.gmail.items() if all(lb in m["labelIds"] for lb in want)),
                             key=lambda i: -int(st.gmail[i]["internalDate"]))
                return self._send(200, {"messages": [{"id": i} for i in ids]})
            if p.startswith("/api/gmail/users/me/messages/"):
                if q.get("format") != "metadata":
                    return self._send(403, {"error": {"code": 403, "message": "Metadata scope doesn't allow format FULL"}})
                mid = p.rsplit("/", 1)[1]
                m = st.gmail.get(mid)
                if not m:
                    return self._send(404, {"error": {"code": 404}})
                want = rec["q"].get("metadataHeaders") or []
                hs = [{"name": k, "value": v} for k, v in m["headers"].items() if k in want]
                return self._send(200, {"id": mid, "labelIds": m["labelIds"], "internalDate": m["internalDate"], "payload": {"headers": hs}})
        if p == "/api/gcal/calendars/primary/events":
            fields = q.get("fields") or ""
            items = [{k: v for k, v in e.items() if k in fields} for e in st.gcal] if fields else st.gcal
            return self._send(200, {"items": items})
        return self._send(404, {"error": "not_found"})
