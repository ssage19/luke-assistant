"""TEST HARNESS ONLY, never part of Luke: stands in for the person at the keyboard of a console window that the
test itself opened in a scratch folder.

    python console_tool.py read  <pid>            print the text on that console's screen
    python console_tool.py enter <pid>            press Enter there
    python console_tool.py type  <pid> <text>     type text there (no Enter)

<pid> is a process attached to that console (the powershell Luke's server started for a scratch folder). The tool
refuses any console whose process is not running in D:\\LUKE\\eval\\handsfree_build\\scratch.
"""
import ctypes
import os
import sys
from ctypes import wintypes

import psutil

SCRATCH = os.path.normcase(r"D:\LUKE\eval\handsfree_build\scratch")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)


class COORD(ctypes.Structure):
    _fields_ = [("X", wintypes.SHORT), ("Y", wintypes.SHORT)]


class SMALL_RECT(ctypes.Structure):
    _fields_ = [("Left", wintypes.SHORT), ("Top", wintypes.SHORT), ("Right", wintypes.SHORT), ("Bottom", wintypes.SHORT)]


class CSBI(ctypes.Structure):
    _fields_ = [("dwSize", COORD), ("dwCursorPosition", COORD), ("wAttributes", wintypes.WORD), ("srWindow", SMALL_RECT), ("dwMaximumWindowSize", COORD)]


class KEY_EVENT_RECORD(ctypes.Structure):
    _fields_ = [("bKeyDown", wintypes.BOOL), ("wRepeatCount", wintypes.WORD), ("wVirtualKeyCode", wintypes.WORD), ("wVirtualScanCode", wintypes.WORD),
                ("uChar", wintypes.WCHAR), ("dwControlKeyState", wintypes.DWORD)]


class INPUT_RECORD(ctypes.Structure):
    _fields_ = [("EventType", wintypes.WORD), ("_pad", wintypes.WORD), ("Event", KEY_EVENT_RECORD)]


def attach(pid):
    p = psutil.Process(pid)
    cwd = os.path.normcase(p.cwd())
    if not (cwd + os.sep).startswith(SCRATCH + os.sep):
        sys.exit(f"refused: process {pid} runs in {p.cwd()}, not in the scratch folder")
    k32.FreeConsole()
    if not k32.AttachConsole(pid):
        sys.exit(f"could not attach to the console of {pid} (error {ctypes.get_last_error()})")


def handle(name, access):
    k32.CreateFileW.restype = wintypes.HANDLE
    h = k32.CreateFileW(name, access, 3, None, 3, 0, None)
    if h == wintypes.HANDLE(-1).value or h is None:
        raise OSError(ctypes.get_last_error())
    return h


def read_screen():
    h = handle("CONOUT$", 0x80000000 | 0x40000000)
    info = CSBI()
    k32.GetConsoleScreenBufferInfo(wintypes.HANDLE(h), ctypes.byref(info))
    w = info.dwSize.X
    lines = []
    for y in range(info.srWindow.Top, info.srWindow.Bottom + 1):
        buf = ctypes.create_unicode_buffer(w + 1)
        n = wintypes.DWORD()
        k32.ReadConsoleOutputCharacterW(wintypes.HANDLE(h), buf, w, COORD(0, y), ctypes.byref(n))
        lines.append(buf.value[:n.value].rstrip())
    return "\n".join(lines).rstrip()


def send(text):
    h = handle("CONIN$", 0x80000000 | 0x40000000)
    for ch in text:
        vk = 0x0D if ch == "\r" else 0
        for down in (1, 0):
            rec = INPUT_RECORD()
            rec.EventType = 1
            rec.Event = KEY_EVENT_RECORD(down, 1, vk, 0, ch, 0)
            n = wintypes.DWORD()
            k32.WriteConsoleInputW(wintypes.HANDLE(h), ctypes.byref(rec), 1, ctypes.byref(n))


verb, pid = sys.argv[1], int(sys.argv[2])
attach(pid)
if verb == "read":
    out = read_screen()
elif verb == "enter":
    send("\r")
    out = "enter sent"
elif verb == "type":
    send(sys.argv[3])
    out = "typed"
else:
    out = "?"
k32.FreeConsole()
if verb != "type" and len(sys.argv) > 3:
    open(sys.argv[3], "w", encoding="utf-8").write(out + chr(10))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
print(out)
