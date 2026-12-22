# CLDR Keyboard 3.0 investigation: plan (updated 2026-12-22)

Checkouts updated on 2026-12-22:

- qmk_firmware `PolyKybd` at `ec9dcde0` (fw 1.25.0: 16 user languages, protocol 51, #563; legend check #559 and fixes #560–#562 merged)
- PolyKybdHost `main` at `cd4ec526` (host 1.41.0, 16 user languages, #1266)
- polykybd-claude `main` at `cd997ea`

CLDR `main` is at `790c106` and Keyman `master` at `38d8b04` (20.0.19). Both are unchanged.

## What the new commits change for this investigation

1. **PolyKybd now covers more European minority languages than CLDR 3.0.**
   - Commit `2de5ff58` added 17 regional and minority languages (NUM_LANG 223 → 240), among them Lower Sorbian `ds-DE`, Frisian `fy-NL`, Cornish `kw-GB`, Manx `gv-IM`, Occitan `oc-FR`, Corsican `co-FR`, Sardinian `sc-IT` and Walloon `wa-BE`.
   - Sámi `se-*`, Welsh `cy-GB`, Romansh `rm-CH` and Breton `br-FR` were already in.
   - CLDR `keyboards/3.0/` has none of these. Upper Sorbian is in neither.
   - So CLDR 3.0 cannot be the source for these languages today. The open question turns around: can PolyKybd's data go *to* CLDR?
2. **The project already uses CLDR, in the older format.**
   - `lang/scripts/dl-layouts.sh` and `lang/scripts/gen_altgr_levels.py` read the **CLDR release-42** platform layouts (`keyboards/windows/*.xml`, `keyboards/osx/*.xml`, one `<map iso="D01" to="…"/>` per key and modifier state).
   - They read XKB through libxkbcommon and `xkbcomp`. `lang/scripts/_gen_europe_cols.py` does the same.
   - Commit `5e25c51f` audited layouts 0..19 against CLDR-42 Windows and XKB and fixed the legends.
   - Release 42 is the last release with those per-OS trees. CLDR 3.0 has no Windows, macOS or XKB data. It is one layout per locale, not one per OS.
3. **The firmware can now take a CLDR layout without a new build.**
   - User language slots (HID cmd 51; tags since protocol 48) hold 16 languages since protocol 51 (#563; 3 before) that the host defines at run time. Language numbers 8176 + index. A slot can add a new language or override a built-in one.
   - The host format is `polyhost/services/user_languages.py`: `{"KC_Q": {"normal", "shift", "caps", "altgr"}}`, at most 3 codepoints per legend.
   - The same file has `missing_glyphs()`, which checks the characters against the resident fonts and the shipped font packs.
   - Path (a) "display from CLDR" therefore needs no firmware work, as far as the static legends go.
4. **Language numbers are 16 bits** (protocol 49, `261c8ae8`). NUM_LANG is 240.
   - The dense Shift+AltGr column estimate becomes 54 keys × 240 languages × 4 B ≈ **52 KB** (was 44 KB). This is computed from the `lang_plane` shape, not measured.
5. **`lang/altgr_levels.yaml` is stale.**
   - It was last generated 2026-12-19 and covers 201 of the 240 languages.
   - pl-PL changed meaning on 2026-12-21: it is now Polish (Programmers), and the old Polish (214) table is `pz-PL` (`bd97e458`).
   - The usage numbers I gave in chat come from this file, and the Auto default would too. Regenerate it before relying on it.
6. **The keycap tuner already offers a choice for each AltGr cell: AltGr, Shift+AltGr, or both stacked.** See the `gen_altgr_levels.py` docstring and `HINT_TOP`/`HINT_HELD` in `keys_com/render_key.c`. km-KH, bo-CN and dz-BT use the stacked form. The Shift+AltGr proposal must build on this choice, not replace it.
7. **The host has a daily anonymous telemetry census** (`polyhost/services/telemetry.py`, built from an allow-list of named fields). It is another possible channel for an aggregate of the Shift+AltGr usage, next to the console line.
8. **Unchanged:**
   - Split72 base layers and the ISO map. I re-ran `proto/split72_map.py` and the output is identical.
   - The console is on in release builds (`split72/keyboard.json:28`).
   - The host reads the console (`hid_helper.py:246`).
   - The fallback from an empty cell to en-US (`lang/lang_lut.c:18985`).

## Restructured plan

### Done

- **T1 Spec delta.** No change to the elements we use since CLDR 45. The dev spec (CLDR 50) is a draft as a whole document.
- **T2 Inventory.** `data/inventory.csv`, 13 files. The list of minority-language findings is now compared against PolyKybd's own coverage (item 1 above).
- **T3 Split72 mapping.** `data/split72_iso_map.csv`. The map is keyed by HID keycode and resolves the `DE_*` aliases of `_L3`, so all 48 positions are found on every base layer.
- **T4a Transform classes.** `data/transforms_classified.csv`. A firmware state machine can run the dead-key class. The context and reorder classes need text history.

- **T4b Compile to the user-slot format.** `proto/compile_slot.py`, `data/slots/`: all 12 hardware layouts encode; the report lists short rows, dropped layers, markers without `display` and missing glyphs.
- **T5 OS comparison.** `data/os_compare.md`. Led to firmware #554 (cs-CZ), #555 (dead-key accents), #557 (pt-BR), #558 (dead-key rule), then the permanent check #559 (`lang/scripts/check_legends_os.py`, 1,978 known differences) and the fixes #560 (es-419 copies), #561 (sk-SK), #562 (French). All merged.
- **T6 Keyman.** Dropped by the maintainer (2026-12-21). Only context scripts need an input method; noted in `findings.md`.
- **`findings.md`.** Written 2026-12-21, updated to firmware 1.25.0 (16 user slots, #563).

### Next: output slots (`proposals/output-slots.md`)

User slots that type what they show, so a layout that no OS has works. Design written
against firmware 1.25.0 / host 1.41.0 (16 slots).

0. **Two ways, the user chooses per slot** (decided 2026-12-22): *try it* in Unicode
   mode (route A, firmware types Unicode, nothing installed) or *install it* as a native
   OS layout (route B: `.bundle` macOS, XKB symbols Linux, DLL Windows).
   Installation is always the user's action in the PolyHost GUI; MCP only defines the
   slot and tells the user which action to run, it never installs (a Windows layout is a
   DLL in `System32`). Feasibility test (`proposals/route-b-feasibility.md`): passed on
   2026-12-22 on Linux, Windows (x64 and ARM64) and macOS. PolyHost writes the Windows DLL
   itself, without a compiler. Phases 0 to 4 are done. Phases 5 to 7
   are built and in review (PolyKybdHost #1298 to #1305). The phases were reordered on 2026-12-22 to include the built-in languages: see
   *The same choices for the built-in languages* and *Phases* in the proposal.
   Before the Windows part ships, test on a real Windows 11 x64 computer (UAC prompt,
   memory integrity, Smart App Control). Until then the setting `dev_win_layout_install`
   hides it.

1. **Slot output section.** Decided 2026-12-22: 8 KB per user language, the legend
   sector plus one output sector in a new block of 16 sectors below the user languages
   (64 KB less update staging: `FW_UP_MAX_SIZE` 1,932 → 1,868 KB; the 1.25.3 image fills
   39%). Existing slots keep address and format. Output sector: kind bitmap, remap list,
   variable override list (up to 3 code points), own magic and CRC; 773 one-code-point
   overrides with all keys remapped. Also decided: a mark glyph (`*_DC_*`, 329 of them)
   types its mark through a 1,166 B firmware table, and Caps repeats the base output
   when both legends are equal.
2. **Composition table: resource bundle `compose`, file `compose.plyc`** (decided
   2026-12-22). One table for the whole keyboard, data-only like `.plyd`, written by
   `keyboards/polykybd/features/compose/compose_table.py` in qmk_firmware: 29 marks, 781
   pairs, 3,342 B. Slot **8 KB**, taken
   from `fantasy` (128 → 120 KB; `compose` at 0x147000..0x149000, index 10). Resource
   layout version 7 in firmware (`FONTPACK_BUNDLE_LIST`) and host (`bundles.json`).
   Without the bundle a dead key types the spacing accent, then the next key.
3. **Protocol and host.** cmd 51 sub-op(s) for the output section (`PROTOCOL_VERSION`
   increase, host released first), the slot editor, the CLDR import from
   `compile_slot.py`, the warning when the OS has no Unicode input.
4. **Decisions** (end of `output-slots.md`), all made 2026-12-22: 8 KB per user
   language; `compose.plyc`; shortcuts per cell kind (remap follows the remap, Unicode
   and dead send the physical key); Unicode mode missing → warn and fall back to keycodes.
5. **Not tested yet, check first:** erasing two sectors per slot save while the user
   types (about 60 ms each); `fantasy` needs no reship after its slot shrinks (start
   and `load_addr` unchanged).
6. **Legend check follow-up:** with the 26-letter rule, mr-IN and bn-IN on Windows and
   other Indic layouts count as "another layout" (11–12 of 26 letters differ from
   Windows InScript). Worth a look; and the 1,978 listed differences, most in
   complex scripts, need review per script.
7. **CLDR data bugs:** drafts in `proposals/cldr-tickets.md` (mt rows, ja-Latn leading
   gap, fr escape and 14 marker keys without display, pt-abnt2 dead keys without
   transforms). Checked 2026-12-22: still in `release-49` and `main` `a08ef0b`, no open
   ticket. The maintainer files them.
8. **Separate issue found while measuring:** `emojidict` cs is 124,172 B, 95% of its
   128 KB slot (`docs/features/emoji-search.md` still says 121 KB / 94%).

### Follow-up proposal (separate from the CLDR paths, written up in `findings.md`)

The Shift+AltGr level, hints and usage detection. This is the order in which the decisions depend on each other:

1. **Data.** Regenerate `altgr_levels.yaml` for all 240 languages, with pl-PL/pz-PL corrected. Every number below depends on it.
2. **Storage.** Choose among:
   - a dense fifth variant, about 52 KB (to be measured with `firmware-size-diff`),
   - a sparse table limited to the languages that have hints on,
   - keeping today's choice per cell (AltGr, Shift+AltGr or stacked) and adding only the held legend.
3. **Rendering.**
   - The held legend shows while both modifiers are held.
   - Hints follow the "next modifier" rule: with Shift held, the lower right shows Shift+AltGr. With AltGr held, the upper right shows Shift+AltGr.
   - A hint that only repeats a capital is dropped, as `shift_preview.py` already does for the Shift preview.
   - An empty cell shows nothing.
4. **Setting.** Off / Auto / All. Auto follows the `altgr_usage.yaml` rating ("sometimes" or higher). The per-language override lives in the host profile, not in EEPROM.
5. **Usage detection.**
   - The firmware counts only Right Alt + Shift on keys whose Shift+AltGr cell has data in the current language and OS.
   - Once an hour, only if the count changed, it prints a total since boot to the console (`altgr2: lang=… os=… hint=… total=…`). The line holds no key names.
   - The host computes the difference and opens the dialog above a threshold. The maintainer sets the threshold.
   - Optional: a daily aggregate in telemetry. That needs the maintainer's decision on the allow-list.
6. **Protocol.** The fifth user-slot variant needs a `PROTOCOL_VERSION` increase, which means a firmware release and a host release. The console line and the setting stored in the host profile need neither.

## Rebuild in a new container

This folder is `polykybd-claude/docs/investigations/cldr-keyboard/`. `ext/` (48 MB) is
re-cloned, not kept (`.gitignore`).

```bash
cd /home/user/polykybd-claude/docs/investigations/cldr-keyboard
# CLDR (Keyboard 3.0 data, tag release-49) and Keyman 20.0.19, sparse
git clone --filter=blob:none --sparse https://github.com/unicode-org/cldr.git ext/cldr
git -C ext/cldr sparse-checkout set keyboards docs/ldml && git -C ext/cldr checkout 790c106
git -C ext/cldr fetch --depth 1 origin tag release-49
git clone --filter=blob:none --sparse https://github.com/keymanapp/keyman.git ext/keyman
git -C ext/keyman sparse-checkout set core developer/src/kmc-ldml developer/src/kmc resources docs \
    linux/ibus-keyman linux/keyman-config windows/src/engine/kmcomapi common/include
git -C ext/keyman checkout 38d8b04
# CLDR release-42 per-OS layouts (compare_os.py, check_legends_os.py)
git clone --depth 1 --branch release-42 --filter=blob:none --sparse \
    https://github.com/unicode-org/cldr.git /tmp/cldr42
git -C /tmp/cldr42 sparse-checkout set keyboards/windows keyboards/osx
```

- `proto/*.py` read the firmware and host checkouts at `/home/user/qmk_firmware` and
  `/home/user/PolyKybdHost`, and libxkbcommon (installed in the container).
- `proto/compare_os.py` reads CLDR 42 from `$CLDR42` (default `/tmp/cldr42/keyboards`).
- `proto/accent_mock.py` and `proto/board_accents.py` only drew the previews for #555;
  they write to a scratch folder and are not needed again.
