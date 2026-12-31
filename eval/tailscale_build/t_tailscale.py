""""Connect my phone": luke_tailscale.py against a stand-in tailscale CLI (standin_tailscale.py). Offline: nothing is
installed, no real tailscale is run (USE_PATH off, PATHS = the scratch wrapper), no browser opens (OPEN records).

    python t_tailscale.py
"""
import io
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
os.environ["LUKE_PHONE_PORT"] = "18755"
import luke_platform  # noqa: E402
import luke_setup  # noqa: E402
import luke_tailscale as T  # noqa: E402

SCRATCH = HERE / "scratch" / "unit"
BIN = SCRATCH / "bin"
STATE = SCRATCH / "state.json"
CALLS = SCRATCH / "calls.log"
STANDIN = HERE / "standin_tailscale.py"
WRAP = BIN / ("tailscale.cmd" if os.name == "nt" else "tailscale")
DNS = "heron-pc.tail0000.ts.net"

ok, bad = 0, 0
OPENED = []


def check(c, what):
    global ok, bad
    if c:
        ok += 1
        print("ok   " + what, flush=True)
    else:
        bad += 1
        print("FAIL " + what, flush=True)


def put(**kw):
    s = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    s.update(kw)
    STATE.write_text(json.dumps(s), encoding="utf-8")


def calls():
    try:
        return [json.loads(x) for x in CALLS.read_text(encoding="utf-8").splitlines() if x.strip()]
    except OSError:
        return []


def wait_job(jid, t=40):
    end = time.time() + t
    while time.time() < end:
        j = luke_setup._JOBS.get(jid)
        if j and j["state"] != "running":
            return j
        time.sleep(0.1)
    return luke_setup._JOBS.get(jid)


def fresh(**kw):
    shutil.rmtree(SCRATCH, ignore_errors=True)
    SCRATCH.mkdir(parents=True)
    STATE.write_text(json.dumps(dict({"backend": "NeedsLogin", "https": False, "magicdns": True, "serve": {}}, **kw)), encoding="utf-8")
    T._ST.update(t=0, v=None)
    T._VER.update(t=0, v="", exe="")
    T._FLAGS["operator"] = False
    T._LAST.clear()
    OPENED.clear()


T.USE_PATH = False
T.PATHS = (str(WRAP),)
T.OPEN = OPENED.append
REAL_PLAN = T.install_plan

# ---------------------------------------------------------------- 1. reading the CLI's JSON
s1 = {"BackendState": "Running", "Self": {"DNSName": DNS + ".", "UserID": 7, "CapMap": {"https": None}},
      "CertDomains": [DNS], "CurrentTailnet": {"MagicDNSEnabled": True}, "User": {"7": {"LoginName": "robin@example.com"}},
      "AuthURL": "http://login.tailscale.com/a/x"}
p = T.parse_status(json.dumps(s1))
check(p["signed_in"] and p["https"] and p["magicdns"], "status: Running, https capability, MagicDNS")
check(p["dns_name"] == DNS, f"the node's name without its trailing dot ({p['dns_name']})")
check(p["account"] == "robin@example.com", "the account comes from User[Self.UserID].LoginName")
check(p["auth_url"] == "", "a sign-in address that is not https is dropped")
s2 = dict(s1, Self={"DNSName": DNS + ".", "CapMap": {}}, CertDomains=[DNS])
check(T.parse_status(json.dumps(s2))["https"], "CertDomains holding the node's name also counts as HTTPS on")
s3 = dict(s1, Self={"DNSName": DNS + ".", "CapMap": {}}, CertDomains=None)
check(not T.parse_status(json.dumps(s3))["https"], "no https capability and no cert domain: HTTPS off")
check(T.parse_status(json.dumps(dict(s1, Self={"DNSName": "bad host<>."})))["dns_name"] == "", "a malformed node name is not used")
check(T.parse_status("not json") is None and T.parse_status("[1]") is None, "anything but a JSON object is no status")

ours = {"TCP": {"443": {"HTTPS": True}}, "Web": {f"{DNS}:443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:18755"}}}}}
check(T.parse_serve(json.dumps(ours)) == ("https://" + DNS, False), "serve status: the address that proxies to the phone port")
other = {"TCP": {"443": {"HTTPS": True}}, "Web": {f"{DNS}:443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:3000"}}}}}
check(T.parse_serve(json.dumps(other)) == ("", True), "something else on 443 is reported as taken")
fwd = {"TCP": {"443": {"TCPForward": "127.0.0.1:9000"}}}
check(T.parse_serve(json.dumps(fwd)) == ("", True), "a raw TCP forward on 443 is taken too")
check(T.parse_serve(json.dumps({"Web": {f"{DNS}:8443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:3000"}}}}})) == ("", False),
      "another port is left alone and does not block")
check(T.parse_serve("{}") == ("", False), "nothing served")

# ---------------------------------------------------------------- 2. never funnel; the serve command
try:
    T._argv("tailscale", ["funnel", "443"])
    check(False, "funnel is refused")
except ValueError:
    check(True, "funnel is refused before anything runs")
try:
    T._argv("tailscale", ["serve", "--set-path=/", "FUNNEL"])
    check(False, "funnel in any case is refused")
except ValueError:
    check(True, "funnel in any case is refused")
sa = T.serve_args()
check(sa == ["serve", "--bg", "--yes", "--https=443", "http://127.0.0.1:18755"], f"the serve command: {sa}")

# ---------------------------------------------------------------- 3. the install plan per system (nothing run)
saved = (luke_platform.WINDOWS, luke_platform.MAC, luke_platform.LINUX, luke_platform.SYSTEM, T.WHICH)
try:
    luke_platform.WINDOWS, luke_platform.MAC, luke_platform.LINUX, luke_platform.SYSTEM = True, False, False, "Windows"
    T.WHICH = lambda n: r"C:\stand\winget.exe" if n == "winget" else None
    pl = REAL_PLAN()
    check(pl["how"] == "winget" and pl["argv"][:5] == [r"C:\stand\winget.exe", "install", "--id", "Tailscale.Tailscale", "-e"],
          "Windows: winget install --id Tailscale.Tailscale -e")
    check("--accept-package-agreements" in pl["argv"] and "--source" in pl["argv"], "winget: from the winget source, agreements accepted")
    T.WHICH = lambda n: None
    pl = REAL_PLAN()
    check(pl["how"] == "manual" and not pl["argv"] and pl["download"].endswith("/download/windows"), "Windows without winget: the download page")
    luke_platform.WINDOWS, luke_platform.MAC, luke_platform.SYSTEM = False, True, "macOS"
    T.WHICH = lambda n: "/stand/brew" if n == "brew" else None
    pl = REAL_PLAN()
    check(pl["argv"] == ["/stand/brew", "install", "--cask", "tailscale-app"], "macOS: brew install --cask tailscale-app")
    luke_platform.MAC, luke_platform.LINUX, luke_platform.SYSTEM = False, True, "Linux"
    pl = REAL_PLAN()
    check(pl["how"] == "manual" and not pl["argv"] and any("install.sh" in c for c in pl["commands"]) and T.OPERATOR_CMD in pl["commands"],
          "Linux: the commands are shown (they need sudo), never run")
finally:
    luke_platform.WINDOWS, luke_platform.MAC, luke_platform.LINUX, luke_platform.SYSTEM, T.WHICH = saved

# ---------------------------------------------------------------- 4. not installed -> install after a yes
fresh()
st = T.state()
check(not st["installed"] and st["step"] == "install", "no CLI: the first step is install")
check(st["store"]["ios"].endswith("id1470499037") and "com.tailscale.ipn" in st["store"]["android"], "the phone store links ride along")
r = T.post("/setup/tailscale/install", {})
check(not r["ok"] and "yes" in r["error"], "install without a yes is refused")
r = T.post("/setup/tailscale/install", {"yes": "true"})
check(not r["ok"], "only a real true counts as the yes")
T.install_plan = lambda: {"how": "manual", "download": "https://tailscale.com/download/linux", "commands": ["x"], "argv": []}
r = T.post("/setup/tailscale/install", {"yes": True})
check(not r["ok"] and r.get("manual") and r["commands"] == ["x"], "a manual system answers with the commands to type")
put(install_fails=True)
T.install_plan = lambda: {"how": "winget", "download": "", "commands": [], "argv": [sys.executable, str(STANDIN), "--install", str(BIN), str(STATE)]}
r = T.post("/setup/tailscale/install", {"yes": True})
j = wait_job(r["job"])
check(j["state"] == "error" and "isn’t where it installs" in j["error"], f"a failed installer is reported ({j['error'][:60]})")
put(install_fails=False)
r = T.post("/setup/tailscale/install", {"yes": True})
r2 = T.post("/setup/tailscale/install", {"yes": True})
check(r2.get("job") == r["job"], "a second press while it runs gets the same job")
j = wait_job(r["job"])
check(j["state"] == "done" and WRAP.exists(), f"the install job ran the installer and the CLI is there ({j['state']} {j['error']})")
check(not any("\u2588" in ln or ln in ("-", "\\", "|") for ln in j["lines"]), "progress bars and spinners are kept out of its lines")
T._ST["t"] = 0
st = T.state()
check(st["installed"] and st["version"] == "1.106.6" and st["step"] == "signin", f"installed: version read, next is sign-in ({st['step']})")
check(T.post("/setup/tailscale/install", {})["installed"], "install when already there: nothing runs")
T.install_plan = REAL_PLAN

# ---------------------------------------------------------------- 5. signing in
put(login_after=0.6)
r = T.post("/setup/tailscale/login", {})
j = wait_job(r["job"])
check(j["state"] == "done", f"the sign-in job finishes when the backend is Running ({j['state']} {j['error']})")
check(OPENED == ["https://login.tailscale.com/a/1a2b3c4d5e6f"], f"the sign-in page from up --json opened in the browser ({OPENED})")
check(j.get("url") == OPENED[0], "the job carries the address too (a link for the page)")
check(["up", "--json", f"--timeout={T.LOGIN_TIMEOUT_S}s"] in calls(), "the call was tailscale up --json --timeout (no setting flags)")
T._ST["t"] = 0
st = T.state()
check(st["signed_in"] and st["account"] == "robin@example.com" and st["step"] == "https", f"signed in; next is HTTPS ({st['step']})")
check(T.post("/setup/tailscale/login", {}).get("signed_in"), "sign in when already signed in: nothing runs")

fresh()
T.install_plan = lambda: {"how": "winget", "download": "", "commands": [], "argv": [sys.executable, str(STANDIN), "--install", str(BIN), str(STATE)]}
wait_job(T.post("/setup/tailscale/install", {"yes": True})["job"])
put(auth_host="headscale.example.org", login_after=0.5)
j = wait_job(T.post("/setup/tailscale/login", {})["job"])
check(not OPENED and j.get("url", "").startswith("https://headscale.example.org/"), "an address off Tailscale's site is shown, never opened by itself")
r = T.post("/setup/tailscale/open", {"what": "job", "kind": "ts_login"})
check(not r["ok"] and not OPENED, "and the open route refuses it too")

fresh()
wait_job(T.post("/setup/tailscale/install", {"yes": True})["job"])
put(denied=True)
j = wait_job(T.post("/setup/tailscale/login", {})["job"])
check(j["state"] == "error" and "one-time permission" in j["error"], "Access denied: the job says a one-time permission is needed")
T._ST["t"] = 0
check(T.state()["needs_operator"], "and the state shows the operator command")

# ---------------------------------------------------------------- 6. problems read from the CLI
fresh()
wait_job(T.post("/setup/tailscale/install", {"yes": True})["job"])
put(daemon="down")
T._ST["t"] = 0
st = T.state()
check(st["problem"] == "stopped" and "not running" in st["problem_text"] and st["step"] == "signin", "the service not running is said plainly")
put(daemon="up", in_use="KESTREL\\robin")
T._ST["t"] = 0
st = T.state()
check(st["problem"] == "in_use" and "another Windows user" in st["problem_text"], "Tailscale held by another Windows user is said plainly")
put(in_use="", backend="NeedsMachineAuth")
T._ST["t"] = 0
check(T.state()["problem"] == "approve", "a node waiting for the admin's approval is told")

# ---------------------------------------------------------------- 7. HTTPS: the admin page, then noticed
put(backend="Running", https=False)
T._ST["t"] = 0
check(T.state()["step"] == "https", "signed in without HTTPS: the HTTPS step")
r = T.post("/setup/tailscale/open", {"what": "admin_dns"})
check(r["ok"] and OPENED[-1] == T.PAGES["admin_dns"], "Open the DNS page opens Tailscale's admin DNS page")
check(not T.post("/setup/tailscale/open", {"what": "https://evil.example"})["ok"], "the open route takes only its fixed names")
put(https=True)
T._ST["t"] = 0
check(T.state()["step"] == "serve", "HTTPS switched on is noticed: next is sharing")

# ---------------------------------------------------------------- 8. serve after a yes
r = T.post("/setup/tailscale/serve", {})
check(not r["ok"] and "yes" in r["error"], "serve without a yes is refused")
check(not any(c[:1] == ["serve"] and "--bg" in c for c in calls()), "and nothing was served")
put(serve={"TCP": {"443": {"HTTPS": True}}, "Web": {f"{DNS}:443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:3000"}}}}})
T._ST["t"] = 0
st = T.state()
check(st["port_taken"] and st["step"] == "serve", "something else on 443 shows as taken")
j = wait_job(T.post("/setup/tailscale/serve", {"yes": True})["job"])
check(j["state"] == "error" and "won’t replace" in j["error"], "and serve refuses to replace it")
check(not any(c[:1] == ["serve"] and "--bg" in c for c in calls()), "the serve command never ran over it")
put(serve={})
import luke_phone  # noqa: E402
luke_phone._SERVE.update(t=0.0, addr="")
j = wait_job(T.post("/setup/tailscale/serve", {"yes": True})["job"])
check(j["state"] == "done", f"serve ran ({j['state']} {j['error']})")
check(T.serve_args() in calls(), "with exactly serve --bg --yes --https=443 http://127.0.0.1:<phone port>")
T._ST["t"] = 0
st = T.state()
check(st["serving"] and st["address"] == "https://" + DNS and st["step"] == "phone", f"shared: the last step is the phone ({st['address']})")
check(luke_phone._SERVE["addr"] == "https://" + DNS and luke_phone.pair_links("123456")["web"] == f"https://{DNS}/phone/app/#pair=123456",
      "the pairing QR code holds the new address at once")

# serve while HTTPS is still off: it prints the page to switch it on, waits, then shares
fresh()
wait_job(T.post("/setup/tailscale/install", {"yes": True})["job"])
put(backend="Running", https=False, https_after=0.8)
j = wait_job(T.post("/setup/tailscale/serve", {"yes": True})["job"])
check(j["state"] == "done" and j.get("url") == "https://login.tailscale.com/f/serve?node=nStandin", f"serve's own HTTPS link is caught ({j.get('url')})")
check(OPENED == ["https://login.tailscale.com/f/serve?node=nStandin"], "and opened in the browser (it is on Tailscale's site)")
check(not any("ts.net" in u for u in OPENED), "the new tailnet address is never mistaken for a page to open")
put(serve={}, serve_fails=True)
T._ST["t"] = 0
j = wait_job(T.post("/setup/tailscale/serve", {"yes": True})["job"])
check(j["state"] == "error" and "Another client" in j["error"], f"a serve error carries its last line ({j['error'][:70]})")
check(all(not any("funnel" in a for a in c) for c in calls()), "no call ever mentioned funnel")

# ---------------------------------------------------------------- 9. every console program without a window
seen = []
real_run, real_popen = subprocess.run, subprocess.Popen


class Spy:
    TimeoutExpired = subprocess.TimeoutExpired
    PIPE, STDOUT, DEVNULL = subprocess.PIPE, subprocess.STDOUT, subprocess.DEVNULL

    @staticmethod
    def run(*a, **k):
        seen.append(k.get("creationflags"))
        return real_run(*a, **k)

    @staticmethod
    def Popen(*a, **k):
        seen.append(k.get("creationflags"))
        return real_popen(*a, **k)


T.subprocess = Spy
fresh()
put(login_after=0.3)
wait_job(T.post("/setup/tailscale/install", {"yes": True})["job"])
T._ST["t"] = 0
T.state()
wait_job(T.post("/setup/tailscale/login", {})["job"])
put(https=True)
wait_job(T.post("/setup/tailscale/serve", {"yes": True})["job"])
T.subprocess = subprocess
check(len(seen) >= 6 and all(f == luke_platform.NO_WINDOW for f in seen), f"every call ({len(seen)}) carries NO_WINDOW")
T.install_plan = REAL_PLAN

# ---------------------------------------------------------------- 10. the routes: Luke's page only
class H:
    def __init__(self, key=""):
        self.client_address = ("127.0.0.1", 5)
        self.headers = {"Host": "127.0.0.1:8750", **({"X-Luke-Key": key} if key else {})}
        self.wfile = io.BytesIO()
        self.code = None

    def send_response(self, c):
        self.code = c

    def send_header(self, *a):
        pass

    def end_headers(self):
        pass


import luke_term  # noqa: E402
h = H()
luke_setup.page_get(h, "/setup/tailscale/state", {})
check(h.code == 403, "GET /setup/tailscale/state without Luke's key is refused")
h = H(luke_term.PAGE_KEY)
luke_setup.page_get(h, "/setup/tailscale/state", {})
body = json.loads(h.wfile.getvalue() or b"{}")
check(h.code == 200 and "step" in body and "jobs" in body, "with the key it answers the flow's state")
check(luke_setup.post("/setup/tailscale/nothing", {}).get("error") == "not_found", "unknown tailscale routes: not_found")

# ---------------------------------------------------------------- 11. the phone hands "guide" back to the PC
src = (IFACE / "luke_phone_chat.py").read_text(encoding="utf-8")
check('"guide"' in src.split("settings live in the PC page")[0].rsplit("other =", 1)[-1], "a guide action from the phone: done at the PC")

shutil.rmtree(SCRATCH, ignore_errors=True)
print(f"\n{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
