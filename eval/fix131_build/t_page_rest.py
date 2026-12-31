"""The PC page's 1.3.1 review fixes in the wizard, Settings, the zoom and the microphone, with stand-ins for every
request (rest_kit.py: no running Luke, no real microphone, no speech service; made-up names).

    python eval\\fix131_build\\t_page_rest.py [zoom|wizard|reset|share|mic|away ...]   (the system Python: it has Playwright)

  pane    C3 C4  with a session open, every zoom step in five window sizes: a usable terminal, its fold button, and Today,
               Record, the project list and a card's Show come up when asked for
  zoom    P1   every length taken from the window follows Luke's own zoom: at 67 to 200 percent, in four window sizes, the
               message box, Settings' Done and the wizard's buttons are on screen and nothing lies over them
  wizard  W2   Continue that stays says why where it can be seen; W3 OpenRouter's address never reaches the Ollama card
          C6 a saved OpenRouter key is not asked for again; C13 no doubled full stops
  nobody  C7   a settings file that can't be read: the wizard opens where it is put right and says why, and so does the page
  reset   K6 W9 C8  Reset to Defaults resets on the server too, never a key, model or folder, and says so in one short line
  share   K3   the profile is shared only with Claude; Settings names the service that really answers
  mic     V10  the browser's speech service only when he chose it; a missing or busy microphone says so and tries again
  hold    C12  the same words, and one alert, for hold-to-talk and the talk key; unplugged while held
  away    C1 C9  the away-mode words come from the server; Install only when it can put the check in
  small        speed by voice, sharing offered only while Claude answers, Copy Diagnostics' words, cancelling an instruction
  screens round 3: his question's buttons and the last words stay in view, cards with a reply box or many commands, the tab of the
               session shown, one short notice about missing voice input, the section marked in Settings
"""
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rest_kit as K  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

OUT = HERE / "scratch" / "page_rest"
OUT.mkdir(parents=True, exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
fails, passes = [], 0
ONLY = [a for a in sys.argv[1:] if not a.startswith("-")]
SHOTS = "--shots" in sys.argv


def check(ok, name, info=""):
    global passes
    if ok:
        passes += 1
    else:
        fails.append(name)
        print("  FAIL", name, ("  -> " + str(info)[:500]) if info != "" else "", flush=True)


def until(page, js, ms=5000):
    try:
        page.wait_for_function(js, timeout=ms)
        return True
    except Exception:  # noqa: BLE001
        return False


# ------------------------------------------------------------------------------------------------ P1: the zoom
# Whole on screen, and a click in its middle reaches it.
HIT = """sel => { const e=document.querySelector(sel); if(!e || !e.getClientRects().length) return 'not shown';
  const b=e.getBoundingClientRect(), x=(b.left+b.right)/2, y=(b.top+b.bottom)/2, r=n=>Math.round(n);
  if(b.left<-1||b.top<-1||b.right>innerWidth+1||b.bottom>innerHeight+1) return `outside the window: ${[b.left,b.top,b.right,b.bottom].map(r)} in ${innerWidth}x${innerHeight}`;
  const h=document.elementFromPoint(x,y); return h&&(e===h||e.contains(h)||h.contains(e)&&h.closest(sel)) ? '' : 'covered by '+(h?(h.id||h.className||h.tagName):'nothing'); }"""
INSIDE = """sel => { const e=document.querySelector(sel); if(!e || !e.getClientRects().length) return 'not shown'; const b=e.getBoundingClientRect();
  return b.left>=-1&&b.top>=-1&&b.right<=innerWidth+1&&b.bottom<=innerHeight+1 ? '' : `outside: ${[b.left,b.top,b.right,b.bottom].map(Math.round)} in ${innerWidth}x${innerHeight}`; }"""
ZOOMS = (0.67, 0.8, 1, 1.1, 1.25, 1.5, 2)
SIZES = ((1440, 900), (1366, 700), (1000, 800), (390, 844))


def t_zoom(b):
    print("the zoom")
    # a length taken from the window and not divided by the zoom is this fault again (one plain fallback line is allowed)
    for f in sorted((K.UI / "src" / "css").glob("*.css")):
        for n, line in enumerate(re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group().count("\n"), f.read_text(encoding="utf-8"), flags=re.S).splitlines(), 1):
            for m in re.finditer(r"\d(?:vh|vw|dvh|dvw|svh|lvh)\b(?!\s*/\s*var\(--zoom)", line):
                check("height:100vh; height:calc(100dvh / var(--zoom" in line or "height:calc(100vh - var(--pcbar-h)); height:calc(100dvh / var(--zoom" in line,
                      f"{f.name}:{n}: a window length is divided by the zoom", line.strip()[:120])
    web = K.Web(over={"/setup/state": K.setup_state()})
    for w, h in SIZES:
        ctx, pg, errs = K.open_page(b, web, w, h)
        until(pg, "() => WIZ.avail===true")
        pg.evaluate("() => { document.documentElement.style.setProperty('--still','1'); }")
        for z in ZOOMS:
            at = f"{w}x{h} at {round(z * 100)}%"
            pg.evaluate("z => zoomApply(z)", z)
            pg.wait_for_timeout(250)
            for sel, what in (("#in", "the message box"), ("#send", "Send"), ("#gearBtn" if w >= 900 else ".tabbar .tab:last-child", "Settings' button")):
                r = pg.evaluate(HIT, sel)
                check(r == "", f"{what} can be used, {at}", r)
            if w >= 900:
                r = pg.evaluate("() => { const a=document.querySelector('.app').getBoundingClientRect(), p=document.querySelector('.pcbar').getBoundingClientRect(); return [Math.round(a.bottom), Math.round(p.top), innerHeight]; }")
                check(abs(r[0] - r[1]) <= 3, f"the page ends at the bar along the bottom, {at}", r)
            if SHOTS:
                pg.screenshot(path=str(OUT / f"zoom-{w}-{round(z * 100)}-page.png"))
            pg.evaluate("() => showToast('Away mode is off. This is a longer line, to see where it ends up.','good')")
            pg.wait_for_timeout(250)
            r = pg.evaluate(INSIDE, "#toast")
            check(r == "", f"the banner is inside the window, {at}", r)
            pg.evaluate("() => openDrawer(true)")
            pg.wait_for_timeout(420)
            r = pg.evaluate(HIT, "#closeBtn")
            check(r == "", f"Settings' Done can be pressed, {at}", r)
            r = pg.evaluate("() => { const b=document.getElementById('setBody'); b.style.scrollBehavior='auto'; b.scrollTop=1e6; const x=document.getElementById('resetBtn').getBoundingClientRect(); return [Math.round(x.bottom), innerHeight, Math.round(b.getBoundingClientRect().bottom)]; }")
            check(r[0] <= r[1] and r[2] <= r[1] + 1, f"the end of Settings can be reached, {at}", r)
            if SHOTS:
                pg.screenshot(path=str(OUT / f"zoom-{w}-{round(z * 100)}-settings.png"))
            pg.evaluate("() => { openDrawer(false); if(typeof showView==='function' && innerWidth<900) showView('luke'); }")
            pg.wait_for_timeout(300)
            # the wizard, full and as a sheet
            pg.evaluate("() => wizOpen({step:'model'})")
            pg.wait_for_timeout(420)
            for sel in ("#wzNext", "#wzSkip", "#wzBack"):
                r = pg.evaluate(HIT, sel)
                check(r == "", f"the wizard's {sel} can be pressed, {at}", r)
            if SHOTS:
                pg.screenshot(path=str(OUT / f"zoom-{w}-{round(z * 100)}-wizard.png"))
            pg.evaluate("() => { wizClose(); wizSheet('openai_api'); }")
            pg.wait_for_timeout(420)
            for sel in ("#wzNext", "#wzClose"):
                r = pg.evaluate(HIT, sel)
                check(r == "", f"the wizard's sheet: {sel} can be pressed, {at}", r)
            if SHOTS:
                pg.screenshot(path=str(OUT / f"zoom-{w}-{round(z * 100)}-sheet.png"))
            pg.evaluate("() => wizClose()")
            # the palette, the alerts, This PC
            pg.evaluate("() => palOpen()")
            pg.wait_for_timeout(250)
            r = pg.evaluate(INSIDE, ".palbox")
            check(r == "", f"the command palette is inside the window, {at}", r)
            pg.evaluate("() => { palClose(); closeAlerts(); for(let i=0;i<30;i++) notify('Something needs attention, number '+i,'warn','k'+i); document.getElementById('toast').className='toast'; document.getElementById('alertDrop').classList.add('open'); }")
            pg.wait_for_timeout(250)
            r = pg.evaluate(INSIDE, "#alertDrop")
            check(r == "", f"the alerts are inside the window, {at}", r)
            pg.evaluate("() => { closeAlerts(); [...alerts.keys()].forEach(resolveAlert); }")
            if w >= 900:
                pg.evaluate("() => app.classList.add('pcopen')")
                r = pg.evaluate(INSIDE, "#machineCard")
                check(r == "", f"This PC's card is inside the window, {at}", r)
                pg.evaluate("() => app.classList.remove('pcopen')")
            # many things waiting on him: the strip above the box must leave the box usable
            pg.evaluate("""() => { const h=document.getElementById('cards'); h.hidden=false; h.dataset.t='1'; const f=document.createElement('div'); f.id='fakeCards'; f.style.cssText='flex:none;height:1400px'; h.append(f); }""")
            r = pg.evaluate(HIT, "#in")
            check(r == "", f"the message box can be used with many cards waiting, {at}", r)
            pg.evaluate("() => { document.getElementById('fakeCards').remove(); cardsRender(); }")
            # the Copy Back sheet
            pg.evaluate("""() => { const k=document.createElement('div'); k.className='wbback'; k.id='zt'; k.innerHTML='<div class="wbsheet"><h2>x</h2><ul class="wblist">'+'<li class="wbitem">line</li>'.repeat(60)+'</ul><div class="wbfoot"><button class="cbtn" id="ztb">Copy Back</button></div></div>'; document.body.append(k); }""")
            pg.wait_for_timeout(330)
            r = pg.evaluate(HIT, "#ztb")
            check(r == "", f"the Copy Back sheet's button can be pressed, {at}", r)
            pg.evaluate("() => document.getElementById('zt').remove()")
        check(not errs, f"no script errors at {w}x{h}", errs)
        if w == 1440:                                   # kept, and in force again after a reload
            pg.evaluate("() => zoomApply(1.5)")
            pg.wait_for_timeout(200)
            pg.reload()
            until(pg, "() => typeof ZOOM!=='undefined' && ZOOM.v===1.5 && CFG")
            pg.wait_for_timeout(500)
            r = pg.evaluate(HIT, "#in")
            check(r == "", "the message box can be used after a reload at 150%", r)
        ctx.close()


# ------------------------------------------------------------------------------------------------ C3, C4: a session open
PANE_SIZES = ((1440, 900), (1366, 700), (1280, 720), (1000, 800), (390, 844))
WIDTHS = """() => { const w=s=>{ const e=document.querySelector(s); return !e||!e.getClientRects().length?0:Math.round(e.getBoundingClientRect().width/ZOOM.v); };
  return {conv:w('.conv'), term:w('#termPane'), desk:w('.desk'), open:app.classList.contains('withterm')&&!app.classList.contains('tfold'), cls:document.documentElement.className}; }"""
OVERLAP = """() => { const v=[...document.querySelectorAll('#termPane .tctl > *')].filter(e=>e.getClientRects().length).map(e=>e.getBoundingClientRect()).sort((a,b)=>a.left-b.left);
  for(let i=1;i<v.length;i++) if(v[i].left<v[i-1].right-1) return 'the buttons of the pane lie over each other';
  const q=[...document.querySelectorAll('#termSum button')].filter(e=>e.getClientRects().length).map(e=>e.getBoundingClientRect());
  for(let i=0;i<q.length;i++) for(let j=0;j<i;j++) if(q[i].left<q[j].right-1&&q[j].left<q[i].right-1&&q[i].top<q[j].bottom-1&&q[j].top<q[i].bottom-1) return 'the status line lies over itself'; const p=document.getElementById('termPane').getBoundingClientRect();
  return v.length&&v[v.length-1].right>p.right+1?'they run out of the pane':''; }"""
CARDS = {"today": "#todayCard", "record": "#recordCard", "work": "#workCard"}


def t_pane(b):
    print("a session open, zoomed")
    web = K.Web(over={"/setup/state": K.setup_state()})
    for w, h in PANE_SIZES:
        ctx, pg, errs = K.open_page(b, web, w, h)
        ok = until(pg, "() => TERM.tabs.size>0 && app.classList.contains('withterm')", 8000)
        check(ok, f"the stand-in session is open at {w}x{h}")
        for z in pg.evaluate("() => ZOOM_STEPS"):
            at = f"{w}x{h} at {round(z * 100)}%"
            pg.evaluate("z => { termFold(false); deskFold(false); if(innerWidth<900) showView('luke'); zoomApply(z); }", z)
            pg.wait_for_timeout(220)
            for sel, what in (("#in", "the message box"), ("#send", "Send")):
                r = pg.evaluate(HIT, sel)
                check(r == "", f"{what} can be used beside a session, {at}", r)
            if SHOTS:
                pg.screenshot(path=str(OUT / f"pane-{w}-{round(z * 100)}-open.png"))
            if w < 900:                                 # one view at a time: each is there from the tab bar
                x = pg.evaluate(HIT, "#bellBtn")
                check(x == "", f"Alerts can be pressed, {at}", x)
                for v, sel in (("sessions", "#termPane"), ("today", "#todayCard"), ("projects", "#workCard"), ("luke", "#in")):
                    pg.evaluate("v => showView(v)", v)
                    pg.wait_for_timeout(60)
                    check(K.shown(pg, sel), f"the {v} view comes up, {at}")
                    if v == "sessions":
                        x = pg.evaluate(OVERLAP)
                        check(x == "", f"the pane's buttons have room, {at}", x)
                    if SHOTS and v == "sessions":
                        pg.screenshot(path=str(OUT / f"pane-{w}-{round(z * 100)}-sessions.png"))
                continue
            r = pg.evaluate(WIDTHS)
            check(r["open"] and r["term"] >= 278, f"the terminal is wide enough to read, {at}", r)
            check(r["conv"] >= 200, f"and so is the conversation, {at}", r)
            check(r["desk"] == 0 or r["desk"] >= 40, f"the side panel is there whole, as its rail, or not at all, {at}", r)
            for sel, what in (("#termFold", "the pane's fold button"), ("#gearBtn", "Settings' button"), ("#micBtn", "the microphone button")):
                x = pg.evaluate(HIT, sel)
                check(x == "", f"{what} can be pressed, {at}", x)
            x = pg.evaluate(OVERLAP)
            check(x == "", f"the pane's buttons have room, {at}", x)
            # asked for, each of the three comes up, whatever had to make way
            for v, sel in CARDS.items():
                pg.evaluate("v => { termFold(false); }", v)
                pg.wait_for_timeout(40)
                pg.evaluate("v => deskView(v, true)", v)
                pg.wait_for_timeout(60)
                x = pg.evaluate(INSIDE, "#deskTab" + v.capitalize())
                check(K.shown(pg, sel) and x == "", f"{v} comes up when asked for with a session open, {at}", x)
            x = pg.evaluate(HIT, "#termUnfold") if pg.evaluate("() => TERM.fold") else ""
            check(x == "", f"and the session is one press away, {at}", x)
            if SHOTS:
                pg.screenshot(path=str(OUT / f"pane-{w}-{round(z * 100)}-asked.png"))
            if z in (1, 1.5, 2):                        # a card's Show, also with Today in front or the panel folded away
                for pre in ("termFold(false); deskView('today');", "termFold(false); deskFold(true);"):
                    pg.evaluate("() => { " + pre + " termFold(false); boardOpen=null; }")
                    pg.wait_for_timeout(60)
                    r = pg.evaluate("""async () => { const id=[...boardRows.keys()][0]; cardShowRow({row:{id}}); await new Promise(r=>setTimeout(r,120));
                      const el=boardRows.get(id), b=el&&el.getBoundingClientRect(); return [!!el, boardOpen===id, b?Math.round(b.width):0]; }""")
                    check(r[0] and r[1] and r[2] > 100, f"Show on a card shows its row ({pre.split(';')[1].strip()}), {at}", r)
            if z == 1:                                  # at the usual size nothing makes way for anything
                r = pg.evaluate("() => { deskFold(false); termFold(false); deskView('today'); return TERM.fold; }")
                check(r is False, f"at 100% asking for Today leaves the session open, {at}")
        # the rail, where there is room for one, opens the panel
        if w >= 1280:
            pg.evaluate("() => { deskFold(false); zoomApply(1.75); termFold(false); }")
            pg.wait_for_timeout(120)
            x = pg.evaluate(HIT, "#deskOpen")
            check(x == "", f"the side panel's own open button stays in sight when it makes way ({w})", x)
            pg.evaluate("() => document.getElementById('deskOpen').click()")
            pg.wait_for_timeout(120)
            check(pg.evaluate("() => [...document.querySelectorAll('.desk > .card:not(#machineCard)')].some(e=>e.getClientRects().length)"), f"and shows the panel ({w})")
        check(not errs, f"no script errors at {w}x{h}", errs)
        ctx.close()


# ------------------------------------------------------------------------------------------------ W2, W3: the wizard
ROUTER = "https://openrouter.ai/api/v1"
OLLAMA = "http://127.0.0.1:11434/v1"
SEEN = """sel => { const e=document.querySelector(sel); if(!e || !e.textContent.trim() || !e.getClientRects().length) return 'not shown: '+(e?e.textContent:'missing');
  const b=e.getBoundingClientRect(), h=document.elementFromPoint((b.left+b.right)/2,(b.top+b.bottom)/2);
  return b.top>=0&&b.bottom<=innerHeight&&b.right<=innerWidth+1&&h&&(h===e||e.contains(h)) ? '' : `at ${Math.round(b.top)}..${Math.round(b.bottom)} of ${innerHeight}, over it: ${h&&(h.id||h.className)}`; }"""


class Setup:
    """/setup/state, /setup/key and /setup/provider as luke_setup does them: the key and the address belong together."""

    def __init__(self, provider="", **compat):
        self.st = K.setup_state(provider)
        self.st["done"] = bool(provider)
        self.st["claude_code"] = {"installed": True, "signed_in": False, "plan": ""}
        self.st["providers"]["openai_api"]["key_set"] = False
        self.st["providers"]["openai_compatible"].update(compat)
        if compat.get("key_set") and "openrouter" in (compat.get("base_url") or ""):
            self.router()["key_set"] = True
        self.web = K.Web(over={"/setup/state": lambda b: json.loads(json.dumps(self.st)), "/setup/key": self.key, "/setup/provider": self.prov,
                               "/setup/done": {"ok": True}, "/setup/reset": {"ok": True}})
        self.down = set()

    def router(self):                     # the server says on the preset itself whether OpenRouter's key is saved
        return next(p for p in self.st["providers"]["openai_compatible"]["presets"] if p["id"] == "openrouter")

    def key(self, d):
        x = self.st["providers"].get(d.get("provider"))
        if d.get("provider") == "openai_compatible":
            base = d.get("base_url") or ""
            if base in self.down:
                return {"ok": False, "error": "nothing answers there"}
            if "openrouter" in base:
                self.router()["key_set"] = True
                x.update(base_url=ROUTER, key_set=True, connected=True, models=[{"id": "router/one", "name": "Router one"}], model="")
            else:
                x.update(base_url=base, key_set=False, connected=True, models=[{"id": "qwen-standin", "name": "Qwen stand-in"}], model="")
            return {"ok": True, "models": x["models"]}
        x.update(key_set=True, models=[{"id": "gpt-standin-1", "name": "GPT stand-in 1"}])
        return {"ok": True, "models": x["models"]}

    def prov(self, d):
        self.st["provider"] = d["provider"]
        return {"ok": True}

    def posted(self, path):
        return [d for p, d in self.web.posts if p == path]


def t_wizard(b):
    print("the wizard")
    # W2: Continue stays and says why, where he is looking
    for w, h in ((1440, 900), (1366, 700), (390, 844)):
        s = Setup()
        ctx, pg, errs = K.open_page(b, s.web, w, h)
        until(pg, "() => WIZ.open")
        pg.evaluate("() => wizShow('model',0)")
        pg.wait_for_timeout(300)
        for choice, words in (("claude_code", "Sign in first"), ("openai", "save a key first"), ("localserver", "Connect to the server first"), ("local", "Download it first")):
            pg.evaluate("c => { document.getElementById('wzBody').scrollTop=0; wizChoose(c); }", choice)
            pg.click("#wzNext")
            pg.wait_for_timeout(600)
            t = K.text(pg, "#wzModelNote")
            check(words in t and pg.evaluate("() => WIZ.step") == "model", f"Continue says why it stays ({choice})", t)
            r = pg.evaluate(SEEN, "#wzModelNote")
            check(r == "", f"and the reason is in view at {w}x{h} ({choice})", r)
            r = pg.evaluate("""() => { const p=document.querySelector('#wizard .wzpanel:not([hidden])'), v=document.getElementById('wzBody').getBoundingClientRect(), b=p.getBoundingClientRect();
              return b.top<v.bottom-40 && b.bottom>v.top+40 && p.contains(document.activeElement); }""")
            check(r, f"what to do about it is brought into view and has the focus at {w}x{h} ({choice})")
            for sel in ("#wzNext", "#wzSkip"):
                r = pg.evaluate(HIT, sel)
                check(r == "", f"{sel} is still there with the reason shown at {w}x{h} ({choice})", r)
        if SHOTS:
            pg.screenshot(path=str(OUT / f"wizard-note-{w}.png"))
        pg.click("#wzSkip")
        pg.wait_for_timeout(300)
        check(K.text(pg, "#wzModelNote") == "" and pg.evaluate("() => WIZ.step") == "mic", "the reason does not follow him to the next step", K.text(pg, "#wzModelNote"))
        check(not errs, f"no script errors ({w})", errs)
        ctx.close()
    # a refusal by the server is shown the same way
    s = Setup()
    s.st["claude_code"].update(signed_in=True)
    s.web.over["/setup/provider"] = {"ok": False, "error": "the stand-in refused. Try again in a moment."}
    s.web.over["/setup/key"] = {"ok": False, "error": "That key was refused by the service."}
    ctx, pg, errs = K.open_page(b, s.web, 1366, 700)
    until(pg, "() => WIZ.open")
    pg.evaluate("() => { wizShow('model',0); wizChoose('claude_code'); }")
    pg.click("#wzNext")
    pg.wait_for_timeout(500)
    r = pg.evaluate(SEEN, "#wzModelNote")
    check(r == "" and "the stand-in refused" in K.text(pg, "#wzModelNote"), "a refusal by the server is in view too", r + K.text(pg, "#wzModelNote"))
    check(".." not in K.text(pg, "#wzModelNote"), "with one full stop", K.text(pg, "#wzModelNote"))
    pg.evaluate("() => wizChoose('openai')")
    pg.fill("#wz-key", "sk-" + "a" * 40)
    pg.click("#wzSvcSave")
    until(pg, "() => /refused/.test(document.getElementById('wzSvcNote').textContent)")
    check(K.text(pg, "#wzSvcNote").endswith("by the service."), "and under the key", K.text(pg, "#wzSvcNote"))
    ctx.close()
    # Claude Code not installed: the reason names what the button beside it does
    s = Setup()
    s.st["claude_code"]["installed"] = False
    ctx, pg, errs = K.open_page(b, s.web, 1366, 700)
    until(pg, "() => WIZ.open")
    pg.evaluate("() => { wizShow('model',0); wizChoose('claude_code'); }")
    pg.click("#wzNext")
    pg.wait_for_timeout(400)
    r = K.text(pg, "#wzModelNote")
    foc = pg.evaluate("() => document.activeElement.id")
    check("Install Claude Code first" in r and "Sign in" not in r and foc == "wzClaudeInstall", "Claude Code missing: install it first, with the focus there", (r, foc, pg.evaluate("() => [WIZ.prov, wzClaudeInstall.hidden, wzClaudeInstall.disabled]")))
    ctx.close()

    # W3: both orders, with and without a saved OpenRouter key
    for saved in (False, True):
        s = Setup(**({"key_set": True, "connected": True, "base_url": ROUTER, "models": [{"id": "router/one", "name": "Router one"}]} if saved else {}))
        ctx, pg, errs = K.open_page(b, s.web, 1366, 700)
        until(pg, "() => WIZ.open")
        pg.evaluate("() => { wizShow('model',0); wizChoose('openrouter'); }")
        check(pg.evaluate("() => wizSvcUrl()") == ROUTER, f"OpenRouter's card uses OpenRouter's address (key saved: {saved})")
        pg.evaluate("() => wizChoose('localserver')")
        v = pg.evaluate("() => document.getElementById('wz-url').value")
        check(v == OLLAMA, f"the Ollama card shows this PC's address after a look at OpenRouter (key saved: {saved})", v)
        check(pg.evaluate("() => document.getElementById('wzSvcModelF').hidden || ![...document.getElementById('wz-svcmodel').options].some(o=>/router/.test(o.value))"), f"and none of OpenRouter's models (key saved: {saved})")
        pg.click("#wzNext")
        pg.wait_for_timeout(400)
        check(not s.posted("/setup/provider") and pg.evaluate("() => WIZ.step") == "model" and "Connect" in K.text(pg, "#wzModelNote"),
              f"Continue does not go on before that address has answered (key saved: {saved})", [s.posted("/setup/provider"), K.text(pg, "#wzModelNote")])
        pg.click("#wzSvcSave")
        until(pg, "() => /Connected/.test(document.getElementById('wzSvcNote').textContent)")
        pg.click("#wzNext")
        until(pg, "() => WIZ.step==='mic'")
        got = s.posted("/setup/provider")
        check(got == [{"provider": "openai_compatible", "model": "qwen-standin", "base_url": OLLAMA}], f"once connected, that server and its own model are chosen (key saved: {saved})", got)
        # and back: a connected Ollama is not a key for OpenRouter. A key saved for OpenRouter itself is still one
        # (changed on purpose, C6: this expected that key to be asked for again)
        pg.evaluate("() => { wizShow('model',0); wizChoose('openrouter'); }")
        check(pg.evaluate("() => wizSvcUrl()") == ROUTER and ("key is saved" in K.text(pg, "#wzSvcState")) == saved, f"OpenRouter's card after Ollama: its own address, and what is true of its key (key saved: {saved})", K.text(pg, "#wzSvcState"))
        s.web.posts.clear()
        if saved:
            pg.click("#wzSvcSave")
            pg.wait_for_timeout(200)
            r = K.text(pg, "#wz-keyNote")
            check("already saved" in r and not s.posted("/setup/key"), "Check & Save with nothing typed says the key is already there", r)
        pg.click("#wzNext")
        pg.wait_for_timeout(400)
        got = s.posted("/setup/provider")
        if saved:
            check(len(got) == 1 and got[0]["base_url"] == ROUTER and "qwen" not in str(got) and pg.evaluate("() => WIZ.step") == "mic", "Continue takes the saved OpenRouter key", got)
        else:
            check(not got, "a connected Ollama does not pass for an OpenRouter key", got)
        check(not errs, "no script errors", errs)
        ctx.close()
    # an address he typed is kept; another PC's address is not called this PC
    s = Setup()
    s.down.add("http://192.168.1.20:11434/v1")
    ctx, pg, errs = K.open_page(b, s.web, 1366, 700)
    until(pg, "() => WIZ.open")
    pg.evaluate("() => { wizShow('model',0); wizChoose('localserver'); }")
    check("nothing leaves this PC" in K.text(pg, "#wzSvcState"), "a server on this PC: nothing leaves it", K.text(pg, "#wzSvcState"))
    pg.fill("#wz-url", "http://192.168.1.20:11434/v1")
    pg.evaluate("() => document.getElementById('wz-url').dispatchEvent(new Event('blur'))")
    check("nothing leaves this PC" not in K.text(pg, "#wzSvcState") and "192.168.1.20" in K.text(pg, "#wzSvcState"), "a server on another PC is not said to be on this one", K.text(pg, "#wzSvcState"))
    pg.evaluate("() => { wizChoose('openrouter'); wizChoose('localserver'); }")
    check(pg.evaluate("() => document.getElementById('wz-url').value") == "http://192.168.1.20:11434/v1", "the address he typed is kept when he looks at another card")
    pg.click("#wzSvcSave")
    pg.wait_for_timeout(300)
    pg.click("#wzNext")
    pg.wait_for_timeout(300)
    check(not s.posted("/setup/provider"), "a server that did not answer is not chosen")
    # connect one address, then change it: the new one has not answered yet
    pg.fill("#wz-url", OLLAMA)
    pg.click("#wzSvcSave")
    until(pg, "() => /Connected/.test(document.getElementById('wzSvcNote').textContent)")
    pg.fill("#wz-url", "http://127.0.0.1:1234/v1")
    pg.click("#wzNext")
    pg.wait_for_timeout(300)
    check(not s.posted("/setup/provider"), "an address changed after Connect has to be connected again", s.posted("/setup/provider"))
    check(not errs, "no script errors", errs)
    ctx.close()


# ------------------------------------------------------------------------------------------------ C7: nobody chosen
WHY = "I couldn't read my settings file, so I don't know who you chose to answer. Choose in Settings, Model."


def t_nobody(b):
    print("a settings file that can't be read")
    st = K.setup_state("", done=False, provider_error=WHY)
    stats = dict(K.S.make_demo.stats(), model={"mode": "claude", "status": "error", "error": WHY}, model_up=False)
    over = {"/setup/state": lambda d: json.loads(json.dumps(st)), "/stats": stats, "/v1/models": (502, {"error": WHY}), "/setup/done": {"ok": True}}
    for done in (False, True):
        st["done"] = done
        web = K.Web(over=over)
        ctx, pg, errs = K.open_page(b, web, 1366, 700)
        until(pg, "() => WIZ.avail===true && bootNote")
        pg.wait_for_timeout(400)
        log = pg.evaluate("() => document.getElementById('log').innerText")
        check("couldn't read my settings file" in log and "FAST" not in log, f"the conversation says why he can't answer (setup done: {done})", log[-300:])
        if not done:
            r = pg.evaluate("() => [WIZ.open, WIZ.step]")
            check(r == [True, "model"], "the wizard opens where it is put right, not at Hello", r)
            t = K.text(pg, "#wzModelNote")
            check("couldn't read my settings file" in t and "in Settings" not in t, "and says why, for the place he is in", t)
            r = pg.evaluate(SEEN, "#wzModelNote")
            check(r == "", "in view", r)
            if SHOTS:
                pg.screenshot(path=str(OUT / "nobody.png"))
            pg.evaluate("() => wizChoose('openai')")
            check(K.text(pg, "#wzModelNote") == "", "picking a card takes the note away")
        check(not errs, "no script errors", errs)
        ctx.close()
    # a new install, and one whose sign-in has lapsed, start as they did
    for prov, done, step in (("claude_code", False, "hello"),):
        web = K.Web(over={"/setup/state": K.setup_state(prov, done=done, provider_error="Claude Code is not signed in.")})
        ctx, pg, errs = K.open_page(b, web, 1366, 700)
        until(pg, "() => WIZ.open")
        r = pg.evaluate("() => [WIZ.step, document.getElementById('wzModelNote').textContent]")
        check(r == [step, ""], "a new install still starts at Hello", r)
        ctx.close()


# ------------------------------------------------------------------------------------------------ K6, W9: reset
def t_reset(b):
    print("reset to defaults")
    loose = {"channelEnter": True, "quiet_on": False, "wake_for_schedule": True, "connect_local_tools": True, "learn": False,
             "ruleOffers": False, "speak_reminders": False, "brief_morning": "07:30", "workbench_root": "D:\\Jobs", "provider": "claude_code"}
    web = K.Web(over={"/setup/state": K.setup_state()}, prefs=loose)
    ctx, pg, errs = K.open_page(b, web, settings={"takeCharge": True, "askSend": False, "shareProfile": True, "greeting": "none", "careCard": False})
    until(pg, "() => PREFS && PREFS.prefs && document.getElementById('t-takecharge').classList.contains('on')")
    pg.evaluate("() => { zoomApply(1.25); openDrawer(true); document.getElementById('resetBtn').scrollIntoView(); }")
    web.posts.clear()
    pg.click("#resetBtn")
    check(not [p for p in web.posts if p[0] == "/brain/prefs"], "the first press changes nothing")
    check("Every" not in K.text(pg, "#resetBtn"), "the button does not promise every setting", K.text(pg, "#resetBtn"))
    pg.click("#resetBtn")
    until(pg, "() => document.getElementById('resetNote') && document.getElementById('resetNote').textContent.length>20")
    sent = {d.get("key"): d.get("value") for p, d in web.posts if p == "/brain/prefs"}
    check(sent == {"channelEnter": False, "quiet_on": True, "wake_for_schedule": False, "connect_local_tools": False}, "the server switches whose default is the safer side go back, and only those", sent)
    others = [p for p in web.posts if p[0].startswith(("/setup/", "/connect/", "/access", "/phonelink/device", "/phonelink/unpair", "/phonelink/roots", "/update/"))]
    check(not others, "no provider, key, connection, folder or phone is touched", others)
    st = pg.evaluate("""() => ({tc:S.takeCharge, ask:S.askSend, share:S.shareProfile, zoom:ZOOM.v, z:document.documentElement.style.zoom,
      row:document.getElementById('t-takecharge').classList.contains('on'), aria:document.getElementById('t-takecharge').getAttribute('aria-checked'),
      ce:document.getElementById('t-chanenter').classList.contains('on'), care:document.getElementById('t-carecard').classList.contains('on'),
      greet:(document.getElementById('s-greeting')||{}).value, quiet:document.getElementById('t-quiet').classList.contains('on')})""")
    check(st["tc"] is False and st["ask"] is True and st["share"] is False, "this window's settings are back", st)
    check(st["row"] is False and st["aria"] == "false", "Hands-free shows off at once, as it is", st)
    check(st["ce"] is False and st["care"] is True and st["quiet"] is True and st["greet"] in (None, "rundown"), "the other rows show what is so", st)
    check(st["zoom"] == 1 and st["z"] == "", "the zoom is back to 100%", st)
    note = K.text(pg, "#resetNote")
    # one short line in the place he is looking, and no banner (changed on purpose, C8: it was a 95-word list and a banner)
    check(len(note) <= 40 and "defaults" in note, "it says so in one short line", [len(note), note])
    check(pg.evaluate("() => getComputedStyle(document.getElementById('resetNote')).paddingLeft") != "0px", "lined up with the words under the other buttons")
    # changed on purpose (round 3): what it keeps stands under the button before he presses, and is not said again after
    foot = pg.evaluate("() => document.getElementById('resetBtn').nextElementSibling.textContent")
    for w in ("keys", "connections", "folders", "phones"):
        check(w in foot.lower() and w not in note.lower(), f"that {w} are kept is said once, under the button", [foot, note])
    check(not pg.evaluate("() => document.getElementById('toast').classList.contains('show')"), "and no banner about it as well", K.text(pg, "#toast"))
    check(web.prefs["learn"] is False and web.prefs["brief_morning"] == "07:30" and web.prefs["workbench_root"] == "D:\\Jobs", "learning, brief times and the workbench folder are as they were")
    if SHOTS:
        pg.evaluate("() => document.getElementById('resetNote').scrollIntoView({block:'center'})")
        pg.screenshot(path=str(OUT / "reset.png"))
    pg.evaluate("() => openDrawer(false)")
    check(K.text(pg, "#resetNote") == "", "the line goes when Settings closes", K.text(pg, "#resetNote"))
    check(not errs, "no script errors", errs)
    ctx.close()
    # one the server would not take is named; wider quiet hours are never narrowed
    web = K.Web(over={"/setup/state": K.setup_state()}, prefs={"channelEnter": True, "quiet_from": "20:00", "quiet_to": "09:00"})
    web.refuse.add("channelEnter")
    ctx, pg, errs = K.open_page(b, web)
    until(pg, "() => PREFS && PREFS.prefs")
    web.posts.clear()
    pg.evaluate("() => { const x=document.getElementById('resetBtn'); x.click(); x.click(); }")
    until(pg, "() => document.getElementById('resetNote') && document.getElementById('resetNote').textContent.length>20")
    note = K.text(pg, "#resetNote")
    check("couldn’t" in note and "channel warning" in note, "one that did not take is said", note)
    check(web.prefs["quiet_from"] == "20:00" and web.prefs["quiet_to"] == "09:00", "quiet hours longer than the usual ones are not made shorter", web.prefs)
    ctx.close()
    # the server is not there: only what this window keeps was reset, and it says so
    web = K.Web(over={"/setup/state": K.setup_state(), "/brain/prefs": (503, {"error": "down"})})
    ctx, pg, errs = K.open_page(b, web)
    pg.evaluate("() => { const x=document.getElementById('resetBtn'); x.click(); x.click(); }")
    until(pg, "() => document.getElementById('resetNote') && document.getElementById('resetNote').textContent.length>20")
    note = K.text(pg, "#resetNote")
    check("didn’t answer" in note, "a server that does not answer is said", note)
    ctx.close()


# ------------------------------------------------------------------------------------------------ K3: the profile
def t_share(b):
    print("the profile and who answers")
    comp = K.setup_state()["providers"]["openai_compatible"]

    def with_compat(base, **k):
        st = K.setup_state("openai_compatible")
        st["providers"]["openai_compatible"] = dict(comp, base_url=base, connected=True, models=[{"id": "m-1", "name": "M one"}], model="m-1", **k)
        return st
    cases = [
        # state, mode, share on, the profile's text goes, where replies are made, model row
        (K.setup_state("claude_code"), "claude", True, True, "at Anthropic", "sign-in"),
        (K.setup_state("claude_code"), "claude", False, False, "at Anthropic", "sign-in"),
        (K.setup_state("anthropic_api"), "claude", True, True, "at Anthropic", "API key"),
        (K.setup_state("openai_api"), "api", True, False, "at OpenAI", "gpt-standin-1"),
        (K.setup_state("gemini_api"), "api", True, False, "at Google", ""),
        (with_compat(ROUTER, key_set=True), "api", True, False, "at OpenRouter", "m-1"),
        (with_compat("https://models.example/v1"), "api", True, False, "models.example", "m-1"),
        (with_compat(OLLAMA), "api", False, True, "on this PC", "m-1"),
        (K.setup_state("local"), "local:small-7b", False, True, "on this PC", ""),
    ]
    for st, mode, share, goes, where, model in cases:
        base = st["providers"]["openai_compatible"]["base_url"] if st["provider"] == "openai_compatible" else ""
        name = f"{st['provider']} {base} share={share}"
        web = K.Web(over={"/setup/state": st}, mode=mode)
        ctx, pg, errs = K.open_page(b, web, settings={"shareProfile": share})
        until(pg, "() => WIZ.avail===true")
        p = pg.evaluate("() => persona()")
        check(("PROFILE-TEXT" in p) == goes, f"the profile {'goes' if goes else 'stays here'}: {name}", p[-160:])
        check(goes or "Robin" in p, f"he still knows what to call him: {name}")
        pg.evaluate("() => { openDrawer(true); fillAdvanced(); }")
        pg.wait_for_timeout(350)
        rows = pg.evaluate("() => Object.fromEntries([...document.querySelectorAll('#advConfig > div')].map(d=>[d.children[0].textContent, d.children[1].textContent]))")
        w = rows.get("Where replies are made", "")
        check(where in w, f"Advanced says where replies are made: {name}", w)
        check(where == "on this PC" or not w.startswith("on this PC"), f"and never this PC for a service: {name}", w)
        if where != "on this PC":
            said = "your profile is not" not in w and "your profile" in w
            check(said == goes, f"and whether the profile goes: {name}", w)
        check(model in rows.get("Model", "") and (mode == "claude" or "Claude" not in rows.get("Model", "")), f"Advanced names the real model: {name}", rows.get("Model"))
        check(st["provider"] == "local" or "password" not in rows.get("Model server", ""), f"no local model server claimed: {name}", rows.get("Model server"))
        foot = K.text(pg, "#providerFoot")
        if where != "on this PC" and mode != "claude":
            check("profile stays on this PC" in foot, f"Who answers says the profile stays here: {name}", foot)
        check(not errs, f"no script errors: {name}", errs)
        ctx.close()
    # the switch's words, and by voice while another service answers
    web = K.Web(over={"/setup/state": K.setup_state("openai_api")}, mode="api")
    ctx, pg, errs = K.open_page(b, web)
    until(pg, "() => WIZ.avail===true")
    f = pg.evaluate("() => document.getElementById('t-share').closest('.sw').querySelector('.foot').textContent")
    check("only" in f.lower() and "Claude" in f and len(f) <= 90, "the switch says it counts for Claude only", f)
    ask = pg.evaluate("() => DO_ASK.set(['shareProfile', true])")
    check("Claude" in ask and "OpenAI" in ask, "the read-back says it changes nothing while another service answers", ask)
    ctx.close()


# ------------------------------------------------------------------------------------------------ V10: the microphone
def t_mic(b):
    print("the microphone")
    local = {"stt": {"local": True, "model": "parakeet", "models": ["parakeet", "base.en", "small.en"], "label": "Parakeet"}}
    none = {"stt": {"local": False, "model": "", "models": [], "label": ""}}
    mic = "() => ({sr:G.sr, gum:G.gum, on:S.micOn, active:micActive, engine:micEngine, line:document.getElementById('heard').textContent, tip:document.getElementById('micBtn').title, listening:app.classList.contains('listening'), alerts:[...alerts.values()].map(a=>a.text).join(' | ')})"
    state = {"/setup/state": K.setup_state()}
    for err, words in (("NotFoundError", "find a microphone"), ("NotReadableError", "using the microphone"), ("OverconstrainedError", "microphone")):
        web = K.Web(over=state, config=local)
        ctx, pg, errs = K.open_page(b, web, g={"err": err, "msg": "stand-in"})
        pg.evaluate("() => setMicOn(true)")
        pg.wait_for_timeout(700)
        m = pg.evaluate(mic)
        check(m["sr"] == 0, f"{err}: the browser's speech service is not started", m)
        check(words in m["alerts"] and "nothing was sent" in m["alerts"].lower(), f"{err}: he says what is wrong and that nothing was sent", m)
        check(m["on"] and not m["active"] and not m["listening"] and "Listening" not in m["line"], f"{err}: his wish is kept, and nothing says Listening", m)
        check("Private: your voice is transcribed" not in m["tip"], f"{err}: the button's tip does not claim it", m["tip"])
        pg.evaluate("() => { G.err=''; navigator.mediaDevices.dispatchEvent(new Event('devicechange')); }")
        ok = until(pg, "() => micActive && micEngine==='local' && !!micCtx", 4000)
        m = pg.evaluate(mic)
        check(ok and m["sr"] == 0 and not m["alerts"] and "Listening" in m["line"], f"{err}: once there is one he opens it by himself, privately", m)
        check(not errs, f"{err}: no script errors", errs)
        ctx.close()
    # the capture file failing to load is an AbortError too, and must not vanish
    web = K.Web(over=state, config=local)
    ctx, pg, errs = K.open_page(b, web, g={"worklet": False})
    pg.evaluate("() => setMicOn(true)")
    pg.wait_for_timeout(700)
    m = pg.evaluate(mic)
    check(m["sr"] == 0 and "microphone" in m["alerts"] and not m["active"], "a failure called AbortError is said, not swallowed", m)
    pg.evaluate("() => setMicOn(false)")
    # switched off while it was opening: that is not a failure
    pg.evaluate("() => { [...alerts.keys()].forEach(resolveAlert); G.worklet=true; setMicOn(true); setMicOn(false); }")
    pg.wait_for_timeout(700)
    m = pg.evaluate(mic)
    check(not m["alerts"] and not m["active"] and m["line"] == "", "switching it off while it opens says nothing", m)
    pg.evaluate("() => { G.err='NotFoundError'; navigator.mediaDevices.dispatchEvent(new Event('devicechange')); }")
    pg.wait_for_timeout(1100)
    check(pg.evaluate(mic)["alerts"] == "", "and with the microphone off a new device opens nothing")
    ctx.close()
    # pulled out while listening
    web = K.Web(over=state, config=local)
    ctx, pg, errs = K.open_page(b, web)
    pg.evaluate("() => setMicOn(true)")
    until(pg, "() => micActive && !!micCtx")
    pg.evaluate("() => { G.err='NotFoundError'; const t=micStream.getAudioTracks()[0]; t.stop(); t.dispatchEvent(new Event('ended')); }")
    pg.wait_for_timeout(900)
    m = pg.evaluate(mic)
    check("Listening" not in m["line"] and not m["listening"] and "microphone" in m["alerts"] and m["on"] and m["sr"] == 0, "unplugged: he says so and does not go on saying Listening", m)
    pg.evaluate("() => { G.err=''; navigator.mediaDevices.dispatchEvent(new Event('devicechange')); }")
    check(until(pg, "() => micActive && !!micCtx", 4000), "plugged in again: he listens again by himself")
    ctx.close()
    # no private voice input: never the browser's service by itself
    web = K.Web(over=state, config=none)
    ctx, pg, errs = K.open_page(b, web, settings={"micOn": True})
    pg.wait_for_timeout(600)
    m = pg.evaluate(mic)
    check(m["sr"] == 0 and m["gum"] == 0 and not m["listening"], "without private voice input, the switch kept on starts nothing at load", m)
    # changed on purpose (round 3): the line above the message box says it for as long as it is so; no alert, no notice by itself
    check("isn’t installed" in m["line"] and not m["alerts"] and not pg.evaluate("() => $('toast').classList.contains('show')"), "he says private voice input is not installed, in one place", m)
    pg.evaluate("() => { openDrawer(true); fillAdvanced(); }")
    pg.wait_for_timeout(300)
    r = pg.evaluate("() => ({v:document.getElementById('s-stt').value, t:document.getElementById('s-stt').selectedOptions[0].textContent, row:[...document.querySelectorAll('#advConfig > div')].find(d=>d.children[0].textContent==='Voice input').children[1].textContent})")
    check(r["v"] == "local" and "not installed" in r["t"], "Settings shows his real choice and that it is not installed", r)
    check("browser" not in r["row"].lower() and "not installed" in r["row"], "and so does Advanced", r)
    # he chooses it himself
    pg.evaluate("() => { const s=document.getElementById('s-stt'); s.value='browser'; s.dispatchEvent(new Event('change')); }")
    pg.wait_for_timeout(500)
    m = pg.evaluate(mic)
    check(m["sr"] >= 1 and m["engine"] == "browser" and m["listening"], "chosen by him, the browser's service starts", m)
    check(not m["alerts"], "and the notice is taken away", m)
    r = pg.evaluate("() => { fillAdvanced(); return [...document.querySelectorAll('#advConfig > div')].find(d=>d.children[0].textContent==='Voice input').children[1].textContent; }")
    check("leaves the PC" in r, "Advanced says that audio leaves the PC", r)
    check(not errs, "no script errors", errs)
    ctx.close()
    # the browser's service without a microphone stops asking
    web = K.Web(over=state, config=local)
    ctx, pg, errs = K.open_page(b, web, settings={"stt": "browser"}, g={"err": "NotFoundError", "srErr": "audio-capture"})
    pg.evaluate("() => setMicOn(true)")
    pg.wait_for_timeout(1500)
    m = pg.evaluate(mic)
    check(m["sr"] <= 2 and "microphone" in m["alerts"] and not m["listening"] and m["on"], "chosen, but no microphone: said once, not retried for ever", m)
    pg.evaluate("() => { G.err=''; G.srErr=''; navigator.mediaDevices.dispatchEvent(new Event('devicechange')); }")
    check(until(pg, "() => micActive && micEngine==='browser' && app.classList.contains('listening')", 4000), "and tried again when one is connected")
    ctx.close()


# ------------------------------------------------------------------------------------------------ C12: hold to talk
def t_hold(b):
    print("hold to talk and the microphone")
    local = {"stt": {"local": True, "model": "parakeet", "models": ["parakeet", "base.en", "small.en"], "label": "Parakeet"}}
    state = {"/setup/state": K.setup_state(), "/transcribe": {"text": "hello"}}
    look = "() => ({hold:hold.on, holding:app.classList.contains('holding'), listening:app.classList.contains('listening'), line:document.getElementById('heard').textContent, plate:stateRaw(), alerts:[...alerts.entries()].map(([k,a])=>k+': '+a.text), n:alerts.size})"
    pull = "() => { G.err='NotFoundError'; const t=micStream.getAudioTracks()[0]; t.stop(); t.dispatchEvent(new Event('ended')); }"
    for hands in (False, True):
        web = K.Web(over=state, config=local)
        ctx, pg, errs = K.open_page(b, web)
        if hands:
            pg.evaluate("() => setMicOn(true)")
            until(pg, "() => micActive && !!micCtx")
        pg.evaluate("() => { hold.downAt=Date.now(); holdStart('key'); }")
        until(pg, "() => hold.on && !!micCtx")
        check("Listening" in K.text(pg, "#heard"), f"held: he listens (hands-free {hands})")
        pg.wait_for_timeout(600)
        web.posts.clear()
        pg.evaluate(pull)
        pg.wait_for_timeout(500)
        m = pg.evaluate(look)
        check(not m["hold"] and not m["holding"] and not m["listening"] and "Listening" not in m["line"] and "LISTENING" not in m["plate"], f"unplugged while held: nothing says Listening (hands-free {hands})", m)
        check(m["n"] == 1 and m["alerts"][0].startswith("mic: ") and "find a microphone" in m["alerts"][0], f"he says so, once (hands-free {hands})", m)
        check(("try again when" in m["alerts"][0]) == hands, f"and promises to try again only when hands-free is on (hands-free {hands})", m)
        pg.evaluate("() => holdEnd('up')")
        pg.wait_for_timeout(500)
        m = pg.evaluate(look)
        check("catch that" not in m["line"] and not [p for p, d in web.posts if p == "/transcribe"], f"letting go adds nothing (hands-free {hands})", m)
        check(not errs, "no script errors", errs)
        ctx.close()
    # busy, with hands-free on: one alert, in his words, however often the key is held
    web = K.Web(over=state, config=local)
    ctx, pg, errs = K.open_page(b, web, g={"err": "NotReadableError", "msg": "Could not start audio source"})
    pg.evaluate("() => setMicOn(true)")
    until(pg, "() => alerts.size>0")
    for _ in range(2):
        pg.evaluate("async () => { hold.downAt=Date.now(); await holdStart('key'); }")
        pg.wait_for_timeout(100)
    m = pg.evaluate(look)
    check(m["n"] == 1 and "using the microphone" in m["alerts"][0] and "audio source" not in str(m), "busy, and held: still one alert, in plain words", m)
    # it is free again: a hold works, and hands-free comes back by itself
    pg.evaluate("async () => { G.err=''; hold.downAt=Date.now(); await holdStart('key'); }")
    pg.wait_for_timeout(500)
    pg.evaluate("() => holdEnd('up')")
    check(until(pg, "() => !hold.on && micActive && micEngine==='local' && !micWait", 5000), "after a hold that worked, hands-free listens again too", pg.evaluate(look))
    check(pg.evaluate("() => alerts.size") == 0, "and the alert is gone")
    ctx.close()
    # the talk key's eight seconds
    web = K.Web(over=state, config=local)
    ctx, pg, errs = K.open_page(b, web)
    pg.evaluate("() => talkNow()")
    until(pg, "() => talkUntil>0 && !!micCtx")
    pg.evaluate(pull)
    pg.wait_for_timeout(300)
    m = pg.evaluate(look)
    check(not m["listening"] and "Listening" not in m["line"] and "LISTENING" not in m["plate"] and m["n"] == 1, "unplugged during the talk key's eight seconds: he stops saying Listening and says why", m)
    check(not errs, "no script errors", errs)
    ctx.close()


# ------------------------------------------------------------------------------------------------ C1: away mode's words
def t_away(b):
    print("away mode")
    miss = "Away mode is on, but its check isn’t installed, so risky commands won’t wait."
    fine = "Away mode is on: risky commands will ask you before they run."
    look = """() => { const a=document.getElementById('stAway'), t=document.getElementById('t-away'), b=document.getElementById('awayFix');
      return {shown:!a.hidden, tip:a.title, foot:t.closest('.sw').querySelector('small.foot').textContent, fix:!!b && !b.hidden && b.getClientRects().length>0, note:(document.getElementById('awayFixNote')||{}).textContent||''}; }"""
    away = {"on": True, "guard": False, "text": miss, "can_install": True}
    fixes = {"ok": True}

    def set_away(d):
        away["on"] = bool(d.get("on"))
        away["text"] = (fine if away["guard"] else miss) if away["on"] else "Away mode is off."
        return dict(away)

    def fix(d):
        if fixes["ok"]:
            away.update(guard=True, can_install=False, text=fine if away["on"] else "Away mode is off.")
            return {"ok": True, "text": "Installed. Sessions already open pick it up when they start again."}
        return {"ok": False, "text": "Claude Code’s settings file couldn’t be read, so nothing was changed."}

    over = {"/setup/state": K.setup_state(), "/phonelink/inbox": lambda d: {"items": [], "away": dict(away)}, "/phonelink/away": set_away, "/setup/fix": fix,
            "/brain/act": lambda d: dict(set_away({"on": d["args"][0] == "on"}), ok=True)}
    web = K.Web(over=over)
    ctx, pg, errs = K.open_page(b, web)
    pg.evaluate("async () => { await inboxPoll(); openDrawer(true); }")
    pg.wait_for_timeout(400)
    r = pg.evaluate(look)
    check(r["shown"] and miss in r["tip"] and "wait for your answer" not in r["tip"], "the header's tip is the server's sentence", r)
    check("isn’t in place" in r["foot"] and "wait for your yes" not in r["foot"], "Settings does not claim a check that is missing", r)
    check(r["fix"], "an Install button is beside the switch", r)
    if SHOTS:
        pg.evaluate("() => document.getElementById('t-away').scrollIntoView({block:'center'})")
        pg.screenshot(path=str(OUT / "away-missing.png"))
    # it fails: said, and still offered
    fixes["ok"] = False
    web.posts.clear()
    pg.click("#awayFix")
    until(pg, "() => /couldn’t be read/.test((document.getElementById('awayFixNote')||{}).textContent||'')")
    r = pg.evaluate(look)
    check([d for p, d in web.posts if p == "/setup/fix"] == [{"id": "away_guard"}], "Install asks the server for the away check's fix", web.posts)
    check("couldn’t be read" in r["note"] and r["fix"], "a failure is said and can be tried again", r)
    fixes["ok"] = True
    pg.click("#awayFix")
    until(pg, "() => { const b=document.getElementById('awayFix'); return !b || b.hidden; }")
    r = pg.evaluate(look)
    check(not r["fix"] and "Installed" in r["note"], "installed: the button goes and he says so", r)
    check("wait for your yes" in r["foot"] and fine in r["tip"], "and the words are the ones that hold now", r)
    # pressed in Settings: the switch and the line under it say it, no banner over them as well (round 3)
    pg.evaluate("() => { $('toast').className='toast'; $('toast').textContent=''; }")
    pg.click("#t-away")
    until(pg, "() => !document.getElementById('t-away').classList.contains('on')")
    pg.click("#t-away")
    until(pg, "() => document.getElementById('t-away').classList.contains('on')")
    check(K.text(pg, "#toast") == "", "the switch in Settings brings no banner", K.text(pg, "#toast"))
    # from the header: the banner is the server's sentence
    pg.evaluate("async () => { await awayToggle(); }")
    check(K.text(pg, "#toast") == "Away mode is off.", "off: the server's words", K.text(pg, "#toast"))
    away.update(guard=False, can_install=True)
    pg.evaluate("async () => { await awayToggle(); }")
    check(K.text(pg, "#toast") == miss, "on without the check: the banner says so", K.text(pg, "#toast"))
    pg.wait_for_timeout(300)
    # by voice
    pg.evaluate("async () => { await inboxPoll(); }")
    ask = pg.evaluate("() => DO_ASK.set(['away', false])")
    check("no longer wait" not in ask and ask.endswith("?"), "the read-back claims nothing that was not so", ask)
    away["guard"] = True
    away["text"] = fine
    pg.evaluate("async () => { await inboxPoll(); }")
    ask = pg.evaluate("() => DO_ASK.set(['away', false])")
    check("no longer wait" in ask, "with the check in, it says what is lost", ask)
    away.update(on=False, guard=False, text="Away mode is off.")
    pg.evaluate("async () => { await inboxPoll(); await settingVerb(['away','on'], false, 'away mode on', ''); }")
    said = pg.evaluate("() => history[history.length-1].content")
    check(miss in said, "switched on by voice: the answer is the server's sentence", said)
    # hooks switched off in Claude Code: Install could do nothing, so it is not offered, and the server's sentence stands
    off = "Away mode is on, but hooks are switched off in Claude Code, so risky commands won't wait for you."
    away.update(on=True, guard=False, can_install=False, text=off)
    pg.evaluate("async () => { await inboxPoll(); }")
    r = pg.evaluate(look)
    check(r["foot"] == off and not r["fix"], "no Install where it can't help, and the reason instead", r)
    away.update(on=False, text="Away mode is off.")
    pg.evaluate("async () => { await inboxPoll(); }")
    r = pg.evaluate(look)
    check(not r["fix"] and "Install" not in r["foot"] and "wait for your yes" not in r["foot"], "off: still no Install and no promise", r)
    # an older server that does not say: nothing is claimed either way
    pg.evaluate("() => { IB.away={on:true}; statusArea(); }")
    r = pg.evaluate(look)
    check(not r["fix"] and "wait for your yes" not in r["foot"] and "wait for your answer" not in r["tip"], "no word from the server: no claim, no button", r)
    check(all(len(x) <= 90 for x in (r["foot"],)), "the footnote is short", r)
    check(not errs, "no script errors", errs)
    ctx.close()


# ------------------------------------------------------------------------------------------------ the hand-overs
def t_small(b):
    print("small things")
    web = K.Web(over={"/setup/state": K.setup_state(), "/update/diagnostics": {"text": "## LUKE diagnostics"}, "/brain/act": {"ok": True, "text": "Done."}})
    ctx, pg, errs = K.open_page(b, web)
    until(pg, "() => WIZ.avail===true")
    # speed: every step of the slider, by voice, is a change that took
    r = pg.evaluate("""async () => { const bad=[], el=document.getElementById('s-rate'), r=regOf('rate');
      for(let v=parseFloat(el.min); v<=parseFloat(el.max)+1e-9; v+=parseFloat(el.step)){ const x=setParse(r, v.toFixed(2)), ok=await setApply(r, x); if(ok!==true||Math.abs(S.rate-v)>.001) bad.push([v.toFixed(2), x, ok, S.rate]); } return bad; }""")
    check(r == [], "every speaking speed asked for by voice is taken as done", r)
    pg.evaluate("async () => { await setApply(regOf('rate'),'1'); await settingVerb(['rate','1.2'], false, 'speak a bit faster', ''); }")
    r = pg.evaluate("() => [history[history.length-1].content, S.rate]")
    check("couldn’t" not in r[0] and r[1] == 1.2, "and he says it is done", r)
    pg.evaluate("async () => { await settingVerb(['rate','1.20'], false, 'speed 1.2', ''); }")
    r = pg.evaluate("() => history[history.length-1].content")
    check("already 1.2" in r, "the same speed again is already so", r)
    # sharing is offered to the model as a setting only while Claude answers
    check("shareProfile" in pg.evaluate("() => settingsCtx()"), "Claude answers: sharing can be changed by voice")
    pg.evaluate("() => { WIZ.st.provider='openai_api'; }")
    check("shareProfile" not in pg.evaluate("() => settingsCtx()"), "another service answers: it is not offered")
    pg.evaluate("() => { WIZ.st.provider=''; }")
    n = len([1 for p, d in web.posts if p == "/brain/warm"])
    pg.evaluate("() => claudeWarm(true)")
    pg.wait_for_timeout(150)
    check(len([1 for p, d in web.posts if p == "/brain/warm"]) == n, "nobody chosen: no Claude is started in advance")
    # Copy Diagnostics
    pg.evaluate("async () => { WIZ.st.provider='claude_code'; navigator.clipboard.writeText=async()=>{}; await copyDiagnostics(); }")
    t = K.text(pg, "#toast")
    check("log" in t and "already taken out" not in t and "copied" in t and len(t) < 170, "Copy Diagnostics says what the report keeps and asks not to add the log", t)
    # the cross beside a scheduled instruction is his yes
    web.posts.clear()
    pg.evaluate("() => { schedRender([{id:'0123456789', line:'Tell Heron Yard to test', next_label:''}]); document.querySelector('#schedList .schedx').click(); }")
    pg.wait_for_timeout(200)
    got = [d for p, d in web.posts if p == "/brain/act"]
    check(got and got[0].get("confirmed") is True and got[0].get("args") == ["0123456789"], "cancelling an instruction with its cross says it is his yes", got)
    check(not errs, "no script errors", errs)
    ctx.close()


# ------------------------------------------------------------------------------------------------ round 3: what is on screen
class Day(K.Web):
    """One project that can ask, one session that can be at a prompt, and a reply that is whatever the test says."""

    def __init__(self, ask=False, **k):
        super().__init__(**k)
        self.reply, self.ui = "Fine.", ""
        D = K.S.make_demo
        self.board = [dict(json.loads(json.dumps(D.BOARD[i])), state="done", questions=[], question="", ask_id="") for i in D.ORDER]
        self.term = json.loads(json.dumps(D.TERM))
        self.away = {"on": False}
        self.over.update({"/setup/state": K.setup_state(), "/board": lambda d: {"projects": self.board, "hours": 24}, "/brain/care/claim": {"card": None},
                          "/term/state": lambda d: {"ok": True, "seq": 5, "up": True, "sessions": list(self.term.values())},
                          "/phonelink/inbox": lambda d: {"items": [], "away": dict(self.away)}, "/brain/tasks": {"seq": 1, "tasks": [], "fired": [], "unsaid": []}})
        if ask:
            self.ask("Deploy to staging first?", "a1")

    def ask(self, q, ask_id):
        self.board[0].update(state="needs_you" if q else "running", questions=[q] if q else [], question=q, ask_id=ask_id, age_s=1)

    def route(self, rt):
        p = rt.request.url.split("?")[0]
        if p == K.BASE + "/v1/chat/completions":
            return rt.fulfill(status=200, content_type="text/event-stream", body="data: " + json.dumps({"choices": [{"delta": {"content": self.reply}}]}) + "\n\ndata: [DONE]\n\n")
        if p == K.BASE + "/stats" and self.ui:
            s = K.S.make_demo.stats()
            s.update(today={"seq": 1, "brief_due": 0}, phone={"paired": 0, "seq": 0, "up": True, "handoff": 0}, ui=self.ui)
            return K.S.js(rt, s)
        return super().route(rt)


FILL = "() => { for(let i=0;i<9;i++) localReply('And now '+i+'?','It is fourteen degrees and dry, with a light wind from the west. Rain comes in after lunch.'); }"
LEFT = "() => { const l=$('log'); return Math.round(l.scrollHeight-l.scrollTop-l.clientHeight); }"
ROW = """() => { const r=[...document.querySelectorAll('#log .askrow')].pop(); if(!r) return 'none'; const L=$('log').getBoundingClientRect();
  return [...r.children].map(a => { const b=a.getBoundingClientRect(), hit=document.elementFromPoint(b.left+b.width/2, b.top+b.height/2); return b.bottom<=L.bottom+1 && b.top>=L.top-1 && !!hit && (hit===a||a.contains(hit)); }); }"""
CARDS_SEEN = """() => { const H=$('cards').getBoundingClientRect(); return [...document.querySelectorAll('#cards .lcard')].filter(e=>e.getClientRects().length && !/^Result/.test(e.innerText)).map(e=>({text:e.innerText.replace(/\\s+/g,' '),
  btns:[...e.querySelectorAll('.cbtn')].filter(b=>b.getClientRects().length).map(b=>{ const r=b.getBoundingClientRect(), c=getComputedStyle(b); return {t:b.textContent, blue:c.backgroundColor===getComputedStyle(document.querySelector('#send')).backgroundColor, seen:r.top>=H.top-1&&r.bottom<=H.bottom+1}; }),
  box:!!e.querySelector('.lcin input'), cmds:[...e.querySelectorAll('.lccmds li')].map(l=>l.textContent)})); }"""
LOOK = "async () => { document.activeElement.blur(); await refreshBoard(); await termRefresh(); cardsRender(); }"


def t_screens(b):
    print("what is on screen")
    # his question's buttons, from every place that asks one: pressable at once, in a conversation that fills its area
    asks = {"Send it?": "() => { pendingSend={text:'Deploy',name:'Heron Yard'}; sendRow(localReply('','To Heron Yard: “Deploy”. Send it?')); }",
            "an action": "() => { askDo('end',['Heron Yard'],''); }",
            "may he read": "() => { askRow(localReply('','That folder is closed to me. May I read it?')); }",
            "which session": "() => { pickRow('',[{id:'a',name:'Heron Yard',cwd:'D:\\\\a',connected_s:3},{id:'b',name:'Tern Quay',cwd:'D:\\\\b',connected_s:9}],'x','Two are open.'); }",
            "which name": "() => { pickName('',[{name:'Heron Yard'},{name:'Tern Quay'}],()=>{}); }",
            "opening": "() => { pendingStart={folder:'D:\\\\Work\\\\Heron Yard'}; startRow(localReply('','Shall I open it?'),'D:\\\\Work\\\\Heron Yard','Open'); }",
            "Undo": "() => { setUndoBtn(localReply('','Done: speech speed 1.2.'),[]); }"}
    for w, h, z in ((1440, 900, 1), (390, 844, 1.5)):
        web = Day(ask=True)
        ctx, pg, errs = K.open_page(b, web, w, h, settings={"askSend": True})
        pg.evaluate("z => zoomApply(z)", z)
        pg.evaluate(LOOK)
        pg.evaluate(FILL)
        for name, js in asks.items():
            pg.evaluate(js)
            pg.wait_for_timeout(350)
            r = pg.evaluate(ROW)
            check(r != "none" and all(r), f"{w} px at {z}: the buttons of '{name}' are on screen", r)
        web.reply = "[[do: end | Heron Yard]]\n[[do: end | Kestrel Forge]]"
        pg.fill("#in", "tidy up")
        pg.click("#send")
        pg.wait_for_timeout(1300)
        r = pg.evaluate(ROW)
        check(pg.evaluate("() => !!pendingDo && pendingDo.verb==='many'") and all(r), f"{w} px at {z}: and of several questions at once", r)
        # scrolled up to read: buttons added below do not move him
        pg.evaluate("() => { $('log').scrollTop=40; }")
        pg.wait_for_timeout(100)
        pg.evaluate("() => { setUndoBtn([...document.querySelectorAll('#log .msg.assistant .body')].pop(),[]); }")
        check(pg.evaluate("() => $('log').scrollTop") == 40, f"{w} px at {z}: scrolled up to read, he is left there")
        check(not errs, "no script errors", errs)
        ctx.close()
    # a card arrives, a reply box opens, a long message is typed: the last words stay in view
    web = Day()
    ctx, pg, errs = K.open_page(b, web)
    pg.evaluate(FILL)
    pg.wait_for_timeout(200)
    web.ask("Deploy to staging first, or straight to production?", "a1")
    pg.evaluate(LOOK)
    pg.wait_for_timeout(500)
    check(pg.evaluate(LEFT) < 2 and pg.evaluate("() => !$('cards').hidden"), "a card arrives: the last reply is still in view", pg.evaluate(LEFT))
    pg.fill("#in", "one\ntwo\nthree\nfour\nfive")
    pg.wait_for_timeout(200)
    check(pg.evaluate(LEFT) < 2, "a long message is typed: so it is", pg.evaluate(LEFT))
    pg.fill("#in", "")
    pg.evaluate("() => { $('log').scrollTop=60; }")
    pg.wait_for_timeout(100)
    web.ask("", "")
    pg.evaluate(LOOK)
    pg.wait_for_timeout(2900)
    pg.evaluate("() => cardsRender()")
    web.ask("Shall I merge it?", "a2")
    pg.evaluate(LOOK)
    pg.wait_for_timeout(300)
    check(pg.evaluate("() => $('log').scrollTop") == 60, "scrolled up to read, cards come and go without moving him", pg.evaluate("() => $('log').scrollTop"))
    # an open reply box: Send is the one blue button, and nothing offers to open it again
    pg.evaluate("() => { $('log').scrollTop=1e9; }")
    pg.click("#cards .cbtn:has-text('Reply')")
    pg.fill("#cards .lcin input", "Yes, and tag it")
    c = pg.evaluate(CARDS_SEEN)[0]
    check([x["t"] for x in c["btns"]] == ["Send", "Yes", "No", "Show"] and [x["t"] for x in c["btns"] if x["blue"]] == ["Send"], "the box is open: one blue button, no second Reply", c["btns"])
    # the page would reload itself for an update: not under half an answer
    pg.evaluate("() => { window.MARK=1; document.activeElement.blur(); uiVer='before'; }")
    web.ui = "after"
    pg.wait_for_timeout(4500)
    check(pg.evaluate("() => window.MARK===1 && $('cards').querySelector('.lcin input').value==='Yes, and tag it'"), "an update waits for a half-written answer")
    web.ui = ""
    # the question goes: the card says so once, in its title, and goes as soon as the words are cleared
    said = pg.evaluate("() => [...document.querySelectorAll('#log .qline')].filter(e=>/answered/.test(e.textContent)).length")
    web.ask("", "")
    pg.evaluate(LOOK)
    pg.wait_for_timeout(3000)
    pg.evaluate("() => cardsRender()")
    c = pg.evaluate(CARDS_SEEN)
    check(len(c) == 1 and "isn’t asking that any more" in c[0]["text"] and "is asking" not in c[0]["text"] and "Needs you" not in c[0]["text"] and not c[0]["btns"], "gone under his words: the title says so and nothing contradicts it", c)
    pg.click("#cards .lcin input")
    pg.fill("#cards .lcin input", "")
    pg.evaluate("() => cardsRender()")
    check(pg.evaluate(CARDS_SEEN) == [], "cleared, it goes, with the cursor still in the box", pg.evaluate(CARDS_SEEN))
    check(pg.evaluate("() => [...document.querySelectorAll('#log .qline')].filter(e=>/answered/.test(e.textContent)).length") == said, "and nothing claims he answered it")
    check(not errs, "no script errors", errs)
    ctx.close()
    # many commands: every one can be read, and Allow and Deny are in view
    for w, h, z in ((1440, 900, 1), (1366, 700, 1.5), (390, 844, 1.5)):
        web = Day()
        ctx, pg, errs = K.open_page(b, web, w, h)
        pg.evaluate("z => zoomApply(z)", z)
        web.term["kf"].update(state="prompt", prompt=dict(K.S.make_demo.PERMISSION, sig="s2", command=" && ".join(f"npm run part{i}" for i in range(16)) + " && git push --force origin main"))
        pg.evaluate(LOOK)
        pg.wait_for_timeout(400)
        c = next(x for x in pg.evaluate(CARDS_SEEN) if "17 commands" in x["text"] or "commands" in x["text"])
        check(len(c["cmds"]) == 17 and "push --force" in c["cmds"][-1], f"{w} px at {z}: seventeen commands are seventeen", len(c["cmds"]))
        check([x["t"] for x in c["btns"]] == ["Allow", "Deny", "Open"] and all(x["seen"] for x in c["btns"]), f"{w} px at {z}: with their buttons in view", c["btns"])
        # and the tab of the session on screen is in its bar
        if w < 900:
            pg.evaluate("() => showView('sessions')")
        for t in ("hy", "kf", "hy"):
            pg.evaluate("t => termActivate(t,{focus:false})", t)
            pg.wait_for_timeout(150)
            r = pg.evaluate("() => { const a=document.querySelector('#termTabs .on').getBoundingClientRect(), q=$('termTabs').getBoundingClientRect(); return [Math.round(Math.min(a.right,q.right)-Math.max(a.left,q.left)), Math.round(Math.min(a.width,q.width))]; }")
            check(r[0] >= r[1] - 1, f"{w} px at {z}: the tab of the session shown ({t}) is in view", r)
        check(not errs, "no script errors", errs)
        ctx.close()
    # voice input that isn't there: one short notice when he presses, inside a narrow page; none by itself; how to add it is in Settings
    for w, h, z in ((1440, 900, 1), (390, 844, 1.5)):
        web = Day(config={"stt": {"local": False, "model": "", "models": [], "label": ""}})
        ctx, pg, errs = K.open_page(b, web, w, h)
        pg.evaluate("z => { zoomApply(z); window.T=[]; const s=showToast; showToast=function(t,...a){ T.push(t); return s.call(this,t,...a); }; }", z)
        pg.click("#micBtn")
        pg.wait_for_timeout(500)
        r = pg.evaluate("() => { const t=$('toast').getBoundingClientRect(), k=document.querySelector('#toast .tact').getBoundingClientRect(); return {T, h:t.height, inside:k.right<=t.right&&k.bottom<=t.bottom&&t.right<=innerWidth, alerts:alerts.size, line:$('heard').textContent}; }")
        check(r["T"] == ["Private voice input isn’t installed, so I’m not listening."] and r["inside"] and r["h"] < h / 4 and not r["alerts"], f"{w} px at {z}: said once, short, its button inside", r)
        check("isn’t installed" in r["line"], "and the line above the message box keeps saying it", r)
        pg.reload()
        pg.wait_for_function("() => typeof CFG!=='undefined' && CFG && $('heard').textContent!==''")
        pg.wait_for_timeout(600)
        check(pg.evaluate("() => S.micOn && !$('toast').classList.contains('show')"), "opening the page again brings no notice", K.text(pg, "#toast"))
        check("setup.py" in pg.evaluate("() => $('s-stt').parentNode.querySelector('.foot').textContent"), "Settings says how to add it")
        ctx.close()
    # Settings: the section he pressed is the one marked; the side panel's fold button keeps its place
    web = Day()
    ctx, pg, errs = K.open_page(b, web)
    pg.evaluate("() => openDrawer(true)")
    pg.wait_for_timeout(300)
    for sec, name in (("secAdvanced", "Advanced"), ("secMemory", "Memory"), ("secVoice", "Voice")):
        if not pg.query_selector(f"#setNav button[data-sec={sec}]"):
            continue
        pg.click(f"#setNav button[data-sec={sec}]")
        pg.wait_for_timeout(900)
        check(pg.evaluate("() => document.querySelector('#setNav button.on').textContent.trim()") == name, f"pressed {name}: {name} is marked", pg.evaluate("() => document.querySelector('#setNav button.on').textContent"))
    pg.hover("#setBody")
    pg.mouse.wheel(0, 9000)
    pg.wait_for_timeout(500)
    check(pg.evaluate("() => document.querySelector('#setNav button.on').textContent.trim()") == "Advanced", "scrolled to the end himself: the last is marked")
    pg.evaluate("() => openDrawer(false)")
    at = "() => { const f=$('deskFold').getBoundingClientRect(), h=document.querySelector('#workCard .mhead').getBoundingClientRect(), t=document.querySelector('#workCard .ttl').getBoundingClientRect(); return [Math.round(h.right-f.right), Math.round((f.top+f.bottom)/2-(t.top+t.bottom)/2)]; }"
    seen = []
    for s in ("done", "running", "needs_you"):
        for r in web.board:
            r.update(state=s, questions=["Which one?"] if s == "needs_you" else [], ask_id="x")
        pg.evaluate(LOOK)
        seen.append(pg.evaluate(at))
    check(all(abs(x[0]) <= 6 and abs(x[1]) <= 3 for x in seen), "the fold button stands at the end of the title's row, whatever the count says", seen)
    check(not errs, "no script errors", errs)
    ctx.close()


def main():
    tm = threading.Timer(900, lambda: (print("TIMEOUT", flush=True), os._exit(3)))
    tm.daemon = True
    tm.start()
    t0 = time.time()
    with sync_playwright() as pw:
        b = K.launch(pw)
        for name, fn in (("pane", t_pane), ("zoom", t_zoom), ("wizard", t_wizard), ("nobody", t_nobody), ("reset", t_reset), ("share", t_share), ("mic", t_mic),
                         ("hold", t_hold), ("away", t_away), ("small", t_small), ("screens", t_screens)):
            if ONLY and name not in ONLY:
                continue
            try:
                fn(b)
            except Exception as e:  # noqa: BLE001
                check(False, f"{name}: stopped by {type(e).__name__}", str(e)[:400])
        b.close()
    print(f"{passes} passed, {len(fails)} failed, {time.time() - t0:.0f} s")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
