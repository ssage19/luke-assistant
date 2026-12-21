"""The web app's New Task sheet (1.2.0, 2026-12-20) in a real browser (Edge headless, phone-sized, fresh profile)
against the stand-in Luke of eval/webapp_build/standin.py, with the REAL luke_newproj behind /phone/folders and
/phone/folder/new over a scratch folder, and POST /phone/new recorded instead of opening a session.

    python t_newtask_page.py [--shots]     (the system Python, which has Playwright)
"""
import os
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "webapp_build"))
import standin  # noqa: E402

PORT = 18761
P = standin.start(PORT)
import luke_newproj as N  # noqa: E402
import luke_remote as R  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

SHOTS = HERE / "shots"
WANT_SHOTS = "--shots" in sys.argv
BASE = f"http://127.0.0.1:{PORT}"
APP = BASE + "/phone/app/"
ok, fails, errors = 0, [], []


def check(c, what):
    global ok
    if c:
        ok += 1
    else:
        fails.append(what)
        print("FAIL:", what)


def until(fn, t=8.0):
    end = time.time() + t
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.1)
    return False


# a scratch place (not under AppData: that is private and refused as a place)
TMP = HERE / "scratch" / f"web-{os.getpid()}"
ROOT = TMP / "Projects"
for d in ("Alpha", "Beta/inner", "Gamma"):
    (ROOT / d).mkdir(parents=True, exist_ok=True)
(ROOT / "Alpha" / ".git").mkdir()
N.register()
okk, msg, _ = N.set_roots(add=str(ROOT))
assert okk, msg

STARTED = []
R.projects = lambda: {"projects": [{"key": "kkkkkkkkkkkk", "name": "Kestrel Forge", "folder": "Kestrel Forge", "project_id": "a1b2c3d4",
                                    "state": "needs_you", "preset": {}}], "models": [], "efforts": [], "modes": []}
with R._LOCK:
    R._KEYS["kkkkkkkkkkkk"] = str(ROOT / "Alpha")


def new_task(dev, d):
    STARTED.append((R._KEYS.get(d.get("key")), d.get("prompt")))
    return 200, {"ok": True, "name": Path(R._KEYS.get(d.get("key"), "x")).name, "session_id": "host:kf1"}


R.new_task = new_task

# GitHub (1.2.1): gh is a stand-in, nothing reaches GitHub
GH_CALLS = []


def fake_gh(args, cwd=None, timeout=60):
    GH_CALLS.append(list(args))
    if args[:2] == ["auth", "status"]:
        return 0, "github.com\n  \u2713 Logged in to github.com account robin-example (keyring)\n"
    return 0, "https://github.com/robin-example/" + args[2] + "\n"


N._run_gh, N._gh_exe = fake_gh, (lambda: "gh")
N._GH["v"] = None

with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 360, "height": 780}, is_mobile=True, has_touch=True, device_scale_factor=2,
                         color_scheme="dark")
    page = ctx.new_page()
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
    page.goto(APP)
    page.wait_for_selector("#v-pair:not([hidden])")
    page.fill("#pairCode input >> nth=0", P.make_code()["code"])
    page.click("#pairBtn")
    page.wait_for_selector("#v-luke:not([hidden])", timeout=10000)

    page.click("#tabs [data-tab=sessions]")
    page.wait_for_selector("#newTaskBtn:visible")
    check(page.text_content("#newTaskBtn").strip() == "New Task", "Sessions has a New Task button")
    page.click("#newTaskBtn")
    page.wait_for_selector("#taskPanel .sheet")
    check(page.text_content("#taskTitle") == "New Task", "the sheet opens, titled New Task")
    check(until(lambda: "Kestrel Forge" in page.text_content("#taskPanel")), "Projects lists the projects")
    check(page.is_disabled("#taskPanel .btn.prominent"), "Start waits until a place is chosen")
    page.click("#taskPanel .pickbtn >> nth=0")
    check(page.get_attribute("#taskPanel .pickbtn >> nth=0", "aria-checked") == "true" and not page.is_disabled("#taskPanel .btn.prominent")
          and "Runs in Kestrel Forge" in page.text_content("#taskPanel"), "choosing a project enables Start and says where it runs")

    page.click("#taskPanel .segmented [role=radio] >> text=Folders")
    check(until(lambda: page.locator("#taskPanel .pickrow").count() == 3), "Folders lists the place's folders")
    names = page.eval_on_selector_all("#taskPanel .pickrow .cell-title", "els => els.map(e => e.textContent)")
    check(names == ["Alpha", "Beta", "Gamma"], f"names in order, no files or hidden ones ({names})")
    check("Git repository" in page.text_content("#taskPanel .pickrow >> nth=0"), "a repository is marked")
    check(page.locator("#taskPanel .pickrow >> nth=1").locator(".opener").count() == 1
          and page.locator("#taskPanel .pickrow >> nth=0").locator(".opener").count() == 0, "only a folder with folders in it can be opened")
    if WANT_SHOTS:
        page.screenshot(path=str(SHOTS / "web-folders.png"))
    page.click("#taskPanel .pickrow >> nth=1 >> .opener")
    check(until(lambda: "Use Beta" in page.text_content("#taskPanel")), "one level down: “Use Beta” chooses the folder itself")
    check(page.locator("#taskPanel .pickrow .opener").count() == 0, "nothing opens further than two levels")
    check(page.is_visible("#taskPanel .crumb .btn"), "Back is offered")
    page.click("#taskPanel .crumb .btn")
    check(until(lambda: page.locator("#taskPanel .pickrow").count() == 3), "Back returns to the place")

    page.click("#taskPanel .act-row .btn >> text=New Folder")
    page.wait_for_selector("#mkName")
    check(page.evaluate("document.activeElement.id") == "mkName", "New Folder puts the cursor in the name")
    check(page.get_attribute("#taskPanel .mk .switch", "aria-checked") == "true", "Start a git repository is on by default")
    page.keyboard.type("bad:name")
    check("can’t hold" in page.text_content("#mkErr") and page.is_disabled("#taskPanel .mk .btn.small"), "a bad name is refused as it is typed")
    if WANT_SHOTS:
        page.screenshot(path=str(SHOTS / "web-newfolder-error.png"))
    page.fill("#mkName", "Wren Mill")
    check(page.text_content("#mkErr") == "" and not page.is_disabled("#taskPanel .mk .btn.small"), "a good name enables Make Folder")
    page.click("#taskPanel .mk .btn.small")
    check(until(lambda: (ROOT / "Wren Mill").is_dir()), "the folder is made on the PC")
    check(until(lambda: "Runs in Wren Mill" in page.text_content("#taskPanel")), "the new folder is chosen for the task")
    check((ROOT / "Wren Mill" / ".git").is_dir() == bool(shutil.which("git")), "with git init in it")
    check(until(lambda: "Made Wren Mill" in page.text_content("#toast")), "a toast says it was made")
    check(page.locator("#mkName").count() == 0, "the form closes")
    page.fill("#taskText", "Set up a Python package skeleton.")
    page.wait_for_timeout(400)
    geo = page.evaluate("(() => { const t = document.querySelector('#taskText'), l = t.nextElementSibling; return [parseFloat(getComputedStyle(t).paddingTop), l.getBoundingClientRect().bottom - t.getBoundingClientRect().top]; })()")
    check(geo[1] <= geo[0], f"the floated label sits above the words (label bottom {geo[1]:.1f} px, words from {geo[0]:.1f} px)")
    if WANT_SHOTS:
        page.screenshot(path=str(SHOTS / "web-newfolder-made.png"))
    page.click("#taskPanel .btn.prominent")
    check(until(lambda: STARTED == [(str(ROOT / "Wren Mill"), "Set up a Python package skeleton.")]),
          f"Start sends the folder's key and the first instruction (never a path) {STARTED}")
    check(until(lambda: page.is_hidden("#taskPanel")), "the sheet closes")

    check(until(lambda: page.is_visible("#v-session")), "the new session opens")
    # refusals from the server reach the form
    page.click("#tabs [data-tab=sessions]")
    page.click("#newTaskBtn")
    page.click("#taskPanel .segmented [role=radio] >> text=Folders")
    until(lambda: page.locator("#taskPanel .pickrow").count() == 4)
    page.click("#taskPanel .act-row .btn >> text=New Folder")
    page.fill("#mkName", "Gamma")
    page.click("#taskPanel .mk .btn.small")
    check(until(lambda: "exists already" in page.text_content("#mkErr")), "an existing name: the server's refusal is shown")
    # the GitHub switch (1.2.1)
    check(page.get_attribute("#mkGh", "aria-checked") == "false" and not page.is_disabled("#mkGh")
          and "As robin-example on GitHub." in page.text_content("#taskPanel .mk"), "Create a private GitHub repo: off by default, says which account")
    page.click("#taskPanel .mk .switch >> nth=0")
    check(page.is_disabled("#mkGh"), "turning git off disables the GitHub switch")
    page.click("#taskPanel .mk .switch >> nth=0")
    page.click("#mkGh")
    page.fill("#mkName", "Osprey Bank")
    page.click("#taskPanel .mk .btn.small")
    check(until(lambda: "private GitHub repo" in page.text_content("#toast")), "made with a private GitHub repo, and said so")
    check(any(c[:3] == ["repo", "create", "Osprey-Bank"] and "--private" in c for c in GH_CALLS), f"gh repo create … --private was run {GH_CALLS[-1:]}")
    page.click("#taskPanel .sheet-head .btn")

    # no place chosen on the PC
    N.set_roots(remove=str(ROOT))
    page.wait_for_selector("#taskPanel", state="hidden")
    page.click("#newTaskBtn")
    page.click("#taskPanel .segmented [role=radio] >> text=Folders")
    check(until(lambda: "Settings › Phones" in page.text_content("#taskPanel")), "with no place chosen, it says where to choose one")
    if WANT_SHOTS:
        page.screenshot(path=str(SHOTS / "web-noroots.png"))
    br.close()

errors = [e for e in errors if "status of 409" not in e]          # the refusal of an existing name, logged by the browser
check(not errors, f"no console errors {errors[:3]}")
shutil.rmtree(TMP, ignore_errors=True)
print(f"{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
