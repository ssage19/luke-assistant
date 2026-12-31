"""1.3.1 validation, step 3: typed turns in Luke's REAL page (headless Edge) against the RUNNING trial on 8750.

  python eval\\validate131_build\\live\\live131.py          (system Python with Playwright)

1. "wrap up": the gathered lines and the top-three question; the answer (three made-up items) -> three tasks due
   tomorrow morning; "what's on my list?" is drawn as a list; then the three are taken off with the page's own Undo route.
2. "remind me in 3 minutes to check the oven and in 4 minutes to stretch": two reminders from one turn, due in the right
   minutes. They are marked Done (the route the card's Done uses) BEFORE they come due: a reminder that comes due adds a
   "reminder" event to the phone feed, which the paired physical phone's app shows as a notification (Notifier.kindOf),
   and the ground rules forbid touching that phone. Checked instead: Done clears them and nothing fires at their minute.
3. "make replies shorter and use the light theme": one list, both applied; then both restored.
Guards: every POST the turns do not need is answered here (phone feed, turn record, care claim, briefing marks, trigger
and task acks, notifications) and recorded; the terminal WebSocket and BroadcastChannel are replaced; speech is off.
Console lines about the Content Security Policy are recorded. Writes scratch/live131.json.
"""
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
SCRATCH = HERE / "scratch"
SCRATCH.mkdir(exist_ok=True)
import os  # noqa: E402

TIFACE = Path(os.environ["LOCALAPPDATA"]) / "LUKE" / "interface"
BASE = "http://127.0.0.1:8750"
UA = {"User-Agent": "validate131-live"}
RES = {"checks": [], "notes": []}


def out(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def dump():
    (SCRATCH / "live131.json").write_text(json.dumps(RES, indent=1, default=str, ensure_ascii=False), encoding="utf-8")


def check(c, what, **ev):
    RES["checks"].append({"ok": bool(c), "what": what, **ev})
    out(("ok   " if c else "FAIL ") + what)
    return c


def get(path, key=None, timeout=20):
    hdr = dict(UA)
    if key:
        hdr["X-Luke-Key"] = key
    with urllib.request.urlopen(urllib.request.Request(BASE + path, headers=hdr), timeout=timeout) as r:
        return json.loads(r.read() or b"{}")


def post(path, data, key, timeout=30):
    req = urllib.request.Request(BASE + path, data=json.dumps(data).encode(), method="POST",
                                 headers=dict(UA, **{"X-Luke-Key": key, "Content-Type": "application/json"}))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return {"http_error": e.code}


def lines(p):
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            return sum(1 for _ in f)
    except FileNotFoundError:
        return 0


key = get("/term/key")["key"]
ver = get("/update/state", key).get("version")
RES["version"] = ver
if not check(ver == "1.3.1", f"the trial runs the 1.3.1 RC (version {ver})"):
    dump()
    sys.exit(1)
ph = json.loads((TIFACE / "luke_phone.json").read_text(encoding="utf-8"))
push = {"devices": [{"fcm": bool(d.get("fcm")), "webpush": len(d.get("webpush") or []), "prefs": d.get("prefs")}
                    for d in ph.get("devices") or []],
        "fcm_key_file": (TIFACE / "phone" / "firebase-service-account.json").exists(),
        "vapid_file": (TIFACE / "phone" / "vapid.json").exists(), "LUKE_FCM_KEY": bool(os.environ.get("LUKE_FCM_KEY"))}
RES["push"] = push
check(not push["fcm_key_file"] and not push["vapid_file"] and not push["LUKE_FCM_KEY"]
      and not any(d["fcm"] or d["webpush"] for d in push["devices"]),
      f"no server push is possible: no Firebase key, no VAPID key, none of the {len(push['devices'])} phones has an FCM token or web-push subscription")
tk0 = get("/brain/tasks", key)
base = {"t": time.time(), "timeline": lines(TIFACE / "logs" / "timeline.jsonl"), "turns": lines(TIFACE / "logs" / "turns.jsonl"),
        "egress": lines(TIFACE / "logs" / "egress.jsonl"), "tasks_seq": tk0.get("seq"),
        "open_task_ids": [t["id"] for t in tk0.get("tasks") or [] if t.get("state") == "open"],
        "all_task_ids": [t["id"] for t in tk0.get("tasks") or []]}
RES["base"] = base
out("baseline", json.dumps(base))

INIT = """
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
window.WebSocket = class { constructor() { this.readyState = 3; setTimeout(() => { try { this.onclose && this.onclose({}); } catch (e) {} }, 0); }
  send() {} close() {} addEventListener() {} };
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: false, brain: true, wake: false, length: 'normal', appearance: 'dark' });
localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('luke.takeCharge', '1');
"""
PASS_POST = {"/brain/act", "/brain/wrapup/check", "/brain/wrapup/top", "/v1/chat/completions", "/brain/warm"}
TASK_OPS = {"add", "done", "drop", "undo"}
reqs, guarded, resp, csp = [], [], [], []


def route_post(rt):
    rq = rt.request
    if rq.method != "POST":
        return rt.continue_()
    p = rq.url.replace(BASE, "").split("?")[0]
    body = None
    try:
        body = rq.post_data_json
    except Exception:  # noqa: BLE001
        pass
    if p in PASS_POST or (p == "/brain/task" and (body or {}).get("op") in TASK_OPS):
        return rt.continue_()
    guarded.append({"path": p, "body": body if p not in ("/brain/turn", "/phonelink/lines") else "(held)"})
    rt.fulfill(status=200, content_type="application/json", body='{"ok": true}')


def on_req(r):
    p = r.url.replace(BASE, "").split("?")[0]
    if r.method == "POST":
        try:
            body = r.post_data_json
        except Exception:  # noqa: BLE001
            body = None
        if p == "/v1/chat/completions":
            body = {"n_messages": len((body or {}).get("messages") or [])}
        reqs.append({"t": time.time(), "path": p, "body": body})


def on_resp(r):
    p = r.url.replace(BASE, "").split("?")[0]
    if p in ("/brain/act", "/brain/task", "/brain/wrapup", "/brain/wrapup/top", "/brain/wrapup/check"):
        try:
            resp.append({"t": time.time(), "path": p, "status": r.status, "body": r.json()})
        except Exception:  # noqa: BLE001
            pass


def acts(verb, i0=0):
    return [r for r in reqs[i0:] if r["path"] == "/brain/act" and (r["body"] or {}).get("verb") == verb]


def last_assistant(page):
    return page.evaluate("() => (history.filter(x=>x.role==='assistant').slice(-1)[0]||{}).content || ''")


def n_assistant(page):
    return page.evaluate("() => history.filter(x=>x.role==='assistant').length")


def wait_reply(page, n0, secs=90):
    end = time.time() + secs
    while time.time() < end:
        if n_assistant(page) > n0 and not page.evaluate("() => !!(typeof currentAbort!=='undefined' && currentAbort)"):
            page.wait_for_timeout(1500)
            return last_assistant(page)
        page.wait_for_timeout(400)
    return last_assistant(page)


def say(page, text, secs=90):
    n0 = n_assistant(page)
    out(">>", text)
    page.evaluate("t => send(t)", text)
    r = wait_reply(page, n0, secs)
    out("<<", r[:300].replace("\n", " / "))
    return r


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1400, "height": 900})
    ctx.add_init_script(INIT)
    page = ctx.new_page()
    page.route("**/*", route_post)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: csp.append(m.text[:300]) if ("Content Security Policy" in m.text or "Refused to" in m.text) else None)
    page.on("request", on_req)
    page.on("response", on_resp)
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof CFG !== 'undefined' && CFG && typeof send === 'function' && modelUp", timeout=90000)
    page.wait_for_timeout(10000)                                    # the start-up greeting
    check(not errors, f"the real page loaded with no script errors ({errors[:2]})")
    RES["greeting"] = last_assistant(page)

    # ------------------------------------------------------------ 1. wrap up
    i0 = len(resp)
    r1 = say(page, "wrap up", 120)
    RES["wrap_reply"] = r1
    gw = [x for x in resp[i0:] if x["path"] == "/brain/wrapup"]
    w = gw[0]["body"] if gw else {}
    RES["wrap_gathered"] = {"n_facts": len(w.get("facts") or []), "fact_ids": [f.get("id") for f in w.get("facts") or []],
                            "use_model": w.get("use_model"), "question": w.get("question"), "plain": w.get("plain")}
    RES["wrap_check"] = [x["body"] for x in resp[i0:] if x["path"] == "/brain/wrapup/check"]
    check(gw and w.get("question") and len(w.get("facts") or []) >= 1,
          f"the server gathered the day: {len(w.get('facts') or [])} facts, question {w.get('question')!r}")
    check("top three" in r1.lower() and r1.strip().endswith("?"),
          "the reply gives the gathered lines and ends with the top-three question")
    check(page.evaluate("() => !!(WRAP && WRAP.pending)"), "the page waits for the answer (WRAP.pending)")
    i1 = len(resp)
    t_ans = time.time()
    r2 = say(page, "finish the invoice draft, water the ferns and book the dentist", 60)
    RES["top_reply"] = r2
    tops = [x["body"] for x in resp[i1:] if x["path"] == "/brain/wrapup/top"]
    top = tops[0] if tops else {}
    RES["top"] = {k: top.get(k) for k in ("ok", "text", "due", "day", "changes")}
    RES["top_tasks"] = [{k: t.get(k) for k in ("id", "text", "kind", "due", "due_label", "state", "top")} for t in top.get("tasks") or []]
    tk = get("/brain/tasks", key)
    mine = [t for t in tk.get("tasks") or [] if t.get("id") in {x["id"] for x in RES["top_tasks"]}]
    due = float(top.get("due") or 0)
    lt = time.localtime(due)
    tomorrow = time.localtime(t_ans + 86400)
    check(len(mine) == 3 and all(t.get("state") == "open" for t in mine)
          and (lt.tm_year, lt.tm_yday) == (tomorrow.tm_year, tomorrow.tm_yday) and 5 <= lt.tm_hour <= 11,
          f"three open tasks due tomorrow morning in the server's list: {[t.get('text') for t in mine]} at "
          f"{time.strftime('%a %H:%M', lt) if due else '-'}")
    check(sorted(t.get("text", "").lower() for t in mine) == sorted(["finish the invoice draft", "water the ferns", "book the dentist"]),
          "the three items are his own words")
    check(not [r for r in reqs[-20:] if r["path"] == "/brain/act" and r["t"] >= t_ans], "the answer ran no other action")

    # "what's on my list?" while the three are on it
    i2 = len(reqs)
    r3 = say(page, "what's on my list?", 90)
    RES["list_reply"] = r3
    lst = page.evaluate("""() => { const ms = [...document.querySelectorAll('#log .msg, #log .m, #log > *')];
        const last = ms.reverse().find(e => /assistant|luke|bot/i.test(e.className) || e.querySelector('ul,ol'));
        if (!last) return null; const l = last.querySelector('ul,ol');
        return {cls: last.className, list: l ? l.tagName : null, items: l ? [...l.querySelectorAll(':scope > li')].map(x => x.innerText.trim()) : [],
                text: last.innerText.slice(0, 600)}; }""")
    RES["list_dom"] = lst
    RES["list_requests"] = [r["path"] for r in reqs[i2:]]
    check(lst and lst.get("list") in ("UL", "OL") and len(lst.get("items") or []) >= 3
          and sum(any(w2 in i.lower() for i in lst["items"]) for w2 in ("invoice", "ferns", "dentist")) == 3,
          f"\"what's on my list?\" is drawn as a list ({(lst or {}).get('list')}, {len((lst or {}).get('items') or [])} items, the three included)")

    # take the three off with the page's own Undo route (each add's change id)
    undo = []
    for c in top.get("changes") or []:
        undo.append(page.evaluate("id => termApi('/brain/task', {op:'undo', id})", c["id"]))
    RES["undo_wrap"] = undo
    tk = get("/brain/tasks", key)
    left = [t for t in tk.get("tasks") or [] if t.get("id") in {x["id"] for x in RES["top_tasks"]}]
    check(len(undo) == 3 and all(u.get("ok") for u in undo) and not left, f"the three are off the list again ({[u.get('text') for u in undo]})")

    # ------------------------------------------------------------ 2. two reminders in one turn
    i3 = len(reqs)
    j3 = len(resp)
    t1 = time.time()
    r4 = say(page, "remind me in 3 minutes to check the oven and in 4 minutes to stretch", 90)
    page.wait_for_timeout(2500)
    RES["remind_reply"] = r4
    ra = acts("remind", i3)
    RES["remind_acts"] = [a["body"] for a in ra]
    RES["remind_other"] = [r["path"] for r in reqs[i3:] if r["path"] not in ("/v1/chat/completions", "/brain/warm")]
    RES["remind_resp"] = [x["body"] for x in resp[j3:]]
    check(len(ra) == 2, f"one turn, two remind actions carried out: {RES['remind_acts']}")
    tk = get("/brain/tasks", key)
    rem = [t for t in tk.get("tasks") or [] if t.get("id") not in base["all_task_ids"] and t.get("kind") == "reminder"
           and t.get("state") == "open" and float(t.get("due") or 0) > t1]
    oven = next((t for t in rem if "oven" in t.get("text", "").lower()), None)
    stretch = next((t for t in rem if "stretch" in t.get("text", "").lower()), None)
    RES["reminders"] = [{k: t.get(k) for k in ("id", "text", "due", "due_hm", "due_label")} for t in rem]

    def in_minute(t, mins):
        d = float((t or {}).get("due") or 0)
        return t and (time.strftime("%H:%M", time.localtime(d)) == time.strftime("%H:%M", time.localtime(t1 + mins * 60))
                      or abs(d - t1 - mins * 60) <= 45)
    check(len(rem) == 2 and in_minute(oven, 3) and in_minute(stretch, 4),
          f"both reminders in the server's list: oven due {(oven or {}).get('due_hm')} ({float((oven or {}).get('due') or 0) - t1:.0f} s), "
          f"stretch due {(stretch or {}).get('due_hm')} ({float((stretch or {}).get('due') or 0) - t1:.0f} s)")
    # Done before they come due (see the docstring), through the route the card's Done uses
    dres = []
    for t in rem:
        dres.append(page.evaluate("id => termApi('/brain/task', {op:'done', id, confirmed:true})", t["id"]))
    t_done = time.time()
    RES["done"] = dres
    RES["done_margin_s"] = [round(float(t["due"]) - t_done) for t in rem]
    tk = get("/brain/tasks", key)
    st = {t["id"]: t.get("state") for t in tk.get("tasks") or [] if t["id"] in {x["id"] for x in rem}}
    check(rem and all(d.get("ok") for d in dres) and all(v == "done" for v in st.values()),
          f"Done cleared both ({st}), {RES['done_margin_s']} s before they were due")

    # ------------------------------------------------------------ 3. two settings in one request
    s0 = page.evaluate("() => ({length: S.length, appearance: S.appearance, theme: document.documentElement.dataset.theme || ''})")
    RES["settings_before"] = s0
    i4 = len(reqs)
    r5 = say(page, "make replies shorter and use the light theme", 90)
    page.wait_for_timeout(2000)
    s1 = page.evaluate("() => ({length: S.length, appearance: S.appearance, theme: document.documentElement.dataset.theme || ''})")
    RES["settings_after"] = s1
    RES["settings_reply"] = r5
    RES["settings_requests"] = [{"path": r["path"], "body": r["body"]} for r in reqs[i4:] if r["path"] != "/v1/chat/completions"]
    sdom = page.evaluate("""() => { const ms = [...document.querySelectorAll('#log > *')].reverse();
        const last = ms.find(e => e.querySelector('ul,ol') || /shorter|light/i.test(e.innerText));
        if (!last) return null; const l = last.querySelector('ul,ol');
        return {list: l ? l.tagName : null, items: l ? [...l.querySelectorAll(':scope > li')].map(x => x.innerText.trim()) : [],
                text: last.innerText.slice(0, 400), undo: [...last.querySelectorAll('button')].map(b => b.innerText.trim())}; }""")
    RES["settings_dom"] = sdom
    check(s1["appearance"] == "light" and s1["theme"] == "light", f"light theme applied ({s0['appearance']} -> {s1['appearance']}, data-theme {s1['theme']})")
    check(s0["length"] == "normal" and s1["length"] == "brief",
          f"replies shorter ({s0['length']} -> {s1['length']})")
    # fixed after the first run: 1.3.1 says a pair that loosens nothing as one line, "Done: reply length brief, appearance
    # light." with one Undo; the old check wanted the word "shorter"
    stext = (sdom or {}).get("text", "").lower()
    check(sdom and (sdom.get("list") or len(sdom.get("items") or []) >= 2
                    or (("shorter" in stext or "length" in stext or "brief" in stext) and "light" in stext)),
          f"one line/list for both: {sdom}")
    check(not [r for r in reqs[i4:] if r["path"] == "/brain/prefs"], "no server preference was touched (both are page settings)")
    # restore both through the page's own way (Undo if shown, else the controls)
    undone = page.evaluate("""() => { const ms = [...document.querySelectorAll('#log > *')].reverse();
        for (const m of ms) { const b = [...m.querySelectorAll('button')].find(x => /^\\s*Undo\\s*$/.test(x.innerText)); if (b) { b.click(); return true; } }
        return false; }""")
    page.wait_for_timeout(1500)
    s2 = page.evaluate("() => ({length: S.length, appearance: S.appearance, theme: document.documentElement.dataset.theme || ''})")
    RES["settings_undo_clicked"] = undone
    RES["settings_restored"] = s2
    check(undone and s2["length"] == s0["length"] and s2["appearance"] == s0["appearance"],
          f"Undo restored both ({s2})")

    # ------------------------------------------------------------ the reminders' minutes pass with nothing fired
    last_due = max([float(t["due"]) for t in rem] or [time.time()])
    while time.time() < last_due + 70:
        page.wait_for_timeout(2000)
    tk = get("/brain/tasks?since=" + str(base["tasks_seq"] or 0), key)
    fired = [f for f in tk.get("fired") or [] if f.get("id") in {x["id"] for x in rem} or f.get("id") in {x["id"] for x in RES["top_tasks"]}]
    RES["fired_after"] = fired
    check(not fired, "nothing of this run came due (the done reminders never fired, so nothing reached the phone feed as a reminder)")
    RES["errors_end"] = errors
    RES["csp_console"] = csp
    check(not csp, f"no CSP lines in the console during the live run ({len(csp)})")
    RES["guarded"] = guarded
    RES["guarded_paths"] = sorted({g["path"] for g in guarded})
    RES["requests"] = [r for r in reqs if r["path"] != "/v1/chat/completions"]
    RES["chat_calls"] = sum(1 for r in reqs if r["path"] == "/v1/chat/completions")
    br.close()

RES["after"] = {"t": time.time(), "timeline": lines(TIFACE / "logs" / "timeline.jsonl"), "turns": lines(TIFACE / "logs" / "turns.jsonl"),
                "egress": lines(TIFACE / "logs" / "egress.jsonl"), "tasks_seq": get("/brain/tasks", key).get("seq")}
RES["passed"] = sum(1 for c in RES["checks"] if c["ok"])
RES["failed"] = sum(1 for c in RES["checks"] if not c["ok"])
dump()
out(f"{RES['passed']} passed, {RES['failed']} failed")
