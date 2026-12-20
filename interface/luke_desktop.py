"""Windows desktop glue for Luke: his own app window, and one global hotkey that brings it up or tucks it away.

The window is Microsoft Edge in app mode (no tabs, no address bar) on the same profile as your normal Edge,
so the microphone permission and your settings carry over.

Linux and macOS (2026-12-18): there are no global hotkeys and no window finding (show() only opens the page, as an
app window when Chrome, Chromium, Edge or Brave is installed, else in the default browser, at most once in 15
seconds); close_app_windows() closes nothing. start_hotkey() reports "Windows only".
"""
import ctypes
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

URL = "http://127.0.0.1:8750"
WINDOWS = os.name == "nt"
STATUS = {"hotkey": "", "ok": False, "error": ""}

MODS = {"alt": 0x0001, "ctrl": 0x0002, "control": 0x0002, "shift": 0x0004, "win": 0x0008}
MOD_NOREPEAT, WM_HOTKEY = 0x4000, 0x0312
SW_MAXIMIZE, SW_MINIMIZE, SW_RESTORE = 3, 6, 9

if WINDOWS:
    from ctypes import wintypes
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [EnumWindowsProc, wintypes.LPARAM]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]


def edge_path():
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if base:
            p = Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            if p.exists():
                return str(p)
    return None


def luke_windows():
    """Browser windows currently showing Luke, his own app window first."""
    found = []

    def each(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            cls = ctypes.create_unicode_buffer(64)
            user32.GetClassNameW(hwnd, cls, 64)
            if cls.value == "Chrome_WidgetWin_1":
                buf = ctypes.create_unicode_buffer(256)
                user32.GetWindowTextW(hwnd, buf, 256)
                t = buf.value
                head = t[2:] if t.startswith("● ") else t        # the page puts a dot in front while he is busy
                if head == "LUKE" or head.startswith("LUKE "):         # his page's own title, not any window that mentions him
                    found.append((0 if " - " not in t else 1, hwnd, t))   # his own window shows the page title alone; a browser tab adds " - <browser>"
        return True

    user32.EnumWindows(EnumWindowsProc(each), 0)
    found.sort(key=lambda x: x[0])
    return found


def open_window():
    edge = edge_path()
    if edge:
        subprocess.Popen([edge, f"--app={URL}", "--start-maximized"], close_fds=True)
        threading.Thread(target=_fill_when_open, name="luke-window", daemon=True).start()
    else:
        os.startfile(URL)   # no Edge: fall back to the default browser


def _fill_when_open(wait_s=12):
    """Edge remembers the size his window last had and may ignore the request to open filling the screen: once the
    window exists, make it fill the screen."""
    end = time.time() + wait_s
    while time.time() < end:
        time.sleep(0.4)
        wins = [w for w in luke_windows() if w[0] == 0]
        if wins:
            time.sleep(0.6)                                   # let Edge finish placing it first
            user32.ShowWindow(wins[0][1], SW_MAXIMIZE)
            return


def _front(hwnd, fill=False):
    if fill:
        user32.ShowWindow(hwnd, SW_MAXIMIZE)                  # also brings back a minimised window, filling the screen
    elif user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    if not user32.SetForegroundWindow(hwnd):
        # Windows refuses focus changes from background programs unless a key was just pressed; a tap of Alt satisfies it.
        user32.keybd_event(0x12, 0, 0, 0)
        user32.keybd_event(0x12, 0, 2, 0)
        user32.SetForegroundWindow(hwnd)


_OPENED = [0.0]


def _show_posix():
    """Linux, macOS: Luke's window cannot be found or raised from here; open the page (not twice in 15 seconds)."""
    if time.time() - _OPENED[0] < 15:
        return "shown"
    import luke_platform
    how = luke_platform.open_page(URL, app=True)
    if how:
        _OPENED[0] = time.time()
        return "opened"
    return "unsupported"


def show(toggle=False):
    """Bring Luke's window to the front, opening it if needed. With toggle=True, a window already in front is minimised."""
    if not WINDOWS:
        return _show_posix()
    wins = luke_windows()
    if not wins:
        open_window()
        return "opened"
    hwnd = wins[0][1]
    if toggle and user32.GetForegroundWindow() == hwnd and not user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_MINIMIZE)
        return "hidden"
    _front(hwnd, fill=wins[0][0] == 0)                        # his own window fills the screen; a browser tab is left as it is
    return "shown"


def close_app_windows():
    """Close Luke's own app window(s). A Luke tab inside an ordinary browser window is left alone. Returns how many closed."""
    if not WINDOWS:
        return 0
    n = 0
    for rank, hwnd, _title in luke_windows():
        if rank == 0:
            user32.PostMessageW(hwnd, 0x0010, 0, 0)      # WM_CLOSE: the same as clicking the X
            n += 1
    return n


def parse_hotkey(spec):
    mods, vk = 0, None
    for part in spec.lower().replace(" ", "").split("+"):
        if part in MODS:
            mods |= MODS[part]
        elif len(part) == 1 and part.isalnum():
            vk = ord(part.upper())
        elif part == "space":
            vk = 0x20
        elif part.startswith("f") and part[1:].isdigit() and 1 <= int(part[1:]) <= 24:
            vk = 0x70 + int(part[1:]) - 1
    return mods, vk


def start_hotkey(spec="ctrl+alt+l", on_press=None, hk_id=1, status=None):
    """Register one global hotkey on a background thread of its own. `status` (STATUS by default) says whether Windows granted it.

    Without `on_press` it is the summon key: it shows Luke's window, or tucks it away if it is already in front.
    A second key (the "talk now" key) is registered by calling this again with its own `on_press`, `hk_id` and `status`.
    Each key has its own thread because Windows delivers a hotkey to the thread that registered it.
    """
    st = STATUS if status is None else status
    st.update(hotkey=" + ".join(p.strip().capitalize() for p in spec.split("+")), ok=False, error="")
    if not WINDOWS:
        st["error"] = "Windows only"
        return
    mods, vk = parse_hotkey(spec)
    if not vk or not mods:
        st["error"] = "not a usable key combination"
        return
    press = on_press or (lambda: show(toggle=True))
    settled = threading.Event()

    def loop():
        if not user32.RegisterHotKey(None, hk_id, mods | MOD_NOREPEAT, vk):
            st["error"] = "another program already uses this key combination"
            settled.set()
            return
        st["ok"] = True
        settled.set()
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY and msg.wParam == hk_id:
                try:
                    press()
                except Exception as e:  # noqa: BLE001
                    print("hotkey:", e, file=sys.stderr)

    threading.Thread(target=loop, daemon=True, name=f"luke-hotkey-{hk_id}").start()
    settled.wait(1.0)   # give the registration a moment, so the status is accurate when first read
