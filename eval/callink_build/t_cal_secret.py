"""A pasted calendar link is a secret (1.3.1), offline: kept in luke_secrets as conn_<id>, never in
luke_connections.json, never in public() / state(); the calendar still reads through it; an edit keeps or replaces it;
a link stored before 1.3.1 is moved at start (migrate_links) and keeps working before and after, with no copy left in
the store. A stand-in calendar on 127.0.0.1; secrets and prefs in memory; the store under scratch/.

    interface\\server-venv\\Scripts\\python.exe eval\\callink_build\\t_cal_secret.py
"""
import datetime as dt
import json
import os
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = next(p / "interface" for p in HERE.parents if (p / "interface" / "luke_connect.py").exists())
sys.path.insert(0, str(IFACE))
SCRATCH = HERE / "scratch" / f"run-{os.getpid()}"
SCRATCH.mkdir(parents=True, exist_ok=True)
STORE = SCRATCH / "connections.json"
os.environ["LUKE_CONNECT_STORE"] = str(STORE)
os.environ["LUKE_CONNECT_LOG"] = str(SCRATCH / "connect.log")

import luke_connect as C  # noqa: E402
import luke_prefs  # noqa: E402
import luke_secrets  # noqa: E402

ok, fails = 0, []


def check(cond, what):
    global ok
    if cond:
        ok += 1
        print("ok   " + what)
    else:
        fails.append(what)
        print("FAIL " + what)


SECRETS = {}
PUT_FAILS = {"on": False}


def _put(n, v):
    luke_secrets._check_name(n)
    if PUT_FAILS["on"]:
        raise OSError("no store")
    SECRETS[n] = v
    return "file"


luke_secrets.get = lambda n: (luke_secrets._check_name(n), SECRETS.get(n, ""))[-1]
luke_secrets.put = _put
luke_secrets.forget = lambda n: SECRETS.pop(n, None) is not None
PREFS = dict(luke_prefs.DEFAULTS)
luke_prefs.load = lambda: dict(PREFS)

TODAY = dt.datetime.now().astimezone().replace(hour=12, minute=0, second=0, microsecond=0)
ICS = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:a\r\nDTSTART:" + TODAY.astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
       + "\r\nDTEND:" + (TODAY + dt.timedelta(hours=1)).astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
       + "\r\nSUMMARY:Dentist\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")
HITS = []


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        HITS.append(self.path)
        if self.path.startswith("/private-"):
            b = ICS.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/calendar")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
        else:
            self.send_response(404)
            self.end_headers()

    def do_REPORT(self):                         # a CalDAV calendar-query, answered with the same event
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        b = ('<?xml version="1.0"?><D:multistatus xmlns:D="DAV:" xmlns:C="urn:ietf:params:xml:ns:caldav"><D:response>'
             '<D:propstat><D:prop><C:calendar-data>' + ICS + '</C:calendar-data></D:prop></D:propstat></D:response>'
             '</D:multistatus>').encode()
        self.send_response(207)
        self.send_header("Content-Type", "application/xml")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"
LINK1 = BASE + "/private-aaaa1111/basic.ics"
LINK2 = BASE + "/private-bbbb2222/basic.ics"


def raw():
    return STORE.read_text(encoding="utf-8") if STORE.exists() else ""


def events(cid=None):
    C._CAL_CACHE.clear()
    return [e["title"] for e in C.calendar_events(TODAY - dt.timedelta(hours=2), TODAY + dt.timedelta(hours=2), purpose="any")
            if cid is None or e["conn_id"] == cid]


try:
    # ------------------------------------------------------------ 1. a new calendar
    r = C.save_conn({"kind": "calendar", "name": "Family", "cfg": {"how": "ics", "url": LINK1}})
    check(r["ok"], f"a pasted link is tested and saved ({r.get('error')})")
    cid = r["conn"]["id"]
    check(LINK1 not in raw() and "private-aaaa" not in raw(), "the link is not in luke_connections.json")
    check(SECRETS.get("conn_" + cid) == LINK1, "it is in the credential store as conn_<id>")
    stored = json.loads(raw())["conns"][0]
    check(stored.get("link") is True and stored.get("secret") is False and "url" not in stored["cfg"], f"the store marks it ({stored})")
    check("url" not in r["conn"]["cfg"] and r["conn"]["link_set"] is True and r["conn"]["secret_set"] is False, f"public(): only that a link is kept ({r['conn']})")
    check("private-aaaa" not in json.dumps(C.state(), default=str), "state() never carries it")
    check(events() == ["Dentist"], "the calendar reads through the kept link")
    check(C.test(cid)["ok"], "Test reads it too")

    # ------------------------------------------------------------ 2. edits
    n0 = len(HITS)
    r = C.save_conn({"id": cid, "name": "Family calendar", "cfg": {"how": "ics", "url": ""}})
    check(r["ok"] and SECRETS.get("conn_" + cid) == LINK1 and len(HITS) > n0, f"an edit with the field left empty keeps the link, tested again ({r.get('error')})")
    r = C.save_conn({"id": cid, "cfg": {"how": "ics", "url": LINK2}, "secret": "typed-by-mistake"})
    check(r["ok"] and SECRETS.get("conn_" + cid) == LINK2 and "typed-by-mistake" not in SECRETS.values(), "a new link replaces it; a stray secret is ignored")
    check(LINK2 not in raw() and "private-bbbb" not in raw(), "still nothing in the file")
    r = C.save_conn({"id": cid, "cfg": {"how": "ics", "url": BASE + "/nothing.ics"}})
    check(not r["ok"] and SECRETS.get("conn_" + cid) == LINK2, "a new link that does not read is refused; the kept one stays")
    r = C.save_conn({"kind": "calendar", "name": "Empty", "cfg": {"how": "ics"}})
    check(not r["ok"] and "address" in r["error"], f"a new calendar needs a link ({r.get('error')})")

    # ------------------------------------------------------------ 3. iCal to CalDAV: the old link goes
    r = C.save_conn({"id": cid, "cfg": {"how": "caldav", "url": BASE + "/private-dav/", "user": ""}})
    stored = next(c for c in json.loads(raw())["conns"] if c["id"] == cid)
    check("conn_" + cid not in SECRETS and not stored.get("link"), f"changed to CalDAV: the old link is forgotten ({r.get('error')}, {stored})")
    check(stored["cfg"].get("url") == BASE + "/private-dav/" and r["conn"]["cfg"].get("url") == BASE + "/private-dav/",
          "a CalDAV server address is not a secret and stays in the form")
    C.remove(cid)

    # ------------------------------------------------------------ 4. a link stored before 1.3.1
    old_id = "0123456789ab"
    STORE.write_text(json.dumps({"conns": [
        {"id": old_id, "kind": "calendar", "name": "Work", "on": True, "secret": False, "cfg": {"how": "ics", "url": LINK1}},
        {"id": "ba9876543210", "kind": "calendar", "name": "Dav", "on": True, "secret": True, "cfg": {"how": "caldav", "url": BASE + "/private-x/", "user": "sam"}},
    ]}), encoding="utf-8")
    SECRETS["conn_ba9876543210"] = "dav-pass"
    pc = C.public(C.get(old_id))
    check("url" not in pc["cfg"] and pc["link_set"], "not moved yet: public() already leaves the link out")
    check(events(old_id) == ["Dentist"], "not moved yet: it still reads from the old place")
    PUT_FAILS["on"] = True
    check(C.migrate_links() == 0 and LINK1 in raw(), "a link that cannot be kept safely stays where it was")
    check(events(old_id) == ["Dentist"], "…and keeps working")
    PUT_FAILS["on"] = False
    check(C.migrate_links() == 1, "migrate_links moves it")
    check(LINK1 not in raw() and "private-aaaa" not in raw() and SECRETS.get("conn_" + old_id) == LINK1, "no copy is left in the store")
    check(SECRETS.get("conn_ba9876543210") == "dav-pass" and BASE + "/private-x/" in raw(), "a CalDAV connection is left alone")
    check(events(old_id) == ["Dentist"], "it still reads after the move")
    check(C.migrate_links() == 0, "running it again moves nothing")
    C.remove(old_id)
    check("conn_" + old_id not in SECRETS, "removing the calendar forgets its link")
    log = (SCRATCH / "connect.log").read_text(encoding="utf-8") if (SCRATCH / "connect.log").exists() else ""
    check("private-" not in log, "the log never holds a link")

    # ------------------------------------------------------------ 5. wired in
    src = (IFACE / "luke_server.py").read_text(encoding="utf-8")
    check("luke_connect.migrate_links()" in src.split("def main():", 1)[1], "the server moves old links at start")
    page = (IFACE / "ui" / "src" / "js" / "46-connections.js").read_text(encoding="utf-8")
    check("link_set" in page and "Leave this empty to keep it." in page, "the edit form keeps a saved link without showing it")
finally:
    srv.shutdown()
    shutil.rmtree(SCRATCH, ignore_errors=True)

print(f"\n{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
