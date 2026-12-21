"""Watch the trial's server: CPU every 30 s (psutil, the process listening on 8750), whether the page answers, and new
error lines in its logs. Usage: monitor.py <label> <minutes>  -> scratch/mon_<label>.json
"""
import json
import re
import statistics
import sys
import time

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import TIFACE, dump, out, server_pid, up  # noqa: E402
import psutil  # noqa: E402

LOGS = {"server": TIFACE / "logs" / "luke-server.log", "phone": TIFACE / "logs" / "phone.log",
        "update": TIFACE / "logs" / "update.log"}
ERR = re.compile(r"Traceback|\bError\b|Exception|error:|failed", re.I)


def sizes():
    return {k: (p.stat().st_size if p.exists() else 0) for k, p in LOGS.items()}


def new_lines(start):
    res = {}
    for k, p in LOGS.items():
        if not p.exists():
            res[k] = []
            continue
        with open(p, "rb") as f:
            f.seek(min(start.get(k, 0), p.stat().st_size))
            res[k] = f.read().decode("utf-8", "replace").splitlines()
    return res


def main(label, minutes, every=30):
    ncpu = psutil.cpu_count() or 1
    start = sizes()
    t_end = time.time() + minutes * 60
    samples, pids = [], []
    proc = None
    while True:
        pid = server_pid()
        if pid and (proc is None or proc.pid != pid):
            proc = psutil.Process(pid)
            proc.cpu_percent(None)
            pids.append(pid)
            time.sleep(1)
        cpu = None
        try:
            cpu = proc.cpu_percent(None) if proc else None
            rss = proc.memory_info().rss // (1 << 20) if proc else None
            thr = proc.num_threads() if proc else None
        except psutil.Error:
            proc, rss, thr = None, None, None
        wake = None
        try:                                    # is the wake-phrase listener (microphone + recogniser) running?
            from common import get, page_key
            wake = (get("/stats", key=page_key())[1].get("wake") or {}).get("listening")
        except Exception:  # noqa: BLE001
            pass
        s = {"t": time.time(), "pid": pid, "cpu_core_pct": cpu, "cpu_machine_pct": (cpu / ncpu) if cpu is not None else None,
             "rss_mb": rss, "threads": thr, "page_up": up(), "wake_listening": wake}
        samples.append(s)
        out(f"{time.strftime('%H:%M:%S')} pid {pid} cpu {cpu}% of a core, rss {rss} MB, threads {thr}, page {s['page_up']}, wake {wake}")
        if time.time() >= t_end:
            break
        time.sleep(every)
    lines = new_lines(start)
    errs = {k: [ln for ln in v if ERR.search(ln)] for k, v in lines.items()}
    vals = [s["cpu_core_pct"] for s in samples[1:] if s["cpu_core_pct"] is not None]
    res = {"label": label, "minutes": minutes, "ncpu": ncpu, "pids": pids, "samples": samples,
           "cpu_mean": statistics.mean(vals) if vals else None, "cpu_median": statistics.median(vals) if vals else None,
           "cpu_max": max(vals) if vals else None, "page_down_samples": sum(1 for s in samples if not s["page_up"]),
           "new_log_lines": {k: len(v) for k, v in lines.items()}, "error_lines": errs,
           "rss_first_last": [samples[0]["rss_mb"], samples[-1]["rss_mb"]]}
    dump(f"mon_{label}.json", res)
    out(json.dumps({k: v for k, v in res.items() if k not in ("samples",)}, indent=1)[:4000])


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]))
