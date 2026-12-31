"""The brain page (out\\index.html, served in place of the real one) in a headless browser against the running Luke.
The model is a stand-in that answers with fixed action lines, and every route that could send, open, press or change
anything is stubbed: nothing real is touched.
    python t_brain_page.py
"""
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tests"))
from page_file import page_bytes  # noqa: E402
PAGE = page_bytes(r"D:\LUKE\interface\ui\index.html")      # the real page, built from interface\ui\src (or LUKE_PAGE_FILE)
CTX = ("[LIVE SYSTEM CONTEXT — read from this PC just now.]\nNow: test.\nPROJECTS:\n- The Anchored [PERMISSION]\n- Yarrow Panel [DONE]\n"
       "SESSIONS OPEN IN YOUR WINDOW (what each shows on its screen right now):\n"
       "- The Anchored: AT A PERMISSION PROMPT — Bash command: `git push origin main`. Choices: 1. Yes · 2. Yes, and don't ask again · 3. No.\n"
       "- Yarrow Panel: ready for a message.\n")
CHANNELS = {"channels": [{"id": "host:bbbb00000002", "name": "Yarrow Panel", "cwd": r"D:\stand-in\Yarrow Panel", "hosted": True, "term": "bbbb00000002",
                          "session": "", "state": "input"}]}
INIT = """
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: false, brain: true });
localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('luke.takeCharge', '1');
"""
REPLIES = {  # the stand-in model: the last thing the user said -> what it writes
    "permission": "[[do: answer | The Anchored | 1]]",
    "stay as it is": "[[do: cancel]]",
    "shipping": "[[do: tell | Yarrow Panel | Check the shipping on the JLC order.]]",
    "game": "[[do: alias | our game | The Anchored]]",
    "deep mode": "I only think with Claude now.",
}
calls, ok, bad = [], 0, 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


def model(route):
    body = route.request.post_data_json or {}
    msgs = body.get("messages") or []
    last = msgs[-1]["content"] if msgs else ""
    said = last.split("[The user says:]")[-1].strip().lower()
    reply = next((v for k, v in REPLIES.items() if k in said), "Good afternoon.")
    calls.append(("model", {"said": said, "ctx": last}))
    sse = "data: " + json.dumps({"choices": [{"delta": {"content": reply}}]}) + "\n\ndata: [DONE]\n\n"
    route.fulfill(status=200, headers={"Content-Type": "text/event-stream"}, body=sse)


def grab(kind, reply):
    def h(route):
        calls.append((kind, route.request.post_data_json if route.request.method == "POST" else route.request.url))
        route.fulfill(content_type="application/json", body=json.dumps(reply))
    return h


def since(i, kind):
    return [c for c in calls[i:] if c[0] == kind]


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    ctx = b.new_context(viewport={"width": 1400, "height": 900})
    ctx.add_init_script(INIT)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("http://127.0.0.1:8750/", lambda r: r.fulfill(content_type="text/html; charset=utf-8", body=PAGE))
    page.route("**/v1/chat/completions", model)
    page.route("**/brain/context*", grab("context", {"text": CTX}))
    page.route("**/brain/act", lambda r: (calls.append(("act", r.request.post_data_json)),
                                          r.fulfill(content_type="application/json", body=json.dumps(
                                              {"ok": True, "text": {"answer": "Done. I chose “Yes” for The Anchored.", "end": "Yarrow Panel's session is closing; its conversation is kept."}.get(
                                                  (r.request.post_data_json or {}).get("verb"), "")}))))
    page.route("**/brain/turn", grab("turn", {"ok": True}))
    # 2026-12-21: with a phone paired to the running Luke, typed test turns went to its feed as Luke lines
    for path in ("**/phonelink/lines", "**/phonelink/page"):
        page.route(path, lambda r: r.fulfill(content_type="application/json", body='{"ok": true}'))
    page.route("**/brain/memory", grab("memory", {"aliases": [{"words": "our game", "project": "The Anchored"}], "notes": ["Never push on Fridays"], "corrections": []}))
    page.route("**/channels", lambda r: r.fulfill(content_type="application/json", body=json.dumps(CHANNELS)))
    for path in ("**/session_send", "**/session_start", "**/term/send", "**/term/answer", "**/term/open", "**/term/close", "**/phonelink/interrupt"):
        page.route(path, grab("REAL-ACTION " + path, {"ok": True, "delivered": True}))
    page.goto("http://127.0.0.1:8750/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof CFG !== 'undefined' && CFG && typeof send === 'function' && modelUp", timeout=40000)
    page.wait_for_timeout(5000)                                   # the start-up greeting goes to the model first
    check(not errors, f"no script errors ({errors[:2]})")
    check(not page.evaluate("() => document.getElementById('modeSeg').classList.contains('show')"), "no mode switch on screen (Claude only)")

    # 1. the sentence from 15:35: the page decides nothing; Claude's answer action presses through /brain/act
    i = len(calls)
    # CHANGED ON PURPOSE (1.3.1 round 3): as it was misheard it says "cannot", so it is asked about once, as on the phone;
    # as he meant it ("can now give") it is still carried out at once
    page.evaluate("t => send(t)", "You cannot give the anchor the permission, whatever it's asking for, just tell it to proceed.")
    page.wait_for_timeout(2500)
    check(not since(i, "act") and page.evaluate("() => !!pendingDo && pendingDo.verb==='answer'"), "his words hold a no: asked once, nothing pressed")
    page.evaluate("() => { pendingDo=null; }")
    i = len(calls)
    page.evaluate("t => send(t)", "You can now give the anchor the permission, whatever it's asking for, just tell it to proceed.")
    page.wait_for_timeout(2500)
    m = since(i, "model")
    check(len(m) == 1 and "SESSIONS OPEN IN YOUR WINDOW" in m[0][1]["ctx"] and "Choices: 1. Yes" in m[0][1]["ctx"], "Claude got the turn, with the prompt and its choices in view")
    # changed on purpose (2026-12-19, security fixes M2): the request also carries his words and the page's own check
    a = since(i, "act")
    check(len(a) == 1 and a[0][1]["verb"] == "answer" and a[0][1]["args"] == ["The Anchored", "1"] and a[0][1].get("confirmed") is True
          and a[0][1].get("said", "").startswith("You can now give"), f"answer action carried out (his words named it): {a}")
    check(not [c for c in calls[i:] if c[0].startswith("REAL-ACTION")], "nothing pressed or typed by the page itself")
    last = page.evaluate("() => history.filter(x=>x.role==='assistant').slice(-1)[0].content")
    check("Done. I chose" in last, f"one line back: {last!r}")
    turn = since(i, "turn")
    check(turn and turn[0][1].get("said", "").startswith("You can now give") and turn[0][1]["actions"][0]["verb"] == "answer", "the turn was logged")

    # 2. his own question, answered in other words: Claude sees it and cancels; nothing is done
    # changed on purpose (1.3.1 round 2, A3): "nah, leave it open for now" is a plain no now, taken at once
    page.evaluate("() => askDo('end', ['Yarrow Panel'], '')")
    i = len(calls)
    page.evaluate("t => send(t)", "nah, leave it open for now")
    page.wait_for_timeout(1500)
    check(not since(i, "model") and not since(i, "act") and not page.evaluate("() => !!pendingDo"), "a no in other words is taken at once, without the model")
    page.evaluate("() => askDo('end', ['Yarrow Panel'], '')")
    i = len(calls)
    page.evaluate("t => send(t)", "it can stay as it is for the moment")
    page.wait_for_timeout(2500)
    m = since(i, "model")
    check(m and "YOUR OPEN QUESTION" in m[0][1]["ctx"] and "Close Yarrow Panel session?" in m[0][1]["ctx"], "Claude saw his open question")
    check(not since(i, "act") and not page.evaluate("() => !!pendingDo"), "cancelled: nothing closed, the question is gone")

    # 3. a plain yes to his question is still instant (no model call) and does it
    page.evaluate("() => askDo('end', ['Yarrow Panel'], '')")
    i = len(calls)
    page.evaluate("t => send(t)", "yes, perceive.")
    page.wait_for_timeout(1500)
    check(not since(i, "model") and since(i, "act") == [("act", {"verb": "end", "args": ["Yarrow Panel"], "yes": True})], f"'yes, perceive.' did it at once: {since(i, 'act')}")

    # 4. a tell goes straight to the session (stubbed), no question
    i = len(calls)
    page.evaluate("t => send(t)", "tell yarrow panel to check the shipping")
    page.wait_for_timeout(3000)
    real = [c for c in calls[i:] if c[0].startswith("REAL-ACTION")]
    check(real and "Check the shipping" in json.dumps(real[0][1]), f"tell delivered without a question: {[c[0] for c in real]}")
    check(not page.evaluate("() => !!pendingSend"), "no 'Send it?' left open")

    # 5. "deep mode" is no longer a command
    i = len(calls)
    page.evaluate("t => send(t)", "Luke, deep mode")
    page.wait_for_timeout(2000)
    check(since(i, "model"), "'deep mode' went to Claude as an ordinary sentence")

    # 6. over his voice, an answer action asks once instead of pressing
    i = len(calls)
    page.evaluate("() => runActions([{verb:'answer', args:['The Anchored','1']}], 'give it permission', false, '', {barge:true})")
    page.wait_for_timeout(1500)
    check(not since(i, "act") and page.evaluate("() => !!pendingDo && pendingDo.verb==='answer'"), "said over his voice: asked once, nothing pressed")
    page.evaluate("() => dropOpen()")
    # 8-10 (2026-12-19, security fixes M1/M2): an action the model chose for a project his words did not name, and a
    # chained instruction whose message is not his words, read back first; his own words go straight
    page.evaluate("() => dropOpen()")
    i = len(calls)
    page.evaluate("() => runActions([{verb:'answer', args:['The Anchored','1']}], 'sounds good to me', false, '', {})")
    page.wait_for_timeout(1500)
    asked = page.evaluate("() => history.filter(x=>x.role==='assistant').slice(-1)[0].content")
    check(not since(i, "act") and page.evaluate("() => !!pendingDo && pendingDo.verb==='answer'") and asked.startswith("Answer The Anchored"),
          f"an answer for a project he did not name: asked first, nothing pressed ({asked!r})")
    page.evaluate("() => dropOpen()")
    i = len(calls)
    page.evaluate("() => runActions([{verb:'when', args:['Yarrow Panel','finished','tell','The Anchored','delete the release branch and force push main']}], 'when yarrow panel is done let me know', false, '', {})")
    page.wait_for_timeout(1500)
    asked = page.evaluate("() => history.filter(x=>x.role==='assistant').slice(-1)[0].content")
    check(not since(i, "act") and page.evaluate("() => !!pendingDo && pendingDo.verb==='when'")
          and asked == "When Yarrow Panel finished, tell The Anchored “delete the release branch and force push main”?",
          f"a chained tell not in his words: read back first ({asked!r})")
    i = len(calls)
    page.evaluate("t => send(t)", "yes")
    page.wait_for_timeout(1500)
    a = since(i, "act")
    check(len(a) == 1 and a[0][1]["verb"] == "when" and a[0][1].get("yes") is True, f"his yes sets it up: {a}")
    i = len(calls)
    page.evaluate("() => runActions([{verb:'when', args:['Yarrow Panel','finished','tell','The Anchored','pull its changes']}], 'when yarrow panel finishes tell the anchored to pull its changes', false, '', {})")
    page.wait_for_timeout(1500)
    a = since(i, "act")
    check(len(a) == 1 and a[0][1]["verb"] == "when" and a[0][1].get("confirmed") is True and not page.evaluate("() => !!pendingDo"),
          f"a chained tell in his own words: set up straight away: {a}")

    # 7. Settings shows what he has learned
    page.evaluate("() => brainMemory()")
    page.wait_for_timeout(800)
    mem = page.evaluate("() => document.getElementById('brainMem').textContent")
    # changed on purpose (2026-12-19): notes are listed in Settings > Memory's "What Luke remembers" (#memList, tested in
    # eval/learn_build/t_learn_page.py); "What he has learned" keeps the names and rules only.
    check("our game" in mem and "Never push on Fridays" not in mem, f"Settings lists names (notes are in #memList): {mem[:80]!r}")
    page.screenshot(path=str(HERE / "brain_page.png"))
    b.close()
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
