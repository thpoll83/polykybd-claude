# KiCad scripting in the web session

How to install and script KiCad 9 in the cloud container, and what goes wrong.
Learned on the rig board (`polykybd-ctnd/hardware/rig-hat/`), which is generated in
full by `pcbnew` scripts and routed by KiCadRoutingTools.
Rendering a board for review: the `render-kicad-board` skill.

## Install

- KiCad 9 is not preinstalled. Install it from the `ppa:kicad/kicad-9.0-releases` PPA.
  Remove a KiCad 8 PPA first. The PPA's `kicad` needs an older `occt-misc`:
  `apt-get install -y --allow-downgrades occt-misc=7.6.3+dfsg1-7.1build1`, then
  `apt-get install -y kicad`. `import pcbnew` then works in the system `python3`.
- ⚠️ **The footprint and symbol libraries stay at 8.0.9** (Ubuntu packages
  `kicad-footprints` and `kicad-symbols`) while the application is 9.0.9. They differ
  in places: `SolderWire-0.5sqmm_1x03_P4.6mm_D0.9mm_OD2.1mm` has 1.1 mm drills in 8.0.9
  and 1.15 mm in 9.0.9 (CodeRabbit found this on PR #194). A generated board is only
  reproducible with the same libraries: name them in the project's README
  (`dpkg -l | grep kicad`).
- 3D models are not installed. Download the `.wrl` files a render needs from
  `https://gitlab.com/kicad/libraries/kicad-packages3D/-/raw/9.0.0/<lib>.3dshapes/<name>.wrl`
  to `<folder>/<lib>.3dshapes/<name>.wrl` (keep the library folder: the board names it)
  and point `KICAD8_3DMODEL_DIR` and `KICAD9_3DMODEL_DIR` at `<folder>`. A
  missing model is downloaded as an HTML error page of under 2.6 kB; delete those.
- Shapely 2 (`python3-shapely`, 2.0 on Ubuntu 24.04) works with KiCad's Python.
  Shapely 1.8 does not: its `STRtree.query()` returns geometries, not indices.

## pcbnew

- ⚠️ **Delete board items with `board.Delete(item)`, not `board.Remove(item)`.** `Remove`
  leaves the track list corrupt; the next `GetTracks()` returns `SwigPyObject` entries.
- ⚠️ **Keep every board you load referenced until the script ends.** A second scratch
  board loaded with `LoadBoard` and freed when its function returned made a later
  `SaveBoard` of the main board segfault, every time. Load scratch boards once, keep
  them in a module-level list.
- **`SaveBoard` returns `False` on a write error**; it does not raise. Check it.
- **There is no font binding** (`pcbnew.FONT` does not exist). For text in an outline
  font: save a scratch board with the texts, add `(face "<font>") (bold yes)` to each
  `(font` block in the file, load it back, then `TransformTextToPolySet`, `Simplify`,
  `Fracture` (holes joined to the outline, as `gr_poly` has one contour) and add one
  filled `PCB_SHAPE` per outline. The board file then needs no font.
- `board.GetDrawings()` is not in insertion order. Find a text by its position.
- ⚠️ **Edits to `footprint.Models()` entries do not persist** when the board is saved
  (the list returns copies). To swap a 3D model in a render copy, edit the
  `(model "...")` lines in the file text.
- The zone filler needs a board loaded from disk with connectivity: `LoadBoard`,
  `BuildConnectivity()`, `ZONE_FILLER(b).Fill(b.Zones())`, `SaveBoard`. It crashes on a
  board built in memory.
- `SaveBoard` rewrites the `.kicad_pro` next to the board and drops custom rules and net
  classes. Write them back after every save.

## kicad-cli

- ⚠️ **`kicad-cli pcb drc` reads the net classes and constraints from the `.kicad_pro`
  with the board's name next to it, and custom rules from the `.kicad_dru` of the same
  name.** Copy both with a board. Without the `.kicad_pro`, DRC uses KiCad's defaults
  (0.2 mm clearance): a copy of the rig board gave 499 false clearance violations.
  Without the `.kicad_dru`, the custom rules are not checked.
- ⚠️ **DRC has no check for an out-of-date zone fill.** An unfilled plane shows up as
  unconnected items and dangling vias (148 and 131 on the rig board), not as a zone
  message.
- `--exit-code-violations` makes `sch erc` and `pcb drc` exit non-zero on a finding;
  use it in scripts and fail-fast command blocks.
- ⚠️ **`kicad-cli sch export netlist` joins a wire end to the middle of another wire
  only at one junction.** A row line with eight stubs ending on it connected two of
  them. Split every wire at each same-net point that lies on it, so all connections
  are end to end; keep the junction dots for display.
- A schematic generator should export the netlist after writing and compare every pin
  with the net it meant to give it: on the rig board this caught 237 wrong pins in one
  layout change before anything else did.

## KiCadRoutingTools

`drandyhaas/KiCadRoutingTools` 0.24.2 (commit be713c5) routed the rig board's 86 nets
in about 8 minutes. `python3 build_router.py` builds its Rust router.

- Invocation from the tool's folder: `python3 py_router/route.py in.kicad_pcb
  out.kicad_pcb --nets "*" "!GND" --layers F.Cu In2.Cu B.Cu --track-width 0.2
  --clearance 0.15 --via-size 0.6 --via-drill 0.3 --escalation off --fab-tier standard
  --max-ripup 6 --max-iterations 600000`, with the project file copied next to both
  boards. `--escalation off` stops it from lowering the rules.
- ⚠️ **It rips up existing copper** unless the copper is locked and
  `KICAD_RIP_PREEXISTING=0` is set. Lock everything a generator drew.
- ⚠️ **It reads board graphics.** Adding silkscreen frames changed its result from
  86/86 to 84/85 routed. Route a copy without the board-level silkscreen shapes and
  copy them back afterwards.
- ⚠️ **Its log contains "FAILED" on runs that routed every net** (per-net retries).
  Check its summary lines instead: `Single-ended: X/Y routed` and `Multi-point: X/Y
  pads connected` must have X = Y. Also check the exit code.
- Its tracks need cleanup: trim dangling ends, then straighten chains of segments to
  horizontal, vertical and 45 deg. The rig board's `route_board.py` does both
  (`trim_dangling`, `pull_tight`) and stays deterministic: two runs give the same file.
- Do not use Freerouting for a board of this size: 1.9 is single-threaded and too
  slow, 2.1 ignored `-mp` and stalled at about 300 open connections.
