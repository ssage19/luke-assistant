"""Screenshots of the offline page with headless Microsoft Edge (local file only; no server, no other browser).

    python shoot.py                         # base.html, every state at 1500x900, idle at 3 more sizes -> shots\\
    python shoot.py themed.html -o myshots  # the same set for a themed page
    python shoot.py themed.html --only idle,opened --sizes 1500x900,1280x720
    python shoot.py themed.html --one "state=opened&row=2" --sizes 1500x900 --name opened-row2

Each run uses its own throw-away Edge profile, so it never touches a browser that is already open.
"""
import argparse, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
EDGE = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]
STATES = ["idle", "listening", "thinking", "speaking", "asleep", "settings", "tune", "opened", "critical", "claudeoff",
          # beyond the ten asked for
          "empty", "holding", "standby", "settings-adv", "tune-line", "tune-result", "toast", "alerts"]
IDLE_SIZES = ["1920x1080", "1280x720", "900x700"]
EXTRA = [("conversation-tall", "state=idle", "1500x2600"), ("opened-row2", "state=opened&row=2", "1500x900"),
         ("opened-row3-permission", "state=opened&row=3", "1500x900"), ("machine-open", "state=idle&machine=open&desk=bottom", "1500x900"),
         ("idle-mode-deep", "state=idle&mode=deep", "1500x900")]


def shot(edge, page, query, size, out, budget=4000):
    w, h = size.split("x")
    prof = tempfile.mkdtemp(prefix="luke_shot_")
    try:
        url = page.resolve().as_uri() + "?" + query + ("" if "still=" in query else "&still=1")
        cmd = [edge, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--disable-extensions", "--mute-audio",
               f"--user-data-dir={prof}", f"--window-size={w},{h}", f"--virtual-time-budget={budget}", f"--screenshot={out}", url]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90, check=False)
    finally:
        shutil.rmtree(prof, ignore_errors=True)
    return out.exists() and out.stat().st_size > 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("page", nargs="?", default=str(HERE / "base.html"))
    ap.add_argument("-o", "--out", default=None)
    ap.add_argument("--only", help="comma-separated states")
    ap.add_argument("--sizes", help="comma-separated WxH for the states (default 1500x900)")
    ap.add_argument("--one", help="a single query string, e.g. state=opened&row=2")
    ap.add_argument("--name", help="file name stem for --one")
    ap.add_argument("--budget", type=int, default=4000)
    a = ap.parse_args()
    edge = next((e for e in EDGE if Path(e).exists()), None)
    if not edge:
        sys.exit("msedge.exe not found")
    page = Path(a.page).resolve()
    out = Path(a.out).resolve() if a.out else page.parent / "shots"
    out.mkdir(parents=True, exist_ok=True)
    jobs = []
    if a.one:
        for s in (a.sizes or "1500x900").split(","):
            jobs.append((a.name or a.one.replace("state=", "").replace("&", "_").replace("=", "-"), a.one, s))
    else:
        states = a.only.split(",") if a.only else STATES
        for st in states:
            for s in (a.sizes or "1500x900").split(","):
                jobs.append((st, "state=" + st, s))
        if not a.only and not a.sizes:
            jobs += [("idle", "state=idle", s) for s in IDLE_SIZES] + EXTRA
    bad = 0
    for name, query, size in jobs:
        f = out / f"{name}_{size}.png"
        if f.exists():
            f.unlink()
        ok = shot(edge, page, query, size, f, a.budget)
        bad += not ok
        print(("ok   " if ok else "FAIL ") + f.name)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
