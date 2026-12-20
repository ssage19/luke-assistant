"""Luke presses Enter at Claude Code's "Loading development channels" warning, and nowhere else.

Claude Code (2.1.322) stops at that warning on every start with --dangerously-load-development-channels, which is how a
window Luke opens gets his channel. The user allowed Luke to confirm it for him (2026-12-14: "yes, allow LUKE to hit
enter to start the session"). The limits, all enforced here:

  * only in a window Luke started himself: the server passes the process id of the PowerShell it launched and that
    process's creation time; a process with another creation time (the id was reused) is refused;
  * only while that console's screen shows the warning, with option 1 ("I am using this for local development")
    selected, our channel (server:luke) and nothing else listed, and the warning as the last thing on the screen.
    Every line from the warning down must be one of the warning's own lines; anything else (folder trust, "Resume this
    conversation?", a permission prompt, a newer Claude Code that words it differently) means: press nothing;
  * at most one press per window (the server runs this once per window and this program presses at most once);
  * the key goes into that console's own input buffer (AttachConsole + WriteConsoleInputW), never to the keyboard or
    to whatever window has the focus.

It runs as a separate process (the server never attaches to a console itself: closing that window would end the
server). Started by luke_server.py with the base Python, no console of its own (DETACHED_PROCESS), stdlib only.

    python luke_console.py watch <shell pid> <creation time> [seconds]
        watches that console, presses Enter once at the warning, then shows the window without activating it.
        Prints one JSON object per line: {"ev": "seen", "screen": "warning|other|empty"}, {"ev": "pressed", "cleared":
        true|false}, {"ev": "shown"}, {"ev": "refused", "why": ...}, {"ev": "end", "why": ...}.
    python luke_console.py read <shell pid> <creation time>       prints the screen (for tests)
    python luke_console.py classify <file>                       classifies a saved screen (for tests)
"""
import ctypes
import json
import os
import re
import sys
import time
from ctypes import wintypes

WARN_HEAD = "WARNING: Loading development channels"
WARN_TEXT = ("--dangerously-load-development-channels is for local channel development only. Do not use this option to "
             "run channels you have downloaded off the internet. Please use --channels to run a list of approved channels.")
OPTION_1 = re.compile(r"^[❯>›»]\s*1\.\s*I am using this for local development$")
OPTION_2 = re.compile(r"^2\.\s*Exit$")
FOOTER = re.compile(r"^Enter to confirm\s*·\s*Esc to cancel$")
CHANNELS = "Channels: server:luke"
RULE = re.compile(r"^[─━═\-_]{3,}$")
CLAUDE_EXE = ("claude.exe", "node.exe", "bun.exe")

POLL_S = 0.4


def _squash(s):
    return re.sub(r"\s+", " ", s).strip()


def classify(text):
    """'warning' only when the bottom of the screen is exactly Claude Code's channel warning with option 1 selected;
    'empty' when nothing is on it yet; 'other' for anything else."""
    lines = [ln.rstrip() for ln in str(text or "").replace("\r", "").split("\n")]
    while lines and not lines[-1].strip():
        lines.pop()
    if not any(ln.strip() for ln in lines):
        return "empty"
    heads = [i for i, ln in enumerate(lines) if ln.strip() == WARN_HEAD]
    if len(heads) != 1:
        return "other"
    seen, para = set(), []
    for ln in lines[heads[0] + 1:]:
        s = ln.strip()
        if not s or RULE.match(s):
            continue
        if s == CHANNELS:
            seen.add("channels")
        elif OPTION_1.match(s):
            seen.add("option1")
        elif OPTION_2.match(s):
            seen.add("option2")
        elif FOOTER.match(s):
            seen.add("footer")
        elif "footer" in seen or "option1" in seen:
            return "other"                     # something after the options: not the warning alone
        else:
            para.append(s)
    if seen != {"channels", "option1", "option2", "footer"}:
        return "other"
    if not FOOTER.match(lines[-1].strip()):
        return "other"
    if _squash(" ".join(para)) != _squash(WARN_TEXT):
        return "other"
    return "warning"


# ---------------------------------------------------------------- Windows plumbing
k32 = ctypes.WinDLL("kernel32", use_last_error=True) if os.name == "nt" else None
u32 = ctypes.WinDLL("user32", use_last_error=True) if os.name == "nt" else None


class COORD(ctypes.Structure):
    _fields_ = [("X", wintypes.SHORT), ("Y", wintypes.SHORT)]


class SMALL_RECT(ctypes.Structure):
    _fields_ = [("Left", wintypes.SHORT), ("Top", wintypes.SHORT), ("Right", wintypes.SHORT), ("Bottom", wintypes.SHORT)]


class CSBI(ctypes.Structure):
    _fields_ = [("dwSize", COORD), ("dwCursorPosition", COORD), ("wAttributes", wintypes.WORD),
                ("srWindow", SMALL_RECT), ("dwMaximumWindowSize", COORD)]


class KEY_EVENT_RECORD(ctypes.Structure):
    _fields_ = [("bKeyDown", wintypes.BOOL), ("wRepeatCount", wintypes.WORD), ("wVirtualKeyCode", wintypes.WORD),
                ("wVirtualScanCode", wintypes.WORD), ("uChar", wintypes.WCHAR), ("dwControlKeyState", wintypes.DWORD)]


class INPUT_RECORD(ctypes.Structure):
    _fields_ = [("EventType", wintypes.WORD), ("_pad", wintypes.WORD), ("Event", KEY_EVENT_RECORD)]


if k32:
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                wintypes.DWORD, wintypes.HANDLE]
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.GetConsoleWindow.restype = wintypes.HWND
    u32.GetForegroundWindow.restype = wintypes.HWND
    u32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    u32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    u32.IsIconic.argtypes = [wintypes.HWND]


def _proc_info(pid):
    """(creation time as Unix seconds, image file name lower-case) of a running process, or None."""
    h = k32.OpenProcess(0x1000, False, int(pid))            # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        c, e, kt, ut = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
        if not k32.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(kt), ctypes.byref(ut)):
            return None
        code = wintypes.DWORD()
        if k32.GetExitCodeProcess(h, ctypes.byref(code)) and code.value != 259:      # STILL_ACTIVE
            return None
        ticks = (c.dwHighDateTime << 32) | c.dwLowDateTime
        buf, n = ctypes.create_unicode_buffer(600), wintypes.DWORD(600)
        name = buf.value if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
        return ticks / 1e7 - 11644473600, os.path.basename(name).lower()
    finally:
        k32.CloseHandle(h)


def _ours(pid, created):
    """Is pid still the PowerShell Luke started (same creation time)?"""
    info = _proc_info(pid)
    return bool(info) and abs(info[0] - float(created)) < 1.0 and info[1] in ("powershell.exe", "pwsh.exe")


def _attach(pid):
    k32.FreeConsole()
    return bool(k32.AttachConsole(int(pid)))


def _detach():
    k32.FreeConsole()


def _handle(name):
    h = k32.CreateFileW(name, 0xC0000000, 3, None, 3, 0, None)      # GENERIC_READ|WRITE, share read|write, OPEN_EXISTING
    if not h or h == wintypes.HANDLE(-1).value:
        return None
    return h


def _screen():
    h = _handle("CONOUT$")
    if not h:
        return None
    try:
        info = CSBI()
        if not k32.GetConsoleScreenBufferInfo(wintypes.HANDLE(h), ctypes.byref(info)):
            return None
        w = info.dwSize.X
        out = []
        for y in range(info.srWindow.Top, info.srWindow.Bottom + 1):
            buf, n = ctypes.create_unicode_buffer(w + 1), wintypes.DWORD()
            k32.ReadConsoleOutputCharacterW(wintypes.HANDLE(h), buf, w, COORD(0, y), ctypes.byref(n))
            out.append(buf.value[:n.value].rstrip())
        return "\n".join(out)
    finally:
        k32.CloseHandle(h)


def _claude_in_console():
    """Is Claude Code one of the programs attached to this console?"""
    arr = (wintypes.DWORD * 64)()
    n = k32.GetConsoleProcessList(arr, 64)
    for pid in arr[:min(n, 64)]:
        info = _proc_info(pid)
        if info and info[1] in CLAUDE_EXE:
            return True
    return False


def _press_enter():
    h = _handle("CONIN$")
    if not h:
        return False
    try:
        recs = (INPUT_RECORD * 2)()
        for i, down in enumerate((1, 0)):
            recs[i].EventType = 1                                   # KEY_EVENT
            recs[i].Event = KEY_EVENT_RECORD(down, 1, 0x0D, 0x1C, "\r", 0)
        n = wintypes.DWORD()
        return bool(k32.WriteConsoleInputW(wintypes.HANDLE(h), recs, 2, ctypes.byref(n))) and n.value == 2
    finally:
        k32.CloseHandle(h)


def _show():
    """Bring the window out of the taskbar WITHOUT activating it, just below the window in front, so whatever has the
    keyboard keeps it."""
    hwnd = k32.GetConsoleWindow()
    if not hwnd:
        return False
    if u32.IsIconic(hwnd):
        u32.ShowWindow(hwnd, 4)                                       # SW_SHOWNOACTIVATE
    fg = u32.GetForegroundWindow()
    if fg and fg != hwnd:
        u32.SetWindowPos(hwnd, fg, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)    # SWP_NOSIZE|NOMOVE|NOACTIVATE: just under it
    return True


def _say(**ev):
    sys.stdout.write(json.dumps(ev) + "\n")
    sys.stdout.flush()


def _look(pid):
    """Attach, read, classify, detach. ('warning'|'other'|'empty'|None, claude_present)."""
    if not _attach(pid):
        return None, False
    try:
        text = _screen()
        return (classify(text) if text is not None else None), _claude_in_console()
    finally:
        _detach()


def watch(pid, created, limit_s=120.0):
    t0, last, others, shown, pressed = time.time(), None, 0, False, False

    def show_once(why):
        nonlocal shown
        if shown:
            return
        if _ours(pid, created) and _attach(pid):
            try:
                ok = _show()
            finally:
                _detach()
            shown = True
            _say(ev="shown", ok=ok, why=why)

    while time.time() - t0 < limit_s:
        if not _ours(pid, created):
            _say(ev="end", why="gone")
            return
        state, claude = _look(pid)
        if state != last:
            _say(ev="seen", screen=state, claude=claude, t=round(time.time() - t0, 1))
            last = state
        if state == "warning" and claude and not pressed:
            # read once more right before pressing: the same screen, twice, 0.4 s apart
            time.sleep(POLL_S)
            if not _ours(pid, created):
                _say(ev="end", why="gone")
                return
            if not _attach(pid):
                _say(ev="refused", why="could not attach")
                break
            try:
                again = _screen()
                ok = classify(again) == "warning" and _claude_in_console()
                sent = _press_enter() if ok else False
            finally:
                _detach()
            if not ok:
                continue
            pressed = True                                                # never again in this window, whatever follows
            cleared = False
            for _ in range(15):
                time.sleep(0.3)
                st, _c = _look(pid)
                if st != "warning":
                    cleared = True
                    break
            _say(ev="pressed", sent=sent, cleared=cleared, t=round(time.time() - t0, 1))
            show_once("pressed")
            _say(ev="end", why="pressed")
            return
        if state == "other" and claude:
            others += 1
            if others >= 8:                     # a prompt of another kind for about three seconds: it is his to answer
                show_once("other prompt")
        time.sleep(POLL_S)
    show_once("time")
    _say(ev="end", why="time")


def main(argv):
    if len(argv) >= 2 and argv[0] == "classify":
        print(classify(open(argv[1], encoding="utf-8").read()))
        return 0
    if len(argv) < 3:
        print(__doc__)
        return 2
    if os.name != "nt":
        # Consoles are a Windows thing; on Linux and macOS sessions open in Luke's own window, which has no warning to
        # press Enter at (the server never runs this there: CHANNEL_ENTER is Windows only).
        _say(ev="refused", why="console windows are Windows only")
        return 1
    verb, pid, created = argv[0], int(argv[1]), float(argv[2])
    if not _ours(pid, created):
        _say(ev="refused", why="not the window Luke started")
        return 1
    if verb == "watch":
        watch(pid, created, float(argv[3]) if len(argv) > 3 else 120.0)
        return 0
    if verb == "read":
        if not _attach(pid):
            return 1
        try:
            text = _screen() or ""
        finally:
            _detach()
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        print(text)
        print("--", classify(text))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
