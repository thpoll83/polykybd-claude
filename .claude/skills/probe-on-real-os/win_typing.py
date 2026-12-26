"""Press keys into the window of another program on a GitHub Windows runner and read the text.

    import win_typing as t
    child = t.start()           # the window, in its own process
    t.foreground()              # wait until it has the focus, TimeoutError after 90 s
    t.tap(0x1E, shift=True)     # a scan code: 0x1E is the key A
    print(t.typed())            # what arrived; empties the window again
    child.kill()

The functions are those of the layout probe of 2026-12-25 (windows-2025 and windows-11-arm). The
errors that they raise were added after it and have not run on Windows yet.
Needs PyQt5 for the window.
"""
import ctypes
import os
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes

OUT = os.path.join(tempfile.gettempdir(), "typed.txt")


def window():
    from PyQt5.QtCore import QTimer
    from PyQt5.QtWidgets import QApplication, QLineEdit
    app = QApplication([])
    w = QLineEdit()
    w.setWindowTitle("typed here")
    w.show()
    w.raise_()
    w.activateWindow()

    def save(text):
        with open(OUT + ".new", "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(OUT + ".new", OUT)
    w.textChanged.connect(save)
    save("")
    QTimer.singleShot(600000, app.quit)
    app.exec_()


class KI(ctypes.Structure):
    _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("extra", ctypes.c_size_t), ("pad", ctypes.c_byte * 8)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("ki", KI)]


def scan(code, up=False):
    i = INPUT(1, KI(0, code, 8 | (2 if up else 0), 0, 0))
    if ctypes.windll.user32.SendInput(1, ctypes.byref(i), ctypes.sizeof(i)) != 1:
        raise OSError(f"SendInput did not send scan code {code:#x}")
    time.sleep(.05)


def tap(code, shift=False):
    if shift:
        scan(0x2A)
    try:
        scan(code)
        scan(code, True)
    finally:
        if shift:
            scan(0x2A, True)


def title(hwnd):
    b = ctypes.create_unicode_buffer(200)
    ctypes.windll.user32.GetWindowTextW(ctypes.c_void_p(hwnd), b, 200)
    c = ctypes.create_unicode_buffer(200)
    ctypes.windll.user32.GetClassNameW(ctypes.c_void_p(hwnd), c, 200)
    return b.value, c.value


def foreground():
    """Wait for the window of the other process and click into it until it has the focus."""
    u = ctypes.windll.user32
    u.FindWindowW.restype = u.GetForegroundWindow.restype = ctypes.c_void_p
    end = time.monotonic() + 90
    while time.monotonic() < end:
        time.sleep(1)
        w, now = u.FindWindowW(None, "typed here"), u.GetForegroundWindow()
        print("foreground", now and title(now), flush=True)
        if w and now == w:
            time.sleep(1)
            return
        if now and now != w:
            pid = wintypes.DWORD()
            u.GetWindowThreadProcessId(ctypes.c_void_p(now), ctypes.byref(pid))
            if title(now)[0] == "Microsoft account":     # the first-run window of the runner
                # Audit: a fixed program, a list without a shell. The only variable is the process
                # number that Windows returned above (a DWORD, so digits only).
                # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit
                print(subprocess.run(["tasklist", "/fi", f"PID eq {pid.value}", "/fo", "csv", "/nh"],
                                     capture_output=True, text=True).stdout.strip(), flush=True)
                # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit
                subprocess.run(["taskkill", "/f", "/pid", str(pid.value)], check=False)
        if w:
            u.keybd_event(0x1B, 0, 0, 0)         # Esc closes a start menu or a first-run window
            u.keybd_event(0x1B, 0, 2, 0)
            u.ShowWindow(ctypes.c_void_p(w), 9)
            u.SetWindowPos(ctypes.c_void_p(w), ctypes.c_void_p(-1), 300, 300, 400, 120, 0x40)
            r = wintypes.RECT()
            u.GetWindowRect(ctypes.c_void_p(w), ctypes.byref(r))
            u.SetCursorPos((r.left + r.right) // 2, (r.top + r.bottom) // 2 + 10)
            u.mouse_event(2, 0, 0, 0, 0)
            u.mouse_event(4, 0, 0, 0, 0)
    raise TimeoutError("the window did not get the focus")


def typed():
    text, since = None, time.monotonic()
    end = since + 15
    while time.monotonic() < end and time.monotonic() - since < 2.5:
        time.sleep(.1)
        with open(OUT, encoding="utf-8") as f:
            now = f.read()
        if now != text:
            text, since = now, time.monotonic()
    for _ in text:
        tap(0x0E)                                # Backspace
    time.sleep(2)
    return text


def start():
    """The window in another process, as in daily use. Kill it when you are done."""
    # Audit: this Python with this file, a list without a shell. No outside value.
    # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit
    return subprocess.Popen([sys.executable, __file__, "window"])


if __name__ == "__main__":
    window()
