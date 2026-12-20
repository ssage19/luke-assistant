"""eval/phonesimple_build/mock_simple.py plus the 1.2.0 routes for new projects (android/API.md, "New projects: browse
and New Folder"): GET /phone/folders and POST /phone/folder/new, following the contract (names and keys only, never a
path; two levels; the server's name rules; 409 for a bad or existing name). Made-up folders only, all in memory.
Never touches Luke (8750/8751/8755).

    python mock_newproj.py --port 8766 --code 123456

GET /mock/roots?on=0|1 (no auth, loopback only) empties or restores the places, for the "no place chosen" screen.
"""
import hashlib
import json
import os
import re
import sys
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "phonesimple_build"))
sys.path.insert(0, os.path.join(HERE, "..", "phoneux_build"))
import mock_cards as MC  # noqa: E402
import mock_simple as MS  # noqa: E402

ROOTS = [{"key": "r_proj", "name": "Projects", "path_hint": "D:\\…\\Projects"},
         {"key": "r_code", "name": "Code", "path_hint": "C:\\…\\code"}]
# place key -> {folder name: {"git": bool, "kids": {sub name: git}}}
TREE = {
    "r_proj": {"Experiments": {"git": False, "kids": {"Sound Sketch": True, "Old Ideas": False, "Tide Clock": True}},
               "Heron Yard": {"git": True, "kids": {}},
               "Kestrel Forge": {"git": True, "kids": {}},
               "Notes": {"git": False, "kids": {}},
               "Osprey Mill": {"git": True, "kids": {"firmware": True}}},
    "r_code": {"Wren Ledger": {"git": True, "kids": {}}, "Scratch": {"git": False, "kids": {"try-1": False}}},
}
STATE = {"roots": True}
NAME_BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f]')
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


def key(*parts):
    return "k_" + hashlib.sha1("/".join(parts).encode()).hexdigest()[:16]


def name_problem(name):                              # luke_newproj.name_problem, word for word
    n = (name or "").strip()
    if not n:
        return "Give the folder a name."
    if len(n) > 64:
        return "That name is too long (64 characters at most)."
    if NAME_BAD.search(n):
        return 'A folder name can\'t hold < > : " / \\ | ? * .'
    if n.startswith((".", "$", "~", "-")) or n.endswith((".", " ")):
        return "A folder name can't start with . $ ~ - or end with a dot or a space."
    if n.split(".")[0].lower() in RESERVED:
        return "Windows keeps that name for itself."
    return ""


def listing(root, path):
    roots = ROOTS if STATE["roots"] else []
    if not roots:
        return 200, {"roots": [], "root": "", "path": "", "here": "", "here_key": "", "entries": [], "can_create": False,
                     "message": "Choose where new projects go on the PC first: Settings › Phones › Where new projects go."}
    r = next((x for x in roots if x["key"] == root), None) if root else roots[0]
    if r is None:
        return 404, {"error": "not_found", "message": "That place is no longer one of your places for new projects."}
    top = TREE[r["key"]]
    if path:
        if path not in top or "/" in path or "\\" in path:
            return 404, {"error": "not_found", "message": "That folder isn't there any more."}
        entries = [{"name": n, "key": key(r["key"], path, n), "git": g, "kids": False} for n, g in sorted(top[path]["kids"].items(), key=lambda kv: kv[0].lower())]
        return 200, {"roots": roots, "root": r["key"], "path": path, "here": path, "here_key": key(r["key"], path),
                     "entries": entries, "can_create": True}
    entries = [{"name": n, "key": key(r["key"], n), "git": v["git"], "kids": bool(v["kids"])} for n, v in sorted(top.items(), key=lambda kv: kv[0].lower())]
    return 200, {"roots": roots, "root": r["key"], "path": "", "here": r["name"],
                 "here_key": key(r["key"]) if r["key"] == "r_proj" else "",        # "Code" stands in for a whole home
                 "entries": entries, "can_create": True}


def make(d):
    root, path, name, git = d.get("root", ""), d.get("path", ""), d.get("name", ""), d.get("git", True) is not False
    r = next((x for x in ROOTS if x["key"] == root), None) if STATE["roots"] else None
    if r is None:
        return 409, {"error": "refused", "message": "That place is no longer one of your places for new projects."}
    why = name_problem(name)
    if why:
        return 409, {"error": "refused", "message": why}
    n = name.strip()
    top = TREE[root]
    if path:
        if path not in top:
            return 409, {"error": "refused", "message": "That folder isn't there any more."}
        kids = top[path]["kids"]
        if n.lower() in (k.lower() for k in kids):
            return 409, {"error": "refused", "message": f"There is already a folder called {n} there."}
        kids[n] = git
        k = key(root, path, n)
    else:
        if n.lower() in (k.lower() for k in top):
            return 409, {"error": "refused", "message": f"There is already a folder called {n} there."}
        top[n] = {"git": git, "kids": {}}
        k = key(root, n)
    return 200, {"ok": True, "key": k, "name": n, "git": git, "note": ""}


class H(MC.H):
    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/mock/roots":
            STATE["roots"] = (q.get("on") or ["1"])[0] != "0"
            return self._out(200, {"roots": STATE["roots"]})
        if u.path == "/phone/folders":
            if not self._gate():
                return
            if not self._auth():
                return self._out(401, {"error": "unpaired"})
            code, body = listing((q.get("root") or [""])[0], (q.get("path") or [""])[0])
            print("FOLDERS", u.query, code, flush=True)
            return self._out(code, body)
        return super().do_GET()

    def do_POST(self):
        if urlparse(self.path).path == "/phone/folder/new":
            if not self._gate():
                return
            if not self._auth():
                return self._out(401, {"error": "unpaired"})
            d = self._json_body() or {}
            code, body = make(d)
            print("NEWFOLDER", json.dumps(d), code, flush=True)
            return self._out(code, body)
        return super().do_POST()


if __name__ == "__main__":
    MC.H = H                      # mock_cards.main installs its module's H into mock_plus and mock_phone
    if "--empty" in sys.argv:
        sys.argv.remove("--empty"); STATE["roots"] = False
    MS.main()
