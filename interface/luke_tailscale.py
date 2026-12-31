"""Tailscale set up for the phone (1.3.1, roadmap item 30): one guided flow instead of eight steps.

What a phone needs to reach Luke: Tailscale on this PC, signed in; HTTPS certificates switched on for the tailnet (one
click in Tailscale's admin console, which also needs MagicDNS); and `tailscale serve --bg --https=443
http://127.0.0.1:8755` publishing the phone listener on the tailnet only. Then Tailscale on the phone, the same
account, and the pairing QR code (luke_phone.pair_links). This module finds the CLI, reads its state, and runs each
step after the user's press: an install (winget / Homebrew; on Linux the commands are shown, never run, because
they need sudo), the sign-in (`tailscale up --json`, whose sign-in address is opened in the browser), the admin page
for HTTPS (watched until the node has the `https` capability) and the serve command. Never `tailscale funnel`
(`_argv` refuses it), never a serve over something else already on port 443.

Routes (Luke's page only: luke_term.check, POSTs JSON; luke_setup hands /setup/tailscale/* here):
    GET  /setup/tailscale/state        everything the flow shows (`step` = install | signin | https | serve | phone)
    POST /setup/tailscale/install      {yes: true} -> a job (luke_setup's jobs, polled at /setup/job too)
    POST /setup/tailscale/login        -> a job; its sign-in page opens in the browser
    POST /setup/tailscale/serve        {yes: true} -> a job
    POST /setup/tailscale/open         {what: admin_dns | machines | download | job, id?} -> opens a fixed page

Facts behind it: eval/setup_research/facts.json ("Automating Tailscale setup"). Every console program runs with
luke_platform.NO_WINDOW. The tests point PATHS, USE_PATH, OPEN and install_plan at a stand-in CLI (eval/tailscale_build).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse

import luke_platform

# Where the CLI is when it is not on PATH (facts.json: Windows Program Files, the macOS standalone app, Linux packages).
if luke_platform.WINDOWS:
    PATHS = (os.path.join(os.environ.get("ProgramFiles") or r"C:\Program Files", "Tailscale", "tailscale.exe"),)
elif luke_platform.MAC:
    PATHS = ("/usr/local/bin/tailscale", "/opt/homebrew/bin/tailscale", "/Applications/Tailscale.app/Contents/MacOS/Tailscale")
else:
    PATHS = ("/usr/bin/tailscale", "/usr/sbin/tailscale", "/usr/local/bin/tailscale")
USE_PATH = True                         # tests: False, so the real tailscale on a developer's PC is never run
OPEN = None                             # tests: a function(url) that records; None = the default browser
WHICH = shutil.which

STORE = {"ios": "https://apps.apple.com/app/tailscale/id1470499037",
         "android": "https://play.google.com/store/apps/details?id=com.tailscale.ipn"}
DOWNLOAD = {"Windows": "https://tailscale.com/download/windows", "macOS": "https://tailscale.com/download/mac",
            "Linux": "https://tailscale.com/download/linux"}
PAGES = {"admin_dns": "https://login.tailscale.com/admin/dns", "machines": "https://login.tailscale.com/admin/machines"}
OPEN_HOSTS = ("tailscale.com",)          # an address read from the CLI's output is opened only on these (and subdomains)
OPERATOR_CMD = "sudo tailscale set --operator=$USER"
LINUX_INSTALL = ["curl -fsSL https://tailscale.com/install.sh | sh", OPERATOR_CMD]
LOGIN_TIMEOUT_S = 600
SERVE_TIMEOUT_S = 600

_LOCK = threading.Lock()
_ST = {"t": 0.0, "v": None}
_VER = {"t": 0.0, "v": "", "exe": ""}
_FLAGS = {"operator": False}             # a Linux "Access denied": the one-time operator command is shown
_LAST = {}                               # kind -> the newest job of that kind


def log(line):
    print("tailscale: " + line, flush=True)


# ---------------------------------------------------------------- the CLI
def find():
    """The tailscale CLI's path, or ""."""
    if USE_PATH:
        w = WHICH("tailscale")
        if w:
            return w
    return next((p for p in PATHS if os.path.isfile(p)), "")


def _argv(exe, args):
    """The command line for one CLI call. Luke never publishes anything to the internet: funnel is refused here."""
    args = [str(a) for a in args]
    if any("funnel" in a.lower() for a in args):
        raise ValueError("refused: Luke never runs tailscale funnel")
    if exe.lower().endswith((".cmd", ".bat")):            # the tests' stand-in on Windows
        return ["cmd.exe", "/d", "/c", exe] + args
    return [exe] + args


def _run(args, timeout=8):
    """(returncode, stdout, stderr) of one short CLI call; (-1, '', why) when it could not run."""
    exe = find()
    if not exe:
        return -1, "", "not installed"
    try:
        r = subprocess.run(_argv(exe, args), capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, stdin=subprocess.DEVNULL, creationflags=luke_platform.NO_WINDOW)
        return r.returncode, r.stdout or "", r.stderr or ""
    except subprocess.TimeoutExpired:
        return -1, "", "timed out"
    except OSError as e:
        return -1, "", type(e).__name__


def _spawn(args):
    exe = find()
    if not exe:
        raise RuntimeError("Tailscale is not installed")
    return subprocess.Popen(_argv(exe, args), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                            text=True, encoding="utf-8", errors="replace", creationflags=luke_platform.NO_WINDOW)


def version():
    exe = find()
    if not exe:
        return ""
    if _VER["exe"] == exe and time.time() - _VER["t"] < 600:
        return _VER["v"]
    code, out, _ = _run(["version"], 6)
    v = (out.strip().splitlines() or [""])[0].strip() if code == 0 else ""
    v = v if re.fullmatch(r"[0-9][0-9A-Za-z.\-+]{0,40}", v) else ""
    _VER.update(t=time.time(), v=v, exe=exe)
    return v


# ---------------------------------------------------------------- reading its state
def parse_status(text):
    """What the flow needs from `tailscale status --json --peers=false` (facts.json: BackendState, Self.CapMap 'https',
    CertDomains, CurrentTailnet.MagicDNSEnabled, Self.DNSName with its trailing dot)."""
    try:
        d = json.loads(text or "")
    except ValueError:
        d = None
    if not isinstance(d, dict):
        return None
    me = d.get("Self") if isinstance(d.get("Self"), dict) else {}
    cap = me.get("CapMap") if isinstance(me.get("CapMap"), dict) else {}
    certs = [str(c).lower() for c in (d.get("CertDomains") or []) if isinstance(c, str)]
    dns = str(me.get("DNSName") or "").rstrip(".").lower()
    tn = d.get("CurrentTailnet") if isinstance(d.get("CurrentTailnet"), dict) else {}
    users = d.get("User") if isinstance(d.get("User"), dict) else {}
    who = users.get(str(me.get("UserID"))) if me.get("UserID") is not None else None
    account = str((who or {}).get("LoginName") or "") if isinstance(who, dict) else ""
    backend = str(d.get("BackendState") or "NoState")
    https = "https" in cap or bool(dns and dns in certs)
    return {"backend": backend, "signed_in": backend == "Running", "dns_name": dns if _host_ok(dns) else "",
            "magicdns": bool(tn.get("MagicDNSEnabled")), "https": bool(https), "account": account[:120],
            "auth_url": _url_ok(str(d.get("AuthURL") or ""))}


def _host_ok(h):
    return bool(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?)+", h or ""))


def _url_ok(u):
    """u when it is an https address with a proper host, else ''."""
    try:
        p = urllib.parse.urlparse(u)
    except ValueError:
        return ""
    return u if p.scheme == "https" and _host_ok((p.hostname or "").lower()) and len(u) < 600 else ""


def _ours(u):
    """Is this an address on Tailscale's own site (so it may be opened in the browser without asking)?"""
    h = (urllib.parse.urlparse(u).hostname or "").lower() if _url_ok(u) else ""
    return bool(h) and any(h == x or h.endswith("." + x) for x in OPEN_HOSTS)


def _phone_port():
    try:
        import luke_phone
        return int(luke_phone.PORT)
    except Exception:  # noqa: BLE001
        return int(os.environ.get("LUKE_PHONE_PORT") or 8755)


def parse_serve(text, dns_name=""):
    """-> (address, taken): the https address that already proxies to the phone listener, and whether port 443 on this
    node is used for something else (Luke never replaces that)."""
    port = _phone_port()
    want = (f"127.0.0.1:{port}", f"localhost:{port}")
    try:
        d = json.loads(text or "")
    except ValueError:
        d = None
    if not isinstance(d, dict):
        return "", False
    addr, taken = "", False
    for hp, conf in (d.get("Web") or {}).items():
        hp = str(hp).lower()
        if not hp.endswith(":443"):
            continue
        hs = (conf or {}).get("Handlers") or {}
        if any(any(w in str((v or {}).get("Proxy") or "") for w in want) for v in hs.values() if isinstance(v, dict)):
            host = hp[:-4]
            if _host_ok(host):
                addr = "https://" + host
        elif hs:
            taken = True
    tcp = d.get("TCP") or {}
    if not addr and ("443" in tcp or 443 in tcp) and not taken:
        taken = bool((tcp.get("443") or {}).get("TCPForward"))          # a raw TCP forward on 443 is something else
    return addr, taken and not addr


def _problem(err):
    e = (err or "").lower()
    if "already in use" in e:
        m = re.search(r"in use by ([^,\n]{1,60})", err or "")
        return "in_use", ("Tailscale on this PC is signed in under another Windows user" + (f" ({m.group(1).strip()})" if m else "") + ".")
    if "access denied" in e or "use 'sudo" in e or "operator" in e:
        _FLAGS["operator"] = True
        return "operator", "Tailscale needs a one-time permission before Luke can use it."
    if "doesn't appear to be running" in e or "failed to connect" in e or "is tailscaled running" in e:
        return "stopped", "Tailscale is installed but not running. Start the Tailscale app, then come back here."
    return "error", "Tailscale didn’t answer."


def status(fresh=False):
    """The flow's state, read from the CLI (cached 1.5 s; at most one read at a time)."""
    with _LOCK:
        if not fresh and _ST["v"] is not None and time.time() - _ST["t"] < 1.5:
            return _ST["v"]
        v = _read()
        _ST.update(t=time.time(), v=v)
        return v


def _read():
    exe = find()
    out = {"os": luke_platform.SYSTEM, "installed": bool(exe), "version": "", "backend": "", "signed_in": False,
           "account": "", "dns_name": "", "magicdns": False, "https": False, "serving": False, "address": "",
           "port_taken": False, "problem": "", "problem_text": "", "needs_operator": bool(_FLAGS["operator"]),
           "operator_cmd": OPERATOR_CMD if luke_platform.LINUX else "", "auth_url": ""}
    if not exe:
        out["step"] = "install"
        return out
    out["version"] = version()
    code, so, se = _run(["status", "--json", "--peers=false"])
    st = parse_status(so) if so.strip().startswith("{") else None
    if st is None:
        kind, why = _problem(se or so)
        out.update(problem=kind, problem_text=why, needs_operator=bool(_FLAGS["operator"]), step="signin")
        return out
    out.update({k: st[k] for k in ("backend", "signed_in", "account", "dns_name", "magicdns", "https", "auth_url")})
    if st["backend"] == "NeedsMachineAuth":
        out.update(problem="approve", problem_text="Your tailnet’s admin needs to approve this PC in Tailscale’s admin console.")
    if out["signed_in"]:
        c2, so2, _ = _run(["serve", "status", "--json"])
        if c2 == 0:
            out["address"], out["port_taken"] = parse_serve(so2, out["dns_name"])
            out["serving"] = bool(out["address"])
    out["step"] = ("signin" if not out["signed_in"] else "https" if not out["https"] else
                   "serve" if not out["serving"] else "phone")
    return out


# ---------------------------------------------------------------- installing
def install_plan():
    """How Tailscale gets onto this PC: {how: winget | brew | manual, argv, download, commands}. Every installer asks
    for the system's own permission (UAC / an admin password); on Linux the install and the operator command need sudo,
    so they are shown to be typed, never run by Luke."""
    sysname = luke_platform.SYSTEM
    dl = DOWNLOAD.get(sysname, DOWNLOAD["Linux"])
    if luke_platform.WINDOWS:
        w = WHICH("winget")
        if w:
            return {"how": "winget", "download": dl, "commands": [],
                    "argv": [w, "install", "--id", "Tailscale.Tailscale", "-e", "--source", "winget", "--silent",
                             "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity"]}
        return {"how": "manual", "download": dl, "commands": [], "argv": []}
    if luke_platform.MAC:
        b = WHICH("brew") or next((p for p in ("/opt/homebrew/bin/brew", "/usr/local/bin/brew") if os.path.isfile(p)), "")
        if b:
            return {"how": "brew", "download": dl, "commands": [], "argv": [b, "install", "--cask", "tailscale-app"]}
        return {"how": "manual", "download": dl, "commands": [], "argv": []}
    return {"how": "manual", "download": dl, "commands": list(LINUX_INSTALL), "argv": []}


def _install_job(j, plan):
    argv = plan["argv"]
    j["lines"].append("installing Tailscale; your system may ask for permission")
    log(f"install: {plan['how']}")
    p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True,
                         encoding="utf-8", errors="replace", creationflags=luke_platform.NO_WINDOW)
    for line in p.stdout:
        line = re.sub(r"\x1b\[[0-9;]*[A-Za-z]|[\r\x08]", "", line).strip()
        if line and not re.fullmatch(r"[-\\|/ ]+|[\u2580-\u259f\s\d.%KMGB/]+", line):   # no spinner or progress bars
            j["lines"] = (j["lines"] + [line[:200]])[-40:]
    code = p.wait(timeout=1200)
    _VER["t"] = 0
    if not find():
        raise RuntimeError("the installer finished" + (f" with an error ({code})" if code else "") +
                           ", but Tailscale isn’t where it installs. If your system asked for permission, try again and allow it.")
    log("install: done")


# ---------------------------------------------------------------- signing in
_JSON_URL = re.compile(r'"AuthURL"\s*:\s*"(https://[^"\s]{1,500})"')
_TEXT_URL = re.compile(r"To authenticate, visit:\s+(https://\S{1,500})")
_APPROVE_URL = re.compile(r"To approve your machine, visit \(as admin\):\s+(https://\S{1,500})")


def _open(url):
    """Open a page in the default browser. -> True when something opened it."""
    if not _url_ok(url):
        return False
    try:
        if OPEN is not None:
            OPEN(url)
            return True
        return bool(luke_platform.open_page(url, app=False))
    except Exception as e:  # noqa: BLE001
        log(f"could not open a page ({type(e).__name__})")
        return False


def _login_job(j):
    p = _spawn(["up", "--json", f"--timeout={LOGIN_TIMEOUT_S}s"])
    buf = ""
    t0 = time.time()
    for line in p.stdout:
        buf = (buf + line)[-20000:]
        for rx, key in ((_JSON_URL, "url"), (_TEXT_URL, "url"), (_APPROVE_URL, "approve")):
            m = rx.search(buf)
            if m and not j.get(key):
                u = _url_ok(m.group(1).rstrip("\"'"))
                if not u:
                    continue
                j[key] = u
                if key == "url":
                    opened = _ours(u) and _open(u)
                    j["lines"].append("finish signing in in your browser" if opened else "open the sign-in page to finish")
                else:
                    j["lines"].append("your tailnet’s admin needs to approve this PC")
        if time.time() - t0 > LOGIN_TIMEOUT_S + 30:
            break
    try:
        code = p.wait(timeout=30)
    except subprocess.TimeoutExpired:
        p.kill()
        code = -1
    if code and _problem(buf)[0] == "operator":
        raise RuntimeError("Tailscale needs a one-time permission first: run the command shown, then press Sign In again.")
    st = status(fresh=True)
    if not st["signed_in"]:
        raise RuntimeError("Not signed in yet." if not code else "The sign-in stopped before it finished. Press Sign In to try again.")
    log("signed in")


# ---------------------------------------------------------------- publishing the phone listener
def serve_args():
    return ["serve", "--bg", "--yes", "--https=443", f"http://127.0.0.1:{_phone_port()}"]


def _serve_job(j):
    st = status(fresh=True)
    if not st["signed_in"]:
        raise RuntimeError("Sign in to Tailscale first.")
    if st["serving"]:
        return
    if st["port_taken"]:
        raise RuntimeError("Tailscale on this PC already shares something else on its https address; Luke won’t replace it.")
    p = _spawn(serve_args())
    buf = ""
    for line in p.stdout:
        buf = (buf + line)[-20000:]
        m = re.search(r"(https://\S{1,500})", line)
        if m and not j.get("url") and "ts.net" not in m.group(1):        # a page to switch HTTPS on, not the new address
            u = _url_ok(m.group(1).rstrip(".,;\"'"))
            if u:
                j["url"] = u
                opened = _ours(u) and _open(u)
                j["lines"].append("switch HTTPS on in the page that opened" if opened else "open the page to switch HTTPS on")
    try:
        code = p.wait(timeout=SERVE_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        p.kill()
        code = -1
    if code:
        if _problem(buf)[0] == "operator":
            raise RuntimeError("Tailscale needs a one-time permission first: run the command shown, then try again.")
        raise RuntimeError("Tailscale didn’t share Luke with your phones" + (f": {_last_line(buf)}" if _last_line(buf) else "."))
    st = status(fresh=True)
    if not st["serving"]:
        raise RuntimeError("Tailscale answered, but Luke isn’t shared with your phones yet.")
    _tell_phone(st["address"])
    log("serve: the phone listener is shared on the tailnet")


def _last_line(buf):
    lines = [ln.strip() for ln in (buf or "").splitlines() if ln.strip()]
    return re.sub(r"\s+", " ", lines[-1])[:160] if lines else ""


def _tell_phone(addr):
    """The pairing QR code reads luke_phone's cached address: give it the one just checked."""
    try:
        import luke_phone
        luke_phone._SERVE.update(t=time.time(), addr=addr)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- jobs (luke_setup's: one of each kind at a time)
def _start(kind, label, fn, *a):
    import luke_setup
    j, running = luke_setup._job(kind, label)
    if running:
        return {"ok": True, "job": running["id"]}
    _LAST[kind] = j
    luke_setup._run_job(j, fn, *a)
    return {"ok": True, "job": j["id"]}


def _jobs():
    import luke_setup
    out = {}
    for kind, j in _LAST.items():
        if j["state"] == "running" or time.time() - j["started"] < 900:
            out[kind[3:]] = luke_setup.job_public(j) | ({"approve": j["approve"]} if j.get("approve") else {})
    return out


def state():
    st = dict(status())
    st["jobs"] = _jobs()
    st["store"] = dict(STORE)
    plan = install_plan() if not st["installed"] else {"how": "", "download": "", "commands": []}
    st["install"] = {"how": plan["how"], "download": plan["download"], "commands": plan["commands"]}
    if st["needs_operator"] and luke_platform.LINUX and not st["operator_cmd"]:
        st["operator_cmd"] = OPERATOR_CMD
    return st


def post(path, d):
    """The POST routes, without HTTP (the tests call this too)."""
    if path == "/setup/tailscale/install":
        if find():
            _ST["t"] = 0
            return {"ok": True, "job": None, "installed": True}
        if d.get("yes") is not True:
            return {"ok": False, "error": "Installing Tailscale needs your yes."}
        plan = install_plan()
        if not plan["argv"]:
            return {"ok": False, "manual": True, "download": plan["download"], "commands": plan["commands"],
                    "error": "Luke can’t install Tailscale here himself."}
        return _start("ts_install", "Installing Tailscale", _install_job, plan)
    if path == "/setup/tailscale/login":
        if not find():
            return {"ok": False, "error": "Tailscale isn’t installed yet."}
        if status(fresh=True)["signed_in"]:
            return {"ok": True, "job": None, "signed_in": True}
        return _start("ts_login", "Signing in to Tailscale", _login_job)
    if path == "/setup/tailscale/serve":
        if d.get("yes") is not True:
            return {"ok": False, "error": "Sharing Luke with your phones needs your yes."}
        if not find():
            return {"ok": False, "error": "Tailscale isn’t installed yet."}
        return _start("ts_serve", "Sharing Luke with your phones", _serve_job)
    if path == "/setup/tailscale/open":
        what = str(d.get("what") or "")
        if what in PAGES:
            url = PAGES[what]
        elif what == "download":
            url = install_plan()["download"]
        elif what in ("job", "approve"):
            j = _LAST.get(str(d.get("kind") or "")) if str(d.get("kind") or "") in ("ts_login", "ts_serve") else None
            url = (j or {}).get("approve" if what == "approve" else "url") or ""
            if not _ours(url):
                return {"ok": False, "error": "That page isn’t one Luke opens."}
        else:
            return {"ok": False, "error": "not_found"}
        return {"ok": _open(url), "url": url}
    return {"ok": False, "error": "not_found"}


def page_get(h, path, q):
    import luke_term
    if path == "/setup/tailscale/state":
        return luke_term._json(h, state())
    return luke_term._json(h, {"error": "not_found"}, 404)


if __name__ == "__main__":                       # python luke_tailscale.py: what the flow would show (read-only)
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(state(), indent=1))
