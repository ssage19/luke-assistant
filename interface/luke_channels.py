"""Messages into Claude Code sessions, for luke_server.py: the channels that sessions started with Luke's
channel poll (channel/luke_channel.mjs), the sessions in Luke's own window (luke_term), and handing one of them the
user's words.

Moved out of luke_server.py on 2026-12-17 without change; luke_server re-exports every name here."""
import os
import re
import threading
import time
import uuid
from pathlib import Path

import luke_sessions
import luke_term
import luke_timeline


# ---------------------------------------------------------------- messages into Claude Code sessions
# A session started with Luke's channel (channel/claude_luke.ps1) runs channel/luke_channel.mjs, which keeps a
# request open here and is handed any message addressed to its folder. Only sessions that are connected right now
# can be reached, and a message is reported as sent only once the session's channel has actually collected it.
_CH = {}                           # channel id -> {cwd, name, pid, seen, since, queue}
_CH_COND = threading.Condition()
_CH_ACKED = set()                  # ids of messages a channel has confirmed handing to its session
CH_LIVE_S = 50                     # a channel that has not asked for this long is gone


def _norm(text):
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def _mentions(text, name):
    """Is `name` said in `text` as whole words ("yarrow panel" for Yarrow-Panel), not as letters inside other words?"""
    want = _norm(name)
    words = [w for w in re.split(r"[^a-z0-9]+", str(text).lower()) if w]
    for i in range(len(words)):
        got = ""
        for w in words[i:i + 6]:
            got += w
            if got == want:
                return bool(want)
            if not want.startswith(got):
                break
    return False


def _same_folder(a, b):
    return bool(a and b) and os.path.normcase(os.path.normpath(str(a))) == os.path.normcase(os.path.normpath(str(b)))


# The key on /channel/poll (2026-12-19), as on /session_event: written at start into channel/luke_channel.key, private
# to this user; luke_channel.mjs reads it beside itself and sends it as X-Luke-Key. Without a key in force every poll
# is refused, so no other program (or web page) can take a session's messages or confirm them as delivered.
_CHAN_KEY = {"v": ""}
CHAN_KEY_FILE = Path(__file__).resolve().parent / "channel" / "luke_channel.key"


def make_channel_key(path=None):
    """Read the key, or make one. -> True when a key is in force (luke_events.make_key does the same for the hooks)."""
    import luke_events
    _CHAN_KEY["v"] = luke_events.private_key(path or CHAN_KEY_FILE, "channel")
    return bool(_CHAN_KEY["v"])


def channel_key_ok(given):
    import hmac
    return bool(_CHAN_KEY["v"]) and hmac.compare_digest(str(given or ""), _CHAN_KEY["v"])


def channel_poll(cid, cwd, pid, acks=(), alive=lambda: True, tag=""):
    """Called by a session's channel program. Waits up to 25 s for a message, then returns what there is.

    `acks` are ids of earlier messages it has handed to its session. `alive` says whether the program is still
    on the other end of this request; when it is not (the session closed), the channel is forgotten at once.
    """
    with _CH_COND:
        if acks:
            _CH_ACKED.update(acks)
            if len(_CH_ACKED) > 500:
                _CH_ACKED.clear(); _CH_ACKED.update(acks)
            _CH_COND.notify_all()
        ch = _CH.get(cid)
        if ch is None:
            ch = _CH[cid] = {"cwd": cwd, "name": Path(cwd).name or cwd, "pid": pid, "since": time.time(), "queue": [],
                             "tag": tag if re.match(r"^[0-9a-f]{8,32}$", str(tag or "")) else ""}
            print(f"channel: {ch['name']} connected")
        ch["seen"] = time.time()
        end = time.time() + 25
        while not ch["queue"] and time.time() < end:
            if not alive():
                if _CH.pop(cid, None):
                    print(f"channel: {ch['name']} disconnected")
                return None
            ch["seen"] = time.time()
            _CH_COND.wait(min(1, max(0.05, end - time.time())))
        if not alive():
            _CH.pop(cid, None)
            return None
        msgs, ch["queue"] = ch["queue"], []
        ch["seen"] = time.time()
        return {"messages": msgs}


def channels_live():
    now = time.time()
    with _CH_COND:
        for cid in [c for c, ch in _CH.items() if now - ch["seen"] > CH_LIVE_S]:
            print(f"channel: {_CH[cid]['name']} disconnected")
            del _CH[cid]
        out = [{"id": cid, "name": ch["name"], "cwd": ch["cwd"], "connected_s": round(now - ch["since"]),
                "pid": ch.get("pid") or "", "tag": ch.get("tag") or ""}
               for cid, ch in sorted(_CH.items(), key=lambda kv: -kv[1]["since"])]
    if out:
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


def session_send(to, text):
    """Give `text` to the session called `to` (a channel id, or a project name). Returns (ok, detail)."""
    text = str(text or "").strip()[:2000]
    if not text:
        return False, "there is nothing to send"
    live = channels_live()
    hit = next((c for c in live if c["id"] == to), None)
    if not hit:
        named = [c for c in live if _norm(c["name"]) == _norm(to)]
        if len(named) > 1:                    # two sessions share that name: never choose between them
            return False, "more than one linked session has that name"
        hit = named[0] if named else None
    if not hit:
        return False, "that session is not connected to me"
    if hit.get("hosted"):                     # a session in Luke's own window: typed into its input box
        ok, why = luke_term.send_text(hit.get("term"), text)
        if not ok:
            return False, why or "it did not take the message"
        print(f"session: typed into {hit['name']} ({len(text)} characters)")
        return True, hit["name"]
    mid = uuid.uuid4().hex[:8]
    with _CH_COND:
        ch = _CH.get(hit["id"])
        if ch is None:
            return False, "that session is not connected to me"
        ch["queue"].append({"id": mid, "text": text, "t": round(time.time())})
        _CH_COND.notify_all()
        end = time.time() + 8
        while mid not in _CH_ACKED and time.time() < end:
            _CH_COND.wait(max(0.05, end - time.time()))
        if mid not in _CH_ACKED:                               # never confirmed: take it back rather than leave it lying
            ch["queue"] = [m for m in ch["queue"] if m["id"] != mid]
            return False, "the session did not confirm it received the message"
    print(f"channel: sent to {hit['name']} ({len(text)} characters)")
    luke_timeline.add(hit.get("cwd") or "", "sent", "I passed in: “" + luke_timeline.clip(text, 90) + "”", hit["name"], dedupe=False)
    return True, hit["name"]
