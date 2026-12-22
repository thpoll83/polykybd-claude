# Route B test on macOS

⚠️ `mac_test.sh` and `mac_enable.sh` are only for a throw-away machine: they change the input source settings.

- `mkbundle.py` writes the layout as a `.bundle` or a flat `.keylayout`.
- `tis.swift` calls the Text Input Source functions, reads the layout data with
  `UCKeyTranslate` and types real key events into a text view.
- `mac_test.sh`: copy, register, change, remove. `mac_enable.sh`: enable, select, type and
  update. It enables the layout by a settings entry, in place of the user's click in
  System Settings.

On a Mac you use: run only `./mac_local.sh`. It adds the test layout, waits for your click
in System Settings, writes `~/polykybd-layout-test.txt` and removes the layout.
