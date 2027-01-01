# Rules for PolyKybdHost (host app)

Paths in backticks are relative to the `PolyKybdHost` checkout
(`/home/user/PolyKybdHost`). Links are relative to this file.

PyQt5 tray app that tracks the active window and drives the PolyKybd keyboard over raw
HID: overlays, keymap, language, firmware and font-pack updates.

This file holds
only host rules. Each section names the doc with the full detail and history; read it
before changing that subsystem. `.claude/rules/*.md` add warnings when you Read a
matching file. Work deliberately not done, and why:
[`docs/FUTURE_WORK.md`](../../../PolyKybdHost/docs/FUTURE_WORK.md). Read it before designing something it
already weighed.

Find definitions, callers by name and importers with the code index
([`../code-index.md`](../code-index.md)) before reading source.

## Commands

```bash
python -m polyhost                 # standard; --dev [0|1|2] developer mode + log level
python -m polyhost --host <IP>     # forwarder mode (also --host-file <file>)
python -m polyhost --portable      # no autostart registration
pip install -e .
xvfb-run -a .venv/bin/python scripts/run_tests.py --timeout 600   # whole suite: use the RUNNER
.venv/bin/python -m unittest tests.device.cmd_composer_test    # one module
```

- **Always use `.venv/bin/python`.** System `python3` lacks numpy, PyQt5 and more.
  Setup, the apt packages `hid` needs, and `xvfb`: [`docs/dev-environment.md`](../../../PolyKybdHost/docs/dev-environment.md).
- **Pass `--timeout 600` to `scripts/run_tests.py`, as CI does.** The runner's default
  per-test watchdog is 2 minutes; in the container it stopped a full run in the middle of a
  YAML parse (2026-12-22), and the run then reports nothing.
- **CI runs a change for one system on Linux and that system only** (`scripts/ci_systems.py`
  has the file list; a file not in it runs all three). When GitHub cancels the macOS job for
  lack of a runner, a PR that changes no file of the macOS list can be merged without it,
  also when it changes shared files; then read the run on `main`, which tests macOS
  (maintainer's rule, 2026-12-22). A macOS job that ran and failed still blocks the merge.
  [`docs/testing.md`](../../../PolyKybdHost/docs/testing.md) → *Unit tests in CI*.
- ⚠️ **Never run the whole suite with `unittest discover -s ./tests`.** It puts
  `tests/` first on `sys.path`, `tests/tools/` shadows the repo's `tools/`, and you get
  ~26 failures and errors that do not exist.
- ⚠️ **A test for a named key first checks that the key draws what the test compares.** Six
  of nine keys in `oled_preview_hint_pair_test.py` had lost their AltGr hint in the
  firmware, and "the two hints do not overlap" still passed (#1349). With the check, the
  test fails and somebody chooses another key.
- ⚠️ **A missing dependency deletes tests silently.** A module that fails to import
  adds one error and zero tests. `scripts/run_tests.py` installs `requirements-test.txt`
  into the venv before it runs; still read the `Ran N` line.
- ⚠️ **Baseline in place, not in a `/tmp` worktree**, which skips every test gated on
  `../qmk_firmware`.
- ⚠️ **Do not change the checkout while a test run from it is still going**: no
  `git stash`, checkout or merge. The full suite takes about 15 minutes and imports
  each test module only when it reaches it, so a module loaded after the change tests
  the other code. On 2026-12-19 a `git stash` 10 minutes into a full run put the old
  code under it; the run was trusted only because its two failures were unrelated.
  Wait for the run to end.
- ⚠️ **A test that builds `PolyForwarder` starts three real things.** `BrowserUrlSource`
  binds 127.0.0.1:50164. `editor_plugins.start_refresh_thread()` and a
  `browser_extension.update_if_outdated` thread can rewrite integrations that the user
  installed outside the temp directory. Replace all three before the constructor runs.
  `forwarder.py` binds `BrowserUrlSource` at import, so patch
  `polyhost.handler.browser_url_source.BrowserUrlSource` before `import polyhost.forwarder`.
  Pattern: `tests/gui/forwarder_host_test.py`.

**Normal mode** owns the keyboard and tracks the local window. **Forwarder mode** runs on
another machine with no keyboard and relays its focused window over TCP to the normal
instance, so one keyboard serves several computers.

## Architecture

File map, `PolyCore`, the control socket and its servers, `polyctl`, headless mode,
`RemoteCore`, the device layer, platform input and window handlers:
[`docs/architecture.md`](../../../PolyKybdHost/docs/architecture.md). Read it before adding a module or a
control-socket method.

- ⚠️ **`PolyCore.__init__` opens the keyboard.** Anything deciding whether this process
  should be the host runs before the core is built. `instance.claim_instance()` is that
  gate: an OS file lock, taken in `main_app`.
- **`PolyCore` stays Qt-free** and talks only through observer callbacks with
  JSON-serializable payloads (guarded by `tests/core/import_guard_test.py`).
- **A new device-coupled GUI surface must work in client mode over RPC.** Client mode is
  the default under daemon-by-default.
- ⚠️ **Six helpers are shared because separate copies diverged**: `MpcListenerServer`,
  `UpdateProgressController`, `gui/theme.apply_theme`, `util/observable.Observable`,
  `util/filelock`, `PolyCore._flash_resource`. Use them. Extracting one drops the inline
  comments that passed review, so re-run the checks on the extracted copy.
- ⚠️ **A bug in one listener server: grep the other two** (`control_server`,
  `window_report_server`, `browser_report_server`) before designing a fix.
- ⚠️ **The network `WindowReportServer` serves `window.report` (plus `agents.report`
  behind the agent keys' opt-ins, HOST-6) and holds no `PolyCore`.** That separation
  is the security boundary.
- ⚠️ **An EMPTY window title and NO window are different, and the matcher treats them
  differently.** `find_matching_entry` skips a declared `title:` regex when the title is
  falsy, on purpose (macOS and some Wayland setups report no titles at all). A caller
  with no window passes `title_known=False`, which makes that constraint FAIL instead:
  without it, the `kicad` entry's `title:` gate (six window names in every KiCad
  language, written by `overlay_sources/kicad/gen_titles.py`) would be skipped and the
  PCB overlay drawn for any KiCad window. The windowless path evaluates templates on
  that flag, so an app-name-only entry still gets its artwork -- VS Code's macOS branch has three
  templates and no `title:`, and was never evaluated before (2026-10-16 bundle).
- ⚠️ **The window handler cuts the process name at the FIRST dot and lowercases it**
  (`active_window.py`), so `Game.dat` reaches the mapping as `game`. A generic name
  like that needs a `title:` regex on its entry, and a routing test must pass the cut
  name: `mapping_key("Game.dat", …)` finds nothing (C&C Generals, #874, 2026-11-15;
  `tests/handler/generals_routing_test.py`). Only `_app_key` in `browser_url.py`
  strips `.exe` alone.
- ⚠️ **On macOS the window tick costs seconds, not milliseconds, and the accept timer
  must count REAL time.** pywinctl spends two `osascript` processes per
  `getActiveWindow()`; a tick measured 2.30 s median against a 250 ms cycle. With the
  1 s delay of that time, accepting a switch took six ticks, so a timer that added the
  nominal cycle turned the delay into 15.3 s and the keyboard stopped following the
  active app (2026-10-16 bundle). The delay is 500 ms since #429. Never add an attribute read of a macOS window to that path, and
  never count ticks where you mean time. `_macos_can_skip_tick()` skips the query while
  the same app is in front, from `focused_app_pid()` (`AXFocusedApplication`, in
  process). ⚠️ Not the Quartz window list, which answers about a WINDOW and would skip
  an app activated with every window minimized for ever, and not
  `NSWorkspace.frontmostApplication`, which reads stale off the main thread. A pid does
  not move on a retitle, so a mapping entry matching on a title or a URL still runs the
  query on every tick. [`docs/architecture.md`](../../../PolyKybdHost/docs/architecture.md).

- ⚠️ **Every import of `pywinctl` or `ewmhlib` follows
  `xlib_randr_errors.install()`** (`polyhost/util/`, PolyKybdHost#1192). python-xlib
  0.33 registers its RandR errors at the core codes 1 and 2 as plain `Exception`s, so
  an ordinary `BadValue` raises `AttributeError` mid-read and every later request on
  that X connection spins. On 2026-12-17 a forwarder's Qt main thread spun in
  `ReplyRequest.reply()` for 16 hours and the tray ignored every click. `ewmhlib`
  opens its connection at import, so the call must come first.
  `tests/util/xlib_randr_errors_test.py` fails on an import without it.
- ⚠️ **`LocationService` renews its online record (24 h, 1 h after a failure), so no
  consumer may keep its own copy.** `Sunlight.init_location()` calls `online()` on every
  call and takes the record's coordinates; `on_resolved` runs on the first success and
  again when a refresh changes the country or region, which reapplies the regional flag
  rules. Before PolyKybdHost#1275's review fix, `Sunlight` stopped asking after its
  first fix (`location_known`) and the flags ran only once, so the daily refresh reached
  neither. The tests passed; CodeRabbit found it. When a value gets a refresh, grep every
  reader that caches it.

## Threading (HID worker)

The Qt main thread does no device I/O after startup. `HidWorker` owns the device and runs
the periodics (reconnect probe 1 s, crash autocheck 1 s, console 250 ms, daylight
brightness 10 min). [`docs/hid-worker-refactor.md`](../../../PolyKybdHost/docs/hid-worker-refactor.md).

- **No synchronous language enumeration at startup.** The first probe must see
  False→True and run the full fresh-connect flow.
- **The probe is debounced (3 strikes).** The keyboard stops responding for hundreds of
  ms after a large overlay transfer, and one failed probe would start a wipe-and-resend
  loop.
- ⚠️ **Nothing the firmware prints during a flash reaches the host.** Use
  `tools/poly_console.py` in a second terminal. A timestamp gap spanning the flash is
  expected.
- **`FW_UP_COMMIT` has four status bytes**: `.` accepted, `?` waiting for the physical
  ACCEPT/REJECT (re-poll), `S` not validly signed, `!` CRC mismatch. Don't collapse them.
  The host may cancel the prompt, never accept it.
- **`polyctl fw version` is a live query (cmd 0x43)** and fails with an error during a
  flash.
- **No blocking the main thread with network I/O either.**
- ⚠️ **`worker.run_sync()` submits with `front=True`**, so a sync call (every
  `_device_call`) runs before jobs queued earlier. A queued job that acts on state it
  read at submit time must check that state again when it runs, on the worker. A MIDI
  guide cancel, queued by a focus change, ran after a manual `key_attention` that had
  jumped ahead and stopped it (CodeRabbit on #813). The fix records a worker-side
  counter in the guide's owner and compares it when the cancel runs
  (`PolyCore._manual_ring_seq`).
- ⚠️ **A submenu's device state, and a menu click's core call, run off the GUI
  thread** through `MenuFetcher` (`gui/menu_fetch.py`): a client-mode RPC has no
  timeout, and a menu that waited on it froze the tray. Clicks go through
  `_core_click` / `_report_async`, in click order. [`docs/tray-ui.md`](../../../PolyKybdHost/docs/tray-ui.md).
- ⚠️ **A modal opened from a bridge handler dispatches the other queued bridge events.**
  Route every dialog a bridge event can open through one serializer (#257).
- ⚠️ **A COM object never crosses a thread; every thread that calls COM initializes it.**
  A violation kills the headless daemon with a native access violation and no log line
  (seen twice; the sign is `0x80010108` dumps in `crash_log.txt`).
  `polyhost/services/shortcut_source/uia.py` is the pattern.
- ⚠️ **A long accessibility-tree walk through comtypes on a background thread stalled
  the whole daemon.** One 2 min 17 s UIA walk of a Chrome tab made the window tick
  take 63.9 s, 38.4 s and 89.1 s, and the tray menu as slow (2026-10-15). Three
  unrelated threads stalling together points at the interpreter lock; that cause is
  inferred, not measured. Moving the walk to a helper process
  (`shortcut_source/out_of_process.py`) removed the stalls in two field bundles
  (2026-10-16). Ordinary background Python work does not need this. A walk of
  thousands of native calls (comtypes, pywin32, D-Bus) does. History and log lines:
  [`docs/generic-icons-plan.md`](../../../PolyKybdHost/docs/generic-icons-plan.md) → *A browser walked again
  on every tab switch*.
- ⚠️ **The Linux AT-SPI walk runs in the same helper process, and the host never calls
  `Atspi.init()`** (PolyKybdHost#1179). On a harvest thread a native fault in libatspi
  ended a forwarder with no log line (XFCE, 2026-12-17: segfault in `get_name()` while
  reading xfce4-appfinder). libatspi is not thread-safe, and its D-Bus connection is
  on the default GLib context, which Qt's event loop runs on the main thread. The host
  asks only `atspi.host_side_reason()` (PyGObject and the typelib); the helper checks
  the bus before each read. A crash there logs `Shortcut harvest helper exited
  (code -11)` with the dump, and the forwarder retries after a backoff.

- ⚠️ **Hold Python's garbage collector around a Qt call that walks all widgets**
  (`app.setStyle()`, `app.setStyleSheet()`, `app.setPalette()`): use `_widgets_kept()` in
  `gui/theme.py`. Qt sends an event to each widget, the collector can start in a Python
  event filter and free a closed window, and Qt then reads freed memory. It ended two full
  test runs with exit code 139 in `apply_theme` (2026-12-25), and it can end the app at a
  theme change. For a crash like this, run the suite with `ulimit -c unlimited` and read
  the dump with `gdb -batch -ex bt .venv/bin/python core`: Python's own dump names only the
  Python line. When `/proc/sys/kernel/core_pattern` names `systemd-coredump`, there is no
  `core` file: use `coredumpctl debug`.

## Protocol and the connect gate

The host connects to any firmware with protocol ≥ `MIN_SUPPORTED_PROTOCOL` (2), then
gates each feature with `FEATURE_MIN_PROTOCOL` (`device/poly_kybd.py`). `__protocol__`
(`polyhost/_version.py`) is the newest protocol the host knows. Read the number there.
It changes together with firmware `PROTOCOL_VERSION`. [`docs/protocol-gate.md`](../../../PolyKybdHost/docs/protocol-gate.md).

- ⚠️ **Every new device command must be version-gated**: the `FEATURE_MIN_PROTOCOL`
  entry, `self.supports()` in both accessors, the GUI menu gate, `polyctl`, and the
  protocol number of the release on both sides. Increase it only when `main` has the number of
  the published firmware ([`docs/releases.md`](../releases.md) → *Protocol numbers*). An ungated
  command NACKs at runtime on older firmware.
  `tests/device/protocol_gate_sweep_test.py` and `tests/core/core_protocol_sweep_test.py`
  enforce it: a new `Cmd` needs `CMD_MIN_PROTOCOL` in `device/mock_firmware.py`, a new
  `PolyKybd` method a `CALLS` entry. The `add-gated-hid-command` skill does the whole job.
- **Firmware update ignores the protocol gate.** Flash actions gate on
  `_fw_actions_allowed()`, never on `self.connected`.
- ⚠️ **`parse_id_version_block` finds the font-pack `V` block positionally**, so the
  firmware appends anything new after it.
- ⚠️ **The raw channel is strictly request/response**, and the stale-reply drain relies
  on it.
- **The bulk pipe is optional and probed, never assumed.** `probe_bulk_pipe()`
  (`device/bulk_pipe.py`) finds the CDC port by VID/PID and PINGs it; absent, busy
  and mute ports all read as `transport == "hid"`, and the tray wears the violet
  `phid` mark. The tooltip shows the measured rate ("0.6 MB/s link"), never
  the words "bulk pipe". Nothing in the HID protocol announces the pipe; a pipe
  command is gated on the PING protocol (`PIPE_PROTO_*`), not on `__protocol__`.
  The firmware update's chunks and every resource flash's chunks (font packs,
  the icon library, game data, engine pack) go over it (`stream_firmware`, 4
  frames in flight, never unpaced) and fall back to HID from the keyboard's
  cursor. ⚠️ A flash path takes its port from `PolyCore.pipe_port_for_update()`
  and nowhere else: that is the one place `dev_force_hid_link` turns the fast
  link off, and a path that reads the cache directly ignores the switch.
  [`docs/architecture.md`](../../../PolyKybdHost/docs/architecture.md) → *Transport probe*.
- ⚠️ **`expect(Cmd.X)` also matches a NACK.** On a closed range, read the verdict at
  `reply[2]` before reporting success. `set_idle_timeout`, `set_glyph_size`,
  `set_idle_style` and `set_glyph_script` do (PolyKybdHost#1105).
- ⚠️ **A PR that changes `__protocol__` conflicts with `main` as soon as the version-bump
  commit of another merge lands**, because both edit `polyhost/_version.py`. A PR with a
  merge conflict runs no `pull_request` workflows: when a PR shows no CI runs at all, read
  `mergeable_state` (`dirty`). Merge `main` in and keep `main`'s version with the PR's
  protocol (host #1266, 2026-12-22). This happens only while `__patch__` and
  `__protocol__` are on neighbouring lines. Since PolyKybdHost#1340 a comment line
  separates them, and git merges both edits. Keep that line.

## Font pack, icon library and overlays

N per-family bundles in `polyhost/res/fontpack/`, flashed per slot on connect.
[`docs/fontpack.md`](../../../PolyKybdHost/docs/fontpack.md); inspect/extend dialogs:
[`docs/fontpack-tools.md`](../../../PolyKybdHost/docs/fontpack-tools.md).

- ⚠️ **A bundle can report a failed flash and still read up to date** (FONTPACK writes in
  place). The core remembers failures and re-flashes regardless of version. One bundle's
  failure must not abort the pass.
- ⚠️ **GET_ID's version block is the LOWER of the two halves since protocol v20**, but
  only once the master has read the slave's versions; until then (after boot or a link
  drop, a slave that cannot answer, older firmware) it is the master's alone. A current
  version is therefore no proof the slave has the bundle: keep `slave-unconfirmed` and
  the re-flash queue. [`docs/fontpack.md`](../../../PolyKybdHost/docs/fontpack.md).
- ⚠️ **`install_doompack` sends executable code.** The `.plyx` is signed (FW-9, fixed);
  `.whx` and `.plyf` are not. The `.sig` handling in `hid_fw_up` covers the firmware
  image only.
- **Bundle 8 is the overlay icon library** (`icons.plyi`, cmd 42, v20), built by
  `scripts/build_icon_library.py`, ids frozen in `res/fontpack/icon_ids.yaml`. ⚠️ Rebuild
  it in batches, never per overlay change (maintainer's rule): each rebuild re-flashes
  every keyboard. An icon enters the library only if more than one app uses it.
- ⚠️ **One switch shows at most 600 distinct images** (`OVERLAY_POOL_CAPACITY` =
  firmware `NUM_OVERLAY_SLOTS`). It counts images, not keys. Past 600 the extra keys stay
  blank with a warning.
- ⚠️ **The MRU claim pass and the send loop must agree on which image a key ends up
  showing.** Change one, change the other, and run `tests/device/mru_claim_test.py`.

## Device features

Glyph script (cmd 30), legend size (cmd 34), macros (36–38), idle timeout (40): each is
a `PolyKybd` accessor behind a gate, a `PolyCore` method, an `M_*` control method, the
`RemoteCore` mirror, a `polyctl` subcommand and a gated tray submenu.
[`docs/device-features.md`](../../../PolyKybdHost/docs/device-features.md).

- ⚠️ **`GlyphScript` is an open range and `GlyphSize` a closed one, on purpose.** Never
  make them consistent; `tests/device/poly_kybd_capabilities_test.py` pins it.
- **Label the idle timeout from the SECONDS in the reply** (`IdleTimeout.label_for()`),
  so an older host still names a preset newer firmware added.
- **Macros are read-modify-write of the whole buffer**, and the label meter is in
  pixels, not characters.

## Layout editor

Key geometry, the case plate, preview modes and their data:
[`docs/layout-editor.md`](../../../PolyKybdHost/docs/layout-editor.md). Read it before touching
`gui/layout_dialog/` or the export scripts.

- **Key geometry comes from the KLE** (`polyhost/res/polykybd-split72.json`), not QMK's
  `layouts` grid. The plate is the case SVG, not `Edge.Cuts`.
- Why a keycap shows what it shows, and which layout the host must select for it:
  [`../glyph-decisions.md`](../glyph-decisions.md). Read it before changing the preview, the
  layout selection or the CLDR import.
- ⚠️ **For a wrong preview, run `python tools/preview_doctor.py` first.** Three
  reports were one stale clone.

## Tray, settings and the forwarder

Menus, theme, brightness rows, WinCompose install, unicode-mode watcher:
[`docs/tray-ui.md`](../../../PolyKybdHost/docs/tray-ui.md). Icons: [`docs/icons.md`](../../../PolyKybdHost/docs/icons.md). ⚠️ The
per-application ESC mark has a rule of **no per-application configuration**:
[`docs/generic-icons-plan.md`](../../../PolyKybdHost/docs/generic-icons-plan.md).

- ⚠️ **`editor_plugins.install()` and `remove()` skip their file scan when given
  `statuses=`.** A cached `STATE_INSTALLED` then lets `remove()` delete plugin files the
  user edited by hand since the page was shown. Pass `statuses=None` right before a
  change. That scan can start GDB (up to 10 s), so a GUI page runs the change on its
  worker thread (`RowsPage.APPLY_ON_THREAD`) and reads its widgets first, on the GUI
  thread, in `before_apply()` (CodeRabbit on #877; the old shell title dialog had the
  same call).
- **The tray app and the forwarder are translated into 20 languages**
  ([`docs/i18n.md`](../../../PolyKybdHost/docs/i18n.md)). Every string a user reads in `gui/`, `host.py` or
  `forwarder.py` goes through `_()`, `_f()` or `_nf()` from `polyhost.i18n`;
  `tests/i18n_test.py` fails on an unmarked literal handed to a Qt text call. After
  changing one, run `python scripts/i18n_strings.py update`. Logs, `polyctl` output and
  the core's messages stay English on purpose. ⚠️ Status text a dialog shows from the
  device layer or a downloader (`hid_fw_up`, `updater`, `wincompose_install`) is a
  module-level `M_()` template, shown through `translate_message()`. A new message there
  that is an inline f-string shows in English and no test notices. ⚠️ A function that calls `_()` must not
  also assign `_` (`ok, _ = f()`): Python makes `_` local and the call raises
  `UnboundLocalError`. ⚠️ `tests/i18n_test.py` passes with EMPTY translations, so a
  merged PR can ship English strings: the 8 Clear Logs strings of #391 reached 1.17.20
  untranslated. Before a release, `translate-ui-catalogs`' `list_untranslated.py` must
  report 0.
- **Texts and controls in a window** (maintainer's test rounds, 2026-12-23):
  - A message names the thing, never only a count. "Rules that are not followed: 1" told
    the tester nothing. List the rules.
  - A question about unsaved work says what is not saved. "Discard changes that are not
    saved?" came up when the tester thought everything was saved.
  - A button says what it does: "Install Windows Layout", not "Turn on".
  - A name says whose thing it is. "User languages" also fits the user's own system
    language, so the menu entry is "Custom Languages".
  - With few choices and enough room, show them all as a button group, not as a
    drop-down list.
  - Show the save state and the next step where the user looks first. A status line at the
    bottom of the window was not seen.
  - Render every changed window in the light and the dark theme, and look at selected and
    pressed controls, before you ask for a test. White text on a white selection and
    green icons on blue both reached the tester.
- **Developer mode adds a submenu and rearranges nothing.** It is a persisted setting,
  separate from log verbosity.
- ⚠️ **`managed_connection_status` disables every top-level action first.** Re-enable a
  new group parent there.
- ⚠️ **A tray balloon is not shown on macOS** (no bundle id). Never make a balloon the
  only way to show anything; `_balloons_reach_user()` is the gate. `IconStateManager` owns
  the tooltip; use `set_base_tooltip`.
- **Settings side effects go through one hook, `PolyCore.note_settings_changed()`.**
- ⚠️ **`PolySettings.save()` merges per key against the file, under a cross-process
  lock, and never raises.** Daemon and tray both save, so a whole-file rewrite reverts the
  other. It returns whether it wrote; check it before telling the user a change was
  saved.
- ⚠️ **`settings.yaml` holds only the values someone chose** (`settings_format: 2`);
  every other key is `DEFAULT_SETTINGS`, read at each start. So a changed default
  reaches every user who never set that key. For a known key `read_setting()`
  falls back to `DEFAULT_SETTINGS`, not the caller's default; only an unknown key gets
  the caller's. An old full file is migrated once
  (values equal to today's default are dropped).
- ⚠️ **The forwarder is a second tray app on a different machine.** A feature added to
  `host.py` is absent there until wired separately. Its settings are an allow-list
  (`FORWARDER_SETTING_KEYS`). Put process-wide Qt identity in `main_app`.
- ⚠️ **A wrong icon name fails silently** (`tests/gui/icon_assets_test.py` guards it).
- ⚠️ **Check whether a platform path ever did its job before disabling it** (macOS language
  switching never once switched an input source).
- **Input helpers**: `LangComp(platform)` requires its argument, and
  `get_current_language` and `set_language` use one namespace. Details in
  `docs/architecture.md` → *Platform input abstraction*.

## Updates, autostart and the daemon

[`docs/autostart.md`](../../../PolyKybdHost/docs/autostart.md).

- ⚠️ **User installs do not have `tests/` or `res/overlay_sources/`, except its
  `<app>/*.yaml` specs.** The installers clone sparse and the updater skips the same
  paths (`updater.SPARSE_PATTERNS` / `is_build_only()`, kept equal by
  `tests/services/updater_build_only_test.py`). A runtime read of any other file there
  works in a checkout and fails on every install: move the file to `res/` instead.
- ⚠️ **Three locks, three files**: `claim_instance()` guards the control endpoint
  (daemon), `claim_gui()` the tray icon, `claim_forwarder()` the forwarder. The last
  two wait ~3 s because the post-update relaunch starts the replacement before this
  process exits.
- ⚠️ **Registering autostart must never start the app** (macOS `RunAtLoad` once started
  a second copy that locked the device for 50 minutes).
- **The daemon applies a GUI self-update, not the client**, and the GUI waits for the
  endpoint to go down and back up before relaunching.
- ⚠️ **Every relaunch goes through `spawn_detached()`**, with `pythonw.exe` on Windows.
- **Launchers are in the platformdirs config dir, not the checkout.** The Windows task
  is named `PolyHost`.
- **`updater.preflight()` runs before the download**, for the tray, daemon and `polyctl`.
- ⚠️ **Every macOS entry point must set its activation policy, the daemon included.**
  A non-bundled Python process that calls the window-server APIs gets a Dock tile with
  the interpreter's generic rocket icon, and the daemon calls many of them (pywinctl,
  the Quartz window list, the Accessibility reads). `run_headless` sets
  `macos_ui.hide_dock_icon()` after the endpoint claim and before `HeadlessHost`;
  `host.py` and `forwarder.py` always did.
  [`docs/architecture.md`](../../../PolyKybdHost/docs/architecture.md).

## When something is reported broken

Logs, crash reporting, the problem report and forwarding's silent failures:
[`docs/diagnostics.md`](../../../PolyKybdHost/docs/diagnostics.md); telemetry:
[`docs/telemetry-internals.md`](../../../PolyKybdHost/docs/telemetry-internals.md). Reading a log bundle is the
`triage-log-bundle` skill.

- ⚠️ **A new log file is not collected unless `LOG_SOURCES` lists it**, and its lines need
  a timestamp prefix `slice_lines` can read.
- ⚠️ **Never rotate, delete or `os.replace` `crash_log.txt`.** `faulthandler` holds its
  descriptor. Clear it by truncation.
- ⚠️ **`polyctl logs` must work with no host running.**
- ⚠️ **The problem scan matches a curated `CONSOLE_PATTERNS` list, never keywords.** A new
  firmware failure message needs an entry.
- ⚠️ **"The tray icon is gone" is not "the app crashed".** The daemon may still own the
  device. Check the process list in pairs.
- ⚠️ **The telemetry payload is an allow-list at both ends** (`build_payload()`). There
  is no in-app consent step, so keep the one INFO line printed at every start.

## Platform and testing traps

Test recipes, fixture traps and the deadlock post-mortem: [`docs/testing.md`](../../../PolyKybdHost/docs/testing.md);
the mock keyboard (`dev_mock_primary`): [`docs/mock-device.md`](../../../PolyKybdHost/docs/mock-device.md).
Tests are unittest, not pytest; GUI tests need `xvfb-run -a`.

- ⚠️ **GUI test groups that run at the same time each need their own X server number**:
  `xvfb-run -n <N> -s "-screen 0 1280x1024x24 -noreset" .venv/bin/python -m unittest <module>`
  with `QT_QPA_PLATFORM=offscreen` and a different `<N>` per group. Without
  the numbers and `-noreset`, correct tests failed with "Connection reset by peer"
  (2026-12-23).

- **A real AT-SPI walk runs in the container** (2026-12-17): `apt-get install -y
  at-spi2-core mousepad`, then under `xvfb-run -a dbus-run-session -- bash script.sh`
  start `/usr/libexec/at-spi-bus-launcher --launch-immediately &` and `mousepad &`,
  and run the code with `PYTHONPATH=. /usr/bin/python3.12`: the system PyGObject is
  built for 3.12, which the venv's newer Python cannot load. mousepad gave 32
  shortcuts from 322 nodes. Use it before trusting a mocked AT-SPI change.
- ⚠️ **Before you write a new test file, read `docs/testing.md` → *Six CodeQL Python
  rules*.** Two of the three findings on #1156 (2026-12-16) were the
  `import` plus `import from` rule that section already lists.

- ⚠️ **A macOS job in "Host tests" that was cancelled with 0 steps is GitHub runner
  capacity, not a test failure.** It turns the run red. Read the other jobs before you
  call the whole run capacity: they can still have real failures. GitHub gives up on the
  macOS job after about 15 minutes, and its log returns 404 (`BlobNotFound`). Read the reason from the annotations:
  `gh api repos/thpoll83/PolyKybdHost/check-runs/<job-id>/annotations` shows "The job was
  not acquired by Runner of type hosted even after multiple attempts". Re-run the job
  when you need its result. On 2026-12-17 this made three runs red, including `main`
  after a merge (run 50153131992), while Ubuntu and Windows passed.

- ⚠️ **Register the MCP server with the output of `polyctl mcp --setup`, never with a
  bare `polyctl mcp`.** An AI client starts the command outside the shell that activated
  the venv, so a `polyctl` that is only in the venv is not on its `PATH`: the start
  fails at once and the client reports "Connection closed" (Windows test round,
  2026-12-02). `--setup` prints the `claude mcp add` command and the JSON entry with
  the absolute path (PolyKybdHost #1084; `docs/mcp-server-plan.md` → *Using it*).
- ⚠️ **`hook_install.apply` writes an existing agent config in place, on purpose.**
  `polyctl mcp install` and `polyctl agents hooks install` use it. A temporary file plus
  `os.replace` drops the file's ACL entries and owner, and the new file can take a
  default ACL from the folder, which can widen read access to a config with API keys
  (CodeRabbit, #1128). So the text is encoded before the file is opened, the old text is
  written back when the write fails, and `<file>.polykybd.bak` is written first and is
  always 0600. A crash during the write is the one gap left; the backup covers it.
  Reviewers propose the atomic replace again (J-Bot did on #1128): answer with this
  trade-off, do not switch.
- ⚠️ **A text-mode `open()` on a non-ASCII file we ship needs `encoding="utf-8"`.**
  Windows decodes with cp1252, and the lucky outcome is a crash; usually it is silent
  mojibake. Files the user owns keep the platform default. Re-run the AST sweep over the
  whole tree; three hits remain, all user-owned.
- ⚠️ **The suite cannot execute the platform input paths** (Win32, Carbon, pynput). A
  passing suite says nothing about them; plan a test on hardware.
- ⚠️ **A `skipUnless` guard that checks less than the code needs can hang the suite** on
  a modal dialog. Derive the guard from the function the code calls.
- ⚠️ **A change to concurrent file access is not done when the tests pass.** Mutation-sweep
  it and race it with real processes.
- **Run the real entry point once before believing a mocked suite.**
- ⚠️ **`font_downloader_test.test_yaml_matches_firmware_copy` compares the host's
  `noto-fonts.yaml` with the `qmk_firmware` checkout beside it.** It fails when
  that checkout is out of date. Before calling it drift, compare with
  `git -C ../qmk_firmware show origin/PolyKybd:keyboards/polykybd/fonts/noto-fonts.yaml`
  (the only failure of the full suite before #1087 and #1097; the host file
  matched `origin/PolyKybd` both times).
- ⚠️ **The `.gitignore` rule `profile.*` hides any `profile.py`.** It hid
  `tests/fuzz/profile.py`, so every fuzz module failed to import in a clean clone while
  the local suite passed (7022 tests, CodeRabbit on #1026). Run a new test package from a
  clean `git archive HEAD | tar -x -C <dir>` extract.
- ⚠️ **Test methods appended after `if __name__ == "__main__":` never run.** Check the
  test count changed.
- ⚠️ **`patch.object(Class, "method")` does not reach a fixture that already bound it.**
- ⚠️ **A stale `.pyc` can survive a correct fix.** Clear `__pycache__` after restoring too.
- ⚠️ **`polyhost/forwarder.py` is untestable here** (pywinctl at import). Put logic worth
  testing in a Qt-free module.
- ⚠️ **A test file's import guard catches only `ImportError` from PyQt5.** Import the
  application modules outside the `try`: an `except Exception` around them turns a
  broken module into skipped tests and an `OK` run (CodeRabbit on #877, 31 tests).
- ⚠️ **Windows PowerShell 5.1: `& tool.exe | Select-Object -First 1` stops the native
  program early, and `$LASTEXITCODE` is then not 0.** Read all output first:
  `$out = @(& tool.exe ...)`, check `$LASTEXITCODE`, then take `$out[0]`.
  `install-app.ps1` failed this way only under 5.1, after `uv python install` had
  worked; the same step passed under PowerShell 7 (#875). CI runs both shells.
- ⚠️ **A script run with `irm ... | iex` runs in the user's own session.**
  `$ErrorActionPreference`, `$ProgressPreference`, the script's variables and every
  `$env:` value it sets stay after it ends. Wrap the body in `& { ... }` and save and
  restore process environment variables in `finally` (`install-app.ps1`, Revix on
  #875: a leaked `UV_PYTHON_INSTALL_DIR` sent the user's next `uv python install` into
  the PolyKybd folder).
- **Linux HID access and the fast link need the udev rule** `polyhost/device/99-hid.rules`
  (hidraw and tty lines). The tray offers the install through pkexec
  (`services/linux_udev.py`); `scripts/install.sh` copies the same file. Never write a
  second copy of its lines anywhere: the installer's inline copy drifted and lost the
  fast link on every fresh Linux install (1.17.28, 1.17.29). `check_rule_file()` runs
  before pkexec: the file must be owned by the current user, not world-writable, and
  every entry must use one of five allowed keys. That is what lets root install a file
  from a user-owned checkout without taking a planted `RUN` line with it; keep it when
  the rule file grows. ⚠️ A POSIX-only name as a default argument (`_uid=os.getuid`)
  is evaluated at import and stopped the Windows tray (1.17.30, never published, #413).

## Cloudflare (telemetry, agent relay and poly-geo)

Three Workers on `*.polykybd.workers.dev`, their API tokens, deploy workflows and the
free-plan limits: [`../cloudflare.md`](../cloudflare.md). Read it before you touch a token.

- ⚠️ **Cloudflare answers Python's default User-Agent with 403 `error code: 1010`.**
  Every client sends its own User-Agent (`cloud_hook.py`; the location lookup sends
  `polykybd-host/<version>`).

## Releases

Host tag `vX.Y.Z`, version in `polyhost/_version.py`. Shared rules are in polykybd-claude;
mechanics and the `release-notes` branch: [`docs/releases.md`](../../../PolyKybdHost/docs/releases.md).

- ⚠️ **On a version mismatch, `release.yml` marks the release a prerelease.** Failing
  the job alone retracts nothing: this workflow uploads nothing, and the release is
  public before the step runs. A prerelease is not in `releases/latest`, the only URL
  `updater.py` reads, so no app finds it after that. An app that already offered it
  keeps the offer until its next successful check. The tarball users install is
  `archive/refs/tags/<tag>.tar.gz`, so the fix is still to move the tag.
- ⚠️ **The version bump arrives as its own auto-merged PR, because `main` requires a PR.** It
  depends on "Allow GitHub Actions to create and approve pull requests" and on the `main`
  rule requiring nothing more than a PR.
