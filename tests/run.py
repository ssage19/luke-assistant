"""Luke's tests, one command. Each suite still lives beside the change it was written for (eval\\<change>\\…); this file
is the list of the ones that are kept current, what each needs, and how to run it.

    python tests/run.py               the offline suites (no running Luke, no Claude, no browser, no speech models)
    python tests/run.py --all         every listed suite; the others need Luke running on this PC, Claude, Playwright
    python tests/run.py brain phone   only suites whose name contains one of these words
    python tests/run.py --list        the list, with what each needs

Exit status 1 when any suite fails. CI (.github/workflows/ci.yml) runs the offline set and `ui/build_page.py --check`.
Tests use synthesized voices and scratch projects only.
"""
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IFACE = ROOT / "interface"
WINDOWS = os.name == "nt"
SYSTEM = "windows" if WINDOWS else "posix"
VENV_PY = IFACE / "server-venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")
PY = os.environ.get("LUKE_PY") or (str(VENV_PY) if VENV_PY.exists() else sys.executable)
BROWSER_PY = os.environ.get("LUKE_BROWSER_PY") or ("python" if WINDOWS else "python3")    # the Python that has Playwright

# name, file (from the repository root), needs: "" offline | "luke" running Luke | "claude" real Claude | "browser",
# and optionally the systems it is for ("windows" | "posix" = Linux and macOS; left out: every system). A suite that
# is not for this system is listed as skipped, with the reason, and does not count as passed.
SUITES = [
    ("page build",            "interface/ui/build_page.py --check", ""),
    ("page script",           "tests/page_syntax.js", ""),
    ("brain unit",            "eval/brain_build/t_brain_unit.py", ""),
    ("screen reading",        "eval/sessions_build/tests/t_screen.py", ""),
    ("phone unit",            "eval/phone_build/tests/t_phone_unit.py", ""),
    ("phone open",            "eval/phone_open_build/t_phone_open.py", ""),
    ("phone allow",           "eval/takecharge_build/t_phone_allow.py", ""),
    ("remote",                "eval/takecharge_build/t_remote.py", ""),
    ("page names",            "eval/takecharge_build/t_page_names.js", ""),
    ("stt repair",            "eval/speech_build/apply/accept/t_stt_repair.py", ""),
    ("items server",          "eval/items712_build/tests/t_items_server.py", ""),
    ("sessions plan",         "eval/handsfree_build/t_sessions.py", ""),
    ("session events",        "eval/events_build/t_events.py", ""),
    ("session events review", "eval/events_build/t_review2.py", ""),
    ("board questions",       "eval/speech_build/board/t_board_questions.py", ""),
    ("normaliser",            "eval/speech_build/apply/server/normaliser_test.py", ""),
    ("console classify",      "eval/ux8_build/tests/t_classify.py", ""),
    ("voice check",           "eval/voice_build/t_tune.py", ""),
    ("setup guards",          "eval/setup_build/t_setup.py", ""),
    ("restart state",         "eval/persist_build/t_persist.py", ""),
    ("doctor",                "eval/doctor_build/t_doctor.py", ""),
    ("rules and instructions", "eval/rules_build/t_rules.py", ""),
    ("claude standby",        "eval/latency_build/t_standby.py", ""),
    ("claude next process",   "eval/latency_build/t_claude_next.py", ""),
    ("watchdog",              "eval/latency_build/t_watchdog.py", ""),
    ("latency page",          "eval/latency_build/t_latency_page.py", "browser"),
    ("learning",              "eval/learn_build/t_learn.py", ""),
    ("server settings",       "eval/settings_build/t_prefs.py", ""),
    ("settings check",        "eval/settings_more_build/t_prefs_check.py", ""),
    ("model memory",          "eval/perf_build/t_memory.py", ""),
    ("real screens",          "tests/screens/t_screens.py", ""),
    ("profile name",          "eval/onboarding_build/t_save_address.py", ""),
    ("web app",               "eval/webapp_build/t_webapp.py", ""),
    ("question filter",       "eval/ui7_build/t_ui7_server.py", ""),
    ("web app page",          "eval/webapp_build/t_webapp_page.py", "browser"),
    ("new task page",         "eval/newproj_build/t_newtask_page.py", "browser"),
    ("project places page",   "eval/newproj_build/t_roots_page.py", "browser luke"),
    ("zoom page",             "eval/newproj_build/t_zoom_page.py", "browser luke"),
    ("connections page",      "eval/connect_build/t_connect_page.py", "browser"),
    ("pairing QR",            "eval/phoneux_build/t_pair_qr.py", ""),
    ("pairing QR page",       "eval/phoneux_build/t_pair_qr_page.py", "browser luke"),
    ("platform",              "eval/posix_build/t_platform.py", ""),
    ("setup and providers",   "eval/setup2_build/t_setup_routes.py", ""),
    ("installer dry run",     "eval/setup2_build/t_install_dry.py", ""),
    ("updater",               "eval/update_build/t_update.py", ""),
    ("release signatures",    "eval/update_build/t_sign.py", ""),
    ("new projects",          "eval/newproj_build/t_newproj.py", ""),
    ("connections",           "eval/connect_build/t_connect.py", ""),
    ("connection scope",      "eval/connect_build/t_connect_scope.py", ""),
    ("sign-in connections",   "eval/signin_build/t_signin.py", ""),
    ("sign-in connections page", "eval/signin_build/t_signin_page.py", "browser"),
    ("easier setup",          "eval/easysetup_build/t_easysetup.py", ""),
    ("easier setup page",     "eval/easysetup_build/t_easysetup_page.py", "browser"),
    ("hosted connections",    "eval/mcp_remote_build/t_mcp_remote.py", ""),
    ("hosted connections page", "eval/mcp_remote_build/t_mcp_remote_page.py", "browser"),
    ("page write hold",       "eval/testhold_build/t_page_hold.py", "browser"),
    ("hosted address pinned", "eval/review131_build/t_rebind.py", ""),
    ("settings from a reply page", "eval/review131_build/t_conn_sets_page.py", "browser"),
    ("time parser",           "eval/tasks_build/t_when.py", ""),
    ("tasks and reminders",   "eval/tasks_build/t_tasks.py", ""),
    ("tasks page",            "eval/tasks_build/t_tasks_page.py", "browser"),
    ("today",                 "eval/today_build/t_today.py", ""),
    ("today page",            "eval/today_build/t_today_page.py", "browser"),
    ("wrap-up and care",      "eval/wrapup_build/t_wrapup.py", ""),
    ("wrap-up page",          "eval/wrapup_build/t_wrapup_page.py", "browser"),
    ("since you left",        "eval/since_build/t_since.py", ""),
    ("since you left page",   "eval/since_build/t_since_page.py", "browser"),
    ("several parts",         "eval/multipart_build/t_multipart.py", ""),
    ("several parts page",    "eval/multipart_build/t_multipart_page.py", "browser"),
    ("record",                "eval/record_build/t_record.py", ""),
    ("record page",           "eval/record_build/t_record_page.py", "browser"),
    ("handoff",               "eval/handoff_build/t_handoff.py", ""),
    ("handoff page",          "eval/handoff_build/t_handoff_page.py", "browser"),
    ("workbench",             "eval/workbench_build/t_workbench.py", ""),
    ("workbench page",        "eval/workbench_build/t_workbench_page.py", "browser"),
    ("scheduled work",        "eval/schedule_build/t_schedule.py", ""),
    ("scheduled work page",   "eval/schedule_build/t_schedule_page.py", "browser"),
    ("1.3 review",            "eval/review13_build/t_review13.py", ""),
    ("one-line install",      "eval/update_build/t_install_oneline.py", ""),
    ("uninstall",             "eval/update_build/t_uninstall.py", ""),
    ("diagnostics report",    "eval/update_build/t_diag.py", ""),
    ("security fixes",        "eval/security_build/t_security_fixes.py", ""),
    ("page script policy",    "eval/csp_build/t_csp.py", ""),
    ("page script policy page", "eval/csp_build/t_csp_page.py", "browser"),
    ("cleanup",               "eval/cleanup_build/t_cleanup.py", ""),
    ("connect my phone",      "eval/tailscale_build/t_tailscale.py", ""),
    ("connect my phone page", "eval/tailscale_build/t_tailscale_page.py", "browser"),
    ("away guard",            "eval/fix131_build/t_away_guard.py", ""),
    ("who answers",           "eval/fix131_build/t_who_answers.py", ""),
    ("project git is safe",   "eval/fix131_build/t_git_safe.py", ""),
    ("phone words",           "eval/fix131_build/t_phone_words.py", ""),
    ("phone profile",         "eval/fix131_build/t_phone_profile.py", ""),
    ("answers page",          "eval/fix131_build/t_page_answers.py", "browser"),
    ("page fixes",            "eval/fix131_build/t_page_rest.py", "browser"),
    ("1.3.1 polish page",     "eval/polish131_build/t_polish131_page.py", "browser"),
    ("calendar links kept safe", "eval/callink_build/t_cal_secret.py", ""),
    ("setup by voice page",   "eval/voiceguide_build/t_voice_guide_page.py", "browser"),
    ("posix session host",    "eval/posix_build/t_posix_host.py", "", "posix"),
    ("brain bench",           "eval/brain_build/bench.py", "claude"),
    ("brain page",            "eval/brain_build/t_brain_page.py", "browser luke"),
    ("follow-ups",            "eval/takecharge_build/t_followups.py", "browser luke"),
    ("pc inbox",              "eval/takecharge_build/t_pc_inbox.py", "browser luke"),
    ("board close",           "eval/board_close/t_board_close.py", "browser luke"),
    ("settings by voice",     "eval/settings_build/t_settings_page.py", "browser luke"),
    ("more settings by voice", "eval/settings_more_build/t_settings_more_page.py", "browser luke"),
    ("onboarding",            "eval/onboarding_build/t_onboarding_page.py", "browser luke"),
    ("setup wizard page",     "eval/wizard_build/t_wizard_page.py", "browser luke"),
    ("live cards",            "eval/ui7_build/t_ui7_page.py", "browser luke"),
    ("learning page",         "eval/learn_build/t_learn_page.py", "browser luke"),
    ("motion page",           "eval/motion_build/t_motion_page.py", "browser luke"),
    ("updates page",          "eval/update_build/t_updates_page.py", "browser luke"),
    ("setup help page",       "eval/setuphelp_build/t_setup_help.py", "browser luke"),
    ("brain live",            "eval/brain_build/t_brain_live.py", "browser luke claude"),
    ("names live",            "eval/stt_names/t_names_live.py", "luke"),
]

COUNT = re.compile(r"(\d+)\s+(?:passed|ok,|of\s+\d+\s+(?:pass|right))", re.I)
FAILS = re.compile(r"(\d+)\s+failed", re.I)


def for_here(suite):
    """'' when the suite is for this system, else why not."""
    only = suite[3] if len(suite) > 3 else ""
    if not (ROOT / suite[1].split()[0]).exists():
        return "not in this checkout"
    if not only or only == SYSTEM:
        return ""
    return "Windows only" if only == "windows" else "Linux and macOS only"


def run(name, spec, needs, only=""):
    parts = spec.split()
    path = ROOT / parts[0]
    if path.suffix == ".js":
        cmd = ["node", str(path)] + parts[1:]
    else:
        cmd = [BROWSER_PY if "browser" in needs else PY, str(path)] + parts[1:]
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    t = time.time()
    try:
        p = subprocess.run(cmd, cwd=path.parent, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=env, timeout=1800)
        out, code = (p.stdout or "") + (p.stderr or ""), p.returncode
    except subprocess.TimeoutExpired:
        out, code = "timed out after 30 minutes", 1
    ok = COUNT.findall(out)
    bad = [int(x) for x in FAILS.findall(out)]
    good = code == 0 and not any(bad)
    tally = f"{ok[-1]} passed" if ok else ("ok" if good else "")
    print(f"{'ok  ' if good else 'FAIL'} {name:24} {tally:14} {time.time() - t:6.1f}s", flush=True)
    if not good:
        tail = [ln for ln in out.splitlines() if ln.strip()][-15:]
        print("\n".join("       " + ln for ln in tail), flush=True)
    return good


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")      # a failing suite's output on a cp1252 console
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    every = "--all" in sys.argv
    chosen = [s for s in SUITES if (every or args or not s[2]) and (not args or any(a.lower() in s[0] for a in args))]
    if "--list" in sys.argv:
        for s in SUITES:
            print(f"{s[0]:24} {s[2] or 'offline':22} {(s[3] if len(s) > 3 else 'all'):8} {s[1]}")
        return
    here = [s for s in chosen if not for_here(s)]
    print(f"{len(here)} suites, Python {PY}\n")
    results = []
    for s in chosen:
        why = for_here(s)
        if why:
            print(f"skip {s[0]:24} {'':14} {why}: not run here", flush=True)
            continue
        results.append(run(*s))
    skipped = len(chosen) - len(here)
    print(f"\n{sum(results)} of {len(results)} suites passed" + (f" ({skipped} not for this system, skipped)" if skipped else ""))
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
