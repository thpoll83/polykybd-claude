# Proposal: output slots (user slots that type, not only show)

Status: draft, 2026-12-22. Written against firmware 1.25.0 (16 slots, #563). Decided:
composition as the `compose.plyc` bundle; mark glyphs type their mark; Caps repeats the
base output; 8 KB per user language (legend sector + output sector). All four decisions at the end are made; route B passed its feasibility test on all three systems.

## Goal

A user slot can define what each key **types**, not only what it shows. Then a custom
layout works even when no OS has it (a minority language, a CLDR layout, a personal
layout), with the OS left on a plain layout such as US or the language's base layout.

## What exists today (firmware `PolyKybd` 5ffa9758 / 1.25.0, host `main` cd4ec526 / 1.41.0)

- User slots (HID cmd 51): 16 since protocol 51 (#563). Legends only, 54 keys × 4 levels (base, Shift, Caps,
  AltGr), up to 3 code points per cell. One 4 KB flash sector per slot; the image is
  3712 B, so 384 B of the sector are free (`base/user_lang_store.h`). Typing goes
  HID keycode → OS layout, as for the built-in languages.
- Unicode output: QMK `register_unicode()` in the host-selected mode (macOS, Linux,
  Windows, BSD, WinCompose, Emacs). It saves the held modifiers, clears them while it
  types the sequence and restores them after (`quantum/unicode/unicode.c`), so Shift
  and AltGr need no extra handling. Used by the latin picker and the emoji layer.
- `UM(n)` keycodes: Unicode from a fixed table in `keys_com/uni.h`, per keymap, not
  per language.

## Two ways to type a slot (decided 2026-12-22)

The user chooses per slot:

| | try it: Unicode mode (route A) | install it: OS layout (route B) |
|---|---|---|
| for | trying a layout, no change to the computer | daily use |
| how | the firmware types the slot's characters through the OS Unicode input (sections below) | the host generates an OS layout from the slot; after installation the keyboard sends plain keycodes |
| typing | slower (several key events per character), no auto-repeat, fails in some places | native speed, auto-repeat, dead keys by the OS |
| needs | the OS Unicode input once per computer (IBus, WinCompose, macOS Accessibility permission) | one installation per computer |

**Who installs.** The installation is always the user's own action in the PolyHost GUI
("Install as system layout"). MCP has no tool that generates or installs an OS layout:
an assistant can define the slot (data only, as `define_language` today) and tell the
user which host action to run. It never runs it. Reason: on Windows the layout is a
compiled DLL in `System32` with an `HKLM` registry entry, loaded by the kernel component
`win32k.sys` (Microsoft KB 2686509); a faulty one can affect the whole system.

| OS | installed file | location | rights |
|---|---|---|---|
| macOS | `.bundle` with a `.keylayout` (XML data) | `~/Library/Keyboard Layouts/` | user; the user confirms it once |
| Linux | XKB `symbols` (text data) | `~/.config/xkb/` (libxkbcommon) | user |
| Windows | DLL written by PolyHost, no compiler | `System32`, `SysWOW64`, `HKLM\SYSTEM\CurrentControlSet\Control\Keyboard Layouts\<id>` | admin (UAC) |

After installation the host's existing switching selects the layout when the user
picks the slot's language (`input/macos_input_source.py` `TISSelectInputSource`, GNOME
`gsettings` `org.gnome.desktop.input-sources`, `input/win_helper.py`).

**Feasibility: passed on Linux, Windows and macOS (2026-12-22).** Results, limits and what
the host must do per system: [`route-b-feasibility.md`](route-b-feasibility.md).

**One layout per language tag and computer** (`polykybd_<tag>`), not one per slot: two
keyboards with different legends for the same tag share it. The last installation counts:
the window compares the installed text with the connected keyboard's language and offers
"Update the layout" when they differ. The host never changes it by itself.

## The same choices for the built-in languages (discussed 2026-12-22)

Many of the 241 built-in languages have no layout of their own on an OS and use a
related one from `res/forced_country_match_<os>.txt` (`PolyKybdHost/docs/architecture.md`).
Another case: the OS has the layout, but it is not active. When the keyboard selects a
language and no active layout types all of its characters, the host offers the choices
below. It installs nothing by itself: the user clicks. An active related layout that types
all characters is enough, so the host does not ask then. The user can still select Unicode
for that language in the settings.

| choice | offered when | needs |
|---|---|---|
| turn on the OS layout | the OS has it, but it is not active | normally no administrator rights |
| install our generated layout | the OS has none that types the language's characters | administrator rights on Windows |
| type as Unicode | always, also in the settings without an offer; not for languages that need an input method (IME) | Unicode input on the computer |

- Never offer our generated layout as a smaller replacement for one the OS has.
- An IME language gets instructions only.
- The choice is stored on the host per computer and language, with "don't ask again". The
  same keyboard can use an installed layout on one computer and Unicode on another (a work
  computer where nothing can be installed).
- Unicode for a built-in language: the keyboard types the legends (typing modes 3 and 4,
  see *Protocol and host*). The host selects US English first; then an ASCII legend is sent
  as its US key and only the rest is Unicode. The glyphs that stand for a combining mark and
  the legends drawn with other characters (`ZWNJ`, `,,`) have a firmware table
  (`base/legend_typing.h`).
- A generated layout for a built-in language needs its own name, so that it does not
  collide with a user slot of the same tag, and the host must prefer it to the related
  layout.

To check first:

1. Windows: measured 2026-12-22 on Windows 11 (build 26200) and Server 2025 runners.
   **Add only the layout** (`0409:00000407` in `InputMethodTips` of a language the user
   already has), not a language.
   - Both ways: the layout is in `GetKeyboardLayoutList` at the first check (1 to 2
     minutes), without a new sign-in.
   - `Set-WinUserLanguageList` with `fr-FR` added: the scheduled task
     `LanguageComponentsInstaller\Installation` downloads `Language.Basic~fr-fr` and
     `Language.OCR~fr-fr`. The task runs about 16 minutes after the start of the computer,
     so the download is not immediate.
   - Layout only: no language feature was requested. The task did not run again after the
     change in these runs. That it finds nothing to do is an inference: the list of
     languages is unchanged.
   - The host must select by layout (KLID), because Windows reports the language the
     layout was added to. `input/win_helper.py` does this for Polish (214).
   - A user without administrator rights can add and remove a layout. Measured
     2026-12-22 on Windows 11 ARM64 and Server 2025 with `Set-WinUserLanguageList` in a
     new account that is only in the group Users (`IsInRole(Administrator)` was False).
     A company policy can still block it: not measured.
2. macOS: measured 2026-12-22 on macOS 15.8 (Intel). `TISEnableInputSource`,
   `TISSelectInputSource` and `TISDisableInputSource` return 0, the system asks nothing and
   the change is immediate.
3. Which layout belongs to a language: a table made from measured key data
   (`polyhost/res/os_layouts.json`, written by `scripts/gen_os_layouts.py` in the host
   repo). The defaults of Windows are wrong for the legends in at least ten languages:
   Dutch gets US-International, Azerbaijani, Bosnian and Uzbek a Cyrillic layout.
4. Which of the related layouts lack characters of the language: a table of language,
   missing characters and OS. Known on Linux: `ha-NG` (no ɓ, ƙ) and `ks-IN`
   (`input/xkb_variants.py`).

## Design

### Per cell: four kinds of output

| kind | what the key sends | needs |
|---|---|---|
| inherit (default) | the HID keycode, as today | the OS layout |
| remap | another HID keycode (optionally with Shift) | the OS layout |
| Unicode | the cell's code points through `register_unicode()` | the host's Unicode mode |
| dead | nothing; it arms an accent for the next key | see *Dead keys* |

- **Remap** moves keys (a personal arrangement, a layout that only moves characters the
  OS layout already has). It is fast and works in every application.
- **Unicode** is for characters the OS layout does not have.
- By default a Unicode cell types **its own legend**, so a slot that only adds
  characters needs no second table (see *Storage*).

### Which cell applies

On a press of `KC_A`..`KC_SLASH` or `KC_NONUS_BACKSLASH`, while the active language is
a slot with outputs:

1. Ctrl, GUI or left Alt held: a shortcut, no Unicode. A remap cell sends its remapped
   keycode; a Unicode or dead cell sends the physical key's keycode (decision 2).
2. Otherwise the level: AltGr (right Alt) → `altgr`; Caps Lock without Shift → `caps`
   if the cell is set, else as Shift (the rule the legends already use); Shift →
   `shift`; else `base`.
3. Inherit → unchanged. Remap → the other keycode. Unicode → `register_unicode()` for
   each code point, on the press; the release is swallowed. Dead → arm the accent.

Handled in `process_record_user()` after the existing early handlers (emoji, Unicode
map, action keys, latin picker), so those keep priority. The resolver is a pure
function `(slot, key, mods, caps, pending accent) → action`, unit-tested on the host
like `base/user_lang_store.h`.

### Dead keys

A dead cell arms one combining mark (U+0300 ..), taken from its `DK_*` legend. The next
key press:

- a key whose character has a precomposed form with that mark → the precomposed
  character (é). For a key that sends a keycode (remap or physical key) the firmware uses
  the legend as the letter;
- a second dead key → both accents wait: ´ ¨ u types ǘ, in either order. The same dead key
  twice types the accent twice (´´), as Windows does. A third one types the first two;
- Space → the accent's spacing form (´);
- another character or key → the spacing form, then the key's own output;
- Esc or Backspace → cancel, and the key does nothing else. A shortcut, another language or
  another typing mode also cancels;
- Shift, AltGr, layer and mouse keys leave the accent waiting.

A mark without a spacing form is typed on a no-break space. The rule is
`base/compose.h`. Built in phase 5.

For a built-in language the base level is a dead key when its legend is a `DK_*` glyph. The
Shift and AltGr legends that are dead keys are in the firmware's `lang/dead_levels.yaml` (84
languages, from xkb).

Composition needs a table: "this accent on this letter" → one character. It comes from
the Unicode character database, which records each precomposed letter as base + one
combining mark (`é = e + U+0301`). Measured with Python `unicodedata` over U+00C0..U+052F
and U+1E00..U+1FFF (Latin, Greek, Cyrillic):

| | count |
|---|---|
| combining marks (U+0300..U+036F) that form a precomposed letter | 29 |
| pairs "letter + mark → one character" | 781 |
| of those, the letter is already accented (`â` + hook → `ẩ`, `ἀ` + ypogegrammeni → `ᾀ`) | 250 |

The table as a tree, grouped by the mark a dead key arms:

```
dead key → armed mark
├─ ´ acute (U+0301)       117   a→á A→Á e→é c→ć n→ń s→ś z→ź y→ý …
├─ ` grave (U+0300)        84   a→à e→è i→ì o→ò u→ù …
├─ ¨ diaeresis (U+0308)    54   a→ä o→ö u→ü e→ë i→ï y→ÿ …
├─ ˇ caron (U+030C)        37   c→č s→š z→ž r→ř e→ě d→ď t→ť l→ľ …
├─ ~ tilde (U+0303)        28   a→ã n→ñ o→õ …
├─ ¸ cedilla (U+0327)      22   c→ç s→ş t→ţ g→ģ k→ķ …
├─ … 23 more marks (macron ā, breve ă, ring å, dot above ż, hook ả, …)
├─ mark + a letter with no entry (´ + b) → the spacing accent, then the letter
└─ mark + Space → the spacing accent (´ ˇ ¨ ~ ¸)
```

Most marks fit few letters, so the table has 781 entries, not 29 × every letter.
CLDR `fr.xml` has 1,280 dead-key rules because it writes every pair out per layout,
upper and lower case separately, for 36 dead keys. A table per slot would repeat
these pairs in every slot.

**Decision (maintainer, 2026-12-22): one table for the whole keyboard, shipped as a
data-only resource bundle, like `.plyd` (emoji dictionary).**

- Name: bundle `compose`, file `compose.plyc`. Built by the firmware repo
  (`features/compose/compose_table.py`) from the Unicode data and shipped by the host; versioned and flashed like the other bundles
  (`content_version` counts up, `polyctl fontpack flash`).
- Size: entry = letter (2 B) + result (2 B), grouped by mark (all code points are
  below U+2000), 781 pairs and 29 group headers: 3,342 B.
- Slot: **8 KB**, reserved for chained dead keys (´ then ¨ then u → ǘ) and growth
  in later Unicode and CLDR versions.
- A slot stores only which mark each dead cell arms (from its `DK_*` legend, see
  Storage), not the pairs.
- Without the bundle a dead key cannot compose: it types the spacing accent, then the
  next key, the same as a mark with no entry.

Resource region today (layout version 6, `fonts/generated/fontpack_layout.h`; sizes
from the shipped files on host `main` cd4ec526 and, for `emojidict`, the largest of
the 79 dictionaries built from firmware `ec9dcde0`):

| bundle | start | slot | used | fill | free |
|---|---|---|---|---|---|
| `symbol` | 0x001000 | 112 KB | 98,892 B | 86% | 15 KB |
| `mideast` | 0x01D000 | 80 KB | 52,680 B | 64% | 28 KB |
| `syllabic` | 0x031000 | 96 KB | 53,320 B | 54% | 43 KB |
| `asia` | 0x049000 | 256 KB | 178,368 B | 68% | 81 KB |
| `flags` | 0x089000 | 128 KB | 76,500 B | 58% | 53 KB |
| `emoji` | 0x0A9000 | 384 KB | 225,404 B | 57% | 163 KB |
| `emojidict` (cs, largest) | 0x109000 | 128 KB | 124,172 B | 95% | 6 KB |
| `fantasy` | 0x129000 | 128 KB | 34,340 B | 26% | 94 KB |
| `latinbig` | 0x149000 | 220 KB | 176,208 B | 78% | 47 KB |
| `icons` | 0x180000 | 512 KB | 433,392 B | 83% | 88 KB |

The 4 KB directory and the 10 slots fill the 2 MB region with no gap.

**Decision (maintainer, 2026-12-22): the 8 KB come from `fantasy`.** Layout version 7:

| bundle | start | slot |
|---|---|---|
| `fantasy` | 0x129000 | 120 KB (was 128 KB) |
| `compose` (new, index 10) | 0x147000 | 8 KB |

- No other slot moves. `fantasy` keeps its start and its `load_addr`, so it needs
  no reship: all 8 font bundles built byte-identical with layout version 7.
- Firmware `FONTPACK_BUNDLE_LIST` / `FONTPACK_BUNDLE_COUNT` and the host's
  `bundles.json` change together: a layout version increase in both.
- Seen while measuring, separate issue: `emojidict` cs is 124,172 B (95% of its slot);
  `docs/features/emoji-search.md` still says 121 KB / 94%. The next CLDR annotations
  release may not fit.

The keycap shows the dead key by the rule in `docs/lang/dead-keys.md`.

### Storage

Based on firmware #563 (merged 2026-12-22, 1.25.0, protocol 51) and host #1266 (1.41.0):
16 slots (`ULANG_SLOTS 16u`, host `UserLang.COUNT_V51 = 16`, language numbers 8176 + index).
The slot format did not change; only the number of sectors did.

A slot is one 4 KB sector (`base/user_lang_store.h`):

| bytes | content |
|---|---|
| 0..55 | `ulang_header_t` (56 B) |
| 56..255 | unused (200 B, 0xFF) |
| 256..3711 | legends: 54 keys × 4 levels × 16 B |
| 3712..4095 | unused (384 B, 0xFF) |

**Decision (maintainer, 2026-12-22): a user language grows to 8 KB: its legend sector
plus one output sector.**

- The 16 output sectors are a new block directly below the user languages:
  `FW_USER_OUT_OFFSET = FW_USER_LANG_OFFSET - 16 × 4096`, slot i at
  `FW_USER_OUT_OFFSET + i × 4096` (`lib/drivers/fw_staging.h`). The legend sectors keep
  their addresses and their format, so existing slots stay valid and nothing is moved
  on update. A slot without outputs has an erased (0xFF) output sector.
- Cost: 64 KB more taken from the firmware-update staging area. `FW_UP_MAX_SIZE` goes
  from 0x1E3000 (1,932 KB) to 0x1D3000 (1,868 KB); PolyKybdHost `hid_fw_up.py` mirrors
  the value. The 1.25.3 image (`polykybd_split72_v1.25.3.bin`, 748,884 B) fills 39%
  of it.
- Saving a slot with outputs erases two sectors instead of one (about 60 ms each,
  measured value in `fw_staging.h`).
- The 384 B tail of the legend sector stays unused.

Output sector (4,096 B). As built in phase 4, page 0 (256 B) is a header with the CRC32 of
the legends, so outputs never apply to other legends, and the section below starts at byte
256. The largest section is 3,840 B:

| part | size | content |
|---|---|---|
| magic `PKLO`, version (2 B), length (2 B) | 8 B | absent (0xFF) = no outputs; the length includes the CRC |
| kind bitmap | 54 × 4 × 2 bit = 54 B | per cell: 0 inherit, 1 Unicode, 2 remap, 3 dead; cell = key × 4 + level, lowest bits first |
| remap list | n × 3 B | cell (1 B), HID keycode (1 B, 0x04..0xA4), modifiers (1 B: 0x02 Shift, 0x40 AltGr); n = the remap cells in the bitmap, sorted by cell |
| override list | variable | cell (1 B), count (1 B), code points (3 B each, up to 3), sorted by cell |
| CRC32 | 4 B | over the section, written last |

Room for lists: 3,840 − 66 = 3,774 B. All 54 keys remapped at one level (162 B) leave 3,612 B:
722 one-code-point overrides (5 B each), or 328 with three code points (11 B each). The variable
entry closes the one-code-point gap of the 384 B draft. With three code points on all
216 cells the section is 2,442 B, so every language fits.

This format is in PolyKybdHost `polyhost/services/user_lang_outputs.py` (phase 1). The
firmware stores it from protocol 52 on. The host also keeps the bytes in a file on the
computer, named after the language tag and the CRC32 of the legends, for older firmware.

Three rules keep the lists short:

- A Unicode cell types its own legend. Only a cell whose output differs from its legend
  (for example a legend drawn with a base form) needs an override entry.
- A dead cell takes its mark from its legend: the `DK_*` glyphs (U+10004E..U+10005A)
  map to fixed combining marks in a firmware table, so a dead cell costs no bytes. A dead
  cell with another legend, or with a mark that has no `DK_*` glyph (U+0309), stores the
  mark as an override entry with one code point.
- An inherit cell types what the OS layout types for that key, as today.
- **A mark glyph types its mark** (decided 2026-12-22). Indic, Khmer, Tibetan and other
  tables draw combining marks with private-use glyphs that show the mark on a dotted
  circle: `DEVA_DC_094D` is U+E113 and stands for U+094D. A Unicode cell whose legend is
  such a glyph types the real mark without an override. 329 glyphs in 18 scripts
  (Tibetan 54, Khmer 30, Devanagari 20, Kannada 20, Sinhala 20, …), U+E100..U+E346, the
  name suffix is the mark, all marks below U+FFFF. The firmware gets a lookup array
  indexed by code point − U+E100: 583 × 2 B = 1,166 B, generated from
  `lang/lut/named_glyphs.yaml` like the `DK_*` mapping, so it cannot get out of step with
  the glyphs. Not in `compose.plyc`: these numbers come from the firmware's glyph list,
  not from Unicode.
- **Caps repeats the base output** (decided 2026-12-22). When the Caps legend equals the
  base legend and Caps has no override of its own, Caps uses the base cell's output
  (override or remap). Not "empty Caps → base": an empty Caps legend shows the Shift
  legend, and the key must type what it shows.

How close real layouts come (cells with a mark glyph, all 241 tables, before the two
rules above): dz-BT 47 (188 B), km-KH 39 (156 B), hi-IN, mr-IN, ne-NP, kn-IN 35
(140 B), the other Indic tables 27–32. In the 384 B tail of the first draft, km-KH with all 54
keys moved needed 318 of 322 B and dz-BT 350 B (did not fit); that led to the 8 KB
decision. With the mark-glyph rule these overrides are not needed at all.

Open points:

- The output sector has its own magic and CRC, so the legend header and
  `ULANG_VERSION` stay as they are. Firmware without output support never reads the
  new block.
- Not tested: erasing two sectors per save while the user types.

### Protocol and host

- cmd 51 ops 6 to 9 write and read the output section, checked by CRC like the legends
  (protocol 52): firmware and host get released together, host first.
- cmd 51 op 10 sets the typing mode. It is in RAM, 0 after a boot, and the host sets it for
  the computer: 0 physical keys, 1 remaps only, 2 remaps and Unicode, 3 also the legends of
  a language without outputs while US English is the active layout, 4 the same with another
  active layout. Japanese, Korean and Chinese stay on 0.
- Host `polyhost/services/user_languages.py`: an optional `"output"` per key and level
  (`{"normal": {"unicode": "ŧ"}}`, `{"remap": "KC_Q"}`, `{"dead": "\u0301"}`). For a dead
  cell the encoder writes the matching `DK_*` glyph as the legend and stores only the
  kind: the firmware takes the mark from the legend (see *Storage*), encode,
  decode and validation; the slot editor; the CLDR import
  (`proto/compile_slot.py`) fills outputs from CLDR `output` and
  dead-key markers.
- The host warns when the active OS cannot take Unicode input (see below).

## Limits

- **Unicode input depends on the OS setup**: Linux needs IBus (Ctrl+Shift+U); Windows needs
  WinCompose (PolyKybd's fork). On macOS the host's MacCompose mode
  (`polyhost/input/mac_compose.py`, protocol 38+) types on every input source and needs
  the Accessibility permission; without it, "Unicode Hex Input" must be active. Without
  any of these, Unicode cells type garbage.
- Unicode input is slow (several key events per character), has no OS auto-repeat, and
  fails in some places (terminals without IBus, games, remote desktop, some password
  fields). Remap cells have none of these limits.
- No context transforms (the CLDR "context" and "reorder" classes): those need an input
  method. Those scripts keep legends only.
- Route B (installed OS layout) has none of these limits; see *Two ways to type a slot*.

## Phases

0. (Done.) Feasibility test of route B per OS (*Verify first*).
1. (Done.) Slot format with outputs (host), MCP `define_language` with outputs, host editor.
2. (Done.) Route B for Linux: layout generation and the install buttons in the host.
3. (Done.) Turn on a layout the OS has: detect that it is not active and offer it, on all three
   systems. The Windows download check is done (above): add only the layout.
4. (Done.) Route A: firmware output sector, resolver, protocol increase; remap and Unicode cells,
   for user slots and built-in languages together.
5. (Done.) Route A: dead keys and the `compose.plyc` bundle (resource layout version 7, 8 KB
   from `fantasy`), the mark-glyph table.
6. (Done.) Generated layouts for built-in languages, and route B for
   macOS and Windows.
7. (Done.) CLDR import of outputs: a button in the User languages window
   (`polyhost/services/cldr_keyboard.py`). It takes four levels and one-accent dead keys.
   It counts what it leaves out. What the variables of a file add (characters of strings,
   elements of sets) may not be more than the file has bytes: a chain of variables that double could fill the memory. The 12 hardware
   layouts of `keyboards/3.0` use at most 0.5% of that.

State of phase 6 (2026-12-22):

- Built-in languages that get a generated layout, because the system has none. Linux:
  bn-BD, ck-US, ne-NP, ur-PK. macOS: am-ET, bo-CN, hy-AM, ks-IN, ta-IN, ti-ER, ti-ET, ur-PK.
  Windows: am-ET, nqo-GN, sd-PK, ti-ER, ti-ET. Japanese, Korean and Chinese need an input
  method and are left out.
- Open: ha-NG and ks-IN on Linux have a related system layout that lacks some letters of
  the legends. The host offers the system layout and does not say which letters are missing.
- Tested in CI with one test layout (la-VA): a Windows runner installs the DLL and removes
  it, an Intel Mac runner loads the `.bundle`. Both ask the system for the character of every
  key and level (`ToUnicodeEx`, `UCKeyTranslate`) and for four dead-key sequences. No key is
  pressed: `tests/input/win_install_test.py`, `mac_install_test.py` in PolyKybdHost.
- On Windows, an update of a layout keeps the old version when the computer has more than
  one user account: another account can have it in its language list. A process of 32 bits
  (Python for x86) cannot install a layout.
- Windows is behind the setting `dev_win_layout_install` (default off). Not tested on a
  real computer: the administrator prompt, memory integrity (HVCI), Smart App Control, a
  sign-out, Windows 10 and 11 on x64.
- macOS is not tested on version 14 or newer, or on an Apple chip, outside CI.

## Decisions

1. Storage: decided 2026-12-22, one output sector per slot (8 KB per user language,
   64 KB less update staging); see *Storage*.
2. Shortcuts: decided 2026-12-22, per cell kind. Remap cells follow the remap (the
   shortcut matches the legend; the German Z/Y habit stays). Unicode and dead cells send
   the physical key's keycode (Ctrl+C stays at C, as native non-Latin layouts do). The
   host editor warns when a letter A–Z can no longer be reached with Ctrl.
3. Composition: decided 2026-12-22, a `compose` resource bundle (8 KB, taken from
   `fantasy`); see Dead keys.
4. Unicode mode not set up: decided 2026-12-22, the host warns, and the firmware falls
   back to keycodes (legends only; remap cells keep working) while the host reports the
   input method missing. The host already detects WinCompose (`wincompose_running()`) and
   the MacCompose tap; the IBus check is not verified yet.
