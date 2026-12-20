"""eval/redesign_build/mock_plus.py with what the live cards need (2026-12-18): a session at a permission prompt, a
question from a session, a yes-or-no question on the board, a usage line in the feed, the provider and the focus in
/phone/status, and POST /phone/reply and /phone/session/answer (recorded, nothing real). Made-up projects only. Never
touches Luke (8750/8751/8755).

    python mock_cards.py --port 8766 --code 123456
"""
import json
import os
import sys
import time
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "redesign_build"))
import mock_plus as MP  # noqa: E402

M = MP.M
LONG = ('git commit -q -m "Merge the phone apps\' look into one branch" && git log --oneline -3 '
        '&& for w in agent-a agent-b; do git worktree remove --force $w; done')
PERM = {"kind": "permission", "title": "Bash command", "question": "", "command": LONG, "detail": [], "sig": "s_hp_1", "sure": True,
        "options": [{"n": 1, "label": "Yes"}, {"n": 2, "label": "Yes, and don't ask again for git commit commands"},
                    {"n": 3, "label": "No, and tell Claude what to do differently"}]}
MP.SESSIONS.insert(0, {"id": "h_hp", "name": "Heron Pass", "folder": "Heron Pass", "state": "prompt", "hosted": True, "since_s": 60,
                       "prompt": PERM, "project_id": "f6a7b8c9", "questions": []})
CALLS = []


class H(MP.H):
    def do_GET(self):
        if urlparse(self.path).path == "/phone/status":
            if not self._gate():
                return
            if not self._auth():
                return self._out(401, {"error": "unpaired"})
            return self._out(200, {"away": {"on": True, "stay_awake": False}, "power": {"awake": True, "why": "a session is working"},
                                   "wol": [], "pc": "HERON-PC",
                                   "provider": {"id": "claude_code", "label": "Claude (your account)", "name": "Claude", "model": "Sonnet",
                                                "via": "via Claude", "leaves_pc": True},
                                   "focus": {"project_id": "a1b2c3d4", "name": "Kestrel Forge"}})
        return super().do_GET()

    def do_POST(self):
        p = urlparse(self.path).path
        if p in ("/phone/reply", "/phone/session/answer"):
            if not self._gate():
                return
            if not self._auth():
                return self._out(401, {"error": "unpaired"})
            d = self._json_body() or {}
            CALLS.append((p, d))
            print("CALL", p, json.dumps(d), flush=True)
            if p == "/phone/reply":
                return self._out(200, {"ok": True, "text": "Done. I've passed that along."})
            s = next((s for s in MP.SESSIONS if s["id"] == d.get("id")), None)
            if s and s.get("prompt") and s["prompt"]["sig"] == d.get("sig"):
                s["state"], s["prompt"] = "working", None
                return self._out(200, {"ok": True, "name": s["name"], "cleared": True, "chose": "Yes"})
            return self._out(409, {"error": "changed", "message": "The question on its screen has changed. Look again."})
        return super().do_POST()


def main():
    MP.H = H
    M.H = H
    old_main = MP.main
    # the feed: a usage line (a card), an old line (behind Show earlier), a long "sent" line (one line with More)
    add = M.add_feed
    add({"kind": "event", "event": "limit", "name": "Heron Yard", "text": "You've used 90% of your weekly limit · resets Mon 9:00"})
    old = add({"kind": "you", "text": "An old question from two days ago", "via": "pc"})
    if isinstance(old, dict):
        old["t"] = time.time() - 2 * 86400
    add({"kind": "event", "event": "sent", "name": "Heron Pass", "text": "Sent to Heron Pass: " + LONG})
    add({"kind": "you", "text": "Tell Heron Pass to merge", "via": "phone"})
    old_main()


if __name__ == "__main__":
    main()
