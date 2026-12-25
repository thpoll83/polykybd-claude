# Glyph decisions: what a keycap shows, and why

Read this page before you change a keycap legend, a layout table or the check that compares
them. It holds the reasons. The firmware docs hold the mechanism, and each section links
them. The firmware draws the legends, and the host previews them, selects the layout on the
computer and imports CLDR files, so the page is for both repos.

- *Maintainer* and a date: the maintainer decided it. Ask before you change it.
- *Default*: we chose it without a decision by the maintainer. Correct it when the evidence
  says so.

**Example: the 4 key in Persian (`fa-IR`).**

| System | Main | Shift preview | AltGr hint | Why |
|---|---|---|---|---|
| Windows | `4` | `$` | `۴` | Windows Persian types the Latin digit. AltGr types nothing there, so the hint is wrong (see *Open*) |
| Linux | `۴` | `﷼` | `$` | xkb `ir` types these three |
| macOS | `۴` | `$` | none | Option types `۴` again, and a hint does not repeat a legend |

## Which layout a keycap follows

1. **The keycap shows what the computer types.** The reference is one layout per language and
   system, in `lang/os_layouts.yaml`: on Windows the layout Microsoft installs for the
   language, on Linux the layout the host selects. Another Windows layout needs a `why`
   there. (Default; a check in CI since 2026-12-22.)
2. **The column in `key_lut` is Windows, `os_legends.yaml` has the differences** on Linux and
   macOS. One table cannot be right on three systems.
3. **A picture of a printed keyboard is orientation, not the reference.** Slovak keyboards
   print the digits on the number row, and the keycap shows `ľ š č` as the main legend with
   the digit on Shift, because that is what the key types (maintainer, 2026-12-22).
4. **A pattern over many keys is a decision until the maintainer says otherwise.** Three
   patterns show characters that AltGr does not type, for orientation:
   - the kana on `ja-JP` and `ja-US` (maintainer, 2026-12-22);
   - the Latin letters on Cherokee `ck-US` (maintainer, 2026-12-22);
   - the syllables on Cree `cr-CA`: no system has a Cree layout (maintainer, 2026-12-24).
5. **A legend changed twice in two days needs a written reason.** `ar-MA`, `ar-DZ` and `ar-TN`
   went back and forth, because no file said that they follow Arabic (102) AZERTY.

Detail: `docs/lang/os-legends.md` in the firmware.

## Digits

The main legend is the digit that the key types without a modifier. The other digit is a
hint only where AltGr types it. A few languages still have a hint that no key types, for example
Urdu on Windows and Linux: see *Open*.

| Language | Windows | Linux | macOS |
|---|---|---|---|
| Kurdish `ku-IQ` | `١`, hint `1` (K) | `١`, hint `1` | `١`, hint `1` on 1 to 7 |
| Hindi `hi-IN` | `1`, hint `१` | `१`, hint `1` | `१`, and `1` with Caps Lock |
| Telugu, Gujarati, Punjabi, Kannada, Malayalam, Odia | `1`, hint: the native digit | the native digit, hint `1` (K) | the native digit, and `1` with Caps Lock |
| Tamil `ta-IN` | `1`, hint `௧` | `1` | `1` |
| Mongolian `mn-MN` | `№`, and `1` with Shift | `1` | `№`, and `1` with Shift or Caps Lock |
| Amharic, Tigrinya | `1`, hint `፩` (no Windows layout) | `፩`, hint `1` (K) | `1`, hint `፩` (not compared) |
| Arabic (101), 15 layouts | `1` | `1`, hint `١` | `١`, and `1` with Caps Lock |
| Urdu `ur-PK` | `1`, hint `۱` | `1`, hint `۱` | `۱` |
| Sindhi `sd-PK` | `1` | `1` | `۱` |
| Persian `fa-IR` | `1`, hint `۱` | `۱` | `۱` |
| Bengali `bn-BD` | `1`, hint `১` | `১`, hint `1` (K) | `১`, and `1` with Caps Lock |
| Vietnamese `vi-VN` | accent or letter, hint `1` | accent or letter, hint `1` (K) | accent or letter, hint `1` |

(K): the keyboard types this digit itself, see below.

(Maintainer, 2026-12-24, qmk_firmware#583 to #586.) On Persian Linux the Shift and AltGr
legends of the row follow xkb too, otherwise one key would mix two layouts.

**Bengali `bn-BD` on Linux** follows xkb `in(ben)`, Bengali InScript, and the host selects that
layout (`polyhost/input/xkb_variants.py`, PolyKybdHost#1361) when it is in the user's list of
layouts. Otherwise it uses `bd`, if the list has that one. The keycap letters are those of
`in(ben)`. The default `bd` layout types another character on 32 keys: the J key shows `র` and
types `ক` there. On macOS the reference is a measurement on macOS 15.8, not CLDR 42: CLDR has
Option for the digits `1` to `0`, macOS 15 has Caps Lock.

**The keyboard types `1` to `0` with AltGr where the layout has no key for them** (maintainer,
2026-12-25, qmk_firmware#587, in the first firmware release after 1.28.10). Example: the 4 key of
Bengali (India) on Linux.

| | before | after |
|---|---|---|
| the key | `৪` | `৪` |
| AltGr | `₹` | `4` |
| Shift+AltGr | nothing | `₹` |

| Decision | Reason |
|---|---|
| The digits get AltGr | Every layout must type numbers (maintainer, 2026-12-24). Before, these layouts typed them only on the Num layer |
| The keyboard sends the keypad digit | Nothing has to be installed. We checked 217 Windows layouts and 142 xkb layouts: all type `1` to `0` on the keypad |
| `₹`, `₽` and the Vietnamese `` ` `` `~` `´` move to Shift+AltGr | One rule for the whole number row. The character stays on its key |
| Pashto, and Tibetan, N'Ko and Khmer on Linux keep their number row | More than three characters would move, or a key uses AltGr and Shift+AltGr already |
| Not on macOS | Only Persian fits the rule there, and its keypad types `۱` to `۰` too |

**Caps Lock on the number row:** Czech shows the capitals `Ě Š Č` on every system. Slovak
shows them on Linux and macOS, and lower case on Windows, where Caps Lock does not change
the row (qmk_firmware#564).

## The Shift preview

At rest a keycap shows the Shift character small beside the main legend.

1. **No preview when Shift only types the capital** (`ä`/`Ä`). It says nothing new. The Shift
   cell still has the capital for the moment Shift is held: do not empty the cell.
   `lang/shift_preview.py` decides it when the firmware is generated.
2. **Half size when two wide letters do not fit** (`\x10`): Khmer on Linux **[**, Sinhala
   **[**, and Sinhala on Linux **W** and **Z**.
3. **Only while Shift is held** (`\x19`) when the preview does not help at rest: the Latin
   capitals on Hebrew and Yiddish, the subjoined consonants on Dzongkha, and Sinhala on Linux
   **Q**. The same for a Shift key that types the main legend again (the digits of Bengali
   `bn-BD` on Linux): the firmware leaves out such a preview by itself only for the cells of
   `key_lut`, not for those of `os_legends.yaml`.

**Sinhala, the example for 2 and 3** (maintainer, 2026-12-24). The question was whether the
preview can go when the Shift letter looks almost like the main letter. The research:

- Sinhala keyboards print both letters. The chart of the Sri Lankan standard SLS 1134 has both
  on nearly every letter key ([IBM KBDID 496](https://public.dhe.ibm.com/software/globalization/keyboards/KBD496.pdf)),
  and so has a [keyboard sold in Sri Lanka](https://www.deells.lk/product/mikuso-kb-039u-sinhala-tamil-english-wired-keyboard/).
- In the 30,320 words of the [LibreOffice dictionary](https://github.com/LibreOffice/dictionaries/tree/master/si_LK)
  ඥ (Shift on **[**) is in 106 and ඤ (its main letter) in 58. ඎ (Shift on **Q** on Linux) is in
  none, and [script notes](https://r12a.github.io/scripts/sinh/si) list it as not used in modern
  Sinhala.
- We found no source on whether people know the Shift letters by heart.

So **Q** loses the preview, and **[**, **W** and **Z** keep it.

## AltGr hints

1. **A hint only for a character that is used** (maintainer, 2026-12-23): what the national
   Windows layout types with AltGr; ASCII signs, letters, quotation marks and the currency
   that no key types without AltGr; everyday signs (`£ § ° • – …`) on digit and symbol keys.
   `ð ŋ ħ ← ⅜` have none. Exceptions, each with a reason, are in `lang/altgr_use.yaml`.
2. **No hint repeats a legend of its key** (maintainer, 2026-12-23). Vietnamese on Linux types
   `` ` `` with AltGr+5. The key shows the grave accent already, so it has no hint.
3. **While Shift is held the hint shows the Shift+AltGr character**, and nothing where that
   types nothing (maintainer, 2026-12-23).
4. **Small marks stay at full size.** Some layouts draw the hints at half size. A hint up to
   8 px tall is not halved, because it would become a dot (limit raised from 7 to 8 by the
   maintainer, 2026-12-23).
5. **A key without an AltGr hint shows its Shift+AltGr character with every other line dark**
   (maintainer, 2026-12-25, qmk_firmware#588, in the first firmware release after 1.28.10).

**Example for 5: the 0 key in Russian on macOS.** AltGr types nothing there, and
Shift+AltGr types `}`.

| | before | after |
|---|---|---|
| at rest | `0` `)` | `0` `)` and a striped `}` |
| Shift held | `)` and a solid `}` | the same |

| Decision | Reason |
|---|---|
| The hint is there at rest | Before, a user saw it only while Shift was held, so nobody could find the character |
| Striped, not solid | A solid hint means AltGr. The user must see that this one needs Shift too |
| Solid while Shift is held | Then AltGr is the only key that is missing, as for each other hint |
| Only for everyday characters, the same rule as for AltGr hints | A hint makes the keycap fuller. That is worth it only for a character that people use |
| The top line of the character is always lit | *Default.* A `—` that is one pixel thick would disappear on a dark line |
| Built-in languages only, no custom languages | *Default.* The list is made when the firmware is built, and it needs usage data that a custom language does not have |

72 keys in 21 languages have such a hint: 53 on macOS, 11 on Linux, 8 on Windows. For 16 other
keys we decided against it. They show the character only while Shift is held:

| Character | Language | Reason |
|---|---|---|
| `ॐ` `ૐ` `ੴ` | Hindi, Marathi, Gujarati, Punjabi | religious text only |
| `ऽ` `ಌ` `ೡ` `ఌ` `ౡ` | Marathi, Kannada, Telugu | Sanskrit only |
| `৴` `৸` | Bengali (Bangladesh), macOS | signs for the old currency |
| `¦` | English, Welsh and Scottish Gaelic, Linux | printed on British keyboards, but not used in text |

How often a letter is used is in `lang/altgr_usage.yaml` of the firmware, one hand-written
sentence per language. `python3 lang/shift_altgr.py --rest` prints the keys.

## Accents, marks and glyph shapes

1. **A dead key shows its accent as one character**, `^` and not `ˆ` or `◌̂`, and has no sign
   that says "dead" (maintainer, 2026-12-22). A key that types a combining mark itself shows
   it on the dotted circle `◌`.
2. **The accent of a dead key is drawn 14 px instead of 3 to 5 px**, because it is the only
   legend of the key (maintainer, 2026-12-22, chosen from previews).
3. **No glyph drawn by hand for a character** (maintainer, 2026-12-21). A script makes it from
   a font, so that it can be made again: `dev/tools/accent_glyphs.py`.
4. **`dz-BT` 3 with Shift** has two marks that overlap by 2 px. It stays as it is for now
   (maintainer, 2026-12-24).
5. **Portuguese (Brazil) AltGr+C** shows `₢` on Windows and macOS. Linux types `©` there, which
   is not a used character, so the key has no hint. The host selects the macOS layout
   "Brazilian-ABNT2", because it types `₢` (qmk_firmware#564, PolyKybdHost#1273).

Detail: `docs/lang/dead-keys.md`, `docs/display/legend-layout.md` and
`docs/display/legend-rendering.md` in the firmware. Icons, marks and logos:
[`display-artwork.md`](display-artwork.md).

## CLDR: what we use, and what we do not

CLDR is the Unicode project's locale data. Two parts of it matter here.

| Source | Used for | Why this one |
|---|---|---|
| CLDR **42**, `keyboards/windows` and `keyboards/osx` | what Windows and macOS layouts type | the last release with one file per system |
| CLDR **49**, alphabets, quotation marks, currency | which AltGr characters a language uses (`lang/cldr_writing.yaml`) | current data |
| CLDR **Keyboard 3.0** (13 files in release 49) | import into a custom language in the host | one layout per language, not per system: it cannot be the reference for our legends |
| xkb through libxkbcommon | what Linux types | the library that Linux itself uses |
| Microsoft's layout DLLs through kbdlayout.info | Caps Lock on Windows | CLDR 42 is wrong where Caps Lock acts on AltGr only |

- **CLDR is not the truth by itself.** When CLDR, the DLL and xkb disagree, the system's own
  file decides. CLDR's `fr` is the new AFNOR layout, not the AZERTY that Windows and xkb type.
- **No Keyman** (maintainer, 2026-12-21). The firmware shows and types a CLDR layout without it.
  Only scripts whose letters depend on the text before them need an input method.
- **Importing a dead key:** the legend is the file's `display` text, else the accent its
  transforms add, else empty and reported.
- **Errors in CLDR** go to CLDR as tickets, not into a workaround. Drafts:
  [`cldr-tickets.md`](investigations/cldr-keyboard/proposals/cldr-tickets.md).

The full investigation: [`investigations/cldr-keyboard/`](investigations/cldr-keyboard/README.md).

## The checks

Each rule above that a program can test has a test. Firmware paths are relative to
`keyboards/polykybd/`.

| Check | What it finds | Runs |
|---|---|---|
| `lang/scripts/check_legends_os.py` | a legend that the reference layout does not type, and a listed difference that is gone | firmware CI |
| `lang/tests/check_legends_test.py` | a check that no longer reports a mistake | firmware CI |
| `lang/tests/altgr_use_test.py` | a hint that repeats a legend, a decision without a reason, a rare character shown at rest | firmware CI |
| `lang/tests/shift_altgr_test.py` | a wrong hint while Shift is held, a striped hint on a key that has an AltGr hint | firmware CI |
| `lang/tests/altgr_digits_test.py` | a digit that the keyboard types where the layout has one, and the reverse | firmware CI |
| `lang/tests/shift_preview_test.py` | a preview dropped or kept by mistake | firmware CI |
| `lang/tests/typed_legends_test.py` | the keyboard types something else than it shows, when it types the legend itself | firmware CI |
| `dev/tools/check_glyph_coverage.py` | a character that no font has | firmware CI |
| `cog --check` | generated tables that do not match their YAML files | firmware CI |
| host `tests/tools/oled_preview_hint_pair_test.py` | legends that overlap, on every key, layout and system; a Shift preview that leaves the keycap, on 11 keys only | `scripts/run_tests.py --firmware` |
| host `tests/input/os_layout_contract_test.py` | the host's layout tables name another layout than the reference: on Linux every language, on Windows only the languages with a fixed layout in `win_helper.py`. It does not run the selection | host CI |
| `check_mirrors.sh` (skill `check-mirrored-artifacts`) | different copies of a file that both repos have | by hand |

**What no check covers:**

- macOS legends: there is no snapshot of its layouts. Compare them by hand with CLDR 42
  `keyboards/osx`.
- Windows and Linux layouts marked `none` or `not_compared` in `lang/os_layouts.yaml` (for
  example `hr-HR` on Windows). The check passes whatever their keycaps show. Read the entry's
  reason, and compare by hand where a layout exists.
- The layout that the host offers to turn on (`polyhost/res/os_layouts.json`). No test compares
  it with the reference.
- The cells under `unreviewed` in `lang/legend_os_accept.yaml`. They are not errors and not
  decisions. Ask about a pattern, then record the answer as a reason.
- Whether a legend is readable. Render it (`PolyKybdHost/tools/oled_preview.py`) and look at it.

## Changing a legend

1. Read the reference in `os_layouts.yaml`, and `check_legends_os.py --history` for the cell.
2. Change `key_lut` (Windows) or `os_legends.yaml` (Linux, macOS), and run
   `dev/scripts/run_cog.sh`.
3. Remove the solved differences from `legend_os_accept.yaml`, or record a decision with
   `--accept <reason> --only <language> --why "<text>"`. `--accept` takes only differences that
   are not listed yet: delete a cell from `unreviewed` or `caps-unreviewed` first.
4. Run the checks above, render the keycaps on all three systems, and look at them.
5. Add the decision here when it answers a question that somebody will ask again.

## Open

- **The Windows layout that the host offers to turn on** (`polyhost/res/os_layouts.json`)
  differs from the reference for 18 languages, for example Dutch, Ukrainian and Maltese. For
  Dutch the keycaps show the Dutch layout and the reference is US-International, so the
  mistake is not always on the host's side. For Tamil the keycaps show `00000449`, which the
  host offers, and the reference names `00020449`. Bengali is corrected (PolyKybdHost#1360).
  The others are not looked into yet.
- **AltGr hints with a digit that no key types:** Persian, Urdu and Kashmiri on Windows, Urdu and
  Kashmiri on Linux, Thai on macOS, Lithuanian (1 to 8) on macOS. With
  **Use Unicode input** the keyboard types these hints itself.
- **Apple Urdu differs between macOS versions:** on macOS 15.8 no key types `1` to `0`. The newer
  dump in `lang/altgr_levels.yaml` has `1` and `5` to `9` on Option. A hint needs a new dump of
  the whole row first (qmk_firmware#586).
- **Shift on the number row of the Indic languages:** Windows types conjuncts, the keycaps show
  `# $ %`.
- **`bo-CN` J and K:** the Shift letters are 42 px tall on a 40 px keycap. Not decided yet.
