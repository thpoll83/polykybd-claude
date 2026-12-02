---
name: render-kicad-board
description: Render a KiCad board for review, as pictures you can look at and send to the user. Layer pictures (copper, silkscreen, mask, any layer set, optionally cropped) through kicad-cli SVG and headless Chromium, and 3D views (top, front, side, back, bottom) through kicad-cli pcb render, with hand-soldered DNP connectors shown, stand-in 3D models swapped in where the library has none, and missing models downloaded. Use when asked to "do a 3D render", "render from a few angles", "show me the silkscreen / the other layers / that corner", "a part is missing in 3D", or after changing a generated board (polykybd-ctnd hardware/rig-hat, the PolyKybd boards) to check placement, labels and artwork before committing. NOT for the keymap or keycap pictures (render-layer-board, keycap-layout-preview) and NOT for DRC (run kicad-cli pcb drc).
---

# Render a KiCad board for review

`render_kicad.py` beside this file does both kinds of picture. It needs KiCad 9
(`pcbnew` and `kicad-cli`; install: [`docs/kicad-scripting.md`](../../../docs/kicad-scripting.md)
→ *Install*), Playwright's Chromium (preinstalled in the web session) and Pillow.

## Layer pictures

```bash
R=/home/user/polykybd-claude/.claude/skills/render-kicad-board/render_kicad.py
S=<scratchpad>
python3 $R layers board.kicad_pcb $S/top.png                       # F.Cu, F.SilkS, F.Mask, Edge.Cuts
python3 $R layers board.kicad_pcb $S/silk.png --layers F.SilkS,F.Mask,Edge.Cuts
python3 $R layers board.kicad_pcb $S/in2.png --layers In2.Cu,F.SilkS,Edge.Cuts
python3 $R layers board.kicad_pcb $S/corner.png --crop 0.5,0.6,1,1  # bottom-right quarter
```

The picture covers the board area; `--crop` takes fractions of it (x0,y0,x1,y1).
1730 px wide is 20 px/mm for an 86.5 mm board. Look at the PNG with the Read tool,
then send it with `SendUserFile` (`display: "render"`).

## 3D views

```bash
python3 $R 3d board.kicad_pcb $S/views --models $S/models3d \
  --subst SOP-16_4.55x10.3mm_P1.27mm.wrl=SOP-16_4.4x10.4mm_P1.27mm.wrl \
  --subst "DHVQFN-16-1EP_2.5x3.5mm_P0.5mm_EP1x2mm.wrl=QFN-16-1EP_3x3mm_P0.5mm_EP1.7x1.7mm.wrl@0.833,1.167"
```

- Renders a **copy**: every DNP part is fitted, so the hand-soldered headers and the
  GPIO socket show. The board file is not changed.
- `--subst OLD=NEW[@SX,SY]` swaps a model file name in the copy's text and can scale
  the stand-in to the real body. The two above are the rig board's: KiCad 9.0.0 has no
  model for `SOP-16_4.55x10.3mm` (the optocouplers) or for the 74HC595's DHVQFN-16.
- Missing `.wrl` files are downloaded from kicad-packages3D 9.0.0 into `--models`
  (keep that folder between runs). A footprint with no model there (for example the
  `Connector_Wire` solder pads) prints "no model" and renders as bare pads.
- Default views: `top,front,side,back,bottom` at 1800x1900, rendered in parallel
  (about one minute). `--views top,front --size 900x950` for a quick check.
- Read the pictures before sending them. A part with only pads and no body means its
  model is missing: add a `--subst` or accept it, and say which in the reply.

## Output to the user

Send the views as files, with one caption that names what changed since the last
render and any part that renders without a body (and why).

## Pitfalls

- ⚠️ **Do not edit `footprint.Models()` with pcbnew to swap a model**: the change is
  not written on save. The script edits the file text instead.
- ⚠️ **A downloaded model of under 2.6 kB is an error page**, not a model. The script
  drops those; a model folder filled by hand may still have them (`find -size -2600c`).
- ⚠️ **Render a board after it is complete.** A board between generation and routing
  shows no tracks; for a generated board render the committed file, not the build
  intermediate.
- `kicad-cli pcb render` needs the `.kicad_pro` beside the board for its layer colours;
  the script copies it.
- A Chromium screenshot of an SVG needs an HTML page around it (`<img src=...>`); the
  SVG on its own renders blank.
