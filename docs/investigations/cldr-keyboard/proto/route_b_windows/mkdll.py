"""Write a Windows keyboard layout DLL without a compiler.

The file holds the KBDTABLES structures (names as in the Windows SDK's kbd.h) and one
exported function (ordinal 1, KbdLayerDescriptor) that returns their address. All of it
is in one section named .data, plus .reloc. Own code; nothing is taken from Microsoft's
MS-PL sample.

    python mkdll.py OUT.dll [x64|arm64|x86] [v1|v2]
"""
import struct
import sys

SEC, FILE = 0x1000, 0x200
NONE, DEAD, LGTR = 0xF000, 0xF001, 0xF002
CAPLOK, SGCAPS = 1, 2
VK_OEM_7 = 0xDE

# scan code -> virtual key, US arrangement
SC = [0] * 0x59
for start, vks in (
        (0x01, [0x1B] + [ord(c) for c in "1234567890"] + [0xBD, 0xBB, 0x08, 0x09]),
        (0x10, [ord(c) for c in "QWERTYUIOP"] + [0xDB, 0xDD, 0x0D, 0xA2]),
        (0x1E, [ord(c) for c in "ASDFGHJKL"] + [0xBA, 0xDE, 0xC0, 0xA0, 0xDC]),
        (0x2C, [ord(c) for c in "ZXCVBNM"] + [0xBC, 0xBE, 0xBF, 0x1A1, 0x26A, 0xA4, 0x20, 0x14]),
        (0x3B, list(range(0x70, 0x7A)) + [0x390, 0x91]),
        (0x47, [0xC24, 0xC26, 0xC21, 0x6D, 0xC25, 0xC0C, 0xC27, 0x6B, 0xC23, 0xC28,
                0xC22, 0xC2D, 0xC2E, 0x2C]),
        (0x56, [0xE2, 0x7A, 0x7B])):
    SC[start:start + len(vks)] = vks
E0 = {0x1C: 0x0D, 0x1D: 0xA3, 0x35: 0x6F, 0x37: 0x2C, 0x38: 0xA5, 0x46: 0x03, 0x47: 0x24,
      0x48: 0x26, 0x49: 0x21, 0x4B: 0x25, 0x4D: 0x27, 0x4F: 0x23, 0x50: 0x28, 0x51: 0x22,
      0x52: 0x2D, 0x53: 0x2E, 0x5B: 0x5B, 0x5C: 0x5C, 0x5D: 0x5D}
E1 = {0x1D: 0x13}


def test_layout(version="v1"):
    """vk -> (attributes, [base, shift, altgr, shift+altgr], caps pair or None)."""
    keys = {ord(c): (CAPLOK, [c.lower(), c, None, None], None)
            for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}
    for c, s in zip("1234567890", "!@#$%^&*()"):
        keys[ord(c)] = (0, [c, s, None, None], None)
    for vk, a, b in ((0xBD, "-", "_"), (0xBB, "=", "+"), (0xDB, "[", "{"), (0xDD, "]", "}"),
                     (0xBA, ";", ":"), (0xC0, "`", "~"), (0xDC, "\\", "|"), (0xBC, ",", "<"),
                     (0xBE, ".", ">"), (0xBF, "/", "?"), (0xE2, "\\", "|"), (0x20, " ", " ")):
        keys[vk] = (0, [a, b, None, None], None)
    q = "\u0167\u0166" if version == "v1" else "\u0292\u01B7"
    keys[ord("Q")] = (CAPLOK, [q[0], q[1], "@", "\u03A9"], None)
    keys[ord("W")] = (CAPLOK, ["\u0259", "\u018F", "\u20AC", "\u20A2"], None)
    keys[ord("R")] = (SGCAPS, ["r", "R", None, None], ["1", "2"])
    keys[ord("A")] = (0, ["\u094D", "\u0905", None, None], None)
    keys[ord("S")] = (0, ["\u0915\u094D", "\u0915\u094D\u0937", None, None], None)
    keys[ord("D")] = (0, ["\U0001F600", "abcd", None, None], None)
    keys[VK_OEM_7] = (0, [("dead", "\u00B4"), ("dead", "\u00A8"), None, None], None)
    compose = [("\u00B4", b, c) for b, c in zip("eEaA ", "\u00E9\u00C9\u00E1\u00C1\u00B4")]
    compose += [("\u00A8", b, c) for b, c in zip("eEaA ", "\u00EB\u00CB\u00E4\u00C4\u00A8")]
    return keys, compose


class Blob:
    """Section contents with pointer fix-ups."""

    def __init__(self, base):
        self.b, self.relocs, self.base = bytearray(), [], base

    def add(self, data, align=8):
        self.b += bytes(-len(self.b) % align)
        at = len(self.b)
        self.b += data
        return at

    def ptr(self, at, target):
        struct.pack_into("<Q", self.b, at, self.base + SEC + target)
        self.relocs.append(SEC + at)


def units(s):
    raw = s.encode("utf-16-le")
    return struct.unpack(f"<{len(raw) // 2}H", raw)


def build(machine="x64", version="v1", name="polykybd.dll"):
    keys, compose = test_layout(version)
    # The 32-bit file (SysWOW64) holds the same tables with 64-bit pointer fields.
    wow = machine == "x86"
    base = 0x10000000 if wow else 0x180000000
    s = Blob(base)
    code = s.add(bytes(16), 16)
    tables = s.add(bytes(104))

    ligs, rows = [], b""
    for vk, (attr, cells, caps) in sorted(keys.items()):
        out, dead = [], []
        for col, cell in enumerate(cells):
            dead.append(NONE)
            if cell is None:
                out.append(NONE)
            elif isinstance(cell, tuple):
                out.append(DEAD)
                dead[-1] = ord(cell[1])
            elif len(units(cell)) > 1:
                out.append(LGTR)
                ligs.append((vk, col, units(cell)))
            else:
                out.append(ord(cell))
        rows += struct.pack("<BB4H", vk, attr, *out)
        if caps:
            rows += struct.pack("<BB4H", vk, 0, ord(caps[0]), ord(caps[1]), NONE, NONE)
        if DEAD in out:
            rows += struct.pack("<BB4H", 0xFF, 0, *dead)
    chars4 = s.add(rows + bytes(10))
    one = b"".join(struct.pack("<BBH", vk, 0, ch) for vk, ch in (
        (0x08, 8), (0x09, 9), (0x0D, 13), (0x1B, 27), (0x6F, 0x2F), (0x6A, 0x2A),
        (0x6D, 0x2D), (0x6B, 0x2B), (0x6E, 0x2E)))
    chars1 = s.add(one + bytes(4))
    # The keypad digits must come last: VkKeyScan then finds the number row first.
    num = s.add(b"".join(struct.pack("<BBH", 0x60 + i, 0, 0x30 + i) for i in range(10)) + bytes(4))
    vk2wch = s.add(bytes(16 * 4))
    for i, (at, n, size) in enumerate(((chars4, 4, 10), (chars1, 1, 4), (num, 1, 4))):
        s.ptr(vk2wch + 16 * i, at)
        struct.pack_into("<BB", s.b, vk2wch + 16 * i + 8, n, size)

    vk2bit = s.add(bytes([0x10, 1, 0x11, 2, 0x12, 4, 0, 0]))
    mods = s.add(bytes(8) + struct.pack("<H8B", 7, 0, 1, 15, 15, 15, 15, 2, 3))
    s.ptr(mods, vk2bit)
    deadkeys = s.add(b"".join(struct.pack("<HHHH", ord(b), ord(a), ord(c), 0)
                              for a, b, c in compose) + bytes(8))
    names = s.add(bytes(16))
    names_dead = s.add(bytes(8))
    sc = s.add(struct.pack(f"<{len(SC)}H", *SC))
    e0 = s.add(b"".join(struct.pack("<BxH", k, v | 0x100) for k, v in E0.items()) + bytes(4))
    e1 = s.add(b"".join(struct.pack("<BxH", k, v) for k, v in E1.items()) + bytes(4))
    lig_max = max(len(u) for *_, u in ligs)
    lig_size = 4 + 2 * lig_max
    lig = s.add(b"".join(struct.pack(f"<BxH{lig_max}H", vk, col, *u, *[NONE] * (lig_max - len(u)))
                         for vk, col, u in ligs) + bytes(lig_size))

    for off, target in ((0, mods), (8, vk2wch), (16, deadkeys), (24, names), (32, names),
                        (40, names_dead), (48, sc), (64, e0), (72, e1), (88, lig)):
        s.ptr(tables + off, target)
    struct.pack_into("<B", s.b, tables + 56, len(SC))
    # KLLF_ALTGR in the low word, KBD_VERSION 1 in the high word
    struct.pack_into("<IBB", s.b, tables + 80, 1 | 1 << 16, lig_max, lig_size)
    struct.pack_into("<II", s.b, tables + 96, 4, 0)

    if machine == "x64":        # lea rax, [rip+d32]; ret
        s.b[code:code + 8] = b"\x48\x8d\x05" + struct.pack("<i", tables - code - 7) + b"\xc3"
    elif wow:                   # mov eax, tables; xor edx, edx; ret
        s.b[code:code + 8] = b"\xb8" + struct.pack("<I", base + SEC + tables) + b"\x31\xd2\xc3"
        s.relocs.append(SEC + code + 1)
    else:                       # adr x0, tables; ret
        d = tables - code
        s.b[code:code + 8] = struct.pack("<II", 0x10000000 | (d & 3) << 29 | (d >> 2) << 5,
                                         0xD65F03C0)

    # export directory: one name, ordinal 1
    exp = s.add(bytes(40))
    fn = s.add(struct.pack("<I", SEC + code))
    nm = s.add(bytes(4))
    od = s.add(struct.pack("<H", 0))
    dll = s.add(name.encode() + b"\0")
    sym = s.add(b"KbdLayerDescriptor\0")
    struct.pack_into("<I", s.b, nm, SEC + sym)
    struct.pack_into("<IIHHIIIIIII", s.b, exp, 0, 0, 0, 0, SEC + dll, 1, 1, 1,
                     SEC + fn, SEC + nm, SEC + od)
    exp_size = len(s.b) - exp

    data = bytes(s.b)
    reloc = b""
    for page in sorted({r & ~0xFFF for r in s.relocs}):
        entries = [(0x3000 if wow else 0xA000) | (r & 0xFFF) for r in sorted(s.relocs) if r & ~0xFFF == page]
        entries += [0] * (len(entries) % 2)
        reloc += struct.pack("<II", page, 8 + 2 * len(entries))
        reloc += struct.pack(f"<{len(entries)}H", *entries)

    def up(n, a):
        return (n + a - 1) // a * a

    rel_rva = SEC + up(len(data), SEC)
    size = rel_rva + SEC
    dfile, rfile = up(len(data), FILE), up(len(reloc), FILE)
    dos = b"MZ" + bytes(58) + struct.pack("<I", 0x40)
    coff = b"PE\0\0" + struct.pack("<HHIIIHH", {"x64": 0x8664, "arm64": 0xAA64, "x86": 0x14C}[machine], 2,
                                   0, 0, 0, 224 if wow else 240, 0x2102 if wow else 0x2022)
    opt = struct.pack("<HBBIIIII", 0x10B if wow else 0x20B, 14, 0, 0, dfile + rfile, 0, 0, SEC)
    opt += struct.pack("<II", SEC, base) if wow else struct.pack("<Q", base)
    opt += struct.pack("<IIHHHHHHIIIIHH", SEC, FILE, 10, 0, 10, 0, 10, 0, 0, size, FILE * 2, 0, 1,
                       0x140 if wow else 0x160)
    opt += struct.pack("<4III" if wow else "<4QII", 0x40000, 0x1000, 0x100000, 0x1000, 0, 16)
    dirs = [(0, 0)] * 16
    dirs[0], dirs[5] = (SEC + exp, exp_size), (rel_rva, len(reloc))
    opt += b"".join(struct.pack("<II", *d) for d in dirs)
    sects = struct.pack("<8sIIIIIIHHI", b".data", len(data), SEC, dfile, FILE * 2, 0, 0, 0, 0,
                        0x60000040)
    sects += struct.pack("<8sIIIIIIHHI", b".reloc", len(reloc), rel_rva, rfile,
                         FILE * 2 + dfile, 0, 0, 0, 0, 0x42000040)
    img = bytearray((dos + coff + opt + sects).ljust(FILE * 2, b"\0")
                    + data.ljust(dfile, b"\0") + reloc.ljust(rfile, b"\0"))
    total = 0
    for (w,) in struct.iter_unpack("<H", img):
        total += w
        total = (total & 0xFFFF) + (total >> 16)
    struct.pack_into("<I", img, 0x40 + 24 + 64, total + len(img))
    return bytes(img)


if __name__ == "__main__":
    out, machine, version = (sys.argv[1:] + ["x64", "v1"][len(sys.argv) - 2:])[:3]
    with open(out, "wb") as f:
        f.write(build(machine, version, out.replace("\\", "/").rsplit("/", 1)[-1]))
