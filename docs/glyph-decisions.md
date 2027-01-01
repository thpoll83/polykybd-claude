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
| Windows | `4` | `$` | none | Windows Persian types the Latin digit, and nothing with AltGr |
| Linux | `۴` | `﷼` | `$` | xkb `ir` types these three |
| macOS | `۴` | `$` | none | Option types `۴` again, and a hint does not repeat a legend |

The changes of 2026-12-25 on this page are in the first firmware release after 1.28.10.

**What we found per language, on which system version and date, is in
[`layout-findings.md`](layout-findings.md).** A legend or a reference layout changes only for a
newer version of the system, a wrong reference with a source, or a decision by the maintainer
(maintainer, 2026-12-25). The firmware's CI fails without the dated reason in
`lang/layout_log.yaml`.

## Which layout a keycap follows

1. **The keycap shows what the reference layout types** (maintainer, 2026-12-25), on Windows,
   Linux and macOS: the main, Shift and Caps Lock legend of every key, and what AltGr types
   where a key has a hint. `lang/os_layouts.yaml` names one layout per language and system: on
   Windows the layout Microsoft installs for the language, on Linux the one the host selects,
   on macOS the Apple layout, the PC variant where there is one. An exception needs a written
   reason with the date the maintainer agreed (`lang/legend_os_accept.yaml`), or CI fails.
2. **The column in `key_lut` is Windows, `os_legends.yaml` has the differences** on Linux and
   macOS. One table cannot be right on three systems.
3. **A picture of a printed keyboard is orientation, not the reference.** Slovak keyboards
   print the digits on the number row, and the keycap shows `ľ š č` as the main legend with
   the digit on Shift, because that is what the key types (maintainer, 2026-12-22).
4. **A private character of a layout is shown as the one of Unicode** (maintainer, 2026-12-25).
   Shift+4 of Pashto on Linux types U+E60B, which no font shows. The keycap shows `؋` U+060B,
   and the keyboard types that one with Unicode input.
5. **A pattern over many keys is a decision until the maintainer says otherwise.** Three
   patterns show characters that AltGr does not type, for orientation:
   - the kana on `ja-JP` and `ja-US` (maintainer, 2026-12-22);
   - the Latin letters on Cherokee `ck-US` (maintainer, 2026-12-22);
   - the syllables on Cree `cr-CA`: no system has a Cree layout (maintainer, 2026-12-24).
6. **A legend changed twice in two days needs a written reason.** `ar-MA`, `ar-DZ` and `ar-TN`
   went back and forth, because no file said that they follow Arabic (102) AZERTY. The file is
   `lang/layout_log.yaml` now.

Detail: `docs/lang/os-legends.md` in the firmware.

**The newest version of a system decides** (maintainer, 2026-12-25). A legend that an older
version does not type does little harm. Example: AltGr+Y types the Khmer letter `ឲ` on Windows
11, not on Windows Server 2025. The monthly run therefore reads Windows 11, the newest macOS
that GitHub has, and the xkb of the current Ubuntu LTS.

**Which layout, where a system has several:**

| Language | Reference | Reason |
|---|---|---|
| Dutch | US-International on Windows, `nl` on Linux, Dutch on macOS | each is what the system installs for Dutch. Most keyboards sold in the Netherlands have US keycaps |
| Japanese `ja-JP` on Windows | xkb `jp`, the 106/109-key type | Windows types the symbols of the hardware keyboard type. Our machines have the 101-key type, and `ja-US` is for that one |
| Luxembourgish | the Luxembourgish layout on Windows, Swiss French on Linux and macOS | Swiss French has the same main and Shift characters as the Windows layout. Swiss German differs on three keys |
| The key left of `1` and the key beside Shift on macOS | the keyboard type (ANSI or ISO) that agrees better with the Windows layout | macOS swaps the two keys for an ISO keyboard, and the user chooses the type |
| Hebrew on macOS | Hebrew-PC | the PC variant, as everywhere. It has the same main and Shift characters as Windows |
| Faroese on Windows | Faeroese, not the Danish layout Windows installs | Danish has no `ð` |
| Bengali (India) on Linux | `in(ben)` | see *Digits* |
| Inuktitut `iu-CA` | the syllables on every system; no layout of Windows | Windows types them only with Caps Lock. The host offers to install a layout (not on Windows on ARM), or the keyboard types Unicode (maintainer, 2026-12-25) |
| Inuktitut (Latin) `il-CA` | Naqittaut on Windows, none on Linux and macOS | the layout Windows installs: Latin letters, and the syllables with Caps Lock and AltGr (maintainer, 2026-12-25) |
| Sindhi and Navajo on Windows, Tatar on macOS, and others (`none` in the file) | none | no layout of that system types the letters. The keycaps show the layout that the host installs |
| Kashmiri | Urdu on Windows and Linux, none on macOS | no layout has the Kashmiri letters |

**Cuneiform: Ugaritic `ut-SY` and Old Persian `op-IR`** (a test the maintainer asked for,
2026-12-26; every choice below is *Default* unless it says *Maintainer*). Example, the D key of Old Persian: 𐎭 da, with Shift
𐎮 di, with AltGr the word sign 𐏌 for *country*.

- `ut-SY` follows xkb `ancient(uga)` on every key: the only layout that a system has. Windows
  and macOS have none.
- No system has an Old Persian layout. `op-IR` has the letters of the Keyman keyboard *Old
  Persian* 1.0 (SIL), by sound, with these changes: Shift+M is 𐎷 mi, which the Keyman keyboard
  lacks; the word divider 𐏐 is on the `'` key and `'` on AltGr; the 8 word signs are on AltGr of
  their first sound; a key with one sign types it with Shift too.
- AltGr+1 to AltGr+5 are the numbers 1, 2, 10, 20 and 100. Unicode has only these five, and no
  zero, so AltGr+6 to AltGr+0 are empty. Other numbers repeat signs: 7 is 𐏒𐏒𐏒𐏑.
- Flag (*Maintainer*, 2026-12-26): a white sign on a black flag, 𐎜 for Ugaritic and 𐎱 for Old
  Persian, the first letters of the languages' own names. The keys read `uga` and `peo`. No
  state of today is theirs, so neither its flag nor its country is shown. The flags are our own
  design, not historical ones.
- Caps Lock changes nothing, because the scripts have no capitals. The digits stay 1 to 0.
- The full table with the reasons: `docs/lang/cuneiform.md` in the firmware.

**Runes `fk-SE`, Gothic `gt-UA` and Ogham `og-IE`** (2026-12-27; every choice below is *Default*
unless it says *Maintainer*). Example, the K key of the runes: ᚲ of the Elder Futhark, with Shift
ᚴ of the Younger Futhark.

- Each has the layout that is part of Windows: *Futhark*, *Gothic*, *Ogham*. Linux has
  `ancient(got)` and `ie(ogam)`; what they type instead is in `os_legends.yaml`. The runes have no
  layout on Linux, and macOS has none for any of the three. There the host installs the layout
  of the keycaps, or the keyboard types Unicode.
- Ogham on macOS is the Windows layout, with the same unused keys (*Maintainer*, 2026-12-29).
  Before, those keys had the characters of English (US) there.
- Seven variants of the runes (ᚭ ᚽ ᛆ ᛌ ᛓ ᛙ ᛧ) are not on the keycaps. Windows types them with a
  dead key.
- Flag (*Maintainer* for the design): a white sign on a black flag, as for Ugaritic. ᚠ for the
  runes, 𐌲 for Gothic, and for Ogham the word ᚑᚌᚐᚋ, because one letter is a line with strokes.
- Tags `gem-SE`, `got-UA`, `sga-IE`: the country is the one CLDR gives the script or the language.
  The keys read `gem`, `got` and `sga`.
- All decisions and what was tested: qmk `keyboards/polykybd/docs/lang/ancient-scripts.md`.

**Mongolian script `mn-CN`, Javanese script `jw-ID` and Adlam `ff-GN`** (2026-12-28; every choice
below is *Default* unless it says *Maintainer*). Example, the 6 key of Javanese on Windows: ꧖ at
the left, ꧃ small at the top right for Shift, `6` small below it for AltGr.

- Each has the layout that is part of Windows. Linux has `cn(mon_trad)` and `id(javanese)`,
  macOS has Apple's Adlam layout. What they type instead is in `os_legends.yaml`.
- The Mongolian letters stand upright, as in a column of text. The Noto font has them on the
  side, and `fontconvert -R` turns them.
- Javanese (*Maintainer*, because the keys looked crowded): the Shift letters are small at
  rest. ꧃ ꧄ ꧅ are 35 px wide, not 30, so that their shape stays close to the full-size one.
  The AltGr digits are at half size and at the right edge.
- Javanese: a key shows at most two letters at rest. Where Shift and AltGr both type a letter,
  the AltGr letter shows only while AltGr is held.
- The tags are `mn-Mong-CN`, `jv-Java-ID` and `ff-Adlm-GN`. `jw` is a private code, because
  `jv-ID` is Javanese in Latin letters.
- All decisions and what was tested: qmk `keyboards/polykybd/docs/lang/mongolian-javanese-adlam.md`.

## Brackets in right-to-left languages

**The tables have the character that the key types, and the keyboard draws it mirrored**
(maintainer, 2026-12-25). Example: Shift+9 in Arabic on Windows.

| | |
|---|---|
| the key types | `)` |
| the text shows | `(`, because right-to-left text mirrors a bracket |
| the table has | `)` |
| the keycap shows | `(` |

| Decision | Reason |
|---|---|
| Not the mirrored character in the table | With **Use Unicode input** the keyboard types what the table has. It typed the wrong bracket |
| One rule for all brackets of a language, no list of keys | The tables had both orders, and nobody could say which one was meant |
| A custom language counts as right-to-left when most of its letter keys have a letter of such a script, unless the user chooses *Writing direction* in its settings | The letters do not tell it for a layout with Latin letters without Shift (maintainer, 2026-12-25: a custom language needs a setting for it). The setting needs firmware protocol 56, which is not released yet |

`base/bidi_mirror.h` has the pairs. The host's previews and the keycap tuner draw the same.

## Characters that cannot be seen, and the space bar

- A key that types an invisible character shows its sign in a dotted box, in every language
  (*Maintainer*, 2026-12-29). An AltGr hint does not show one at rest.

| Character | Sign | Source |
|---|---|---|
| `ZWNJ`, `ZWJ` | a line with a T on top, a line with an arc at each end | IEC 60417, 6077-1 and 6077-2 |
| `NBSP` | `⍽` | ISO/IEC 9995-7, U+237D |
| `NNBSP` | a narrow `⍽` between two arrows | our drawing |
| `ZWSP` | a line between two arrows | our drawing |
| `LRM`, `RLM` | a flag to the right, a flag to the left | our drawing |
| `FVS1` to `FVS3` | the digits 1 to 3 | Noto Sans Mongolian |
| `MVS` | a hook | Noto Sans Mongolian. The Unicode chart has the letters MVS |
| `THSP` (U+2009), on Shift+Space of Phags-pa | a narrow `␣` between two arrows, so `NNBSP` without its two hooks | our drawing, *Default*, 2027-01-01 |
| `VS1` (U+FE00), Phags-pa | the digit 1 | as `FVS1`, *Default*, 2027-01-01 |

- The box is 21 pixels wide and high. Every second pixel of an edge is set, and so are the four
  corners. It is never scaled. Lines are 1 pixel wide, and 2 pixels in the digits and in `MVS`.
  The drawings are in `fonts/invisible_signs.py` of the firmware, and
  `invisible_signs_test.py` checks these rules.
- The space bar shows a sign where the layout types something else than a space (*Default*):
  Khmer `ZWSP`, Tibetan and Dzongkha `་`, Persian `ZWNJ` with Shift. AltGr with the space bar
  is not compared.
- A character that no font has gets no legend. Today these are U+20C1 and U+0310.
- A switch key has an empty legend at rest (*Default*, 2027-01-01). In the Linux layouts `cm(mmuock)` (/)
  and `cm(qwerty)` (;) the key types no character: the next key then types its AltGr letter. Example: `;`
  then `a` gives ɛ. Rejected: the sign ⇮ (U+21EE) at rest. A key that types nothing has an empty
  legend on every other layout, and the sign needs a new glyph in a font pack.
- A system layout can type a code point that Unicode has not assigned, or one for private use. Look for
  its meaning before you leave the keycap blank (*Maintainer*, 2027-01-01). Look at the author of the
  layout and the author's fonts, the Unicode proposal of the script, and the letters of the keys beside
  it. Example: Shift+H of the Linux layout for Avestan types U+E100. The layout's author made the font
  Ahuramazda, whose page names U+E100 as the joined letter ah. `snapshot_os_layouts.py` has the list
  (`XKB_PRIVATE`, `NAMED`), and each entry names its source. This adds to the rule *A private character of
  a layout is shown as the one of Unicode* above, which stays. The keycap shows, in this order:
  1. the Unicode character with the same meaning (U+E60B → ؋);
  2. without one, the Unicode letters it is made of, drawn joined. The keyboard types these letters
     (U+E100 → 𐬀𐬵);
  3. for a letter that only a Unicode proposal has, the shape of the proposal at the code point that the
     layout types (gj, rr, xh, zh of Vithkuqi);
  4. nothing, when the meaning is not known (U+FDE1 of Sindhi).

  The legend rules then decide where the character shows: ೞ of Kannada only while Shift is held, because
  CLDR does not have it in the alphabet, and the signs ٖ and ٙ as AltGr hints on `ps-AF` and `uz-AF`,
  but not on `fa-AF`, because Persian does not use them.

## Korean typed by the keyboard

From protocol v58 the keyboard can make the Korean syllables itself (firmware
`docs/features/user-languages.md` → *Korean syllables*). Then 한/영 switches the keyboard, not
the computer, so the keycaps know the mode:

| 한/영 | the R key shows | the R key types |
|---|---|---|
| Hangul | `ㄱ` | `ㄱ`, as part of a syllable |
| Latin | `r` | `r` |

| Decision | Reason |
|---|---|
| In Latin mode the keycaps show en-US | A keycap shows what the key types |
| With the computer's input method the keycaps stay jamo | The keyboard cannot read the mode of the computer |
| The keyboard holds a syllable back until it is complete | A character that was sent early would have to be deleted again with Backspace, and programs react to that (undo steps, search while typing) |
| The jamo that wait are on the status display, drawn at 11x11 px | The keycap jamo at half size made `ㅎ` a filled block |
| On split72 the syllable that was typed last is in a frame at the right end of that row, until the next one is typed (maintainer, 2026-12-30) | On the right, the jamo that wait stay at the left end and do not move. A frame that ends with the next key is visible for one key press only |
| On split42 the frame is below, and left out when a syllable has 5 jamo, such as `괞` (maintainer, 2026-12-30) | The display is 32 px wide, and there is room for two lines of each. `괜` and `찮` have 4 and fit |
| The jamo that wait blink, 530 ms on and off, and start on at each key (maintainer asked for the blink, 2026-12-30) | It shows that the syllable is not typed yet. Fast typing does not flicker, and a new jamo is visible at once |

## Japanese kana typed by the keyboard

From protocol v61 the keyboard makes hiragana from Latin letters (firmware
`docs/features/user-languages.md` → *Japanese kana*): `k` `a` `n` `j` `i` Enter types `かんじ`.

| Decision | Reason |
|---|---|
| The whole text waits until Enter or Space, at most 64 characters (maintainer, 2026-12-31) | Kanji conversion, the next step, needs the whole word. Mozc's dictionary has 1 entry with more than 32 kana |
| Another language or a typing mode without Unicode forgets the text that waits, for Japanese and Korean (maintainer, 2026-12-31) | The text would be typed into whatever window has the focus then. A change between the typing modes 3 and 4 keeps it: the host sends that by itself after a language change |
| The keycaps stay ja-JP, also in Latin mode | They show Latin letters and kana already |
| `KC_IME` shows `英数/かな` on every system | It switches the keyboard, not the computer |
| The status display shows the last 8 kana, drawn at 12x12 px | A split72 row has 105 px, and split42 has four lines of two |
| Only the letters that are no kana yet blink | The kana before them do not change any more |

## Candidates on the keycaps

Built for kanji and Chinese on split72 (protocol v62), not released. Chinese works the same
way (maintainer, 2026-12-31), except for the points under *Chinese*. The host sends ten candidates for the
text that waits, and the keys 1 to 0 show them.

| | the 5 key shows | the 5 key types |
|---|---|---|
| no candidates | its symbol and `5` | `5` |
| candidates, while typing | its main legend and a small candidate. Its small symbol and digit are hidden | its normal character |
| candidates, Intl held | the candidate, large | the candidate |

- One character is 24 px while typing and 36 px with Intl held. Two are 16 px and 32 px each.
- In Japanese and Zhuyin the digits cannot pick a candidate alone: the number row types text.
  In Pinyin and Cangjie they do while letters wait.
- Open: on split42, which key is Intl, with the candidates on the top letter row.

Kanji (maintainer, 2026-12-31):

| Decision | Reason |
|---|---|
| Space types candidate 1, Intl with a number that candidate, Enter the kana | Enter works as before, also without the host app |
| A candidate covers the whole text or only its first words. The rest waits with new candidates | One wrong word in a long sentence is fixed by picking the words from the left |
| Up to 30 candidates on three pages. On page 1: two for the whole text, then eight for the first word | In a test with 30 sentences and words, all could be typed, with 1.4 picks on average |
| Small: 3 or 4 characters are 16 px in two rows. Large: 3 are 24 px, 4 to 6 are 20 px, 7 and 8 are 18 px. A longer one ends with `…`: 4 characters small, 8 large | The width right of the digit is 36 px. Below 16 px the strokes of kanji merge |
| The host draws them with IPAexGothic, 1 bit, at the final size | The keyboard has no room for 6000 kanji. The font packs have a few hundred |
| What the user picked for a reading comes first the next time | The dictionary alone has the right one first in 17 of 30 |

Chinese (built 2027-01-01):

| Decision | Reason |
|---|---|
| zh-CN types Pinyin, zh-TW Zhuyin, zh-HK Cangjie | These are the letters on their keycaps |
| Without the host app the keys go to the computer's input method, as before | The keyboard alone cannot make a character. Kana are text already, Pinyin letters are not |
| What Space does not cover waits again with new candidates. In Japanese it is typed as kana | The rest would be Latin letters or Zhuyin in the text |
| In Zhuyin, Space first is the first tone. After a complete syllable it types candidate 1 | The Windows and macOS input methods use the key in the same way |
| Up to 150 candidates on 15 pages (the page number has 4 bits). *Default*, the maintainer has the numbers below | `shi` has more than 100 characters |
| The digits pick without Intl on zh-CN and zh-HK (maintainer, 2027-01-01) | They are no letters there, and the other input methods do the same |
| While zh-CN types Chinese, it types Chinese signs (maintainer, 2027-01-01): `, . ? ! : ; ( ) \ < > [ ]` become ，。？！：；（）、《》【】 | Chinese text uses them. The keycap shows 。、《》【】, because these look different |
| zh-HK does the same without `[ ]` (*Default*) | Its keycaps have 【】 on Shift of these keys |
| `.` `,` `:` stay Latin directly after a digit (maintainer, 2027-01-01): `1.5`, `1,000`, `12:30`. The status display shows `1.5` in a frame meanwhile, in the row of the text that waits | A number would get 。 in it. The three signs alone are single pixels at this size and were hard to see |
| The `.` keycap changes from 。 to `.` after a digit only when no other key follows for 300 ms (*Default*) | The change redraws all keycaps, 50 to 107 ms. While a number is typed fast, nothing is redrawn |
| Quotes, `$`, `^` and `_` stay Latin, and so does every sign in English (*Default*) | A Chinese quote needs to know if it opens or closes |
| `KC_IME` shows `中/英` while the keyboard types Chinese, drawn by hand, 46x20 px like `한/영` | It switches the keyboard, not the computer |
| The status display shows Zhuyin and Cangjie letters at 12x12 px. Zhuyin is drawn by hand after Noto Sans TC, Cangjie is from the Shinonome font (public domain) | Noto Sans TC loses strokes at 12 px. WenQuanYi has good ones but is GPL-2-only |
| The host draws the candidates of zh-CN and zh-HK with Noto Sans SC | It has 30,890 characters in 6 MB, traditional ones too. They have the shapes of mainland China (骨, 直) |
| zh-TW has its own font (maintainer, 2027-01-01): Noto Sans TC, cut to the 16,296 characters of its word list, 3.6 MB to download | Taiwan writes 骨 and other characters differently. The list has only characters of this font: it has all of Big5, and rare ones outside Big5 are not offered. Where OpenCC replaces a Big5 character (污 by 汙), the list has both |
| The word lists come from Rime (LGPL-3) and OpenCC (Apache-2.0). The host downloads them with the font the first time it needs them (maintainer, 2027-01-01): 9 MB for zh-CN and zh-HK, 6 MB for zh-TW | The host stays small, and no Rime program is needed. The files are `public/ime/chinese-words-2.zip` and `chinese-tw-2.zip` in polykybd-docs |

What 150 means, when one character is typed alone by its syllable:

| | Everyday characters | On page 1 | On pages 2 to 15 | Behind page 15 |
|---|---|---|---|---|
| Pinyin | 3,755 | 2,315 | 1,435 | 4 (硷 锨 缉 肄) |
| Zhuyin | 5,401 | 4,585 | 808 | 0 |

One Pinyin character (乾) and eight Zhuyin characters do not have that reading in the lists. A
character behind page 15 comes with a word that contains it.

First candidate right: 10 of 12 sentences in Pinyin, 12 of 12 in Zhuyin. In Pinyin all 12 are
among the first ten.

Libraries tried on 2026-12-31, with 12 sentences for each language. "Right" is the first
candidate:

| Language | Library | Right |
|---|---|---|
| Japanese | mozcpy 0.3.0 | 7 of 12, at most 2.5 ms, 78 MB of RAM |
| Chinese, Pinyin | Rime | 10 of 12 |
| Chinese, Zhuyin | Rime | 12 of 12 |

The Rime program is not used: only its word lists, whose licenses are checked.

## Digits

The main legend is the digit that the key types without a modifier. The other digit is a
hint only where AltGr types it.

| Language | Windows | Linux | macOS |
|---|---|---|---|
| Kurdish `ku-IQ` | `١`, hint `1` (K) | `١`, hint `1` | `١`, hint `1`, and `1` with Caps Lock |
| Hindi `hi-IN` | `1`, hint `१` | `१`, hint `1` | `१`, and `1` with Caps Lock |
| Telugu, Gujarati, Punjabi, Kannada, Malayalam, Odia | `1`, hint: the native digit | the native digit, hint `1` (K) | the native digit, and `1` with Caps Lock |
| Marathi, Bengali (India), Assamese | the native digit, hint `1` ((K) for the last two) | the native digit, hint `1` ((K) for the last two) | the native digit, and `1` with Caps Lock |
| Tamil `ta-IN` | `1` | `1` | `1` |
| Mongolian `mn-MN` | `№`, and `1` with Shift | `1` | `№`, and `1` with Shift or Caps Lock |
| Amharic, Tigrinya | `1`, hint `፩` (no Windows layout) | `፩`, hint `1` (K) | `1` |
| Arabic (101), 15 layouts | `1` | `1`, hint `١` | `١`, and `1` with Caps Lock |
| Urdu `ur-PK` | `1` | `1` | `۱`, hint `1` |
| Sindhi `sd-PK` | `1` | `1` | `۱` |
| Persian `fa-IR` | `1` | `۱` | `۱` |
| Bengali `bn-BD` | `1`, hint `১` | `১`, hint `1` (K) | `১`, and `1` with Caps Lock |
| Vietnamese `vi-VN` | accent or letter, hint `1` | accent or letter, hint `1` (K) | accent or letter, hint `1` |

(K): the keyboard types this digit itself, see below.

(Maintainer, 2026-12-24, qmk_firmware#583 to #586, and 2026-12-25 for the hints that no key
typed.) On Persian Linux the Shift and AltGr legends of the row follow xkb too, otherwise one
key would mix two layouts.

**Bengali `bn-BD` on Linux** follows xkb `in(ben)`, Bengali InScript, and the host selects that
layout (`polyhost/input/xkb_variants.py`, PolyKybdHost#1361) when it is in the user's list of
layouts. Otherwise it uses `bd`, if the list has that one. The keycap letters are those of
`in(ben)`. The default `bd` layout types another character on 32 keys: the J key shows `র` and
types `ক` there. On macOS the reference is a measurement on macOS 26.7, not CLDR 42: CLDR has
Option for the digits `1` to `0`, macOS 15 and 26 have Caps Lock.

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
   **[**, Sinhala on Linux **W** and **Z**, Tamil on macOS **R**, and all Javanese letters
   (`jw-ID`). Javanese has its own small font for this, because halved strokes run together.
   Also all letters of the 15 Devanagari and Bengali layouts, Shift and AltGr, at 20 px
   (maintainer, 2026-12-30, for `hi-IN` `mr-IN` `ne-NP` `sa-IN` `kq-IN` `bx-IN` `dg-IN` `mq-IN`
   `jh-IN` `jk-IN` `sd-IN` `bn-IN` `bn-BD` `as-IN` `mb-IN`). Three large letters on a key
   touched. Example, P in Hindi: ज large, झ small at the top right, ज़ small below it, and झ
   large while Shift is held. 17 px was hard to read, and 22 px moved the letters beside each
   other. Detail: `qmk_firmware/keyboards/polykybd/docs/lang/indic-hints.md`. The other Indian
   scripts are not decided.
   The same for the Shift letters of Burmese (`my-MM`) and Mon (`mw-MM`), at 20 px (*Maintainer*,
   2026-12-30): `qmk_firmware/keyboards/polykybd/docs/lang/burmese-mon-hints.md`. *Default*, 2026-12-31:
   Shan (`hn-MM`) follows them. *Maintainer*, 2026-12-31, from pictures of four sizes: Tai Lü (`tu-CN`)
   has large letters of 26 px with Shift and AltGr letters of 17 px, and Hmong (`hm-US`) and Wancho
   (`wn-IN`) have Shift letters of 20 px: `qmk_firmware/keyboards/polykybd/docs/lang/language-set-16.md`.
   *Default*, 2026-12-31: Shift+**A** of Buginese (`bu-ID`) has 3/4 of the size, because it touched the
   large letter: `qmk_firmware/keyboards/polykybd/docs/lang/language-set-17.md`.
   *Maintainer*, 2026-12-31, from pictures: the three syllabic layouts of Inuktitut (`iu-CA`, `nt-CA`,
   `nk-CA`) show all Shift letters, digits and signs cut to half (`\x10\x1C`) at the top right corner,
   because the keycaps were too crowded. Letters drawn for 16 px have clearer loops but thinner lines,
   and were not chosen. Low signs (`: " _ = ~ '`) keep their size. Their AltGr hints are at half size
   on all keys.
   *Default*, 2027-01-01: Glagolitic (`cl-BG`), Avestan (`ae-IR`), Old Turkic (`ok-MN`), Phags-pa (`pg-CN`)
   and Marathi in Modi script (`mv-IN`) have Shift letters of 20 px,
   because two large letters fill the keycap. 20 px is the size chosen for Hindi, where 17 px was hard to
   read and 22 px moved the letters beside each other. No other size was compared for these five:
   `qmk_firmware/keyboards/polykybd/docs/lang/language-set-19.md`.
3. **Only while Shift is held** (`\x19`) when the preview does not help at rest: the Latin
   capitals on Hebrew and Yiddish, the subjoined consonants on Dzongkha, Sinhala on Linux
   **Q**, the joined letters that the Indic layouts type with Shift and a digit (`र्`), and a
   key where the preview would touch the AltGr hint (Tamil on macOS **C**, **E**, **Z**).
   The same for a Shift key that types the main legend again (the digits of Bengali `bn-BD`
   on Linux): the firmware leaves out such a preview by itself only for the cells of
   `key_lut`, not for those of `os_legends.yaml`.

4. **Only while Shift is held where the Shift letter looks like the main letter** (maintainer,
   2026-12-29). The preview at rest is for a letter that is really different. In Devanagari
   these are the letters with a dot below:

   | Key | Main and Shift letter | Pixels they share |
   |---|---|---|
   | V | न ऩ | 94 % |
   | `/` | य य़ | 91 % |
   | J | र ऱ | 86 % |
   | H (keeps its preview) | प फ | 65 % |

   The same for a letter that is the main letter, turned: ꓮ ꓯ on A of Lisu (`lz-CN`, 15 keys,
   maintainer, 2026-12-31). The tone marks on its other keys keep the preview.

   The rule is in Hindi, Marathi, Sanskrit, Konkani, Bodo, Dogri and Maithili. A vowel letter
   that contains the vowel sign of its key (ा आ) keeps its preview, because it is much more
   than the sign. *Default*: Telugu ప ఫ and Kannada ಡ ಢ share about 90 % and keep theirs,
   because both are common letters.
5. **A letter that differs only by a dot or a line is not shown at rest in Inuktitut** (maintainer,
   2026-12-31; `iu-CA`, `nt-CA`, `nk-CA`). ᖐ on AltGr is ᖏ with a dot: it shows while AltGr is held
   (`repeats: held` in `lang/altgr_use.yaml`). ᒋ on Shift+**Q** and ᐱ on Shift+**W** show while Shift is
   held (`\x19`). Example, the Q key: ᖏ at rest, ᒋ with Shift, ᖐ with AltGr.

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
   On the eleven Sámi layouts the small AltGr letters come from a font of 17 px: cut to half, õ looked
   like ð and ǩ like k with a bar. On Burmese and Mon the Latin letters are cut to half
   (*Maintainer*, 2026-12-30). Shan follows them (*Default*, 2026-12-31).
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

`python3 lang/shift_altgr.py --rest` prints the keys: 136 in 35 languages. For 16 keys we decided
against it. They show the character only while Shift is held:

| Character | Language | Reason |
|---|---|---|
| `ॐ` `ૐ` `ੴ` | Hindi, Marathi, Gujarati, Punjabi | religious text only |
| `ऽ` `ಌ` `ೡ` `ఌ` `ౡ` | Marathi, Kannada, Telugu | Sanskrit only |
| `৴` `৸` | Bengali (Bangladesh), macOS | signs for the old currency |
| `¦` | English, Welsh and Scottish Gaelic, Linux | printed on British keyboards, but not used in text |

How often a letter is used is in `lang/altgr_usage.yaml` of the firmware, one hand-written
sentence per language.

## Unused keys

A key on which the layout has no character shows the US character with every other line dark
(maintainer, 2026-12-29). Example: Q of Ol Chiki on Windows shows a striped `q`. An empty keycap
looked like a fault.

| Decision | Reason |
|---|---|
| The key still types nothing | the keycap shows what the layout types; the stripes say that this is nothing |
| Unused means: nothing alone, with Shift, with AltGr or with both | a key that has only a Shift or an AltGr character shows that one |
| The picture stays the same while Shift or AltGr is held | *Default.* There is nothing to show for them |
| A key that types only with Caps Lock is unused while Caps Lock is off | *Default.* macOS has seven, for example Z of Hindi |
| The bracket of the US key is not mirrored in a right-to-left language | *Default.* It is the character printed on a US keyboard |

⚠️ Check for a dead key before you call a key unused. A of Amharic on Linux looked empty because
the reader of the layouts did not know the dead vowels. Detail: `docs/lang/os-legends.md` →
*Unused keys* in the firmware.

## Accents, marks and glyph shapes

1. **A dead key shows its accent as one character**, `^` and not `ˆ` or `◌̂`, and has no sign
   that says "dead" (maintainer, 2026-12-22). A key that types a combining mark itself shows
   it on the dotted circle `◌`.
2. **The accent of a dead key is drawn 14 px instead of 3 to 5 px**, because it is the only
   legend of the key (maintainer, 2026-12-22, chosen from previews).
   The dead vowels of Amharic and Tigrinya on Linux show the vowel itself (ኧ ኡ ኢ ኣ ኤ እ ኦ, with
   Shift ኳ ኴ ኵ), and iota, psili and dasia of polytonic Greek on Linux show their accent
   (maintainer, 2026-12-29). With **Use Unicode input** the keyboard composes them: ኣ, then ለ,
   gives ላ.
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
| CLDR **42**, `keyboards/windows` and `keyboards/osx` | the accents that a dead key makes, for the host's list of letters | the last release with one file per system |
| CLDR **49**, alphabets, quotation marks, currency | which AltGr characters a language uses (`lang/cldr_writing.yaml`) | current data |
| CLDR **Keyboard 3.0** (13 files in release 49) | import into a custom language in the host | one layout per language, not per system: it cannot be the reference for our legends |
| `ToUnicodeEx` on Windows 11 (GitHub's ARM machine; the same as a Windows 11 PC on 2026-12-25) | what Windows types | the system itself. CLDR 42 is wrong where Caps Lock acts on AltGr only |
| `UCKeyTranslate` on macOS 26.7.3 (GitHub's Intel machine, 2026-12-25) | what macOS types | the system itself. CLDR 42 has older layouts |
| xkb through libxkbcommon | what Linux types | the library that Linux itself uses |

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
| `lang/scripts/check_legends_os.py` | a legend that the reference layout does not type, on Windows, Linux and macOS; an exception that is gone or has no date | firmware CI |
| `lang/tests/os_layout_rules_test.py` | a missing legend, a cell in a row that is never drawn | firmware CI |
| `lang/scripts/check_layout_log.py` | a reference layout that changed, or types something else, without a dated reason and the tested version; a return to an earlier layout | firmware CI |
| `lang/scripts/snapshot_os_layouts.py` | a layout that is not the one Microsoft installs, the host selects, or Apple's PC variant, without a `why` | with the workflow below |
| `lang/scripts/check_layout_letters.py` | a reference layout that cannot type a letter of its language | firmware CI |
| `.github/workflows/polykybd-os-layouts.yml` | a stored layout that differs from what Windows, macOS, xkb or Microsoft's list have today | every month |
| `lang/tests/check_legends_test.py` | a check that no longer reports a mistake | firmware CI |
| `lang/tests/altgr_use_test.py` | a hint that repeats a legend, a decision without a reason, a rare character shown at rest | firmware CI |
| `lang/tests/shift_altgr_test.py` | a wrong hint while Shift is held, a striped hint on a key that has an AltGr hint | firmware CI |
| `lang/tests/altgr_digits_test.py` | a digit that the keyboard types where the layout has one, and the reverse | firmware CI |
| `lang/tests/shift_preview_test.py` | a preview dropped or kept by mistake | firmware CI |
| `lang/tests/typed_legends_test.py` | the keyboard types something else than the layout, when it types the legend itself | firmware CI |
| `dev/tools/check_glyph_coverage.py` | a character that no font has | firmware CI |
| `cog --check` | generated tables that do not match their YAML files | firmware CI |
| host `tests/input/os_layout_contract_test.py` | the lists that the host selects and offers a layout from name another one than the reference. It does not run the selection: `tests/input/input_helper_fold_test.py` does, for some languages | host CI |
| host `tests/services/builtin_layout_os_test.py` | the layout that the host makes of the keycaps types something else than the system's own | `scripts/run_tests.py --firmware` |
| host `tests/tools/oled_preview_hint_pair_test.py` | legends that overlap, on every key, layout and system | `scripts/run_tests.py --firmware all` |
| `check_mirrors.sh` (skill `check-mirrored-artifacts`) | different copies of a file that both repos have | by hand |

**What no check covers:**

- The 53 entries marked `none` or `not_compared` in `lang/os_layouts.yaml`. 43 of them are
  languages whose letters no layout of that system types: there the host installs a layout made
  of the keycaps, so the two agree. The other 10 are input methods (Korean, Chinese, Japanese
  on macOS) and Japanese on Windows.
- A setting of the machine that is measured, such as the hardware keyboard type. It changed what
  Windows types in Japanese, and only the older decision for `ja-JP` showed the mistake.
- AltGr with the space bar.
- An older version of a system than the one that was measured: a legend can be there that this
  version does not type.
- Whether a legend is readable. Render it (`PolyKybdHost/tools/oled_preview.py`) and look at it.

## Changing a legend

1. Read the language in [`layout-findings.md`](layout-findings.md) and `lang/layout_log.yaml`,
   the reference in `os_layouts.yaml`, and `check_legends_os.py --history` for the cell.
2. Never write a legend by hand because "the OS types something else". Correct
   `os_layouts.yaml` when the layout there is wrong, then let `gen_os_legends.py --write` and
   `gen_altgr_hints.py` write the cells, and run `dev/scripts/run_cog.sh`. Steps:
   `docs/lang/os-legends.md`. Add the entry with the date, the tested version and the reason to
   `layout_log.yaml`.
3. For a cell that must differ, ask the maintainer, then record it with
   `check_legends_os.py --accept <reason> --only <language> --why "<text>"` and write the date in
   `confirmed`.
4. Run the checks above, render the keycaps on all three systems, and look at them.
5. Add the decision here when it answers a question that somebody will ask again.

## Open

- **`bo-CN` J and K:** the Shift letters are 42 px tall on a 40 px keycap. Not decided yet.
