"""Full-board preview of variant C (dead-key accents at 14 px, Noto Sans weight 300).

Runs the render-layer-board skill's render_layer.main() unchanged and, just before the
board is drawn, replaces the OLED of each base-layer dead key with the accent mock from
accent_mock.py. Which keys are dead keys comes from xkb (`dead_*` on the base level).

    .venv/bin/python board_accents.py <lang> <xkb layout> <out.png>
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, '/home/user/polykybd-claude/.claude/skills/render-layer-board')
import accent_mock as am  # noqa: E402
import render_layer as rl  # noqa: E402

XKB2KC = {'TLDE': 'KC_GRAVE', 'AE11': 'KC_MINUS', 'AE12': 'KC_EQUAL', 'AD11': 'KC_LBRC',
          'AD12': 'KC_RBRC', 'AC10': 'KC_SEMICOLON', 'AC11': 'KC_QUOTE', 'BKSL': 'KC_BACKSLASH',
          'LSGT': 'KC_NONUS_BACKSLASH', 'AB08': 'KC_COMMA', 'AB09': 'KC_DOT', 'AB10': 'KC_SLASH'}
TOKEN2KC = {'KC_BSLS': 'KC_BACKSLASH', 'KC_SCLN': 'KC_SEMICOLON', 'KC_QUOT': 'KC_QUOTE',
            'KC_GRV': 'KC_GRAVE', 'KC_EQL': 'KC_EQUAL', 'KC_MINS': 'KC_MINUS'}
DEAD2CHAR = {'dead_acute': '´', 'dead_grave': '`', 'dead_diaeresis': '¨', 'dead_caron': 'ˇ',
             'dead_breve': '˘', 'dead_doubleacute': '˝', 'dead_ogonek': '˛', 'dead_cedilla': '¸',
             'dead_abovedot': '˙', 'dead_abovering': '°', 'dead_circumflex': '^', 'dead_tilde': '~'}


def base_dead_keys(layout):
    with tempfile.TemporaryDirectory() as t:
        src = os.path.join(t, 'k.xkb')
        open(src, 'w').write('xkb_keymap { xkb_keycodes { include "evdev" }; xkb_types { include "complete" }; '
                             'xkb_compat { include "complete" }; xkb_symbols { include "pc+%s" }; };' % layout)
        out = subprocess.run(['xkbcomp', '-xkb', src, '-'], capture_output=True, text=True).stdout
    found = {}
    for k, sym in re.findall(r'key <(\w+)>\s*\{[^}]*?symbols\[Group1\]=\s*\[\s*(\w+)', out):
        if k in XKB2KC and sym in DEAD2CHAR:
            found[XKB2KC[k]] = DEAD2CHAR[sym]
    return found


def main():
    lang, layout, out = sys.argv[1:4]
    dead = base_dead_keys(layout)
    print(f'{lang} ({layout}) base dead keys: {dead}')
    L, R = am.load('/home/user/qmk_firmware')
    pk = '/home/user/qmk_firmware/keyboards/polykybd'
    toks = rl.layer_tokens(os.path.join(pk, 'split72/keymaps/default/keymap.c'), '_L0')
    mats = rl.ld.parse_layout_matrix(os.path.join(pk, 'split72/keyboard.json'))
    pos = {TOKEN2KC.get(t, t): mp for mp, t in zip(mats, toks)}
    orig = rl.ld.LangBoard.render_frame

    def patched(self, frame, *a, **kw):
        for kc, ch in dead.items():
            mp = pos.get(kc)
            if mp is None or mp not in frame:
                print(f'  {kc}: not on _L0')
                continue
            img, info = am.mock(L, R, lang, kc, ch, 'fit14', 300)
            frame[mp]._oled = img
            print(f'  {kc} ({mp}) {ch}: accent ink {info[0]}x{info[1]} px')
        return orig(self, frame, *a, **kw)

    rl.ld.LangBoard.render_frame = patched
    sys.argv = ['render_layer', '--layer', '_L0', '--lang', lang, '--scale', '1.0', '--out', out]
    rl.main()


if __name__ == '__main__':
    main()
