"""Watch the trial's server (adapted from check1/monitor.py): CPU every 30 s (psutil, the process listening on 8750),
RSS, threads, whether the page answers, and new error/traceback lines in its logs. Unlike check1 it never asks /stats
(that marks a window in use on the trial). Usage: monitor.py <label> <minutes>  -> scratch/mon_<label>.json
"""
import json
import re
import statistics
import sys
import time

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import LOGS, dump, log_sizes, out, server_pid, up  # noqa: E402
import psutil  # noqa: E402

ERR = re.compile(r"Traceback|\bError\b|Exception|error:|failed", re.I)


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
    start = log_sizes()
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
        cpu = rss = thr = None
        try:
            if proc:
                cpu = proc.cpu_percent(None)
                rss = proc.memory_info().rss // (1 << 20)
                thr = proc.num_threads()
        except psutil.Error:
            proc = None
        s = {"t": time.time(), "pid": pid, "cpu_core_pct": cpu, "cpu_machine_pct": (cpu / ncpu) if cpu is not None else None,
             "rss_mb": rss, "threads": thr, "page_up": up()}
        samples.append(s)
        out(f"{time.strftime('%H:%M:%S')} pid {pid} cpu {cpu}% of a core, rss {rss} MB, threads {thr}, page {s['page_up']}")
        if time.time() >= t_end:
            break
        time.sleep(every)
    lines = new_lines(start)
    errs = {k: [ln for ln in v if ERR.search(ln)] for k, v in lines.items()}
    vals = [s["cpu_core_pct"] for s in samples[1:] if s["cpu_core_pct"] is not None]
    res = {"label": label, "minutes": minutes, "ncpu": ncpu, "pids": pids, "samples": samples,
           "cpu_mean": round(statistics.mean(vals), 2) if vals else None,
           "cpu_median": round(statistics.median(vals), 2) if vals else None,
           "cpu_max": max(vals) if vals else None, "page_down_samples": sum(1 for s in samples if not s["page_up"]),
           "new_log_lines": {k: len(v) for k, v in lines.items()}, "error_lines": errs,
           "rss_first_last": [samples[0]["rss_mb"], samples[-1]["rss_mb"]],
           "threads_first_last": [samples[0]["threads"], samples[-1]["threads"]]}
    dump(f"mon_{label}.json", res)
    out(json.dumps({k: v for k, v in res.items() if k not in ("samples",)}, indent=1)[:4000])


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]))
