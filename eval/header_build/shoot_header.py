"""The header and his voice line in each state, at 1600, 1100 and 390 wide, light and dark, on make_demo.py's stand-in
(this checkout's interface\\ui\\index.html; every request stubbed, made-up projects; nothing reaches the running Luke).
The microphone and his voice are stand-in level meters, as in eval\\redesign_build\\header_states.py.

    python eval\\header_build\\shoot_header.py <label>      (system Python: it has Playwright)

Writes eval\\header_build\\shots\\<label>\\<scheme>-<width>-<state>.png (the top 96 px) and
<scheme>-<width>-page.png (the whole window at rest), and prints page errors.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "redesign_build"))
import shoot  # noqa: E402
from header_states import METER  # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402

SIZES = {"1600": (1600, 900), "1100": (1100, 800), "390": (390, 844)}
INBOX = """() => { IB.away = {on: true}; IB.items = [
    {kind: 'question', project_id: 'p1', name: 'Heron Yard', questions: ['Deploy to staging first, or straight to production?'], age_s: 60},
    {kind: 'prompt', session_id: 'host:kf', project_id: 'p2', name: 'Kestrel Forge', age_s: 0,
     prompt: {kind: 'permission', title: 'Bash command', command: 'alembic upgrade head', sure: true, sig: 's1',
              options: [{n: 1, label: 'Yes', selected: true}, {n: 2, label: 'Yes, and don’t ask again'}, {n: 3, label: 'No'}]}}];
  statusArea(); inboxRender(); unseen.clear(); updateBell(); document.getElementById('bellBtn').click(); }"""


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else "after"
    out = HERE / "shots" / label
    out.mkdir(parents=True, exist_ok=True)
    stand = shoot.stand_in()
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge", headless=True)
        for scheme in ("dark", "light"):
            for wk, (w, h) in SIZES.items():
                ctx, page, errs = shoot.new_page(b, stand, scheme, w, h)
                page.evaluate(METER, "idle")
                page.wait_for_timeout(500)
                page.screenshot(path=str(out / f"{scheme}-{wk}-page.png"))
                for st in ("idle", "listening", "thinking", "speaking"):
                    page.evaluate(METER, st)
                    page.wait_for_timeout(700 if st == "thinking" else 400)
                    page.screenshot(path=str(out / f"{scheme}-{wk}-{st}.png"), clip={"x": 0, "y": 0, "width": w, "height": 96})
                page.evaluate(METER, "idle")
                # away mode on and two things waiting: the orange Away in the header, the count on Alerts, the inbox in its popover
                page.evaluate(INBOX)
                page.wait_for_timeout(400)
                page.screenshot(path=str(out / f"{scheme}-{wk}-alerts.png"))
                # the line keeps up with a change of size (the ResizeObserver measures the canvas)
                page.set_viewport_size({"width": max(390, w - 300), "height": h})
                page.wait_for_timeout(400)
                rs = page.evaluate("() => [Math.round(vizW), Math.round(document.getElementById('viz').getBoundingClientRect().width), document.getElementById('viz').width]")
                print(scheme, wk, "after a resize, vizW / canvas box / canvas pixels:", rs, "ok" if rs[0] == rs[1] == rs[2] else "MISMATCH")
                print(scheme, wk, "errors:", errs[:3] or "none", flush=True)
                ctx.close()
        b.close()
    stand[3].shutdown()
    print("written to", out)


if __name__ == "__main__":
    main()
