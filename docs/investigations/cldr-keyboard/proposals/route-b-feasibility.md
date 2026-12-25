# Route B feasibility: installing a generated OS layout

Phase 0 of [`output-slots.md`](output-slots.md). Tested 2026-12-22: Linux in an Ubuntu
24.04 container, Windows and macOS on GitHub's runners. Test files and scripts:
`proto/route_b_linux/`, `proto/route_b_windows/`, `proto/route_b_macos/`.

| OS | result |
|---|---|
| Linux, Wayland | **works** on GNOME Shell 46 and KWin 5.27, no root; the first installation can need one logout |
| Linux, X11 | the layout compiles with `xkbcomp -I<dir>`; loading it into an X session is not tested |
| Windows | **works** on Server 2022, Server 2025 (x64) and Windows 11 (ARM64), no restart; PolyHost writes the DLL itself, no compiler; installation needs administrator rights |
| macOS | **works** on 13.7 (a real Mac, with the user's click) and 15.8 (Intel); 26.7 (Apple chip) passes up to the enable step; no logout; the user confirms the layout once |

## Linux (tested)

Files: `~/.config/xkb/symbols/polykybd` (one `xkb_symbols` section per slot) and an
entry in `~/.config/xkb/rules/evdev.xml`. Test: the compositor ran headless, key codes
were injected, a GTK 4 text field recorded the text.

| check | GNOME Shell 46 | KWin 5.27 |
|---|---|---|
| layout is in the list the settings program reads | yes (`GnomeDesktop.XkbInfo`) | yes (`getLayoutsList`; the settings page itself not opened) |
| base, Shift, AltGr, Shift+AltGr, Caps | ŧ Ŧ @ Ω, Caps Ŧ Ə | same |
| dead acute + e | é | é |
| a lone combining mark (U+094D) | yes | yes |
| one key with two characters (`{ U0915, U094D }`) | **types nothing** | **types nothing** |
| changed file, no logout | after switching to another source and back | after the D-Bus signal `org.kde.keyboard.reloadConfig`; switching alone keeps the old layout |

What follows for the host:

- A cell with two or three characters cannot be installed on Linux. The dialog names
  those keys; Unicode mode (route A) types them.
- `~/.config/xkb/rules/evdev.xml` can already hold the user's own layouts: add and
  remove only the `polykybd_<tag>` entry of the language, never write the whole file.
- ⚠️ **Correction (2026-12-22): a new layout can need one logout.** The tests above started
  the desktop with the files already in place, so they show only that a *changed* file needs
  none. Installed into a running desktop: GNOME Shell 46 reads `evdev.xml` once at its start
  and ignores a source it did not list; every new layout needs a logout. KWin 5.27 adds
  `~/.config/xkb` to its search path only when the folder exists at its start; the first
  layout needs a logout, later ones do not. ⚠️ A `reloadConfig` before that logout makes
  KWin fail to load the whole keymap, the user's other layouts included.
- The host uses one layout per language, `polykybd_<tag>` with no variant, instead of
  `polykybd` with variants `slotN`: a layout can be removed alone, and it does not depend on
  the slot number or the keyboard. KDE holds at most 4 layouts.
- Not tested: GNOME 47+, Plasma 6, other compositors, Xwayland programs.

## Windows (tested)

`mkdll.py` writes the DLL with the Python standard library: 3 KB, tables plus one
function that returns their address. No MSKLC, Visual Studio or WDK, and no Microsoft
file in the host, so their licenses do not matter. The code is our own; Microsoft's
sample (MS-PL) was not copied.

| check | x64 (Server 2022, 2025) | ARM64 (Windows 11, 26200) |
|---|---|---|
| 17 results from `ToUnicodeEx`: Shift, AltGr, Shift+AltGr, Caps with its own legend, dead key, combining mark, two to four characters on a key, emoji | 17 of 17 | 17 of 17 |
| real key events into an edit control | correct | not tested (another window kept the focus) |
| use from a process without administrator rights | yes; it cannot write `System32` | same |
| in the user's language list (`Set-WinUserLanguageList`, this test ran as administrator; adding a layout that Windows has also works without administrator rights, see `output-slots.md`) | yes | yes |
| programs of another architecture | 32-bit programs use the loaded layout; to load it themselves they need the `x86` file in `SysWOW64` (tested, works) | x64 programs use the loaded layout, but cannot load the ARM64 file themselves (error 193) |
| Defender scan of the DLL | no threats | no threats |
| new version: new file, **same** layout number | old content, even after unloading | new content only after unloading |
| new version: new file **and** new layout number | at once for a program that loads it by number. Win+Space selects only the first new one after a sign-in, until `ctfmon.exe` starts again (measured 2026-12-25; the host does it since then) | at once for an ARM64 program. An x64 program cannot select it (2026-12-25) |
| removal: unload, delete files and registry keys | the `System32` files and the registry keys are gone, no restart. The test did not delete its `SysWOW64` file, so that step is not tested | same, without a `SysWOW64` file |

What follows for the host:

- Installation is one elevated step: write the DLL to `System32` (and the `x86` one to
  `SysWOW64` on x64) and the registry key under `Keyboard Layouts`.
- Every version gets a new file name and a new layout number. The elevated step removes
  the old one. A loaded file can be locked: then delete it at the next installation.
- PolyHost offers no installation on an ARM64 computer. It is an x64 program there: it
  cannot load the layout by number, and Windows does not list the layout for it
  (2026-12-25, `docs/layout-findings.md`).
- Not tested: Windows 10 and Windows 11 on x64 (the runners are Server editions), the UAC
  prompt, a real sign-out, a separate user account, the sign-in screen, and computers with
  memory integrity (HVCI) or Smart App Control on. The DLL is not signed: test these two
  before a release.

Background: `win32k.sys` is the kernel component that loads keyboard layouts
([KB 2686509](https://support.microsoft.com/en-us/kb/2686509)), and only from `System32`
([MSRC](https://www.microsoft.com/en-us/msrc/blog/2012/05/ms12-034-duqu-ten-cves-and-removing-keyboard-layout-file-attack-surface)).
So the generator needs strict limits on its input and tests of its output.

## macOS (tested)

| check | 15.8.3 (Intel) | 26.7.3 (Apple chip) |
|---|---|---|
| bundle copied to `~/Library/Keyboard Layouts/` | not listed until `TISRegisterInputSource` | listed at once |
| running programs see it, no logout | yes | yes |
| 12 results from the layout data (`UCKeyTranslate`): Shift, Option, Caps with its own legend, dead key, two to four characters, emoji | 12 of 12 | 12 of 12 |
| `TISEnableInputSource` | answers 0, opens System Settings → Keyboard, the layout stays disabled; Apple's own layouts are enabled directly | answers 0, the layout stays disabled |
| after it is enabled: select and type real key events | correct | not tested yet |
| changed file | after `TISRegisterInputSource` | same |
| update of an enabled, selected layout | stays enabled and selected; types the new characters after `TISRegisterInputSource` | not tested yet (no free runner; `mac_local.sh` checks it) |
| removed file | still listed at first | gone at once |

**On a real Mac** (13.7.8, Intel, `mac_local.sh`, 2026-12-22): `TISEnableInputSource` opened a
window that asks to add the keyboard. After the maintainer's click on OK the layout was
enabled, typed all test keys correctly, and stayed enabled and selected across an update.
No logout, no `sudo`.

What follows for the host:

- Install: write the bundle, register it, call `TISEnableInputSource`. macOS asks the user
  to confirm (a window with OK on 13.7; on 15.8 System Settings → Keyboard opens). The
  PolyHost dialog says so, then waits until the layout reports `enabled`.
- The test enabled the layout with an entry in `com.apple.HIToolbox`. The host must not:
  it is undocumented and bypasses the user's consent.
- Leave `TISInputSourceID` out of the `Info.plist`: with it, macOS 15 reported two ids for
  one layout. The id is then `<bundle id>.keylayout.<name without spaces>`.
- Not tested: the confirmation on macOS 14 and later, Apple chips after the enable step,
  and a real logout.

## Reuse: Kalamine

[Kalamine](https://github.com/OneDeadKey/kalamine) (Python, MIT) generates `.keylayout` and
XKB files and installs XKB layouts per user. Its license allows use in the host. On Windows
it calls MSKLC; `mkdll.py` replaces that.

## Next

Phase 1 (slot format with outputs). Before the Windows part ships: the *not tested* list
above, on a real Windows 11 x64 computer.
