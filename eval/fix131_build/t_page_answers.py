"""An answer reaches the question it was given to, on the PC page (1.3.1 audit fixes: B1, B2, B3, B4, B12, F1, F1b, I1,
W7, P2, Q2; round 2: A3, A6, A8, A9, A10, A12). A real browser, this checkout's built page (LUKE_PAGE_FILE, else interface/ui/index.html) on a port nobody
listens on: every request is answered here, so nothing reaches a running Luke. A spoken turn enters at
transcribeUtterance (the transcriber is a stand-in); his voice is a flag, and what he would say aloud is kept in SAID.

    python t_page_answers.py [part ...]        parts: no open yes words when gate refuse asks inbox cards   (the system Python, with Playwright)
"""
import ast
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
ROOT = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "ui").is_dir())
sys.path.insert(0, str(ROOT / "eval" / "demo"))
import make_demo  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

UI = ROOT / "interface" / "ui"
PAGE = Path(os.environ.get("LUKE_PAGE_FILE") or UI / "index.html")
BASE = "http://127.0.0.1:18861"
HY, KF, TQ = r"D:\scratch\Heron Yard", r"D:\scratch\Kestrel Forge", r"D:\scratch\Tern Quay"
CH = [{"id": "ch-hy", "name": "Heron Yard", "cwd": HY, "connected_s": 300, "session": "aa11"},
      {"id": "ch-kf", "name": "Kestrel Forge", "cwd": KF, "connected_s": 200, "session": "bb22"}]
PARTS = sys.argv[1:]
ok, fails, errors = 0, [], []
R = {}


def fresh_state():
    R.update(reply="Fine.", chat=[], acts=[], sent=[], posts=[], prompts=None, linked=None, aliases=[], act=None, answer=None, reply_answer=None,
             inbox=[], term=[], next=None, board=[project("aa11", "Heron Yard", HY), project("bb22", "Kestrel Forge", KF)])


def project(pid, name, folder, **kw):
    return {"id": pid, "sid": pid, "name": name, "folder": folder, "state": "done", "age_s": 50, "questions": [], "summarised": True, **kw}


def asking(pid, name, folder, q, ask_id):
    return project(pid, name, folder, state="needs_you", questions=[q], question=q, ask_id=ask_id)


def check(c, what):
    global ok
    if c:
        ok += 1
        print("ok   " + what, flush=True)
    else:
        fails.append(what)
        print("FAIL " + what, flush=True)


def J(rt, o, status=200):
    rt.fulfill(status=status, content_type="application/json", body=json.dumps(o))


def route(rt):
    u = urlparse(rt.request.url)
    if u.scheme in ("data", "blob"):
        return rt.fallback()
    if f"{u.scheme}://{u.netloc}" != BASE:
        return rt.abort()
    p, post = u.path, rt.request.method == "POST"
    if p == "/":
        return rt.fulfill(status=200, content_type="text/html; charset=utf-8", body=PAGE.read_bytes())
    if not post and (UI / p[1:]).is_file():
        return rt.fulfill(status=200, path=str(UI / p[1:]))
    if p == "/v1/chat/completions":
        R["chat"].append(rt.request.post_data_json)
        return rt.fulfill(status=200, headers={"Content-Type": "text/event-stream"}, body="data: " + json.dumps(
            {"choices": [{"delta": {"content": R["reply"]}}]}) + "\n\ndata: [DONE]\n\n")
    if p == "/brain/act":
        d = rt.request.post_data_json
        R["acts"].append(d)
        return J(rt, R["act"](d) if R["act"] else {"ok": True, "text": "Done (" + d["verb"] + ")."})
    if p == "/brain/context":
        return J(rt, {"text": "[LIVE SYSTEM CONTEXT]\n", **({} if R["prompts"] is None else {"prompts": R["prompts"]})})
    if p == "/session_send":
        R["sent"].append(rt.request.post_data_json)
        return J(rt, {"ok": True, "name": next((c["name"] for c in CH if c["id"] == R["sent"][-1].get("to")), "Tern Quay")})
    if p in ("/phonelink/answer", "/phonelink/reply", "/term/answer"):
        R["posts"].append((p, rt.request.post_data_json))
        if p == "/term/answer" and R["next"]:
            R["term"], R["next"] = R["next"], None
        a = R["reply_answer"] if p == "/phonelink/reply" else R["answer"]
        return J(rt, a or {"ok": True, "text": "Done. Passed on."}, 409 if (a or {}).get("error") in ("stale", "not_sent") else 200)
    if p == "/phonelink/away":
        return J(rt, {"ok": True, "on": True, "guard": False, "text": "Away mode is on, but its check is not installed."})
    if p == "/session_started":
        return J(rt, {"known": True, "linked": R["linked"]})
    if p == "/session_start":
        return J(rt, {"ok": True, "tag": "t1", "name": "Tern Quay", "folder": TQ, "mode": "new", "session": ""})
    if p == "/session_target":
        q = parse_qs(u.query).get("q", [""])[0].lower()
        hit = next((c for c in CH if c["name"].lower() in q or c["cwd"].lower() == q), None)
        return J(rt, {"folder": hit["cwd"], "name": hit["name"], "linked": True, "running": False} if hit
                 else {"folder": TQ, "name": "Tern Quay", "linked": False, "running": False})
    if p.startswith(("/setup/", "/update/")):
        return J(rt, {"error": "not_found"}, 404)
    if p == "/brain/memory":
        return J(rt, {"aliases": R["aliases"], "notes": [], "corrections": []})
    own = {"/board": {"projects": R["board"], "hours": 24}, "/channels": {"channels": CH},
           "/term/state": {"ok": True, "seq": 0, "up": True, "sessions": R["term"]}, "/phonelink/inbox": {"items": R["inbox"], "away": {"on": False}},
           "/brain/tasks": {"seq": 1, "tasks": [], "fired": [], "unsaid": []}, "/phonelink/state": {"devices": [], "code": "", "settings": {}}}
    if p in own:
        return J(rt, own[p])
    if post:
        return J(rt, {"ok": True})
    J(rt, make_demo.answer(p, parse_qs(u.query), {}) or {})


INIT = """try{ delete window.BroadcastChannel; }catch(e){}
localStorage.setItem('luke.settings', JSON.stringify({voiceOn:true, micOn:false, watch:false, v:4}));
localStorage.setItem('luke.takeCharge','2'); localStorage.setItem('luke.onboarded','1'); localStorage.setItem('luke.lastBrief',String(Date.now()));"""


def part(name):
    return not PARTS or name in PARTS


def until(pg, js, t=5.0):
    end = time.time() + t
    while time.time() < end:
        if pg.evaluate(js):
            return True
        pg.wait_for_timeout(60)
    return False


def hush(pg):
    """He has finished speaking."""
    pg.evaluate("speaking=false; ttsBusy=false; ttsDone()")


def settle(pg, more=150):
    pg.wait_for_timeout(120)
    until(pg, "!busy && sttPending===0 && !(typeof ASK_ACTS!=='undefined'&&ASK_ACTS)", 6)
    pg.wait_for_timeout(more)


def hear(pg, words, over=False, blocks=14, name=False):
    """One utterance. over: his voice is in the room. name: with his name in front."""
    if not over:
        hush(pg)
    pg.evaluate("""([w,over,b])=>{ micActive=true; window.HEARD=w; if(!over) followUntil=Date.now()+8000;
      if(over){ speaking=true; echoText='Something he is still saying about the harbour.'; nowSaying={text:'Something he is still', prev:''}; }
      return transcribeUtterance(new Array(b+40).fill(new Float32Array(512)), over, b, false, Date.now()); }""",
                [("Luke, " if name else "") + words, over, blocks])
    settle(pg)


def say(pg, words):
    """Typed. The same path a spoken turn takes from send() on."""
    hush(pg)
    pg.evaluate("t=>send(t)", words)
    settle(pg)


def clean(pg, take=False):
    fresh_state()
    pg.evaluate("""t=>{ window._skew=0; Date.now=window._now; lastSent=null; if(typeof ctxPrompts!=='undefined') ctxPrompts=null; stop(); dropOpen(); opening=null; queuedTell=null; pendingFor=null; compose=null; pendingAnswer=null; WRAP.pending=null;
      S.takeCharge=t; S.askSend=true; S.micOn=true; S.brain=true; S.barge=true; $('log').innerHTML=''; history=[]; SAID.length=0; TOASTS.length=0; sessLog=[]; lastTurn=null; armed=false; followUntil=0;
      focusP=null; CARDS.pressed.clear(); window.__trigWaiting=[]; }""", take)
    pg.evaluate("async()=>{ await refreshBoard(); await termRefresh(); cardsRender(); await inboxPoll(); }")


MSG = "[[do: tell | Heron Yard | Delete the old branch.]]"


def ask_send(pg, take=False):
    clean(pg, take)
    R["reply"] = MSG
    say(pg, "tell heron yard to delete the old branch")
    until(pg, "!!pendingSend", 4)
    hush(pg)
    R["reply"] = "MODEL"
    R["chat"].clear()


def ask_do(pg, lines="[[do: end | Heron Yard]]", said="close heron yard", take=False):
    clean(pg, take)
    R["reply"] = lines
    say(pg, said)
    until(pg, "!!pendingDo", 4)
    hush(pg)
    R["reply"] = "MODEL"
    R["chat"].clear()


def st(pg):
    return pg.evaluate("""({send:pendingSend&&pendingSend.text, act:pendingDo&&pendingDo.verb, quiet:[...document.querySelectorAll('#log .qline')].map(e=>e.innerText.replace(/\\s+/g,' ')), open:openQ(), last:([...history].reverse().find(m=>m.role==='assistant')||{}).content||'',
      rows:document.querySelectorAll('#log .askrow:not(.done)').length, toasts:TOASTS.slice(), said:SAID.slice()})""")


def why(pg):
    """What would hold a question open just now, for a failed line."""
    return pg.evaluate("({history:history.slice(-3).map(m=>m.role[0]+': '+String(m.content).slice(0,90)), left:askList().map(x=>[x.kind, Math.round((Date.now()-x.o.qt)/1000)]), busy, speaking, ttsBusy, acts:typeof ASK_ACTS==='undefined'?0:ASK_ACTS, hearing:hearingYou(), hidden:document.hidden, stt:sttPending})")


def left(s):
    """The quiet lines that say something was let go. (They were toasts until round 2 of 1.3.1: one quiet line, A10.)"""
    return [t for t in s["quiet"] if "Left " in t]


def later(pg, ms):
    pg.evaluate("ms=>{ const d=(window._skew||0)+ms; window._skew=d; Date.now=()=>window._now()+d; }", ms)


def t_no(pg):
    print("--- B1: a no is a no, whichever of the silencing words says it")
    ways = [("quiet, no name", False, False), ("quiet, named", False, True), ("over him, no name", True, False), ("over him, named", True, True)]
    table = [(w, "closes", "closes") for w in ("cancel", "never mind", "ok never mind", "please cancel", "no", "cancel that")] + \
            [("stop", "closes", "stands"), ("wait", "closes", "stands"), ("hold on", "closes", "stands"), ("hold on a second", "closes", "stands"),
             ("thanks", "stands", "stands"), ("that's all", "stands", "stands"), ("be quiet", "stands", "stands")]
    for w, quiet, over in table:
        got = []
        for how, ov, nm in ways:
            ask_send(pg)
            hear(pg, w, ov, 30 if w == "hold on a second" else 14, nm)
            s, want = st(pg), over if ov else quiet
            right = (not s["send"] and "Nothing was sent" in s["last"]) if want == "closes" else (bool(s["send"]) and not R["chat"])
            if want == "closes":
                R["reply"] = "MODEL"
                hear(pg, "ok", name=True)
                right = right and not R["sent"]
            got.append((how, right, s))
        bad = [(h, s) for h, r, s in got if not r]
        check(not bad, f"{w!r}: {quiet} his question in quiet, {over} over his voice, with and without his name {bad if bad else ''}")
    # with nothing open they only silence him
    for w in ("cancel", "never mind", "stop", "thanks", "that's all"):
        clean(pg)
        hear(pg, w, True)
        hear(pg, w, False, name=True)
        check(not R["chat"] and not pg.evaluate("history.length"), f"{w!r} with nothing open only silences him")
    ask_do(pg)
    hear(pg, "never mind")
    hear(pg, "ok", name=True)
    check(not R["acts"], f"'never mind' to 'Close Heron Yard session?' leaves it ({R['acts']})")
    clean(pg)
    pg.evaluate("p=>answerPrompt(p)", asking("aa11", "Heron Yard", HY, "Delete it?", "q1"))
    hear(pg, "never mind")
    check(not pg.evaluate("!!pendingAnswer"), "'never mind' ends the wait for an answer to a project")
    clean(pg)
    pg.evaluate("startCompose('Heron Yard','', '')")
    hear(pg, "the first half of it")
    hear(pg, "never mind")
    check(not pg.evaluate("!!compose") and not R["sent"], "'never mind' ends what he is taking down")
    # a yes over his voice without his name still confirms nothing; with it, or in quiet, it does
    for w in ("yes", "ok", "send it", "yes please", "ok later", "sure"):
        ask_send(pg)
        hear(pg, w, True)
        check(not R["sent"] and st(pg)["send"] is not None and not R["chat"], f"{w!r} over his voice without his name: nothing sent, the question stands")
    for w, ov, nm in (("yes", False, False), ("yes", False, True), ("yes", True, True)):
        ask_send(pg)
        hear(pg, w, ov, name=nm)
        check(len(R["sent"]) == 1, f"'yes' {'over him' if ov else 'in quiet'}{', named' if nm else ''}: sent")
    ask_do(pg)
    hear(pg, "yes", True)
    check(not R["acts"] and st(pg)["act"] == "end", "a nameless yes over his voice closes no session")


def t_open(pg):
    print("--- B2: a question answers to its own yes, and does not stand for ever")
    asked = "To Heron Yard: “Delete the old branch.” Send it?"
    ask_send(pg)
    check(st(pg)["open"] == asked, f"openQ is the asking line ({st(pg)['open']!r})")
    R["reply"] = "It is sunny. Do you want tomorrow too?"
    say(pg, "what is the weather like")
    s = st(pg)
    check("Delete the old branch" in json.dumps(R["chat"][-1], ensure_ascii=False) and "YOUR OPEN QUESTION" in json.dumps(R["chat"][-1]), "the model still saw the question during that turn")
    # changed on purpose (A10): it used to be kept and offered again, aloud, up to twice; now it is let go at once
    check(not s["send"] and not s["open"] and not s["rows"] and len(left(s)) == 1, f"talked past: let go, its buttons off, one quiet line ({s})")
    hear(pg, "yes please")
    check(not R["sent"], f"'yes please' to his newer question sends nothing ({R['sent']})")
    check(len(R["chat"]) == 2, "it goes to the model")
    # never put again by himself, aloud or on screen, however long it is quiet (A10; it was offered twice before)
    ask_send(pg)
    R["reply"] = "It is sunny."
    pg.evaluate("SAID.length=0")
    said0 = len(st(pg)["last"])
    for _ in range(2):
        say(pg, "what is the weather like")
        again = until(pg, "!!pendingSend", 3.5)
        hush(pg)
        check(not again, "a message talked past is not offered again")
    s = st(pg)
    check(said0 and not any("Heron Yard" in t for t in s["said"]) and not any("Heron Yard" in t for t in s["toasts"]) and left(s) == ["Left unsent: the message for Heron Yard."],
          f"one quiet line says it was left, nothing aloud and no notice beside it ({s})")
    check(not R["sent"], "nothing was sent")
    # any other question is let go at the end of the turn
    ask_do(pg)
    R["reply"] = "It is sunny. Do you want tomorrow too?"
    say(pg, "what is the weather like")
    s = st(pg)
    check(not s["act"] and not s["open"] and any("Close Heron Yard session?" in t for t in left(s)), f"another question talked past is let go, said quietly ({s})")
    hear(pg, "yes please")
    check(not R["acts"], "a yes to the newer question closes nothing")
    # time alone
    for how, f in (("Send it?", ask_send), ("Close…?", ask_do)):
        f(pg)
        st(pg)                            # the page stamps a new question at its next tick, or when it is looked at: before the clock is moved
        later(pg, 115000)
        pg.wait_for_timeout(900)
        s = st(pg)
        check(bool(s["send"] or s["act"]), f"{how} stands for two minutes")
        hush(pg)                          # a question is never let go while he speaks, nor within 15 s of it
        later(pg, 20000)
        until(pg, "!pendingSend && !pendingDo && !!document.querySelector('#log .qline')", 4)
        s = st(pg)
        check(not s["send"] and not s["act"] and not s["rows"] and len(left(s)) == 1 and not s["toasts"], f"{how} is let go after them, with one quiet line ({s['quiet']}, {s['toasts']}, {why(pg)})")
        R["reply"] = "MODEL"
        hear(pg, "yes please", name=True)
        check(not R["sent"] and not R["acts"], f"{how}: a yes afterwards does nothing")
    # the model's confirm, and a confirm over his voice
    ask_send(pg)
    R["reply"] = "[[do: confirm]]"
    say(pg, "yeah, get on with that one then would you")      # reworded: the old words are a plain yes now
    check(len(R["sent"]) == 1, "words the model reads as a yes still send it")
    ask_send(pg)
    R["reply"] = "[[do: confirm]]"
    pg.evaluate("overHim=true; heardNamed=true; void send('yeah get on with that one then would you', undefined, true); overHim=false")
    settle(pg, 700)
    check(not R["sent"] and st(pg)["send"], "one said over his voice sends nothing and leaves the question standing")
    # his words began with a yes and Claude wrote the same action again instead of confirming it: it is done, not asked twice (A8)
    for words, line, n in (("yes, that would be marvellous", MSG, 1), ("yes, marvellous, but call it urgent", "[[do: tell | Heron Yard | Delete the old branch, it is urgent.]]", 0)):
        ask_send(pg)
        R["reply"] = line
        say(pg, words)
        s = st(pg)
        check(len(R["sent"]) == n and bool(s["send"]) == (not n), f"{words!r}, and Claude writes the tell again: {'sent, no second question' if n else 'a changed message is read back'} ({R['sent']}, {s['send']!r})")
    ask_do(pg)
    R["reply"] = "[[do: end | Heron Yard]]"
    say(pg, "yes, that would be marvellous")
    check(len(R["acts"]) == 1 and R["acts"][0].get("yes") is True and not st(pg)["act"], f"the same with a session to close ({R['acts']})")
    ask_do(pg)
    R["reply"] = "[[do: end | Heron Yard]]"
    pg.evaluate("overHim=true; heardNamed=false; void send('yes, that would be marvellous', undefined, true); overHim=false")
    settle(pg, 700)
    check(not R["acts"], f"said over his voice without his name, it closes nothing ({R['acts']})")
    # the buttons under a question act on that question's own message, never on a newer one
    ask_send(pg)
    pg.evaluate("window._old=[...document.querySelectorAll('#log .askrow')].pop(); pendingSend={id:'ch-kf', name:'Kestrel Forge', text:'Push it.', at:Date.now()}")
    pg.evaluate("_old.children[0].click()")
    settle(pg)
    check(not R["sent"] and pg.evaluate("!!pendingSend&&pendingSend.name") == "Kestrel Forge", f"an old Send button sends no newer message ({R['sent']})")
    pg.evaluate("_old.children[1].click()")
    check(pg.evaluate("!!pendingSend&&pendingSend.name") == "Kestrel Forge", "and an old Cancel does not drop it")
    # another instruction instead of a yes: the message left behind is said, in one quiet line
    ask_send(pg)
    R["reply"] = "[[do: end | Kestrel Forge]]"
    say(pg, "close kestrel forge please")
    s = st(pg)
    check(not s["send"] and left(s) == ["Left unsent: the message for Heron Yard."], f"a new instruction in its place: one quiet line ({s['quiet']}, {s['toasts']})")
    # a newer question of his ends the older one; its buttons stay
    ask_send(pg)
    pg.evaluate("askDo('end',['Heron Yard'],'')")
    pg.wait_for_timeout(600)
    s = st(pg)
    check(s["act"] == "end" and not s["send"] and s["rows"] == 1 and s["open"] == "Close Heron Yard session?", f"a newer question replaces it ({s})")
    pg.click("#log .askrow:not(.done) .askbtn.yes")
    settle(pg)
    check([a["verb"] for a in R["acts"]] == ["end"] and not R["sent"], "its Yes button does its own thing")
    # a window still opening: the two minutes start when it links
    clean(pg)
    R["reply"] = "[[do: tell | Tern Quay | Run the tests.]]"
    pg.evaluate("projects=[{name:'Tern Quay', cwd:%s}]" % json.dumps(TQ))
    say(pg, "tell tern quay to run the tests")
    if until(pg, "!!pendingStart", 3):
        say(pg, "yes")
    pg.evaluate("st=>{ if(!pendingSend){ opening=Object.assign({tag:'t1',mode:'new',t:Date.now(),confirmed:false,straight:false,more:[],done:false,failed:false,slow:false,name:'Tern Quay'},{folder:st, msg:'Run the tests.'}); localReply('','To Tern Quay: “Run the tests.” Send it?'); pendingSend={opening, name:'Tern Quay', text:'Run the tests.', at:Date.now()}; watchOpening(opening); } }", TQ)
    hush(pg)
    later(pg, 200000)
    pg.wait_for_timeout(1500)
    check(st(pg)["send"] == "Run the tests.", "a message whose window is still opening is not timed out")
    R["linked"] = {"id": "ch-tq"}
    until(pg, "pendingSend&&pendingSend.id==='ch-tq'", 5)
    later(pg, 100000)
    pg.wait_for_timeout(1000)
    check(st(pg)["send"] == "Run the tests.", "its two minutes start when it links")
    later(pg, 25000)
    pg.wait_for_timeout(1000)
    check(not st(pg)["send"], "and end like any other")
    pg.evaluate("projects=[]")


def t_yes(pg):
    print("--- B3: a yes with a change in it is not the yes")
    changes = ("yes but make it six", "sure, but tomorrow", "ok later", "yes, at six instead", "ok tell me the time", "yes, but not that one", "sure, not that one",
               "ok read me my mail", "yes, six", "ok, Kestrel Forge", "please tell me the time", "yes, tomorrow", "ok add milk")
    plain = ("yes", "Yes, proceed", "yes, perceive.", "yes please, Luke", "ok", "sure", "go ahead", "yes, do it now", "yes, go ahead", "ok great")
    for t in changes:
        ask_send(pg)
        say(pg, t)
        s1 = list(R["sent"])
        ask_do(pg)
        say(pg, t)
        check(not s1 and not R["acts"] and len(R["chat"]) == 1, f"{t!r}: neither sent nor closed; the model reads it ({s1} {R['acts']} {len(R['chat'])})")
    for t in plain:
        ask_send(pg)
        say(pg, t)
        s1 = len(R["sent"])
        ask_do(pg)
        say(pg, t)
        check(s1 == 1 and len(R["acts"]) == 1, f"{t!r} is a yes to both ({s1} {len(R['acts'])})")
    for t in ("go ahead and do it", "yes, close it", "yes, close heron yard", "sure, why not"):
        ask_do(pg)
        say(pg, t)
        check(len(R["acts"]) == 1, f"{t!r} closes it")
    ask_do(pg, "[[do: remind | at five | call the garage]]", "remind me at five to call the garage")
    say(pg, "yes, at five")
    check(len(R["acts"]) == 1, "'yes, at five' to a question about five is a yes")
    # to open a session
    for t, n in (("ok later", 0), ("yes, but a new one", 0), ("yes, open it", 1), ("start it", 1)):
        clean(pg)
        pg.evaluate("()=>{ window._opened=0; window._os=window._os||openSession; openSession=async()=>{ window._opened++; }; }")
        pg.evaluate("()=>{ void startCommand('', 'Tern Quay', true, false, null, {confirm:true}); }")
        until(pg, "!!pendingStart", 4)
        R["reply"] = "MODEL"
        say(pg, t)
        check(pg.evaluate("_opened") == n, f"{t!r} to 'Open Tern Quay?': opened {n}")
    pg.evaluate("()=>{ openSession=window._os; }")
    # several at once: naming one of them is not a yes to all
    two = "[[do: end | Heron Yard]]\n[[do: end | Kestrel Forge]]"
    for t, n in (("yes, heron yard", 0), ("yes, just the first one", 0), ("yes, do them all", 2), ("yes", 2)):
        ask_do(pg, two, "close those two for me")
        say(pg, t)
        settle(pg, 300)
        check(len(R["acts"]) == n, f"{t!r} to a grouped question: {n} done ({[a['args'] for a in R['acts']]})")
    # with Claude deciding switched off, the same words
    ask_do(pg)
    pg.evaluate("S.brain=false; TERM.perm=null")
    say(pg, "yes but make it six")
    check(not R["acts"], "the same with S.brain off")


def t_words(pg):
    print("--- A3, A8: the yes-and-no rule, typed, by voice in quiet, and over his voice with and without his name")
    ways = [("typed", None, False), ("in quiet", False, False), ("over him, named", True, True), ("over him, no name", True, False)]

    def tell(w, over, name):
        say(pg, w) if over is None else hear(pg, w, over, name=name)

    def reach(ask, w):
        out = []
        for how, over, name in ways:
            ask(pg)
            tell(w, over, name)
            settle(pg)
            out.append((how, len(R["sent"]) + len(R["acts"]), st(pg), len(R["chat"])))
        return out

    away = lambda p: ask_do(p, "[[do: away | off]]", "what does away mode do")  # noqa: E731
    skip = lambda p: ask_send_of(p, "Skip the old tests and stop the build.")  # noqa: E731
    for ask, what, words in ((ask_send, "Send it?", ("yes send it", "yes, go on then")), (ask_do, "Close…?", ("yes end it",)), (away, "Away mode off?", ("yes turn it off",))):
        for w in words:
            got = reach(ask, w)
            check(all(n == 1 and not c for _, n, s, c in got[:3]), f"{w!r} to {what}: done, typed, in quiet and with his name ({[(h, n, c) for h, n, s, c in got[:3]]})")
            h, n, s, c = got[3]
            check(not n and not c and bool(s["send"] or s["act"]), f"{w!r} over his voice without his name: nothing, and {what} stands ({n}, {c})")
    for ask, what, words in ((skip, "Send it?", ("ok wait", "ok skip it", "ok drop it", "ok leave that", "not now")), (ask_do, "Close…?", ("ok skip it", "not now")), (away, "Away mode off?", ("ok leave that",))):
        for w in words:
            got = reach(ask, w)
            stay = w == "ok wait"                 # over his voice a bare "wait" only silences him, as before (20-microphone.js)
            check(all(not n and not c and not s["send"] and not s["act"] for _, n, s, c in (got[:2] if stay else got)), f"{w!r} to {what}: a no each time ({[(h, n, c, s['send'], s['act']) for h, n, s, c in got]})")
            check(not any(n for _, n, s, c in got), f"{w!r}: nothing done in any of the ways")
    for w in ("no, tell Kestrel Forge to run the tests", "ok leave that and read me my mail"):
        got = reach(skip, w)
        check(all(not n and not s["send"] and c == 1 for _, n, s, c in got), f"{w!r}: the question closes and the sentence is an ordinary turn ({[(h, n, c, s['send']) for h, n, s, c in got]})")
        check("YOUR OPEN QUESTION" not in json.dumps(R["chat"][-1:]), "  with no question left in view")
    for w in ("ok later", "yes, if the tests pass"):
        ask_send(pg)
        say(pg, w)
        check(not R["sent"] and len(R["chat"]) == 1 and "YOUR OPEN QUESTION" in json.dumps(R["chat"][-1]), f"{w!r}: Claude reads it with the question in view")
    # typed only: the sentences t_phone_words.py runs on the phone's reader, on the page's own (askAnswer): the two agree
    words = json.loads((ROOT / "eval" / "fix131_build" / "fixtures" / "answer_words.json").read_text(encoding="utf-8"))
    got = pg.evaluate("""d=>{ const mk=q=>{ const [h,m]=q.args||[]; if(q.verb==='tell') return {kind:'send', o:{name:h, text:m, q:`To ${h}: “${m}” Send it?`}};
        if(q.verb==='open') return {kind:'start', o:{name:h, q:`Open ${h}?`}}; if(q.verb==='many') return {kind:'do', o:{verb:'many', items:q.items, q:'These need your yes. Shall I do them?'}};
        return {kind:'do', o:{verb:q.verb, args:q.args, q:DO_ASK[q.verb](q.args)}}; };
      const Q=Object.entries(d.questions).map(([k,q])=>[k,mk(q)]); return Object.keys(d.sentences).map(s=>[s, Q.map(([k,x])=>[k, askAnswer(s,x)])]); }""", words)
    wrong = []
    for w, row in got:
        for k, a in row:
            want = words["sentences"][w]
            want = want if isinstance(want, str) else want.get(k, want[""])
            if {"more": "no+more", "": "other"}.get(a, a) != want:
                wrong.append((w, k, a, want))
    check(len(got) >= 200 and not wrong, f"the shared table, {len(got)} sentences to {len(words['questions'])} questions, as on the phone ({len(wrong)} wrong: {wrong[:12]})")
    # whole turns: spoken in quiet, none of these carries anything out; the model reads them with the question in view
    answer = lambda p: ask_do(p, "[[do: answer | Heron Yard | yes]]", "sort the yard out")  # noqa: E731
    drop = lambda p: ask_do(p, "[[do: unwhen | Heron Yard]]", "how is it going")  # noqa: E731
    for ask, w in ((ask_send, "send it to me"), (ask_send, "send me that"), (ask_send, "tell me that"), (answer, "let me"), (answer, "let it be"), (drop, "ok now what"), (ask_do, "i'm good thanks")):
        ask(pg)
        hear(pg, w)
        check(not R["sent"] and not R["acts"] and len(R["chat"]) == 1 and "YOUR OPEN QUESTION" in json.dumps(R["chat"][-1]), f"{w!r}: nothing done, Claude reads it ({R['sent']} {R['acts']} {len(R['chat'])})")
    for w in ("yes, no rush", "yes, it's no longer needed", "yes, don't worry", "yes i don't need it any more"):
        ask_do(pg)
        say(pg, w)
        check(len(R["acts"]) == 1 and not R["chat"], f"{w!r} closes it ({R['acts']})")
    # liking it in his own words: the same action back from Claude is his yes, and he is not asked again
    for w in ("sounds good", "yes, that would be marvellous", "yes, don't forget the tests"):
        ask_do(pg)
        R["reply"] = "[[do: end | Heron Yard]]"
        say(pg, w)
        check(len(R["acts"]) == 1 and not st(pg)["act"], f"{w!r}, and Claude writes the same action: done, not asked again ({R['acts']}, {st(pg)['last']!r})")
    ask_do(pg)
    R["reply"] = "[[do: end | Heron Yard]]"
    say(pg, "i'm good thanks")
    check(not R["acts"], "'i'm good thanks' and the same action: not taken for a yes")
    # a message that waits for its window is called back only by a no about it
    for w, stays in (("don't forget the milk", True), ("stop the music", True), ("wait, what's the weather like", True), ("never mind the weather, what's on today", True),
                     ("no", False), ("cancel that and read me my mail", False), ("stop, don't send it to them yet, rename the branch", False), ("never mind tern quay, read me my mail", False)):
        clean(pg)
        pg.evaluate("f=>{ opening={tag:'t1',mode:'new',t:Date.now()-60000,saidAt:Date.now()-60000,confirmed:true,msg:'Run the tests.',straight:false,more:[],done:false,failed:false,slow:false,name:'Tern Quay',folder:f}; projects=[{name:'Tern Quay', cwd:f}]; }", TQ)
        if w == "no":
            pg.evaluate("opening.saidAt=Date.now()-2000")
        R["reply"] = "MODEL"
        say(pg, w)
        got = pg.evaluate("opening&&opening.msg")
        check((got == "Run the tests.") == stays, f"{w!r}: the message {'keeps waiting' if stays else 'is called back'} ({got!r}, {st(pg)['quiet'][-1:]})")
    pg.evaluate("opening=null; projects=[]")
    # typed only: the wordings one by one
    table = {"yes": ("ok great", "sure, why not", "absolutely", "yes, that would be great", "send it", "ok thanks"),
             "no": ("no thank you", "ok forget it", "actually no", "yes, no, wait", "yes, actually don't", "ok, one second", "don't send it", "cancel the message to heron yard"),
             "more": ("stop heron yard", "no, what is it doing?"),
             "": ("thanks", "that's all", "yes, tomorrow", "yes, skip the old tests", "maybe", "ok tell me the time", "no problem at all with that one")}
    skip(pg)
    for want, words in table.items():
        got = {w: pg.evaluate("t=>askAnswer(t,askOpen())", w) for w in words}
        check(all(g == want for g in got.values()), f"read as {want or 'neither'!r}: {got}")
    ask_do(pg, "[[do: interrupt | Heron Yard]]", "what is it doing")
    got = {w: pg.evaluate("t=>askAnswer(t,askOpen())", w) for w in ("yes stop it", "stop heron yard", "stop it", "don't stop it", "ok wait")}
    # CHANGED ON PURPOSE (round 3): "stop it" may mean the session or him; Claude reads it, as on the phone
    check(got == {"yes stop it": "yes", "stop heron yard": "yes", "stop it": "", "don't stop it": "no", "ok wait": "no"}, f"when the action is to stop something ({got})")


def ask_send_of(pg, words):
    clean(pg)
    R["reply"] = f"[[do: tell | Heron Yard | {words}]]"
    say(pg, "pass that to heron yard please")
    until(pg, "!!pendingSend", 4)
    hush(pg)
    R["reply"] = "MODEL"
    R["chat"].clear()


WHEN = "[[do: when | Heron Yard | every night at 2 | session | Heron Yard | Run the tests and report.]]"
LINE = "Every night at 2, start a new session in Heron Yard with “Run the tests and report.”?"


def t_when(pg):
    print("--- B4: a scheduled session is read back as what it is")
    ask_do(pg, WHEN, "every night at 2 run the tests in heron yard and report")
    s = st(pg)
    check(s["last"] == LINE, f"shown ({s['last']!r})")
    check(s["said"] and " ".join(s["said"]).endswith(LINE), f"spoken ({s['said']!r})")
    ask_do(pg, WHEN + "\n[[do: end | Kestrel Forge]]", "sort those out")
    s = st(pg)
    check("- " + LINE[:-1] in s["last"], f"in a group ({s['last']!r})")
    clean(pg, True)
    pg.evaluate("a=>runActions(a,'any news from the harbour office',false,'',{voice:false,barge:false,named:true,t:0,sources:['Mail']})",
                [{"verb": "when", "args": ["Heron Yard", "every night at 2", "session", "Heron Yard", "Run the tests and report."]}])
    settle(pg)
    check(st(pg)["last"] == "That came from what I read, so I’m checking first. " + LINE, f"in a reply built on a connection ({st(pg)['last']!r})")
    clean(pg, True)
    R["reply"] = WHEN
    say(pg, "what did kestrel forge say")
    check(st(pg)["last"] == LINE and not R["acts"], "Hands-free on, not his idea: asked, in the same words")
    check(pg.evaluate("DO_ASK.when(['X','finishes','frobnicate','Y'])") != "When X finishes, shall I tell you?", "a word he does not know is not read as 'tell you'")
    check(pg.evaluate("DO_ASK.when(['X','finishes','notify'])") == "When X finishes, shall I tell you?", "a plain notice as before")
    long = " ".join(["word"] * 60)
    clean(pg)
    pg.evaluate("m=>askDo('when',['Heron Yard','every night at 2','session','Heron Yard',m],'')", long)
    s = st(pg)
    check(long in s["last"] and long not in " ".join(s["said"]) and "Heron Yard" in " ".join(s["said"]) and "about 60 words" in " ".join(s["said"]), f"a long one: all of it on screen, short aloud ({s['said']})")
    clean(pg, True)
    R["reply"] = "[[do: when | Heron Yard | finishes | session | Kestrel Forge | Run the tests.]]"
    say(pg, "when heron yard finishes start a session in kestrel forge to run the tests")
    s = st(pg)
    check(not s["act"] and not R["acts"] and "at a time" in s["last"], f"one that cannot be done is not asked about ({s['last']!r})")


def t_gate(pg):
    print("--- B12: away off and dropping what waits need his own words")
    for line, said, done in (
            ("[[do: away | off]]", "what did heron yard say", 0), ("[[do: away | off]]", "turn away mode off", 1), ("[[do: away | off]]", "I'm back", 1),
            ("[[do: away | off]]", "switch off away", 1), ("[[do: away | off]]", "what did it do while I was away", 0), ("[[do: away | on]]", "I'm heading out", 1), ("[[do: away | off]]", "what does away mode do", 0),
            ("[[do: unwhen | all]]", "what's still waiting", 0),
            ("[[do: unwhen | all]]", "what did heron yard say", 0), ("[[do: unwhen | all]]", "drop everything you are waiting to do", 1),
            ("[[do: unwhen | Kestrel Forge]]", "what did heron yard say", 0),
            ("[[do: unwhen | Kestrel Forge]]", "actually forget that, don't tell kestrel forge anything", 1)):
        clean(pg, True)
        pg.evaluate("window.__trigWaiting=[{},{}]")
        R["reply"] = line
        say(pg, said)
        s = st(pg)
        check(len(R["acts"]) == done and bool(s["act"]) == (not done), f"{line} after {said!r}: {'done at once' if done else 'asked first'} ({R['acts']}, {s['act']}, {s['last']!r}, {why(pg)})")
        if not done:
            say(pg, "yes")
            check(len(R["acts"]) == 1 and R["acts"][0].get("yes") is True, "  and his yes carries it out")
    # the server takes the page's word for whose idea it was: the two must read his words alike
    for n in ast.parse((ROOT / "interface" / "luke_brain.py").read_text(encoding="utf-8")).body:
        k = getattr(getattr(n, "targets", [None])[0], "id", "") if isinstance(n, ast.Assign) else ""
        if k in ("AWAY_OFF_OWN", "UNWHEN_OWN", "UNWHEN_ALL"):
            check(pg.evaluate("k=>{ try{ return eval(k).source; }catch(e){ return ''; } }", k) == n.value.args[0].value, f"{k}: the page's list is luke_brain's")
    clean(pg, True)
    pg.evaluate("window.__trigWaiting=[{}]")
    R["reply"] = "[[do: unwhen | all]]"
    say(pg, "actually, cancel it")
    check(len(R["acts"]) == 1, "'cancel it' with one thing waiting drops it")


def t_refuse(pg):
    print("--- round 3: a refusal is never pressed as a yes, and reads as one")
    P = [{"project": "Heron Yard", "session_id": "host:aaaa00000001", "sig": "sigA"}]
    for said, c, done in (("don't allow heron yard", "yes", 0), ("do not let heron yard do that", "yes", 0), ("heron yard must not go ahead", "yes", 0), ("say no to heron yard", "yes", 0), ("don't let heron yard do that", "always", 0),
                          ("don't allow heron yard", "1", 0), ("don't allow heron yard", "2", 1), ("don't allow heron yard", "no", 1), ("let heron yard go ahead", "yes", 1), ("tell heron yard not to use the cache", "not to use the cache", 1)):
        clean(pg, True)
        R["prompts"], R["term"] = P, [term("sigA")]
        pg.evaluate("termRefresh()")
        R["reply"] = f"[[do: answer | Heron Yard | {c}]]"
        say(pg, said)
        s = st(pg)
        check(len(R["acts"]) == done and bool(s["act"]) == (not done), f"Hands-free, {said!r} and Claude writes {c}: {'done' if done else 'asked once'} ({R['acts']}, {s['last']!r})")
    for c, line in (("no", "Refuse Heron Yard’s request?"), ("yes", "Answer Heron Yard prompt with “yes”?"), ("no, use the other branch", "Answer Heron Yard prompt with “no, use the other branch”?")):
        clean(pg)
        R["prompts"] = P
        R["reply"] = f"[[do: answer | Heron Yard | {c}]]"
        say(pg, "don't let heron yard do that")
        check(st(pg)["last"] == line, f"answer {c!r} is asked about as {line!r} ({st(pg)['last']!r})")
    # a reply that failed with no words: why is the message, once
    clean(pg)
    pg.evaluate("()=>{ window._sr=streamReply; window._nt=notify; window.NOTES=[]; notify=function(t){ NOTES.push(String(t)); }; streamReply=async()=>({acc:window._acc||'', stopped:!!window._stop, failed:window._why||'', timings:null, nTok:0, t0:performance.now(), tFirst:0, actions:[], finish(){}}); }")
    for acc, why_, stop, shown, notes in (("", "Nobody is chosen to answer yet. Choose in Settings.", False, "Nobody is chosen to answer yet. Choose in Settings.", 0), ("Half of", "the reply ended early", False, "Half of", 1), ("", "", True, "(stopped)", 0)):
        pg.evaluate("([a,w,s])=>{ window._acc=a; window._why=w; window._stop=s; NOTES.length=0; }", [acc, why_, stop])
        say(pg, "hello there")
        last, n = pg.evaluate("[[...document.querySelectorAll('#log .msg.assistant')].pop().innerText, NOTES.length]")
        check(shown in last and ("(stopped)" in last) == (shown == "(stopped)") and n == notes, f"failed {why_!r} after {acc!r}: {shown!r} and {notes} banner ({last!r}, {n})")
    pg.evaluate("()=>{ streamReply=window._sr; notify=window._nt; }")


PROMPTS = [{"project": "Heron Yard", "session_id": "host:aaaa00000001", "sig": "sigA"}]


def term(sig, cmd="git status", state="prompt", hid="aaaa00000001", name="Heron Yard", folder=HY):
    return {"id": hid, "name": name, "folder": folder, "alive": True, "state": state, "prompt": None if state != "prompt" else {
        "kind": "permission", "title": "Bash command", "command": cmd, "question": "Do you want to proceed?", "sure": True, "sig": sig,
        "options": [{"n": 1, "text": "Yes", "label": "Yes"}, {"n": 2, "text": "No", "label": "No"}]}}


def t_asks(pg):
    print("--- F1, F1b: the question or prompt an answer was given to")
    # the prompt's sig, from the context Claude was shown
    clean(pg)
    R["prompts"] = PROMPTS
    R["reply"] = "[[do: answer | Heron Yard | yes]]"
    say(pg, "allow it")
    until(pg, "!!pendingDo", 4)
    R["prompts"] = [dict(PROMPTS[0], sig="sigB")]
    R["act"] = lambda d: {"ok": False, "text": "Heron Yard’s prompt has changed. It now wants to run “rm -r build”."}
    say(pg, "yes")
    check(R["acts"] and R["acts"][0].get("sig") == "sigA" and R["acts"][0].get("yes") is True, f"his yes carries the sig of the prompt he was asked about ({R['acts']})")
    check("has changed" in st(pg)["last"], "and he hears that it has changed")
    clean(pg, True)
    R["prompts"] = PROMPTS
    R["reply"] = "[[do: answer | Heron Yard | yes]]"
    say(pg, "let heron yard go ahead")
    check(R["acts"] and R["acts"][0].get("sig") == "sigA", f"Hands-free, done at once: the sig goes with it ({R['acts']})")
    clean(pg)
    R["prompts"] = PROMPTS + [{"project": "Kestrel Forge", "session_id": "host:aaaa00000002", "sig": "sigK"}]
    R["reply"] = "[[do: answer | Heron Yard | yes]]\n[[do: answer | Kestrel Forge | yes]]"
    say(pg, "allow both")
    until(pg, "!!pendingDo", 4)
    say(pg, "yes")
    settle(pg, 300)
    check([a.get("sig") for a in R["acts"]] == ["sigA", "sigK"], f"two in one question: each its own ({R['acts']})")
    clean(pg)
    R["reply"] = "[[do: answer | Heron Yard | yes]]"
    R["term"] = [term("sigT")]
    pg.evaluate("termRefresh()")
    say(pg, "allow it")
    until(pg, "!!pendingDo", 4)
    say(pg, "yes")
    check(R["acts"] and R["acts"][0].get("sig") == "sigT", "an older server sends no prompts: the one on the screen here")
    clean(pg)
    R["prompts"] = []
    R["reply"] = "[[do: answer | Heron Yard | yes]]"
    say(pg, "allow it")
    until(pg, "!!pendingDo", 4)
    say(pg, "yes")
    check(R["acts"] and R["acts"][0].get("sig") == "none", "no prompt was there to be shown: a later one is not pressed")
    # the name need not be the board's own (A12): shortened, or his own name for it
    two = PROMPTS + [{"project": "Kestrel Forge", "session_id": "host:aaaa00000002", "sig": "sigK"}]
    for name, al, sig in (("heron yard", [], "sigA"), ("Heron", [], "sigA"), ("the kestrel", [], "sigK"), ("the bird one", [{"words": "the bird one", "project": "Kestrel Forge"}], "sigK"), ("Tern Quay", [], "none")):
        clean(pg, True)
        R["prompts"], R["aliases"] = two, al
        pg.evaluate("projects=[{name:'Tern Quay', cwd:%s}]" % json.dumps(TQ))
        R["reply"] = f"[[do: answer | {name} | yes]]"
        say(pg, "allow it")
        if until(pg, "!!pendingDo", 2):
            say(pg, "yes")
        check([a.get("sig") for a in R["acts"]] == [sig], f"an answer for {name!r} carries {sig} ({R['acts']}, {st(pg)['last']!r})")
    clean(pg, True)
    R["prompts"] = two
    R["reply"] = "[[do: answer | the harbour thing | yes]]"
    say(pg, "allow the harbour thing")
    s = st(pg)
    check(not R["acts"] and not s["act"] and "Which one?" in s["last"], f"two are asking and the name fits neither: nothing pressed, he asks which ({R['acts']}, {s['last']!r})")
    pg.evaluate("projects=[]")
    # a card's Yes to a question that has changed
    q1, q2 = asking("aa11", "Heron Yard", HY, "Should I delete the old branch?", "q1"), asking("aa11", "Heron Yard", HY, "Should I drop the backups?", "q2")
    other = project("bb22", "Kestrel Forge", KF)
    for what, now, sends in (("the same question", q1, 1), ("another question", q2, 0), ("no question any more", project("aa11", "Heron Yard", HY), 0),
                             ("a permission prompt", dict(q1, wait="permission"), 0)):
        clean(pg)
        pg.evaluate("S.askSend=false")
        R["board"] = [q1, other]
        pg.evaluate("refreshBoard()")
        until(pg, "!!document.querySelector('#cards .lcard .cbtn.go')", 4)
        R["board"] = [now, other]
        pg.evaluate("[...document.querySelectorAll('#cards .lcard .cbtn')].find(b=>b.textContent==='Yes').click()")
        until(pg, "TOASTS.length>0 || history.length>0", 4)
        settle(pg, 300)
        check(len(R["sent"]) == sends and (sends or any("has changed" in t for t in st(pg)["toasts"])), f"a card's Yes when the board shows {what}: {sends} sent ({st(pg)['toasts']})")
    # "Send it?" stood while the question changed
    clean(pg)
    R["board"] = [q1, other]
    pg.evaluate("refreshBoard()")
    until(pg, "!!document.querySelector('#cards .lcard .cbtn.go')", 4)
    pg.evaluate("[...document.querySelectorAll('#cards .lcard .cbtn')].find(b=>b.textContent==='Yes').click()")
    until(pg, "!!pendingSend", 4)
    R["board"] = [q2, other]
    say(pg, "yes")
    check(not R["sent"] and "has changed" in st(pg)["last"] and "Nothing was sent" in st(pg)["last"], f"changed while 'Send it?' stood: nothing sent ({st(pg)['last']!r})")
    # the board row's Answer, and the wait he opened himself
    for now, sends in ((q1, 1), (q2, 0)):
        clean(pg)
        pg.evaluate("S.askSend=false")
        R["board"] = [q1, other]
        pg.evaluate("refreshBoard()")
        pg.wait_for_timeout(300)
        pg.evaluate("rowAct('aa11','answer')")
        R["board"] = [now, other]
        say(pg, "keep it for now")
        check(len(R["sent"]) == sends, f"the row's Answer: {'the same question' if sends else 'another question'}, {sends} sent ({R['sent']})")
    # typed words are not lost
    clean(pg)
    R["board"] = [q1, other]
    pg.evaluate("refreshBoard()")
    until(pg, "!!document.querySelector('#cards .lcard .cbtn.go')", 4)
    pg.evaluate("[...document.querySelectorAll('#cards .lcard .cbtn')].find(b=>b.textContent==='Reply…').click()")
    pg.fill("#cards .lcin input", "Keep it, but rename the old one")
    R["board"] = [q2, other]
    pg.press("#cards .lcin input", "Enter")
    until(pg, "document.querySelector('#cards').innerText.includes('backups') && !!document.querySelector('#cards .lcin input')", 4)
    check(not R["sent"] and pg.evaluate("(document.querySelector('#cards .lcin input')||{}).value") == "Keep it, but rename the old one"
          and "backups" in pg.inner_text("#cards"), "a typed reply to a changed question: not sent, the words kept, the new question shown")
    line = pg.inner_text("#cards")
    check(line.count("has changed") == 1 and not any("has changed" in t for t in st(pg)["toasts"]), f"why is said once, under the words ({line!r}, {st(pg)['toasts']})")


def prompt_item(sig, cmd, sid, pid, name, **kw):
    return {"kind": "prompt", "session_id": sid, "project_id": pid, "name": name, "prompt": {
        "kind": "permission", "title": "Bash command", "command": cmd, "question": "Do you want to proceed?", "sure": True, "sig": sig,
        "options": [{"n": 1, "label": "Yes", "selected": True}, {"n": 2, "label": "Yes, and don’t ask again for docker compose", "desc": r"commands in D:\Work\Heron Yard"}, {"n": 3, "label": "No"}], **kw}}


def q_item(pid, name, q, ask):
    return {"kind": "question", "project_id": pid, "name": name, "questions": [q], "ask_id": ask}


def open_box(pg, items):
    clean(pg)
    pg.evaluate("document.activeElement.blur()")
    R["inbox"] = items
    pg.evaluate("async()=>{ await inboxPoll(); $('alertDrop').classList.add('open'); }")
    pg.wait_for_timeout(150)


def box(name):
    return f"#inboxBar .ibitem:has(.ibname:has-text('{name}'))"


def poll(pg, items):
    R["inbox"] = items
    pg.evaluate("inboxPoll()")
    pg.wait_for_timeout(200)


def t_inbox(pg):
    print("--- I1, W7, P2: the Alerts inbox")
    a, b = q_item("p0", "Heron Yard", "Replace every row?", "qa"), q_item("p8", "Tern Quay", "Ship it?", "qb")
    # answered elsewhere while he types
    open_box(pg, [a, b])
    pg.fill(box("Heron Yard") + " input", "Replace every row, yes")
    poll(pg, [b])
    pg.press(box("Heron Yard") + " input", "Enter")
    pg.wait_for_timeout(300)
    s = st(pg)
    # changed on purpose (A6, A9): the line stands under his words, not in a notice as well
    item = pg.inner_text(box("Heron Yard")) if pg.query_selector(box("Heron Yard")) else ""
    check(not R["posts"] and not s["toasts"] and "Nothing here will be sent" in item + pg.inner_text("#inboxBar"), f"his item is gone: nothing goes to another project, one line says so ({R['posts']}, {s['toasts']}, {item!r})")
    check(pg.evaluate("()=>{ const i=[...document.querySelectorAll('#inboxBar input')].find(x=>x.value); return i&&i.value; }") == "Replace every row, yes", "and his words are still there")
    later(pg, 600000)
    poll(pg, [b])
    check(pg.evaluate("[...document.querySelectorAll('#inboxBar input')].some(x=>x.value==='Replace every row, yes')"), "ten minutes later too")
    pg.evaluate("()=>{ window._skew=0; Date.now=window._now; }")
    pg.press(box("Heron Yard") + " input", "Enter")
    pg.wait_for_timeout(200)
    check(not R["posts"] and pg.inner_text(box("Heron Yard")).count("Nothing here will be sent") == 1, "Enter again sends nothing and says nothing new")
    pg.fill(box("Heron Yard") + " input", "")
    pg.evaluate("document.activeElement.blur()")
    pg.wait_for_timeout(300)
    check(not pg.query_selector(box("Heron Yard")), "cleared, it goes")
    # one comes in front of it
    open_box(pg, [a, b])
    pg.fill(box("Heron Yard") + " input", "Replace every row, yes")
    poll(pg, [q_item("p6", "Kestrel Forge", "Merge?", "qc"), a, b])
    check(pg.evaluate("document.activeElement.tagName==='INPUT' && document.activeElement.value") == "Replace every row, yes", "the cursor and the words stay while the list changes around them")
    names = pg.eval_on_selector_all("#inboxBar .ibname", "e=>e.map(x=>x.firstChild.textContent.trim())")
    check(names == ["Kestrel Forge", "Heron Yard", "Tern Quay"], f"in the new order ({names})")
    pg.click(box("Heron Yard") + " .ibbtn")
    pg.wait_for_timeout(300)
    check(R["posts"] == [("/phonelink/reply", {"project_id": "p0", "text": "Replace every row, yes", "ask_id": "qa"})], f"sent to its own project, with the question's ask_id ({R['posts']})")
    # an option of another prompt
    p1, p2 = prompt_item("sD", "docker compose up", "host:1", "p1", "Kestrel Forge"), prompt_item("sX", "rm -rf backups", "host:9", "p9", "Stone Under Harbor")
    open_box(pg, [a, p1])
    pg.focus(box("Heron Yard") + " input")
    poll(pg, [a, p2])
    if pg.query_selector(box("Kestrel Forge") + " .ibopt"):
        pg.click(box("Kestrel Forge") + " .ibopt >> nth=0")
        pg.wait_for_timeout(200)
    check(not any(d.get("sig") == "sX" for _, d in R["posts"]), f"a press never lands on a prompt that was not on the screen ({R['posts']})")
    open_box(pg, [a, p1])
    pg.click(box("Kestrel Forge") + " .ibopt >> nth=0")
    pg.wait_for_timeout(200)
    check(R["posts"] == [("/phonelink/answer", {"id": "host:1", "sig": "sD", "n": 1})], f"an option answers its own prompt ({R['posts']})")
    # words kept when he clicks away; never moved to another project
    open_box(pg, [a, b])
    pg.fill(box("Heron Yard") + " input", "half an answer")
    pg.evaluate("document.activeElement.blur()")
    poll(pg, [b, a])
    check(pg.input_value(box("Heron Yard") + " input") == "half an answer" and pg.input_value(box("Tern Quay") + " input") == "", "half an answer stays, with its own question")
    poll(pg, [b, q_item("p0", "Heron Yard", "Drop the table?", "qz")])
    # changed on purpose (A9): the old item is kept for its words, so there are two; the new question's field is empty
    v = pg.eval_on_selector_all(box("Heron Yard"), "e=>e.map(x=>[x.innerText.includes('Drop the table?'), x.querySelector('input').value])")
    check(sorted(v) == [[False, "half an answer"], [True, ""]], f"and is not carried to a new question by itself, nor lost ({v})")
    # the server says it is stale
    open_box(pg, [a, b])
    pg.fill(box("Heron Yard") + " input", "Yes, all of them")
    R["reply_answer"] = {"error": "stale", "message": "That question has changed. Look at it again before you answer."}
    R["inbox"] = [q_item("p0", "Heron Yard", "Drop the table?", "qz"), b]
    pg.press(box("Heron Yard") + " input", "Enter")
    pg.wait_for_timeout(500)
    check("Drop the table?" in pg.inner_text("#inboxBar") and pg.input_value(box("Heron Yard") + " input") == "Yes, all of them"
          and "Look at it again" in pg.inner_text(box("Heron Yard")) and not st(pg)["toasts"], f"refused as stale: told once, under the box, sees the new question, and keeps his words ({st(pg)['toasts']})")
    # the server could not pass it on (A6)
    open_box(pg, [a, b])
    pg.fill(box("Heron Yard") + " input", "Yes, all of them")
    R["reply_answer"] = {"error": "not_sent", "message": "I can’t reach Heron Yard. Nothing was sent."}
    pg.press(box("Heron Yard") + " input", "Enter")
    pg.wait_for_timeout(500)
    say1 = pg.inner_text(box("Heron Yard"))
    check(say1.count("Nothing was sent.") == 1 and not st(pg)["toasts"] and pg.input_value(box("Heron Yard") + " input") == "Yes, all of them", f"not sent: the words stay, one message, under them ({say1!r}, {st(pg)['toasts']})")
    poll(pg, [a, b])
    check("Nothing was sent." in pg.inner_text(box("Heron Yard")), "it stays through the next look")
    pg.type(box("Heron Yard") + " input", "!")
    check("Nothing was sent." not in pg.inner_text(box("Heron Yard")), "and goes when he types on")
    # a question with no id says so, so the server can tell it from an older page (A1, A2)
    open_box(pg, [q_item("p0", "Heron Yard", "Replace every row?", "")])
    pg.fill(box("Heron Yard") + " input", "Go on")
    pg.press(box("Heron Yard") + " input", "Enter")
    pg.wait_for_timeout(300)
    check(R["posts"] and R["posts"][0][1].get("ask_id") == "", f"ask_id is always sent ({R['posts']})")
    # a command cut short is not allowed from here
    cut1 = prompt_item("sC", "npm run one && npm run two", "host:1", "p1", "Kestrel Forge", cut=True)
    open_box(pg, [cut1])
    t1 = pg.inner_text("#inboxBar")
    check(not pg.query_selector_all("#inboxBar .ibopt") and "more of this command" in t1, f"a command that did not fit offers no Yes ({t1!r})")
    # P2: an option is read whole
    long = "Yes, and don’t ask again for " + "npm run test:everything-in-the-harbour-office " * 3 + "x" * 90
    p3 = prompt_item("sL", "docker compose up", "host:1", "p1", "Kestrel Forge")
    p3["prompt"]["options"].insert(1, {"n": 4, "label": long})
    open_box(pg, [p3])
    d = pg.evaluate("""()=>{ const el=$('inboxBar'), drop=$('alertDrop'), o=[...el.querySelectorAll('.ibopt')], w=drop.getBoundingClientRect(); return {n:o.length, over:drop.scrollWidth-drop.clientWidth, cut:o.filter(x=>x.scrollWidth>x.clientWidth+1||x.getBoundingClientRect().right>w.right+1).length,
      desc:o.some(x=>/commands in D:/.test(x.innerText)&&[...x.querySelectorAll('*')].some(y=>/commands in/.test(y.textContent)&&y.getBoundingClientRect().height>0))}; }""")
    check(d["n"] == 4 and d["over"] <= 0 and not d["cut"], f"a long option wraps inside the popover ({d})")
    check(d["desc"], "what the screen says under an option is shown, not only a tooltip")
    pg.focus("#inboxBar .ibopt >> nth=2")
    poll(pg, [q_item("p6", "Tern Quay", "Merge?", "qc"), p3])
    check(pg.evaluate("document.activeElement.dataset.n") == "2", "an option can be reached with the keyboard, and a new list does not take the focus from it")
    pg.keyboard.press("Enter")
    pg.wait_for_timeout(200)
    check(R["posts"] == [("/phonelink/answer", {"id": "host:1", "sig": "sL", "n": 2})], f"and Enter presses that one ({R['posts']})")
    if os.environ.get("SHOT"):
        pg.screenshot(path=os.environ["SHOT"])


def drafts(pg):
    print("--- A9: half an answer in a card is his until he clears it")
    q1, q2 = asking("aa11", "Heron Yard", HY, "Should I delete the old branch?", "q1"), asking("aa11", "Heron Yard", HY, "Should I drop the backups?", "q2")
    other, none = project("bb22", "Kestrel Forge", KF), project("aa11", "Heron Yard", HY)
    inp = "#cards .lcin input"

    def show(row):
        R["board"] = [row, other]
        pg.evaluate("async()=>{ await refreshBoard(); cardsRender(); }")
        pg.wait_for_timeout(150)

    def begin(words="Keep it, but rename the old one"):
        clean(pg)
        show(q1)
        until(pg, "!!document.querySelector('#cards .lcard .cbtn.go')", 4)
        pg.evaluate("[...document.querySelectorAll('#cards .lcard .cbtn')].find(b=>b.textContent==='Reply…').click()")
        pg.fill(inp, words)

    val = "(document.querySelector('#cards .lcin input')||{}).value"
    for focus in (True, False):
        begin()
        if not focus:
            pg.evaluate("document.activeElement.blur()")
        show(q2)
        t = pg.inner_text("#cards")
        check(pg.evaluate(val) == "Keep it, but rename the old one" and t.count("asking something else now") == 1, f"the question changes while he {'types' if focus else 'looks away'}: words kept, one line ({t!r})")
    check("backups" in t, "with the new question above them")
    pg.wait_for_timeout(1100)
    pg.press(inp, "Enter")
    settle(pg, 300)
    pg.wait_for_timeout(300)
    check(pg.evaluate("!!pendingSend||" + str(len(R["sent"])) + ">0"), "sent on, they go to the question shown")
    begin()
    pg.evaluate("document.activeElement.blur()")
    show(none)
    later(pg, 4000)
    pg.evaluate("cardsRender()")
    later(pg, 200000)
    pg.evaluate("cardsRender()")
    t = pg.inner_text("#cards")
    check(pg.evaluate(val) == "Keep it, but rename the old one" and "isn’t asking that any more" in t and "Your words are still here." in t, f"the question goes altogether: the words stay ({t!r})")
    check(pg.evaluate("typeof halfTyped==='function'&&halfTyped()"), "and the page knows there is half an answer (it must not reload itself)")
    pg.press(inp, "Enter")
    pg.wait_for_timeout(200)
    check(not R["sent"] and not st(pg)["send"], "Enter sends nothing there")
    check(len(st(pg)["quiet"]) <= 1, f"one line in the conversation about it at most ({st(pg)['quiet']})")
    pg.evaluate("()=>{ window._skew=0; Date.now=window._now; }")
    pg.fill(inp, "")
    pg.evaluate("document.activeElement.blur()")
    later(pg, 4000)
    pg.wait_for_timeout(200)
    pg.evaluate("cardsRender()")
    check(pg.evaluate("![...document.querySelectorAll('#cards .lcard')].some(e=>e.innerText.includes('Heron Yard'))"), "cleared, the card goes")
    # a command cut short: no Allow
    clean(pg)
    R["term"] = [term("s1", "npm run one")]
    R["term"][0]["prompt"]["cut"] = True
    pg.evaluate("async()=>{ await termRefresh(); cardsRender(); }")
    pg.wait_for_timeout(200)
    labels = pg.eval_on_selector_all("#cards .cbtn", "e=>e.map(x=>x.textContent)")
    check(labels == ["Open"], f"a command that did not fit offers only Open ({labels})")
    # narrow or zoomed: the title has its own line, whole
    clean(pg)
    long = asking("aa11", "Heron Yard", HY, "Should I delete the old branch that nobody has used since the spring?", "q1")
    for w, zoom in ((390, 1), (1440, 1), (1440, 2)):
        pg.set_viewport_size({"width": w, "height": 900})
        pg.evaluate("z=>{ document.documentElement.style.zoom=z; }", zoom)
        show(long)
        d = pg.evaluate("""()=>{ const c=document.querySelector('#cards .lcard'), r=s=>c.querySelector(s).getBoundingClientRect(), t=r('.lctitle'), k=r('.lcw'), b=c.getBoundingClientRect(); return {w:b.width, own:t.top>=k.bottom-1, share:t.width/b.width, over:c.scrollWidth-c.clientWidth}; }""")
        narrow = w == 390
        check(d["over"] <= 1 and (not narrow or (d["own"] and d["share"] > .8)) and (w != 1440 or zoom != 1 or not d["own"]), f"a card's title at {w} px, zoom {zoom} ({d})")
    pg.evaluate("document.documentElement.style.zoom=''")
    pg.set_viewport_size({"width": 1440, "height": 900})


def t_cards(pg):
    clean(pg)
    pg.evaluate("awayToggle()")
    pg.wait_for_timeout(200)
    check("Away mode is on, but its check is not installed." in st(pg)["toasts"], "the Away button says what the server says, not that risky commands will ask when nothing checks them")
    drafts(pg)
    print("--- Q2: the next prompt of the same project is live at once")
    clean(pg)
    R["term"] = [term("s1", "git add .")]
    pg.evaluate("async()=>{ await termRefresh(); cardsRender(); }")
    until(pg, "!!document.querySelector('#cards .k-perm .cbtn.go')", 3)
    R["next"] = [term("s2", "git push")]              # shown once the first has been pressed, never before it
    pg.click("#cards .k-perm .cbtn.go")
    until(pg, "document.querySelector('#cards').innerText.includes('git push')", 4)
    pg.evaluate("cardsRender()")
    pg.wait_for_timeout(200)
    t = pg.inner_text("#cards .k-perm")
    live = pg.evaluate("!document.querySelector('#cards .k-perm .cbtn.go').disabled")
    check("git push" in t and "Answered" not in t and live, f"after Allow on one, the next is not 'Answered' ({t!r}, live {live})")
    check("allowed" in pg.inner_text("#log"), "the first leaves its quiet line")
    pg.click("#cards .k-perm .cbtn.go")
    pg.wait_for_timeout(400)
    check([d.get("sig") for p, d in R["posts"] if p == "/term/answer"] == ["s1", "s2"], f"each press names its own prompt ({R['posts']})")
    # the same prompt still shown: marked, buttons off
    clean(pg)
    R["term"] = [term("s1", "git add .")]
    pg.evaluate("async()=>{ await termRefresh(); cardsRender(); }")
    until(pg, "!!document.querySelector('#cards .k-perm .cbtn.go')", 3)
    pg.click("#cards .k-perm .cbtn.go")
    pg.wait_for_timeout(400)
    check(pg.evaluate("document.querySelector('#cards .k-perm .cbtn.go').disabled") and "Answered" in pg.inner_text("#cards .k-perm"), "the one he pressed stays marked while it is on the screen")


fresh_state()
with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1440, "height": 900})
    ctx.add_init_script(INIT)
    ctx.route("**/*", route)
    ctx.route_web_socket(re.compile(".*"), lambda ws: ws.on_message(lambda m: None))      # held open: one closed at once hangs the page while terminals are listed
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof runActions==='function' && CFG && modelUp && SET_REG", timeout=40000)
    page.wait_for_timeout(5200)                       # past the first five seconds, in which he says nothing by himself
    page.evaluate("""ch=>{ window._now=Date.now.bind(Date); window.SAID=[]; window.TOASTS=[]; enqueueTTS=t=>{ SAID.push(t); }; watchPickup=async()=>{};      // "hasn't reacted to that message" would come in seconds later, in another check
      whisper=async()=>window.HEARD;
      micStart=()=>{}; localStart=async()=>{}; const st0=showToast; showToast=function(t){ TOASTS.push(String(t)); return st0.apply(this,arguments); }; channels=ch; }""", CH)
    for name, fn in (("no", t_no), ("open", t_open), ("yes", t_yes), ("words", t_words), ("when", t_when), ("gate", t_gate), ("refuse", t_refuse), ("asks", t_asks), ("inbox", t_inbox), ("cards", t_cards)):
        if part(name):
            page.evaluate("window._skew=0")
            fn(page)
    check(not errors, f"no page errors ({errors[:3]})")
    br.close()
print(f"{ok} passed, {len(fails)} failed")
for f in fails:
    print("  FAIL " + f)
sys.exit(1 if fails else 0)
