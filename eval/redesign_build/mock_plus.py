"""android/mock/mock_phone.py plus the routes the redesign screenshots need (sessions, one session at a prompt, inbox,
status, projects, digest). Made-up projects only. Never touches Luke (8750/8751/8755).

    python mock_plus.py --port 8766 --code 123456
"""
import os
import sys
import time
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "android", "mock"))
import mock_phone as M  # noqa: E402

PROMPT = {
    "kind": "ask", "title": "Release plan", "sig": "s_kf_1", "sure": True,
    "question": "Kestrel Forge is ready to tag v2.4. Which channel should the build go to first?",
    "options": [
        {"n": 1, "label": "Beta testers", "desc": "Twenty people, feedback in two days.", "selected": True},
        {"n": 2, "label": "Everyone", "desc": "Publish to the public store now."},
        {"n": 3, "label": "Type something.", "free": True},
        {"n": 4, "label": "Chat about this", "chat": True},
    ],
}
SESSIONS = [
    {"id": "h_kf", "name": "Kestrel Forge", "folder": "Kestrel Forge", "state": "prompt", "hosted": True, "since_s": 300,
     "prompt": PROMPT, "project_id": "a1b2c3d4", "questions": []},
    {"id": "h_hy", "name": "Heron Yard", "folder": "Heron Yard", "state": "working", "hosted": True, "since_s": 1200,
     "project_id": "d4e5f6a7", "questions": []},
    {"id": "w_wl", "name": "Wren Ledger", "folder": "Wren Ledger", "state": "input", "hosted": False, "since_s": 4000,
     "project_id": "e5f6a7b8", "questions": []},
]
MSGS = [
    {"role": "user", "text": "Get the release ready and tell me before you tag it."},
    {"role": "assistant", "text": "The build passes on all three targets. I updated the changelog and bumped the version:\n\n"
                                  "```\nversion = \"2.4.0\"\n```\n\nBefore I tag it, **one question** about where it goes first."},
]


class H(M.H):
    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path in ("/phone/sessions", "/phone/session", "/phone/inbox", "/phone/status", "/phone/projects", "/phone/digest"):
            if not self._gate():
                return
            self._dev = self._auth()
            if not self._dev:
                return self._out(401, {"error": "unpaired"})
            if u.path == "/phone/sessions":
                return self._out(200, {"sessions": SESSIONS})
            if u.path == "/phone/session":
                sid = (q.get("id") or [""])[0]
                s = next((s for s in SESSIONS if s["id"] == sid), SESSIONS[0])
                return self._out(200, {"id": s["id"], "name": s["name"], "folder": s["folder"], "state": s["state"],
                                       "prompt": s.get("prompt"), "questions": [], "messages": MSGS if s["id"] == "h_kf" else MSGS[:1]})
            if u.path == "/phone/inbox":
                return self._out(200, {"items": [{"kind": "prompt", "session_id": "h_kf", "project_id": "a1b2c3d4",
                                                  "name": "Kestrel Forge", "prompt": PROMPT, "age_s": 300}]})
            if u.path == "/phone/status":
                return self._out(200, {"away": {"on": False, "stay_awake": False}, "power": {"awake": False, "why": ""},
                                       "wol": [{"adapter": "Ethernet", "mac": "00:11:22:33:44:55", "broadcast": "192.168.1.255", "wifi": False}]})
            if u.path == "/phone/projects":
                return self._out(200, {"projects": [
                    {"key": "k1", "name": "Kestrel Forge", "project_id": "a1b2c3d4", "preset": {"model": "sonnet", "effort": "medium"}},
                    {"key": "k2", "name": "Heron Yard", "project_id": "d4e5f6a7", "preset": {}},
                    {"key": "k3", "name": "Wren Ledger", "project_id": "e5f6a7b8", "preset": {"model": "haiku"}}],
                    "models": ["haiku", "sonnet", "opus"], "efforts": ["low", "medium", "high", "xhigh"], "modes": ["default", "auto", "plan"]})
            if u.path == "/phone/digest":
                return self._out(200, {"since": time.time() - 7200, "now": time.time(), "projects": []})
        return super().do_GET()


def main():
    # rename the stand-in projects to the made-up names used in the docs
    names = {"Yarrow Panel": "Kestrel Forge", "OspreyBayModels": "Heron Yard", "The Anchored": "Osprey Mill",
             "Night Desk": "Heron Pass", "Parts Ledger": "Wren Ledger"}
    for p in M.PROJECTS:
        p["name"] = p["folder"] = names.get(p["name"], p["name"])
    add = M.add_feed

    def renamed(item):
        for k in ("text", "name"):
            if isinstance(item.get(k), str):
                for a, b in names.items():
                    item[k] = item[k].replace(a, b)
        return add(item)
    M.add_feed = renamed
    M.H = H
    M.main()


if __name__ == "__main__":
    main()
