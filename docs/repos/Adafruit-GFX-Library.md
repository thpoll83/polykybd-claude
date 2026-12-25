# Rules for Adafruit-GFX-Library (fontconvert)

Paths in backticks are relative to the `Adafruit-GFX-Library` checkout
(`/home/user/Adafruit-GFX-Library`). Links are relative to this file.

The Adafruit GFX library fork used by the PolyKybd firmware, plus `fontconvert/`, the C
tool that turns TTF/OTF fonts into the GFX `.h` headers the firmware compiles.

Default branch: `master`.
Build, install, usage and the full option reference (`-w -H -p -o -F -O -Y -N -I -E`,
the renderer's architecture, the output format):
[`fontconvert/README.md`](../../../Adafruit-GFX-Library/fontconvert/README.md).

## Building fontconvert

CMake, linking FreeType 2.13.3 and HarfBuzz 2.6.7 built as static libs through
`ExternalProject` (`freetype-hb/CMakeLists.txt`):

```bash
cd fontconvert && mkdir -p cmake-build-debug && cd cmake-build-debug
cmake .. && cmake --build . && cmake --install .   # -> ~/.local/bin/fontconvert
```

- **This pinned build is the one that reproduces the firmware's committed headers byte
  for byte.** Use it to regenerate them.
- **In the web session the primary download hosts return 403** (savannah, freedesktop).
  `freetype-hb/CMakeLists.txt` lists fallback URLs that work: SourceForge/GitHub for
  FreeType, the GitHub *release* tarball for HarfBuzz (the source archive lacks
  `configure`). Don't conclude the toolchain is unavailable after one 403.
- **FreeType is built with `-DFT_DISABLE_BZIP2=TRUE -DFT_DISABLE_BROTLI=TRUE`**, or it
  picks up the distro headers and the link fails.
- **Fast path, not byte-reproducible**: build against distro libs (FreeType 2.13.2,
  HarfBuzz 8.3.0), which render a few glyphs ~1 px differently:
  ```bash
  sudo apt-get install -y libfreetype-dev libharfbuzz-dev
  cd fontconvert/src && gcc -O2 -I. $(pkg-config --cflags freetype2 harfbuzz) \
      cli.c dither.c font_render.c fontconvert.c \
      $(pkg-config --libs freetype2 harfbuzz) -lm -o /tmp/fontconvert
  ```
- **To check that a test fails on old code, compile the old commit against the libraries
  of a finished pinned build.** It takes about 3 s, a new pinned build takes minutes. From the
  repo root:
  ```bash
  I=$PWD/fontconvert/cmake-build-debug/freetype-hb/ep/Install
  OLD=$(mktemp -d) && git archive <sha> fontconvert/src gfxfont.h | tar x -C "$OLD"
  mkdir "$OLD/fontconvert/cmake-build-debug" && cp -r fontconvert/tests "$OLD/fontconvert/"
  (cd "$OLD/fontconvert/src" && gcc -O2 -I"$I/freetype_with_harfbuzz/include/freetype2" \
      -I"$I/harfbuzz/include/harfbuzz" fontconvert.c cli.c dither.c font_render.c \
      "$I/freetype_with_harfbuzz/lib/libfreetype.a" "$I/harfbuzz/lib/libharfbuzz.a" \
      -lpng -lz -lm -o ../cmake-build-debug/fontconvert)
  cd "$OLD/fontconvert/tests" && pytest -v -k <test>
  ```
- ⚠️ **Keep the `.gitignore` entry a glob (`fontconvert/cmake-build-*/`).** It once
  listed one name, and `cmake-build-pinned/` was committed by accident: 5,224 files,
  11 MB of FreeType and HarfBuzz sources, found only because a scanner flagged an
  `eval()` inside it. `git rm -r --cached` untracks without deleting.

## Rules that are easy to get wrong

- ⚠️ **The bitmap is column-native (SSD1306 page layout), not Adafruit's row-major.**
  `byte = bitmapOffset + x*cb + (y>>3)`, bit `1 << (y & 7)`, LSB at the top. The
  pipeline works row-major internally and `emit_buf_col()` transposes at the one emit
  point.
- ⚠️ **Use `-Hauto` for small 1-bit text** (below ~20 px em). NotoSans ships no hinting
  bytecode and FreeType won't fall back to its autohinter, so `native` (the default)
  renders ungridfitted. This was the status-OLED "numbers look strange" report.
- **`-p<N>` sets the em in pixels.** `-s` points at 141 DPI cannot reach odd ppem.
  Measure cap-height and string widths against the previous header before adopting a
  size.
- ⚠️ **`-o` ADDS its offset since 2026-08-20; before that it subtracted.** An older
  binary silently emits the wrong range.
- ⚠️ **A fontconvert built before #21 (2026-12-20) wraps glyph offsets at 65536.** The
  flags font is above that, so `gen-lang-fonts.sh` stops in `regional_flags.py` `paint()`
  with `ValueError: min() iterable argument is empty`. Rebuild from `master`. A tool from
  #22 or later prints `Info: glyph bitmap offsets go above 65535` for such a font.
- **`GFXglyph.bitmapOffset` in `gfxfont.h` is `uint32_t`, on purpose.** Upstream has
  `uint16_t`. #21 changed it for font pack ABI 4 and made `drawChar` read 32 bits, and the
  maintainer kept it on 2026-12-25 (#22). Keep it in a merge from upstream.
- **Colour (BGRA) glyphs composite over black** (`gray = a*lum`), so a dark emoji needs
  `-N` to read.
- **Variable fonts render their default instance** (often Thin) unless `-w<N>` pins
  `wght`.

## Tests

```bash
pip install pypng pytest     # pypng only, no Pillow
cd fontconvert/tests && pytest -v
python visualize_font.py path/to/Font.h --out-dir out/   # contact sheet of every glyph
```

- ⚠️ **Read the skip count, not the pass count.** With the pinned build, a
  `qmk_firmware` checkout next to this repo and the emoji font, no test skips
  (358 passed on 2026-12-25). Without the checkout, the firmware, emoji and flag tests
  skip. Without `NotoColorEmoji-Regular.ttf`, the emoji and flag tests skip: download it
  from the URL in `../qmk_firmware/keyboards/polykybd/fonts/noto-fonts.yaml` to its `dest`.
- `test_firmware_paths_exist` fails when the firmware moves its fonts. Then update the
  paths at the top of `test_gfx_fonts.py` and `_DEFAULT_SCAN_DIR` in `visualize_font.py`.

## CI

- ⚠️ **`build` is red on every push to `master`, also when the change is good.** Its
  `doxygen` step pushes the docs to `gh-pages`, and this repo has no `GH_REPO_TOKEN` secret
  (exit 128 after `Git pushing`; aa93230, 3c9a6b5 and 19fe005, 2026-12). Before #21 the
  `clang` step failed first. PR runs push no docs and can be green. Read the name of the
  failed step: a failure in any other step is real.
- ⚠️ **CI does not run the fontconvert tests.** It builds the Arduino library only. Run
  them with the pinned build and write the result in the PR body.

## The firmware side

The firmware drives generation from `../qmk_firmware/keyboards/polykybd/fonts/fonts.yaml`
with `generate_fonts.py` (`--check` flags stale headers); `fontconvert` itself reads no
config. Output goes to `keyboards/polykybd/fonts/generated/`, composed by
`gfx_used_fonts.h` (`RESIDENT_FONTS[]`). Details: the qmk `fonts/README.md` and [`qmk_firmware.md`](qmk_firmware.md) → *Fonts*.
