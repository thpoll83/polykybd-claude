# Route B feasibility: installing a generated OS layout

Phase 0 of [`output-slots.md`](output-slots.md). Tested 2026-12-22 in an Ubuntu 24.04
container. Test files and scripts: `proto/route_b_linux/`.

| OS | result |
|---|---|
| Linux, Wayland | **works** on GNOME Shell 46 and KWin 5.27, no root, no logout |
| Linux, X11 | the layout compiles with `xkbcomp -I<dir>`; loading it into an X session is not tested |
| Windows | not tested; the build tool is the open problem (below) |
| macOS | not tested; reports say a logout may be needed (below) |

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
  remove only the `polykybd` entry, never write the whole file.
- The selection code needs the slot's source id: GNOME `polykybd+slotN`, KDE layout
  `polykybd` with variant `slotN` (`linux_gnome_helper.py`, `linux_kde_helper.py`).
- Not tested: GNOME 47+, Plasma 6, other compositors, Xwayland programs.

## Windows (sources only)

| question | answer |
|---|---|
| Is the DLL loaded by the kernel? | **Yes.** Microsoft: `win32k.sys` is the kernel-mode component that loads keyboard layouts ([KB 2686509](https://support.microsoft.com/en-us/kb/2686509)). Crafted layout files allowed privilege escalation (CVE-2012-0181). Since Vista a layout loads only from `System32`; the fix brought that rule to XP ([MSRC](https://www.microsoft.com/en-us/msrc/blog/2012/05/ms12-034-duqu-ten-cves-and-removing-keyboard-layout-file-attack-surface)) |
| May PolyHost ship `kbdutool.exe`? | Not found in writing. License text quoted on the [Unicode list](https://corp.unicode.org/pipermail/unicode/2015-August/002612.html) forbids transferring the software to third parties. Assume **no**; read the license in the MSKLC download to be sure |
| Another build path? | Microsoft's [layout sample](https://github.com/microsoft/Windows-driver-samples/tree/main/input/layout) (MS-PL) builds x64 and ARM64 with Visual Studio and the WDK. MS-PL is not compatible with the host's GPLv3, so its code must not be copied into the host. The DLL holds only tables and one function that returns their address, so PolyHost could write the file itself without a compiler (idea, not tried) |
| ARM64 | MSKLC builds x86, x64 and ia64 only ([Microsoft Q&A](https://learn.microsoft.com/en-us/answers/questions/1239908/developed-a-keyboard-layout-dll-from-source-but-is)) |
| Update while loaded | Microsoft's sample says a reboot may be needed to use a changed DLL. A new file name per version avoids it (to test) |
| One UAC prompt, standard user, activation, uninstall | open, need a Windows machine |

## macOS (sources only)

- `~/Library/Keyboard Layouts/` works for one user
  ([Kalamine](https://pypi.org/project/kalamine/)).
- Users report a logout and login before the layout appears, some on macOS 15 that it
  never appears, and one that macOS 26 accepts only layouts inside a `.bundle`
  ([logout](https://groups.google.com/g/ukelele-users/c/fQ7ap-RyOsU),
  [15.6.1](https://groups.google.com/g/ukelele-users/c/_xt941ojENo),
  [26](https://groups.google.com/g/ukelele-users/c/_LU8RxJzOvg)).
  Generate a `.bundle`.
- Open: whether `TISRegisterInputSource` makes the logout unnecessary.

## Reuse: Kalamine

[Kalamine](https://github.com/OneDeadKey/kalamine) (Python, MIT) generates `.klc`,
`.keylayout` and XKB files and installs XKB layouts per user. Its license allows use in
the host. On Windows it calls MSKLC, so it does not solve the build.

## Next

1. Windows and macOS on real systems. GitHub's `windows-latest` and `macos-latest`
   runners can answer build, install, activation, update, uninstall and the TIS
   question; a real login session (logout, UAC prompt) needs a person.
2. Then phase 1 (slot format with outputs).
