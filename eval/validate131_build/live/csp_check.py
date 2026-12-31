"""1.3.1 validation, step 4: the Content Security Policy on the real served pages of the RUNNING trial.

  python eval\\validate131_build\\live\\csp_check.py          (system Python with Playwright)

Pages: / and /term.html on 8750, and the web phone app at http://127.0.0.1:8755/phone/app/ (a browser on this PC is let
in by luke_phone_web.browser_ok on a loopback Host; nothing is paired: the app is left at its pairing screen, and no
pairing code is asked for or typed). Each page: headless Edge, its response CSP header, every console line and every
`securitypolicyviolation` event (listener added by an init script, before the page's own scripts), page errors.
On 8750 every POST is answered here (nothing of the trial changes), the terminal WebSocket and BroadcastChannel are
replaced and speech is off; / is watched for 40 s (past the care card's 30 s timer, which is answered here too).
On 8755 only GETs go out; every POST is answered here and recorded.
Writes scratch/csp131.json.
"""
import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
SCRATCH = HERE / "scratch"
SCRATCH.mkdir(exist_ok=True)
INIT = """
window.__csp = [];
document.addEventListener('securitypolicyviolation', e => window.__csp.push({dir: e.violatedDirective, blocked: e.blockedURI,
  src: e.sourceFile, line: e.lineNumber, sample: e.sample}), true);
if (location.port === '8750') {
  window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
  window.WebSocket = class { constructor() { this.readyState = 3; } send() {} close() {} addEventListener() {} };
  try { const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
    Object.assign(s, { voiceOn: false, micOn: false, barge: false, wake: false });
    localStorage.setItem('luke.settings', JSON.stringify(s)); } catch (e) {}
}
"""
PAGES = [("pc /", "http://127.0.0.1:8750/", 40000),
         ("pc /term.html", "http://127.0.0.1:8750/term.html", 8000),
         ("phone web app", "http://127.0.0.1:8755/phone/app/", 10000)]
RES = {"pages": []}

with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    for name, url, wait in PAGES:
        ctx = br.new_context(viewport={"width": 1300, "height": 850})
        ctx.add_init_script(INIT)
        page = ctx.new_page()
        held, cons, errs, statuses = [], [], [], []

        def route(rt, _req=None, held=held):
            if rt.request.method != "GET":
                held.append(rt.request.url.split("?")[0])
                return rt.fulfill(status=200, content_type="application/json", body='{"ok": true}')
            return rt.continue_()
        page.route("**/*", route)
        page.on("console", lambda m, cons=cons: cons.append({"type": m.type, "text": m.text[:300]}))
        page.on("pageerror", lambda e, errs=errs: errs.append(str(e)[:300]))
        page.on("response", lambda r, statuses=statuses: statuses.append((r.status, r.url.split("?")[0][-60:])))
        r = page.goto(url, wait_until="domcontentloaded")
        hdr = r.headers if r else {}
        page.wait_for_timeout(wait)
        viol = page.evaluate("() => window.__csp || []")
        extra = {}
        if name == "phone web app":
            extra["screen"] = page.evaluate("() => document.body.innerText.slice(0, 200)")
        rec = {"page": name, "status": r.status if r else None, "csp": hdr.get("content-security-policy"),
               "xfo": hdr.get("x-frame-options"), "violations": viol,
               "console_csp": [c for c in cons if "Content Security Policy" in c["text"] or "Refused to" in c["text"]],
               "console_errors": [c for c in cons if c["type"] == "error"], "page_errors": errs,
               "posts_held": sorted(set(h.split("127.0.0.1")[-1] for h in held)),
               "non_2xx": sorted({f"{s} {u}" for s, u in statuses if s >= 400}), **extra}
        RES["pages"].append(rec)
        print(f"{name}: HTTP {rec['status']}, CSP {'present' if rec['csp'] else 'MISSING'}, violations {len(viol)}, "
              f"CSP console lines {len(rec['console_csp'])}, page errors {len(errs)}, console errors {len(rec['console_errors'])}",
              flush=True)
        ctx.close()
    br.close()
RES["t"] = time.time()
(SCRATCH / "csp131.json").write_text(json.dumps(RES, indent=1, ensure_ascii=False), encoding="utf-8")
