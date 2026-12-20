"""The pairing QR code (2026-12-18): the vendored encoder, the server's links, and the PC page showing it.

    python eval\\phoneux_build\\t_pair_qr.py              offline: the encoder (Node) and the server's helpers
    python eval\\phoneux_build\\t_pair_qr.py --browser    also the real page in headless Edge (needs the running Luke on
                                                          8750; LUKE_PAGE_FILE=<worktree>\\interface\\ui\\index.html for a
                                                          worktree's page); every /phonelink and /setup route is stubbed

The encoder is checked three ways, each when it can be: (1) decoded by zxing-cpp (a real QR reader) from an image of the
matrix, (2) compared with segno (an independent encoder) module for module, (3) always: against a frozen vector made
with both on 2026-12-18. zxing-cpp and segno are test-only: put them on LUKE_QR_LIBS (a folder from
`pip install --target <folder> zxing-cpp segno`) or install them; without them only (3) runs and says so.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
IFACE = ROOT / "interface"
sys.path.insert(0, str(IFACE))
if os.environ.get("LUKE_QR_LIBS"):
    sys.path.insert(0, os.environ["LUKE_QR_LIBS"])
sys.stdout.reconfigure(encoding="utf-8")
ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


QR_JS = IFACE / "ui" / "src" / "js" / "39-qrcode.js"
TEXTS = ["https://heron-pc.tail1234.ts.net/phone/app/#pair=482913", "luke-pair://heron-pc.tail1234.ts.net?code=482913", "482913",
         "https://a-much-longer-machine-name.tailabcdef.ts.net/phone/app/#pair=000001"]
# made with this encoder on 2026-12-18 and read back by zxing-cpp 3.2.2 as the same text (the digits' matrix also equal,
# module for module, to segno 1.6.6's): sha256 of the rows joined by newlines ("0"/"1"), by index into TEXTS
FROZEN = {2: "36c5a74ed5866dedb55531146f14d01eef001189593ff596327b20697a9d7bc9",
          0: "8e5f62abc6b9ad26167c34790fcdc4a88bd0de9b32390ae55b0371d15d25cff0"}


def matrices():
    js = ("const vm=require('vm'),fs=require('fs');const ctx={esc:s=>String(s)};vm.createContext(ctx);"
          f"vm.runInContext(fs.readFileSync({json.dumps(str(QR_JS))},'utf8')+';this.qrMatrix=qrMatrix;this.qrSvg=qrSvg;',ctx);"
          f"const T={json.dumps(TEXTS)};"
          "process.stdout.write(JSON.stringify({m:T.map(t=>ctx.qrMatrix(t)),svg:ctx.qrSvg(T[0],'x')}));")
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode:
        print(r.stderr)
    return json.loads(r.stdout)


def digest(m):
    return hashlib.sha256("\n".join("".join(str(v) for v in row) for row in m).encode()).hexdigest()


def image(m, scale=8, quiet=4):
    from PIL import Image
    n = len(m)
    s = (n + 2 * quiet) * scale
    im = Image.new("L", (s, s), 255)
    px = im.load()
    for y in range(n):
        for x in range(n):
            if m[y][x]:
                for dy in range(scale):
                    for dx in range(scale):
                        px[(x + quiet) * scale + dx, (y + quiet) * scale + dy] = 0
    return im


def decode(im):
    import zxingcpp
    r = zxingcpp.read_barcodes(im)
    return [x.text for x in r]


def offline():
    out = matrices()
    ms = out["m"]
    check(all(isinstance(m, list) and len(m) >= 21 and len(m) == len(m[0]) for m in ms), "the encoder makes a square matrix for every text")
    check(out["svg"].startswith("<svg class=\"qr\"") and 'data-qr="https://heron-pc' in out["svg"] and "fill=\"#000\"" in out["svg"],
          "qrSvg draws it as one dark path on white, carrying its text")
    try:
        import zxingcpp  # noqa: F401
        for t, m in zip(TEXTS, ms):
            check(decode(image(m)) == [t], f"zxing-cpp reads it back: {t[:50]}")
    except ImportError:
        print("skip zxing-cpp is not installed (LUKE_QR_LIBS): the round trip through a real reader was not run")
    try:
        import segno
        q = segno.make_qr(TEXTS[2], error="m", boost_error=True)
        check([[1 if v else 0 for v in row] for row in q.matrix] == ms[2],
              f"segno, an independent encoder, makes the same matrix for the digits (version {q.version}, error {q.error})")
        for t, m in zip(TEXTS, ms):        # the masks may differ (both valid): the size must agree
            check(len(segno.make_qr(t, error="m", boost_error=True).matrix) == len(m), f"and the same size for {t[:40]}")
    except ImportError:
        print("skip segno is not installed (LUKE_QR_LIBS): no independent encoder to compare with")
    for i, want in FROZEN.items():
        check(digest(ms[i]) == want, f"the matrix of {TEXTS[i][:40]} equals the frozen vector ({want[:12]}…)")

    # the server's side: the address from tailscale serve, and what the QR code holds
    os.environ.pop("LUKE_PHONE_ADDRESS", None)
    import luke_phone as P
    js = json.dumps({"TCP": {"443": {"HTTPS": True}}, "Web": {"heron-pc.tail1234.ts.net:443": {"Handlers": {"/": {"Proxy": f"http://127.0.0.1:{P.PORT}"}}}}})
    check(P.parse_serve_status(js) == "https://heron-pc.tail1234.ts.net", "tailscale serve status --json: the https address of the phone listener")
    other = json.dumps({"Web": {"heron-pc.tail1234.ts.net:443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:3000"}}}}})
    check(P.parse_serve_status(other) == "", "an address that proxies to something else is not Luke's")
    txt = ("https://heron-pc.tail1234.ts.net (tailnet only)\n|-- / proxy http://127.0.0.1:%d\n" % P.PORT)
    check(P.parse_serve_status(txt) == "https://heron-pc.tail1234.ts.net", "the plain-text status gives the same address")
    check(P.parse_serve_status("No serve config\n") == "", "nothing served: no address")
    check(P.parse_serve_status(json.dumps({"Web": {"bad host;rm -rf:443": {"Handlers": {"/": {"Proxy": f"http://127.0.0.1:{P.PORT}"}}}}})) == "",
          "a host name that is not a host name is refused")
    lk = P.pair_links("482913", "https://heron-pc.tail1234.ts.net")
    check(lk["web"] == "https://heron-pc.tail1234.ts.net/phone/app/#pair=482913" and lk["qr"] == lk["web"], "with the address: the QR holds the web app's link")
    check(lk["app"] == "luke-pair://heron-pc.tail1234.ts.net?code=482913", "and the Android app's luke-pair:// link is offered beside it")
    lk = P.pair_links("482913", "")
    check(lk["qr"] == "482913" and not lk["web"] and not lk["app"], "without the address: the code alone")
    os.environ["LUKE_PHONE_ADDRESS"] = "https://heron-pc.tail1234.ts.net/"
    check(P.serve_address() == "https://heron-pc.tail1234.ts.net", "LUKE_PHONE_ADDRESS stands in for tailscale serve")
    os.environ["LUKE_PHONE_ADDRESS"] = "http://heron-pc.tail1234.ts.net"
    check(P.serve_address() == "", "but only an https address")
    os.environ.pop("LUKE_PHONE_ADDRESS", None)

    # GET /phone/status's new fields: the provider (read only) and the project in focus
    import time
    import luke_prefs
    import luke_remote as R
    P._PAGE_PREFS["claudeModel"] = "sonnet"
    pi = R.provider_info()
    check(pi["id"] == "claude_code" and pi["model"] == "Sonnet" and pi["via"] == "via Claude" and pi["label"] == "Claude (your account)",
          f"provider: Claude through the account, its model from the PC page ({pi})")
    luke_prefs.put(provider="local", local_model="qwen3-8b-q4")
    pi = R.provider_info()
    check(pi["via"] == "on this PC" and pi["model"] == "qwen3-8b-q4" and pi["leaves_pc"] is False, f"a local model: on this PC ({pi})")
    luke_prefs.put(provider="openai_api", openai_model="gpt-test-1")
    pi = R.provider_info()
    check(pi["via"] == "via OpenAI" and pi["model"] == "gpt-test-1", f"an API provider names its model ({pi})")
    check(not any("key" in k.lower() for k in pi), "no key in it")
    luke_prefs.put(provider="claude_code")
    real_row = P._row
    P._row = lambda pid, fresh=True: {"id": pid, "name": "Heron Yard"} if pid == "p1" else None
    P._FOCUS["d_test"] = {"project_id": "p1", "t": time.time()}
    check(R.focus_info("d_test") == {"project_id": "p1", "name": "Heron Yard"}, "focus: the project this phone's conversation is about")
    P._FOCUS["d_test"]["t"] = time.time() - 1000
    check(R.focus_info("d_test") is None and R.focus_info("") is None, "an old focus (15 minutes) or none: null")
    st = R.status("d_test")
    check({"away", "power", "wol", "pc", "provider", "focus"} <= set(st), "status keeps its fields and adds provider and focus")
    P._row = real_row
    P._FOCUS.pop("d_test", None)


def browser():
    from playwright.sync_api import sync_playwright
    sys.path.insert(0, str(ROOT / "tests"))
    from page_file import use_page_file
    L = "http://127.0.0.1:8750"
    web = "https://heron-pc.tail1234.ts.net/phone/app/#pair=482913"
    app = "luke-pair://heron-pc.tail1234.ts.net?code=482913"
    links = {"address": "https://heron-pc.tail1234.ts.net", "web": web, "app": app, "qr": web}
    st = {"links": links}

    def route(rt):
        u = rt.request.url.split("?")[0]
        j = lambda o, s=200: rt.fulfill(status=s, content_type="application/json", body=json.dumps(o))
        if "/setup/" in u:
            return rt.fulfill(status=404, body="")
        if u.endswith("/phonelink/code"):
            return j({"ok": True, "code": "482913", "expires_in": 300, "links": st["links"]})
        if u.endswith("/phonelink/state"):
            return j({"up": True, "devices": [], "push": {"configured": False, "content": "full"},
                      "pair": {"active": False, "code": "", "expires_in": 0, "last": None, "links": None}})
        if "/phonelink/" in u:
            return j({"ok": True, "seq": 0, "items": []})
        if u.endswith("/board"):
            return j({"projects": []})
        if u.endswith("/channels"):
            return j({"channels": []})
        return rt.continue_()

    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge", headless=True)
        ctx = b.new_context(viewport={"width": 1280, "height": 860})
        ctx.add_init_script("window.BroadcastChannel=class{constructor(){}postMessage(){}close(){}addEventListener(){}set onmessage(f){}};"
                            "localStorage.setItem('luke.onboarded','1');"
                            "const s=JSON.parse(localStorage.getItem('luke.settings')||'{}');Object.assign(s,{voiceOn:false,micOn:false});"
                            "localStorage.setItem('luke.settings',JSON.stringify(s));")
        ctx.route(L + "/**", route)
        use_page_file(ctx)                  # after: the route added last is asked first
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(L + "/", wait_until="load")
        pg.wait_for_timeout(1500)
        pg.evaluate("openDrawer(true); document.getElementById('phoneSet').scrollIntoView()")
        pg.click("#phonePair")
        pg.wait_for_selector("#phoneCode svg.qr", timeout=5000)
        qr = pg.locator("#phoneCode svg.qr")
        check(qr.get_attribute("data-qr") == web, "Settings > Phones: the QR code holds the web app's pairing link")
        check("482" in pg.inner_text("#phoneCode") and "913" in pg.inner_text("#phoneCode"), "the six digits stay beside it")
        check("left" in pg.inner_text("#phoneCode .pairleft"), "with the time left")
        shot = HERE / "shots"
        shot.mkdir(exist_ok=True)
        pg.locator("#phoneCode").screenshot(path=str(shot / "pc-phones-qr.png"))
        try:
            import zxingcpp
            from PIL import Image
            got = [x.text for x in zxingcpp.read_barcodes(Image.open(shot / "pc-phones-qr.png"))]
            check(got == [web], f"a real reader reads the screenshot as the link ({got})")
        except ImportError:
            print("skip zxing-cpp is not installed: the screenshot was not decoded")
        pg.click("#phoneCode .pairfor")
        pg.wait_for_timeout(200)
        check(pg.locator("#phoneCode svg.qr").get_attribute("data-qr") == app, "Show the Android app's code: the luke-pair:// link")
        pg.locator("#phoneCode").screenshot(path=str(shot / "pc-phones-qr-app.png"))
        try:
            import zxingcpp
            from PIL import Image
            check([x.text for x in zxingcpp.read_barcodes(Image.open(shot / "pc-phones-qr-app.png"))] == [app], "and a real reader reads that one too")
        except ImportError:
            pass
        # no address known: the six digits only
        st["links"] = {"address": "", "web": "", "app": "", "qr": "482913"}
        pg.click("#phoneCancel")
        pg.wait_for_timeout(300)
        pg.click("#phonePair")
        pg.wait_for_selector("#phoneCode svg.qr", timeout=5000)
        pg.wait_for_timeout(200)
        check(pg.locator("#phoneCode svg.qr").get_attribute("data-qr") == "482913", "without the tailnet address the QR code holds the digits only")
        check(pg.locator("#phoneCode .pairfor").count() == 0, "and offers no Android link")
        check("tailnet address" in pg.inner_text("#phoneCode"), "and says why")
        check(not errs, "no page errors" + (": " + "; ".join(errs[:3]) if errs else ""))
        b.close()


if __name__ == "__main__":
    offline()
    if "--browser" in sys.argv:
        browser()
    print(f"\n{ok} passed, {bad} failed")
    sys.exit(1 if bad else 0)
