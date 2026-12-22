# Proposal: larger dead-key accents on the keycaps

Status: proposal, 2026-12-21. Variant C was chosen by the maintainer from the preview
`accent_weights_keys.png`: every accent sized so its longer side is 14 px, Noto Sans at
weight 300.

## Problem

A key whose legend is only an accent (most dead keys: `´ ` ¨ ˇ ˘ ˝ ˛ ¸ ° ^ ~`) draws
that accent from the 27 px latin face. A spacing accent fills a small part of the em,
so `´`, `¨` and `ˇ` are 3 to 5 px on the 72×40 panel. The letters on the same board are
about 20 px tall with a 3 px stroke.

## What changes

1. **New glyphs.** About 12 accents, rasterized from Noto Sans (the same source as the
   latin face) at weight 300. Each accent's em size is chosen so the longer side of
   its ink is 14 px. Only `˙` is capped, at a 60 px em: sized to 14 px it would become a
   13×14 blob. (A cap for all accents also shrank `´` to 11×10 px in the first board render.)
   Candidate set: `´ ` ¨ ˇ ˘ ˝ ˛ ¸ ˙ ° ^ ~`. Each glyph is stored at its position on
   the panel: centred in the base legend band (rows 0 to 23), left edge at the base
   legend's x.
2. **Where they live.** In the resident `IconsFont` (U+1000xx, after the last icon),
   between BEGIN/END markers written by a new generator, `dev/tools/accent_glyphs.py`.
   This uses the same pattern as `dev/tools/midi_glyphs.py`:
   - The glyphs are generated from a font file, not drawn by hand, so they can be
     regenerated.
   - `--check` exits 1 when the header is out of date.
   - Only `IconsFont.last` moves. No font-pack index shifts and no bundle is
     reshipped. A new resident font would shift every pack index.
   - A macro per glyph is added to `lang/named_glyphs.h` (for example `DK_ACUTE`,
     `DK_DIAERESIS`, `DK_CARON`) and to `lang/lut/named_glyphs.yaml`.
3. **Which cells use them.** The `key_lut` cells name the new glyphs explicitly, for
   example `KC_EQUAL: [DK_ACUTE, DK_CARON, …]` in cs-CZ. The data says which keys are
   dead keys, and a reviewer sees each change.
   - A helper script lists the candidate cells per language. A cell is a candidate
     when its legend is a single spacing accent and the key is a dead key in xkb
     (`dead_*` keysym) or in the CLDR release-42 Windows file (a transform starts
     with that character).
   - Cells for keys that type the plain character, such as `~` and `^` on en-US,
     stay as they are.
4. **Size setting.** `glyph_size_remap()` only relocates latin codepoints, so a cell
   holding only a `DK_*` glyph keeps its size at every glyph-size setting (cmd 34).
   The accent is already larger than the small face.
5. **Previews.** `PolyKybdHost/tools/oled_preview.py` and the keycap tuner read
   `gfx_icons.h` and `named_glyphs.h`, so they draw the new glyphs with no code
   change. No new display-list op is needed, so the rule that a new op needs three
   code paths (draw, measure, host preview) does not apply.

## Cost

- Flash: about 12 glyphs × (14×14 px bitmap, about 28 B, plus a 7 B metric) ≈ 0.5 KB,
  resident. This is an estimate, not a link map; measure with `firmware-size-diff`.
- No protocol change and no EEPROM.
- Host: the preview data (`polyhost/res/preview/*.json`) follows after the firmware
  release.

## Open points for the maintainer

1. **Reproducibility.** `--check` needs the Noto Sans variable TTF and a FreeType
   version that renders the same bitmaps. The font is pinned in `noto-fonts.yaml`.
   The FreeType version must match the pinned toolchain in `fonts/README.md`, or CI
   must not run `--check` for this block.
2. **C makes `^` and `~` thinner than today** (1 to 2 px against 2 px). This is the
   chosen variant. Alternatively, keep today's `^ ~ °` and use C only for
   `´ ` ¨ ˇ ˘ ˝ ˛ ¸ ˙`.
3. **Size of `˙`.** The 60 px em cap is a first guess. The preview had no base-layer
   key with `˙`.
4. **Dead-key list per language.** Generate the candidate list once, then review it:
   about 120 `´`, 97 `¨` and 71 `°` single-glyph cells exist across 241 layouts.
   Not all of them are dead keys.
5. **Optional dead-key mark.** Still open. This proposal does not need it.

## Evidence

- Preview with reference letters: `accent_weights_keys.png` (not kept); generator
  `proto/accent_mock.py`.
- Accent sizes per weight: `accent_weights.png`.
- The mock uses Pillow's hinting and places the accent itself. The real glyphs from
  the generator can differ by a pixel.
