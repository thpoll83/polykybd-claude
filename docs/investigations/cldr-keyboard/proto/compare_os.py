"""Task 5: compare CLDR 3.0 layouts key by key with the OS layouts and PolyKybd's tables.

Sources per key (ISO position) and level (base, shift, altgr, shift+altgr):
  cldr3   cldr/keyboards/3.0/<file>.xml, the keycap legend (compile_slot.py rule)
  win     CLDR release-42 keyboards/windows/<lang>-t-k0-windows.xml (what Windows types)
  xkb     libxkbcommon with the layout PolyKybdHost picks (or a named variant)
  poly    PolyKybd's lang/lut/key_lut table on origin/PolyKybd (no shift+altgr level)
The XKB and CLDR-42 readers are lang/scripts/gen_altgr_levels.py's. Dead keys are
compared by their spacing form; ~/˜, ^/ˆ and °/˚ count as equal.
Writes data/os_compare.md.
"""
import os
import re
import subprocess
import sys
import unicodedata

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
FW = '/home/user/qmk_firmware/keyboards/polykybd'
sys.path[:0] = [HERE, os.path.join(FW, 'lang', 'scripts'), os.path.join(FW, 'lang')]
import gen_altgr_levels as gal  # noqa: E402
from cldrkb import KB_DIR, MARKER_RE, Keyboard  # noqa: E402
from compile_slot import derived_marks, level_of  # noqa: E402
from shift_preview import _fold_dead_keys, resolve_cell  # noqa: E402
from split72_map import ISO  # noqa: E402

CLDR42 = os.environ.get('CLDR42', '/tmp/cldr42/keyboards')  # CLDR release-42 keyboards/ (see PLAN.md, Rebuild)
LEVELS = ('base', 'shift', 'altgr', 'shift+altgr')
SCAN_ISO = {sc: pos for pos, _kc, sc in ISO}
SCAN_ISO[0x73] = 'B11'   # ABNT2 key right of B10
EQUIV = str.maketrans({'˜': '~', 'ˆ': '^', '˚': '°'})
ISO_ROW = {pos: kc for pos, kc, _ in ISO}
POLY_ROW = {'KC_NUHS': 'KC_BACKSLASH', 'KC_NUBS': 'KC_NONUS_BACKSLASH', 'KC_SCLN': 'KC_SEMICOLON'}


def md(v):
    """A legend as Markdown table text: · for none, table and emphasis characters escaped."""
    if v is None:
        return '·'
    return ''.join('\\' + ch if ch in '\\|*_`[]<>' else ch for ch in v)


def norm(s):
    if s is None:
        return None
    s = unicodedata.normalize('NFC', s).strip().translate(EQUIV)
    return s or None


def cldr3(path):
    kb = Keyboard(path)
    form, layers = kb.hardware
    codes, derived, out = kb.forms[form], derived_marks(kb), {}
    lv_map = {'normal': 'base', 'shift': 'shift', 'altgr': 'altgr'}
    for layer in layers:
        for m in (x.strip() for x in (layer.modifiers or 'none').split(',')):
            lv = lv_map.get(level_of(m))
            if lv is None and set(m.split()) in ({'altR', 'shift'}, {'ctrl', 'alt', 'shift'}):
                lv = 'shift+altgr'
            if lv is None:
                continue
            for r, row in enumerate(layer.rows):
                for c, kid in enumerate(row):
                    if r >= len(codes) or c >= len(codes[r]) or kid == 'gap':
                        continue
                    pos = SCAN_ISO.get(codes[r][c])
                    key = kb.keys.get(kid)
                    if pos is None or pos == 'A03' or key is None:
                        continue
                    leg = kb.display_for(key)
                    if leg is None and key.output and MARKER_RE.fullmatch(key.output):
                        leg = derived.get(MARKER_RE.fullmatch(key.output).group(1))
                    out.setdefault(pos, {})[lv] = leg
    return out


def from_gal(layout):
    """gen_altgr_levels Layout {iso: {level: text}} -> our ISO names (BKSL -> C12)."""
    return {('C12' if iso == 'BKSL' else iso): v for iso, v in (layout or {}).items()}


def poly(tag):
    code = tag.lower()
    names = {}
    src = subprocess.run(['git', '-C', FW, 'show', 'origin/PolyKybd:keyboards/polykybd/lang/lut/named_glyphs.yaml'],
                         capture_output=True, text=True).stdout
    for n, h in yaml.safe_load(src)['glyphs']:
        try:
            names[n] = int(str(h), 16)
        except ValueError:
            pass
    ls = subprocess.run(['git', '-C', FW, 'ls-tree', '--name-only', 'origin/PolyKybd', 'lang/lut/key_lut/'],
                        capture_output=True, text=True).stdout.split()
    fname = next(f for f in ls if f.endswith(f'-{code}.yaml'))
    en = yaml.safe_load(subprocess.run(['git', '-C', FW, 'show', 'origin/PolyKybd:keyboards/polykybd/lang/lut/key_lut/000-en-us.yaml'],
                                       capture_output=True, text=True).stdout)['cells']
    cells = yaml.safe_load(subprocess.run(['git', '-C', FW, 'show', f'origin/PolyKybd:keyboards/polykybd/{fname}'],
                                          capture_output=True, text=True).stdout)['cells']

    def text(cell):
        # A DK_* glyph (private use) counts as its spacing accent (docs/lang/dead-keys.md).
        cps = _fold_dead_keys(resolve_cell(cell, names), names) if cell is not None else None
        return ''.join(chr(c) for c in cps if c >= 0x20) if cps else None

    out = {}
    for pos, kc in ISO_ROW.items():
        row = POLY_ROW.get(kc, kc)
        own = cells.get(row) or [None] * 4
        # An empty base takes base and Shift from en-US (translate_keycode); the AltGr
        # cell of the language is drawn either way (the preview shows it).
        quad = own if own[0] is not None else (en.get(row) or [None] * 4)
        out[pos] = {'base': text(quad[0]), 'shift': text(quad[1]), 'altgr': text(own[3])}
    return fname, out


def compare(title, cldr_file, tag, xkb=None, win_tag=None):
    pick = gal.linux_picker('/home/user/PolyKybdHost')
    lay = xkb or pick(tag)
    srcs = {'cldr3': cldr3(os.path.join(KB_DIR, '3.0', cldr_file))}
    win_name, win = gal.cldr_layout(CLDR42, win_tag or tag)
    srcs['win'] = from_gal(win)
    srcs['xkb'] = from_gal(gal.Xkb().layout(*lay))
    pname, srcs['poly'] = poly(tag)
    lines = [f'## {title}\n',
             f'cldr3 = `{cldr_file}`, win = `{win_name}` (CLDR 42), xkb = `{lay[0]}({lay[1] or "basic"})`, '
             f'poly = `{pname}` on origin/PolyKybd.\n',
             '| key | level | cldr3 | win | xkb | poly |', '|---|---|---|---|---|---|']
    counts = {k: 0 for k in ('win', 'xkb', 'poly')}
    total = 0
    # B11 is the ABNT2 key right of B10 (scan 0x73); Split72 has no such key, so poly is
    # empty there.
    for pos in [p for p, _kc, _ in ISO] + ['B11']:
        if pos == 'A03':
            continue
        for lv in LEVELS:
            vals = {s: norm(srcs[s].get(pos, {}).get(lv)) for s in srcs}
            if lv == 'shift+altgr':
                vals['poly'] = '—'           # PolyKybd has no such level
            c = vals['cldr3']
            if c is None and all(v in (None, '—') for v in vals.values()):
                continue
            total += 1
            diff = [s for s in ('win', 'xkb', 'poly') if vals[s] != '—' and vals[s] != c]
            for s in diff:
                counts[s] += 1
            if diff:
                lines.append(f'| {pos} | {lv} | {md(c)} | ' + ' | '.join(
                    (f'**{md(vals[s])}**' if s in diff else md(vals[s])) for s in ('win', 'xkb', 'poly')) + ' |')
    lines.insert(2, f'{total} key/level cells with a legend in any source. Cells that differ from cldr3: '
                    f'win {counts["win"]}, xkb {counts["xkb"]}, poly {counts["poly"]} '
                    '(poly not counted at shift+altgr). Bold = differs from cldr3, · = no legend.\n')
    print(f'{title}: total {total}, differs from cldr3: {counts}')
    return '\n'.join(lines) + '\n'


def main():
    out = ['# CLDR 3.0 against Windows, XKB and PolyKybd, key by key\n']
    out.append(compare('Maltese (mt.xml, ISO 48-key)', 'mt.xml', 'mt-MT'))
    out.append(compare('Maltese 47-key (mt-t-k0-47key.xml, US form)', 'mt-t-k0-47key.xml', 'mt-MT', xkb=('mt', 'us')))
    out.append(compare('French (fr.xml, AFNOR)', 'fr.xml', 'fr-FR'))
    out.append(compare('Portuguese, Brazil (pt-t-k0-abnt2.xml)', 'pt-t-k0-abnt2.xml', 'pt-BR'))
    p = os.path.join(HERE, '..', 'data', 'os_compare.md')
    open(p, 'w').write('\n'.join(out))
    print('wrote', os.path.normpath(p))


if __name__ == '__main__':
    main()
