"""Install, use, update and remove the test layout on a throw-away Windows machine.

    python win_test.py            all steps (administrator)
    python win_test.py load KLID  load an installed layout and print what it types
Do not run this on a computer you need: win32k.sys parses the generated file.
"""
import ctypes as C
import json
import os
import platform
import subprocess
import sys
import time
import traceback
import winreg
from ctypes import wintypes as W

import mkdll

u, k = C.WinDLL("user32", use_last_error=True), C.WinDLL("kernel32", use_last_error=True)
u.LoadKeyboardLayoutW.restype = u.GetKeyboardLayout.restype = C.c_void_p
u.ActivateKeyboardLayout.restype = C.c_void_p
u.ActivateKeyboardLayout.argtypes = [C.c_void_p, W.UINT]
u.LoadKeyboardLayoutW.argtypes = [W.LPCWSTR, W.UINT]
u.UnloadKeyboardLayout.argtypes = [C.c_void_p]
u.MapVirtualKeyExW.argtypes = [W.UINT, W.UINT, C.c_void_p]
u.ToUnicodeEx.argtypes = [W.UINT, W.UINT, C.c_char_p, W.LPWSTR, C.c_int, W.UINT, C.c_void_p]
u.CreateWindowExW.restype = u.GetForegroundWindow.restype = W.HWND
u.ShowWindowAsync.argtypes = [W.HWND, C.c_int]
u.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD] + [C.c_int] * 4 + [
    W.HWND, W.HMENU, W.HINSTANCE, W.LPVOID]
KEY = r"SYSTEM\CurrentControlSet\Control\Keyboard Layouts"
SYS32 = os.path.join(os.environ["WINDIR"], "System32")
SHIFT, CTRL, ALT, CAPS = 0x10, 0x11, 0x12, 0x14
A, B = "a0c00409", "a0c10409"

EXPECT = [("Q", 0x10, "", "ŧ"), ("Shift+Q", 0x10, "s", "Ŧ"), ("AltGr+Q", 0x10, "g", "@"),
          ("Shift+AltGr+Q", 0x10, "sg", "Ω"), ("Caps Q", 0x10, "c", "Ŧ"),
          ("W", 0x11, "", "ə"), ("Caps W", 0x11, "c", "Ə"), ("AltGr+W", 0x11, "g", "€"),
          ("R", 0x13, "", "r"), ("Caps R (own legend)", 0x13, "c", "1"),
          ("Caps Shift+R (own legend)", 0x13, "cs", "2"),
          ("A (one combining mark)", 0x1E, "", "\u094D"),
          ("S (two characters)", 0x1F, "", "\u0915\u094D"),
          ("Shift+S (three characters)", 0x1F, "s", "\u0915\u094D\u0937"),
          ("D (emoji)", 0x20, "", "\U0001F600"),
          ("Shift+D (four characters)", 0x20, "s", "abcd")]


def say(step, value):
    print(json.dumps({step: value}, ensure_ascii=False), flush=True)


def one(hkl, sc, mods):
    st = bytearray(256)
    for m, vks in (("s", [SHIFT, 0xA0]), ("g", [CTRL, 0xA2, ALT, 0xA5])):
        if m in mods:
            for vk in vks:
                st[vk] = 0x80
    if "c" in mods:
        st[CAPS] = 1
    vk = u.MapVirtualKeyExW(sc, 3, hkl)
    buf = C.create_unicode_buffer(16)
    n = u.ToUnicodeEx(vk, sc, bytes(st), buf, 16, 0, hkl)
    return n, buf[:max(n, 0)]


def types(hkl):
    bad, got = [], {}
    for name, sc, mods, want in EXPECT:
        n, text = one(hkl, sc, mods)
        got[name] = text
        if text != want:
            bad.append(f"{name}: want {want!a} got n={n} {text!a}")
    n, _ = one(hkl, 0x28, "")
    n2, text = one(hkl, 0x12, "")
    got["dead acute, e"] = text
    if (n, text) != (-1, "é"):
        bad.append(f"dead key: first n={n}, then n={n2} {text!a}")
    return {"ok": len(got) - len(bad), "of": len(got), "bad": bad, "Q": got["Q"]}


def hexh(h):
    return hex((h or 0) & 0xFFFFFFFF)


def layouts():
    arr = (C.c_void_p * 64)()
    return [hexh(arr[i]) for i in range(u.GetKeyboardLayoutList(64, arr))]


def load(klid):
    C.set_last_error(0)
    h = u.LoadKeyboardLayoutW(klid, 1)
    return h, {"hkl": hexh(h), "err": C.get_last_error(), "active": hexh(u.GetKeyboardLayout(0))}


def register(klid, dll, layout_id, text):
    with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, KEY + "\\" + klid) as h:
        for n, v in (("Layout File", dll), ("Layout Id", layout_id), ("Layout Text", text)):
            winreg.SetValueEx(h, n, 0, winreg.REG_SZ, v)


def write_dll(name, version, wow=False):
    if wow:
        with open(os.path.join(os.environ["WINDIR"], "SysWOW64", name), "wb") as f:
            f.write(mkdll.build("x86", version, name))
        return
    with open(os.path.join(SYS32, name), "wb") as f:
        f.write(mkdll.build(MACHINE, version, name))


def child(klid, exe=sys.executable):
    r = subprocess.run([exe, os.path.abspath(__file__), "load", klid], capture_output=True,
                       encoding="utf-8", errors="replace", timeout=60)
    return (r.stdout.strip() or r.stderr[-600:]) + (f" exit {r.returncode}" if r.returncode else "")


def ps(cmd, timeout=120):
    r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    return (r.stdout.strip() + " " + r.stderr.strip()[-600:]).strip()


def attempt(fn):
    try:
        fn()
        return "ok"
    except OSError as e:
        return f"{type(e).__name__} winerror={e.winerror}"


class KEYBD(C.Structure):
    _fields_ = [("vk", W.WORD), ("sc", W.WORD), ("flags", W.DWORD), ("time", W.DWORD),
                ("extra", C.c_size_t)]


class INPUT(C.Structure):
    _fields_ = [("type", W.DWORD), ("ki", KEYBD), ("pad", C.c_ubyte * 8)]


def pump(sec):
    msg, end = W.MSG(), time.time() + sec
    while time.time() < end:
        while u.PeekMessageW(C.byref(msg), None, 0, 0, 1):
            u.TranslateMessage(C.byref(msg))
            u.DispatchMessageW(C.byref(msg))
        time.sleep(0.01)


def key(sc, up=False, ext=False):
    i = INPUT(type=1)
    i.ki = KEYBD(0, sc, 8 | (2 if up else 0) | (1 if ext else 0), 0, 0)
    n = u.SendInput(1, C.byref(i), C.sizeof(INPUT))
    pump(0.04)
    return n


def typed(hkl):
    """Real key events into an edit control of this process."""
    win = u.CreateWindowExW(0, "EDIT", "", 0x10CF0000, 50, 50, 600, 200, None, None, None, None)
    front = C.create_unicode_buffer(99)
    u.GetWindowTextW(u.GetForegroundWindow(), front, 99)
    u.SetForegroundWindow(win)
    if u.GetForegroundWindow() != win:  # windows-11-arm shows a "Microsoft account" window
        u.ShowWindowAsync(u.GetForegroundWindow(), 6)
        pump(1)
        u.SetForegroundWindow(win)
    u.SetFocus(win)
    pump(0.5)
    u.ActivateKeyboardLayout(hkl, 0)
    pump(0.3)
    sent = 0
    for sc, mods in ((0x10, ""), (0x10, "s"), (0x10, "g"), (0x10, "sg"), (0x1F, ""), (0x1F, "s"),
                     (0x20, ""), (0x28, ""), (0x12, ""), (0x1E, "")):
        down = [(0x2A, False)] * ("s" in mods) + [(0x38, True)] * ("g" in mods)
        for m, e in down:
            key(m, ext=e)
        sent += key(sc)
        key(sc, up=True)
        for m, e in reversed(down):
            key(m, up=True, ext=e)
    pump(0.3)
    buf = C.create_unicode_buffer(256)
    u.GetWindowTextW(win, buf, 256)
    want = "ŧŦ@Ω\u0915\u094D\u0915\u094D\u0937\U0001F600é\u094D"
    res = {"sent": sent, "text": buf.value, "ok": buf.value == want,
           "foreground": u.GetForegroundWindow() == win, "before": front.value}
    u.DestroyWindow(win)
    return res


def step(name, fn):
    try:
        say(name, fn())
    except Exception:
        say(name, "EXCEPTION " + traceback.format_exc()[-700:])


def main():
    say("system", [platform.platform(), platform.machine(), MACHINE, C.sizeof(C.c_void_p) * 8])
    step("code integrity", lambda: ps(
        "Get-CimInstance -Namespace root/Microsoft/Windows/DeviceGuard Win32_DeviceGuard | "
        "Select SecurityServicesRunning,CodeIntegrityPolicyEnforcementStatus,"
        "UsermodeCodeIntegrityPolicyEnforcementStatus | ConvertTo-Json -Compress"))
    say("layouts before", layouts())

    write_dll("pkbd0v1.dll", "v1")
    register(A, "pkbd0v1.dll", "0c00", "PolyKybd slot 1 (test)")
    hkl, info = load(A)
    say("1 load", info)
    step("1 ToUnicodeEx", lambda: types(hkl))
    step("1 typed into an edit control", lambda: typed(hkl))
    step("1 second process", lambda: child(A))
    for exe in sys.argv[1:]:
        step("1 other python " + exe, lambda: child(A, exe))

    step("2 language list", lambda: ps(
        "$l = Get-WinUserLanguageList; $l[0].InputMethodTips.Add('0409:%s'); "
        "Set-WinUserLanguageList $l -Force; (Get-WinUserLanguageList)[0].InputMethodTips -join ','; "
        "(Get-ItemProperty 'HKCU:/Keyboard Layout/Preload' | Out-String).Trim(); "
        "(Get-ItemProperty 'HKCU:/Keyboard Layout/Substitutes' | Out-String).Trim()" % A.upper()))

    out = r"C:\Users\Public\pk.txt"
    if os.path.exists(out):
        os.remove(out)          # never read the result of an earlier run
    subprocess.run(["runas", "/trustlevel:0x20000", 'cmd /c set PYTHONUTF8=1&& "%s" "%s" load %s > %s 2>&1'
                    % (sys.executable, os.path.abspath(__file__), A, out)], timeout=30)
    pump(6)
    step("3 without administrator rights", lambda: open(out, encoding="utf-8").read().strip())
    write_dll("pkbd0v1.dll", "v1", wow=True)
    for exe in sys.argv[1:]:
        step("3 with a SysWOW64 file", lambda: child(A, exe))
    step("3 Defender scan", lambda: ps(
        "$d = 'C:/Program Files/Windows Defender/MpCmdRun.exe'; "
        "& $d -Scan -ScanType 3 -DisableRemediation -File %s | Out-String" % os.path.join(SYS32, "pkbd0v1.dll"), 60))

    path = os.path.join(SYS32, "pkbd0v1.dll")
    say("4 overwrite the loaded file", attempt(lambda: write_dll("pkbd0v1.dll", "v2")))
    write_dll("pkbd0v2.dll", "v2")
    register(A, "pkbd0v2.dll", "0c00", "PolyKybd slot 1 (test)")
    step("4 new file, same id, new process", lambda: child(A))
    step("4 new file, same id, reload here", lambda: [load(A)[1], types(load(A)[0])["Q"]])
    step("4 out of the language list", lambda: ps(
        "$l = Get-WinUserLanguageList; $l[0].InputMethodTips.Remove('0409:%s'); "
        "Set-WinUserLanguageList $l -Force" % A.upper()))
    u.LoadKeyboardLayoutW("00000409", 1)
    say("4 unload", [u.UnloadKeyboardLayout(hkl), layouts()])
    pump(1)
    say("4 overwrite after unload", attempt(lambda: write_dll("pkbd0v1.dll", "v2")))
    time.sleep(1)
    step("4 load again here", lambda: [load(A)[1], types(load(A)[0])["Q"]])
    step("4 load again, new process", lambda: child(A))
    register(B, "pkbd0v2.dll", "0c01", "PolyKybd slot 1 (test)")
    step("5 new file, new id", lambda: [load(B)[1], types(load(B)[0])])

    base = u.LoadKeyboardLayoutW("00000409", 1)
    say("6 back to US", hexh(base))
    say("6 unload", [u.UnloadKeyboardLayout(load_h) for load_h in OPEN()])
    pump(1)
    say("6 layouts", layouts())
    say("6 delete v1 file", attempt(lambda: os.remove(path)))
    say("6 delete v2 file", attempt(lambda: os.remove(os.path.join(SYS32, "pkbd0v2.dll"))))
    wow = os.path.join(os.environ["WINDIR"], "SysWOW64", "pkbd0v1.dll")
    say("6 delete SysWOW64 file", attempt(lambda: os.remove(wow)))
    say("6 delete pkwrite.tmp", attempt(lambda: os.remove(os.path.join(SYS32, "pkwrite.tmp"))))
    for i in (A, B):
        winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE, KEY + "\\" + i)
    step("6 load after removal", lambda: child(A))


def OPEN():
    arr = (C.c_void_p * 64)()
    n = u.GetKeyboardLayoutList(64, arr)
    return [arr[i] for i in range(n) if (arr[i] & 0xF0000000) == 0xF0000000]


# The operating system's machine type, also from an emulated process
MACHINE = "arm64" if "ARM64" in (os.environ.get("PROCESSOR_ARCHITEW6432", "")
                                 + os.environ.get("PROCESSOR_ARCHITECTURE", "")
                                 + os.environ.get("PK_ARM64", "")) else "x64"

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["load"]:
        h, i = load(sys.argv[2])
        if not h:  # this process cannot open the file; use what the session has loaded
            h = (OPEN() or [None])[0]
            i["session"] = hexh(h)
        r = types(h)
        i["write System32"] = attempt(lambda: open(os.path.join(SYS32, "pkwrite.tmp"), "wb").close())
        print(platform.machine(), C.sizeof(C.c_void_p) * 8, i, f"{r['ok']}/{r['of']}",
              "Q=" + r["Q"], r["bad"])
    else:
        main()
