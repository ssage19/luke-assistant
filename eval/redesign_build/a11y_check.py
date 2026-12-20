"""Accessibility checks of the PC page on the stand-in (see shoot.py): 44 px targets in the narrow layout, a name on
every control, a visible focus ring for every control reached with Tab, reduced motion (the voice line holds still),
and no page errors. Both colour schemes.

    python eval\\redesign_build\\a11y_check.py          exit 1 on any failure
"""
import sys

from playwright.sync_api import sync_playwright

import shoot

ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


CONTROLS = """(min) => { const sel='button,[role=button],[role=switch],[role=tab],a[href],select,input,textarea,.prow,.palit';
  const out=[]; for(const el of document.querySelectorAll(sel)){ if(el.closest('.xterm')||el.closest('.tview')) continue;
    const r=el.getBoundingClientRect(), cs=getComputedStyle(el); if(!r.width||!r.height||cs.visibility==='hidden'||el.closest('[hidden]')) continue;
    if(r.bottom<0||r.top>innerHeight||r.right<0||r.left>innerWidth) continue;
    let name=(el.getAttribute('aria-label')||'').trim()||(el.textContent||'').replace(/\\s+/g,' ').trim()||(el.getAttribute('title')||'').trim();
    if(!name && el.id){ const l=document.querySelector('label[for="'+el.id+'"]'); if(l) name=l.textContent.trim(); }
    if(!name && el.placeholder) name=el.placeholder;
    let w=r.width, h=r.height; if(el.classList.contains('toggle')){ w+=8; h+=14; }               // its ::before hit region
    if(el.classList.contains('pclose')||el.classList.contains('tx')){ w+=24; h+=24; }
    if(el.classList.contains('send')){ w+=12; h+=12; }
    out.push({tag:el.tagName.toLowerCase(), id:el.id, cls:String(el.className||'').slice(0,40), name:name.slice(0,40), w:Math.round(w), h:Math.round(h)}); }
  return out; }"""


def narrow_targets(page, view, scheme):
    page.evaluate("v => showView(v)", view)
    page.wait_for_timeout(400)
    items = page.evaluate(CONTROLS, 44)
    small = [i for i in items if (i["w"] < 44 or i["h"] < 44) and i["tag"] not in ("textarea",)]
    check(not small, f"{scheme} 390 {view}: {len(items)} controls, all at least 44 x 44" + (f" â€” small: {small[:6]}" if small else ""))
    unnamed = [i for i in items if not i["name"]]
    check(not unnamed, f"{scheme} 390 {view}: every control has a name" + (f" â€” unnamed: {unnamed[:6]}" if unnamed else ""))


def main():
    stand = shoot.stand_in()
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge", headless=True)
        for scheme in ("light", "dark"):
            # ---- narrow: 44 px targets and names, in each view
            ctx, page, errs = shoot.new_page(b, stand, scheme, 390, 844)
            page.evaluate("() => { const r=[...document.querySelectorAll('.prow')].find(x=>x.textContent.includes('Heron Yard')); if(r) r.click(); }")
            shoot.permission(page)
            for v in ("luke", "projects", "sessions"):
                narrow_targets(page, v, scheme)
            page.evaluate("() => showView('settings')")
            page.wait_for_timeout(500)
            items = page.evaluate(CONTROLS, 44)
            small = [i for i in items if (i["w"] < 44 or i["h"] < 44) and i["tag"] not in ("textarea",)]
            check(not small, f"{scheme} 390 settings: {len(items)} controls, all at least 44 x 44" + (f" â€” small: {small[:6]}" if small else ""))
            check(not errs, f"{scheme} 390: no page errors {errs[:3]}")
            ctx.close()

            # ---- wide: names, and a visible focus ring on everything Tab reaches
            ctx, page, errs = shoot.new_page(b, stand, scheme, 1400, 900)
            shoot.permission(page)
            items = page.evaluate(CONTROLS, 0)
            unnamed = [i for i in items if not i["name"]]
            check(not unnamed, f"{scheme} 1400: {len(items)} controls, every one has a name" + (f" â€” unnamed: {unnamed[:6]}" if unnamed else ""))
            page.evaluate("() => document.activeElement && document.activeElement.blur()")
            seen, noring = 0, []
            for i in range(70):
                if i == 35:                                    # the terminal keeps Tab for Claude Code: start again in the inspector
                    page.evaluate("() => document.querySelector('.desk .prow').focus()")
                page.keyboard.press("Tab")
                r = page.evaluate("""() => { const el=document.activeElement; if(!el||el===document.body) return null;
                  if(el.closest('.xterm')) return {skip:true};
                  const host=el.id==='in'?el.closest('.field'):el;          // the composer's ring is drawn on its field
                  const cs=getComputedStyle(host); const ring=(cs.outlineStyle!=='none'&&parseFloat(cs.outlineWidth)>=2)||(cs.boxShadow&&cs.boxShadow!=='none');
                  return {ring, fv:el.matches(':focus-visible'), what:el.tagName+'#'+el.id+'.'+String(el.className).slice(0,30)+' '+(el.textContent||'').trim().slice(0,20)}; }""")
                if not r or r.get("skip"):
                    continue
                seen += 1
                if not r["ring"]:
                    noring.append(r["what"])
            check(seen >= 20 and not noring, f"{scheme} 1400: {seen} stops by Tab, each with a visible ring" + (f" â€” none on: {noring[:5]}" if noring else ""))
            check(not errs, f"{scheme} 1400: no page errors {errs[:3]}")
            ctx.close()

        # ---- reduced motion: the voice line holds still while he thinks; without it, it moves
        for reduced in (True, False):
            ctx, page, errs = shoot.new_page(b, stand, "light", 1400, 900, reduced=reduced)
            page.evaluate("() => { app.classList.add('thinking'); setState('THINKING','on'); }")
            page.wait_for_timeout(300)
            a = page.evaluate("() => document.getElementById('viz').toDataURL()")
            page.wait_for_timeout(400)
            c = page.evaluate("() => document.getElementById('viz').toDataURL()")
            word = page.evaluate("() => document.getElementById('statetext').textContent")
            if reduced:
                check(a == c, f"reduced motion: the voice line holds still while thinking (state word: {word!r})")
            else:
                check(a != c, "full motion: the voice line breathes while thinking")
            ctx.close()
        b.close()
    stand[3].shutdown()
    print(f"{ok} passed, {bad} failed")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
