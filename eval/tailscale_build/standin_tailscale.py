"""A stand-in for the tailscale CLI, for the "connect my phone" tests. It never touches a network or a real tailnet.

    python standin_tailscale.py <state.json> <tailscale args...>
    python standin_tailscale.py --install <bin dir> <state.json>      (the stand-in installer: writes the wrapper)

The state file says what the "PC" looks like: backend (NeedsLogin | Running | NeedsMachineAuth ...), https, magicdns,
serve (the `serve status --json` object), daemon ("down" = not running), in_use (another Windows user), denied (a
Linux user without operator rights), auth_host, login_after / https_after (seconds until the stand-in flips the state
by itself; null = the test flips it). Every call is appended to calls.log beside the state file.
"""
import json
import os
import sys
import time
from pathlib import Path

DNS = "heron-pc.tail0000.ts.net"


def load(p):
    for _ in range(20):
        try:
            return json.loads(Path(p).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            time.sleep(0.05)
    return {}


def save(p, d):
    tmp = Path(str(p) + ".tmp")
    tmp.write_text(json.dumps(d), encoding="utf-8")
    for _ in range(20):
        try:
            os.replace(tmp, p)
            return
        except OSError:
            time.sleep(0.05)


def wrapper(bindir, state):
    bindir = Path(bindir)
    bindir.mkdir(parents=True, exist_ok=True)
    me = Path(__file__).resolve()
    if os.name == "nt":
        w = bindir / "tailscale.cmd"
        w.write_text(f'@"{sys.executable}" "{me}" "{state}" %*\r\n', encoding="utf-8")
    else:
        w = bindir / "tailscale"
        w.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{me}" "{state}" "$@"\n', encoding="utf-8")
        w.chmod(0o755)
    return w


def status_json(s):
    me = {"DNSName": DNS + ".", "UserID": 7, "CapMap": ({"https": None} if s.get("https") else {})}
    d = {"BackendState": s.get("backend", "NeedsLogin"), "AuthURL": s.get("auth_url", ""), "Self": me,
         "CertDomains": [DNS] if s.get("https") else None,
         "CurrentTailnet": {"Name": "robin@example.com", "MagicDNSEnabled": bool(s.get("magicdns", True))} if s.get("backend") == "Running" else None,
         "User": {"7": {"LoginName": "robin@example.com", "DisplayName": "Robin"}}}
    return json.dumps(d, indent="\t")


def main():
    if sys.argv[1] == "--install":
        bindir, state = sys.argv[2], sys.argv[3]
        print("Found Tailscale [Tailscale.Tailscale] Version 1.106.6")
        print("  ████████  10.5 MB / 33.1 MB")
        print("-\r\\\r|")
        s = load(state)
        if s.get("install_fails"):
            print("Installer failed with exit code: 1603")
            sys.exit(1603)
        wrapper(bindir, state)
        print("Successfully installed")
        return
    state, args = sys.argv[1], sys.argv[2:]
    with open(Path(state).with_name("calls.log"), "a", encoding="utf-8") as f:
        f.write(json.dumps(args) + "\n")
    s = load(state)
    if any("funnel" in a for a in args):
        print("the stand-in refuses funnel", file=sys.stderr)
        sys.exit(3)
    if s.get("daemon") == "down" and args[:1] != ["version"]:
        print("failed to connect to local tailscaled; it doesn't appear to be running", file=sys.stderr)
        sys.exit(1)
    if s.get("in_use") and args[:1] != ["version"]:
        print(f"Tailscale already in use by {s['in_use']}, pid 4242", file=sys.stderr)
        sys.exit(1)
    if args[:1] == ["version"]:
        print("1.106.6\n  tailscale commit: standin\n  go version: go1.24")
        return
    if args[:1] == ["status"]:
        print(status_json(s))
        return
    if args[:1] == ["up"]:
        if s.get("denied"):
            print("Access denied: prefs write access denied\n\nUse 'sudo tailscale up'.\nTo not require root, use 'sudo tailscale set --operator=$USER' once.", file=sys.stderr)
            sys.exit(1)
        if s.get("backend") == "Running":
            print(json.dumps({"BackendState": "Running"}, indent="\t"))
            return
        url = f"https://{s.get('auth_host', 'login.tailscale.com')}/a/1a2b3c4d5e6f"
        print(json.dumps({"AuthURL": url, "BackendState": "NeedsLogin"}, indent="\t"), flush=True)
        t0 = time.time()
        while True:
            s = load(state)
            if s.get("login_after") is not None and time.time() - t0 >= s["login_after"]:
                s["backend"] = "Running"
                save(state, s)
            if s.get("backend") == "Running":
                print(json.dumps({"BackendState": "Running"}, indent="\t"), flush=True)
                return
            if time.time() - t0 > 30:
                print("timeout waiting for Tailscale service to enter a Running state", file=sys.stderr)
                sys.exit(1)
            time.sleep(0.1)
    if args[:2] == ["serve", "status"]:
        print(json.dumps(s.get("serve") or {}, indent="\t"))
        return
    if args[:1] == ["serve"]:
        target = args[-1]
        if not s.get("https"):
            print("Serve is not enabled on your tailnet.\nTo enable, visit:\n\n         https://login.tailscale.com/f/serve?node=nStandin\n", flush=True)
            t0 = time.time()
            while True:
                s = load(state)
                if s.get("https_after") is not None and time.time() - t0 >= s["https_after"]:
                    s["https"] = True
                    save(state, s)
                if s.get("https"):
                    print("Success.", flush=True)
                    break
                if time.time() - t0 > 30:
                    sys.exit(1)
                time.sleep(0.1)
        if s.get("serve_fails"):
            print("Another client is changing the serve config; please try again.", file=sys.stderr)
            sys.exit(1)
        s["serve"] = {"TCP": {"443": {"HTTPS": True}}, "Web": {f"{DNS}:443": {"Handlers": {"/": {"Proxy": target}}}}}
        save(state, s)
        print(f"Available within your tailnet:\n\nhttps://{DNS}/\n|-- proxy {target}\n\nServe started and running in the background.")
        return
    print("unknown command", file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    main()
