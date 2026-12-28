# Layout findings: what each system types, and what we changed

Read this page before you change a keycap legend or a reference layout. It records what we
measured, on which system, on which date, and what we changed because of it. The rules are in
[`glyph-decisions.md`](glyph-decisions.md).

**Example: the A key in Nepali (`ne-NP`).** The keycap showed `ो` on every system. The
measurement of 2026-12-25 says:

| System | Reference layout | Tested on | A types |
|---|---|---|---|
| Windows | Nepali `00000461` | Windows 11 25H2 | `ब` |
| Linux | `np` | xkeyboard-config 2.46 | `ा` |
| macOS | `Nepali` | macOS 26.7.3 | `ब` |

So the keycap now shows `ब`, `ा` and `ब`.

## When a legend may change

A legend is a copy of what the reference layout types. It changes for one of three reasons
only (maintainer, 2026-12-25):

1. **A newer version of the system types something else.** Add the version, the date and the
   change to `versions` in `lang/layout_log.yaml` of the firmware.
2. **The reference layout is wrong**, and a source says so: Microsoft's list, the layout that
   the host selects, or a measurement. Add the date, the tested version and the reason to
   `layouts` in the same file.
3. **The maintainer decides it.** Write the date.

"It looks better" and "another table has it" are no reasons. `lang/scripts/check_layout_log.py`
runs on every firmware pull request. It fails when a reference layout, or what it types, is
changed without a new entry, and when a language goes back to an earlier layout without a newer
version of the system or a dated decision by the maintainer.

## What was measured

All measurements are of 2026-12-25. The keycaps follow the systems in bold, the newest version of
each that we could measure.

| System | Version | Read with | Layouts |
|---|---|---|---|
| **Windows 11** | 25H2, build 26200.10251, GitHub runner `windows-11-arm` | `ToUnicodeEx` | 218 |
| Windows 11 | the maintainer's PC | the same script | 218, no difference to the runner |
| Windows Server 2025 | 24H2, build 26100.34034, GitHub runner `windows-2025` | the same script | 217 |
| **macOS 26** | 26.7.3, build 25G342, GitHub runner `macos-26-intel` | `UCKeyTranslate` | 249 |
| macOS 15 | 15.8.3, build 24H241, GitHub runner `macos-15` | the same script | 242 |
| **Linux** | xkeyboard-config 2.46, GitHub runner `ubuntu-26.04` | libxkbcommon 1.13.1 | the 142 that we use |
| Linux | xkeyboard-config 2.41 (Ubuntu 24.04 LTS) and 2.48 (Ubuntu 26.10) | libxkbcommon 1.6.0 | the same 142 |
| Microsoft's list of the layout per language | read on 2026-12-25 | [the page](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/default-input-locales-for-windows-language-packs) | |

**What differs between the versions:**

| From → to | Language | Change |
|---|---|---|
| Windows Server 2025 → Windows 11 | Khmer `km-KH` | AltGr+Y types `ឲ` |
| Windows Server 2025 → Windows 11 | none | new layout `00030401` Arabic (101, Legacy). Arabic (101) types the Riyal sign U+20C1 with AltGr+S, the Legacy one does not. No font of the keyboard has the sign |
| xkb 2.41 → 2.46 | Ukrainian `uk-UA` | AltGr+U types `ґ` |
| xkb 2.41 → 2.46 | Greek `el-GR`, `gp-GR` | AltGr+9 types `¦`, AltGr+\\ types `¬`; Shift+AltGr types other characters on seven keys |
| libxkbcommon 1.6 → 1.13 | Georgian `ka-GE` | Caps Lock types the Latin capital that Shift types, and a Georgian capital on the seven keys without one: `Ც` `Ჯ` `Რ` `Ს` `Ტ` `Წ` `Ზ`. Programs on X11 ignore Caps Lock there |
| libxkbcommon 1.6 → 1.13 | `az-AZ`, `el-GR`, `gp-GR`, Belgian, Senegalese | Caps Lock types `İ` for `i`, `I` for `ı`, `Σ` for `ς`, `Μ` for `µ` |
| macOS 15 → 26 | Urdu `ur-PK` | a new layout: 45 keys differ. It types the same as Windows on 21 of 92 characters, before on 10 |
| macOS 15 → 26 | Lithuanian `lt-LT` | Option types the digits, before accents that Lithuanian does not use. `0` types `“` |
| macOS 15 → 26 | Kazakh `kk-KZ` | `[` and `]` changed places, Option+N types `₸`, Option+T types `€` |
| macOS 15 → 26 | `hi-IN` `mr-IN` `bn-IN` `bn-BD` `gu-IN` `pa-IN` `as-IN` `or-IN` `ta-IN` `en-IN` | the `` ` `` key types `₹`. Kannada, Malayalam and Telugu type it with Option |
| macOS 15 → 26 | English (New Zealand) `en-NZ` | the layout `NewZealand` is new. macOS 15 has none |
| xkb 2.46 → 2.48 | Spanish `es-ES`, Asturian `at-ES` | Shift+AltGr on `[` `'` `;` changes. **Not in the tables yet**: it comes with the next Ubuntu LTS |

## A machine can show the wrong layout

**Japanese on Windows (2026-12-25).** Windows types other symbols for the 101-key and for the
106/109-key hardware type, in the same layout `00000411`.

| Key | 101-key type, what our machines have | 106/109-key type |
|---|---|---|
| `=` | `=` `+` | `^` `~` |
| `[` | `[` `{` | `@` `` ` `` |

GitHub's machines and the maintainer's PC have the 101-key type, so the measurement shows the
symbols of `ja-US`. `ja-JP` is for the 106/109-key type (decided in October 2026). Its Windows
column is therefore marked `not_compared`, follows xkb `jp`, and a test keeps it
(`JapaneseTest` in `lang/tests/os_layout_rules_test.py`). CLDR 42 has the 101-key type too.

**The keyboard type on macOS (2026-12-25).** macOS swaps the key left of `1` and the key beside
left Shift when it takes a keyboard for an ISO one. The user chooses the type, so both are right.
The keycaps have the type whose two keys agree better with the Windows layout of the language.
Examples:

| Language | Left of `1` | Beside Shift | Because Windows has |
|---|---|---|---|
| German `de-DE` | `^` `°` | `<` `>` | the same two keys |
| US English `en-US` | `` ` `` `~` | `§` `±` | `` ` `` `~` left of `1` |
| Russian `ru-RU` | `ё` `Ё` | `ё` `Ë`, with a Latin `Ë` | `ё` `Ё` left of `1` |
| Ukrainian `uk-UA` | `\` `/` | `ґ` `Ґ` | `ґ` `Ґ` beside Shift |
| Tamil `ta-IN` | `₹` `~` | nothing | nothing beside Shift |

The check must not choose the type by the legends. It did so on the first day, and a wrong
legend confirmed itself: `₹` of Tamil was on the key beside Shift.

## Reference layouts that changed

All on 2026-12-25. The entry of each language is in `lang/layout_log.yaml`. The macOS choices
were made on macOS 15.8.3 and checked again on macOS 26.7.3. Only New Zealand changed.

| System | Languages | Before → now | Tested on | Reason |
|---|---|---|---|---|
| Windows | `sm-WS` `to-TO` `rr-CK` | none → Hawaiian `00000475` | Windows 11 25H2 | Hawaiian types the long vowels and the ʻ of the language; Microsoft lists no layout for it |
| Windows | `fo-FO` | Danish `00000406` → Faeroese `00000438` | Windows 11 25H2 | Microsoft installs Danish, which has no ð; Windows has a Faeroese layout |
| Windows | `se-NO` `se-SE` `se-FI` | Norwegian with Sami `0000043b` → Sami Extended Norway `0001043b` (`se-NO`); Swedish with Sami `0000083b` → Sami Extended Finland-Sweden `0002083b` (`se-SE`); Finnish with Sami `0001083b` → Sami Extended Finland-Sweden `0002083b` (`se-FI`) | Windows 11 25H2 | The national layout has the Sámi letters on AltGr; this one types them without it, as Linux and macOS do |
| Windows | `sd-PK` | Urdu `00000420` → none | Windows 11 25H2 | Microsoft installs Urdu, which does not type the Sindhi letters |
| Windows | `ks-IN` | none → Urdu `00000420` | Windows 11 25H2 | Urdu, which Microsoft installs for Kashmiri, and Linux uses too. No layout has all Kashmiri letters |
| Windows | `yi-IL` | none → Hebrew (Standard) `0002040d` | Windows 11 25H2 | Hebrew (Standard) types װ ױ ײ with AltGr |
| Windows | `zg-MA` | none → Tifinagh (Basic) `0000105f` | Windows 11 25H2 | The Windows layout for Tifinagh (Basic) |
| Windows | `nq-GN` | none → N’Ko `00090c00` | Windows 11 25H2 | The Windows layout for N'Ko |
| Windows | `ny-MW` `sn-ZW` `rn-BI` `st-LS` `tp-PG` `bi-VU` `ch-GU` `mh-MH` | none → US `00000409` | Windows 11 25H2 | US, as on Linux. It types every letter of the language |
| Windows | `lg-UG` | none → US `00000409` | Windows 11 25H2 | US, as on Linux and macOS. It has no ŋ, and Windows has no layout for Luganda |
| Windows | `sc-IT` `kw-GB` | none → Italian `00000410` (`sc-IT`); none → United Kingdom `00000809` (`kw-GB`) | Windows 11 25H2 | The layout of the country. It types every letter of the language |
| Windows | `gv-IM` | none → United Kingdom `00000809` | Windows 11 25H2 | The layout of the country, as on Linux and macOS. It has no ç, and Windows has no layout for Manx |
| Linux | `ur-PK` | `pk` → `pk(urd-nla)` | xkeyboard-config 2.46 | urd-nla has 47 of the 48 keys of the Windows layout, the default pk has 21 |
| Linux | `en-CA` `cr-CA` | `ca` → `us` | xkeyboard-config 2.46 | ca is the French layout of Canada (é on the slash key); Windows installs US for English (Canada), and Cree types on it |
| Linux | `lb-LU` | `ch` → `ch(fr)` | xkeyboard-config 2.46 | Luxembourg uses the Swiss French layout, and Microsoft installs it for French (Luxembourg). The Luxembourgish layout of Windows has 92 of 92 base and Shift characters of ch(fr), and 86 of ch, which is Swiss German |
| macOS | `fr-FR` `ty-PF` `fr-CD` `fr-CI` `fr-CM` `fr-SN` `fr-MG` `fr-NC` `br-FR` `ar-SA` `ar-EG` `ar-IQ` `ar-AE` `ar-SY` `ar-JO` `ar-LB` `ar-YE` `ar-KW` `ar-OM` `ar-PS` `ar-QA` `ar-BH` `ar-SD` `ar-LY` | `French` → `French-PC` (`fr-FR` `ty-PF` `fr-CD` `fr-CI` `fr-CM` `fr-SN` `fr-MG` `fr-NC` `br-FR`); `Arabic` → `ArabicPC` (`ar-SA` `ar-EG` `ar-IQ` `ar-AE` `ar-SY` `ar-JO` `ar-LB` `ar-YE` `ar-KW` `ar-OM` `ar-PS` `ar-QA` `ar-BH` `ar-SD` `ar-LY`) | macOS 15.8.3 | The PC variant, as for every language where Apple has one |
| macOS | `it-IT` | `Italian` → `Italian-Pro` | macOS 15.8.3 | The Apple layout "Italian" is QZERTY, the typewriter order; Italian-Pro is QWERTY like Windows and xkb |
| macOS | `he-IL` | `Hebrew` → `Hebrew-PC` | macOS 15.8.3 | The PC variant, as for every language where Apple has one: 92 of 92 base and Shift characters of the Windows layout, Hebrew has 62 |
| macOS | `en-NZ` | `NewZealand` → `US` | macOS 15.8.3 | macOS 15 has no layout NewZealand. US and Maori type the same without Option, and English needs no macrons |
| macOS | `en-NZ` | `US` → `NewZealand` | macOS 26.7.3 | The layout of the country |
| macOS | `cr-CA` `tt-RU` `ba-RU` `wo-SN` | `US` → none (`cr-CA`); `RussianWin` → none (`tt-RU` `ba-RU`); `French` → none (`wo-SN`) | macOS 15.8.3 | No Apple layout types the letters of the language; the host installs one made of the keycaps |
| macOS | `gu-IN` `Gujarati`, `pa-IN` `Gurmukhi`, `as-IN` `Assamese`, `ti-ER` `Geez-QWERTY`, `ti-ET` `Geez-QWERTY`, `sd-PK` `Sindhi`, `ug-CN` `Uyghur`, `yi-IL` `Hebrew-PC`, `kn-IN` `Kannada`, `ml-IN` `Malayalam`, `or-IN` `Oriya`, `si-LK` `Sinhala`, `km-KH` `Khmer`, `lo-LA` `Lao`, `my-MM` `Myanmar`, `bo-CN` `Tibetan-QWERTY`, `dz-BT` `Dzongkha`, `dv-MV` `Dhivehi-QWERTY`, `zg-MA` `Tifinagh-AZERTY`, `nq-GN` `NKo`, `kl-GL` `Danish`, `gd-GB` `British-PC`, `se-SE` `Sami-PC`, `se-FI` `Sami-PC`, `ak-GH` `Akan`, `tn-BW` `US`, `kb-DZ` `Kabyle-AZERTY`, `om-ET` `US`, `mg-MG` `French-PC`, `ny-MW` `US`, `sn-ZW` `US`, `rn-BI` `US`, `st-LS` `US`, `lg-UG` `US`, `ln-CD` `French-PC`, `tp-PG` `US`, `bi-VU` `US`, `ch-GU` `US`, `mh-MH` `US`, `rr-CK` `Maori`, `cv-RU` `Chuvash`, `fy-NL` `Dutch`, `co-FR` `French-PC`, `sc-IT` `Italian-Pro`, `kw-GB` `British-PC`, `gv-IM` `British-PC` | none → the layout named here | macOS 15.8.3 | First choice: the Apple layout of the language, else the one of the country |

## Legends that changed

The keycaps of firmware 1.29.2 (never released) compared with the systems, on 2026-12-25. Only
a few examples per language are here. All cells:
`git diff 3961b4290cd -- keyboards/polykybd/lang/lut keyboards/polykybd/lang/os_legends.yaml`
in the firmware.

- ZWNJ, ZWJ, ZWSP, NBSP, LRM and RLM are invisible characters, shown by their short name.
- "ISO key" is the key that European keyboards have between left Shift and Z.
- "Nothing" before the arrow means that the keycap had no legend. After the arrow it means that
  the system types nothing there.
- Not in the tables: the brackets of right-to-left languages. The tables now have the bracket
  that the key types, and the keyboard draws it mirrored as before.

### Windows

Tested on Windows 11 25H2, build 26200.10251, 2026-12-25. 968 legends in 104 languages, and
Inuktitut, which has its own section below.

| Language | Keys | Examples: before → what the system types |
|---|---|---|
| `ne-NP` | 48 | A: `◌ो` → `ब`, B: `व` → `द`, C: `म` → `अ` |
| `nq-GN` | 48 | A: `◌߫` → `ߏ`, B: `ߓ` → `◌߬`, C: `ߗ` → `ߵ` |
| `hy-AM` | 46 | A: `ջ` → `ա`, B: `զ` → `բ`, C: `չ` → `ց` |
| `ta-IN` | 46 | A: `◌ோ` → `அ`, B: `வ` → `ங`, C: `ம` → `ஒ` |
| `fa-IR` | 35 | M: `پ` → `ئ`, \\: `\` → `پ`, `` ` ``: `` ` `` → `÷` |
| `my-MM` | 26 | Caps Lock+A: `ဗ` → `◌ေ`, Caps Lock+B: `ယ` → `ဘ`, Caps Lock+C: `ဃ` → `ခ` |
| `se-NO` | 24 | -: `-` → `+`, =: `=` → `\`, /: `/` → `-` |
| `nl-NL` `fy-NL` | 17 | -: `/` → `-`, =: `°` → `=`, \[: `◌̈` → `[` |
| `bn-IN` | 14 | Z: `z` → nothing, \\: `\` → nothing, `` ` ``: `` ` `` → `॥` |
| `ps-AF` | 14 | Z: `ۍ` → `ئ`, `` ` ``: `` ` `` → ZWJ, Shift+B: nothing → ZWNJ |
| `ur-PK` `ks-IN` | 14 | Shift+M: nothing → RLM, Shift+V: nothing → LRM, Shift+X: nothing → ZWNJ |
| `as-IN` | 13 | Z: `z` → nothing, \\: `\` → nothing, `` ` ``: `` ` `` → `॥` |
| `pa-IN` | 13 | Z: `z` → nothing, =: `=` → nothing, \\: `\` → nothing |
| `se-SE` `se-FI` | 13 | AltGr+A: `á` → `â`, AltGr+B: `ʒ` → nothing, AltGr+C: `č` → nothing |
| `bn-BD` | 12 | Z: `z` → nothing, \\: `\` → nothing, `` ` ``: `` ` `` → nothing |
| `mr-IN` | 11 | Z: `◌ॆ` → nothing, `` ` ``: `◌ॊ` → nothing, Shift+B: `ऴ` → nothing |
| `kn-IN` | 10 | \]: `◌಼` → nothing, \\: `\` → nothing, Shift+X: `◌ಁ` → nothing |
| `lo-LA` | 10 | Shift+A: nothing → `◌ັ້`, Shift+B: nothing → `◌ຶ້`, Shift+N: nothing → `◌ື້` |
| `te-IN` | 10 | \]: `◌఼` → nothing, \\: `\` → nothing, Shift+B: `ఴ` → nothing |
| `gu-IN` | 9 | Z: `z` → nothing, `` ` ``: `` ` `` → nothing, Shift+3: `#` → `◌્ર` |
| `or-IN` | 9 | \\: `\` → nothing, `` ` ``: `` ` `` → nothing, Shift+3: `#` → `◌୍ର` |
| `hi-IN` | 7 | Shift+3: `#` → `◌्र`, Shift+4: `$` → `र्`, Shift+5: `%` → `ज्ञ` |
| `km-KH` | 7 | space bar: space → `◌្`, Shift+G: nothing → `◌ុះ`, Shift+J: nothing → `◌ុំ` |
| `ku-IQ` | 7 | Shift+E: `ه` → `ي`, Shift+H: nothing → ZWNJ, Shift+Q: nothing → `` ` `` |
| `ml-IN` | 7 | \\: `\` → nothing, Shift+3: `#` → `◌്ര`, Shift+4: `$` → nothing |
| `zg-MA` | 7 | 2: `2` → nothing, 7: `7` → nothing, 9: `9` → nothing |
| `mk-MK` | 6 | `` ` ``: `` ` `` → `ѝ`, Shift+4: `$` → `'`, Shift+6: `^` → `‚` |
| `vi-VN` | 6 | Shift+5: `%` → `◌̀`, Shift+6: `^` → `◌̉`, Shift+7: `&` → `◌̃` |
| `yi-IL` | 6 | Caps Lock+;: `:` → `;`, Caps Lock+': `,` → `'`, Caps Lock+,: `<` → `,` |
| `sc-IT` | 5 | Caps Lock+=: `Ì` → `ì`, Caps Lock+\[: `È` → `è`, Caps Lock+\\: `Ù` → `ù` |
| `si-LK` | 5 | \\: `\` → `◌්`, `` ` ``: `` ` `` → `◌්ර`, Shift+H: nothing → `◌්ය` |
| `ka-GE` | 4 | \\: `\` → `~`, Shift+L: nothing → `₾`, Shift+N: nothing → `N` |
| `dz-BT` | 2 | space bar: space → `་`, ISO key: `<` → nothing |
| `en-NG` | 2 | Shift+4: `₦` → `$`, ISO key: `<` → `\` |
| `mn-MN` | 2 | \\: `!` → `\`, ISO key: `(` → `\` |
| `rr-CK` | 2 | ': `'` → `ʻ`, ISO key: `<` → `\` |
| `sm-WS` `to-TO` | 2 | ': `'` → `ʻ`, ISO key: `<` → `\` |
| `uz-UZ` | 2 | ': `ʻ` → `'`, ISO key: `<` → `\` |
| `az-AZ` | 1 | ISO key: `<` → `\` |
| `ba-RU` | 1 | ISO key: `\` → nothing |
| `ck-US` `ug-CN` `bo-CN` | 1 | ISO key: `<` → nothing |
| `el-GR` | 1 | Shift+Z: nothing → `Ζ` |
| `en-US` `pl-PL` `zh-CN` `lt-LT` `lv-LV` `id-ID` `en-AU` `en-NZ` `mi-NZ` `fj-FJ` `tl-PH` `hw-US` `en-ZA` `af-ZA` `sw-KE` `yo-NG` `ms-MY` `en-CA` `en-PG` `en-GH` `en-UG` `en-ZM` `sw-TZ` `en-IN` `en-PK` `en-PH` `en-SG` `en-LK` `en-GU` `en-SB` `en-VU` `en-FM` `ja-US` `zu-ZA` `xh-ZA` `so-SO` `rw-RW` `jv-ID` `su-ID` `om-ET` `ny-MW` `sn-ZW` `rn-BI` `st-LS` `lg-UG` `tp-PG` `bi-VU` `ch-GU` `mh-MH` | 1 | ISO key: `<` → `\` |
| `fo-FO` | 1 | \]: `◌̈` → `ð` |
| `hr-HR` `bs-BA` | 1 | AltGr+ISO key: `\|` → nothing |
| `kw-GB` `gv-IM` | 1 | AltGr+`` ` ``: `\|` → `¦` |
| `mt-MT` | 1 | ISO key: `ż` → nothing |
| `pz-PL` | 1 | AltGr+8: `·` → `◌̇` |

### Linux

Tested on xkeyboard-config 2.46 with libxkbcommon 1.13.1, 2026-12-25. 596 legends in 87 languages.

| Language | Keys | Examples: before → what the system types |
|---|---|---|
| `ne-NP` | 38 | A: `◌ो` → `◌ा`, B: `व` → `ब`, C: `म` → `च` |
| `fa-IR` | 28 | `` ` ``: `` ` `` → ZWJ, Shift+A: nothing → `ؤ`, Shift+B: nothing → ZWNJ |
| `ka-GE` | 27 | Shift+A: nothing → `A`, Shift+B: nothing → `B`, Shift+D: nothing → `D` |
| `ta-IN` | 16 | I: `i` → nothing, O: `o` → nothing, Y: `y` → nothing |
| `ks-IN` | 15 | Shift+M: nothing → RLM, Shift+V: nothing → LRM, Shift+X: nothing → ZWNJ |
| `ur-PK` | 15 | Shift+M: nothing → RLM, Shift+V: nothing → LRM, Shift+X: nothing → ZWNJ |
| `pa-IN` | 12 | X: `◌ੰ` → `◌ਂ`, -: `-` → `◌ਃ`, `` ` ``: `` ` `` → nothing |
| `ps-AF` | 12 | `` ` ``: `` ` `` → ZWJ, Shift+B: nothing → ZWNJ, Shift+E: nothing → `◌ٍ` |
| `se-NO` | 12 | -: `-` → `+`, =: `=` → `\`, /: `/` → `-` |
| `bn-IN` | 10 | =: `◌ৃ` → `ঋ`, `` ` ``: `` ` `` → nothing, Shift+J: nothing → `ঢ়` |
| `or-IN` | 10 | Z: `z` → nothing, `` ` ``: `` ` `` → nothing, Shift+3: `#` → `୩` |
| `am-ET` `ti-ER` `ti-ET` | 9 | A: `አ` → nothing, E: `ኤ` → nothing, I: `ኢ` → nothing |
| `as-IN` | 9 | =: `◌ৃ` → `ঋ`, `` ` ``: `` ` `` → nothing, Shift+3: `#` → `৩` |
| `gu-IN` | 9 | =: `◌ૃ` → `ઋ`, `` ` ``: `` ` `` → nothing, Shift+3: `#` → `૩` |
| `mr-IN` | 9 | Z: `◌ॆ` → `'`, `` ` ``: `◌ॊ` → `◌ॢ`, Shift+V: `ऩ` → `"` |
| `wo-SN` | 9 | 7: `ñ` → `è`, 9: `ŋ` → `ç`, \[: `^` → `ŋ` |
| `kn-IN` | 8 | Shift+3: `#` → `೩`, Shift+4: `$` → nothing, Shift+5: `%` → `೫` |
| `ro-MD` | 8 | \[: `ă` → `[`, \]: `î` → `]`, \\: `â` → `\` |
| `ro-RO` | 8 | \[: `ă` → `[`, \]: `î` → `]`, \\: `â` → `\` |
| `km-KH` | 6 | space bar: space → ZWSP, ,: `,` → `◌ុំ`, `` ` ``: `` ` `` → `«` |
| `ku-IQ` | 6 | `` ` ``: `` ` `` → ZWJ, Shift+H: nothing → ZWNJ, Shift+Q: nothing → `X` |
| `en-CA` | 5 | AltGr+E: `€` → `e`, AltGr+1: `±` → `1`, AltGr+3: `£` → `3` |
| `zg-MA` | 5 | 2: `2` → nothing, 7: `7` → nothing, 9: `9` → nothing |
| `cr-CA` | 4 | AltGr+1: `±` → `1`, AltGr+3: `£` → `3`, AltGr+4: `¢` → `4` |
| `gp-GR` | 4 | \]: `ͺ` → nothing, Shift+;: `᾿` → nothing, Shift+': `῾` → nothing |
| `ml-IN` | 4 | \]: `ർ` → ZWJ, \\: `\` → ZWNJ, Shift+X: nothing → ZWSP |
| `te-IN` | 4 | -: `-` → `◌ః`, \]: `◌఼` → `ఞ`, Shift+B: `ఴ` → `వ` |
| `ar-SA` `ar-EG` `ar-MA` `ar-IQ` `ar-AE` `ar-SY` `ar-JO` `ar-LB` `ar-YE` `ar-KW` `ar-OM` `ar-PS` `ar-QA` `ar-BH` `ar-DZ` `ar-SD` `ar-TN` `ar-LY` | 3 | Shift+M: `’` → `'`, Shift+U: `‘` → `` ` ``, ISO key: `\` → `\|` |
| `el-GR` | 3 | Shift+W: `΅` → `Σ`, Shift+Z: nothing → `Ζ`, ISO key: `<` → `«` |
| `lb-LU` | 3 | \[: `ü` → `è`, ;: `ö` → `é`, ': `ä` → `à` |
| `lt-LT` | 3 | 9: `9` → `„`, 0: `0` → `“`, ISO key: `<` → `–` |
| `fr-SN` | 2 | Shift+`` ` ``: nothing → `%`, Caps Lock+\\: `£` → `Μ` |
| `ug-CN` | 2 | Shift+\[: nothing → `»`, Shift+\]: nothing → `«` |
| `bn-BD` | 1 | `` ` ``: `` ` `` → nothing |
| `bo-CN` | 1 | M: `◌྄` → nothing |
| `dz-BT` | 1 | space bar: space → `་` |
| `fr-BE` `nl-BE` `wa-BE` | 1 | Caps Lock+\\: `µ` → `Μ` |
| `fr-FR` `ty-PF` `fr-CD` `fr-CI` `fr-CM` `fr-MG` `fr-NC` `br-FR` `bm-ML` `mg-MG` `ln-CD` `co-FR` | 1 | Shift+`` ` ``: nothing → `~` |
| `ha-NG` `ig-NG` `tn-BW` | 1 | ISO key: `\` → `<` |
| `iu-CA` | 1 | \]: `]` → `◌̇` |
| `ja-JP` | 1 | Shift+0: nothing → `~` |
| `kb-DZ` `oc-FR` | 1 | Shift+`` ` ``: nothing → `³` |
| `lo-LA` | 1 | `` ` ``: `` ` `` → ZWJ |
| `pz-PL` | 1 | `` ` ``: `◌̨` → `◌̇` |
| `se-SE` `se-FI` | 1 | =: `◌́` → `\` |
| `si-LK` | 1 | Shift+space bar: nothing → NBSP |
| `tg-TJ` `tt-RU` `ba-RU` `cv-RU` `os-RU` | 1 | ISO key: `\` → `/` |

### macOS

Tested on macOS 26.7.3, build 25G342, 2026-12-25. 3320 legends in 218 languages.

| Language | Keys | Examples: before → what the system types |
|---|---|---|
| `bo-CN` | 49 | B: `པ` → `བ`, C: `ཀ` → `ཅ`, F: `བ` → `◌྄` |
| `km-KH` | 49 | J: `ញ` → `◌្`, -: `-` → `ឥ`, =: `=` → `ឲ` |
| `lo-LA` | 49 | Shift+A: nothing → `◌ັ້`, Shift+B: nothing → `◌ຶ້`, Shift+N: nothing → `◌ື້` |
| `th-TH` | 49 | 3: `-` → `_`, `` ` ``: `_` → `-`, Shift+space bar: nothing → ZWSP |
| `ne-NP` | 48 | A: `◌ो` → `ब`, B: `व` → `ल`, C: `म` → `ख` |
| `nq-GN` | 48 | A: `◌߫` → `ߏ`, B: `ߓ` → `◌߬`, C: `ߗ` → `ߵ` |
| `hy-AM` | 46 | A: `ջ` → `ա`, B: `զ` → `բ`, C: `չ` → `ծ` |
| `ck-US` | 44 | 1: `1` → `ᏣᎳᎩ`, 2: `2` → `ᎣᏏᏲ`, 3: `3` → `ᏩᏙ` |
| `my-MM` | 43 | Shift+space bar: nothing → ZWSP, AltGr+A: `a` → nothing, AltGr+B: `b` → nothing |
| `iu-CA` | 42 | \]: `]` → `◌̇`, `` ` ``: `ᕻ` → `§`, Shift+R: `ᖖ` → `ᖕ` |
| `hi-IN` | 41 | Z: `◌ॆ` → nothing, `` ` ``: `◌ॊ` → `₹`, Shift+B: `ऴ` → nothing |
| `am-ET` `ti-ER` `ti-ET` | 38 | B: `በ` → `ብ`, C: `ቸ` → `ች`, D: `ደ` → `ድ` |
| `ta-IN` | 38 | A: `◌ோ` → `அ`, B: `வ` → `ங`, C: `ம` → `ஒ` |
| `zg-MA` | 38 | 1: `&` → `1`, 3: `"` → `3`, 4: `'` → `4` |
| `ur-PK` | 36 | A: `م` → `ا`, B: `ش` → `ب`, C: `ے` → `چ` |
| `si-LK` | 35 | \\: `\` → `◌්`, `` ` ``: `` ` `` → `◌්ර`, Shift+H: nothing → `◌්ය` |
| `tn-BW` | 34 | AltGr+A: `á` → `å`, AltGr+C: `©` → `ç`, AltGr+D: `ð` → `∂` |
| `fy-NL` | 33 | -: `/` → `-`, =: `°` → `=`, \[: `◌̈` → `[` |
| `he-IL` | 33 | Shift+A: `שׁ` → `A`, Shift+B: nothing → `B`, Shift+C: `לֹ` → `C` |
| `yi-IL` | 31 | AltGr+A: `◌ְ` → LRM, AltGr+C: `◌ֱ` → nothing, AltGr+E: `◌ָ` → `€` |
| `fa-IR` | 30 | B: `ذ` → `ز`, C: `ز` → `ذ`, M: `پ` → `و` |
| `kb-DZ` | 30 | 6: `-` → `§`, 8: `_` → `!`, -: `)` → `◌̧` |
| `ku-IQ` | 29 | I: `ح` → `ی`, U: `ئ` → `و`, ': `'` → `ع` |
| `ka-GE` | 28 | Shift+O: nothing → `` ` ``, Shift+P: nothing → `~`, Caps Lock+A: `ა` → `a` |
| `fr-FR` `fr-CD` `fr-CI` `fr-CM` `fr-SN` `fr-MG` `fr-NC` | 24 | Shift+`` ` ``: nothing → `>`, AltGr+E: `ê` → `€`, AltGr+Q: `æ` → `◌́` |
| `br-FR` | 23 | Shift+`` ` ``: nothing → `>`, AltGr+E: `ê` → `€`, AltGr+3: `“` → `#` |
| `mg-MG` `ln-CD` `co-FR` | 22 | Shift+`` ` ``: nothing → `>`, Caps Lock+M: `?` → `,`, Caps Lock+1: `1` → `&` |
| `mr-IN` | 22 | Z: `◌ॆ` → nothing, `` ` ``: `◌ॊ` → `₹`, Shift+B: `ऴ` → nothing |
| `ty-PF` | 22 | ': `Ù` → `ù`, Shift+`` ` ``: nothing → `>`, AltGr+5: `{` → `[` |
| `pz-PL` | 21 | -: `+` → `ż`, =: `'` → `[`, \[: `ż` → `ó` |
| `sd-PK` | 21 | `` ` ``: `’` → ZWJ, Shift+G: nothing → `◌ً`, Shift+J: nothing → `◌ٍ` |
| `tf-TR` | 21 | `` ` ``: `<` → `+`, AltGr+A: `æ` → `û`, AltGr+C: `¢` → nothing |
| `bn-BD` | 20 | B: `ব` → nothing, Z: `z` → `’`, \\: `\` → `/` |
| `nl-NL` | 17 | -: `/` → `-`, =: `°` → `=`, \[: `◌̈` → `[` |
| `as-IN` | 16 | Z: `z` → `’`, \\: `\` → `/`, /: `য়` → `য` |
| `bn-IN` | 16 | B: `ব` → nothing, Z: `z` → `’`, \\: `\` → `/` |
| `ar-MA` `ar-DZ` `ar-TN` | 15 | Caps Lock+S: `◌ٍ` → `س`, Caps Lock+1: `&` → `1`, Caps Lock+2: `é` → `2` |
| `de-DE` `de-AT` | 15 | Caps Lock+1: `!` → `1`, Caps Lock+2: `"` → `2`, Caps Lock+3: `§` → `3` |
| `kn-IN` | 15 | Shift+X: `◌ಁ` → nothing, Shift+1: nothing → `!`, Shift+2: nothing → `@` |
| `se-SE` `se-FI` | 15 | ;: `ö` → `ø`, ': `ä` → `æ`, `` ` ``: `§` → `'` |
| `kl-GL` | 14 | `` ` ``: `½` → `$`, Shift+4: `¤` → `€`, AltGr+D: `ð` → `∂` |
| `or-IN` | 14 | Z: `ୟ` → nothing, \\: `\` → `/`, `` ` ``: `` ` `` → `₹` |
| `nv-US` | 13 | \[: `[` → `◌̨`, \]: `]` → `˛´`, ;: `;` → `ł` |
| `ps-AF` | 13 | `` ` ``: `` ` `` → ZWJ, Shift+B: nothing → ZWNJ, Shift+E: nothing → `◌ٍ` |
| `te-IN` | 13 | \]: `◌఼` → `◌ఀ`, Shift+B: `ఴ` → nothing, Shift+1: nothing → `!` |
| `cs-CZ` | 12 | =: `◌́` → `'`, `` ` ``: `;` → `<`, Shift+\\: `'` → `` ` `` |
| `mk-MK` | 12 | -: `'` → `-`, =: `+` → `=`, `` ` ``: `` ` `` → `ѝ` |
| `ml-IN` | 12 | Q: `◌ൌ` → `◌ൗ`, \]: `ർ` → nothing, \\: `\` → `ർ` |
| `se-NO` | 12 | -: `-` → `+`, =: `=` → `◌́`, /: `/` → `-` |
| `be-BY` | 11 | \\: `\` → `ё`, /: `.` → `/`, `` ` ``: `ё` → `“` |
| `cv-RU` | 10 | \\: `\` → `ё`, /: `.` → `/`, `` ` ``: `ё` → `]` |
| `dv-MV` | 10 | X: `×` → `ޱ`, Shift+B: `ޞ` → `ޝ`, Shift+C: `ޝ` → `ޘ` |
| `gu-IN` | 10 | Z: `z` → `૰`, `` ` ``: `` ` `` → `₹`, Shift+3: `#` → `◌્ર` |
| `gd-GB` | 9 | Shift+`` ` ``: `` ` `` → `¬`, AltGr+A: `á` → `å`, AltGr+E: `é` → `◌́` |
| `it-IT` | 9 | AltGr+I: `€` → `œ`, AltGr+4: `{` → `¥`, AltGr+7: `}` → `÷` |
| `ko-KR` | 9 | `` ` ``: `` ` `` → `₩`, Caps Lock+E: `ᄄ` → `ᄃ`, Caps Lock+O: `ᅤ` → `ᅢ` |
| `ku-TR` | 9 | \[: `x` → `ê`, ,: `ê` → `◌̈`, AltGr+E: `€` → `◌́` |
| `pa-IN` | 9 | Z: `z` → nothing, `` ` ``: `` ` `` → `₹`, Shift+B: `ੲ` → nothing |
| `gp-GR` | 8 | ': `᾿` → `᾽`, Shift+\[: `ͺ` → `ι`, Caps Lock+W: `ς` → `Σ` |
| `fo-FO` | 7 | \]: `◌̈` → `ð`, `` ` ``: `½` → `$`, Shift+4: `¤` → `€` |
| `gn-PY` | 7 | AltGr+A: `ã` → nothing, AltGr+E: `ẽ` → `€`, AltGr+U: `ũ` → `◌̈` |
| `sk-SK` | 7 | =: `◌́` → `'`, `` ` ``: `;` → `\`, Caps Lock+\[: `ú` → `Ú` |
| `vi-VN` | 7 | 5: `◌̀` → `` ` ``, 7: `◌̃` → `~`, Shift+6: `^` → `◌̉` |
| `az-AZ` | 6 | Shift+2: `"` → `@`, Shift+3: `№` → `#`, Shift+4: `;` → `$` |
| `bg-BG` | 6 | \\: `„` → `(`, `` ` ``: `(` → `` ` ``, Shift+9: `–` → `_` |
| `sc-IT` | 6 | AltGr+5: `€` → `~`, Caps Lock+=: `Ì` → `ì`, Caps Lock+\[: `È` → `è` |
| `sq-AL` | 6 | Caps Lock+\[: `Ç` → `[`, Caps Lock+\]: `@` → `]`, Caps Lock+\\: `]` → `\` |
| `uk-UA` | 6 | \\: `\` → `’`, `` ` ``: `ё` → `\`, AltGr+L: `ђ` → `∆` |
| `cy-GB` | 5 | \\: `#` → `\`, Shift+2: `"` → `@`, Shift+': `@` → `"` |
| `en-IE` `ga-IE` | 5 | \\: `#` → `\`, Shift+2: `"` → `@`, Shift+': `@` → `"` |
| `mt-MT` | 5 | \\: `#` → `\`, Shift+2: `"` → `@`, Shift+3: `€` → `£` |
| `pt-PT` `pt-AO` `pt-MZ` | 5 | =: `«` → `+`, \[: `+` → `º`, \\: `~` → `\` |
| `sl-SI` | 5 | Y: `z` → `y`, Z: `y` → `z`, -: `'` → `/` |
| `ug-CN` | 5 | ': `'` → `»`, Shift+-: `_` → `—`, Shift+\[: `«` → `}` |
| `ak-GH` | 4 | Q: `ɛ` → `ɔ`, X: `ɔ` → `ɛ`, Shift+4: `₵` → `$` |
| `ar-SA` `ar-EG` `ar-IQ` `ar-AE` `ar-SY` `ar-JO` `ar-LB` `ar-YE` `ar-KW` `ar-OM` `ar-PS` `ar-QA` `ar-BH` `ar-SD` `ar-LY` | 4 | Shift+5: `%` → `٪`, Shift+-: `_` → `ـ`, Caps Lock+`` ` ``: `ذ` → `٫` |
| `kk-KZ` | 4 | \\: `\` → `ё`, /: `№` → `/`, AltGr+`` ` ``: `` ` `` → `§` |
| `nn-NO` `nb-NO` | 4 | =: `\` → `◌́`, \\: `'` → `@`, `` ` ``: `\|` → `'` |
| `el-GR` | 3 | Shift+Z: nothing → `Ζ`, Caps Lock+W: `ς` → `Σ`, ISO key: `<` → `§` |
| `en-GB` | 3 | Caps Lock+\\: `#` → `\`, Caps Lock+`` ` ``: `` ` `` → `§`, AltGr+ISO key: `¦` → `` ` `` |
| `es-MX` `es-AR` `es-CO` `es-PE` `es-VE` `es-CL` `es-EC` `es-GT` `es-DO` `es-BO` `es-PY` `es-CR` `es-SV` `es-HN` `es-PA` `es-UY` `es-NI` `qu-PE` `ay-BO` `nh-MX` | 3 | AltGr+1: `\|` → `¡`, AltGr+6: `¬` → `§`, ISO key: `<` → `\|` |
| `et-EE` | 3 | =: `◌́` → `'`, Shift+4: `¤` → `€`, AltGr+`` ` ``: `\|` → `¶` |
| `eu-ES` | 3 | AltGr+I: `ï` → nothing, AltGr+U: `ü` → nothing, AltGr+ISO key: `\` → `≤` |
| `fr-BE` `nl-BE` | 3 | \\: `µ` → `` ` ``, `` ` ``: `²` → `@`, AltGr+ISO key: `•` → `≤` |
| `fr-CA` | 3 | AltGr+': `{` → `…`, Caps Lock+\\: `<` → `\`, ISO key: `«` → `#` |
| `kw-GB` `gv-IM` | 3 | AltGr+`` ` ``: `\|` → `¦`, Caps Lock+\\: `#` → `\`, Caps Lock+ISO key: `\` → `` ` `` |
| `lb-LU` | 3 | \[: `ü` → `è`, ;: `ö` → `é`, ': `ä` → `à` |
| `lt-LT` | 3 | 9: `9` → `„`, 0: `0` → `“`, ISO key: `<` → `§` |
| `lv-LV` | 3 | `` ` ``: `` ` `` → `'`, Shift+3: `#` → `£`, ISO key: `<` → `§` |
| `mn-MN` | 3 | \\: `!` → `¥`, AltGr+J: `э` → `₽`, ISO key: `(` → `[` |
| `sr-RS` | 3 | -: `'` → `’`, `` ` ``: `` ` `` → `§`, Shift+2: `"` → `”` |
| `tg-TJ` | 3 | AltGr+`` ` ``: `` ` `` → `§`, Caps Lock+\\: `/` → `\`, ISO key: `\` → `]` |
| `tk-TM` | 3 | Caps Lock+-: `-` → `*`, Caps Lock+=: `=` → `-`, Caps Lock+ISO key: `\` → `"` |
| `yo-NG` | 3 | Shift+\[: nothing → `.´`, Shift+\]: nothing → `` .` ``, ISO key: `<` → `§` |
| `bp-BG` | 2 | Caps Lock+X: `ѝ` → `Ь`, ISO key: `ю` → `§` |
| `da-DK` | 2 | `` ` ``: `½` → `$`, Shift+4: `¤` → `€` |
| `dz-BT` | 2 | space bar: space → `་`, ISO key: `<` → `§` |
| `en-CA` | 2 | AltGr+`` ` ``: `\|` → `` ` ``, ISO key: `<` → `§` |
| `en-IN` | 2 | `` ` ``: `` ` `` → `₹`, ISO key: `<` → `§` |
| `en-NG` | 2 | Shift+4: `₦` → `$`, ISO key: `<` → `§` |
| `ky-KG` | 2 | AltGr+`` ` ``: `` ` `` → `§`, ISO key: `\` → `]` |
| `rl-RS` | 2 | `` ` ``: `<` → `“`, AltGr+\\: `¤` → `\` |
| `ro-RO` | 2 | Caps Lock+\[: `ă` → `Ă`, Caps Lock+`` ` ``: `„` → `”` |
| `ru-RU` | 2 | AltGr+`` ` ``: `[` → `§`, ISO key: `\` → `ё` |
| `sv-SE` `fi-FI` | 2 | Shift+4: `¤` → `€`, Shift+`` ` ``: `½` → `°` |
| `uz-UZ` | 2 | ': `ʻ` → `'`, ISO key: `<` → `§` |
| `en-US` `zh-CN` `id-ID` `en-AU` `en-NZ` `mi-NZ` `sm-WS` `fj-FJ` `tl-PH` `hw-US` `en-ZA` `af-ZA` `sw-KE` `ms-MY` `en-PG` `en-GH` `en-UG` `en-ZM` `sw-TZ` `en-PK` `en-PH` `en-SG` `en-LK` `en-GU` `en-SB` `en-VU` `en-FM` `ja-US` `zu-ZA` `xh-ZA` `so-SO` `rw-RW` `jv-ID` `su-ID` `om-ET` `ny-MW` `sn-ZW` `rn-BI` `st-LS` `lg-UG` `tp-PG` `bi-VU` `ch-GU` `mh-MH` `rr-CK` | 1 | ISO key: `<` → `§` |
| `es-ES` `ca-ES` `gl-ES` | 1 | AltGr+ISO key: `\` → `≤` |
| `ha-NG` `ig-NG` | 1 | ISO key: `\` → `§` |
| `hr-HR` `bs-BA` | 1 | `` ` ``: `◌̧` → `“` |
| `hu-HU` | 1 | AltGr+`` ` ``: `\|` → `¬` |
| `is-IS` | 1 | AltGr+`` ` ``: `\|` → `ø` |
| `pl-PL` | 1 | ISO key: `<` → `§` |
| `pt-BR` | 1 | Caps Lock+`` ` ``: `'` → `` ` `` |
| `ro-MD` | 1 | Caps Lock+`` ` ``: `„` → `”` |
| `to-TO` | 1 | ISO key: `<` → nothing |

## Looked at and kept

These look like mistakes and are none. All checked on 2026-12-25 on the versions above.

**Another layout is nearer to Windows, and we do not use it.** On Linux the reference is the
variant that the host selects, on macOS the layout of the language. The number says how many of
the 92 main and Shift characters are the same as on Windows.

| System | Language | Reference | Nearer | Why we keep it |
|---|---|---|---|---|
| Linux | `ro-RO`, `ro-MD` | `ro` (80) | `ro(std)` (92) | `ro` is the default for Romanian. It types `[` `]`, and `ă` `î` `â` with AltGr+A, I, Q |
| Linux | `nl-NL`, `fy-NL` | `nl` (68) | `nl(us)` (92) | `nl` is the default for Dutch |
| Linux | `fa-IR` | `ir` (49) | `ir(winkeys)` (89) | `ir` is the default. It follows the Iranian standard ISIRI 9147 |
| Linux | `hy-AM` | `am` (3) | `am(phonetic-alt)` (87) | `am` is the default for Armenian. Windows has the phonetic one first |
| Linux | `ml-IN`, `lo-LA` | `in(mal)` (67), `la` (66) | `in(mal_poorna)` (80), `la(stea)` (84) | the defaults |
| Linux | `gp-GR` | `gr(polytonic)` (84) | `gr` (91) | only `gr(polytonic)` has the accents of the language |
| Linux | `yo-NG`, `ig-NG` | `ng(yoruba)` (85), `ng(igbo)` (83) | `ng` (91) | only these have the letters of the language |
| macOS | `sl-SI`, `rl-RS` | `Slovenian`, `Serbian-Latin` (86) | `Croatian-PC` (92) | the layout of the language |
| macOS | `en-IE`, `ga-IE`, `cy-GB` | `Irish`, `Welsh` (88) | `British-PC` (92) | the layout of the language |
| macOS | `pz-PL` | `Polish` (67) | `Croatian-PC` (79) | Apple's Polish QWERTZ layout |
| macOS | `gp-GR` | `GreekPolytonic` (80) | `Greek` (92) | only this one has the accents |
| macOS | `yo-NG` | `Yoruba` (87) | `USExtended` (92) | the layout of the language |
| macOS | `fa-IR`, `ur-PK` | `Persian` (44), `Urdu` (21) | none that types the language | Apple has other key positions than Windows |

**A character of another script on one key.** The systems type exactly this:

| System | Language | Key | Types |
|---|---|---|---|
| Windows | `ka-GE` | Shift+N | Latin `N` |
| Windows, macOS | `lo-LA` | Shift+V | Latin `x` |
| Windows | `bo-CN` | M | Latin `m`, `M` |
| Linux | `ku-IQ` | Shift+Q and Shift+W | Latin `X` |
| Linux | `bn-IN`, `bn-BD`, `as-IN`, `gu-IN`, `pa-IN` | Z | Latin `z` |
| Linux | `bn-IN`, `bn-BD`, `as-IN` | Shift+4 | nothing |
| macOS | `ru-RU` | Shift with the key beside left Shift | Latin `Ë`, not the Cyrillic one |
| macOS | `mk-MK` | Shift+Y | Latin `S` |
| macOS | `bg-BG` | Shift+- and Shift+= | Latin `I` and `V`, for Roman numbers |
| macOS | `ta-IN` | Shift+T | Latin `X` |
| macOS | `fr-FR` and the 11 others with French-PC | Shift+\\ | Greek `μ` U+03BC |
| Linux | `ka-GE` | Shift with a letter, or Caps Lock | Latin capitals |
| macOS | `ka-GE` | Caps Lock with a letter | Latin small letters |

**Letters that a reference layout cannot type** are in `lang/layout_lacks.yaml`, each under a
reason. `check_layout_letters.py` finds a new one.

## Three questions the maintainer decided on 2026-12-25

**Inuktitut has two entries now.** Key A:

| Entry | Main | Shift | Caps Lock | AltGr | Computer needs |
|---|---|---|---|---|---|
| Inuktitut `iu-CA` | `ᖑ` | `ᒍ` | `ᖑ` | `ᖒ` | Linux and macOS: their own layout. Windows: **Install PolyKybd layout** or **Use Unicode input**; on ARM only **Use Unicode input** |
| Inuktitut (Latin) `il-CA` | `a` | `A` | `ᖑ` | `ᖒ` | Windows: its own layout, Naqittaut `0001045d`. Linux and macOS: **Install PolyKybd layout** or **Use Unicode input** |

Naqittaut is the layout Windows installs for Inuktitut (Windows 11 25H2). It types Latin letters,
and the syllables with Caps Lock and AltGr. This is by design: the layout for Vista kept the Latin
letters of the older one
([Michael Kaplan, 2007](https://archives.miloush.net/michkap/archive/2007/02/04/1600427.html)). It
is the only layout we use that types two scripts this way. The keycaps show the syllables on every
system, because a keycap can show the script even where the computer needs help to type it. On
Windows they are the characters of Naqittaut with Caps Lock on. That changed four keys against
firmware 1.28.10: `` ` `` shows `` ` `` `~`, \] shows `]` `[`, and \\ and the key beside Shift show
`/` `\`. AltGr hints for `!` `@` `#` `$` `%` `&` are new on the number row.
`il-CA` is a private code, its tag is `iu-Latn-CA` (language set 6).

**Pashto on Linux shows `؋`, U+060B.** `؋` is the currency sign of Afghanistan. Unicode
has it since version 4.1 (2005). The Linux table (xkb 2.46, still in 2.48) types the private code
U+E60B on Shift+4, which no font shows. Windows and macOS type U+060B. With **Use Unicode input**
the keyboard types U+060B on every system, and a test checks it. With the Linux layout the
computer still types U+E60B.

Where U+E60B comes from: the
[UN report of 2003](https://www.unicode.org/L2/L2003/03148-af-locales.pdf) recommended a private
code until Unicode has the sign. It says U+E0B4 for the Afghani sign and U+E659 for the Pashto mark
zwarakay, now U+0659. The Linux table came in February 2006
([bug 6013](https://bugs.freedesktop.org/show_bug.cgi?id=6013)) and has U+E60B, in the default
Afghan layout, in `ps` and in `uz`. The variants `ps-olpc`, `fa-olpc` and `uz-olpc` type U+060B on
the same key, with the comment "Afghani sign". No source names U+E60B. That it is 060B moved into
the private area, as E659 is 0659, is a guess.

**Faroese on Windows uses the layout "Faeroese".** Windows installs Danish for the language, which
has no `ð`. Host 1.43.13 stays on Danish and says nothing. From 1.43.17 the host says that Danish
cannot type `ð` and offers the Faeroese layout or Unicode input; the user can also keep Danish.

**All of it was tried on real Windows on 2026-12-25**, with key presses into the window of
another program (GitHub runners):

| Step | Windows Server 2025, build 26100, x64 | Windows 11, build 26200, ARM |
|---|---|---|
| Only Danish turned on: the host names the missing `ð` | yes | yes |
| Turn on Faeroese `00000438`: the key beside `å` | `ð` `Ð` | `ð` `Ð` |
| Turn on Naqittaut: A, Shift+A, Caps Lock+A | `a` `A` `ᖑ` | selected; the typed text arrived too late to read |
| Install the PolyKybd layout for `iu-CA`: A | `ᖑ` | not possible, see below |
| Then the ones for `ti-ET` and `sd-PK`: A | `አ`, `ا` | not possible |

Two faults of the host came out of it:

- **The second new layout after a sign-in could not be selected.** It was on the list of
  Windows, and Win+Space passed it. `ctfmon.exe`, the program of Windows that switches the
  layouts, reads the numbers of the installed layouts once. The first new layout worked in
  every order we tried, the second different one in none. An installation now ends
  `ctfmon.exe`, and Windows starts it again. Host 1.43.13 has the fault: there a sign-out
  helps.
- **Windows on ARM:** the host offers no PolyKybd layout there any more. PolyHost is an x64
  program, and Windows neither loads our ARM64 file for it (error 193) nor names the layout
  to it. **Use Unicode input** works.

Not tried: Windows 11 on x64. The maintainer's PC is one.

## Measure again

A workflow does it every month: `.github/workflows/polykybd-os-layouts.yml` in the firmware. By
hand on Windows, from a PolyKybdHost checkout:
`python scripts/dump_windows_layouts.py`, then send the file `all.json`. It changes nothing on
the PC: it loads one layout at a time and unloads it again.
