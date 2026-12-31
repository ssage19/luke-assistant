"""Polish 1.3.1 on the PC page, in a real browser: what the screenshots of the 1.3 / 1.3.1 screens found, each checked
so it cannot come back. The page is this checkout's built index.html (LUKE_PAGE_FILE, else interface/ui/index.html),
opened on a port nobody listens on; every request is answered by shoot131.py's stand-ins (made-up names). Nothing
reaches a running Luke.

    python t_polish131_page.py        (the system Python, which has Playwright)
"""
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import shoot131 as S  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

ok, fails, errors = 0, [], []


def check(c, what):
    global ok
    if c:
        ok += 1
        print("ok   " + what, flush=True)
    else:
        fails.append(what)
        print("FAIL " + what, flush=True)


def until(page, fn, t=6.0):
    end = time.time() + t
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:  # noqa: BLE001
            pass
        page.wait_for_timeout(100)
    return False


def open_page(br, w, h, scheme="light"):
    S.MODE["today"] = "full"
    ctx = br.new_context(viewport={"width": w, "height": h}, color_scheme=scheme, service_workers="block")
    ctx.add_init_script(S.INIT.replace("%SCHEME%", scheme))
    ctx.route("**/*", S.standin)
    ctx.route_web_socket(re.compile(".*"), S.ws_route)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(S.BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof deskView==='function' && typeof CFG!=='undefined' && CFG && document.getElementById('deskSeg')._on", timeout=40000)
    return ctx, page


COLOR = "v => { const e=document.createElement('span'); e.style.color='var('+v+')'; document.body.append(e); const c=getComputedStyle(e).color; e.remove(); return c; }"

with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)

    # ================================================================ wide (1440)
    ctx, page = open_page(br, 1440, 900)
    page.evaluate("deskView('today')")
    check(until(page, lambda: page.is_visible("#td-next") and page.locator("#td-setup").count() == 1, 8), "Today shows, with Getting set up")

    # 1. Today's headings and the changes view's header share the class .tdh: neither restyles the other
    hd = page.evaluate("(()=>{const s=getComputedStyle(document.getElementById('tdh-next')); return [s.borderBottomWidth, s.borderBottomStyle, s.display]})()")
    check(hd[1] == "none" or hd[0] == "0px", f"a Today heading has no hairline under it ({hd})")
    dh = page.evaluate("""(()=>{ const r=document.createElement('div'); r.className='tdr'; r.innerHTML='<div class="tdh"><span class="tdt">x</span></div>';
        document.body.append(r); const s=getComputedStyle(r.firstChild); const o=[s.borderBottomStyle, s.paddingTop, s.paddingLeft, s.display, s.fontWeight];
        r.remove(); return o; })()""")
    check(dh[0] == "solid" and dh[1] == "8px" and dh[2] == "12px" and dh[3] == "flex", f"the changes view's header keeps its own look ({dh})")

    # 2. a task row: the check and the words on one line, not a tall row with the words at the top
    tr = page.evaluate("""(()=>{ const r=document.querySelector('#td-tasks .tdrow'); const c=r.querySelector('.tdcheck').getBoundingClientRect(),
        t=r.querySelector('.tdtitle').getBoundingClientRect(); return [r.getBoundingClientRect().height, Math.abs((c.top+c.bottom)/2-(t.top+t.bottom)/2)]; })()""")
    check(tr[0] <= 66 and tr[1] <= 4, f"a task row is one line high with its check beside the words ({tr})")

    # 3. Getting set up: words in full, the button under them, one filled button
    st = page.evaluate("""(()=>{ const rows=[...document.querySelectorAll('#td-setup .tdsetrow')];
        const fill=getComputedStyle(document.querySelector('.cbtn.go') || document.body).backgroundColor;
        return rows.map(r=>{ const s=r.querySelector('.tdsub'), t=r.querySelector('.tdtitle'), b=r.querySelector('.tdsetgo');
          return {id:r.dataset.item, cut:s.scrollWidth>s.clientWidth+1 || t.scrollWidth>t.clientWidth+1,
                  under: b ? b.getBoundingClientRect().top >= s.getBoundingClientRect().bottom-1 : null,
                  filled: b ? getComputedStyle(b).backgroundColor===getComputedStyle(document.querySelector('#tdAddIn').form.querySelector('.tdaddgo')).backgroundColor : null}; }); })()""")
    check(all(not x["cut"] for x in st), f"no title or line is cut short ({[x['id'] for x in st if x['cut']]})")
    check(all(x["under"] in (None, True) for x in st), f"each button sits under its words ({st})")
    filled = [x["id"] for x in st if x["filled"]]
    check(filled == ["phone"], f"only the first thing still to do has the filled button ({filled})")

    # 4. the side panel's segments: each word on one line
    segs = page.evaluate("[...document.querySelectorAll('#deskSeg [role=tab]')].map(b=>{ const r=document.createRange(); r.selectNodeContents(b); return [b.textContent, r.getClientRects().length, b.getBoundingClientRect().height]; })")
    check(all(s[1] == 1 for s in segs) and all(s[2] >= 44 for s in segs), f"segments on one line each, 44 px high ({segs})")

    # 5. a project or job named in a row is a title
    wt = page.evaluate("[...document.querySelectorAll('#td-proj .tdmain, #td-res .tdmain')].map(m=>getComputedStyle(m.querySelector('.tdtitle')||m).fontWeight)")
    check(wt and all(int(w) >= 600 for w in wt), f"project and job names are titles ({wt})")

    # 6. Today could not be read: his words, Try Again, no stale footer; Try Again reads it again
    S.MODE["today"] = "error"
    page.evaluate("() => { TODAY.doc=null; todayLoad(false, true); }")
    check(until(page, lambda: page.is_visible("#tdRetry")), "a failed read shows Try Again")
    check("I couldn’t read today just now." in page.text_content("#todayBody"), "in his words")
    check(page.text_content("#tdRetry") == "Try Again" and page.evaluate("document.querySelector('.tdfail').getAttribute('role')") == "status",
          "the button in title case; the words are a status")
    check(page.text_content("#todayFoot") == "", "no footer from an older read")
    S.MODE["today"] = "full"
    page.click("#tdRetry")
    check(until(page, lambda: page.is_visible("#td-next"), 6), "Try Again reads Today again")

    # 7. the Record: "Your words" in sentence case
    page.evaluate("deskView('record')")
    check(until(page, lambda: "Your words: “always allow npm test in heron yard”" in page.text_content("#recordCard"), 6), "the Record says “Your words:”")
    page.evaluate("deskView('work')")

    # 8. the cards: a result's dot matches its word
    page.evaluate("async () => { try{ await wbLoad(); }catch(e){} cardsRender(); }")
    check(until(page, lambda: page.locator(".lcard.k-result").count() == 1, 6), "a result card")
    dot = page.evaluate("(()=>{ const w=document.querySelector('.lcard.k-result .lcw'); return [getComputedStyle(w).color, getComputedStyle(w,'::before').backgroundColor]; })()")
    check(dot[1] == page.evaluate(COLOR, "--green-text") and dot[0] == dot[1], f"the result's dot is green like its word ({dot})")

    # 9. Copy back: the button in title case; a size in the system font
    page.evaluate("() => wbSheet(wbJob('w1a2b3c'))")
    check(until(page, lambda: page.is_visible("#wbGo")), "the Copy Back sheet opens")
    check(page.text_content("#wbGo") == "Copy 2 Files Back", f"its button in title case ({page.text_content('#wbGo')})")
    ff = page.evaluate("getComputedStyle(document.querySelector('.wbsize')).fontFamily")
    check("mono" not in ff.lower() and "consolas" not in ff.lower(), f"a size is not in monospace ({ff[:40]})")
    page.evaluate("() => wbSheetClose()")
    check(not errors, f"no page errors ({errors[:3]})")
    ctx.close()

    # ================================================================ narrow (390): Today's footer never sits on the list
    ctx, page = open_page(br, 390, 844, "dark")
    page.evaluate("showView('today')")
    check(until(page, lambda: page.is_visible("#td-next"), 8), "the Today tab shows Today")
    page.wait_for_timeout(600)
    ov = page.evaluate("""(()=>{ const secs=[...document.querySelectorAll('#todayBody > .tdsec')]; const last=secs[secs.length-1].getBoundingClientRect();
        const f=document.getElementById('todayFoot').getBoundingClientRect(); return [Math.round(last.bottom), Math.round(f.top)]; })()""")
    check(ov[1] >= ov[0], f"the footer starts below the last part of the list ({ov})")
    check(page.evaluate("document.documentElement.scrollWidth") <= 390, "no sideways scroll")
    check(not errors, f"no page errors ({errors[:3]})")
    ctx.close()
    br.close()

print(f"{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
