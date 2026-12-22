"""Task 3: ISO 9995 position <-> Split72 key index, through the HID keycode.

Chain: Split72 layout index (keyboard.json order == LAYOUT_left_right_stacked argument
order) -> keycode in a base layer of keymaps/default/keymap.c -> HID usage -> ISO 9995
position -> PC/AT set-1 scan code -> row/column of CLDR's implied `iso` form.
Writes data/split72_iso_map.csv and data/split72_unmapped.md.
"""
import csv
import json
import os
import re

FW = os.environ.get('QMK_DIR', '/home/user/qmk_firmware')
KB = os.path.join(FW, 'keyboards/polykybd/split72')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')

# ISO 9995 position, HID usage name (QMK KC_), PC/AT set-1 scan code.
ISO = [('E00', 'KC_GRAVE', 0x29)] + \
      [(f'E{i:02d}', f'KC_{(i % 10)}', 0x01 + i) for i in range(1, 11)] + \
      [('E11', 'KC_MINUS', 0x0C), ('E12', 'KC_EQUAL', 0x0D)] + \
      [(f'D{i:02d}', f'KC_{c}', 0x0F + i) for i, c in enumerate('QWERTYUIOP', 1)] + \
      [('D11', 'KC_LBRC', 0x1A), ('D12', 'KC_RBRC', 0x1B)] + \
      [(f'C{i:02d}', f'KC_{c}', 0x1D + i) for i, c in enumerate('ASDFGHJKL', 1)] + \
      [('C10', 'KC_SCLN', 0x27), ('C11', 'KC_QUOTE', 0x28), ('C12', 'KC_NUHS', 0x2B),
       ('B00', 'KC_NUBS', 0x56)] + \
      [(f'B{i:02d}', f'KC_{c}', 0x2B + i) for i, c in enumerate('ZXCVBNM', 1)] + \
      [('B08', 'KC_COMMA', 0x33), ('B09', 'KC_DOT', 0x34), ('B10', 'KC_SLASH', 0x35),
       ('A03', 'KC_SPACE', 0x39)]
# KC_BSLS (HID 0x31, US D13) and KC_NUHS (HID 0x32, ISO C12) both give set-1 0x2B on
# Windows, and both give KEY_BACKSLASH on Linux (hid-input.c). Treat KC_BSLS as C12.
# KC_IME is KC_NUBS (B00) on every non-ANSI language (keycode_helper.h:336-340).
ALIASES = {'KC_BSLS': 'KC_NUHS', 'KC_BACKSLASH': 'KC_NUHS', 'KC_IME': 'KC_NUBS',
           'KC_SPC': 'KC_SPACE', 'KC_SEMICOLON': 'KC_SCLN',
           # short QMK names used by keymap_german.h
           'KC_GRV': 'KC_GRAVE', 'KC_MINS': 'KC_MINUS', 'KC_EQL': 'KC_EQUAL',
           'KC_QUOT': 'KC_QUOTE', 'KC_COMM': 'KC_COMMA', 'KC_SLSH': 'KC_SLASH'}



def _locale_aliases():
    """DE_* names of quantum/keymap_extras/keymap_german.h that are one plain keycode
    (`#define DE_Z KC_Y`): layer _L3 uses them. Shifted ones (`S(DE_4)`) are skipped."""
    out = {}
    path = os.path.join(FW, 'quantum', 'keymap_extras', 'keymap_german.h')
    for line in open(path, encoding='utf-8'):
        m = re.match(r'#define\s+(DE_\w+)\s+(KC_\w+)\b', line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def canon(kc):
    """The keycode a keymap token sends, in the names ISO uses."""
    kc = strip_modtap(kc)
    kc = LOCALE.get(kc, kc)
    return ALIASES.get(kc, kc)


LOCALE = _locale_aliases()


def load_layout():
    d = json.load(open(os.path.join(KB, 'keyboard.json')))
    return d['layouts']['LAYOUT_left_right_stacked']['layout']


def load_layers():
    src = open(os.path.join(KB, 'keymaps/default/keymap.c')).read()
    src = re.sub(r'/\*.*?\*/', '', src, flags=re.S)
    src = re.sub(r'//[^\n]*', '', src)
    layers = {}
    for m in re.finditer(r'\[(_\w+)\]\s*=\s*LAYOUT_left_right_stacked\((.*?)\n\s*\)', src, re.S):
        body, args, depth, cur = m.group(2), [], 0, ''
        for ch in body:
            if ch == '(':
                depth += 1
            elif ch == ')':
                depth -= 1
            if ch == ',' and depth == 0:
                args.append(cur.strip())
                cur = ''
            else:
                cur += ch
        if cur.strip():
            args.append(cur.strip())
        layers[m.group(1)] = args
    return layers


def cldr_iso_rc():
    """set-1 code -> (row, col) in CLDR's implied iso form (scanCodes-implied.xml)."""
    rows = [[0x29] + list(range(0x02, 0x0E)), list(range(0x10, 0x1C)),
            list(range(0x1E, 0x29)) + [0x2B], [0x56] + list(range(0x2C, 0x36)), [0x39]]
    return {c: (r, i) for r, row in enumerate(rows) for i, c in enumerate(row)}


def strip_modtap(kc):
    m = re.fullmatch(r'\w+_T\((\w+)\)', kc)
    return m.group(1) if m else kc


def main():
    layout, layers = load_layout(), load_layers()
    rc = cldr_iso_rc()
    base = ['_L0', '_L1', '_L2', '_L3', '_L4']
    for b in base:
        assert len(layers[b]) == len(layout), (b, len(layers[b]))
    by_layer = {}
    for b in base:
        idx = {}
        for i, kc in enumerate(layers[b]):
            kc = canon(kc)
            idx.setdefault(kc, []).append(i)
        by_layer[b] = idx
    rows = []
    for pos, kc, sc in ISO:
        r, c = rc[sc]
        row = {'iso_pos': pos, 'hid_keycode': kc, 'set1_scancode': f'{sc:02X}',
               'cldr_iso_row': r, 'cldr_iso_col': c}
        for b in base:
            ids = by_layer[b].get(kc, [])
            row[f'{b[1:]}_index'] = ' '.join(map(str, ids))
            row[f'{b[1:]}_matrix'] = ' '.join(str(layout[i]['matrix']) for i in ids)
        rows.append(row)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, 'split72_iso_map.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    iso_kcs = {kc for _p, kc, _s in ISO}
    lines = ['# Split72 keys with no ISO alphanumeric position, per base layer\n']
    for b in base:
        missing_iso = [r['iso_pos'] for r in rows if not r[f'{b[1:]}_index']]
        extra = [(i, layers[b][i], layout[i]['matrix']) for i in range(len(layout))
                 if canon(layers[b][i]) not in iso_kcs]
        lines.append(f'## {b}\n\nISO positions with no key: {", ".join(missing_iso) or "none"}\n')
        lines.append(f'Keys outside the ISO block ({len(extra)}): ' +
                     ', '.join(f'{i}:{kc}@{m}' for i, kc, m in extra) + '\n')
    open(os.path.join(OUT, 'split72_unmapped.md'), 'w').write('\n'.join(lines))
    for r in rows:
        print(r['iso_pos'], r['hid_keycode'], r['set1_scancode'], (r['cldr_iso_row'], r['cldr_iso_col']),
              'L0:', r['L0_index'], r['L0_matrix'], '| L1:', r['L1_index'])
    print(open(os.path.join(OUT, 'split72_unmapped.md')).read())


if __name__ == '__main__':
    main()
