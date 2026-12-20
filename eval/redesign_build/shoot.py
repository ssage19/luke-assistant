"""Screenshots of the PC page (this checkout's interface\\ui\\index.html) with every request stubbed, in both colour
schemes and at a wide and a narrow width. Reuses eval\\demo\\make_demo.py's stand-in server, data and terminals
(made-up projects); nothing reaches the running Luke.

    python eval\\redesign_build\\shoot.py [label]           (the system Python: it has Playwright)
    python eval\\redesign_build\\shoot.py after --only=dark-1400

Writes eval\\redesign_build\\shots\\<label>\\<scheme>-<width>-<scene>.png (git-ignored) and prints page errors.
a11y_check.py uses stand_in() and new_page() from here.
"""
import json
import re
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "demo"))
import make_demo as D  # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402

SIZES = {"1400": (1400, 900), "390": (390, 844)}

# one more project so the board is full (five rows: the quiet ones fold to one line)
D.BOARD["larch"] = {"id": "p-larch", "name": "Larch Point", "folder": D.FOLD["Larch Point"], "sid": "deadbeef-0000-4000-8000-000000000005",
                    "state": "stalled", "age_s": 4200, "turn": "t1", "stopped_by": "rate_limit",
                    "purpose": "Price scraper for the garden centre.", "standing": "Stopped by the usage limit."}
D.ORDER.append("larch")
BASE_BOARD = json.loads(json.dumps(D.BOARD))
BASE_TERM = json.loads(json.dumps(D.TERM))
INIT = """
  window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} removeEventListener() {} set onmessage(f) {} };
  try { localStorage.setItem('luke.settings', JSON.stringify({voiceOn:false, micOn:false, barge:false, watch:true, askSend:false, brain:true}));
        localStorage.setItem('luke.takeCharge','1'); localStorage.setItem('luke.askOffer','1');
        localStorage.setItem('luke.lastBrief', String(Date.now())); } catch (e) {}
  try { navigator.mediaDevices.getUserMedia = () => Promise.reject(new Error('no microphone here')); } catch (e) {}
"""


def reset():
    D.BOARD.clear(); D.BOARD.update(json.loads(json.dumps(BASE_BOARD)))
    D.TERM.clear(); D.TERM.update(json.loads(json.dumps(BASE_TERM)))
    D.st.update(stats_seq=0, ev=1, term_seq=1, after_kf=False)


def stand_in():
    """Starts the stand-in server; returns (origin, route, ws_route, server)."""
    port = D.free_port()
    srv = ThreadingHTTPServer(("127.0.0.1", port), D.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def route(r):
        u = urlparse(r.request.url)
        if u.scheme == "data":
            return r.fallback()
        if u.hostname != "127.0.0.1" or u.port != port:
            D.blocked.append(r.request.url)
            return r.abort()
        path = u.path
        if path == "/v1/chat/completions" or path == "/":
            return r.fallback()
        if r.request.method == "GET" and (D.UI / path.lstrip("/")).is_file():
            return r.fallback()
        try:
            body = r.request.post_data_json or {}
        except Exception:  # noqa: BLE001
            body = {}
        if not isinstance(body, dict):
            body = {}
        a = D.answer(path, parse_qs(u.query), body)
        if a is None:
            D.unknown.add(r.request.method + " " + path)
            a = {}
        r.fulfill(status=200, content_type="application/json", body=json.dumps(a))

    def ws_route(ws):
        u = urlparse(ws.url)
        if u.port != port or u.path != "/term/ws":
            ws.close()
            return

        def on_msg(m):
            try:
                d = json.loads(m)
            except Exception:  # noqa: BLE001
                return
            if "k" in d and d.get("id") in D.TERM:
                D.SOCKETS[d["id"]] = ws
                if isinstance(d.get("cols"), int) and 40 <= d["cols"] <= 200:
                    D.COLS[d["id"]] = d["cols"]
                ws.send(json.dumps({"t": "snap", "d": D.snap(d["id"])}))
        ws.on_message(on_msg)

    return f"http://127.0.0.1:{port}", route, ws_route, srv


def new_page(b, stand, scheme, w, h, reduced=False):
    """A fresh context and page on the stand-in, started and settled. Returns (ctx, page, errors)."""
    origin, route, ws_route, _ = stand
    reset()
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, color_scheme=scheme,
                        service_workers="block", reduced_motion="reduce" if reduced else "no-preference")
    ctx.add_init_script(INIT.replace("brain:true}", f"brain:true, appearance:'{scheme}'}}"))
    ctx.route("**/*", route)
    ctx.route_web_socket(re.compile(".*"), ws_route)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errs.append("console: " + m.text))
    page.goto(origin + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof CFG!=='undefined' && CFG && modelUp && document.querySelectorAll('.prow').length>=4", timeout=30000)
    page.wait_for_timeout(2500)
    return ctx, page, errs


def permission(page):
    D.TERM["kf"].update(state="prompt", prompt=D.PERMISSION)
    D.BOARD["kestrel"].update(state="needs_you", wait="permission", wait_sure=True, wants="alembic upgrade", age_s=1,
                              standing="Wants to run the migrations against the test database.")
    D.st["term_seq"] += 1; D.st["ev"] += 1
    page.wait_for_timeout(2200)
    page.evaluate("() => { try{ termActivate('kf',{quiet:true}); }catch(e){} }")
    page.wait_for_timeout(300)
    D.push("kf", D.screen_kf("prompt"))


def main():
    label = next((a for a in sys.argv[1:] if not a.startswith("--")), "after")
    only = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--only=")), "")
    out = HERE / "shots" / label
    out.mkdir(parents=True, exist_ok=True)
    stand = stand_in()
    errors_all = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge", headless=True)
        for scheme in ("light", "dark"):
            for wk, (w, h) in SIZES.items():
                key = f"{scheme}-{wk}"
                if only and only != key:
                    continue
                ctx, page, errs = new_page(b, stand, scheme, w, h)

                def shot(name):
                    page.wait_for_timeout(450)
                    page.screenshot(path=str(out / f"{key}-{name}.png"))

                page.evaluate("t => send(t)", "What is Kestrel Forge doing?")
                page.wait_for_timeout(4500)
                page.evaluate("() => { const r=[...document.querySelectorAll('.prow')].find(x=>x.textContent.includes('Heron Yard')); if(r) r.click(); }")
                page.wait_for_timeout(800)
                shot("1-board")

                permission(page)
                page.evaluate("() => { try{ if(typeof showView==='function') showView('sessions'); }catch(e){} }")
                shot("2-permission")
                page.evaluate("() => { try{ if(typeof showView==='function') showView('luke'); }catch(e){} }")

                page.evaluate("() => showToast('Cleared 2 finished projects from the list.','good',{text:'Undo',go:()=>{}})")
                shot("3-toast")
                page.evaluate("() => { const t=document.getElementById('toast'); if(t) t.className='toast'; }")

                page.evaluate("() => palOpen('')")
                shot("4-palette")
                page.keyboard.type("heron yrd")
                shot("4b-palette-typed")
                page.evaluate("() => palClose()")

                page.evaluate("() => { closeAlerts(); openDrawer(true); }")
                page.wait_for_timeout(500)
                shot("5-settings")
                page.evaluate("() => { try{ openDrawer(false); }catch(e){} }")
                if wk == "390":
                    for v in ("projects", "sessions"):
                        page.evaluate("v => { try{ if(typeof showView==='function') showView(v); }catch(e){} }", v)
                        shot("6-tab-" + v)
                errors_all[key] = errs
                ctx.close()
        b.close()
    stand[3].shutdown()
    print("written to", out)
    for k, v in errors_all.items():
        print(k, "errors:", v[:6] or "none")
    print("unknown routes:", sorted(D.unknown) or "none")


if __name__ == "__main__":
    main()
