"""Task 4b: compile a CLDR Keyboard 3.0 hardware layout into a PolyKybd user-language slot.

Target: the dict format of PolyKybdHost polyhost/services/user_languages.py
({"KC_Q": {"normal", "shift", "caps", "altgr"}}), validated with its encode() and
missing_glyphs(). Writes data/slots/<file>.json and data/slots/report.md.

Legend rule (tr35-keyboards.md, Element: display):
  1. a display by keyId, else 2. a display by output, else 3. the output itself;
  a leading combining mark gets the base character (displayOptions, default U+25CC).
  4. A marker output (a dead key) with no display: the spacing form of the combining
     mark its transforms append ("derived"). Otherwise the key has no legend.
Layer -> slot level: none -> normal, shift -> shift, caps -> caps,
altR / ctrl alt / alt -> altgr. Every other modifier set is dropped and reported.
"""
import collections
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, '/home/user/PolyKybdHost')
from cldrkb import KB_DIR, MARKER_RE, Keyboard  # noqa: E402
from split72_map import ISO  # noqa: E402
from polyhost.services import user_languages as ul  # noqa: E402

OUT = os.path.join(HERE, '..', 'data', 'slots')
NAMES = set(ul.key_names())
# HID usage name -> user-slot key names. The key beside Enter (set-1 0x2B) is both
# KC_BACKSLASH and KC_NONUS_HASH in the language tables.
KC_NAME = {'KC_NUHS': ['KC_BACKSLASH', 'KC_NONUS_HASH'], 'KC_NUBS': ['KC_NONUS_BACKSLASH'],
           'KC_SCLN': ['KC_SEMICOLON'], 'KC_LBRC': ['KC_LEFT_BRACKET'], 'KC_RBRC': ['KC_RIGHT_BRACKET'],
           'KC_SPACE': ['KC_SPACE']}
SCAN_KC = {sc: kc for _pos, kc, sc in ISO}
SCAN_ISO = {sc: pos for pos, _kc, sc in ISO}
# Combining mark -> spacing form (PolyKybd's dead-key legend rule: ASCII, then
# Latin-1, then spacing modifier letters).
SPACING = {0x300: '`', 0x301: '´', 0x302: '^', 0x303: '~', 0x304: '¯', 0x306: '˘',
           0x307: '˙', 0x308: '¨', 0x30A: '°', 0x30B: '˝', 0x30C: 'ˇ', 0x327: '¸',
           0x328: '˛', 0x323: '.', 0x326: ',', 0x331: 'ˍ', 0x338: '/', 0x335: '-'}


def slot_names(kc):
    for n in KC_NAME.get(kc, [kc]):
        if n in NAMES:
            yield n


def level_of(modset):
    s = set(modset.split())
    if s in ({'none'}, set()):
        return 'normal'
    if s == {'shift'}:
        return 'shift'
    if s == {'caps'}:
        return 'caps'
    if s in ({'altR'}, {'ctrl', 'alt'}, {'alt'}):
        return 'altgr'
    return None


def derived_marks(kb):
    """marker name -> spacing form, from transforms \\m{x}(...) -> $1<combining mark>."""
    out = {}
    for t in kb.transforms:
        frm, to = t.attrs.get('from', ''), kb.subst(t.attrs.get('to', '') or '')
        m = re.match(r'\\m\{([^}.]+)\}', frm)
        if not m or not to.startswith('$1') or len(to) < 3:
            continue
        mark = ord(to[2])
        if mark in SPACING and m.group(1) not in out:
            out[m.group(1)] = SPACING[mark]
    return out


def compile_kb(path):
    kb = Keyboard(path)
    form, layers = kb.hardware
    rep = collections.defaultdict(list)
    keys = {}
    if not form:
        rep['no hardware layout'].append(os.path.basename(path))
        return kb, keys, rep
    codes = kb.forms[form]
    derived = derived_marks(kb)
    for layer in layers:
        got = [len(r) for r in layer.rows]
        want = [len(r) for r in codes]
        for i, (g, w) in enumerate(zip(got, want)):
            if g != w:
                rep['row shorter than the form'].append(
                    f'layer "{layer.modifiers}" row {i}: {g} keys for {w} positions; every key after the gap moves left')
        mods = [m.strip() for m in (layer.modifiers or 'none').split(',')]
        levels = {level_of(m) for m in mods} - {None}
        dropped = [m for m in mods if level_of(m) is None]
        if dropped:
            n = sum(1 for r in layer.rows for k in r if k != 'gap')
            rep['dropped layer'].append(f'modifiers="{", ".join(dropped)}" ({n} keys)')
        if not levels:
            continue
        if any(m in ('ctrl alt', 'alt') for m in mods):
            rep['AltGr modelled as'].append(f'"{layer.modifiers}"')
        for r, row in enumerate(layer.rows):
            for c, kid in enumerate(row):
                if r >= len(codes) or c >= len(codes[r]):
                    rep['key outside the form'].append(f'row {r} col {c} {kid}')
                    continue
                sc = codes[r][c]
                kc = SCAN_KC.get(sc)
                if kc is None:
                    rep['no Split72 key'].append(f'scan 0x{sc:02X} ({kid})')
                    continue
                if kc == 'KC_SPACE' or kid == 'gap':
                    continue
                key = kb.keys.get(kid)
                if key is None:
                    rep['unknown key id'].append(kid)
                    continue
                legend, src = kb.display_for(key), 'cldr'
                if legend is None and key.output and MARKER_RE.fullmatch(key.output):
                    name = MARKER_RE.fullmatch(key.output).group(1)
                    legend, src = derived.get(name), 'derived'
                    if legend is None:
                        rep['marker without display'].append(f'{SCAN_ISO[sc]} {kid} (\\m{{{name}}})')
                        continue
                    rep['derived dead-key legend'].append(f'{SCAN_ISO[sc]} \\m{{{name}}} -> {legend}')
                if legend is None:
                    continue
                if len(legend) > ul.MAX_CODEPOINTS:
                    rep['legend too long'].append(f'{SCAN_ISO[sc]} {kid}: {legend!r} ({len(legend)} code points)')
                    legend = legend[:ul.MAX_CODEPOINTS]
                for lv in levels:
                    for n in slot_names(kc):
                        keys.setdefault(n, {})[lv] = legend
    return kb, keys, rep


def main():
    os.makedirs(OUT, exist_ok=True)
    md = ['# CLDR 3.0 layouts compiled to PolyKybd user slots\n']
    for path in sorted(glob.glob(os.path.join(KB_DIR, '3.0', '*.xml'))):
        kb, keys, rep = compile_kb(path)
        base = os.path.basename(path)[:-4]
        status = 'no keys'
        if keys:
            try:
                data = ul.encode(keys)
                miss = ul.missing_glyphs(ul.characters(keys))
                status = f'encode OK ({len(data)} B), {len(keys)} keys'
                if miss:
                    rep['missing glyphs'].append(' '.join(f'{c} U+{ord(c):04X}' for c in miss))
            except ul.UserLanguageError as e:
                status = f'encode FAILED: {e}'
            json.dump({'source': f'cldr/keyboards/3.0/{base}.xml', 'locale': kb.locale,
                       'keys': keys}, open(os.path.join(OUT, base + '.json'), 'w'),
                      ensure_ascii=False, indent=1)
        md.append(f'## {base} ({kb.locale}, form {kb.hardware[0]})\n\n{status}\n')
        for k, v in rep.items():
            uniq = list(dict.fromkeys(v))
            md.append(f'- {k} ({len(uniq)}): ' + '; '.join(uniq[:40]) + (' …' if len(uniq) > 40 else ''))
        md.append('')
        print(f'{base:26} {status}; ' + ', '.join(f'{k}={len(set(v))}' for k, v in rep.items()))
    open(os.path.join(OUT, 'report.md'), 'w').write('\n'.join(md))
    print('wrote', os.path.normpath(OUT))


if __name__ == '__main__':
    main()
