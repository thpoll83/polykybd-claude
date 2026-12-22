# Route B test on Linux

Packages (Ubuntu 24.04): `gnome-shell mutter kwin-wayland kwin-wayland-backend-virtual
gir1.2-gnomedesktop-4.0 python3-gi plasma-wayland-protocols libwayland-dev`.

Setup: a scratch `HOME` (`$T`) with `symbols_polykybd` as `.config/xkb/symbols/polykybd`,
`evdev.xml` in `.config/xkb/rules/`, and these scripts in `$T`.

- GNOME: set `DBUS_SYSTEM_BUS_ADDRESS` to a private `dbus-daemon --session` (the shell
  aborts without a system bus), then in `dbus-run-session` start `gnome-shell --headless
  --unsafe-mode --no-x11 --wayland-display wayland-test --virtual-monitor 1280x720` with
  `GSETTINGS_BACKEND=keyfile` and run `/usr/bin/python3.12 gnome.py polykybd
  polykybd+slot2`. `gnome2.py` changes the layout file while the shell runs. The first
  key after the shell starts is lost: a test effect, not the layout.
- KWin: run a copy of `kwin_wayland` (the packaged file has a capability a container
  refuses) with `KWIN_WAYLAND_NO_PERMISSION_CHECKS=1`; `kde.sh` runs the test, `inj.c`
  injects keys through `org_kde_kwin_fake_input`. Before the run, in `$T`:

  ```bash
  # needs gcc and wayland-scanner (package libwayland-bin)
  X=/usr/share/plasma-wayland-protocols/fake-input.xml
  wayland-scanner client-header $X fi.h && wayland-scanner private-code $X fi.c
  gcc -o inj inj.c fi.c -lwayland-client
  # kde.sh selects layouts by their number in this list
  printf '[Layout]\nLayoutList=us,polykybd,polykybd\nVariantList=,,slot2\nUse=true\nDisplayNames=,,\n' > .config/kxkbrc
  ```

  The first keys after KWin starts are lost too, so the `layout 1` line is incomplete.
  `file changed, switched away and back` shows the full result of the same layout.
