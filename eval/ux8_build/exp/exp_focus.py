"""Experiment: how a new console window appears (host, focus). Scratch folder only; harmless Start-Sleep."""
import ctypes, subprocess, sys, time, os, json
from ctypes import wintypes
import psutil
u32 = ctypes.WinDLL("user32", use_last_error=True)
SCR = r"D:\LUKE\eval\ux8_build\scratch\Wren Mill"
mode = sys.argv[1]

def fg():
    h = u32.GetForegroundWindow()
    pid = wintypes.DWORD(); u32.GetWindowThreadProcessId(h, ctypes.byref(pid))
    buf = ctypes.create_unicode_buffer(256); u32.GetWindowTextW(h, buf, 256)
    try: name = psutil.Process(pid.value).name()
    except Exception: name = "?"
    return {"hwnd": h, "pid": pid.value, "proc": name, "title": buf.value[:60]}

def wins_titled(t):
    out = []
    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(h, l):
        buf = ctypes.create_unicode_buffer(256); u32.GetWindowTextW(h, buf, 256)
        if t in buf.value:
            pid = wintypes.DWORD(); u32.GetWindowThreadProcessId(h, ctypes.byref(pid))
            try: name = psutil.Process(pid.value).name()
            except Exception: name = "?"
            out.append({"hwnd": h, "pid": pid.value, "proc": name, "vis": bool(u32.IsWindowVisible(h)), "iconic": bool(u32.IsIconic(h))})
        return True
    u32.EnumWindows(cb, 0)
    return out

title = "LUKEEXP-" + mode
si = None
if mode != "plain":
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = {"noact": 4, "minnoact": 7, "showna": 8}[mode]
before = fg()
p = subprocess.Popen(["powershell", "-NoProfile", "-Command", f"$Host.UI.RawUI.WindowTitle='{title}'; Start-Sleep 12"], cwd=SCR,
                     creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=si)
time.sleep(3)
after = fg()
res = {"mode": mode, "pid": p.pid, "before": before, "after": after, "wins": wins_titled(title)}
print(json.dumps(res))
p.wait()
