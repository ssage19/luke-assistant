"""Easier setup (1.3.1, roadmap items 31, 32, 34 and the doctor's fixes from 33), offline: stand-in servers on
127.0.0.1 for Mozilla's ISPDB, a domain's own autoconfig and calendar links; a stand-in nslookup; stand-ins for the
ports, processes, GitHub CLI and Luke's /model. Nothing reaches the network, the real Luke, a real mail account or
the user's ~/.claude/settings.json (the hook installer runs against a scratch settings file).

    python t_easysetup.py
"""
import http.server
import json
import os
import shutil
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists()) / "interface"
SCRATCH = HERE / "scratch"
shutil.rmtree(SCRATCH, ignore_errors=True)
SCRATCH.mkdir(parents=True)
os.environ["LUKE_CONNECT_STORE"] = str(SCRATCH / "connections.json")
os.environ["LUKE_CONNECT_LOG"] = str(SCRATCH / "connect.log")
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
import luke_checklist  # noqa: E402
import luke_connect  # noqa: E402
import luke_connect_cal as CAL  # noqa: E402
import luke_connect_mail  # noqa: E402
import luke_fix as F  # noqa: E402
import luke_mail_discover as MD  # noqa: E402
import luke_newproj  # noqa: E402
import luke_setup  # noqa: E402

ok = bad = 0


def check(c, what, extra=""):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what + ("" if c else f"   [{extra}]"), flush=True)


# ---------------------------------------------------------------- stand-in web server
def cfg_xml(host, port=993, sock="SSL", auths=("password-cleartext",), user="%EMAILADDRESS%", typ="imap", extra=""):
    a = "".join(f"<authentication>{x}</authentication>" for x in auths)
    return (f'<?xml version="1.0"?><clientConfig version="1.1"><emailProvider id="x">{extra}'
            f'<incomingServer type="{typ}"><hostname>{host}</hostname><port>{port}</port><socketType>{sock}</socketType>'
            f'<username>{user}</username>{a}</incomingServer></emailProvider></clientConfig>').encode()


ICS = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:1\r\nDTSTART:{d}T090000Z\r\nDTEND:{d}T100000Z\r\n"
       "SUMMARY:{s}\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")
PAGES, HITS = {}, []


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        HITS.append(self.path)
        if self.path in PAGES:
            code, body, extra = PAGES[self.path]
            self.send_response(code)
            for k, v in extra.items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        HITS.append(("POST", self.path, self.rfile.read(n).decode()))
        body = b'{"mode":"local:x","status":"loading"}'
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"
MD.ISPDB = BASE + "/v1.1/"
MD.OWN_URLS = (BASE + "/own/{d}/config-v1.1.xml", BASE + "/wk/{d}/config-v1.1.xml")
DNS = {}
MD._nslookup = lambda kind, name: (MD.STATS["dns"].append((kind, name)), DNS.get((kind, name), ""))[1]


def put(path, body, code=200, extra=None):
    PAGES[path] = (code, body, extra or {})


def fresh():
    MD.forget_cache()
    MD.STATS["fetched"].clear()
    MD.STATS["dns"].clear()


try:
    # ================================================================ 31: email from just the address
    fresh()
    r = luke_connect_mail.discover("Robin <Robin@GMail.com>")
    check(r["ok"] and r["host"] == "imap.gmail.com" and r["port"] == 993 and r["tls"] == "ssl" and r["user"] == "Robin@gmail.com"
          and r["source"] == "known", "Gmail comes from the built-in table: server, port, security, the address as user", r)
    check(r["app_password_url"] == "https://myaccount.google.com/apppasswords" and len(r["help"]) == 2 and r["password_ok"],
          "Gmail: the app-password page and two lines of help", r)
    check(not MD.STATS["fetched"] and not MD.STATS["dns"], "a known provider asks nothing of the network", MD.STATS)
    r = MD.discover("robin@icloud.com")
    check(r["user"] == "robin" and "Specific" in r["help"][0] and r["app_password_url"].startswith("https://account.apple.com"),
          "iCloud: the user name is the part before the @, the Apple page and its help", r)
    r = MD.discover("robin@yahoo.com")
    check(r["host"] == "imap.mail.yahoo.com" and "login.yahoo.com" in r["app_password_url"], "Yahoo: its server and app-password page", r)
    r = MD.discover("robin@hotmail.com")
    check(r["ok"] and not r["password_ok"] and "sign-in" in r["help"][0] and r["host"] == "outlook.office365.com",
          "Outlook.com: found, but marked as taking no password (Microsoft sign-in only)", r)
    r = MD.discover("robin@proton.me")
    check(r["host"] == "127.0.0.1" and r["tls"] == "starttls" and "Bridge" in r["help"][0], "Proton: the bridge on this PC", r)
    check(luke_connect_mail.problem({"host": r["host"], "user": "robin@proton.me", "port": r["port"], "tls": r["tls"]}) == "",
          "what was found for Proton passes the mail form's own checks")

    # ISPDB
    fresh()
    put("/v1.1/heron-yard.example", cfg_xml("imap.heron-yard.example", user="%EMAILLOCALPART%"))
    put("/own/heron-yard.example/config-v1.1.xml", cfg_xml("imap.own.heron-yard.example"))
    r = MD.discover("robin@heron-yard.example")
    check(r["ok"] and r["host"] == "imap.heron-yard.example" and r["user"] == "robin" and r["source"] == "ispdb" and r["note"],
          "ISPDB answers first; %EMAILLOCALPART% filled in here", r)
    urls = MD.STATS["fetched"]
    check(urls and all("robin" not in u.lower() and "@" not in u for u in urls) and any(u.endswith("/v1.1/heron-yard.example") for u in urls),
          "only the domain is asked about: the address never leaves (no ?emailaddress=)", urls)
    n = len(HITS)
    MD.discover("someone.else@heron-yard.example")
    check(len(HITS) == n, "a second address at the same domain is answered from the cache", HITS[n:])
    r = MD.discover("someone.else@heron-yard.example")
    check(r["user"] == "someone.else", "the cache keeps the template, not the first address", r)

    # the domain's own autoconfig
    fresh()
    put("/own/kestrel-forge.example/config-v1.1.xml",
        cfg_xml("mail.kestrel-forge.example", 143, "STARTTLS", ("OAuth2", "password-cleartext")))
    r = MD.discover("robin@kestrel-forge.example")
    check(r["ok"] and r["host"] == "mail.kestrel-forge.example" and r["port"] == 143 and r["tls"] == "starttls"
          and r["source"] == "autoconfig" and r["password_ok"], "the domain's own autoconfig: STARTTLS, password allowed after OAuth2", r)
    fresh()
    put("/wk/wren-mill.example/config-v1.1.xml", cfg_xml("imap.wren-mill.example"))
    r = MD.discover("robin@wren-mill.example")
    check(r["ok"] and r["host"] == "imap.wren-mill.example", "the .well-known autoconfig is the second place asked", r)

    # untrusted configs
    for dom, body, why in (
            ("plain.example", cfg_xml("imap.plain.example", 143, "plain"), "a server with no encryption is never taken"),
            ("ipaddr.example", cfg_xml("10.0.0.5"), "an IP address is never taken as the server"),
            ("loop.example", cfg_xml("localhost"), "localhost from a fetched config is never taken"),
            ("pop.example", cfg_xml("pop.pop.example", 995, typ="pop3"), "a POP server is not an IMAP server"),
            ("dtd.example", b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]>' + cfg_xml("imap.dtd.example")[21:],
             "a config with a DOCTYPE or entities is not parsed"),
            ("big.example", cfg_xml("imap.big.example", extra="<!--" + "x" * 70000 + "-->"), "a config over 64 KB is not read")):
        fresh()
        put(f"/v1.1/{dom}", body)
        r = MD.discover(f"robin@{dom}")
        check(not r["ok"] and dom in r["error"], why, r)
    fresh()
    put("/v1.1/oauth.example", cfg_xml("imap.oauth.example", auths=("OAuth2",)))
    r = MD.discover("robin@oauth.example")
    check(r["ok"] and not r["password_ok"] and len(r["help"]) == 2, "a server that offers only OAuth2 is found but marked: no password", r)
    fresh()
    put("/v1.1/moved.example", b"", 302, {"Location": BASE + "/v1.1/heron-yard.example"})
    r = MD.discover("robin@moved.example")
    check(not r["ok"], "a redirect is never followed", r)

    # MX and SRV (stand-in nslookup, both Windows' and Linux's wording)
    fresh()
    DNS[("MX", "yarrow.example")] = ("yarrow.example\tMX preference = 20, mail exchanger = alt1.aspmx.l.google.com\n"
                                     "yarrow.example\tMX preference = 1, mail exchanger = aspmx.l.google.com\n")
    r = MD.discover("robin@yarrow.example")
    check(r["ok"] and r["provider"] == "google_workspace" and r["host"] == "imap.gmail.com" and r["source"] == "mx",
          "MX at Google: Google Workspace's server", r)
    fresh()
    DNS[("MX", "tern-quay.example")] = "tern-quay.example\tmail exchanger = 10 tern-quay-example.mail.protection.outlook.com.\n"
    r = MD.discover("robin@tern-quay.example")
    check(r["provider"] == "microsoft365" and not r["password_ok"], "MX at Microsoft 365: found, marked as no password (Linux wording)", r)
    fresh()
    DNS[("MX", "orrin.example")] = "orrin.example\tMX preference = 10, mail exchanger = mx1.hoster.example\n"
    put("/v1.1/hoster.example", cfg_xml("imap.hoster.example"))
    r = MD.discover("robin@orrin.example")
    check(r["ok"] and r["host"] == "imap.hoster.example" and r["source"] == "mx", "MX at a host whose base domain ISPDB knows", r)
    fresh()
    DNS[("SRV", "_imaps._tcp.saltmarsh.example")] = ("_imaps._tcp.saltmarsh.example\tSRV service location:\n\t  priority       = 0\n"
                                                     "\t  weight         = 1\n\t  port           = 993\n\t  svr hostname   = imap.saltmarsh.example\n")
    r = MD.discover("robin@saltmarsh.example")
    check(r["ok"] and r["host"] == "imap.saltmarsh.example" and r["port"] == 993 and r["source"] == "srv", "SRV inside the domain is taken", r)
    fresh()
    DNS[("SRV", "_imaps._tcp.atlas.example")] = "_imaps._tcp.atlas.example\tservice = 0 1 993 imap.elsewhere.example.\n"
    r = MD.discover("robin@atlas.example")
    check(not r["ok"], "SRV pointing outside the domain is not taken", r)
    fresh()
    n = len(MD.STATS["fetched"])
    r = MD.discover("robin@atlas.example")
    check(not r["ok"] and "Type it below" in r["error"], "nothing found: says to type the server", r)
    for a in ("robin", "robin@", "@heron-yard.example", "robin@heron yard.example", "a@b@c.example", "robin@localhost", "robin@10.0.0.1"):
        check(not MD.discover(a)["ok"], f"not an address: {a!r}")
    check(MD.base_domain("mx1.mail.hoster.co.uk") == "hoster.co.uk" and MD.base_domain("aspmx.l.google.com") == "google.com",
          "the base domain of a mail host")

    # the route, and its log line names neither address nor domain
    fresh()
    r = luke_connect.post("/connect/discover", {"address": "robin@heron-yard.example"})
    check(r["ok"] and r["host"] == "imap.heron-yard.example", "POST /connect/discover", r)
    log = (SCRATCH / "connect.log").read_text(encoding="utf-8")
    check("discover mail: ispdb" in log and "heron" not in log and "robin" not in log, "the log says where it was found, never the address", log)
    check(not luke_connect.post("/connect/discover", {"address": ["x"]})["ok"], "the route refuses what is not a string")

    # ================================================================ 32: a calendar from one pasted link
    g = CAL.recognise("https://calendar.google.com/calendar/ical/robin%40gmail.com/private-0123456789abcdef0123456789abcdef/basic.ics")
    check(g["ok"] and g["provider"] == "google" and g["secret"] and "Integrate calendar" in g["where"], "Google's secret address", g)
    g = CAL.recognise("https://calendar.google.com/calendar/ical/robin%40gmail.com/public/basic.ics")
    check(g["ok"] and not g["secret"] and "public" in g["note"], "Google's public address: works, with a note", g)
    g = CAL.recognise("https://calendar.google.com/calendar/u/0?cid=abc")
    check(not g["ok"] and "Secret address" in g["error"], "Google's page link: which link to copy instead", g)
    o = CAL.recognise("https://outlook.office365.com/owa/calendar/abc@heron-yard.example/def/calendar.html")
    check(not o["ok"] and o["provider"] == "outlook" and "ICS link" in o["error"], "Outlook's web-view link: copy the ICS link", o)
    o = CAL.recognise("https://outlook.live.com/owa/calendar/00000000-0000/abc/cid-1/calendar.ics")
    check(o["ok"] and o["name"] == "Outlook" and "all details" in o["note"], "Outlook's ICS link", o)
    i = CAL.recognise("webcal://p48-caldav.icloud.com/published/2/MTIzNDU2")
    check(i["ok"] and i["provider"] == "icloud" and i["url"].startswith("https://p48-caldav.icloud.com/"), "iCloud: webcal:// becomes https://", i)
    check(CAL.recognise("webcal://user.fm/calendar/v1-abc/Family.ics")["provider"] == "fastmail", "Fastmail's link")
    check(CAL.recognise("https://calendar.proton.me/api/calendar/v1/url/abc/calendar.ics?CacheKey=x")["provider"] == "proton", "Proton's link")
    x = CAL.recognise("https://heron-yard.example/team.ics")
    check(x["ok"] and x["provider"] == "ics" and x["name"] == "Calendar link", "anything else is a plain calendar link", x)
    x = CAL.recognise("http://heron-yard.example/team.ics")
    check(not x["ok"] and "https" in x["error"], "plain http to another machine is refused", x)

    import datetime as dt
    day = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)).strftime("%Y%m%d")
    put("/cal/full.ics", ICS.format(d=day, s="Kestrel Forge review").encode())
    put("/cal/busy.ics", ICS.format(d=day, s="Busy").encode())
    r = luke_connect.post("/connect/callink", {"url": BASE + "/cal/full.ics"})
    check(r["ok"] and "1 event in the next seven days" in r["test"] and not r["note"], "POST /connect/callink reads it once: one event", r)
    check(luke_connect.conns() == [], "checking a link saves nothing")
    r = luke_connect.post("/connect/callink", {"url": BASE + "/cal/busy.ics"})
    check(r["ok"] and "only when you're busy" in r["note"], "a link that shows only busy times says so", r)
    r = luke_connect.post("/connect/callink", {"url": BASE + "/cal/gone.ics"})
    check(not r["ok"] and "Nothing was found" in r["error"], "a dead link: what the server said", r)
    log = (SCRATCH / "connect.log").read_text(encoding="utf-8")
    check("/cal/" not in log and "check calendar link: ics" in log, "the log never holds the link", log)

    # ================================================================ 34: the Getting set up card's state
    luke_checklist._phone = lambda: (0, 0)
    s = luke_checklist.state()
    check([x["id"] for x in s["items"]] == ["phone", "calendar", "email", "push"] and s["done"] == 0 and not s["all_done"],
          "checklist: four items in order, none done", s)
    store = {"conns": [{"id": "c1", "kind": "calendar", "name": "Family", "cfg": {"how": "ics", "url": "https://x.example/a.ics"}},
                       {"id": "m1", "kind": "mail", "name": "Gmail", "cfg": {"host": "imap.gmail.com"}}]}
    Path(os.environ["LUKE_CONNECT_STORE"]).write_text(json.dumps(store), encoding="utf-8")
    luke_checklist._phone = lambda: (1, 0)
    s = luke_checklist.state()
    check(s["done"] == 3 and not s["all_done"] and [x["done"] for x in s["items"]] == [True, True, True, False],
          "checklist: phone, calendar and email done; notifications not yet", s)
    luke_checklist._phone = lambda: (1, 1)
    check(luke_checklist.state()["all_done"], "checklist: all done once a phone has notifications on")

    # ================================================================ 33: the doctor's fixes
    PROCS = {}                                    # pid -> (name, cmd, port)
    STOPPED, RAN, STARTED = [], [], []
    STATE = {"answers": False, "model_answers": True, "prefs": {"provider": "claude_code"}}
    F._listeners = lambda port: [p for p, v in PROCS.items() if v[2] == port]
    F._describe = lambda pid: PROCS[pid][:2]
    F._answers = lambda: STATE["answers"]
    F._model_answers = lambda: STATE["model_answers"]
    F._prefs = lambda: STATE["prefs"]

    def stop(port):
        gone = [p for p, v in PROCS.items() if v[2] == port and F._describe(p)]
        for p in gone:
            PROCS.pop(p)
        STOPPED.append(port)
        return len(gone)
    F._stop_port = stop
    settings = SCRATCH / "claude" / "settings.json"
    settings.parent.mkdir()
    settings.write_text(json.dumps({"theme": "dark", "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "npx mine"}]}]}}, indent=2), encoding="utf-8")
    F.SETTINGS, F.SETTINGS_OVERRIDDEN = settings, True
    luke_newproj._gh_exe = lambda: ""
    luke_newproj._run_gh = lambda args, cwd=None, timeout=60: (_ for _ in ()).throw(AssertionError("gh must not run"))

    ids = lambda o: sorted(x["id"] for x in o)  # noqa: E731
    found = F.find()
    # CHANGED ON PURPOSE (1.3.1): away mode's check is offered as well (its own cases: eval/fix131_build/t_away_guard.py)
    check(ids(found) == ["away_guard", "hooks"] and found[0]["action"] == "Install Them" and found[1]["action"] == "Install It",
          "nothing running, no hooks yet: only the two hooks are offered", found)

    PROCS[101] = ("python.exe", ["python.exe", str(IFACE / "luke_server.py")], 8750)
    check("stale_server" in ids(F.find()), "8750 held by a luke_server.py that doesn't answer: offered")
    check("stale_server" not in ids(F.find(in_server=True)), "never offered to the page (Luke answers it)")
    STATE["answers"] = True
    check("stale_server" not in ids(F.find()), "not offered when Luke answers")
    STATE["answers"] = False
    PROCS[101] = ("python.exe", ["python.exe", "other_tool.py"], 8750)
    check("stale_server" not in ids(F.find()), "another Python program on 8750 is never offered (only luke_server.py)")
    PROCS[101] = ("python.exe", ["python.exe", str(IFACE / "luke_server.py")], 8750)
    r = F.apply("stale_server")
    check(r["ok"] and STOPPED == [8750] and 101 not in PROCS, "Stop It stops port 8750 only (by port)", (r, STOPPED))
    r = F.apply("stale_server")
    check(r["ok"] and "nothing to do" in r["text"] and STOPPED == [8750], "pressed again: looks first, nothing done", r)

    PROCS[202] = ("llama-server.exe", ["llama-server.exe", "--port", "8080"], 8080)
    STATE["model_answers"] = False
    check("stale_model" in ids(F.find()), "a llama-server on 8080 that doesn't answer: offered")
    STATE["model_answers"], STATE["answers"] = True, True
    check("stale_model" in ids(F.find()), "a model left loaded while another provider answers: offered")
    STATE["prefs"] = {"provider": "local", "local_model": "fast"}
    check("stale_model" not in ids(F.find()), "the model Luke uses is never offered")
    STATE["prefs"] = {"provider": "claude_code"}
    PROCS[203] = ("someapp.exe", [], 8080)
    r = F.apply("stale_model")
    check(r["ok"] and STOPPED[-1] == 8080, "Stop It on the model port", r)
    PROCS.clear()

    # hooks: the real installer against the scratch settings
    before = settings.read_text(encoding="utf-8")
    import luke_platform
    if not luke_platform.base_python() and not luke_platform.venv_python().is_file():       # no server-venv here (CI, a release checkout)
        with_venv = F._run
        F._run = lambda argv, timeout=60: with_venv([*argv, "--python", sys.executable], timeout)
    r = F.apply("hooks")
    after = settings.read_text(encoding="utf-8")
    check(r["ok"] and "LUKE-session-events" in after and '"npx mine"' in after and '"theme": "dark"' in after,
          "Install Them runs the installer: Luke's entries added, the user's own kept", r)
    check(any(p.name.startswith("settings.json.luke-backup") for p in settings.parent.iterdir()), "the installer backed the file up first")
    check("hooks" not in ids(F.find()), "afterwards the hooks are fine")
    settings.write_text(after.replace("luke_hook.py", "luke_hook_moved.py"), encoding="utf-8")
    f = [x for x in F.find() if x["id"] == "hooks"]
    check(f and f[0]["action"] == "Reinstall Them" and "gone" in f[0]["detail"], "a hook that runs a file that is gone: Reinstall Them", f)
    settings.write_text("{ not json", encoding="utf-8")
    check("hooks" not in ids(F.find()), "unreadable settings are never touched (the doctor reports them)")
    settings.write_text(before, encoding="utf-8")
    real_run = F._run
    F._run = lambda argv, timeout=60: (RAN.append(argv), (1, "refused: could not parse"))[1]
    r = F.apply("hooks")
    check(not r["ok"] and "could not parse" in r["text"] and RAN and "--settings-path" in RAN[0], "an installer refusal is passed on", r)
    F._run = real_run
    F.apply("hooks")

    # GitHub: only says how
    luke_newproj._gh_exe = lambda: "gh"
    luke_newproj._run_gh = lambda args, cwd=None, timeout=60: (1, "github.com\n  X Failed to log in to github.com account robin (keyring)\n  - The token in keyring is invalid.")
    f = [x for x in F.find() if x["id"] == "github"]
    check(f and "expired" in f[0]["what"] and not f[0]["action"] and "gh auth login" in f[0]["how"], "expired GitHub sign-in: says how, no button", f)
    r = F.apply("github")
    check(not r["ok"] and "gh auth login" in r["text"], "nothing is run for GitHub", r)
    luke_newproj._run_gh = lambda args, cwd=None, timeout=60: (1, "You are not logged into any GitHub hosts.")
    f = [x for x in F.find() if x["id"] == "github"]
    check(f and "isn't signed in" in f[0]["what"], "never signed in: said plainly", f)
    luke_newproj._run_gh = lambda args, cwd=None, timeout=60: (0, "github.com\n  ✓ Logged in to github.com account robin (keyring)")
    check("github" not in ids(F.find()), "signed in: nothing offered")

    # the model on this PC
    STATE["prefs"], STATE["answers"] = {"provider": "local", "local_model": "fast"}, True
    f = [x for x in F.find() if x["id"] == "model"]
    check(f and f[0]["action"] == "Start It", "a local model chosen, Luke up, no model server: Start It", f)
    STATE["prefs"] = {"provider": "claude_code"}
    check("model" not in ids(F.find()), "never offered with another provider (no local model unasked)")
    STATE["prefs"] = {"provider": "local", "local_model": "fast"}
    r = F.apply("model", in_server=True, start_model=lambda mode: STARTED.append(mode))
    check(r["ok"] and STARTED == ["local:fast"], "in Luke: the server's own switch is asked to load the chosen model", (r, STARTED))
    F.PORT = srv.server_address[1]
    r = F.apply("model")
    post = [h for h in HITS if isinstance(h, tuple)]
    check(r["ok"] and post and post[-1][1] == "/model" and json.loads(post[-1][2]) == {"mode": "local:fast"},
          "from the command line: POST /model to Luke with the chosen model", (r, post))
    F.PORT = 8750

    # the page's routes, through luke_setup (the server's own switch_model, not the real one)
    class SrvStub:
        _MODEL = {"status": "asleep"}
        def is_local_mode(self, m): return m.startswith("local:")  # noqa: E301,E704
        def local_mode(self): return "local:fast"  # noqa: E301,E704
        def switch_model(self, m): STARTED.append("srv:" + m)  # noqa: E301,E704
    r = F.page_fix({"id": "model"}, SrvStub())
    import time
    time.sleep(0.3)
    check(r["ok"] and STARTED[-1] == "srv:local:fast", "POST /setup/fix {model}: switch_model in a thread", (r, STARTED))
    real_srv = luke_setup.SRV
    luke_setup.SRV = SrvStub()
    r = luke_setup.post("/setup/fix", {"id": "nonsense"})
    luke_setup.SRV = real_srv
    check(r["ok"] and "nothing to do" in r["text"], "an id that isn't offered does nothing", r)
    check(F.page_fixes()["ok"] and isinstance(F.page_fixes()["fixes"], list), "GET /setup/fixes lists the offers")

    # doctor.py --fix: a yes per fix, a no leaves it, no terminal skips
    STATE["prefs"], STATE["answers"] = {"provider": "claude_code"}, False
    PROCS[101] = ("python.exe", ["python.exe", str(IFACE / "luke_server.py")], 8750)
    STOPPED.clear()
    said = []
    F.cli(ask=lambda q: "n", say=said.append)
    check(101 in PROCS and not STOPPED and any("left as it is" in s for s in said), "doctor --fix: no means nothing is done", said)
    said.clear()
    F.cli(ask=lambda q: "y", say=said.append)
    check(101 not in PROCS and STOPPED == [8750] and any("Stopped" in s for s in said), "doctor --fix: y stops it", said)
    PROCS[101] = ("python.exe", ["python.exe", str(IFACE / "luke_server.py")], 8750)
    said.clear()

    def eof(q):
        raise EOFError
    F.cli(ask=eof, say=said.append)
    check(101 in PROCS and any("needs a yes typed in a terminal" in s for s in said), "doctor --fix with no terminal changes nothing", said)
    import subprocess
    h = subprocess.run([sys.executable, str(IFACE / "doctor.py"), "--help"], capture_output=True, text=True)
    check("--fix" in h.stdout, "doctor.py has --fix")
finally:
    srv.shutdown()
    shutil.rmtree(SCRATCH, ignore_errors=True)

print(f"\n{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
