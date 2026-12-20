"""Wires luke_remote / luke_power into luke_phone.py (2026-12-16, "remote access" items 1-10 + polish).
Applied in place; original: backups/luke_phone.py.before-remote.
    python patch_remote.py
"""
from pathlib import Path

DST = Path(r"D:\LUKE\interface\luke_phone.py")
raw = DST.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def rep(old, new):
    global s
    assert s.count(old) == 1, (old[:90], s.count(old))
    s = s.replace(old, new)


# ---- GET routes
rep('''        if path not in ("/phone/board", "/phone/feed", "/phone/turn", "/phone/speak", "/phone/prefs", "/phone/sessions", "/phone/session"):''',
    '''        if path not in ("/phone/board", "/phone/feed", "/phone/turn", "/phone/speak", "/phone/prefs", "/phone/sessions", "/phone/session",
                        "/phone/inbox", "/phone/changes", "/phone/diff", "/phone/digest", "/phone/projects", "/phone/status"):''')
rep('''            code, body = phone_session((q.get("id") or [""])[0][:80])
            return self._out(code, body)''',
    '''            try:
                n = max(10, min(200, int((q.get("n") or ["40"])[0])))
            except ValueError:
                n = 40
            code, body = phone_session((q.get("id") or [""])[0][:80], n)
            return self._out(code, body)
        import luke_remote
        one = lambda k: (q.get(k) or [""])[0]
        if path == "/phone/inbox":
            return self._out(200, {"items": luke_remote.inbox()})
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
        if path == "/phone/status":
            return self._out(200, luke_remote.status())''')
rep('''def phone_session(sid):''', '''def phone_session(sid, n=SESSION_MSGS):''')
rep('''    row["messages"] = _session_msgs(f) if f else []
    return 200, row''', '''    row["messages"] = _session_msgs(f, n) if f else []
    return 200, row''')

# ---- POST routes
rep('''                 "/phone/fcm_token", "/phone/prefs", "/phone/session/send", "/phone/session/answer")''',
    '''                 "/phone/fcm_token", "/phone/prefs", "/phone/session/send", "/phone/session/answer", "/phone/reply",
                 "/phone/session/interrupt", "/phone/session/end", "/phone/access", "/phone/new", "/phone/away", "/phone/session/upload")''')
rep('''        d = self._json_body()
        if d is None:
            return self._out(413, {"error": "too_large", "message": "Too long."})
        if path == "/phone/chat":''',
    '''        if path == "/phone/session/upload":
            import luke_remote
            if not rate_ok(did, "send", LIMITS["send"]):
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
        if path in ("/phone/reply", "/phone/session/interrupt", "/phone/session/end", "/phone/access", "/phone/new", "/phone/away"):
            import luke_remote
            if not rate_ok(did, "send", LIMITS["send"]):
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
            else:
                st = luke_remote.set_away(d.get("on") if isinstance(d.get("on"), bool) else None,
                                          d.get("stay_awake") if isinstance(d.get("stay_awake"), bool) else None)
                code, body = 200, dict(st, ok=True)
            return self._out(code, body)
        if path == "/phone/chat":''')

# ---- the page's routes (Luke's own window): the inbox, answering, a reply, away mode, stopping a session
rep('''    if path == "/phonelink/gist":''', '''    if path == "/phonelink/inbox":
        import luke_remote
        return luke_term._json(h, {"items": luke_remote.inbox(), "away": luke_remote.away_state()})
    if path == "/phonelink/gist":''')
rep('''    if path == "/phonelink/page":
        page_prefs(d)
        return luke_term._json(h, {"ok": True})''', '''    if path == "/phonelink/page":
        page_prefs(d)
        return luke_term._json(h, {"ok": True})
    if path in ("/phonelink/answer", "/phonelink/reply", "/phonelink/away", "/phonelink/interrupt"):
        import luke_remote
        pc = {"device_id": "pc"}
        if path == "/phonelink/answer":
            code, body = phone_session_answer(pc, d, watch=False)
        elif path == "/phonelink/reply":
            code, body = luke_remote.reply(pc, d)
        elif path == "/phonelink/away":
            code, body = 200, dict(luke_remote.set_away(d.get("on") if isinstance(d.get("on"), bool) else None,
                                                        d.get("stay_awake") if isinstance(d.get("stay_awake"), bool) else None,
                                                        who="PC"), ok=True)
        else:
            code, body = 200, {"ok": True, "text": luke_remote.interrupt_project(str(d.get("project") or "")[:120])}
        return luke_term._json(h, body, code)''')
rep('''def phone_session_answer(dev, d):''', '''def phone_session_answer(dev, d, watch=True):''')
rep('''    _watch_reply(did, row, c, "")                           # its next answer comes back to the phone as usual''',
    '''    if watch:
        _watch_reply(did, row, c, "")                       # its next answer comes back to the phone as usual''')

# ---- board events carry the project (for a notification's reply), and the usage limit is its own event
rep('''        if not ev:
            continue
        kind, key, age, fields = ev''', '''        if not ev:
            continue
        ev[3].setdefault("name", name)
        ev[3].setdefault("project_id", pid)
        kind, key, age, fields = ev''')
rep('''        elif p.get("state") == "stalled" and p.get("stopped_by"):
            key, age = f"st:{pid}:{p['stopped_by']}", p.get("age_s") or 0
            ev = ("", key, age, {"event": "stalled", "text": f"{name} has stopped: {p.get('standing') or 'an error'}"})''',
    '''        elif p.get("state") == "stalled" and p.get("stopped_by"):
            key, age = f"st:{pid}:{p['stopped_by']}", p.get("age_s") or 0
            limit = "limit" in str(p.get("stopped_by")).lower() or "usage limit" in str(p.get("standing") or "").lower()
            ev = ("limit" if limit else "", key, age,
                  {"event": "limit" if limit else "stalled",
                   "text": f"{name} stopped at the usage limit: {p.get('standing') or 'it will carry on once you tell it to'}" if limit
                   else f"{name} has stopped: {p.get('standing') or 'an error'}",
                   "body": p.get("standing") or "Stopped by the usage limit."})''')

# ---- the watcher: prompts on Luke's sessions and usage lines become events with what a notification needs
rep('''            for kind, fields in evs:
                it = add_feed(dict(fields, kind="event"))
                if it and kind:
                    _RECENT_PUSH.append((time.time(), fields.get("name") or ""))
                    _queue_push(kind, dict(it, body=fields.get("body")))''',
    '''            for kind, fields in evs:
                it = add_feed(dict(fields, kind="event"))
                if it and kind:
                    _RECENT_PUSH.append((time.time(), fields.get("name") or ""))
                    _queue_push(kind, dict(it, body=fields.get("body")))
            _scan_hosted(first_scan=first_was)''')
rep('''            rows = _board_raw(1.0)
            evs = board_events(rows, first)''', '''            rows = _board_raw(1.0)
            first_was = first
            evs = board_events(rows, first)''')
rep('''# ------------------------------------------------------------------------------------------------ the listener''',
    '''def _announce_prompt(c, pr, row=None):
    """A prompt on the screen of one of Luke's sessions, as one feed event (once per prompt): what the phone's
    notification shows and answers in place (session id, sig, the first options)."""
    if not pr or not pr.get("sure"):
        return None
    key = f"ask:{c.get('term')}:{pr.get('sig')}"
    with _LOCK:
        if key in _DB["told"]:
            return None
        _DB["told"][key] = time.time()
    row = row or _row_for_folder(c.get("cwd")) or {}
    name = row.get("name") or c.get("name") or ""
    q = str(pr.get("question") or "").split("\\n")[0]
    if pr.get("kind") == "ask":
        text = f"{name} is asking: {_clean(q, 240)}"
    else:
        what = pr.get("command") or pr.get("title") or q or "one of Claude Code's prompts"
        text = f"{name} is waiting for your answer: {_clean(what, 200)}"
    opts = [{"n": o["n"], "label": _clean(o.get("label") or o.get("text"), 40)} for o in pr.get("options") or []
            if not o.get("chat") and not o.get("free")][:3]
    free = next((o["n"] for o in pr.get("options") or [] if o.get("free")), 0)
    it = add_feed({"kind": "event", "event": "asking", "project_id": row.get("id") or "", "name": name, "text": text,
                   "session_id": c["id"], "sig": pr.get("sig"), "options": opts, "free": free,
                   "prompt_kind": pr.get("kind") or ""}, phone=True)
    if it:
        _RECENT_PUSH.append((time.time(), name))
        _queue_push("needs_you", dict(it, body=text))
    return it


def _scan_hosted(first_scan=False):
    """Prompts on Luke's sessions (read with this server's luke_screen) and Claude Code's own usage-limit line."""
    for c in _channels():
        if not c.get("hosted"):
            continue
        st, pr = _hosted_now(c)
        if st == "prompt" and pr:
            if first_scan:                                      # already up when Luke started: noted, not announced
                with _LOCK:
                    _DB["told"].setdefault(f"ask:{c.get('term')}:{pr.get('sig')}", time.time())
            else:
                _announce_prompt(c, pr)
        try:
            import luke_term
            u = (luke_term.row(c.get("term")) or {}).get("usage")
        except Exception:  # noqa: BLE001
            u = None
        if isinstance(u, dict) and u.get("kind") == "hit":
            key = f"use:{c.get('term')}:{u.get('line')}"
            with _LOCK:
                if key in _DB["told"]:
                    continue
                _DB["told"][key] = time.time()
            row = _row_for_folder(c.get("cwd")) or {}
            it = add_feed({"kind": "event", "event": "limit", "project_id": row.get("id") or "", "name": row.get("name") or c.get("name"),
                           "session_id": c["id"], "text": f"{row.get('name') or c.get('name')} stopped at the usage limit: {u.get('line')}"},
                          phone=True)
            if it:
                _queue_push("needs_you", dict(it, body=u.get("line")))


# ------------------------------------------------------------------------------------------------ the listener''')

# the answer watcher's own prompt notice uses the same once-only announcement
rep('''                if st == "prompt":
                    sig = pr.get("sig") or "?"
                    if told != sig:
                        told = sig''', '''                if st == "prompt":
                    sig = pr.get("sig") or "?"
                    if told != sig and pr.get("sure"):
                        told = sig
                        _announce_prompt({"id": "host:" + hid, "term": hid, "cwd": p.get("folder"), "name": name}, pr, p)
                        continue
                    if told != sig:
                        told = sig''')

# ---- "stop <project>" said to Luke on the phone
rep('''        other = [a for a in acts if a["verb"] not in ("tell", "answer", "reply") + OPEN_VERBS]''',
    '''        stops = [a for a in acts if a["verb"] == "interrupt" and a["args"]]
        other = [a for a in acts if a["verb"] not in ("tell", "answer", "reply", "interrupt") + OPEN_VERBS]''')
rep('''        if other:
            shown = (shown + "\\n" if shown else "") + "That has to be done at the PC."''',
    '''        if stops:
            import luke_remote
            shown = luke_remote.interrupt_project(stops[0]["args"][0])
            acted = True
        if other:
            shown = (shown + "\\n" if shown else "") + "That has to be done at the PC."''')
rep('''"the resume_session line. When they want something done in a project,''',
    '''"the resume_session line. To stop a project's session that is going the wrong way (\\"stop The Anchored\\"), write "
              "[[do: interrupt | project name]]. When they want something done in a project,''')

# ---- start the power keeper with the listener
rep('''    threading.Thread(target=_pusher, daemon=True, name="phone-push").start()''',
    '''    threading.Thread(target=_pusher, daemon=True, name="phone-push").start()
    try:
        import luke_power
        luke_power.start()
    except Exception as e:  # noqa: BLE001
        log(f"power: not started ({type(e).__name__})")''')

out = s.replace("\n", "\r\n") if crlf else s
DST.write_bytes(out.encode("utf-8"))
print("patched", DST)
