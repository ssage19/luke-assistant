"""Keeping the PC reachable from the phone (2026-12-16; Linux and macOS 2026-12-18).

Awake: while any Claude session is working (in Luke's window, or a project on the board reads RUNNING), or while
"stay awake while I'm away" is on (luke_away.json), the system is asked not to sleep; the screen may still turn off.
When none of that is so, the request is withdrawn and the machine sleeps as it normally would.
  Windows: SetThreadExecutionState with ES_SYSTEM_REQUIRED, held by one thread of this server.
  macOS:   a `caffeinate -i -w <this server's pid>` child, ended when no longer wanted (and by itself if Luke ends).
  Linux:   a `systemd-inhibit --what=idle:sleep ... cat` child whose standard input is a pipe from this server: it is
           ended when no longer wanted, and if Luke ends the pipe closes and the inhibitor goes with it. Where blocking
           sleep is not allowed (no seat: SSH, WSL; polkit says no) it holds --what=idle only, which is allowed there.
  Without any of these: nothing is held, and one log line says so.
A closed lid on a laptop may still sleep it, by the lid setting of the system.

Wake-on-LAN: the network adapters a magic packet could reach (wired first), with their MAC, the LAN broadcast
address and, on Windows, whether Windows says the adapter wakes on a magic packet. The phone sends the packet itself
when it is on the same network; from outside it needs a device at home that is always on.
"""
import ctypes
import ipaddress
import os
import shutil
import subprocess
import sys
import threading
import time

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
_STATE = {"awake": False, "why": "", "since": 0.0}
_WOL = {"t": 0.0, "list": []}
_STARTED = []
_CHILD = {"p": None, "said": False}
SKIP = ("vethernet", "vmware", "virtualbox", "hyper-v", "tailscale", "bluetooth", "loopback", "wsl", "docker", "npcap", "zerotier")
# Linux and macOS name their loopback, container and tunnel interfaces differently (Windows keeps the list above alone).
SKIP_POSIX = SKIP + ("veth", "virbr", "vboxnet", "lxc", "lxd", "br-", "utun", "awdl", "llw", "bridge", "podman", "cni", "flannel")


def _log(line):
    try:
        import luke_phone
        luke_phone.log(line)
    except Exception:  # noqa: BLE001
        pass


def _wanted():
    try:
        import luke_remote
        if luke_remote.away_state().get("stay_awake"):
            return True, "stay awake while away is on"
    except Exception:  # noqa: BLE001
        pass
    try:
        import luke_term
        if any(r.get("state") == "working" for r in luke_term.hosted_rows()):
            return True, "a session in Luke's window is working"
    except Exception:  # noqa: BLE001
        pass
    try:
        import luke_phone
        rows = luke_phone._board_raw(30.0)
        run = [p.get("name") for p in rows if p.get("state") == "running"]
        if run:
            return True, f"{run[0]} is running"
    except Exception:  # noqa: BLE001
        pass
    try:                                       # 1.3 item 15: a scheduled run is working (or waiting for a yes)
        import luke_triggers
        act = luke_triggers.active_runs()
        if act:
            return True, f"{act[0].get('name') or 'A project'}'s scheduled run is working"
    except Exception:  # noqa: BLE001
        pass
    try:                                       # 1.3: a reminder or a timed instruction within ten minutes
        import time
        import luke_tasks
        import luke_triggers
        due = [t for t in (luke_tasks.next_due(), luke_triggers.next_at()) if t]
        if due and min(due) - time.time() <= 600:
            return True, "a reminder is due at " + time.strftime("%H:%M", time.localtime(min(due)))
    except Exception:  # noqa: BLE001
        pass
    return False, ""


def inhibit_command(why="Luke: a Claude session is working", what="idle:sleep"):
    """The program that keeps this system awake while it runs (Linux, macOS), or None. Windows needs none."""
    if sys.platform == "darwin":
        exe = shutil.which("caffeinate") or ("/usr/bin/caffeinate" if os.path.exists("/usr/bin/caffeinate") else "")
        return [exe, "-i", "-w", str(os.getpid())] if exe else None
    if os.name != "nt":
        exe = shutil.which("systemd-inhibit")
        cat = shutil.which("cat") or "/bin/cat"
        return [exe, "--what=" + what, "--who=LUKE", "--why=" + why[:120], "--mode=block", cat] if exe else None
    return None


def _start_inhibitor(cmd):
    """Popen of the inhibitor, or None when it ended at once (refused)."""
    try:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    except OSError as e:
        _log(f"power: could not start {cmd[0]} ({type(e).__name__})")
        return None
    time.sleep(0.5)
    return p if p.poll() is None else None


def _hold_posix(want, why):
    """Start or end the inhibitor child. -> True when the wanted state is in force."""
    p = _CHILD["p"]
    if not want:
        if p is not None:
            try:
                p.terminate()
                p.wait(timeout=3)
            except Exception:  # noqa: BLE001
                try:
                    p.kill()
                except Exception:  # noqa: BLE001
                    pass
            _CHILD["p"] = None
        return True
    if p is not None and p.poll() is None:
        return True
    cmd = inhibit_command(f"Luke: {why}")
    if not cmd:
        if not _CHILD["said"]:
            _CHILD["said"] = True
            _log("power: this system has no " + ("caffeinate" if sys.platform == "darwin" else "systemd-inhibit")
                 + "; Luke cannot keep it awake while sessions work")
        return False
    p = _start_inhibitor(cmd)
    if p is None and "--what=idle:sleep" in cmd:
        # Blocking sleep itself needs logind's (polkit's) leave, which a session without a seat (over SSH, in WSL) does
        # not have; blocking the idle timer alone is allowed there, and that is what puts an unattended machine to sleep.
        p = _start_inhibitor(inhibit_command(f"Luke: {why}", what="idle"))
    if p is None:                            # refused (no logind, or not allowed here)
        if not _CHILD["said"]:
            _CHILD["said"] = True
            _log(f"power: {os.path.basename(cmd[0])} was refused; the system may sleep while sessions work")
        return False
    _CHILD["p"] = p
    return True


def _loop():
    k32 = ctypes.windll.kernel32 if os.name == "nt" else None
    while True:
        try:
            want, why = _wanted()
            if want != _STATE["awake"]:
                if k32 is not None:
                    k32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if want else 0))
                    held = True
                else:
                    held = _hold_posix(want, why)
                if held:
                    _STATE.update(awake=want, why=why, since=time.time())
                    _log(f"power: {'keeping the PC awake (' + why + ')' if want else 'the PC may sleep again'}")
            elif want:
                _STATE["why"] = why
        except Exception as e:  # noqa: BLE001
            _log(f"power: {type(e).__name__}")
        try:
            wake_tick()
        except Exception as e:  # noqa: BLE001
            _log(f"power: wake timer: {type(e).__name__}")
        time.sleep(20)


# ------------------------------------------------------------------------------------------------ waking for scheduled work
# 1.3 item 15. With the pref wake_for_schedule on (Windows only), a waitable timer with "resume" set wakes the PC two
# minutes before the next timed instruction (luke_triggers.next_at()). The handle is held by this process (the power
# thread re-arms it whenever that time changes); Windows wakes only when wake timers are allowed in its power options.
WAKE_EARLY_S = 120
TIMER_ALL_ACCESS = 0x1F0003
_WAKE = {"t": None, "h": None, "said": False}
_IS_WINDOWS = os.name == "nt"


def _kernel32():
    return ctypes.windll.kernel32


def schedule_wake(t):
    """Arm (or with t=None, cancel) the wake timer for `t` - WAKE_EARLY_S. -> True when a timer is armed."""
    if not _IS_WINDOWS:
        if t and not _WAKE["said"]:
            _WAKE["said"] = True
            _log("power: waking the PC for scheduled work is Windows only; nothing was armed")
        return False
    k = _kernel32()
    if t is None:
        if _WAKE["h"]:
            try:
                k.CancelWaitableTimer(_WAKE["h"])
                k.CloseHandle(_WAKE["h"])
            except Exception:  # noqa: BLE001
                pass
        _WAKE.update(t=None, h=None)
        return False
    if not _WAKE["h"]:
        h = k.CreateWaitableTimerExW(None, None, 0, TIMER_ALL_ACCESS)
        if not h:
            _log("power: could not make a wake timer")
            return False
        _WAKE["h"] = h
    due_s = max(float(t) - WAKE_EARLY_S, time.time() + 5)
    due = ctypes.c_longlong(int((due_s + 11644473600) * 10_000_000))        # absolute: 100 ns since 1601 (UTC)
    ok = bool(k.SetWaitableTimer(_WAKE["h"], ctypes.byref(due), 0, None, None, 1))     # fResume = 1: wakes the PC
    _WAKE["t"] = float(t) if ok else None
    _log(f"power: wake timer {'set for ' + time.strftime('%H:%M', time.localtime(due_s)) if ok else 'refused by Windows'}")
    return ok


def wake_tick():
    """Keep the wake timer on the next timed instruction while the pref is on; cancel it otherwise."""
    try:
        import luke_prefs
        on = bool(luke_prefs.get("wake_for_schedule"))
    except Exception:  # noqa: BLE001
        on = False
    nxt = None
    if on:
        try:
            import luke_triggers
            nxt = luke_triggers.next_at()
        except Exception:  # noqa: BLE001
            nxt = None
    if nxt != _WAKE["t"] and nxt != _WAKE.get("tried"):
        _WAKE["tried"] = nxt
        if nxt is None and _WAKE["t"] is None:
            return
        schedule_wake(nxt)


def wake_state():
    return {"armed": _WAKE["t"] is not None, "t": _WAKE["t"]}


def start():
    if _STARTED:
        return
    _STARTED.append(True)
    threading.Thread(target=_loop, daemon=True, name="luke-power").start()


def state():
    return dict(_STATE)


def _magic_settings():
    """{adapter name: "Enabled"/"Disabled"} from Windows (Get-NetAdapterPowerManagement), or {} (and always elsewhere)."""
    if os.name != "nt":
        return {}
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                            "Get-NetAdapterPowerManagement | ForEach-Object { $_.Name + '|' + $_.WakeOnMagicPacket }"],
                           capture_output=True, text=True, timeout=12, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        out = {}
        for line in r.stdout.splitlines():
            if "|" in line:
                n, v = line.rsplit("|", 1)
                out[n.strip()] = v.strip()
        return out
    except (OSError, subprocess.SubprocessError):
        return {}


def wol_info():
    """[{adapter, mac, ip, broadcast, wifi, magic}] for adapters on a private LAN, wired first (cached 10 minutes)."""
    if time.time() - _WOL["t"] < 600:
        return _WOL["list"]
    out = []
    try:
        import psutil
        addrs, stats = psutil.net_if_addrs(), psutil.net_if_stats()
        magic = _magic_settings()
        posix = os.name != "nt"
        for name, lst in addrs.items():
            low = name.lower()
            if any(s in low for s in (SKIP_POSIX if posix else SKIP)) or not (stats.get(name) and stats[name].isup):
                continue
            mac = next((a.address for a in lst if a.family == psutil.AF_LINK), "")
            v4 = next((a for a in lst if getattr(a.family, "name", str(a.family)) in ("AF_INET",) or a.family == 2), None)
            if not mac or not v4 or not v4.netmask:
                continue
            try:
                net = ipaddress.ip_network(f"{v4.address}/{v4.netmask}", strict=False)
                ip = ipaddress.ip_address(v4.address)
            except ValueError:
                continue
            if not ip.is_private or ip in ipaddress.ip_network("100.64.0.0/10"):
                continue
            if posix and (low == "lo" or ip.is_loopback or ip.is_link_local or not mac.strip("0:-")):
                continue                                  # "lo" (00:00:00:00:00:00, 127.0.0.1) and self-assigned addresses
            out.append({"adapter": name, "mac": mac.replace("-", ":").upper(), "ip": v4.address, "broadcast": str(net.broadcast_address),
                        "wifi": any(w in low for w in ("wi-fi", "wifi", "wireless", "wlan")) or (posix and low.startswith("wl")),
                        "magic": magic.get(name, "")})
    except Exception as e:  # noqa: BLE001
        _log(f"wol: {type(e).__name__}")
    out.sort(key=lambda a: a["wifi"])
    _WOL.update(t=time.time(), list=out)
    return out
