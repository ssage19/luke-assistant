"""What the phone is told without asking, for luke_phone.py: push through Firebase Cloud Messaging (HTTP v1,
an RS256 token exchanged with Google's token address) and the watcher that sees what happened on the board (a question,
a permission wait, a run that finished, a prompt in Luke's window).

Moved out of luke_phone.py on 2026-12-17 without change; luke_phone re-exports every name here. Everything else it uses
it reads through P (the luke_phone module, set by it when it imports this one); `_post` too, so a stand-in put on
luke_phone is what the push code calls."""
import base64
import http.client
import json
import ssl
import threading
import time
import urllib.parse
from collections import deque
from urllib.parse import urlparse

P = None                                   # the luke_phone module (set by it when it imports this one)


# ------------------------------------------------------------------------------------------------ push (FCM HTTP v1)
FCM_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
TOKEN_HOSTS = ("oauth2.googleapis.com",)
_FCM = {"key": None, "mtime": None, "access": "", "exp": 0.0, "error": ""}
_PUSHQ = deque()
_PUSH_EV = threading.Event()
_RECENT_PUSH = deque(maxlen=40)          # (t, project name) of event pushes, so Luke's own line about it is not pushed again


def push_configured():
    return P.FCM_KEY.is_file()


def _fcm_key():
    try:
        mt = P.FCM_KEY.stat().st_mtime
    except OSError:
        _FCM["key"] = None
        return None
    if _FCM["key"] is None or _FCM["mtime"] != mt:
        try:
            k = json.loads(P.FCM_KEY.read_text(encoding="utf-8-sig"))
            need = ("client_email", "private_key", "project_id")
            if not all(isinstance(k.get(x), str) and k.get(x) for x in need):
                raise ValueError("missing fields")
            uri = k.get("token_uri") or "https://oauth2.googleapis.com/token"
            if urlparse(uri).scheme != "https" or urlparse(uri).hostname not in TOKEN_HOSTS:
                raise ValueError("unexpected token address")
            k["token_uri"] = uri
            _FCM.update(key=k, mtime=mt, access="", exp=0.0, error="")
        except (OSError, ValueError) as e:
            _FCM.update(key=None, mtime=mt, error=f"the service-account file could not be used ({e})")
            P.log("push: " + _FCM["error"])
            return None
    return _FCM["key"]


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=")


def _post(url, body, headers, timeout=15):
    u = urlparse(url)
    conn = http.client.HTTPSConnection(u.hostname, u.port or 443, timeout=timeout, context=ssl.create_default_context())
    try:
        conn.request("POST", u.path + (("?" + u.query) if u.query else ""), body=body, headers=headers)
        r = conn.getresponse()
        return r.status, r.read(65536)
    finally:
        conn.close()


def _access_token():
    k = _fcm_key()
    if not k:
        return ""
    if _FCM["access"] and time.time() < _FCM["exp"] - 120:
        return _FCM["access"]
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    now = int(time.time())
    head = _b64(json.dumps({"alg": "RS256", "typ": "JWT", **({"kid": k["private_key_id"]} if k.get("private_key_id") else {})}).encode())
    claims = _b64(json.dumps({"iss": k["client_email"], "scope": FCM_SCOPE, "aud": k["token_uri"], "iat": now, "exp": now + 3600}).encode())
    pkey = serialization.load_pem_private_key(k["private_key"].encode(), password=None)
    sig = _b64(pkey.sign(head + b"." + claims, padding.PKCS1v15(), hashes.SHA256()))
    form = urllib.parse.urlencode({"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                                   "assertion": (head + b"." + claims + b"." + sig).decode()})
    st, body = P._post(k["token_uri"], form, {"Content-Type": "application/x-www-form-urlencoded"})
    if st != 200:
        _FCM["error"] = f"Google refused the service account (status {st})"
        P.log("push: " + _FCM["error"])
        return ""
    d = json.loads(body)
    _FCM.update(access=d.get("access_token") or "", exp=time.time() + float(d.get("expires_in") or 3600), error="")
    return _FCM["access"]


def fcm_message(token, kind, it, content):
    """The HTTP v1 body. content 'full': the line is in it; 'ping': only kind and seq (the app fetches the feed)."""
    high = kind in ("needs_you", "permission", "reminder")
    if content == "ping":
        return {"message": {"token": token, "android": {"priority": "high" if high else "normal", "ttl": "3600s", "collapse_key": "luke"},
                            "data": {"kind": kind, "seq": str(it["seq"]), "ping": "1"}}}
    title = {"needs_you": f"{it.get('name')} needs you", "permission": f"{it.get('name')}: permission",
             "finished": f"{it.get('name')} has finished", "luke": "Luke", "reminder": "Reminder",
             "brief": "Your brief", "handoff": "Continue on your phone",
             "result": f"{it.get('name') or 'A job'}: result ready"}.get(kind, "Luke")
    data = {"kind": kind, "project_id": it.get("project_id") or "", "ask_id": it.get("ask_id") or "",
            "title": P._clean(title, 80), "body": P._clean(it.get("body") or it.get("text"), P.PUSH_BODY),
            "seq": str(it["seq"])}
    if kind == "reminder":                     # 1.3: Done / Snooze act on the task by its id
        data.update(task_id=str(it.get("task_id") or "")[:20], due=str(int(float(it.get("due") or 0))))
    if kind == "handoff":                      # 1.3: which session to open on the phone
        data.update(session_id=str(it.get("session_id") or "")[:80])
    if kind == "result":                       # 1.3: which workbench job (or scheduled run) it is
        data.update(job_id=str(it.get("job_id") or "")[:20], run_id=str(it.get("run_id") or "")[:20])
    return {"message": {"token": token, "android": {"priority": "high" if high else "normal", "ttl": "3600s",
                                                    "collapse_key": (it.get("project_id") or it.get("task_id") or kind)[:60]},
                        "data": data}}


def _queue_push(kind, it):
    try:                                   # the web app's subscriptions (Web Push, no Firebase needed): same events, same prefs
        import luke_webpush
        luke_webpush.queue(kind, it, P._DB["settings"].get("push_content") or "full")
    except Exception as e:  # noqa: BLE001
        P.log(f"webpush: not queued ({type(e).__name__})")
    with P._LOCK:
        targets = [(d["device_id"], d["fcm"]) for d in P._DB["devices"]
                   if d.get("fcm") and dict(P.PREFS_DEFAULT, **(d.get("prefs") or {})).get(kind)]
    if not targets or not push_configured():
        return
    content = P._DB["settings"].get("push_content") or "full"
    for did, tok in targets:
        P.note_told(did, [it])                 # an older app's reply from this notification answers what it says
        _PUSHQ.append((did, tok, kind, fcm_message(tok, kind, it, content), it.get("name") or ""))
    _PUSH_EV.set()


def _push_luke(it):
    low = it["text"].lower()
    if any(time.time() - t < 60 and n and n.lower() in low for t, n in list(_RECENT_PUSH)):
        return
    _queue_push("luke", it)


def _pusher():
    while True:
        _PUSH_EV.wait(30)
        _PUSH_EV.clear()
        while _PUSHQ:
            did, tok, kind, body, name = _PUSHQ.popleft()
            try:
                access = _access_token()
                if not access:
                    continue
                k = _FCM["key"]
                st, resp = P._post(f"https://fcm.googleapis.com/v1/projects/{urllib.parse.quote(k['project_id'], safe='')}/messages:send",
                                 json.dumps(body).encode(), {"Authorization": "Bearer " + access, "Content-Type": "application/json"})
                status = ""
                if st != 200:
                    try:
                        err = json.loads(resp).get("error") or {}
                        status = err.get("status") or ""
                        for det in err.get("details") or []:
                            status = det.get("errorCode") or status
                    except ValueError:
                        pass
                P.log(f"{did} push {kind} {name!r}: {st} {status} (token …{tok[-6:]})")
                if st == 401:
                    _FCM["access"] = ""
                if status in ("UNREGISTERED", "NOT_FOUND") or st == 404:
                    with P._LOCK:
                        for d in P._DB["devices"]:
                            if d["device_id"] == did and d.get("fcm") == tok:
                                d["fcm"] = ""
                        P._save()
                    P.log(f"{did} push token cleared ({status or st})")
            except Exception as e:  # noqa: BLE001
                P.log(f"{did} push {kind} failed: {type(e).__name__}")


# ------------------------------------------------------------------------------------------------ what happened on the board
def board_events(rows, first=False, now=None, hosted=None):
    """Turn board rows into once-only events. -> list of (kind, feed item fields). Marks what was seen in _DB['told'].
    hosted: the folders of sessions open in Luke's window (their prompts can be answered from the phone's Sessions;
    a session in a window of its own only at the PC). None: looked up now."""
    now = now or time.time()
    out = []
    if hosted is None and any(p.get("wait") == "permission" and p.get("wait_sure") for p in rows):
        hosted = [c.get("cwd") for c in P._channels() if c.get("hosted")]
    for p in rows:
        name, pid = p.get("name") or "", p.get("id") or ""
        ev = None
        if p.get("wait") == "permission" and p.get("wait_sure"):
            key, age = f"perm:{pid}:{p.get('ask_id')}", p.get("wait_s") or 0
            wants = f" ({p['wants']})" if p.get("wants") else ""
            mine = p.get("folder") and any(f and P._same(f, p.get("folder")) for f in hosted or [])
            where = "You can allow it in Sessions or at the PC." if mine else "Allow it at the PC."
            ev = ("permission", key, age, {"event": "permission", "text": f"{name} is waiting for permission{wants}. {where}",
                                            "body": f"Waiting for permission{wants}. {where}"})
        elif p.get("wait") == "window":
            key, age = f"win:{pid}:{p.get('ask_id')}", p.get("wait_s") or 0
            ev = ("needs_you", key, age, {"event": "needs_you", "text": f"{name} is asking you something in its window.",
                                           "body": "It is asking you something in its window on the PC."})
        elif p.get("state") == "needs_you" and p.get("ask_id") and not p.get("wait"):
            qs = p.get("questions") or []
            key, age = f"ny:{pid}:{p['ask_id']}", p.get("age_s") or 0
            if len(qs) > 1:
                line = f"{name} has {len(qs)} questions for you. The first: “{qs[0]}”"
            elif qs:
                line = f"{name} has a question: “{qs[0]}”"
            else:
                line = f"{name} needs you."
            ev = ("needs_you", key, age, {"event": "needs_you", "text": line, "body": qs[0] if qs else "It needs you.", "ask_id": p["ask_id"]})
        elif isinstance(p.get("finished"), dict) and p["finished"].get("id") and (p["finished"].get("ran_s") or 0) >= P.FINISH_MIN_S:
            f = p["finished"]
            key, age = f"fin:{f['id']}", f.get("age_s") or 0
            ev = ("finished", key, age, {"event": "finished", "text": f"{name} has finished.", "body": "It has finished."})
        elif p.get("state") == "stalled" and p.get("stopped_by"):
            key, age = f"st:{pid}:{p['stopped_by']}", p.get("age_s") or 0
            limit = "limit" in str(p.get("stopped_by")).lower() or "usage limit" in str(p.get("standing") or "").lower()
            ev = ("limit" if limit else "", key, age,
                  {"event": "limit" if limit else "stalled",
                   "text": f"{name} stopped at the usage limit: {p.get('standing') or 'it will carry on once you tell it to'}" if limit
                   else f"{name} has stopped: {p.get('standing') or 'an error'}",
                   "body": p.get("standing") or "Stopped by the usage limit."})
        if not ev:
            continue
        ev[3].setdefault("name", name)
        ev[3].setdefault("project_id", pid)
        kind, key, age, fields = ev
        with P._LOCK:
            if key in P._DB["told"]:
                continue
            P._DB["told"][key] = now
        if first and age > P.OLD_AT_START.get(kind or "finished", 900):
            continue                                       # already old when Luke first looked: kept quiet, as the page does
        out.append((kind, dict(fields, project_id=pid, name=name)))
    return out


def _watch():
    import luke_events
    import luke_term
    first, last, last_scan = True, None, 0.0
    while True:
        time.sleep(1.0)
        try:
            with P._LOCK:
                if P._DIRTY["pending"] and time.time() - P._DIRTY["t"] > 60:
                    P._save()
                have = bool(P._DB["devices"])
            if not have:
                first = True
                continue
            mark = (luke_events._SEQ.get("n"), luke_term._STATE.get("seq"))
            if mark == last and time.time() - last_scan < 8:
                continue
            last, last_scan = mark, time.time()
            rows = P._board_raw(1.0)
            first_was = first
            evs = board_events(rows, first)      # looks up which folders are open in Luke's window only when it needs to
            if first or evs:
                P._save()
            first = False
            for kind, fields in evs:
                it = P.add_feed(dict(fields, kind="event"))
                if it and kind:
                    _RECENT_PUSH.append((time.time(), fields.get("name") or ""))
                    _queue_push(kind, dict(it, body=fields.get("body")))
            _scan_hosted(first_scan=first_was)
        except Exception as e:  # noqa: BLE001
            P.log(f"watch: {type(e).__name__}: {str(e)[:120]}")
            time.sleep(5)


def _short(t, n):
    """t in at most n characters, with "…" where it was cut."""
    t = P._clean(t, 4000)
    return t if len(t) <= n else t[:n - 1].rstrip() + "…"


def _announce_prompt(c, pr, row=None):
    """A prompt on the screen of one of Luke's sessions, as one feed event (once per prompt): what the phone's
    notification shows and answers in place (session id, sig, the first options)."""
    if not pr or not pr.get("sure"):
        return None
    key = f"ask:{c.get('term')}:{pr.get('sig')}"
    with P._LOCK:
        if key in P._DB["told"]:
            return None
        P._DB["told"][key] = time.time()
    row = row or P._row_for_folder(c.get("cwd")) or {}
    name = row.get("name") or c.get("name") or ""
    q = str(pr.get("question") or "").split("\n")[0]
    cut = False
    if pr.get("kind") == "ask":
        text = f"{name} is asking: {_short(q, 240)}"
    else:
        what = pr.get("command") or pr.get("title") or q or "one of Claude Code's prompts"
        text = f"{name} is waiting for your answer: {_short(what, 200)}"
        cut = bool(pr.get("cut")) or text.endswith("…")
    opts = [{"n": o["n"], "label": P._clean(o.get("label") or o.get("text"), 40)} for o in pr.get("options") or []
            if not o.get("chat") and not o.get("free")][:3]
    if cut:                                                 # only the start of the command is in this line: no Allow under it (1.3.1)
        opts = []
    free = next((o["n"] for o in pr.get("options") or [] if o.get("free")), 0)
    it = P.add_feed({"kind": "event", "event": "asking", "project_id": row.get("id") or "", "name": name, "text": text,
                   "session_id": c["id"], "sig": pr.get("sig"), "options": opts, "free": free, "cut": cut or None,
                   "prompt_kind": pr.get("kind") or ""}, phone=True)
    if it:
        _RECENT_PUSH.append((time.time(), name))
        _queue_push("needs_you", dict(it, body=text))
    return it


def _scan_hosted(first_scan=False):
    """Prompts on Luke's sessions (read with this server's luke_screen) and Claude Code's own usage-limit line."""
    for c in P._channels():
        if not c.get("hosted"):
            continue
        st, pr = P._hosted_now(c)
        if st == "prompt" and pr:
            if first_scan:                                      # already up when Luke started: noted, not announced
                with P._LOCK:
                    P._DB["told"].setdefault(f"ask:{c.get('term')}:{pr.get('sig')}", time.time())
            else:
                _announce_prompt(c, pr)
        try:
            import luke_term
            u = (luke_term.row(c.get("term")) or {}).get("usage")
        except Exception:  # noqa: BLE001
            u = None
        if isinstance(u, dict) and u.get("kind") == "hit":
            key = f"use:{u.get('line')}"      # the limit is the account's: one line, however many sessions show it (2026-12-18)
            with P._LOCK:
                if key in P._DB["told"]:
                    continue
                P._DB["told"][key] = time.time()
            row = P._row_for_folder(c.get("cwd")) or {}
            it = P.add_feed({"kind": "event", "event": "limit", "project_id": row.get("id") or "", "name": row.get("name") or c.get("name"),
                           "session_id": c["id"], "text": f"{row.get('name') or c.get('name')} stopped at the usage limit: {u.get('line')}"},
                          phone=True)
            if it:
                _queue_push("needs_you", dict(it, body=u.get("line")))
