"""Makes a demo recording, docs\\demo.gif (and docs\\demo.mp4), of Luke's real page with made-up projects. The README no
longer embeds one (it shows docs/screenshots/, made by shoot_readme.py, which reuses this file's stand-in).

    python eval\\demo\\make_demo.py            (the system Python: it has Playwright; ffmpeg must be on PATH)
    python eval\\demo\\make_demo.py --shots    (also keeps a PNG of each scene in eval\\demo\\out)

The page is the built interface\\ui\\index.html, served by a small server of this script's own on a free port. Every
request the page makes is answered here with stand-in data (Playwright routes); the session terminals are a stand-in
WebSocket. Anything aimed at Luke's real ports (8750, 8751, 8755) or anywhere else is aborted, BroadcastChannel is
removed (an open Luke window is never told about this one), and spoken replies and the microphone are off.
The projects (Heron Yard, Kestrel Forge, Wren Mill, Osprey Bay, Larch Point) and everything said about them are made up.
"""
import json
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
UI = ROOT / "interface" / "ui"
OUT = HERE / "out"
DOCS = ROOT / "docs"
SHOTS = "--shots" in sys.argv
W, H = 1280, 720
REAL_PORTS = {8750, 8751, 8755, 8080}
unknown, blocked = set(), []


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


# ------------------------------------------------------------------ the stand-in model (streamed like the real relay)
REPLIES = [
    ("kestrel", "Kestrel Forge is working through its migration tests: 12 of 31 pass so far and nothing has failed. "
                "It is about to run the migrations against the test database."),
    ("heron", "[[do: tell | Heron Yard | Staging first. Run the smoke checks there, then wait for me before production.]]"),
]


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(UI), **k)

    def log_message(self, *a):
        pass

    def do_POST(self):
        if self.path.split("?")[0] != "/v1/chat/completions":
            self.send_error(404)
            return
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        msgs = body.get("messages") or []
        last = str(msgs[-1].get("content", "")) if msgs else ""
        said = last.split("[The user says:]")[-1].lower()
        reply = next((r for k, r in REPLIES if k in said), "Good afternoon, sir.")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        time.sleep(0.6)                                       # Claude thinking for a moment
        for piece in re.findall(r"\S+\s*", reply):
            self.wfile.write(("data: " + json.dumps({"choices": [{"delta": {"content": piece}}]}) + "\n\n").encode())
            self.wfile.flush()
            time.sleep(0.055)
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()


# ------------------------------------------------------------------ stand-in data
D = "D:\\Work\\"
FOLD = {n: D + n for n in ("Heron Yard", "Kestrel Forge", "Wren Mill", "Osprey Bay", "Larch Point")}
st = {"stats_seq": 0, "ev": 1, "term_seq": 1}

BOARD = {
    "heron": {"id": "p-heron", "name": "Heron Yard", "folder": FOLD["Heron Yard"], "sid": "3f2a91c4-0000-4000-8000-000000000001",
              "state": "needs_you", "age_s": 40, "live": True, "turn": "t1", "ask_id": "a1", "summarised": True,
              "purpose": "Booking site for a boat yard: static pages and deploy scripts.",
              "standing": "The build passes. It is waiting for your call before deploying.",
              "questions": ["Deploy to staging first, or straight to production?"]},
    "kestrel": {"id": "p-kestrel", "name": "Kestrel Forge", "folder": FOLD["Kestrel Forge"], "sid": "8b7c11d0-0000-4000-8000-000000000002",
                "state": "running", "age_s": 6, "live": True, "turn": "t1",
                "purpose": "Inventory API (FastAPI and Postgres).",
                "standing": "Adding migration tests for the stock tables; 12 of 31 pass so far."},
    "wren": {"id": "p-wren", "name": "Wren Mill", "folder": FOLD["Wren Mill"], "sid": "c0ffee00-0000-4000-8000-000000000003",
             "state": "done", "age_s": 1500, "turn": "t1",
             "purpose": "CSV importer for the mill's order history.",
             "standing": "Finished the importer; all 48 tests pass."},
    "osprey": {"id": "p-osprey", "name": "Osprey Bay", "folder": FOLD["Osprey Bay"], "sid": "0a5b3e77-0000-4000-8000-000000000004",
               "state": "idle", "age_s": 9000, "turn": "t1",
               "purpose": "Rewrite of the documentation site.",
               "standing": "Outline agreed; paused before the first chapter."},
}
ORDER = ["heron", "kestrel", "wren", "osprey"]

TERM = {
    "kf": {"id": "kf", "name": "Kestrel Forge", "folder": FOLD["Kestrel Forge"], "alive": True, "state": "working",
           "conv": BOARD["kestrel"]["sid"], "prompt": None},
    "hy": {"id": "hy", "name": "Heron Yard", "folder": FOLD["Heron Yard"], "alive": True, "state": "input",
           "conv": BOARD["heron"]["sid"], "prompt": None},
}
PERMISSION = {"kind": "permission", "sure": True, "sig": "s-kf-1", "title": "Bash command",
              "command": "alembic -x db=test upgrade head",
              "detail": ["Run the migrations against the test database"], "question": "Do you want to proceed?",
              "options": [{"n": 1, "text": "Yes"},
                          {"n": 2, "text": "Yes, and don't ask again for alembic commands in " + FOLD["Kestrel Forge"]},
                          {"n": 3, "text": "No, and tell Claude what to do differently (esc)"}]}

# ------------------------------------------------------------------ the stand-in terminal screens (ANSI)
E = "\x1b["
DIM, RST, BOLD, CY, GR, OR, MAG, GREY = E + "2m", E + "0m", E + "1m", E + "36m", E + "32m", E + "33m", E + "35m", E + "90m"


COLS = {"kf": 58, "hy": 58}                                 # set from each tab's own size when it attaches
CLEAR = "\x1b[?25l\x1b[2J\x1b[3J\x1b[H"                      # cursor hidden, screen and scrollback cleared


def wrap(text, width, hang=2, color=""):
    """Word-wraps one plain line to the terminal's width, as Claude Code does (continuations indented)."""
    lead = len(text) - len(text.lstrip(" "))
    out, line = [], " " * lead
    for w in text.split():
        if line.strip() and len(line) + 1 + len(w) > width:
            out.append(line)
            line = " " * (lead + hang) + w
        else:
            line = line + (" " if line.strip() else "") + w
    out.append(line)
    return [color + x + (RST if color else "") for x in out]


def tool(name, arg):
    return GR + "⏺" + RST + BOLD + " " + name + RST + "(" + arg + ")"


def result(text, w):
    lines = wrap(text, w - 5, hang=0)
    return [GREY + ("  ⎿  " if i == 0 else "     ") + x + RST for i, x in enumerate(lines)]


def box(w):
    return [GREY + "╭" + "─" * (w - 3) + "╮" + RST, GREY + "│ " + RST + ">" + " " * (w - 5) + GREY + "│" + RST,
            GREY + "╰" + "─" * (w - 3) + "╯" + RST]


def head(name):
    return [OR + "✻" + RST + BOLD + " Claude Code" + RST + GREY + "  ·  " + FOLD[name] + RST, ""]


def kf_lines(w):
    return head("Kestrel Forge") + \
        wrap("> Add migration tests for the stock tables and make them pass.", w) + [""] + \
        wrap("⏺ I'll cover each migration with a test, then run them against the test database.", w) + [""] + \
        [tool("Write", "tests/test_migrations.py")] + result("Wrote 142 lines to tests/test_migrations.py", w) + [""] + \
        [tool("Bash", "pytest tests/test_migrations.py -q")] + result("12 passed, 19 skipped (need the migrated schema)", w) + [""]


def screen_kf(phase):
    w = COLS["kf"]
    L = kf_lines(w)
    if phase == "working":
        L += [OR + "✶ Running migration tests… " + RST + GREY + "(38s · esc to interrupt)" + RST, ""] + box(w)
    elif phase == "prompt":
        L += wrap("⏺ The skipped tests need the schema, so the test database is migrated first.", w) + [""] + \
            [GREY + "╌" * (w - 1) + RST, BOLD + " Bash command" + RST, "",
             "   " + CY + "alembic -x db=test upgrade head" + RST] + \
            wrap("   Run the migrations against the test database", w, color=GREY) + ["", " Do you want to proceed?",
             CY + " ❯ 1. Yes" + RST] + \
            wrap("   2. Yes, and don't ask again for alembic commands in " + FOLD["Kestrel Forge"], w, hang=3) + \
            wrap("   3. No, and tell Claude what to do differently (esc)", w, hang=3) + ["",
             GREY + " Esc to cancel · Tab to add additional instructions" + RST]
    return CLEAR + "\r\n".join(L)


def screen_kf_after():
    w = COLS["kf"]
    L = kf_lines(w) + [tool("Bash", "alembic -x db=test upgrade head")] + \
        result("INFO Running upgrade -> 4c1e9a, stock tables", w) + \
        [GREY + "     " + x + RST for x in wrap("INFO Running upgrade 4c1e9a -> 7d02bb, reorder levels", w - 5, hang=0)] + [""] + \
        [tool("Bash", "pytest tests/test_migrations.py -q")] + result("31 passed in 4.82s", w) + [""] + \
        [OR + "✶ Checking the downgrade path… " + RST + GREY + "(esc to interrupt)" + RST, ""] + box(w)
    return CLEAR + "\r\n".join(L)


def screen_hy(phase):
    w = COLS["hy"]
    L = head("Heron Yard") + wrap("> Get the site ready to deploy.", w) + [""] + \
        [tool("Bash", "npm run build")] + result("Built 38 pages in 2.1s, 0 warnings", w) + [""] + \
        wrap("⏺ The build is clean and deploy.sh supports both targets. Deploy to staging first, or straight to production?", w) + [""]
    if phase == "input":
        return CLEAR + "\r\n".join(L + box(w))
    L += wrap("> Staging first. Run the smoke checks there, then wait for me before production.", w, color=GREY) + [""] + \
        [tool("Bash", "./deploy.sh staging")] + result("Uploaded 38 files to staging", w) + [""]
    if phase == "working":
        return CLEAR + "\r\n".join(L + [OR + "✶ Running smoke checks… " + RST + GREY + "(esc to interrupt)" + RST, ""] + box(w))
    L += [tool("Bash", "npm run smoke -- --target staging")] + result("14 of 14 checks passed", w) + [""] + \
        wrap("⏺ Staging is live and all 14 smoke checks passed. I'll wait for your go-ahead before deploying to production.", w) + [""]
    return CLEAR + "\r\n".join(L + box(w))


def snap(tid):
    t = TERM[tid]
    if tid == "kf":
        return screen_kf_after() if st.get("after_kf") else screen_kf(t["state"])
    return screen_hy(t.get("phase", "input"))


SOCKETS = {}                                                  # tab id -> the stand-in WebSocket of the page's terminal


def push(tid, text):
    w = SOCKETS.get(tid)
    if w:
        try:
            w.send(json.dumps({"t": "o", "d": text}))
        except Exception:  # noqa: BLE001
            pass


# ------------------------------------------------------------------ answers to the page's requests
def config():
    return {"name": "LUKE", "subtitle": "LOCAL UNIFIED KNOWLEDGE EXECUTIVE", "apiBase": "/v1", "model": "claude", "ctx": 200000,
            "mode": "claude", "voice": "", "systemPrompt": "You are Luke. (stand-in)", "params": {"max_tokens": 1024},
            "speech": {"length_scale": 1.0, "sentence_silence": 0.12},
            "thresholds": {"ram_elevated": 92, "ram_critical": 96, "vram_elevated": 98, "vram_critical": 100,
                           "cpu_elevated": 94, "cpu_critical": 99, "gputemp_elevated": 88, "gputemp_critical": 93},
            "statsIntervalMs": 1000, "sessionsIntervalMs": 5000, "wakeWord": "luke",
            "stt": {"local": False, "model": "", "models": [], "label": ""}, "tune": False, "integrations": {},
            "profile": {"file": "", "text": "", "address": ""}, "handsfree": 1, "channelEnter": 0, "sessionsHosted": 1,
            "modes": [], "claudeOnly": True,
            "claude": {"models": ["haiku", "sonnet", "opus"], "efforts": ["default", "low", "medium", "high"], "default": "sonnet"},
            "autolink": False, "autolinkProfiles": [], "talkKey": {"on": False}, "desktop": {}}


def stats():
    return {"cpu": 12, "ram": {"used_gb": 21.4, "total_gb": 64.0, "pct": 33},
            "gpu": {"name": "GPU", "util": 3, "vram_used": 1900, "vram_total": 16384, "vram_pct": 12, "temp": 46, "power": 18},
            "swap": {"used_gb": 0.4, "total_gb": 8.0}, "procs": 312, "disks": [{"drive": "C", "free_gb": 412}, {"drive": "D", "free_gb": 1210}],
            "uptime_s": 5 * 3600 + 1260, "state": "ok", "reasons": [], "recommend": {"voice": True, "defer": False},
            "model_up": True, "model": {"status": "ready", "mode": "claude", "label": "CLAUDE", "alias": "claude", "name": "Claude"},
            "psutil": True, "ui": 1, "wake": {"on": False, "available": False, "seq": 0, "error": "off in this demo"},
            "talk": {"seq": 0}, "events": {"seq": st["ev"], "received": 9, "hooks": True},
            "term": {"seq": st["term_seq"], "live": 2, "up": True}, "phone": {"paired": 0, "seq": 0}}


def board():
    rows = []
    for k in ORDER:
        r = dict(BOARD[k])
        r["question"] = (r.get("questions") or [""])[0]
        rows.append(r)
    return {"projects": rows, "hours": 24}


def channels():
    return {"channels": [{"id": "host:" + t["id"], "name": t["name"], "cwd": t["folder"], "hosted": True, "term": t["id"],
                          "session": t["conv"], "state": t["state"], "connected_s": 600, "pid": 0} for t in TERM.values()]}


def term_state():
    return {"ok": True, "seq": st["term_seq"], "up": True, "sessions": [dict(TERM[k]) for k in ("kf", "hy")]}


def answer(path, q, body):
    """The stand-in for every route the page uses. None = not known (logged, answered {})."""
    if path == "/config": return config()
    if path == "/stats": return stats()
    if path == "/v1/models": return {"data": [{"id": "claude"}]}
    if path == "/voices": return {"voices": [], "default": "", "speech": None}
    if path == "/memory": return {"notes": [], "ok": True}
    if path == "/access": return {"folders": [], "ok": True}
    if path == "/vocab": return {"words": [], "fixes": []}
    if path == "/sessions": return {"sessions": []}
    if path == "/channels": return channels()
    if path == "/board": return board()
    if path == "/needs_you": return {"needs_you": []}
    if path == "/projects": return {"projects": [{"name": v["name"], "cwd": v["folder"]} for v in BOARD.values()]}
    if path == "/term/key": return {"key": "demo-key"}
    if path == "/term/state": return term_state()
    if path == "/term/since": return {"ok": False}
    if path == "/term/presets": return {"presets": {}, "models": [], "efforts": [], "modes": []}
    if path == "/term/timeline": return {"items": [], "said": ""}
    if path in ("/term/changes", "/term/diff"): return {"ok": False, "error": "demo"}
    if path == "/term/notify": return {"ok": True}
    if path == "/term/answer":
        if body.get("id") == "kf" and body.get("n") == 1:
            TERM["kf"].update(state="working", prompt=None)
            BOARD["kestrel"].update(state="running", age_s=1, standing="Migrated the test database; running all 31 tests.")
            for k in ("wait", "wait_sure", "wants"): BOARD["kestrel"].pop(k, None)
            st["term_seq"] += 1; st["ev"] += 1; st["after_kf"] = True
            return {"ok": True, "cleared": True, "option": {"n": 1, "text": "Yes"}}
        return {"ok": False, "error": "demo"}
    if path == "/brain/context": return {"text": "[LIVE SYSTEM CONTEXT — stand-in for the demo.]\n"}
    if path in ("/brain/turn", "/brain/act", "/brain/forget"): return {"ok": True, "text": ""}
    if path == "/brain/memory": return {"aliases": [], "notes": [], "corrections": []}
    if path == "/session_send":
        if body.get("to") == "host:hy":
            TERM["hy"].update(state="working", phase="working")
            BOARD["heron"].update(state="running", age_s=1, standing="Deploying to staging, then running the smoke checks.", questions=[])
            st["term_seq"] += 1; st["ev"] += 1
            push("hy", screen_hy("working"))                    # the message arrives at its input box
            return {"ok": True, "delivered": True, "name": "Heron Yard"}
        return {"ok": False, "message": "demo"}
    if path == "/project_activity": return {"age_s": 2}
    if path == "/session_detail": return {"ok": False}
    if path == "/phonelink/gist":
        return {"text": "Staging is live and all 14 smoke checks passed. It is waiting for your go-ahead before production."}
    if path == "/phonelink/inbox": return {"items": [], "away": {"on": False}}
    if path == "/phonelink/state": return {"devices": [], "code": "", "settings": {}}
    if path.startswith("/phonelink/"): return {"ok": True}
    if path == "/briefing": return {"text": ""}
    if path in ("/speak_warm", "/speak_cancel", "/sleep", "/wake_listen", "/model"): return {"ok": True}
    if path.startswith("/voice_check"): return {"ok": False}
    return None


def main():
    OUT.mkdir(exist_ok=True)
    DOCS.mkdir(exist_ok=True)
    vid_dir = OUT / "video"
    shutil.rmtree(vid_dir, ignore_errors=True)
    port = free_port()
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    origin = f"http://127.0.0.1:{port}"

    def route(r):
        u = urlparse(r.request.url)
        if u.scheme == "data":
            return r.fallback()
        if u.hostname not in ("127.0.0.1",) or u.port != port or (u.port in REAL_PORTS):
            blocked.append(r.request.url)
            return r.abort()
        path = u.path
        if path == "/v1/chat/completions":
            return r.fallback()                                  # streamed by this script's own server
        if r.request.method == "GET" and path != "/" and (UI / path.lstrip("/")).is_file():
            return r.fallback()                                  # the page, fonts and xterm from interface\ui
        if path == "/":
            return r.fallback()
        try:
            body = r.request.post_data_json or {}
        except Exception:  # noqa: BLE001
            body = {}
        if not isinstance(body, dict): body = {}
        a = answer(path, parse_qs(u.query), body)
        if a is None:
            unknown.add(r.request.method + " " + path)
            a = {}
        r.fulfill(status=200, content_type="application/json", body=json.dumps(a))

    def ws_route(ws):
        u = urlparse(ws.url)
        if u.port != port or u.path != "/term/ws":
            blocked.append(ws.url)
            ws.close()
            return
        def on_msg(m):
            try:
                d = json.loads(m)
            except Exception:  # noqa: BLE001
                return
            if "k" in d and d.get("id") in TERM:                 # the page attaches: {k, id, cols, rows}
                SOCKETS[d["id"]] = ws
                if isinstance(d.get("cols"), int) and 40 <= d["cols"] <= 200:
                    COLS[d["id"]] = d["cols"]
                ws.send(json.dumps({"t": "snap", "d": snap(d["id"])}))
            elif d.get("t") == "r" and isinstance(d.get("c"), int) and 40 <= d["c"] <= 200:
                tid = next((k for k, v in SOCKETS.items() if v is ws), None)
                if tid:
                    COLS[tid] = d["c"]
        ws.on_message(on_msg)

    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge", headless=True)
        ctx = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=1,
                            record_video_dir=str(vid_dir), record_video_size={"width": W, "height": H},
                            permissions=[], service_workers="block")
        ctx.add_init_script("""
          window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} removeEventListener() {} set onmessage(f) {} };
          try { localStorage.setItem('luke.settings', JSON.stringify({voiceOn:false, micOn:false, barge:false, watch:true, askSend:false, brain:true}));
                localStorage.setItem('luke.takeCharge','1'); localStorage.setItem('luke.askOffer','1');
                localStorage.setItem('luke.lastBrief', String(Date.now())); } catch (e) {}
          try { navigator.mediaDevices.getUserMedia = () => Promise.reject(new Error('no microphone in the demo')); } catch (e) {}
          window.speechSynthesis && (window.speechSynthesis.speak = () => {});
        """)
        ctx.route("**/*", route)
        ctx.route_web_socket(re.compile(".*"), ws_route)
        page = ctx.new_page()
        t_open = time.time()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: m.type == "error" and errors.append("console: " + m.text))
        page.goto(origin + "/", wait_until="domcontentloaded")
        try:
            page.wait_for_function("() => typeof CFG!=='undefined' && CFG && modelUp && document.querySelectorAll('.prow').length>=4", timeout=30000)
        except Exception:
            page.screenshot(path=str(OUT / "failed-start.png"))
            print("did not start. errors:", errors[:8], "blocked:", blocked[:8], "unknown:", sorted(unknown))
            print(page.evaluate("() => ({cfg: typeof CFG!=='undefined' && !!CFG, up: typeof modelUp!=='undefined' && modelUp, rows: document.querySelectorAll('.prow').length})"))
            raise
        page.add_style_tag(content="#demoCur{position:fixed;z-index:2147483647;left:640px;top:690px;width:22px;height:22px;pointer-events:none;"
                                   "transition:left .7s cubic-bezier(.3,.7,.3,1),top .7s cubic-bezier(.3,.7,.3,1);filter:drop-shadow(0 1px 2px #000)}")
        page.evaluate("""() => { const d=document.createElement('div'); d.id='demoCur';
          d.innerHTML='<svg viewBox="0 0 22 22" width="22" height="22"><path d="M3 2 L3 18 L7.5 14 L10.5 20.5 L13 19.3 L10.2 13 L16 13 Z" fill="#fff" stroke="#000" stroke-width="1.2"/></svg>';
          document.body.appendChild(d); }""")

        def cursor_to(sel, dx=0.5, dy=0.5):
            bb = page.locator(sel).first.bounding_box()
            x, y = bb["x"] + bb["width"] * dx, bb["y"] + bb["height"] * dy
            page.evaluate("([x,y]) => { const c=document.getElementById('demoCur'); c.style.left=(x-3)+'px'; c.style.top=(y-2)+'px'; }", [x, y])
            page.wait_for_timeout(800)

        def shot(name):
            if SHOTS: page.screenshot(path=str(OUT / f"{name}.png"))

        def type_turn(text):
            cursor_to("#in", 0.3, 0.5)
            page.click("#in")
            page.keyboard.type(text, delay=38)
            page.wait_for_timeout(350)
            page.keyboard.press("Enter")

        page.wait_for_timeout(1200)                               # the greeting
        t0 = time.time() - t_open                                 # the GIF starts here
        page.wait_for_function("() => document.getElementById('log').textContent.includes('Deploy to staging first')", timeout=15000)
        page.wait_for_timeout(3200)                               # Heron Yard's question, said once
        shot("1-idle")

        # a question about a project: Claude answers, streamed
        type_turn("What is Kestrel Forge doing?")
        page.wait_for_timeout(5200)
        shot("2-asked")

        # the answer to Heron Yard's question, passed straight to its session
        type_turn("Tell Heron Yard: staging first, run the smoke checks there, then wait for me before production.")
        page.wait_for_timeout(4200)
        shot("3-told")
        # its session works, then answers; Luke reads the answer back
        TERM["hy"].update(state="input", phase="done")
        BOARD["heron"].update(state="done", age_s=1, standing="Staging is live; 14 of 14 smoke checks passed. Waiting for your go-ahead.")
        push("hy", screen_hy("done"))
        st["term_seq"] += 1; st["ev"] += 1
        page.wait_for_timeout(4500)
        shot("4-answered")

        # Kestrel Forge asks permission: a card, the board row, then a click on Yes
        TERM["kf"].update(state="prompt", prompt=PERMISSION)
        BOARD["kestrel"].update(state="needs_you", wait="permission", wait_sure=True, wants="alembic upgrade", age_s=1,
                                standing="Wants to run the migrations against the test database.")
        st["term_seq"] += 1; st["ev"] += 1
        page.wait_for_timeout(1800)
        # bring Kestrel Forge's tab to the front so its screen shows the prompt
        cursor_to(".ttab >> nth=0")
        page.click(".ttab >> nth=0")
        page.wait_for_timeout(300)
        push("kf", screen_kf("prompt"))
        page.wait_for_timeout(2500)
        shot("5-permission")
        cursor_to("#termCards .tbtnopt.yes")
        page.click("#termCards .tbtnopt.yes")
        page.wait_for_timeout(600)
        push("kf", screen_kf_after())
        page.wait_for_timeout(3800)
        shot("6-allowed")
        t1 = time.time() - t_open

        video = page.video
        ctx.close()
        vpath = Path(video.path())
        b.close()
    srv.shutdown()

    print("blocked requests:", blocked or "none")
    print("routes answered with {} (unknown):", sorted(unknown) or "none")
    print("page errors:", errors[:6] or "none")
    if blocked:
        print("WARNING: requests outside the stand-in were made (aborted).")

    raw = OUT / "raw.webm"
    shutil.copy(vpath, raw)
    start, dur = max(0.0, t0 - 0.2), (t1 - t0) + 0.4
    mp4, gif, pal = DOCS / "demo.mp4", DOCS / "demo.gif", OUT / "palette.png"
    ff = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    subprocess.run(ff + ["-ss", f"{start:.2f}", "-t", f"{dur:.2f}", "-i", str(raw), "-vf", "scale=1280:-2",
                         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "slow", "-crf", "26", "-movflags", "+faststart",
                         "-an", str(mp4)], check=True)
    # the GIF: the first of these settings that comes in under 8 MB
    for fps, width, colors in ((12, 960, 128), (12, 960, 96), (12, 960, 80), (10, 900, 80), (8, 860, 64)):
        vf = f"fps={fps},scale={width}:-1:flags=lanczos"
        subprocess.run(ff + ["-ss", f"{start:.2f}", "-t", f"{dur:.2f}", "-i", str(raw), "-vf",
                             vf + f",palettegen=max_colors={colors}:stats_mode=diff", str(pal)], check=True)
        subprocess.run(ff + ["-ss", f"{start:.2f}", "-t", f"{dur:.2f}", "-i", str(raw), "-i", str(pal), "-lavfi",
                             vf + " [x]; [x][1:v] paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle", str(gif)], check=True)
        print(f"gif at {fps} fps, {width} px, {colors} colours: {gif.stat().st_size / 1e6:.2f} MB")
        if gif.stat().st_size < 8e6:
            break
    for f in (gif, mp4):
        print(f"{f}: {f.stat().st_size / 1e6:.2f} MB")
    print(f"duration: {dur:.1f} s")
    if mp4.stat().st_size > 5e6:
        mp4.unlink()
        print("demo.mp4 was over 5 MB and was removed")


if __name__ == "__main__":
    main()
