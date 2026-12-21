"""Connection scope (1.3), offline: what a connection may read (mail folders, blocked senders, an age limit; notes
"only these" / "never these" patterns), the switches (set_flags), Test read (preview = exactly what fetch hands the
model, even for a connection that is off, never recorded as sent) and the phone's /phone/connections routes through
the real phone listener (webapp_build/standin.py, a port of its own). Mail is a stand-in IMAP object with two folders;
nothing reaches the network, the running Luke or the user's mail.

    interface\\server-venv\\Scripts\\python.exe eval\\connect_build\\t_connect_scope.py
"""
import datetime as dt
import email.utils
import http.client
import json
import os
import shutil
import sys
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
IFACE = ROOT / "interface"
SCRATCH = HERE / "scratch" / f"scope-{os.getpid()}"
SCRATCH.mkdir(parents=True, exist_ok=True)
os.environ["LUKE_CONNECT_STORE"] = str(SCRATCH / "connections.json")
os.environ["LUKE_CONNECT_LOG"] = str(SCRATCH / "connect.log")       # never the real logs folder (2026-12-21)
sys.path.insert(0, str(ROOT / "eval" / "webapp_build"))
import standin  # noqa: E402

PORT = 18761
P = standin.start(PORT)                                  # puts interface/ on sys.path too

import luke_connect as C  # noqa: E402
import luke_connect_mail as MAIL  # noqa: E402
import luke_connect_notes as NOTES  # noqa: E402
import luke_prefs  # noqa: E402
import luke_secrets  # noqa: E402

ok, fails = 0, []


def check(cond, what):
    global ok
    if cond:
        ok += 1
    else:
        fails.append(what)
        print("FAIL:", what)


SECRETS = {}
luke_secrets.get = lambda n: SECRETS.get(n, "")
luke_secrets.put = lambda n, v: (SECRETS.__setitem__(n, v), "file")[-1]
luke_secrets.forget = lambda n: SECRETS.pop(n, None) is not None
PREFS = dict(luke_prefs.DEFAULTS, provider="claude_code")
luke_prefs.load = lambda: dict(PREFS)
luke_prefs.set = lambda k, v: (PREFS.__setitem__(k, v), (True, ""))[-1]
EGRESS = []
eg = types.ModuleType("luke_egress")
eg.record = lambda *a, **k: EGRESS.append((a, k))
eg.allowed = lambda *a, **k: EGRESS.append(("allowed", a)) or True
sys.modules["luke_egress"] = eg

# ---------------------------------------------------------------- 1. cleaning the settings
cc = C._clean_cfg("mail", {"host": "imap.example.com", "folder": "Archive"})
check(cc["folders"] == ["Archive"] and "folder" not in cc, f"a legacy folder string is read as [folder] ({cc})")
check(C._clean_cfg("mail", {})["folders"] == ["INBOX"], "no folders: INBOX")
cc = C._clean_cfg("mail", {"folders": [" INBOX ", "INBOX", "Work\x07", "", 5] + [f"F{i}" for i in range(20)], "folder": "Ignored"})
check(cc["folders"][:2] == ["INBOX", "Work"] and len(cc["folders"]) == 8, f"folders: stripped, deduped, control characters out, at most 8 ({cc['folders']})")
cc = C._clean_cfg("mail", {"block": ["a@b.c"] * 3 + [f"x{i}@y.z" for i in range(80)] + ["q" * 500]})
check(len(cc["block"]) == 50 and cc["block"][0] == "a@b.c" and all(len(x) <= 120 for x in cc["block"]), "block: at most 50, each at most 120")
for v, want in ((30, 30), ("45", 45), (0, 0), (-3, 0), (99999, 3650), ("ten", 0), (2.5, 0), (True, 0), (None, 0)):
    check(C._clean_cfg("mail", {"max_age_days": v})["max_age_days"] == want, f"max_age_days {v!r} -> {want}")
check(C._clean_cfg("mail", {"sent": " Sent Items\n"})["sent"] == "Sent Items" and C._clean_cfg("mail", {"sent": 4})["sent"] == "",
      "sent: a string, trimmed; anything else empty")
cc = C._clean_cfg("notes", {"path": "D:/n", "include": ["Journal\\**", "*.md"], "exclude": "Private/**", "other": "x"})
check(cc == {"path": "D:/n", "include": ["Journal/**", "*.md"], "exclude": ["Private/**"]}, f"notes: globs with / separators, unknown keys out ({cc})")
check(len(C._clean_cfg("notes", {"include": [f"g{i}" for i in range(90)]})["include"]) == 40, "include: at most 40")
check(C._clean_list("x", 5, 10) == ["x"] and C._clean_list(None, 5, 10) == [] and C._clean_list(["abcdefghijk"], 5, 4) == ["abcd"], "_clean_list")
check(MAIL.problem({"host": "h", "user": "u", "folders": ["x" * 101]}) and MAIL.problem({"host": "h", "user": "u", "sent": "a\nb"})
      and not MAIL.problem({"host": "h", "user": "u", "folders": ["INBOX", "Archive"]}), "mail problem(): long or multi-line folder names refused")
check(MAIL.folders({"folder": "Old"}) == ["Old"] and MAIL.folders({}) == ["INBOX"], "mail reads a stored cfg from before 1.3 without rewriting it")

# ---------------------------------------------------------------- 2. blocked senders
B = MAIL.blocked
check(B("Dan Reyes <dan@example.com>", ["dan@example.com"]) and B("Dan <DAN@Example.com>", ["dan@EXAMPLE.com"]), "a full address, any case")
check(not B("Dan <dan@example.com>", ["an@example.com"]), "an address only when equal")
check(B("x@example.com", ["@example.com"]) and B("x@mail.example.com", ["@example.com"]) and not B("x@notexample.com", ["@example.com"]),
      "@domain: the domain and its subdomains, not a look-alike")
check(B("Weekly Newsletter <a@b.example>", ["newsletter"]) and B("noreply@shop.example", ["shop"]) and B("Robin <r@x.example>", ["ROBIN"]),
      "a word in the name or the address, any case")
check(not B("Weekly Newsletter <a@b.example>", ["news"]) and not B("anyone@x.example", []), "a word only as a whole word; no list blocks nothing")

# ---------------------------------------------------------------- 3. two folders (a stand-in IMAP object)
NOW = time.time()


def msg(sender, subject, days, body="Hello."):
    d = email.utils.format_datetime(dt.datetime.fromtimestamp(NOW - days * 86400, dt.timezone.utc))
    return f"From: {sender}\r\nTo: me@example.com\r\nSubject: {subject}\r\nDate: {d}\r\nContent-Type: text/plain\r\n\r\n{body}\r\n".encode()


BOXES = {"INBOX": {1: (msg("Dan Reyes <dan@example.com>", "KiCad review", 3), True),
                   2: (msg("Weekly Newsletter <newsletter@news.example>", "This week", 1), False),
                   3: (msg("Robin <robin@example.com>", "Old thing", 200), True)},
         "Archive": {7: (msg("Robin <robin@example.com>", "Heron Yard quote", 2), False),
                     8: (msg("Sam <sam@spam.example>", "Win now", 0.5), False)},
         "Sent": {}}
LOG = []


class FakeImap:
    def __init__(self):
        self.cur = None

    def select(self, name, readonly=False):
        n = name.strip('"')
        LOG.append(("select", n, readonly))
        if n in BOXES:
            self.cur = n
            return "OK", [b"1"]
        return "NO", [b"no such mailbox"]

    def uid(self, cmd, *a):
        if cmd == "SEARCH":
            crit = [x for x in a if x is not None]
            LOG.append(("search", self.cur, crit))
            uids = [u for u, (_, seen) in sorted(BOXES[self.cur].items()) if not ("UNSEEN" in crit and seen)]
            return "OK", [" ".join(map(str, uids)).encode()]
        if cmd == "FETCH":
            u = int(a[0])
            if u not in BOXES[self.cur]:
                return "OK", [None]
            raw, seen = BOXES[self.cur][u]
            LOG.append(("fetch", self.cur, u, a[1]))
            return "OK", [(b"1 (UID %d FLAGS (%s) BODY[]<0> {%d}" % (u, b"\\Seen" if seen else b"", len(raw)), raw)]
        raise AssertionError(cmd)

    def logout(self):
        pass


LOGINS = []


def fake_login(cfg, secret):
    LOGINS.append(secret)
    if secret != "app-pass":
        raise MAIL.imaplib.IMAP4.error("[AUTHENTICATIONFAILED] Invalid credentials")
    return FakeImap()


MAIL._login = fake_login
MC = {"host": "imap.example.com", "port": "993", "user": "me@example.com", "tls": "ssl", "folders": ["INBOX", "Archive"]}
ids = [i["id"] for i in MAIL.search(MC, "app-pass", since_days=365, limit=10)]
check(ids == ["1.8", "0.2", "1.7", "0.1", "0.3"], f"two folders merged newest first, ids '<folder>.<uid>' ({ids})")
check(all(x[2] is True for x in LOG if x[0] == "select"), "every folder opened read-only")
check(all("BODY.PEEK" in x[3] for x in LOG if x[0] == "fetch"), "fetched with BODY.PEEK")
SC = dict(MC, block=["@spam.example", "newsletter"], max_age_days=30)
LOG.clear()
ids = [i["id"] for i in MAIL.search(SC, "app-pass", since_days=90, limit=10)]
check(ids == ["1.7", "0.1"], f"blocked senders and mail older than 30 days left out ({ids})")
want = (dt.date.today() - dt.timedelta(days=30)).strftime("%d-%b-%Y")
sinces = [x[2][x[2].index("SINCE") + 1] for x in LOG if x[0] == "search"]
check(sinces == [want, want], f"since_days capped at max_age_days ({sinces}, want {want})")
LOG.clear()
MAIL.search(SC, "app-pass", since_days=0)
check(all("SINCE" in x[2] for x in LOG if x[0] == "search"), "no since_days with an age limit: the limit applies")
LOG.clear()
MAIL.search(dict(MC, max_age_days=30), "app-pass", since_days=7)
check([x[2][1] for x in LOG if x[0] == "search"][0] == (dt.date.today() - dt.timedelta(days=7)).strftime("%d-%b-%Y"), "a shorter since_days stays")
check([i["id"] for i in MAIL.search(SC, "app-pass", since_days=90, limit=1)] == ["1.7"], "limit across folders")
check([i["id"] for i in MAIL.search(dict(MC, folders=["Nope", "Archive"]), "app-pass")] == ["1.8", "1.7"], "a missing folder among others is skipped")
try:
    MAIL.search(dict(MC, folders=["Nope"]), "app-pass")
    check(False, "only missing folders: an error")
except MAIL.imaplib.IMAP4.error:
    check(True, "only missing folders: an error")
check(MAIL.read(SC, "app-pass", "1.7")["subject"] == "Heron Yard quote" and MAIL.read(SC, "app-pass", "1.7")["id"] == "1.7", "read '1.7' from Archive")
check(MAIL.read(SC, "app-pass", "1")["subject"] == "KiCad review" and MAIL.read(SC, "app-pass", "1")["id"] == "0.1", "a bare uid is folder 0")
for bad, why in (("1.8", "blocked sender"), ("0.2", "blocked word"), ("0.3", "older than the limit")):
    try:
        MAIL.read(SC, "app-pass", bad)
        check(False, f"read refuses {bad} ({why})")
    except ValueError as e:
        check("outside what you allowed" in str(e), f"read refuses {bad} ({why})")
for bad in ("2.1", "x", "1 OR ALL", "0.1.2", "-1", ""):
    try:
        MAIL.read(SC, "app-pass", bad)
        check(False, f"bad id refused: {bad!r}")
    except ValueError:
        check(True, f"bad id refused: {bad!r}")
okk, m = MAIL.test(MC, "app-pass")
check(okk and m == "Connected. 1 unread in INBOX, 2 in Archive.", f"test counts unread per folder ({m})")
okk, m = MAIL.test(dict(MC, folders=["INBOX", "Projects"]), "app-pass")
check(not okk and "Projects" in m, f"test names a folder that does not exist ({m})")
okk, m = MAIL.test(dict(MC, sent="Sent Mail"), "app-pass")
check(not okk and "Sent Mail" in m, f"test names a sent folder that does not exist ({m})")
check(MAIL.test(dict(MC, sent="Sent"), "app-pass")[0], "an existing sent folder passes")
okk, m = MAIL.test({"host": "h", "user": "u", "folder": "INBOX"}, "app-pass")
check(okk and m == "Connected. 1 unread in INBOX.", f"a legacy cfg still tests ({m})")

# ---------------------------------------------------------------- 4. notes: only these / never these
NB = SCRATCH / "Vault"
for rel, text in (("Journal/2026/dec.md", "Journal entry about the supplier."), ("Journal/old.txt", "old supplier"),
                  ("Projects/Heron Yard.md", "The supplier is Wren Metals."), ("Private/diary.md", "supplier secret diary"),
                  ("Projects/Private/x.md", "supplier hidden"), ("top.md", "supplier at the top")):
    f = NB / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")
    t = time.time() - 1000 + len(rel)
    os.utime(f, (t, t))
os.utime(NB / "Projects/Heron Yard.md", (time.time(), time.time()))
G = NOTES._glob_match
check(G("Journal/2026/dec.md", "Journal/**") and G("Journal/old.txt", "Journal/**") and not G("Projects/x.md", "Journal/**"), "Journal/** covers every depth under it")
check(G("Journal/2026/dec.md", "Journal/**/*.md") and G("Journal/dec.md", "Journal/**/*.md") and not G("Journal/old.txt", "Journal/**/*.md"),
      "** stands for no folders too")
check(G("top.md", "*.md") and G("Projects/Heron Yard.md", "*.md") and not G("Journal/old.txt", "*.md"), "a pattern without / matches a file name at any depth")
check(G("Projects/Private/x.md", "Private") and G("Private/diary.md", "Private/") and not G("Projects/x.md", "Private"), "a folder name matches at any depth; a trailing /")
check(G("Journal/a.md", "/Journal/*") and not G("Journal/2026/a.md", "Journal/*"), "a leading / is the top; * stays in one folder")
check(G("Journal/a.md", "journal/**") == (os.name == "nt"), "case ignored on Windows only")
cfgn = {"path": str(NB), "include": ["Journal/**", "Projects/**"], "exclude": ["Private"]}
names = sorted(f[0] for f in NOTES._files(NB.resolve(), cfgn))
check(names == ["Journal/2026/dec.md", "Journal/old.txt", "Projects/Heron Yard.md"], f"include then exclude ({names})")
found = [f["id"] for f in NOTES.search(cfgn, "supplier", 10)]
check(set(found) == set(names), f"search only inside what is allowed ({found})")
for bad in ("Private/diary.md", "top.md", "Projects/Private/x.md"):
    try:
        NOTES.read(cfgn, bad)
        check(False, f"read refuses {bad}")
    except ValueError as e:
        check("outside what you allowed" in str(e), f"read refuses {bad}")
check(NOTES.read(cfgn, "Journal/old.txt")["text"] == "old supplier", "read inside is fine")
rec = [r["id"] for r in NOTES.recent(cfgn, 5)]
check(rec[0] == "Projects/Heron Yard.md" and len(rec) == 3 and "Private/diary.md" not in rec, f"recent: newest first, allowed only ({rec})")
check(NOTES.test(cfgn)[1] == "Connected. 3 notes found.", "test counts allowed notes")
check(len(NOTES._files(NB.resolve(), {"path": str(NB)})) == 6, "no patterns: everything")
check(len(NOTES._files(NB.resolve(), {"path": str(NB), "exclude": ["*.txt"]})) == 5, "changing the patterns takes effect at once")

# ---------------------------------------------------------------- 5. the switches
r = C.save_conn({"kind": "mail", "name": "Work mail", "cfg": dict(SC), "secret": "app-pass"})
check(r["ok"], f"mail saved ({r.get('error')})")
mid = r["conn"]["id"]
pc = r["conn"]
check(pc["on"] is True and pc["in_today"] is True and pc["in_brief"] is True and pc["policy"] == "allowed", "public(): default flags")
check(pc["cfg"]["folders"] == ["INBOX", "Archive"] and pc["cfg"]["block"] == ["@spam.example", "newsletter"] and pc["cfg"]["max_age_days"] == 30,
      "the scope round-trips through save")
r = C.save_conn({"kind": "notes", "name": "Vault", "cfg": cfgn})
nid = r["conn"]["id"]
check(r["ok"] and r["conn"]["cfg"]["include"] == ["Journal/**", "Projects/**"], "notes saved with patterns")
for bad, what in (({}, "nothing"), ({"color": True}, "an unknown flag"), ({"on": "yes"}, "on as a string"), ({"in_today": 1}, "in_today as 1"),
                  ({"policy": "sometimes"}, "an unknown policy"), ({"on": False, "bogus": 1}, "a good flag beside a bad one")):
    r = C.set_flags(mid, **bad)
    check(not r["ok"] and r.get("error"), f"set_flags refuses {what}")
check(C.public(C.get(mid))["on"] is True, "a refused change changes nothing")
r = C.set_flags(mid, in_brief=False, policy="never")
check(r["ok"] and r["conn"]["in_brief"] is False and r["conn"]["policy"] == "never" and r["conn"]["in_today"] is True, "set_flags sets two at once")
check(not C.set_flags("nope", on=True)["ok"], "an unknown connection")
r = C.post("/connect/flags", {"id": mid, "in_today": False})
check(r["ok"] and C.public(C.get(mid))["in_today"] is False, "POST /connect/flags")
check(not C.post("/connect/flags", {"id": mid, "on": "false"})["ok"], "the route refuses an ill-typed flag")
check(C.toggle(mid, False)["ok"] and C.public(C.get(mid))["on"] is False and C.toggle(mid, True)["ok"], "toggle() is set_flags(on=…)")
st = json.loads(Path(os.environ["LUKE_CONNECT_STORE"]).read_text(encoding="utf-8"))
check("app-pass" not in json.dumps(st), "the password is still never in the store")
logtxt = C.LOG.read_text(encoding="utf-8") if C.LOG.exists() else ""
check(f"flags {mid} in_brief,policy" in logtxt, "flags are logged by name, never with values")
C.set_flags(mid, in_today=True, in_brief=True, policy="allowed")

# ---------------------------------------------------------------- 6. Test read: preview is fetch's block
EGRESS.clear()
pv = C.preview(mid)
blk, used = C.fetch("any new emails?", {mid: "mail"})
check(pv["ok"] and pv["sample"] == "any new emails?" and pv["block"] == blk and pv["chars"] == len(blk), "preview == fetch's block, byte for byte (mail, default sample)")
check(pv["items"] == 1 and "[1.7]" in pv["block"] and "spam" not in pv["block"] and "Newsletter" not in pv["block"],
      f"the block holds only what is allowed ({pv['items']} items)")
check(pv["block"].startswith(C.UNTRUSTED), "the block carries the untrusted-data notice")
check(pv["leaves_pc"] and pv["provider_label"] == "Claude" and pv["note"] == "With Claude this text goes to Anthropic.", f"where it goes ({pv['note']})")
pv2 = C.preview(mid, "anything from Robin about the quote?")
check(pv2["block"] == C.fetch("anything from Robin about the quote?", {mid: "mail"})[0], "with a sample question too")
st = {}
C.fetch("any new emails?", {mid: "mail"}, stats=st)
check(st["ids"] == [f"m:{mid}:1.7"], f"fetch reports item ids for the record ({st['ids']})")
C.set_flags(mid, on=False)
check(C.fetch("any new emails?") == ("", []) and C.fetch("any new emails?", {mid: "mail"}) == ("", []), "fetch never reads a connection that is off")
pv3 = C.preview(mid)
check(pv3["ok"] and pv3["block"] == blk, "preview reads it even while it is off")
C.set_flags(mid, on=True, policy="never")
check("never leave this PC" in C.preview(mid)["note"], "policy never: the note says it would not be read with this model")
PREFS["provider"] = "local"
pv4 = C.preview(mid)
check(not pv4["leaves_pc"] and pv4["note"].startswith("Stays on this PC") and "never leave" not in pv4["note"], f"a model on this PC ({pv4['note']})")
PREFS["provider"] = "openai_api"
check("goes to OpenAI" in C.preview(mid)["note"], "OpenAI")
PREFS["provider"] = "claude_code"
C.set_flags(mid, policy="allowed")
pn = C.preview(nid)
check(pn["ok"] and "sample: your five most recently changed notes" in pn["block"] and "Projects/Heron Yard.md" in pn["block"]
      and "Private" not in pn["block"] and pn["items"] == 3, "notes with no sample: the newest notes, allowed only")
pn2 = C.preview(nid, "the supplier notes")
check(pn2["block"] == C.fetch("the supplier notes", {nid: "notes"})[0] and "Wren Metals" in pn2["block"], "notes with a sample: fetch's search block")
r = C.save_conn({"kind": "mcp", "name": "Tickets", "cfg": {"command": f'"{sys.executable}" -c "import sys; [print() for _ in sys.stdin]"'}})
if r.get("ok"):
    pm = C.preview(r["conn"]["id"])
    check(not pm["ok"] and "lists its tools" in pm["note"] and pm["block"] == "", "an MCP server: the note, no block")
else:
    C._LOCK.acquire()
    d0 = C._load()
    d0.setdefault("conns", []).append({"id": "mcp000000001", "kind": "mcp", "name": "Tickets", "cfg": {"command": "x"}})
    C._save(d0)
    C._LOCK.release()
    pm = C.preview("mcp000000001")
    check(not pm["ok"] and "lists its tools" in pm["note"] and pm["block"] == "", "an MCP server: the note, no block")
check(C.post("/connect/preview", {"id": mid, "text": "x" * 301})["ok"] is False, "a sample over 300 characters is refused")
check(C.post("/connect/preview", {"id": mid})["block"] == blk, "POST /connect/preview")
check(not C.preview("nope")["ok"], "preview of an unknown connection")
check(EGRESS == [], f"preview never touched luke_egress ({EGRESS[:2]})")

# ---------------------------------------------------------------- 7. the phone: names and switches only
LOOP = f"127.0.0.1:{PORT}"


def call(method, path, body=None, tok=None):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=20)
    hd = {"Host": LOOP}
    if tok:
        hd["Authorization"] = "Bearer " + tok
    data = json.dumps(body).encode() if body is not None else None
    if data is not None:
        hd["Content-Type"] = "application/json"
    c.request(method, path, body=data, headers=hd)
    r = c.getresponse()
    raw = r.read()
    c.close()
    return r.status, raw


check(call("GET", "/phone/connections")[0] == 401, "unpaired: 401")
code = standin.make_code(P)
s, raw = call("POST", "/phone/pair", {"code": code, "device_name": "Test phone", "app_version": "t"})
tok = json.loads(raw)["token"]
s, raw = call("GET", "/phone/connections", tok=tok)
body = json.loads(raw)
rows = body.get("connections") or []
check(s == 200 and {r["name"] for r in rows} >= {"Work mail", "Vault"}, f"GET /phone/connections ({s})")
check(all(set(r) == {"id", "name", "kind", "on", "last"} and set(r["last"]) == {"ok", "t"} for r in rows), f"only id, name, kind, on, last ({rows[:1]})")
text = raw.decode()
for secret_bit in ("imap.example.com", "me@example.com", str(NB).replace("\\", "\\\\"), "Vault\\\\", "Journal/**", "spam.example", "cfg", "host", "path", "url", "user"):
    check(secret_bit not in text, f"no {secret_bit!r} in what the phone gets")
s, raw = call("POST", "/phone/connections/toggle", {"id": mid, "on": False}, tok=tok)
check(s == 200 and json.loads(raw) == {"ok": True, "on": False} and C.public(C.get(mid))["on"] is False, "POST /phone/connections/toggle turns it off")
ev = [f for f in P._FEED if f.get("event") == "connection"]
check(ev and ev[-1]["text"] == "Work mail is off.", f"feed event 'connection' ({ev[-1:]})")
s, raw = call("POST", "/phone/connections/toggle", {"id": mid, "on": True}, tok=tok)
check(s == 200 and C.public(C.get(mid))["on"] is True and P._FEED[-1]["text"] == "Work mail is on.", "and on again")
check(call("POST", "/phone/connections/toggle", {"id": mid, "on": "no"}, tok=tok)[0] == 400, "on must be true or false")
check(call("POST", "/phone/connections/toggle", {"id": "nope", "on": True}, tok=tok)[0] == 404, "an unknown connection: 404")
check(call("POST", "/phone/connections/toggle", {"id": mid, "on": True})[0] == 401, "toggle needs the token")
plog = P.LOG_FILE.read_text(encoding="utf-8") if P.LOG_FILE.exists() else ""
check(f"connection {mid} off" in plog, "the phone log names the change")

# 2026-12-21 (validation, check 4): a test can keep the MCP bridge process's log out of the real logs folder
import subprocess  # noqa: E402
_lg = str(SCRATCH / "bridge-connect.log")
_out = subprocess.run([sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(IFACE)!r}); import luke_connect; print(luke_connect.LOG)"],
                      capture_output=True, text=True, env=dict(os.environ, LUKE_CONNECT_LOG=_lg)).stdout.strip()
check(_out == _lg, f"LUKE_CONNECT_LOG reaches a child process's luke_connect.LOG ({_out})")

shutil.rmtree(SCRATCH, ignore_errors=True)
print(f"{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
