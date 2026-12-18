# Display artwork: size-aware rasterization

Maintainer's rule, 2026-12-17. It applies to every 1-bit image a PolyKybd display shows:
resident glyphs in `gfx_icons.h`, hint icons, program marks, overlay PNGs, status-OLED
art, and logo bitmaps sent to third parties for review.

## The rule

Draw the image for its target pixel grid. Do not scale a large render down and
threshold it as the final output.

A box-filter downscale plus a threshold decides each pixel by coverage alone. At
10 px or less this gives strokes of 1 px next to strokes of 2 px, merges small gaps, and
leaves single-pixel spurs. The COSMIC wordmark at 72x10 is an example: the downscaled
version had a 1 px M next to a 2 px C, and the O's bottom gap closed.

## Steps

1. **Fix the target size first.** A key display is 72x40 pixels. Decide the box the
   image fills (for example 72x9 for a wide wordmark, 24x30 for a symbol) before you
   draw anything.
2. **Measure the source.** Render the vector source large (Chromium via Playwright
   reads SVG). From it, read the letter or part positions, the gaps and the stroke
   width as fractions of the height. Scale those numbers to the target size.
3. **Choose one stroke width in whole pixels** and use it for every stroke of the image.
   At 9 to 12 px of height this is usually 2 px.
4. **Put every edge on a pixel boundary.** Round each part's position and width to whole
   pixels, then distribute the rounding error over the gaps, not over the strokes.
5. **Draw the pixels explicitly**: as rows of `#` and `.` in a script, or as a shape
   computed per row. For a diagonal, fill every pixel the stroke crosses: on a shallow
   diagonal that is more than the stroke width in a row, or the rows do not touch. Round
   corners by removing corner pixels, never by making a stroke thinner.
6. **Keep the shape.** Grid-fitting moves edges by less than one pixel. It does not
   change letterforms or proportions. This matters for logos: a trademark owner reads a
   changed shape as a modified logo.
7. **Check at 8x with a pixel grid**, next to the source. Check that:
   - every stroke has the same width;
   - no gap of the source is closed and no new gap appears;
   - no single pixel sticks out of a stroke;
   - the image is centered in its box (for `gfx_icons.h`: xOff = (72 - w) / 2,
     yOff = (40 - h) / 2 - 23).
8. **Keep the pixel drawing as the source.** The block comment above a `gfx_icons.h`
   glyph holds the `#`/`.` art. Decode the bytes back and compare them with that art.
   A glyph that a generator writes, such as the MIDI block from
   `dev/tools/midi_glyphs.py`, has the generator as its source: change the generator,
   never the header.

A large render with a threshold is still useful as a reference for step 2, and as a
first draft to correct by hand. It is never the shipped bitmap.
