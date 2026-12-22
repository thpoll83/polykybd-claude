# CLDR Keyboard 3.0 investigation (2026-12)

Can PolyKybd use CLDR Keyboard 3.0 layouts, and how do user languages type layouts that
no OS has?

- [`findings.md`](findings.md): the result, one paragraph per task, effort per path,
  questions for SIL and the maintainer.
- [`PLAN.md`](PLAN.md): what is done, the next steps (output slots), how to rebuild the
  data in a new container.
- [`proposals/output-slots.md`](proposals/output-slots.md): the design for user
  languages that type (Unicode mode or an installed OS layout), with all decisions.
- [`proposals/dead-key-accents.md`](proposals/dead-key-accents.md): the dead-key legends
  (shipped in qmk_firmware #555 and #558).
- `data/`: measurements; `proto/`: the scripts that made them (prototypes, not tools).
