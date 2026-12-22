"""Mock: dead-key legends with a larger accent (investigation prototype, not firmware).

Start from the host's firmware-exact key render (PolyKybdHost/tools/oled_preview.py,
channels mode), remove the base legend's ink, and draw the same accent again,
rasterized by FreeType directly at a larger pixel size from Noto Sans (no scaling of a
bitmap). The Shift preview is moved right when the bigger base would touch it, as the
firmware's planner does (preview x >= base ink max + 2). The AltGr hint is unchanged.
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HOST = '/home/user/PolyKybdHost'
sys.path.insert(0, os.path.join(HOST, 'tools'))
sys.path.insert(0, HOST)
import oled_preview as op  # noqa: E402

op.OVERSHOOT = 0
S = os.environ.get('OUT', '/tmp')  # where the preview PNGs go
FONT = f'{S}/fontdl/NotoSans-Regular.ttf'
W, H = op.OLED_W, op.OLED_H


def load(qmk):
    pk = os.path.join(qmk, 'keyboards/polykybd')
    named = op.load_named_glyphs(os.path.join(pk, 'lang/named_glyphs.h'))
    return op.Lang(os.path.join(pk, 'lang'), named), op.load_renderer(op.font_dir(pk))


WEIGHT = 400


def accent_bitmap(ch, px):
    """1-bit ink of `ch` rasterized at `px` pixels per em, cropped to its ink box."""
    f = ImageFont.truetype(FONT, px)
    f.set_variation_by_axes([WEIGHT, 100])
    img = Image.new('1', (px * 2, px * 2), 0)
    ImageDraw.Draw(img).text((px // 2, px // 2), ch, fill=1, font=f)
    box = img.getbbox()
    return img.crop(box) if box else None


def mock(L, R, lang, kc, ch, px, weight=400):
    global WEIGHT
    WEIGHT = weight
    rgb = op.render_key(L, R, lang, kc, False, False, channels=True)
    p = rgb.load()
    base = [(x, y) for y in range(H) for x in range(W) if p[x, y][1]]
    out = Image.new('L', (W, H), 0)
    o = out.load()
    if px is None or not base:
        for y in range(H):
            for x in range(W):
                if any(p[x, y]):
                    o[x, y] = 255
        return out, None
    x0 = min(x for x, _ in base)
    if isinstance(px, str):                   # 'fitN': the em size whose ink's longer side is N px
        n = int(px[3:])
        px = next(e for e in range(20, 200) if max(accent_bitmap(ch, e).size) >= n)
        if ch == '˙':
            px = min(px, 60)               # a dot sized to 14 px is a blob
    bmp = accent_bitmap(ch, px)
    bw, bh = bmp.size
    top = max(1, (24 - bh) // 2)              # centred in the base legend band (rows 0..23)
    new_max = x0 + bw - 1
    blue = [(x, y) for y in range(H) for x in range(W) if p[x, y][2]]
    dx = 0
    if blue and min(x for x, _ in blue) < new_max + 2:
        dx = new_max + 2 - min(x for x, _ in blue)
    for y in range(H):
        for x in range(W):
            r, g, b = p[x, y]
            if r:
                o[x, y] = 255
    for x, y in blue:
        if 0 <= x + dx < W:
            o[x + dx, y] = 255
    bp = bmp.load()
    for yy in range(bh):
        for xx in range(bw):
            if bp[xx, yy] and 0 <= x0 + xx < W and 0 <= top + yy < H:
                o[x0 + xx, top + yy] = 255
    clipped = blue and max(x for x, _ in blue) + dx >= W
    return out, (bw, bh, dx, bool(clipped), px)


def main():
    cur = load('/home/user/qmk_firmware')
    prop = load(f'{S}/fwcopy')
    keys = [  # (tables, lang, key, accent of the base legend, reference letter key of the same row)
        (cur, 'cs-CZ', 'KC_EQUAL', '´', ('cs-CZ', 'KC_9')), (cur, 'cs-CZ', 'KC_BACKSLASH', '¨', ('de-DE', 'KC_QUOTE')),
        (cur, 'sk-SK', 'KC_EQUAL', '´', ('sk-SK', 'KC_8')), (prop, 'is-IS', 'KC_GRAVE', '°', ('da-DK', 'KC_LBRC')),
        (cur, 'de-DE', 'KC_GRAVE', '^', ('de-DE', 'KC_A')), (cur, 'de-DE', 'KC_EQUAL', '´', ('de-DE', 'KC_SEMICOLON')),
        (cur, 'fr-FR', 'KC_LBRC', '^', ('fr-FR', 'KC_2')), (cur, 'pt-BR', 'KC_LBRC', '´', ('pt-BR', 'KC_SEMICOLON')),
        (cur, 'pt-BR', 'KC_QUOTE', '~', ('es-ES', 'KC_SEMICOLON')),
    ]
    sizes = [(None, 400), ('fit14', 400), ('fit14', 300), ('fit14', 200)]
    names = ['letter (today)', 'A  today', 'B  14 px, weight 400', 'C  14 px, weight 300', 'D  14 px, weight 200']
    sc, pad, lab = 4, 14, 150
    sheet = Image.new('RGB', (lab + (len(sizes) + 1) * (W * sc + pad), 40 + len(keys) * (H * sc + pad)), (40, 40, 40))
    d = ImageDraw.Draw(sheet)
    try:
        f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 16)
    except OSError:
        f = ImageFont.load_default()
    for j, n in enumerate(names):
        d.text((lab + j * (W * sc + pad), 10), n, fill='white', font=f)
    for i, ((L, R), lang, kc, ch, (rl, rk)) in enumerate(keys):
        y = 40 + i * (H * sc + pad)
        d.text((8, y + 60), f'{lang}\n{kc[3:]}', fill='white', font=f)
        ref, _ = mock(*cur, rl, rk, None, None)
        sheet.paste(op.oled_to_rgb(ref, sc), (lab, y))
        d.text((lab + 4, y + H * sc - 20), f'{rl} {rk[3:]}', fill=(120, 200, 255), font=f)
        for j0, (px, wt) in enumerate(sizes):
            j = j0 + 1
            img, info = mock(L, R, lang, kc, ch, px, wt)
            sheet.paste(op.oled_to_rgb(img, sc), (lab + j * (W * sc + pad), y))
            if info:
                print(f'{lang} {kc} {px} (em {info[4]}px): accent ink {info[0]}x{info[1]} px, '
                      f'shift preview moved {info[2]} px, clipped={info[3]}')
    out = f'{S}/accent_weights_keys.png'
    sheet.save(out)
    print('wrote', out)


if __name__ == '__main__':
    main()
