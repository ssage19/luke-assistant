"""Which DOM changes happen while the page is at rest: counts attribute, class and text mutations by element for a
number of seconds, in a headless copy of the page (spoken replies and the microphone off, the terminal WebSocket
stubbed). Used to find what costs style recalculations at rest. Read-only for the running Luke.

    set LUKE_PAGE_FILE=...\\index.html && python eval\\header_build\\probe_mutations.py [seconds]
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from page_file import use_page_file  # noqa: E402

SECONDS = int(sys.argv[1]) if len(sys.argv) > 1 else 20
INIT = """
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
window.WebSocket = class { constructor() { this.readyState = 3; } send() {} close() {} addEventListener() {} };
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, watch: false });
localStorage.setItem('luke.settings', JSON.stringify(s));
"""
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    ctx = b.new_context(viewport={"width": 1600, "height": 900}, color_scheme="dark")
    ctx.add_init_script(INIT)
    page = ctx.new_page()
    use_page_file(page)
    page.goto("http://127.0.0.1:8750/", wait_until="domcontentloaded")
    page.wait_for_timeout(8000)
    page.evaluate("""() => { window.__m = {}; new MutationObserver(list => { for (const m of list) {
        const el = m.target.nodeType === 1 ? m.target : m.target.parentElement; if (!el) continue;
        const k = (el.id ? '#' + el.id : el.tagName.toLowerCase() + '.' + String(el.className).split(' ')[0]) + ' ' + m.type + (m.attributeName ? ':' + m.attributeName : '');
        window.__m[k] = (window.__m[k] || 0) + 1; } }).observe(document.body, {subtree: true, attributes: true, childList: true, characterData: true}); }""")
    page.wait_for_timeout(SECONDS * 1000)
    m = page.evaluate("() => window.__m")
    for k, v in sorted(m.items(), key=lambda x: -x[1])[:30]:
        print(f"{v:5d}  {k}")
    b.close()
