"""The one-row header and his voice line in each state (idle, listening, thinking, speaking), light and dark, on the stand-in.
The microphone and his voice are stand-in level meters (a fixed, moving spectrum); nothing is heard or spoken.

    python eval\\redesign_build\\header_states.py      -> shots\\header\\<scheme>-<state>.png and a strip of all four
"""
import base64
from pathlib import Path

from playwright.sync_api import sync_playwright

import shoot

OUT = Path(__file__).resolve().parent / "shots" / "header"
METER = """(t) => { const m={getByteFrequencyData(a){ const k=performance.now()/180; for(let i=0;i<a.length;i++) a[i]=Math.max(0, 150-i*1.6+70*Math.sin(k+i*0.45)*Math.sin(k*0.37+i*0.11)); }};
  for(const c of ['listening','thinking','speaking']) app.classList.remove(c);
  if(t==='listening'){ micAnalyser=m; micFreq=new Uint8Array(128); app.classList.add('listening'); setState('LISTENING','on'); }
  else if(t==='thinking'){ app.classList.add('thinking'); setState('THINKING','on'); }
  else if(t==='speaking'){ analyser=m; freq=new Uint8Array(128); app.classList.add('speaking'); setState('SPEAKING','on'); }
  else { setState('ONLINE','on'); } }"""


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    stand = shoot.stand_in()
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge", headless=True)
        for scheme in ("light", "dark"):
            ctx, page, errs = shoot.new_page(b, stand, scheme, 1400, 900)
            page.evaluate("() => { try{ setFocus('Heron Yard', 'D:\\\\Work\\\\Heron Yard'); }catch(e){} }")
            for st in ("idle", "listening", "thinking", "speaking"):
                page.evaluate(METER, st)
                page.wait_for_timeout(700 if st == "thinking" else 400)
                page.screenshot(path=str(OUT / f"{scheme}-{st}.png"), clip={"x": 0, "y": 0, "width": 1400, "height": 60})               # the one-row header (52 px, 2026-12-19)
            print(scheme, "errors:", errs[:3] or "none")
            ctx.close()
        # all eight in one picture, for a look by eye
        page = b.new_page(viewport={"width": 1400, "height": 8 * 100})
        uri = lambda p: "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode()  # noqa: E731
        imgs = "".join(f'<div style="font:12px system-ui;color:#fff;margin:2px 4px">{s} - {st}</div><img src="{uri(OUT / f"{s}-{st}.png")}" style="display:block">'
                       for s in ("light", "dark") for st in ("idle", "listening", "thinking", "speaking"))
        page.set_content(f'<body style="margin:0;background:#777">{imgs}</body>')
        page.wait_for_timeout(300)
        page.screenshot(path=str(OUT / "all-states.png"), full_page=True)
        b.close()
    stand[3].shutdown()
    print("written to", OUT)


if __name__ == "__main__":
    main()
