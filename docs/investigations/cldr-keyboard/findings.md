# CLDR Keyboard 3.0 and Keyman for PolyKybd: findings

State of 2026-12-22. Checkouts: firmware `PolyKybd` 5ffa9758 (1.25.0, 16 user slots
since #563; #554, #555, #557, #558, #560–#562 merged); host `main` cd4ec526 (1.41.0); CLDR `main` 790c106 and tag
`release-49` (96e54b2); Keyman 38d8b04 (20.0.19). Facts carry their source. Estimates
and anything without a source are marked **guess**.

## 1. Spec delta

CLDR 49 (released 2026-10-21, tag `release-49`) is the latest release. CLDR 50 is a draft
(r80, 2026-11-17). `main` differs from 49 for keyboards only in the DTD/XSD version
number. Keyboard 3.0 (tr35-keyboards) replaces the per-OS files of CLDR ≤ 42
(`keyboards/windows`, `keyboards/osx`, still used by this project's scripts) with one
file per layout: layers per modifier set, `display` for marker keys, `transforms` for
dead keys, context rules and reordering. Keyman 20.0.19 bundles the CLDR 46 schema: it
accepts `conformsTo` 45 and 46 only, and no `draft` or `attribution` attribute
(`ext/keyman`: `resources/standards-data/ldml-keyboards/46/`, checked in `developer/src/kmc-ldml/src/compiler/meta.ts`). 6 of the 13 CLDR 49 layouts declare `conformsTo` 47
(`data/inventory.csv`), so Keyman 20 refuses them as they are.

## 2. Data inventory

`data/inventory.csv`, from `proto/inventory.py`. CLDR 49 ships 13 keyboard files:
hardware forms us 6, iso 4, jis 1, abnt2 1, none 1; 4 of 13 define displays; 2 have
touch layers; 4 are `draft="contributed"`. `data/transforms_classified.csv` sorts the
6,795 transform rules into dead key, context, regex, reorder and backspace. Most rules
are context rules of three files: egy 6,309, xct 187, pgd 88. fr has 36 dead-key groups
(1,280 rules) and no context rules; bn has 10 reorder rules.

## 3. ISO positions to Split72 keys

`data/split72_iso_map.csv` and `data/split72_unmapped.md`, from `proto/split72_map.py`:
Split72 index → keycode → ISO name → set-1 code → CLDR row/column. All 48 ISO positions
exist on all five base layers `_L0` to `_L4`; `_L3` names them with the `DE_*`
aliases of `quantum/keymap_extras/keymap_german.h`, which the script resolves. The key beside Enter is `KC_BACKSLASH`; the Split72 keymap has no
`KC_NONUS_HASH`.

## 4. Prototype compiler and font coverage

`proto/compile_slot.py` compiles each CLDR layout into a user-slot image
(`polyhost/services/user_languages.py` format) and writes `data/slots/*.json` and
`data/slots/report.md`. All 12 hardware layouts encode (3,456 B of legends each).
The report lists, per file: rows shorter than their form (mt base row 2 and Shift row 0,
ja-Latn number row, pcm Shift, fr-t-k0-test Shift), dropped layers (Shift+AltGr and
Caps+Shift have no cell in a slot), marker keys without a `display`, and glyphs no
firmware font has (◌ U+25CC, ⩽ ≃ for fr, Kharoshthi for pgd).

Task 4b compared CLDR with Windows (CLDR 42), XKB and the firmware tables
(`data/os_compare.md`, `proto/compare_os.py`). Results that led to firmware changes:
cs-CZ #554, dead-key accents #555, pt-BR #557, dead-key rule #558. CLDR `fr` is AFNOR,
not the classic AZERTY of Windows, XKB and the firmware (101, 115 and 72 differing
cells).

## 5. Comparison with the OS layouts

Not a one-off any more: firmware PR #559 adds `lang/scripts/check_legends_os.py`. It
compares the base and Shift legend of all 241 tables with Windows (CLDR 42) and XKB (the
host's pick). The baseline lists 1,978 known differences in 129 languages. Fixed
from it so far (merged): #560 (17 Latin-American Spanish tables), #561 (sk-SK), #562 (fr-FR and
copies, fr-CH).

## 6. Keyman integration

Dropped at the maintainer's request. The firmware does not need Keyman to show a
CLDR layout or to type its characters (path b). Keyman, or another input method, is
needed only for scripts whose output depends on context
(`data/transforms_classified.csv`, classes context and reorder): egy 6,309, xct 187,
pgd 88, sa-Deva 50, bn 11 (1 context, 10 reorder) and pcm 1, plus the CLDR test file
fr-t-k0-test (11 context, 3 reorder). That is 6 of the 13 CLDR files, 7 with the test
file.

## Integration paths, effort

All estimates are **guesses**, for one developer who knows the codebase.

| path | what | effort |
|---|---|---|
| a | Display only: the host imports a CLDR file into a user slot (legends) | 3–5 days: port `compile_slot.py` into the host, slot editor import, tests |
| b | Unicode output and dead keys from the slot (`proposals/output-slots.md`), no transforms | 3–4 weeks: firmware output section and resolver, `compose` bundle (8 KB from `fantasy`, resource layout version 7), `PROTOCOL_VERSION` increase, host editor and import, HIL test |
| c | Keyman on the host, PolyKybd detects the active Keyman keyboard and shows it | 1–2 weeks per OS for detection; dropped (task 6) |
| d | Keyman Core in the firmware | 6 weeks or more, high risk: Keyman Core is C++ and sized for a desktop; RP2040 RAM and flash are not measured. Not recommended |

Recommendation: a, then b. Context scripts stay with an OS input method.

## Questions for SIL / the CLDR keyboard work group

1. When will Keyman accept `conformsTo` 47 and the `draft` / `attribution` attributes?
2. `mt.xml`: base row 2 lacks the apostrophe and Shift row 0 the asterisk. Windows, XKB
   and the PolyKybd table agree with each other against CLDR. Data bug?
3. `ja-Latn.xml`: the number row has 13 keys for 14 positions. Data bug?
4. `fr.xml`: `\\u0300` is a bad escape, and 14 of 23 marker keys have no `display`. Should
   a marker key without a `display` be a validation error?
5. `pt-t-k0-abnt2.xml`: dead keys without transforms ("TODO"). Planned?
6. Is a Shift+AltGr level expected in every hardware layout, or only where the OS has one?

## Questions for the maintainer: answered 2026-12-22

- cs-CZ and sk-SK Caps Lock on the number row: showed digits; now the capitals
  (cs-CZ on all OS; sk-SK on Linux and macOS, lower case on Windows). qmk_firmware #564.
- pt-BR AltGr+C: ₢ on Windows and macOS (Apple Brazilian-ABNT2, the macOS dump in
  `lang/altgr_levels.yaml`), © on Linux. qmk_firmware #564. The host prefers the macOS
  source "Brazilian-ABNT2", then "Brazilian" (`polyhost/input/macos_input_source.py`,
  PolyKybdHost #1273), so the keycap and the Mac agree. Plain "Brazilian" types ç on
  Option+C in CLDR 42's older data (not checked on a current Mac).
- Output slots: all decisions made, see `proposals/output-slots.md`.
- CLDR data bugs: to be reported upstream; drafts in `proposals/cldr-tickets.md`.
- This folder: kept in polykybd-claude `docs/investigations/cldr-keyboard/`.
