"""Patch luke_server.py for sessions inside Luke's window (luke_term.py / luke_host.py). Run once; refuses to run twice."""
import sys
from pathlib import Path

P = Path(r"D:\LUKE\interface\luke_server.py")
s = P.read_text(encoding="utf-8")
if "import luke_term" in s:
    sys.exit("already patched")


def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        sys.exit(f"expected {count} of {old[:70]!r}, found {n}")
    s = s.replace(old, new)


rep("import luke_sessions\n", "import luke_sessions\nimport luke_term          # sessions inside Luke's window (the session host, luke_host.py)\n")

rep('CONFIG["channelEnter"] = 1 if CHANNEL_ENTER else 0\n',
    'CONFIG["channelEnter"] = 1 if CHANNEL_ENTER else 0\n'
    '# Sessions Luke opens run in his own window (luke_host.py owns their terminals) unless LUKE_NO_HOST=1 or pywinpty is\n'
    '# missing; then the old way (a terminal window with his channel) is used.\n'
    'CONFIG["sessionsHosted"] = 1 if luke_term.host_available() else 0\n')

# /stats carries the host's sequence number, so the page reads /term/state only when something changed
rep('"talk": talk_state(), "events": events_state()}',
    '"talk": talk_state(), "events": events_state(), "term": luke_term.stats_part()}')

# hosted sessions are linked sessions for the rest of Luke
rep('''    if out:
        try:                                  # which conversation each linked window has open (Claude Code's own list)
            rows = luke_sessions.live()
            for c in out:
                c["session"] = luke_sessions.session_of_pid(c["pid"], rows or [])
        except Exception:  # noqa: BLE001
            pass
    return out
''', '''    if out:
        try:                                  # which conversation each linked window has open (Claude Code's own list)
            rows = luke_sessions.live()
            for c in out:
                c["session"] = luke_sessions.session_of_pid(c["pid"], rows or [])
        except Exception:  # noqa: BLE001
            pass
    try:                                      # sessions in Luke's own window: he types into them directly
        out += luke_term.channels()
    except Exception:  # noqa: BLE001
        pass
    return out
''')

rep('''    if not hit:
        return False, "that session is not connected to me"
    mid = uuid.uuid4().hex[:8]''', '''    if not hit:
        return False, "that session is not connected to me"
    if hit.get("hosted"):                     # a session in Luke's own window: typed into its input box
        ok, why = luke_term.send_text(hit.get("term"), text)
        if not ok:
            return False, why or "it did not take the message"
        print(f"session: typed into {hit['name']} ({len(text)} characters)")
        return True, hit["name"]
    mid = uuid.uuid4().hex[:8]''')

# /session_start opens in Luke's window when the host can be used
rep('''    if p["mode"] == "linked" or going or detail.get("needs_ok"):
        return True, detail
    env = {k: v for k, v in os.environ.items() if k.upper() not in INHERITED_FROM_CLAUDE}''',
    '''    if p["mode"] == "linked" or going or detail.get("needs_ok"):
        return True, detail
    if CONFIG.get("sessionsHosted"):
        # In Luke's own window (the session host): no terminal window, no channel, no warning to press Enter at.
        res = luke_term.open_session(str(pth), p["session"] if p["mode"] in ("resume", "fork") else "", p["mode"] == "new",
                                     p["mode"] == "fork" and fork_ok)
        if res.get("ok") and res.get("id"):
            with _STARTS_LOCK:
                now = time.time()
                for k in [k for k, v in _STARTS.items() if now - v["t"] > STARTS_KEEP_S]:
                    del _STARTS[k]
                _STARTS[tag] = {"folder": str(pth), "name": detail["name"], "t": now, "mode": res.get("mode") or p["mode"],
                                "session": p["session"], "pid": res.get("pid") or 0, "exit": None, "created": None,
                                "enter": None, "screen": "", "host": res["id"]}
            return True, dict(detail, tag=tag, pid=res.get("pid") or 0, hosted=True, term=res["id"],
                              already=bool(res.get("already")))
        if res.get("needs_ok"):
            return True, dict(detail, needs_ok=True)
        print(f"session: Luke's session host could not open {pth} ({res.get('message')}); opening a window instead")
    env = {k: v for k, v in os.environ.items() if k.upper() not in INHERITED_FROM_CLAUDE}''')

rep('''    if not st:
        return {"known": False, "linked": None, "exited": None, "age_s": None}
    live = channels_live()''', '''    if not st:
        return {"known": False, "linked": None, "exited": None, "age_s": None}
    if st.get("host"):
        return _hosted_started(st)
    live = channels_live()''')

rep('''def session_exit(tag, code, secs):''', '''def _hosted_started(st):
    """session_started() for a session in Luke's own window: linked once its screen is at the input box (or working),
    waiting while one of Claude Code's own prompts is on screen, exited when it ended."""
    r = luke_term.row(st["host"])
    age = time.time() - st["t"]
    base = {"known": True, "age_s": round(age, 1), "mode": st["mode"], "name": st["name"], "session": st["session"],
            "auto_enter": False, "entered": None, "hosted": True, "term": st["host"]}
    if not r:
        gone = {"code": -1, "secs": round(age, 1), "closed": True} if age > 6 else None
        return dict(base, linked=None, exited=gone, waiting=False, screen="")
    if not r.get("alive"):
        return dict(base, linked=None, exited={"code": (r.get("exit") or {}).get("code"), "secs": round(age, 1)},
                    waiting=False, screen="")
    up = r.get("state") in ("input", "working")
    return dict(base, linked={"id": "host:" + r["id"], "name": r["name"], "cwd": r["folder"], "session": r.get("conv") or ""} if up else None,
                exited=None, waiting=r.get("state") == "prompt", screen="other" if r.get("state") == "prompt" else "")


def session_exit(tag, code, secs):''')

# routes
rep('''        if path == "/health": return self._send(200, b"ok", "text/plain")
''', '''        if path == "/health": return self._send(200, b"ok", "text/plain")
        if path.startswith("/term/"): return luke_term.handle_get(self, path, q)      # sessions inside Luke's window
''')
rep('''        if not self._local(): return self._send(403, b"forbidden", "text/plain")
        if ("POST", self.path.split("?", 1)[0]) in RELAYED: return relay_to_model(self, "POST")''',
    '''        if not self._local(): return self._send(403, b"forbidden", "text/plain")
        if self.path.split("?", 1)[0].startswith("/term/"): return luke_term.handle_post(self, self.path.split("?", 1)[0])
        if ("POST", self.path.split("?", 1)[0]) in RELAYED: return relay_to_model(self, "POST")''')

rep('''    srv = QuietServer(("127.0.0.1", PORT), Handler)''', '''    luke_term.SRV, luke_term.PORT = sys.modules[__name__], PORT
    luke_term.start_watch()                   # the session host's state, if it is running (it is started when needed)
    print("sessions in Luke's window: " + ("ready (session host on 127.0.0.1:%d)" % luke_term.HOST_PORT if CONFIG["sessionsHosted"] else "off"))
    srv = QuietServer(("127.0.0.1", PORT), Handler)''')

P.write_text(s, encoding="utf-8")
print("patched")
