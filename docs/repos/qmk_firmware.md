# Rules for qmk_firmware (PolyKybd firmware)

Paths in backticks are relative to the `qmk_firmware` checkout
(`/home/user/qmk_firmware`). Links are relative to this file.

QMK fork. Our code is `keyboards/polykybd/` (split72, split42) and
`modules/polykybd/`. Everything else is upstream QMK.

Folders: the sources are grouped in `keys_com/` (key handling and legends, compiled for
every variant), `lib/` (`system/`, `split_link/`, `hid/`, `fw_update/`, `display/`,
`drivers/`, `peripherals/`, `chibios_overrides/`), `features/` (`anim/`, `modes/`,
`emoji/`, `hints/`), `dev/` (`tools/`, `scripts/`, `diag/`, `profiling/`) and `base/` (code
the unit tests link). `ld/` stays at the root because QMK looks for linker scripts only
there. Includes use the path from the keyboard root (`"lib/system/state.h"`). The
keyboard [`readme.md`](../../../qmk_firmware/keyboards/polykybd/readme.md#folder-layout)
describes each folder. Every doc is in `docs/`, listed in
[`docs/README.md`](../../../qmk_firmware/keyboards/polykybd/docs/README.md), which also
records where each file moved.

This file holds
only firmware rules. Each section names the doc with the full detail and history; read
it before changing that subsystem. `.claude/rules/*.md` add warnings when you Read a
matching file.

Find definitions, callers, call chains and stack frames with the code index
([`../code-index.md`](../code-index.md)) before reading source: `pkx.py impact <function>`
lists the functions that reach a function you are about to change, up to `--depth`.

## Building and flashing

`qmk compile -kb polykybd/split72 -km default`. The ARM toolchain installs in the remote
container, so don't claim it is unavailable. Setup, submodule failures, the
`-Wcast-align` guard and the DOOM `-Werror` side effects:
[`docs/build/build-environment.md`](../../../qmk_firmware/keyboards/polykybd/docs/build/build-environment.md).

- ⚠️ **`qmk` is at `/root/.qmk_venv/bin/qmk`, not on `PATH`.**
  `export QMK_HOME=$PWD && export PATH="/root/.qmk_venv/bin:$PATH"`.
- ⚠️ **The root `.gitignore` excludes every Makefile under `keyboards/`**
  (`/keyboards/**/Makefile`). A new one is never committed and nothing warns: add it with
  `git add -f` and check `git ls-files`. The fuzz Makefile was missing from #476, so all
  five fuzz CI jobs failed with "No rule to make target".
- ⚠️ **Never run two `qmk compile` at once.** All flavours share `.build/`, and the
  collision appears as an `undefined reference`.
- **The test deliverable is the `.bin`, not the `.uf2`** (the user flashes over HID),
  with the commit sha in the filename, since every test build reports the same
  `FW_VERSION`. The `deliver-test-firmware` skill does this.
- ⚠️ **A branch-built `.bin` reports a different `FW_VERSION` from CI for the same
  commit.** CI builds the PR merged into its base. Resolve it by diffing, not rebuilding.
- ⚠️ **The DOOM monolith (`POLYKYBD_DOOM=yes`) is the tightest RAM flavour, and local
  gcc 13.2 shows 400–500 B more headroom than CI's gcc 15.2.** The PR job
  "Build release shape" runs the release's `build_pack.sh` and prints the headroom
  (`dev/tools/ram_report.py`). Trust its number, not a local build (v1.9.1 failed 40 B over).
- ⚠️ **CI's gcc 15.2 also rejects code that the local gcc 13.2 builds without a warning.**
  `char codes[][4] = {"enUS", ...}` fails CI with
  `-Werror=unterminated-string-initialization`: a four-character literal leaves no room
  for the NUL (qmk_firmware#473, 2026-11-24). Write one string literal and index it by
  `i * 4`. A green local build does not prove the PR builds; wait for CI.
- **Docker is not usable** in the remote container (no daemon).
- ⚠️ **"It booted" is not evidence a flash was written. Make the artifact identify
  itself.** The handedness banner prints `slot=N/M writer=0xNN` for this reason. When a
  write breaks a boot, redo the same write by another path before debugging what reads it.
- ⚠️ **A hand-built UF2 must declare `payloadSize` 256 on every block.** The bootrom
  drops any other block, the download never completes, and the half sits in BOOTSEL.
  Three releases shipped such stamp UF2s. A round-trip verifier proves
  self-consistency, not conformance. A second single-block UF2 in one BOOTSEL session
  is silently dropped, so power-cycle between them. One brick after the fix remains
  unreproduced, so the release ships no stamp UF2. `POLYKYBD_FORCE_HAND=left|right` is
  the provisioning route that works.
- ⚠️ **`boot: spans ms … 2=…` from firmware built before 2026-10-22 is not a
  measurement**: step 1 and step 2 were read against two different `timer_read32()`
  zeros (`timer_init()` runs between them). A `65535` there is that bug, not 65 s.

The stamp UF2 history and the brick's confounders: `docs/build/build-environment.md` → *Hand-built
UF2s* and `keyboards/polykybd/readme.md` → *The stamp UF2*.

## CI (PR checks)

HIL tiers, paths filters, the inherited upstream lint, reading a job log:
[`docs/build/ci-checks.md`](../../../qmk_firmware/keyboards/polykybd/docs/build/ci-checks.md). `diagnose-hil-failure` classifies a
red rig check; `debug-firmware-on-rig` runs a one-off probe.

- ⚠️ **The default HIL tier skips the deepest checks**: the startup animation, idle +
  Eden, the 450-frame split-link soak, and the reboot power cycle (the only check that
  user state survives power loss). Ask for `TIER_EXTENDED` on anything touching EEPROM,
  the split link, idle/animation paths, or a release: the `hil-extended` label,
  `[hil-extended]` in a commit, or a dispatch. ⚠️ On a PR only the label works: the
  commit marker is read from `head_commit`, which exists on push events only
  (`qmk-test.yml`). A PR whose head commit had the marker ran the default tier
  (qmk#522, 2026-12-17). Adding the label starts its own run.
- ⚠️ **A green HIL run can cover none of your change.** Grep the job log for your test's
  own name and read the `SKIP` lines. #298 merged on a green extended run that skipped
  all four doom tests.
  "overlays back on after a suspend (cmd 24/15)" simulates a suspend over HID and never
  suspends the bus. The only real USB suspend is "USB suspend with Eden on core1", and it
  SKIPs (the run stays green) when the Pi's suspend helper refuses to unbind an interface.
  When the skip comes from an outdated helper, run `sudo bash ./scripts/setup.sh --units-only`
  on the Pi from the `polykybd-ctnd` checkout root (qmk#481, 2026-11-25). An unbind that
  still fails after that needs its own diagnosis.
- **A pushed feature branch with no PR starts no workflow on its own.** The PolyKybd
  workflows run automatically on pull requests and on pushes to `PolyKybd` only; a
  `workflow_dispatch` of `qmk-test.yml` on the branch still works. So a branch can be
  pushed (the stop hook asks for it) while its PR waits, for example for the rig PR whose
  ISO table the HIL run needs (2026-12-21, #544 after ctnd#225). Opening the PR starts
  the workflows whose `paths:` filters match the PR's changes.
- ⚠️ **A rig test from an unmerged `polykybd-ctnd` PR never runs.** CI force-syncs the
  rig to ctnd `main`. Merge the ctnd PR first, then re-run HIL.
- ⚠️ **A HIL job that never starts is not red, and alerts nobody.** An offline rig
  leaves it `queued`. Read `status` before `conclusion`, and don't re-run.
- ⚠️ **GitHub can switch Actions off for this fork, and nothing on a PR says so.** The
  sign is NO run at all (a queued job means the rig). Re-enabling replays nothing.
  `bump-version.yml` has no `workflow_dispatch`, so a missed version increase is a one-line
  `FW_VERSION` PR labelled `bump:none` (#367).
- **`cppcheck` gates and is the only non-LLM reviewer.** A bare `#` line in
  `.cppcheck-suppressions` kills the run before it checks anything. Every suppression
  has a written reason. Run it before a push, with the command in `cppcheck.yml`. ⚠️ Read
  `cppcheck --version` first: CI and the maintainer's environment build 2.23.1 from source
  (it reports itself as 2.23.0), and the Ubuntu 24.04 package is 2.13, which did not report
  the uninitialized variable that failed CI on 2026-12-23. To change the version, change
  `CPPCHECK_COMMIT` in `cppcheck.yml` and the environment's setup script together.
- ⚠️ **Applying N labels in one API call fires N workflow runs.**
- ⚠️ **A `run:` step in a `container:` job with no `shell:` runs as `sh -e {0}`**: no
  pipefail. A failure left of `&&` does not stop the step: put such commands on
  separate lines. In a pipeline only the last command's status counts, also on its own
  line (`false | true` passes). When an earlier pipeline command must fail the step,
  set `shell: bash` (GitHub then runs `bash -eo pipefail`) or split the pipeline
  (qmk#502, run 47622509564).
- ⚠️ **The `qmkfm/qmk_cli` image lists the GitHub CLI apt repository without its
  signing key**, so `apt-get update` exits 100. `code-index.yml` removes that source
  file first (`grep -rl cli.github.com /etc/apt/sources.list.d/ | xargs -r rm -f`).
  Do the same in any other job that runs `apt-get update` in this image.
- ⚠️ **A `check_suite.completed` wake can name a superseded head.** Compare its
  `head_sha` with the PR head.

## Fuzzing

The libFuzzer harnesses, targets, input layouts and crash steps are in
[`dev/fuzz/README.md`](../../../qmk_firmware/keyboards/polykybd/dev/fuzz/README.md). The
`add-fuzz-target` skill adds a target.

- ⚠️ **Run a fuzzer by hand with a scratch corpus folder first:**
  `./build/fuzz_<t> /tmp/c_<t> corpus/<t>`. libFuzzer writes new inputs into the first
  folder, so `corpus/<t>` first fills the committed seeds with SHA-named files (35 of
  them on #480). `make run-<t>` already passes `build/corpus_<t>` first.
- ⚠️ **The workflow's `paths:` must list every header the fuzzed sources include**, from
  `clang -MM` (the Makefile's `HDRS`), not only the sources. J-Bot found five missing on
  #477. `-MMD` cannot generate that list: with several sources in one command it records
  only the last source's headers (CodeRabbit on #476).
- ⚠️ **A harness check that is a bound passes when the function does nothing.** Compare
  against an exact model (the value, the offset, the transition), and prove each check by
  breaking the parser and watching the fuzzer stop on it. J-Bot found seven loose checks
  over two reviews of #480.
- ⚠️ **Only the `report-crash` job has `issues: write`.** The fuzz job builds and runs PR
  code and keeps a read-only token. A crash issue opens only when the `Run the fuzzer`
  step failed, not on an install or build failure.

## Upstream files and security findings

This is a fork of a 30k-commit project, so most of what a scanner flags under `.github/`
or `lib/` is upstream's. Two checks decide it: `diff` the path against upstream's raw
file (identical is conclusive; a difference is not proof we own it, so check
[`docs/build/upstream-patches.md`](../../../qmk_firmware/keyboards/polykybd/docs/build/upstream-patches.md)), and read the triggers
(`workflow_call`-only and `github.repository == 'qmk/qmk_firmware'` gates never run here).
For a workflow, a 404 from upstream means ours, for example `bump-version.yml`,
`cppcheck.yml`, `polykybd-unit-test.yml`, `publish-release.yml` (since #503),
`qmk-test.yml` and `release.yml`.

- ⚠️ **The scanner looked at the inherited file and not at ours.** The one real
  injection in that sweep was in `bump-version.yml`. A report naming an upstream path is
  a prompt to audit the files we own.
- ⚠️ **`.github/copilot-instructions.md` is upstream's and tells CodeRabbit to defer
  `release.yml`, `qmk-test.yml` and `CLAUDE.md` to a QMK Collaborator.** Reply with the
  evidence. Do not delete the file; it would conflict at the next upstream merge.
- ⚠️ **The same file has a PolyKybd section at its top (qmk_firmware#472, 2026-11-23).**
  J-Bot reads the file, and without the section it asks every PR to target `develop`.
  Keep the section when an upstream merge conflicts on the file's first lines.

Full procedure: [`../review-conventions.md`](../review-conventions.md) and the
`verify-security-finding` skill.

## Releases

Firmware tag `PolyKybd-fw-vX.Y.Z`, version `FW_VERSION` in `config.h`. Shared release
rules are in polykybd-claude. Mechanics, the `release-notes` branch and the gates:
[`docs/build/releases.md`](../../../qmk_firmware/keyboards/polykybd/docs/build/releases.md).

- ⚠️ **Publishing is gated on a green firmware-APPLY run for the released commit**
  (`dev/tools/require_fwapply_run.py`). The HID-apply brick shipped because no release
  artifact had ever been applied on hardware. The gate accepts a delta to the release
  commit of only the auto-bump and files the build never reads (copied from
  `qmk-test.yml`'s `paths:` filter).
- **The gate also refuses a commit whose `HIL test (split72)` job failed** and was not
  passed by a later run of the same commit. Re-run the failed HIL job, then the release.
- **`release.yml` verifies the signature against the previous release's `fw_pubkey.h`**
  (`dev/tools/verify_firmware_sig.py`). A red step means `FW_SIGNING_KEY` does not match
  the key keyboards hold (`docs/fw-update/signing.md` → *Key rotation*).
- ⚠️ **Publishing within ~11 min of a firmware merge races that merge's own apply run.**
  On a refusal, look up the newest firmware merge's runs BY `head_sha` first. If its
  apply job is still running, wait and re-run the release. Dispatch `tier: fwapply` only
  for a run that went red or never started. Never read "no run exists" off a filtered
  run listing.

## Firmware overview

RP2040 (dual M0+) at **200 MHz** (since 0.11.0; 125 MHz before), with the core voltage
raised to 1.15 V by `POLYKYBD_VREG_VSEL`. There is no other clock setting. Peripherals
derive their dividers from the live `clk_sys`, except XIP flash
(`clk_sys/PICO_FLASH_SPI_CLKDIV` = 4); re-check that if the clock changes. The boot banner prints `clk: sys=…Hz vreg_vsel=0x…`.

**8 MB external QSPI flash** (BY25Q64ES on rev 3.3 boards, W25Q64JV on earlier
revisions; both erase 4 KB sectors and 64 KB blocks and support erase suspend/resume,
figures in `docs/fw-update/fw-staging.md`), partitioned (authoritative map: `lib/drivers/fw_staging.h`):
0–2 MB running firmware, 2–4 MB update staging, 4–8 MB resources/overlays. The budget
that matters is the 2 MB firmware partition. `FW_STAGING_OFFSET` equals the linker
`flash1` length, so an oversized image fails to link. ⚠️ Sectors taken from the top of
staging (apply log, crash archive, handedness stamp, combo store) need an alignment assert
as well as an overlap assert, and each one shrinks `FW_UP_MAX_SIZE`, which the host's
`hid_fw_up.py` mirrors.

Split keyboard (halves over a full-duplex UART at 1843200 baud), up to 72 per-keycap 72×40 OLEDs plus a
128×64 status OLED. The host talks over 64-byte raw HID reports.

⚠️ **VIA is NOT supported. Don't write "VIA-compatible" anywhere.** Only
`DYNAMIC_KEYMAP_ENABLE` is on; remapping goes through PolyKybdHost's editor. The
`quantum/via.h` include only supplies command IDs.

### Variants and the shared keymap

`split72` (72 keys, RGB matrix, Cirque trackpad) and `split42` (CRKBD footprint) share
one `poly_keymap.c`; each variant's `keymap.c` is data only. Don't reintroduce
per-variant logic. [`docs/build/variants.md`](../../../qmk_firmware/keyboards/polykybd/docs/build/variants.md).

- ⚠️ **Four tools parse `keys_com/poly_keymap.c` by name**, so these stay in that file:
  `update_displays()` and `kdisp_idle()` (`dev/tools/check_disp_index.py`),
  `to_static_text()` (the host's `scripts/export_preview_data.py`), `poly_ime_family()`
  (`export_preview_data.py` and the `render-layer-board` skill's `render_layer.py`), and
  `glyph_script_blocks[]` (the `add-glyph-script` skill). A moved function breaks its
  parser without an error. The `split-poly-keymap` skill moves the rest.

- ⚠️ **The two variants share the MCU schematic.** `variations/poly_corne/` (in the
  PolyKybd hardware repo) has no processor, so an MCU grep there finds nothing. An
  empty grep is evidence only once you have shown it covered the thing you asked about.
- ⚠️ **Rev.2 boards (2023) pass VBUS over the split cable**, so GP24 reads high on both
  halves. Bit 0 of the handedness stamp's `pad[1]` (`POLY_HAND_FLAG_SPLIT_VBUS`, set by
  cmd 25 at v24) makes the half that enumerates the master. Anything that writes a
  stamp record must carry `pad[1]` over; `stamp_write()` takes the flags for that.

### The dynamic keymap

`DYNAMIC_KEYMAP_LAYER_COUNT` is 13, but only layers 0..8 are stored in EEPROM
(`DYNAMIC_KEYMAP_UPDATE_MAX_LAYER_COUNT` = 9, the last being the MIDI layer `_ML`);
`_SL` and up come from flash.
[`docs/features/keymap-storage.md`](../../../qmk_firmware/keyboards/polykybd/docs/features/keymap-storage.md).

- ⚠️ **The stored keymap is indexed by layer number, unversioned.** Add a new
  `KEYMAP_STORAGE_*` value (`state.h`) and point `KEYMAP_STORAGE_CURRENT` at it when a
  layer is added, removed or reordered, never when its contents change. A new stored
  layer goes at the END of the stored block (before `_SL`), or the host's layout editor
  names older boards' layer keys wrong (docs/features/keymap-storage.md).
- ⚠️ **A keymap edit below the write cap is invisible on any board that stored a
  keymap.** Increasing the format stamp reaches every board and wipes the user's macros;
  `polyctl keymap set <layer> <row> <col> <keycode>` is non-destructive. To ship a
  default-key change to existing boards, add a `KEYMAP_MIG_*` value (`state.h`) and a
  `dynamic_keymap_migrate_poly(old, new)` call: it changes only keys that still hold
  the old default (docs/features/keymap-storage.md → *One-time migrations*).
- ⚠️ **The host's keymap reset also wipes every macro.** Tray Maintenance → "Reset keymap
  to default…" (control method `keymap.reset`, no `polyctl`) sends
  `id_dynamic_keymap_reset`, and `dynamic_keymap_reset_poly()` resets layers 0..8 (keys
  and encoder bindings) and zeroes the macro buffer. The host has no EEPROM clear.
- **All keymap mutation goes through a `*_poly` wrapper in `split_sync.c`.**
- ⚠️ **A split-link receive handler must not trust the peer, even when the master
  clamps the same value** (FW-13, #479). Check `in_len` before reading any field: the
  RPC buffer is shared, so bytes past `in_len` are left over from an earlier frame. Refuse
  a bad frame (`refused = true` → `SYNC_NACK_REFUSED`) and write nothing; truncating it
  and answering `SYNC_ACK` tells the master a partial write was the whole update. #479
  needed three rounds to get both rules: the clamp (Sourcery), then the length check
  after the fields were read (J-Bot).
- ⚠️ **`poly_keycode_at()` is the one resolver for legend and action**, so a derivation
  there cannot make a key show one thing and type another. The host layout editor reads
  EEPROM directly and cannot see such a derivation, which is why the F-row alignment is
  all-or-nothing and self-disabling.

### Custom keycodes

Handle a custom keycode in `process_record_user()` and return false, never on the
release edge: on an `OSL()` layer a release action fires up to three times. Real
keycodes stay on the release edge. [`docs/features/keycode-handling.md`](../../../qmk_firmware/keyboards/polykybd/docs/features/keycode-handling.md).

- ⚠️ **The tapping term and the Flow Tap term are runtime settings since v29, Auto
  Shift since v30** (cmd 44, `base/tap_terms.h`). `TAPPING_TERM` / `FLOW_TAP_TERM` in
  `split72/config.h` are only the defaults, asserted equal to `POLY_DEFAULT_*_MS`. Read them through
  `get_poly_tapping_term()`, never the macro.
- ⚠️ **Tap-hold settings are `config.h` defines.** A make variable is a switch only if
  some `.mk` translates it: `grep -rn "<NAME>" builddefs/` before trusting a `rules.mk`
  line. `HOLD_ON_OTHER_KEY_PRESS` is deliberately not defined.
- **Runtime combos and tap dance (cmd 48, v33) are in two flash sectors of their own**
  (`FW_COMBO_STORE_OFFSET`, `poly_combos.c`), not the EEPROM, and are left out of the
  DOOM monolith. ⚠️ `rules.mk` sets `COMBO_ENABLE`/`TAP_DANCE_ENABLE` through
  `$(eval)`: QMK's info generator reads `rules.mk` as text and would enable a literal
  `*_ENABLE = yes` in every build. The RAM cost (1.26 KB) and how to cut it are at the
  top of `poly_combos.c`.

### HID protocol

Byte 0 report ID, byte 1 command ID, byte 2+ payload; replies `"P\xNN."` (ACK) or
`"P\xNN!"` (NACK). `PROTOCOL_VERSION` (`config.h`) gates host features. Read
[`docs/protocol/protocol-history.md`](../../../qmk_firmware/keyboards/polykybd/docs/protocol/protocol-history.md) before changing any
command; several were shaped by a contrast the wire format does not show. A new command
goes through the `add-gated-hid-command` skill.

- **Increase `FW_VERSION`, `PROTOCOL_VERSION` and the host's `__protocol__` together.** The
  connect gate is a range, so a missed increase silently leaves the feature disabled. One
  protocol number per release: [`docs/releases.md`](../releases.md) → *Protocol numbers*.
- ⚠️ **Cmd 30 (glyph script) accepts any index; cmd 34 (glyph size) is a closed range.**
  This is deliberate, and the two HIL tests assert opposite things on purpose.
- ⚠️ **A QMK `*_set_user` hook is a notification, never a setter.** Calling one to change
  state moves the UI and not the behaviour. Grep for `*_set_user` being called.
- **Cmd 32 (profiler) exists only in `POLYKYBD_LOOP_PROFILE` builds.** Its NACK on a
  normal build is the capability signal.
- ⚠️ **On the split transaction, `width` bit 7 is `OVERLAY_MAP_ICON_FILL` (0x80).** No
  real mapping width may set it. Cmd 33's own flags (0x40 prepare, 0x20 enable, 0x80 dim)
  are masked to 0x1F before the decoder or the slave; dim is sent to the
  slave as `OVERLAY_MAP_SYNC_DIM` (0x40). Since v25 a mapping `to` of 600..1199
  is slot `to - 600` drawn without the legend (`OVERLAY_MAP_NO_LEGEND_OFFSET`),
  stored in bit 15 of `display_to_pool[]`.
- ⚠️ **PRC overlays (cmd 41) decode against a frozen table** compiled into both ends
  (`prc_table_v1.h` ↔ host `res/prc_table_v1.bin`). A retrained table is a new protocol
  version. An RLE fragment length must stay below 0x80.
- ⚠️ **The flat overlay index is the only address an upload has**, so
  `reset_overlay_mapping()`'s identity default is required for writes.
- **The bulk pipe** ([`docs/protocol/bulk-pipe.md`](../../../qmk_firmware/keyboards/polykybd/docs/protocol/bulk-pipe.md)) is a CDC serial
  interface (`POLYKYBD_BULK_PIPE`, on by default) whose bulk endpoints carry large
  host→master transfers; raw HID stays the control channel. It carries the
  measurement commands and, since pipe protocol 2, the firmware-update chunks
  (`FW_CHUNK`, 236 bytes, relayed to the slave in one split RPC); BEGIN, SIGNATURE,
  COMMIT and APPLY stay on HID. ⚠️ The split UART (1843200 baud since then, 460800
  before) still caps anything relayed to the slave. ⚠️ A pipe handler runs inside
  `virtser_task()`, which drains the whole OUT queue in one pass: a host must pace
  itself by the replies (a window of 4 frames), or the main loop stays in the drain.
- **To tell the host the board changed state, increment the `G` state-generation counter in
  the GET_ID reply** (`poly_state_touch()`), which the host polls every second. It goes
  after the `V` font-pack block, which the host finds positionally. Do not add
  unsolicited raw HID.

### Language list (`lang/lang_sets.json`)

The host reads the languages with cmd 53, from the sets in `lang/lang_sets.json` (append-only,
copy in the host). Re-run `bash dev/scripts/run_cog.sh` (from `keyboards/polykybd/`) after
changing the list.

Cmd 27, the packed list, is retired since protocol 59 and answers NACK. Its table
`lang/iso_lang_country.py` is full (256 language codes) and gets no new entry. A language after
set 15 can have any free pair of letters, see `PRIVATE_TAG_LANGS` in `lang/lang_sets.py`.
⚠️ A new code in `PRIVATE_TAG_VARIANTS` with a 2-letter language in its tag (`oy`: `so-Osma-SO`) also
needs an entry in `SECOND_LAYOUT_LANG` of the rig (`station/hil_tests.py`), merged before the HIL run.
It was forgotten for `jw` and `oy`.
`iso_lang_country.py` stays in the three repos: the host reads firmware below protocol 46 with it, and
finds the emoji search dictionary of a language by its number in that table.
Adding a language: the `add-polykybd-language` skill and
[`docs/lang/future-languages.md`](../../../qmk_firmware/keyboards/polykybd/docs/lang/future-languages.md).

### Display rendering

Compressed bitmap → `fill_overlay.c` → `overlays[idx][360]`; a key event inverts the
keycap. Legend drawing: [`docs/display/legend-rendering.md`](../../../qmk_firmware/keyboards/polykybd/docs/display/legend-rendering.md);
placement: [`docs/display/legend-layout.md`](../../../qmk_firmware/keyboards/polykybd/docs/display/legend-layout.md); status OLED:
[`docs/display/status-oled.md`](../../../qmk_firmware/keyboards/polykybd/docs/display/status-oled.md); hint icons:
[`docs/display/hint-icons.md`](../../../qmk_firmware/keyboards/polykybd/docs/display/hint-icons.md); the grid and the three render seams:
[`docs/display/display-pipeline.md`](../../../qmk_firmware/keyboards/polykybd/docs/display/display-pipeline.md).

- ⚠️ **A new display-list op needs three walkers**: the draw dispatch, the measurement,
  and the host's `oled_preview.py`. A missing one fails silently.
- ⚠️ **A drawing constant of `render_key.c` has two copies**: `PolyKybdHost/tools/oled_preview.py`
  and `.claude/skills/keycap-layout-preview/keycap_preview.py`. Change all three:
  `git grep <NAME>` in both repos, without a path. `ALTGR_HALF_MIN_INK_H` went from 7 to 8
  in #578, and the copy in the skill stayed at 7 until #580 (2026-12-24).
- ⚠️ **After a change to `lang/lut/` or `render_key.c`, run the host tests that read the
  firmware**, with both checkouts side by side:
  `xvfb-run -a .venv/bin/python scripts/run_tests.py --firmware --timeout 600` in
  PolyKybdHost (about a minute; `--firmware all` adds the layout editor, about 9 minutes).
  No pull request runs them: they skip in `host-tests.yml`, and `firmware-tests.yml` runs
  only after a merge to the host's `main`. After the legend changes of 1.28.0, 6 of the 16
  tests in one file failed and nobody saw it (host#1349).
- ⚠️ **Render every legend you touched with `PolyKybdHost/tools/oled_preview.py`** and
  require 0 pixels outside the 72×40 window. No test here checks nudge arithmetic.
- ⚠️ **Keep every glyph of one legend in one font**, or two faces sit on two baselines.
- ⚠️ **`render_key()` and `to_static_text()` must normalise keycodes the same way.**
  Grep `update_displays()` for your keycode before believing a legend edit does
  anything.
- ⚠️ **Hidden means blank AND inert.** When you gate a keycode for display, grep
  `process_record_user()` for it too.
- ⚠️ **Gate key→display mapping on `key_has_display(r,c)`** (74 keys, 72 OLEDs). Matrix
  and display indices differ on split72's right half; `key_display_index()` is the one
  fold and `dev/tools/check_disp_index.py` checks it (CI job `Generated files match their inputs`, with `cog --check`). A bug on one half
  only is a sign of a wrong panel index.
- ⚠️ **A gate that scans source must strip comments first**, or it matches its own
  documentation. This binds every `dev/tools/check_*.py`.

### Split synchronisation

Twelve custom transaction IDs send state to the slave with CRC32 and up to 10 retries.
[`docs/protocol/split-sync.md`](../../../qmk_firmware/keyboards/polykybd/docs/protocol/split-sync.md).

- ⚠️ **State that a host HID report sets reaches the slave as that report, never as
  new `poly_sync_t` fields** (maintainer's rule, 2026-11-15). Copy the report into
  `dynamic_keymap_sync_t.commands` and send it on `USER_SYNC_DYNAMIC_KEYMAP_DATA`, as
  cmd 14 and the keymap writes do (`hid_com.c`); the slave's handler dispatches on the
  command byte. The overlay uploads do the same on their own transactions
  (`fill_overlay.c`: the report's bytes plus the target slot). `poly_sync_t` is resent whole on every state change, so each byte added
  there costs every sync; a report is at most 64 bytes, so it needs no second cap. Keep
  `poly_sync_t` for state the master derives itself. A relayed report has no automatic
  resend: keep the last one and resend it from housekeeping until `sync_succeeded()`.
  Detail: [`docs/protocol/split-sync.md`](../../../qmk_firmware/keyboards/polykybd/docs/protocol/split-sync.md) →
  *Host state goes to the slave as the report*.
- ⚠️ **`RPC_M2S_BUFFER_SIZE` is a silent ceiling.** An oversized payload is dropped
  before sending, and bulk call sites discard the ack. Add a `static_assert` for any
  struct that can grow. It is 252 (sized for the firmware relay chunk); QMK's RPC
  length field is a uint8_t, so 255 is the hard cap.
- ⚠️ **A `user_sync_*` handler runs on the slave's split-protocol thread**, concurrently
  with its main loop. Record the request and act in housekeeping
  (`split_sync_drain_anim_replay()`); never touch the SPI bus there.
- ⚠️ **Never bool-test `send_to_bridge()`; classify with `sync_succeeded()`.** Every
  return value is non-zero. Only a successful sync may advance `global`.
- ⚠️ **Decide a change against what the hardware shows, never against a zero-initialised
  copy.** `apply_state_diff()` compared contrast, idle and the status panel against
  `g_state`, which starts as zeros while the boot lights the panels from EEPROM. With USB
  power and no host (a laptop that is off but on its charger) the master suspends before
  its first sync, the first frame says "contrast 0, flags 0", and both halves stayed lit
  (qmk#590: the slave read `c0/0 f00/00` with every keycap on). The tests now use
  `displays_shown()` and the status-panel record.
- ⚠️ **A failed `USER_SYNC_POLY_DATA` send may still have been applied.** The slave
  applies the state before it answers, so a lost answer leaves the slave on the new state
  while `global` keeps the old one. If the value then returns to the old one, local
  equals global and nothing is sent again. Treat a failed send as uncertain until a later
  send succeeds, and send again while uncertain and connected (`lang_user_sync_failed()`
  in `display_sync.c`, v51).
- **No firmware version check between the halves (maintainer's decision, 2026-12-22).**
  Halves on different firmware are accepted: the update stages and applies both. A
  `poly_sync_t` layout change can then be misread for that short time. Do not propose a
  split-link version byte again; decline the reviewer finding with this note.
- ⚠️ **The split UART has no payload integrity check of its own.** The per-transaction
  CRC32 is the only one. Keep it.
- **Ack bytes are Hamming-spaced (distance 4)** and `sync_succeeded()` is a whitelist.
  `sync_is_link_fault()` is a complement, not a list.
- **An overlay mapping chunk is one-shot.** A lost chunk schedules a repair drained from
  housekeeping. Every mapping-apply site pairs `set_packed_overlay_mapping()` with
  `request_disp_refresh()` on both halves.
- ⚠️ **split42 needs `POLY_SPLIT_SHMEM_RPC_GUARD`.** Don't remove it; the writer it
  guards against was never found.

### Persistence and state

- **`poly_eeconf_t` settings are written only at suspend/reset/store**
  (`save_all_dirty()`). Many other writes are IMMEDIATE, in normal use: keymap edits
  (`dynamic_keymap_set_keycode`, `dynamic_keymap_set_buffer_poly`), macros
  (`poly_macro.c`), RGB settings, and the unicode mode (cmd 20 with persist calls
  `set_unicode_input_mode()`, which the host sends whenever it detects WinCompose, mid-Eden
  on 2026-10-13). Never write EEPROM in a split-transaction handler.
- ⚠️ **An EEPROM write is a flash write, and QMK's driver does not stop core1.** A core1
  running Eden or an RLE decode from XIP during it stops permanently, or the bus wedges and
  the watchdog resets the half (2026-10-12, both at USB suspend). The driver's
  `wear_leveling_rp2040_flash_quiesce()` hook now waits for core1 before every write
  ([`docs/build/upstream-patches.md`](../../../qmk_firmware/keyboards/polykybd/docs/build/upstream-patches.md)). A raw
  `flash_range_*` call outside the EEPROM driver still needs `core1_hold()`.
- **A downgrade need not keep stored data** (EEPROM, flash slots, keymap, combos;
  maintainer's rule, 2026-12-21). Do not add code or formats only so that an older
  firmware can still read what a newer one wrote. What a downgrade loses stays lost.
  For upgrades the rules above and in the keymap section apply.
- ⚠️ **An unwritten EEPROM byte reads `0x00`, not `0xFF`**, after wear levelling. Gate a
  new field on the format version, and retire a broken version value rather than reuse
  it.
- ⚠️ **No write to the user EEPROM data is atomic on RP2040.** QMK's wear levelling
  writes even one byte above EEPROM address 64 (all user data) as a multibyte log entry of several flash words
  (`wear_leveling_write_raw()`); a power loss in the middle reads back as `0x00`, the same
  as "never written". A format marker therefore cannot tell a torn write from an old board
  on its own: write an in-progress value first and the finished value last, and accept that
  a tear of the first write reads as "old format" (v51 language recents,
  `save_user_mru_if_dirty()`). Closing that needs a one-time stamp in another byte; the
  maintainer left it out for the recents (2026-12-22).
- ⚠️ **`EECONFIG_USER_DATA_VERSION` is fixed at 159 (keymap `config.h`); never change it.**
  QMK defaults it to `EECONFIG_USER_DATA_SIZE`, so every appended `poly_eeconf_t` byte
  up to 1.11.0 zeroed all settings on upgrade, and the zeroed `keymap_layers_fmt` then
  discarded the stored keymap and macros. Now a tail byte appends without a reset, and
  its default must be 0. ⚠️ On a board older than 2026-08-13, offsets 159 and up can
  hold old keymap bytes (the keymap began at offset 128). A field there needs the
  `tail_fmt` marker's reset (`stamp_tail_fmt()`, state.h); extend that reset when you
  add one.
- **`g_user_brightness` changes only at deliberate set-points**, never from idle or
  suspend transients.
- **Idle tracking is a `bool` plus a `uint32_t` timestamp**, never a signed sentinel.
  The idle delay is the per-board `get_idle_timeout_ms()`; `FADE_OUT_TIME` is gone.

### Firmware staging and the signing prompt

`-DFW_REQUIRE_SIGNATURE`: an unsigned image turns the board into an ACCEPT/REJECT
dialog. [`docs/fw-update/fw-staging.md`](../../../qmk_firmware/keyboards/polykybd/docs/fw-update/fw-staging.md),
`keyboards/polykybd/docs/fw-update/signing.md`.

- ⚠️ **The self-apply page buffer must be `uint32_t`.** A `uint8_t` buffer word-copied
  through a cast HardFaults the M0+, and it bricked boards. When a bisect blames a commit
  that cannot touch the failing code, check whether it moved that code's DATA
  (`arm-none-eabi-nm -S`, then `addr % 4`).
- ⚠️ **Anything waiting for a keypress must not block.** COMMIT and the DOOM pack load
  run on the loop that scans the matrix, so they answer `?` / raise the prompt and
  return.
- ⚠️ **Unsigned gets the prompt; invalid is refused.** Accept is physical, cancel may be
  remote.
- ⚠️ **Call `clear_keyboard()` before any path that swallows keys or does not return.**
- ⚠️ **A visual cue on a path that never returns is never painted** unless the code that
  draws it flushes it.
- ⚠️ **Signing covers the firmware image and the `.plyx` DOOM pack (FW-9), not `.whx` or
  `.plyf`.** Don't call the keyboard "signed, so a malicious flash is covered".
  `build_pack.sh` does not sign; a local `.plyx` always takes the prompt route. An
  accepted pack is bound to its image CRC and reaches the slave as
  `poly_sync_t.doom_pack_auth_crc`. Any cached or delegated verdict like this one goes
  through the `audit-derived-verdict` skill.

### Feature areas

Each has a doc; the rules below bind code outside it.

- **Intl layer** ([`docs/features/intl-layer.md`](../../../qmk_firmware/keyboards/polykybd/docs/features/intl-layer.md)): gate a release
  swallow on ownership, not the keycode, and let modifiers and layer keys fall through.
  Nothing may overlay this layer.
- **Glyph script, cmd 30** ([`docs/display/glyph-script.md`](../../../qmk_firmware/keyboards/polykybd/docs/display/glyph-script.md),
  skill `add-glyph-script`): the index is open-ended, so a new face needs no protocol
  version increase. Don't add a range NACK. Codepoints are relocated into private
  blocks 0x40 apart. Since v26 a second byte sets the placement (0 keep, 1 centre,
  2 top-left); unlike the index it is a closed range, NACKed past 2.
- **Layer names, cmd 35** ([`docs/protocol/layer-names.md`](../../../qmk_firmware/keyboards/polykybd/docs/protocol/layer-names.md)): the
  count is `DYNAMIC_KEYMAP_UPDATE_MAX_LAYER_COUNT`, not `DYNAMIC_KEYMAP_LAYER_COUNT`.
- **RGB settings row** ([`docs/features/rgb-settings-row.md`](../../../qmk_firmware/keyboards/polykybd/docs/features/rgb-settings-row.md)):
  ⚠️ a legend is not evidence a keycode does anything; grep for the `case` that handles
  it. Enable an effect on both variants. New RGB defaults reach only a fresh eeconfig.
- **Cirque trackpad** ([`docs/features/trackpad.md`](../../../qmk_firmware/keyboards/polykybd/docs/features/trackpad.md)): the gesture
  layer is the only mode: absolute mode, 4X gain and the curved overlay are fixed in
  `split72/config.h`. ⚠️ Do not add a build option for another mode: a flavour only a
  hand-typed `-e` reaches is tested by nothing (the reason qmk#453 removed four).
- **Community modules** ([`docs/build/community-modules.md`](../../../qmk_firmware/keyboards/polykybd/docs/build/community-modules.md),
  skill `extract-qmk-module`): declared in each variant's `keyboard.json` (there is no
  `keyboards/polykybd/keyboard.json`), and listing a module is the enable. Module hooks
  run before `_kb`/`_user`. Overriding a non-suffixed hook means calling `_kb` yourself.
  The LTR-559 sensor is side-agnostic.
- **First-run tutorial** ([`docs/features/tutorial.md`](../../../qmk_firmware/keyboards/polykybd/docs/features/tutorial.md)): it
  annotates the normal renderer, never redraws the board. On the slave, what the master
  drew is known only as what the link carried. GET_LANG reads `poly_reported_lang()`, so
  the preview never reaches the host.
- **USB MIDI and the MIDI layer** ([`docs/features/midi.md`](../../../qmk_firmware/keyboards/polykybd/docs/features/midi.md)): send-only
  (`MIDI_SEND_ONLY`, a patch to QMK core), off in the DOOM monolith. The slave learns
  the octave and velocity only from `poly_sync_t.midi_cfg`. The symbols are generated:
  edit `dev/tools/midi_glyphs.py`, never the `gfx_icons.h` block.
- **Demo mode** ([`docs/features/demo-mode.md`](../../../qmk_firmware/keyboards/polykybd/docs/features/demo-mode.md)): ⚠️ demo
  mode must not change any behaviour outside demo mode (maintainer's rule). The key demo
  sends no modifier and no Tab. Its typing text IS the idle screen's poems.

## Fonts

Generated by `fontconvert` (`../Adafruit-GFX-Library/`) from
`keyboards/polykybd/fonts/fonts.yaml`, whose list order is the font priority.
[`fonts/README.md`](../../../qmk_firmware/keyboards/polykybd/fonts/README.md),
[`docs/display/font-pack.md`](../../../qmk_firmware/keyboards/polykybd/docs/display/font-pack.md).

- ⚠️ **The font list has two limits: 384 pack fonts (`FONTPACK_MAX_FONTS`, 342 used on
  2027-01-01) and 32 resident ones (`FONTPACK_MAX_RESIDENT`, today 24).** Each place costs
  4 bytes of RAM, also an empty one; the maintainer chose 384 (qmk#604). Until qmk#591
  one limit of 255 covered both, and `fontpack_assemble()` dropped the fonts with the highest global index
  without a message: the flags font (index 61440) first, so every language key showed
  its letters. `fontpack_capacity_test.py` reads only the firmware's own manifest, and a
  host branch can flash bigger bundles (host `dcc956dc`: `asia` v8 with 74 fonts, 24 +
  234 = 258). Check the console's `FONTPACK_STATUS fonts=` (pack only) plus the resident
  count. A font count is `font_count_t` (16 bits) in every parameter, loop and index,
  and `FONTPACK_STATUS` sends 16 bits (bytes 7 and 8).
- ⚠️ **A script goes into the font pack of its region, never into a pack because it has room**
  (maintainer's rule, 2026-12-31): `mideast` for the Middle East and Africa, `syllabic` for the
  Americas, `asia`, `ancient` for the scripts of the past, `latinbig` for Latin, Greek and
  Cyrillic. When the pack is full, change the slots: a new `layout_version`, a new
  `PROTOCOL_VERSION`, and the packs in the host's `REGION_BUNDLES`. The table is in
  `font-pack.md` → *Layout v8*.
- **Byte-reproducible output needs the pinned `fontconvert`** (FreeType 2.13.3 /
  HarfBuzz 2.6.7).
- ⚠️ **Only `RESIDENT_FONTS[]` reaches the image**, though every font is a header.
  Check the link map or `nm`, not the `#include`.
- ⚠️ **Adding a resident FONT shifts every pack font's index and forces a full reship.**
  Extend `IconsFont` (U+100000..) instead. ⚠️ Two PRs that extend it at the same time
  take the same codepoints (#424 took U+100029 from #427). A generator starts after the
  font's last glyph that is not its own (`dev/tools/midi_glyphs.py`), and a test reads the
  codepoint from `named_glyphs.h`, never a literal.
- ⚠️ **A keycap shows what the reference layout of its language types**, on Windows, Linux and
  macOS (maintainer, 2026-12-25). `keyboards/polykybd/lang/os_layouts.yaml` names the layout,
  and `lang/scripts/check_legends_os.py` compares every key in CI. Never edit a legend by hand
  to follow an OS: correct the layout there, then `gen_os_legends.py --write` writes the cells.
  An exception needs a reason with the date the maintainer agreed. Steps:
  `keyboards/polykybd/docs/lang/os-legends.md` → *The checks*.
- ⚠️ **The tables have the character that a key types, brackets included.** The keyboard draws a
  bracket mirrored for a right-to-left language. Never put the mirrored one in a table.
- The reasons behind the legends, for the firmware and the host:
  [`../glyph-decisions.md`](../glyph-decisions.md).
- ⚠️ **A legend pattern over many keys is a decision until the maintainer says otherwise.**
  The Latin letters on Cherokee AltGr are orientation, not an error, although Linux does
  not type them. Ask before you remove or replace such a pattern (maintainer, 2026-12-22).
- ⚠️ **`dev/tools/check_glyph_coverage.py` must pass**: every codepoint a legend draws must
  be in a font. A gap once HardFaulted the master (#329).
- ⚠️ **No heavy work in a split-transaction handler**, and FONTPACK writes in place, so a
  slot is valid when its last chunk is written. Reship with the
  `reship-fontpack-bundle` skill.
- ⚠️ **A `FONTPACK_ABI_VERSION` change is a paired host and firmware release.** The
  firmware refuses a bundle with another ABI only at COMMIT, after BEGIN has erased the
  slot. Host 1.35.0's ABI 3 icon library erased the icon slot on 1.19.2 keyboards
  (2026-12-17). The host's bundle pass reads the keyboard's ABI first (PolyKybdHost#1186);
  check that it still does, and that `mock_firmware.fontpack_abi` tests an old keyboard.

## Crashes, hangs and investigations

How faults are recorded and reported, the watchdog, and the boot window:
[`docs/debugging/crash-diagnostics.md`](../../../qmk_firmware/keyboards/polykybd/docs/debugging/crash-diagnostics.md); the `hunt-boot-hang`
skill. Closed investigations and the evidence behind the rules here:
[`docs/debugging/investigation-history.md`](../../../qmk_firmware/keyboards/polykybd/docs/debugging/investigation-history.md).

- **A board that stays lit (or dark) on USB power with no host:** build
  `-e POLYKYBD_POWER_DIAG=yes`. Both status OLEDs show the role, VBUS, USB state, bus line
  state, USB interrupt counts, main-loop and suspend-loop passes, link counters and the
  keycap contrast/flags (field list: `pd_draw()` in `dev/diag/power_diag.c`), drawn also
  from QMK's suspend loop. It forces the status OLED on, so it cannot show whether that
  panel turns off: use a normal build for that. A laptop that is off but on its charger
  reproduces the case. The rig's USB suspend test starts from an enumerated board and
  does not cover it (qmk#590).
- ⚠️ **Boot is the one unwatched window and prints nothing**: the console runs from the
  main loop. The status panel is the only live channel a wedged board has.
- ⚠️ **Arm a boot-window watchdog with `crash_watchdog_arm()`**, never
  `crash_watchdog_start()`, and keep it one-shot: a watchdog reset runs no code.
- ⚠️ **No enabled peripheral IRQ may preempt USB** (I2C0, SPI0/1 at priority 3 in both
  `mcuconf.h`). I2C0 at 2 caused the `0x16C1` boot hang.
- **Reproduce a boot hang with `polyctl bootloop --rounds N`.** Ruling out a 1-in-N hang
  at ~95% takes about 3·N clean rounds.
- ⚠️ **The RP2040 USB driver is a vendored copy** (`lib/chibios_overrides/`). Diff it after
  every `lib/chibios-contrib` update.
- **core1 runs with interrupts masked.** Don't remove it because of a theory alone.
- **When clever theories do not explain a bug, do the mechanical, auditable thing:**
  one change per commit, facts from the authoritative source (the KiCad schematic, not
  an old header), suspect what is absent or disabled, actually redo a step you claim to
  have redone, and test the result on the hardware.
