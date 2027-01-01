---
name: add-gated-hid-command
description: Add a new PolyKybd HID command, or a new flag byte on an existing one, end to end across the firmware and the host — the `PROTOCOL_VERSION` bump, the `FEATURE_MIN_PROTOCOL` gate, the device/core/RPC/CLI/GUI wiring, tests on both sides, both-variant builds, the CLAUDE.md protocol entry, and the right bump label. Use when asked to "add a HID command", "add cmd NN", "let the host set/read X on the keyboard", "add a flag to cmd NN", "bump the protocol", or whenever a host feature needs the firmware to do something it cannot do today. NOT for a host-only change (no firmware round trip), NOT for the overlay/font-pack bulk transports (those are dispatched independently of the protocol version), and NOT for changing what an existing command already does without a wire change.
---

# Add a protocol-gated HID command or flag

The host connects across a **range** of firmware protocols and disables features
individually, so every device-facing command needs a gate. The rules are real and
enumerated — in `docs/repos/qmk_firmware.md` ("Every new device-facing command
MUST be version-gated — no exceptions") and in `docs/repos/PolyKybdHost.md` — but they
live in prose in two files, and the firmware rules note the gate "has been
forgotten twice". This skill is the checklist.

An **ungated** command does not fail cleanly: it connects, then NACKs at runtime on
an older keyboard, instead of greying out its menu entry.

## 0. Decide the shape first

"Yes" means: the change has the protocol number of its release. It increases the number only
when `main` has the number of the published firmware (section 1, step 2).

| You want | Shape | Protocol bump? |
|---|---|---|
| A new command the firmware has never had | new `hid_cmd_NN()` in `s_hid_cmds` | **yes**, and a `supports()` gate |
| A new flag/byte on an existing command | extra payload byte | **yes** — an old firmware IGNORES it, which is the dangerous direction |
| A new *value* in an already open-ended set (e.g. another glyph script) | none | **no** — see `GlyphScript`, deliberately open |
| A per-item flag on data an existing command already carries | a value range the field never uses | **yes** — older firmware must reject the range, not misread it |
| Bulk overlay / font-pack / profiler traffic | dispatched independently | **no** |

⚠️ **Before adding a command or a flag byte, look for an unused value range in a field
the command already sends** (maintainer's rule: keep the payload bytes and the report count small). v25 marks
an overlay mapping pair "no legend" by sending its pool slot `to` plus 600
(`NUM_OVERLAY_SLOTS`): 600..1199 can never be a real slot, older firmware rejects it as
out of pool, and the flagged pairs share the plain reports. The first design, cmd 44
(cmd 33 plus a flag byte), cost a byte per report, separate reports per flag value, a
split-sync bit and two more repair passes, and was rejected for that. Before using a range:

- Read the decoder of the oldest firmware the host still connects to
  (`MIN_SUPPORTED_PROTOCOL`), not only the current one, and confirm it rejects the range.
  The host gate keeps the offset away from older firmware; the rejection covers a gate
  that is wrong.
- Check that the encoded value still fits the width the field is packed at.
- Pin both in unit tests at the range boundaries (599, 600, 1199, 1200 for v25).
- ⚠️ **Make the reply say which request it answers.** When a new setting shares a
  command with an old one, both replies have the same prefix, ACK and shape, so a
  late reply to one request reads as the answer to the other. v44 put the display
  turn-off in cmd 40 beside the idle timeout, and a late idle-timeout reply was
  accepted as the turn-off (CodeRabbit on PolyKybdHost#1181). The fix: every cmd 40
  reply echoes the request byte in `data[6]` (older firmware leaves 0), and each
  host getter accepts only its own byte there.
- ⚠️ **A value that changes what the displays show must check who owns them.**
  v44's cmd 15 value 2 (turn the displays off now) is NACKed while an ACCEPT/REJECT
  prompt is up, whose keys still answer while dark, and during a real DOOM game,
  whose next tick lights the board again (CodeRabbit on qmk#522). The host treats
  that NACK as an answer, not a failure to retry.

⚠️ **Open vs closed ranges are a real design decision, not a default.** An unknown
`GlyphScript` index is accepted and degrades to the normal legend, which is what
lets the host offer faces a keyboard lacks. An unknown `GlyphSize` is NACKed,
because it would otherwise persist as a setting that silently renders small.
`tests/device/poly_kybd_capabilities_test.py` pins that contrast on purpose.

⚠️ **A new payload byte is backwards-compatible on the wire in ONE direction only.**
The host zero-pads every report (`hid_helper.send`), so an old *host* sends 0 and
an old *firmware* reads 0 — fine if you choose 0 to mean the legacy behaviour. But
an old *firmware* also **ignores** your new byte and does the legacy thing while
the caller believes otherwise. That asymmetry is why the flag is gated even though
the wire is compatible. Worked example: cmd 20's VOLATILE flag (protocol 17), where
an old firmware would have **persisted** a mode the caller explicitly asked not to
store.

## 1. Firmware (`qmk_firmware`)

```bash
export QMK_HOME=$PWD && export PATH="/root/.qmk_venv/bin:$PATH"   # container: qmk is off PATH
```

1. `keyboards/polykybd/lib/hid/hid_com.c` — add a handler `hid_cmd_NN()` and register it
   in the `s_hid_cmds` table (`[NN] = {hid_cmd_NN, 0}`; `HID_CMD_OVERLAY_BURST` instead
   of `0` for bulk overlay traffic). A command without a table entry goes to
   `hid_cmd_unknown()`, which first offers it to the firmware-update and font-pack
   transports. So an id with no table entry is not always free: do not take an id of
   a `CMD_FW_UP_*` define (`keyboards/polykybd/lib/fw_update/hid_fw_up.h`) or a `CMD_FONTPACK_*` define
   (`keyboards/polykybd/lib/hid/hid_fontpack.h`). A table entry at such an id takes those reports away
   from the transport. For a new byte on an existing command, read it in that
   command's handler. Reply with `hid_reply(data, NN, ok)` + `raw_hid_send`; NACK an
   out-of-range value unless the range is deliberately open.
   ⚠️ **A command that resets the board replies with `raw_hid_send_before_reset()`.**
   A plain `raw_hid_send()` only queues the reply, and a reset in the next ~100 ms
   loses it or delivers it cut off (40 of 100 rig reboots before qmk#400). Cmds 23,
   25, 43 and `FW_UP_APPLY` use it.
2. `keyboards/polykybd/config.h` — `PROTOCOL_VERSION`: one number per release
   (`polykybd-claude/docs/releases.md` → *Protocol numbers*). When `main` has a higher number
   than the **published** firmware, keep the number of `main` and add to its entry. When both
   are equal, take the next number.
   ⚠️ **Another session can work on a protocol change at the same time.** Before you pick
   the number, list the open PRs and the pushed branches in `qmk_firmware`, `PolyKybdHost` and
   `polykybd-ctnd` that change `PROTOCOL_VERSION` or `__protocol__`, and ask the maintainer what
   else is planned for the release. Changes for the same release share the number.
   When that number is published before yours merges, renumber yours in all three repos
   (`config.h`, `docs/protocol/protocol-history.md`, `_version.py`, the
   `FEATURE_MIN_PROTOCOL` entry and the rig test's gate), then merge the base in. The
   key guide was written as v33; runtime combos (qmk#428, another session) merged with
   v33 first, so the guide became v34 in three repos (qmk#435, host#813, ctnd#147).
3. If it needs to reach the **slave**, bridge it and check the ack with
   `sync_succeeded()` — never bool-test `send_to_bridge()`, every return is non-zero.
4. If it persists, add the field to `poly_eeconf_t` / `poly_sync_t` and follow the
   suspend-only dirty-flag model — no direct EEPROM write, and note that
   `eeprom_update_byte` already skips an unchanged value. Append the field at the
   tail, increase `EECONFIG_USER_DATA_SIZE` in BOTH keymap `config.h` files, and
   ⚠️ leave `EECONFIG_USER_DATA_VERSION` at 159. QMK's default version is the size,
   and a version mismatch zeroes the whole settings block; the zeroed
   `keymap_layers_fmt` then discards the stored keymap and macros. #413 and #418
   each did that on upgrade, until qmk#421 fixed the version. ⚠️ Do not assume the
   new byte reads 0: on a board older than 2026-08-13 the stored keymap began at
   offset 128, so offsets 159 and up can hold old keymap bytes. Make 0 the field's
   "never chosen" value AND add it to the `tail_fmt` reset (`stamp_tail_fmt()` in
   `state_store.c`, the `TAIL_FMT_OK` check in `poly_keymap.c`, qmk#422), which zeroes
   the tail bytes once on a board without the marker. Fields after `tail_fmt`
   (offset 162) need their own marker.
5. Build **both** variants — `config.h` is shared:

```bash
qmk compile -kb polykybd/split72 -km default && qmk compile -kb polykybd/split42 -km default
```

⚠️ Never run two `qmk compile` at once — they share one `.build/` tree and the
collision presents as a bogus `undefined reference`.

## 2. Host (`PolyKybdHost`)

1. `polyhost/device/command_ids.py` — the `Cmd` entry (and any enum the payload uses).
2. `polyhost/device/poly_kybd.py` —
   - a `<FEATURE>_MIN_PROTOCOL = N` constant **with a comment saying what it gates**,
   - the `FEATURE_MIN_PROTOCOL["<feature>"]` entry,
   - the getter/setter, guarded by `self.supports("<feature>")` returning a
     "firmware too old" `(False, msg)` — not an exception.
3. `polyhost/_version.py` — `__protocol__` = the same N.
4. `polyhost/device/poly_kybd_mock.py` — mirror the signature, or every mock-backed
   test breaks on the new keyword.
4b. `polyhost/device/mock_firmware.py` — the emulated keyboard's side:
   - **`CMD_MIN_PROTOCOL[<cmd>] = N`**, the protocol that first knows it. The emulator
     NACKs it on any older keyboard, as `hid_com.c` does for an id with no `s_hid_cmds` entry
     that neither transport takes (`hid_cmd_unknown()`).
     A flag on an existing command is gated in that command's handler instead.
   - a `_HANDLERS` entry when the reply carries DATA. Without one the command gets a
     bare ACK, which is enough for a setter and empty for a getter.
5. `polyhost/core/poly_core.py` — the core method (`_device_call` for a read,
   `worker.submit` for fire-and-forget). Add it to **`CORE_CALLS`** in
   `tests/core/core_protocol_sweep_test.py`.
6. `polyhost/server/protocol.py` + `control_server.py` — the `M_*` method,
   `polyhost/client/remote_core.py` — the mirror. **A daemon-mode GUI is a client, so
   anything not mirrored is unreachable out of the box.**
7. `polyhost/cli/polyctl.py` — the subcommand.
8. `polyhost/host.py` — the menu entry, gated on `self.supports("<feature>")`.

⚠️ **`keeb.supports()` lazily does device I/O** (`query_version_info()` when
`protocol_version` is unset). Anywhere off the worker — a background thread, the
no-I/O status snapshot — use the pure `protocol_supports(self.keeb.protocol_version,
"<feature>")` instead.

## 3. Tests (both sides, and the wire byte)

```bash
# host
.venv/bin/python -m unittest tests.device.poly_kybd_cmd_test \
    tests.device.poly_kybd_capabilities_test tests.core.<your>_test
.venv/bin/python -m unittest tests.device.protocol_gate_sweep_test \
    tests.core.core_protocol_sweep_test     # every method x every protocol
xvfb-run -a .venv/bin/python scripts/run_tests.py   # full suite; --timeout is per test
# firmware, if the logic is pure enough to extract (see base/fw_up_verdict.c)
make test:<name>
```

- **Pin the payload BYTES** in `poly_kybd_cmd_test.py` (`self._payload(...)[:4]`),
  including the flag byte's legacy value — that is the only test that catches the
  host and firmware disagreeing about the wire.
- **Pin the GATE** in `poly_kybd_capabilities_test.py`: the threshold, and a
  refusal below it. ⚠️ When you added a FLAG to an existing command, also pin that
  the **unflagged** form still works below the threshold — the gate is on the flag,
  not on the command, which is ancient. A brand-new command has no unflagged form:
  there, everything below the threshold refuses.
- **The two protocol sweeps FAIL until the new pieces are classified**, on purpose:
  a new `Cmd` without a `CMD_MIN_PROTOCOL` entry, a new public `PolyKybd` method
  without a **`CALLS`** entry (in `tests/device/protocol_gate_sweep_test.py`, with the
  arguments that produce each wire form), and a core method without a `CORE_CALLS`
  entry. Then each method runs against an emulated keyboard of every protocol from
  `MIN_SUPPORTED_PROTOCOL` up, and anything that keyboard would NACK fails the test.
  That is the check that the gate exists; the first run found cmd 31 ungated.
- **Mutation-test** what you added (`mutation-test-suite`). A gate that is never
  exercised is a gate that does not exist.

## 4. Land it

- `keyboards/polykybd/docs/protocol/protocol-history.md` (firmware) — append a `**vN** adds …`
  paragraph to the protocol list, or add to the paragraph of vN when it is already there, saying what the command does, which direction the compatibility runs, and
  anything a reader would otherwise re-derive.
- ⚠️ **Set the bump label at OPEN, and NOT `bump:protocol`** when you bumped
  `PROTOCOL_VERSION` in-source — the label would double-bump it. Since 1.0 a new command
  is usually a PATCH (no label): `bump:minor` only when it brings a feature an owner
  would call new (see Releases in `polykybd-claude/CLAUDE.md`). A label
  applied later races the merge and loses; `create_pull_request` cannot set labels,
  so follow it immediately with `issue_write` + `labels:`.
- **Ship the two repos together**, and say so in both PR bodies. Publish the host
  release first (`polykybd-claude/CLAUDE.md` → Releases): a new host gates the feature
  off on older firmware, while an older host with new firmware leaves it off without a
  message.

## Verify before you call it done

```bash
grep -n "PROTOCOL_VERSION" keyboards/polykybd/config.h        # firmware N
grep -n "__protocol__" ../PolyKybdHost/polyhost/_version.py   # host N — must match
grep -n "<feature>" ../PolyKybdHost/polyhost/device/poly_kybd.py   # constant + table + guard
```

## Pitfalls

- **The gate is the easy thing to forget** — it is also the whole point. A command
  without a `FEATURE_MIN_PROTOCOL` entry connects and then NACKs at runtime.
- **Forgetting `__protocol__` no longer rejects the keyboard**, which is worse than
  the old behaviour: it silently leaves the feature disabled and pins the status to
  "update the host app".
- **A `RemoteCore` mirror is not optional.** Daemon-by-default means the tray is a
  client; an un-mirrored method is missing for every normal user and present for you.
- ⚠️ **A new flag that TRIGGERS side effects must be validated with the whole report
  BEFORE any of them run.** v21's cmd 33 masked the width byte, ran the reset and
  enable flags, and only then let the decoder refuse a bad width — so a malformed
  report switched overlays on over a stale mapping. The unit tests, the rig and the
  hardware round all passed; Sourcery found it (qmk#319). Order the handler as:
  parse, validate everything, then act.
- **Don't bump the protocol for a new value in an open-ended set.** Check whether the
  firmware already accepts unknown values in that range before adding a version.
- **Don't add a getter that returns a cached value** where the caller means "what is
  running right now" — `polyctl fw version` was a cache once, and it lied straight
  after a flash.
