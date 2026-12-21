"""Check 2b: a reminder and a scheduled tell, typed into Luke's REAL page (headless Edge) against the RUNNING trial on 8750.

  python eval\\validate_build\\live\\t_live_reminders.py          (system Python with Playwright)

1. "remind me in 3 minutes to check the oven": the reminder is created (the server's list), comes due within the right
   minute (/brain/tasks fired, /stats.tasks), its card shows on the page, Done on the card clears it.
2. "in 4 minutes tell Wren Mill to reply with just the word ready" against the scratch project Wren Mill opened in the
   session host: the timed instruction is created with the right time, target and message, and is then DROPPED before
   it fires (a fired instruction posts a kind-"luke" line to the phone feed, which the paired physical phone's app shows
   as a notification: the ground rules forbid that). watchdog.py drops it too, as a safety net. At the minute it would
   have fired, the same message is given to the session through the PC's own send route (/session_send, which posts
   nothing to the phone feed), and the session's answer is read from its transcript.
Guards: /phonelink/lines and /phonelink/page are answered by the test (the page would copy its lines to the phone's feed
as kind "luke" lines); every other /phonelink POST is answered by the test too and recorded. Speech is off.
Writes scratch/run_live.json. Cleanup is cleanup_live.py.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_live import BASE, HERE, SCRATCH, TIFACE, WREN, dump, get, out, page_key, post, unwhen_wren  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

RES = {"checks": [], "notes": []}


def check(c, what, **ev):
    RES["checks"].append({"ok": bool(c), "what": what, **ev})
    out(("ok   " if c else "FAIL ") + what)
    return c


def lines(p):
    try:
        return sum(1 for _ in open(p, encoding="utf-8", errors="replace"))
    except FileNotFoundError:
        return 0


def projects_dirs():
    root = Path.home() / ".claude" / "projects"
    return sorted(d.name for d in root.iterdir() if d.is_dir() and "Wren-Mill" in d.name)


key = page_key()
# ---------------------------------------------------------------- 0. the trial, push settings, baselines
ver = get("/update/state", key).get("version")
RES["version"] = ver
if not check(ver == "1.3.0", f"the trial runs the 1.3 RC (version {ver})"):
    dump("run_live.json", RES)
    sys.exit(1)
ph = json.loads((TIFACE / "luke_phone.json").read_text(encoding="utf-8"))
push = {"push_content": (ph.get("settings") or {}).get("push_content"),
        "devices": [{"name": d.get("name"), "app": d.get("app_version"), "fcm": bool(d.get("fcm")),
                     "webpush": len(d.get("webpush") or []), "prefs": d.get("prefs")} for d in ph.get("devices") or []],
        "fcm_key_file": (TIFACE / "phone" / "firebase-service-account.json").exists(),
        "vapid_file": (TIFACE / "phone" / "vapid.json").exists()}
RES["push"] = push
check(not push["fcm_key_file"] and not push["vapid_file"] and not any(d["fcm"] or d["webpush"] for d in push["devices"]),
      "no server push is possible: no Firebase key, no VAPID key, no phone has an FCM token or a web-push subscription")
base = {"timeline": lines(TIFACE / "logs" / "timeline.jsonl"), "turns": lines(TIFACE / "logs" / "turns.jsonl"),
        "tasks_seq": get("/brain/tasks", key).get("seq"), "trig_seq": get("/brain/triggers", key).get("seq"),
        "stats_tasks": get("/stats", key).get("tasks"), "stats_triggers": get("/stats", key).get("triggers"),
        "proj_dirs": projects_dirs(), "t": time.time()}
RES["base"] = base
out("baseline", json.dumps(base))

# ---------------------------------------------------------------- 1. the scratch project, opened in the session host
(WREN / ".claude").mkdir(parents=True, exist_ok=True)
(WREN / ".claude" / "settings.local.json").write_text(json.dumps({"permissions": {"defaultMode": "default"}}, indent=2),
                                                      encoding="utf-8")
(WREN / "README.md").write_text("Wren Mill: a made-up scratch project for Luke's live check 2b.\n", encoding="utf-8")
op = post("/term/open", {"folder": str(WREN)}, key)
RES["open"] = op
check(op.get("ok") and op.get("id"), f"Wren Mill opened in the session host ({op.get('mode')}, id {op.get('id')})")
hid = op.get("id")
row, t_end = None, time.time() + 120
while time.time() < t_end:
    st = get("/term/state", key)
    row = next((s for s in st.get("sessions") or [] if s.get("id") == hid), None)
    if row and row.get("state") in ("input", "prompt"):
        break
    time.sleep(1.5)
RES["host_row"] = row
if not check(row and row.get("state") == "input", f"the session reached its input box (state {row and row.get('state')})"):
    RES["notes"].append("session did not reach its input box; stopped before any turn")
    dump("run_live.json", RES)
    sys.exit(1)
# A conversation with nothing said in it has no transcript and is not a board row (seen in run 1: no row after 45 s,
# and the timed tell was then refused). Give it a first line so it is a project Luke can name.
prime = post("/session_send", {"to": "host:" + hid, "text": "reply with just the word hello"}, key)
RES["prime"] = prime
check(prime.get("ok"), f"first line typed into Wren Mill so it has a transcript: {prime}")
brow, t_end = None, time.time() + 120
while time.time() < t_end:
    b = get("/board", key, timeout=40)
    brow = next((r for r in b.get("projects") or b.get("rows") or (b if isinstance(b, list) else []) if r.get("name") == "Wren Mill"), None)
    if brow:
        break
    time.sleep(2)
RES["board_row"] = {k: (brow or {}).get(k) for k in ("name", "state", "label", "linked", "folder", "id", "sid")}
check(bool(brow), f"Wren Mill is a board row ({RES['board_row'].get('state')})")

# ---------------------------------------------------------------- 2. the real page, speech off, phone lines held back
INIT = """
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: false, brain: true });
localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('luke.takeCharge', '1');
"""
reqs, guarded, act_resp = [], [], []


def on_resp(r):
    if r.url.split("?")[0].endswith("/brain/act") or r.url.split("?")[0].endswith("/brain/task"):
        try:
            act_resp.append({"path": r.url.replace(BASE, ""), "body": r.json()})
        except Exception:  # noqa: BLE001
            pass


def guard(rt):
    guarded.append((rt.request.url.split("?")[0].replace(BASE, ""), rt.request.post_data_json if rt.request.method == "POST" else None))
    rt.fulfill(status=200, content_type="application/json", body='{"ok": true}')


def on_req(r):
    p = r.url.replace(BASE, "").split("?")[0]
    if r.method == "POST" and not p.startswith("/phonelink/"):
        try:
            body = r.post_data_json
        except Exception:  # noqa: BLE001
            body = None
        if p in ("/v1/chat/completions",):
            body = {"n_messages": len((body or {}).get("messages") or [])}
        reqs.append({"t": time.time(), "path": p, "body": body})


def acts(verb, i0=0):
    return [r for r in reqs[i0:] if r["path"] == "/brain/act" and (r["body"] or {}).get("verb") == verb]


def last_reply(page):
    return page.evaluate("() => (history.filter(x=>x.role==='assistant').slice(-1)[0]||{}).content || ''")


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1400, "height": 900})
    ctx.add_init_script(INIT)
    page = ctx.new_page()
    for g in ("**/phonelink/lines", "**/phonelink/page", "**/phonelink/away", "**/phonelink/reply", "**/phonelink/answer",
              "**/phonelink/interrupt", "**/phonelink/code", "**/phonelink/remove", "**/phonelink/settings"):
        page.route(g, guard)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", on_req)
    page.on("response", on_resp)
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof CFG !== 'undefined' && CFG && typeof send === 'function' && modelUp", timeout=60000)
    page.wait_for_timeout(9000)                                     # the start-up greeting goes to the model first
    check(not errors, f"the real page loaded with no script errors ({errors[:2]})")

    # ------------------------------------------------------------ 3. the reminder
    i0 = len(reqs)
    t1 = time.time()
    page.evaluate("t => send(t)", "remind me in 3 minutes to check the oven")
    end = time.time() + 90
    while time.time() < end and not acts("remind", i0):
        page.wait_for_timeout(500)
    page.wait_for_timeout(2500)
    ra = acts("remind", i0)
    RES["remind_act"] = ra
    RES["remind_reply"] = last_reply(page)
    check(len(ra) == 1, f"Claude wrote one remind action and the page carried it out: {[a['body'] for a in ra]}")
    tk = get("/brain/tasks", key)
    task = next((t for t in tk.get("tasks") or [] if "oven" in t.get("text", "").lower() and t.get("state") == "open"), None)
    RES["task"] = task
    due = float((task or {}).get("due") or 0)
    check(task and task.get("kind") == "reminder" and 170 <= due - t1 <= 200,
          f"reminder created in the server's list: “{(task or {}).get('text')}” due {(task or {}).get('due_hm')} "
          f"({due - t1:.0f} s after the turn was typed)")
    st_file = json.loads((TIFACE / "luke_tasks.json").read_text(encoding="utf-8"))
    check(any(t.get("id") == (task or {}).get("id") for t in st_file.get("tasks") or []), "the reminder is in the state file luke_tasks.json")
    out("reply:", RES["remind_reply"])

    # ------------------------------------------------------------ 4. the scheduled tell (created, checked, dropped)
    i1 = len(reqs)
    t2 = time.time()
    subprocess.Popen([sys.executable, str(HERE / "watchdog.py"), str(t2 + 150)],
                     creationflags=0x00000008 | 0x08000000, close_fds=True)   # DETACHED_PROCESS | CREATE_NO_WINDOW
    page.evaluate("t => send(t)", "in 4 minutes tell Wren Mill to reply with just the word ready")
    end = time.time() + 90
    while time.time() < end and not (acts("when", i1) or [r for r in reqs[i1:] if r["path"] in ("/session_send", "/session_start", "/term/send")]):
        page.wait_for_timeout(300)
    wa = acts("when", i1)
    RES["when_act"] = wa
    RES["when_other"] = [r for r in reqs[i1:] if r["path"] in ("/session_send", "/session_start", "/term/send", "/brain/act") and r not in wa]
    tr = get("/brain/triggers", key)
    timed = [w for w in tr.get("timed") or [] if w.get("name") == "Wren Mill" or "Wren Mill" in (w.get("line") or "")]
    RES["timed"] = timed
    tf = TIFACE / "luke_triggers.json"
    raw = json.loads(tf.read_text(encoding="utf-8")) if tf.exists() else {}
    RES["act_responses"] = act_resp
    rawt = [w for w in raw.get("waiting") or [] if w.get("name") == "Wren Mill"]
    RES["timed_raw"] = [{k: w.get(k) for k in ("id", "on", "at", "then", "target", "msg", "origin", "when_label")} for w in rawt]
    dropped = unwhen_wren(key)                                      # at once: it must never fire on the trial
    RES["dropped_now"] = dropped
    t_drop = time.time()
    page.wait_for_timeout(1500)
    RES["when_reply"] = last_reply(page)
    out("reply:", RES["when_reply"])
    check(len(wa) == 1 and not [r for r in RES["when_other"] if r["path"] != "/brain/act"],
          f"Claude wrote one timed instruction and nothing was sent now: {[a['body'] for a in wa]}")
    at = float((rawt[0] if rawt else {}).get("at") or 0)
    check(len(rawt) == 1 and rawt[0].get("on") == "at" and rawt[0].get("then") == "tell"
          and (rawt[0].get("target") or {}).get("name") == "Wren Mill" and "ready" in (rawt[0].get("msg") or "").lower()
          and (time.strftime("%H:%M", time.localtime(at)) == time.strftime("%H:%M", time.localtime(t2 + 240)) or abs(at - t2 - 240) <= 30),
          f"timed tell stored for Wren Mill, {at - t2:.0f} s after the turn (“{(rawt[0] if rawt else {}).get('msg')}”)")
    check(at - t_drop > 150, f"dropped {at - t_drop:.0f} s before it would have fired")
    tr2 = get("/brain/triggers", key)
    check(not [w for w in (tr2.get("timed") or []) + (tr2.get("waiting") or []) if "Wren Mill" in (w.get("line") or "")]
          and not [f for f in tr2.get("fired") or [] if "Wren Mill" in (f.get("line") or "")],
          "nothing for Wren Mill is waiting or fired after the drop")

    # ------------------------------------------------------------ 5. the reminder comes due; the card; Done
    fired, card = None, None
    while time.time() < due + 75:
        tk = get("/brain/tasks?since=" + str(base["tasks_seq"] or 0), key)
        fired = next((f for f in tk.get("fired") or [] if f.get("id") == task["id"]), None)
        if fired:
            break
        page.wait_for_timeout(1000)
    RES["fired"] = fired
    ft = float((fired or {}).get("t") or 0)
    check(fired and 0 <= ft - due < 60 and time.strftime("%H:%M", time.localtime(ft)) == time.strftime("%H:%M", time.localtime(due)) or
          (fired and 0 <= ft - due < 15),
          f"the reminder came due at {time.strftime('%H:%M:%S', time.localtime(ft)) if fired else '-'} "
          f"(due {time.strftime('%H:%M:%S', time.localtime(due))}, {ft - due:.1f} s late) with “{(fired or {}).get('line')}”")
    RES["stats_tasks_after_fire"] = get("/stats", key).get("tasks")
    check((RES["stats_tasks_after_fire"] or {}).get("due", 0) >= 1, f"/stats.tasks shows it due: {RES['stats_tasks_after_fire']}")
    end = time.time() + 20
    while time.time() < end:
        card = page.evaluate("id => { const e = CARDS.els.get('r:'+id); return e ? e.innerText : null; }", task["id"])
        if card:
            break
        page.wait_for_timeout(500)
    RES["card"] = card
    check(card and "oven" in card.lower(), f"its card is on the page: {card!r}")
    page.evaluate("""id => { const e = CARDS.els.get('r:'+id); const b = [...e.querySelectorAll('button')].find(x => /^\\s*Done\\s*$/.test(x.innerText)); b.click(); }""", task["id"])
    page.wait_for_timeout(3000)
    tk = get("/brain/tasks", key)
    t_after = next((t for t in tk.get("tasks") or [] if t.get("id") == task["id"]), None)
    RES["task_after_done"] = t_after
    check(t_after and t_after.get("state") == "done", f"Done on the card cleared it (state {(t_after or {}).get('state')})")
    check(not [r for r in reqs if r["path"] == "/brain/task" and (r["body"] or {}).get("op") != "done"],
          "the only list change the page made was Done")
    page.wait_for_timeout(4000)
    card2 = page.evaluate("id => !!CARDS.els.get('r:'+id)", task["id"])
    check(not card2, "the card has gone")

    # ------------------------------------------------------------ 6. the would-be minute: the same message by the PC's send route
    while time.time() < at:
        page.wait_for_timeout(500)
    t_send = time.time()
    sres = post("/session_send", {"to": "host:" + hid, "text": "reply with just the word ready", "said": "check 2b stand-in for the timed tell"}, key)
    RES["session_send"] = {"t": t_send, "res": sres}
    check(sres.get("ok"), f"at {time.strftime('%H:%M:%S', time.localtime(t_send))} (the instruction's minute) the message was typed into Wren Mill: {sres}")
    page.wait_for_timeout(3000)
    RES["errors_end"] = errors
    RES["guarded"] = guarded
    RES["requests"] = [r for r in reqs if r["path"] not in ("/v1/chat/completions",)][-60:]
    RES["chat_calls"] = sum(1 for r in reqs if r["path"] == "/v1/chat/completions")
    br.close()

# ---------------------------------------------------------------- 7. the session's answer, from its transcript
conv = (get("/term/state", key).get("sessions") and next((s.get("conv") for s in get("/term/state", key)["sessions"] if s.get("id") == hid), "")) or ""
RES["conv"] = conv
answer, count, end = "", 0, time.time() + 120
while time.time() < end:
    files = [f for d in (Path.home() / ".claude" / "projects").iterdir() if d.is_dir() and "Wren-Mill" in d.name
             for f in d.glob("*.jsonl")]
    count, answer = 0, ""
    for f in files:
        for ln in f.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                o = json.loads(ln)
            except ValueError:
                continue
            m = o.get("message") or {}
            c = m.get("content")
            txt = c if isinstance(c, str) else " ".join(x.get("text", "") for x in c or [] if isinstance(x, dict) and x.get("type") == "text")
            if o.get("type") == "user" and "reply with just the word ready" in txt.lower():
                count += 1
            if o.get("type") == "assistant" and count and txt.strip():
                answer = txt.strip()
    if answer:
        break
    time.sleep(2)
RES["transcripts"] = [str(f) for f in files]
check(count == 1, f"the message is in Wren Mill's transcript exactly once ({count})")
check(answer.strip().strip(".").lower() == "ready", f"Wren Mill answered: {answer!r}")
RES["guards_hit"] = sorted({g[0] for g in RES.get("guarded") or []})
RES["after"] = {"timeline": __import__("common_live").TIFACE.joinpath("logs", "timeline.jsonl").exists(),
                "stats_tasks": get("/stats", key).get("tasks"), "stats_triggers": get("/stats", key).get("triggers")}
RES["passed"] = sum(1 for c in RES["checks"] if c["ok"])
RES["failed"] = sum(1 for c in RES["checks"] if not c["ok"])
dump("run_live.json", RES)
out(f"{RES['passed']} passed, {RES['failed']} failed")
