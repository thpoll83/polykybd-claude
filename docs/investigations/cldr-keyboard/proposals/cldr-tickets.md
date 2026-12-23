# Draft tickets for CLDR (keyboard data bugs)

For the CLDR Jira (`unicode-org.atlassian.net`, project CLDR). Checked on 2026-12-22:
each bug is in tag `release-49` and in `main` at `a08ef0b`. No file in
`keyboards/3.0/` changed between `790c106` (the snapshot of this investigation) and
`a08ef0b`. No open ticket covers them; related: CLDR-17262 ("kbd: document unassigned
key policy": keys right of the last key in a row are gaps).

Each ticket is meant to be filed on its own.

---

## 1. kbd: mt.xml rows have fewer keys than the iso form

**File:** `keyboards/3.0/mt.xml` (form `iso`).

- Base layer, row 3: `a s d f g h j k l semi-colon hash`, 11 keys. The `iso` form
  defines 12 positions for this row (`scanCodes-implied.xml`: `1E … 28 2B`). The
  apostrophe key is missing, so `hash` lands on scan code 0x28 and 0x2B has no key.
- Shift layer, row 1: `C-tikka bang double-quote euro dollar percent caret amp
  open-paren close-paren underscore plus`, 12 keys for 13 positions. The asterisk is
  missing after `amp`, so every key after it is one position too far left.

**Evidence:** Windows Maltese 48-key (CLDR 42 `mt-t-k0-windows`) and xkb `mt` both type
`'` and `@` on 0x28 and `#` and `~` on 0x2B, and `*` on Shift+8. With CLDR-17262's
policy the rows are valid, but the keys are wrong.

**Fix:** add the apostrophe key (`'`, Shift `@`) before `hash`, and `asterisk` after `amp`.

## 2. kbd: ja-Latn.xml number row starts one position too far left

**File:** `keyboards/3.0/ja-Latn.xml` (form `jis`).

The base number row is `1 2 3 4 5 6 7 8 9 0 hyphen caret yen`, 13 keys. The `jis` form
defines 14 positions (`29 02 03 … 0D 7D`), and 0x29 is the half-width/full-width key
on a JIS board. So `1` lands on 0x29, `yen` on 0x0D, and 0x7D (the ¥ key) has nothing.

**Fix:** start the row with `gap`. Check the other layers of the file the same way.

## 3. kbd: fr.xml, an escape without braces, and marker keys without a display

**File:** `keyboards/3.0/fr.xml`.

- Line 14: `<display output="\u0300" display="${grave}" />`. The spec's escape is
  `\u{0300}`; the other entries of the file use braces.
- 14 of the 23 marker keys have no `display`, so a keyboard shows no legend for them:
  `mark-breve`, `mark-caron`, `mark-cedilla`, `mark-comma`, `mark-dotabove`,
  `mark-dotbelow`, `mark-doubleacute`, `mark-doublegrave`, `mark-macron`,
  `mark-ogonek`, `mark-ring`, `mark-solidus`, `mark-stroke`, `mark-submacron`.

**Question:** should a marker key without a `display` be a validation error (see
CLDR-16950, KeyboardTool check)?

## 4. kbd: pt-t-k0-abnt2.xml dead keys have no transforms

**File:** `keyboards/3.0/pt-t-k0-abnt2.xml`.

Two comments are still in the file: line 24 `<!-- TODO: using the proposed deadkey
format -->` and line 64 `<!-- TODO: transform! -->`. The dead keys (´ ` ~ ^ ¨) emit
markers, but no transform turns marker + letter into the accented letter, so the layout
cannot type á, ã, ç, ê and so on. Windows Portuguese (Brazil ABNT) and xkb `br(abnt2)`
type them.

**Fix:** add the dead-key transforms, as `fr.xml` does.

## 5. kbd: pcm.xml Shift layer has the home row twice

**File:** `keyboards/3.0/pcm.xml` (form `iso`). Checked on 2026-12-23: the bug is in tags
`release-48` and `release-49` and in `main`.

The Shift layer has the letters of the home row in row 2 and in row 3:

```xml
<row keys="A S D F G H J K L Odot Edot question" />
<row keys="A S D F G H J K L Odot Edot" />
```

Row 2 of the base layer is `acute w e r t y u i o p open-square close-square`. So Shift+T
types `G`, and `W E R T Y U I O P` have no key in the Shift layer. The caps layer has them
in row 2: `Q W E R T Y U I O P open-square close-square`.

**Evidence:** the file was imported into a keyboard on 2026-12-23, and Shift+G and Shift+T
both typed `G`.

**Fix:** give row 2 of the Shift layer the capitals `W E R T Y U I O P` in the positions of
the base layer. What Shift does on the first key (`acute` in the base layer, `Q` in the caps
layer) and on the last two is a decision for the author of the layout.
