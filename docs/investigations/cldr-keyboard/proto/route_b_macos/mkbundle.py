"""Write the test layout as a macOS keyboard layout bundle or a flat .keylayout.

    python3 mkbundle.py OUT.bundle|OUT.keylayout [v1|v2]
"""
import os
import plistlib
import sys

NAME = "PolyKybd slot 1"
# No TISInputSourceID in the Info.plist: macOS 15 then reported two ids for one layout
# (this derived one on the first query of a process, the declared one afterwards).
BUNDLE_ID = "org.polykybd.keyboardlayout.test"
CODES = dict(zip("asdfhgzxcv", range(10)), b=11, q=12, w=13, e=14, r=15, y=16, t=17, o=31, u=32,
             i=34, p=35, l=37, j=38, k=40, n=45, m=46)
CODES.update(zip("1234650", (18, 19, 20, 21, 22, 23, 29)))
CODES.update({"9": 25, "7": 26, "-": 27, "8": 28, "=": 24, "]": 30, "[": 33, "'": 39, ";": 41,
              "\\": 42, ",": 43, "/": 44, ".": 47, " ": 49, "`": 50})
UP = dict(zip("1234567890-=[]\\;',./`", "!@#$%^&*()_+{}|:\"<>?~"))
CONTROL = {36: "\r", 48: "\t", 51: "\b", 53: "\x1b", 76: "\x03", 115: "\x01", 116: "\x0b",
           117: "\x7f", 119: "\x04", 121: "\x0c", 123: "\x1c", 124: "\x1d", 125: "\x1f",
           126: "\x1e"}
#        key: base, Shift, Caps, Option, Shift+Option
CELLS = {"q": ("ŧ", "Ŧ", "Ŧ", "@", "Ω"), "w": ("ə", "Ə", "Ə", "€", "₢"),
         "r": ("r", "R", "1", "", ""), "a": ("\u094D", "\u0905", "\u094D", "", ""),
         "s": ("\u0915\u094D", "\u0915\u094D\u0937", "\u0915\u094D", "", ""),
         "d": ("\U0001F600", "abcd", "\U0001F600", "", "")}


def esc(s):
    return "".join(c if c.isalnum() and c.isascii() else f"&#x{ord(c):04X};" for c in s)


def keylayout(version="v1"):
    cells = dict(CELLS)
    if version == "v2":
        cells["q"] = ("ʒ", "Ʒ", "Ʒ", "@", "Ω")
    maps = []
    for level in range(5):
        rows = [f'<key code="{c}" output="{esc(v)}"/>' for c, v in CONTROL.items()]
        for ch, code in CODES.items():
            if ch == "'" and level in (0, 2):
                rows.append(f'<key code="{code}" action="acute"/>')
                continue
            if ch == "e" and level < 3:
                rows.append(f'<key code="{code}" action="e{int(level > 0)}"/>')
                continue
            up = UP.get(ch, ch.upper())
            out = cells.get(ch, (ch, up, up if ch.isalpha() else ch, "", ""))[level]
            rows.append(f'<key code="{code}" output="{esc(out)}"/>')
        maps.append(f'<keyMap index="{level}">' + "\n".join(rows) + "</keyMap>")
    selects = ("", "anyShift caps?", "caps", "anyOption", "anyShift anyOption caps?")
    sel = "".join(f'<keyMapSelect mapIndex="{i}"><modifier keys="{m}"/>'
                  + ('<modifier keys="command"/>' if i == 0 else "") + "</keyMapSelect>"
                  for i, m in enumerate(selects))
    return f'''<?xml version="1.1" encoding="UTF-8"?>
<!DOCTYPE keyboard SYSTEM "file://localhost/System/Library/DTDs/KeyboardLayout.dtd">
<keyboard group="126" id="-28731" name="{NAME}" maxout="4">
<layouts><layout first="0" last="207" modifiers="m" mapSet="k"/></layouts>
<modifierMap id="m" defaultIndex="0">{sel}</modifierMap>
<keyMapSet id="k">{"".join(maps)}</keyMapSet>
<actions>
<action id="acute"><when state="none" next="acute"/></action>
<action id="e0"><when state="none" output="e"/><when state="acute" output="&#x00E9;"/></action>
<action id="e1"><when state="none" output="E"/><when state="acute" output="&#x00C9;"/></action>
</actions>
<terminators><when state="acute" output="&#x00B4;"/></terminators>
</keyboard>
'''


def write(path, version="v1"):
    if path.endswith(".keylayout"):
        with open(path, "w", encoding="utf-8") as f:
            f.write(keylayout(version))
        return
    res = os.path.join(path, "Contents", "Resources")
    os.makedirs(res, exist_ok=True)
    write(os.path.join(res, NAME + ".keylayout"), version)
    with open(os.path.join(path, "Contents", "Info.plist"), "wb") as f:
        plistlib.dump({"CFBundleIdentifier": BUNDLE_ID,
                       "CFBundleName": "PolyKybd", "CFBundleVersion": version[1:],
                       "CFBundlePackageType": "BNDL",
                       "KLInfo_" + NAME: {"TISIntendedLanguage": "en",
                                          "TICapsLockLanguageSwitchCapable": False}}, f)


if __name__ == "__main__":
    write(sys.argv[1], *sys.argv[2:])
