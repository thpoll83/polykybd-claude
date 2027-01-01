# Planned: a feature list instead of a protocol number per feature

Status: an idea, not built. The maintainer wants it after the protocol changes that are in
work (2027-01-01). Ask before you start it.

## Why

The protocol number has two jobs: it says that the keyboard has a feature, and it says that a
format changed. Most increases are of the first kind. With a list of features, only a changed
format needs a new number.

| Change | Today | With the list |
|---|---|---|
| The keyboard types Korean | protocol 58 | entry "Korean typing", same number |
| The keyboard types Japanese | protocol 61 | entry "Japanese typing", same number |
| The font packs move | protocol 60 | protocol number + 1 |

## Proposal

- **One new HID command** returns the features as bits. The host sends it once after it connects.
  A reply of 64 bytes has room for more than 400 features. The host has 54 entries in
  `FEATURE_MIN_PROTOCOL` (host 1.46.7).
- **One append-only file** gives each feature its bit. It is the same in the firmware and the host,
  like `lang_sets.json`, and is in the list of mirrored files. Two branches that add a feature then
  get a merge conflict in git. Two branches that take the same protocol number do not.
- **The host** keeps `FEATURE_MIN_PROTOCOL` for firmware without the command. Most checks
  already name a feature, but they give `protocol_supports()` the protocol number. These calls, and
  the status that the service sends to the app, need the list too.
- **A newer firmware** brings an unknown bit, which the host ignores. The question about a newer
  firmware appears only when the protocol number is higher.
- **The rig** selects a test by feature instead of `min_protocol`.
- **The same command can report the font packs.** This makes room in the reply of `GET_ID`
  ([`releases.md`](releases.md) → *Protocol numbers* has the size limit).

## Before you start

- Take the protocol number and the command number from `main` and the pushed branches. On
  2027-01-01 the branch `feature/epic-turing-jymkas` used protocol 62 and command 55.
- Use the `add-gated-hid-command` skill for the command itself.
- Change the rule *Protocol numbers* in `releases.md` in the same step: a new command then needs an
  entry in the list and no number.
