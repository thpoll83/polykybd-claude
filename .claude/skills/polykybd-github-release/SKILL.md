---
name: polykybd-github-release
description: Cut a GitHub Release for the PolyKybd firmware (qmk_firmware), the host app (PolyKybdHost) or WinCompose (wincompose) — draft customer-facing release notes (newest version first, maintenance-only bumps skipped, concise, informative-over-funny), get the user's review, then publish with the correct tag, title, "latest" flag and CI-built assets (firmware .bin/.uf2/.plyx; wincompose installer/portable/SHA256SUMS). Use when asked to "cut/create/make/publish a release", "release the firmware/host/wincompose", "release vX.Y.Z", "draft the release for …".
---

# PolyKybd GitHub release

Prepare and hand off a **GitHub Release** for one of the three shipping artifacts:

| Target | Repo | Default branch | Version source | Release tag |
|--------|------|----------------|----------------|-------------|
| **Firmware** | `thpoll83/qmk_firmware` | `PolyKybd` | `FW_VERSION` in `keyboards/polykybd/config.h` | `PolyKybd-fw-vX.Y.Z` |
| **Host** | `thpoll83/PolyKybdHost` | `main` | `polyhost/_version.py` (`__major/minor/patch__`) | `vX.Y.Z` |
| **WinCompose** | `thpoll83/wincompose` | `main` | `<AssemblyVersion>` in `src/wincompose/wincompose.csproj` | `PK-X.Y.Z` |

> The `PK-` prefix is not arbitrary — `GitVersion.yml` sets `tag-prefix: 'PK-'`, so the
> build derives its version from tags of exactly that shape. Don't tag wincompose `vX.Y.Z`.

This skill **builds on `polykybd-release-notes`** for gathering commits per version,
but applies a **release-specific voice** (below) and adds two things the plain
notes skill does not: a **mandatory review gate** before anything is created, and
getting the **release metadata / labels** right.

> **Hard rule: never stage notes or hand off a publish command until the user has
> reviewed and approved the notes + metadata (step 3).** You *prepare* the release
> (stage the notes on the `release-notes` branch); the **user publishes it** — a pushed
> tag alone does NOT create a release here (see step 5, the `[skip ci]` gotcha).

## 1. Pick the target & resolve the version range

Confirm which artifact (firmware vs host — ask if ambiguous), then resolve the range
exactly as `polykybd-release-notes` does:

- **Low end = last *published* GitHub release** — `mcp__github__list_releases` for the
  repo, entry `[0]`, strip the tag prefix (`PolyKybd-fw-v` for firmware, `v` for host).
  The list is newest-first. The in-tree version can be **ahead** of the last release
  (bumped-but-unreleased), so always anchor on the release, not the newest bump commit.
- **High end = current tree** — read the version source above.
- If they're equal there's nothing to release — say so.
- **WinCompose has no bump commits to anchor on.** Firmware/host versions are
  produced by `bump-version.yml` at PR-merge time, so their history is punctuated by
  `chore: bump … version` commits. **wincompose has no such workflow** — the version is
  simply whatever `<AssemblyVersion>` currently says, and it only changes when someone
  edits it. So the range is "last published release → csproj", and the per-version
  grouping the notes skill does collapses to a single set of commits.

State the resolved range back before drafting (e.g. "Last firmware release is
0.9.23, tree is 0.9.42 — release notes for 0.9.24 → 0.9.42").

⚠️ **Check the clone is not SHALLOW before you trust the range** — the container's
clones are, and `git log <tag>..origin/<default>` then walks truncated history and
returns a **plausible-looking but wrong** set with no error. Asked for 0.15.2→0.15.14 it
returned commits from the **0.9.54** era, bump-commit boundaries and all (2026-08-26).
The tag itself resolves fine, so "the tag exists" proves nothing.

```bash
git rev-parse --is-shallow-repository                  # true => the range below is a lie
git fetch origin --unshallow --no-recurse-submodules   # ~45 s
git fetch origin 'refs/tags/*:refs/tags/*'             # host clones may lack the tag
```

⚠️ **A repo that is not attached has no releases API and no checkout.** `add_repo` with
`access: "read"` gives git reads only, and `gh api repos/<repo>/releases` returns 403. To
see whether it has unreleased changes without attaching it with push access:

```bash
curl -sS https://raw.githubusercontent.com/thpoll83/qmk_firmware/PolyKybd/keyboards/polykybd/config.h \
  | grep FW_VERSION                                    # the tree's version
GIT_LFS_SKIP_SMUDGE=1 git clone -q --no-checkout --depth 80 --filter=blob:none \
  --single-branch -b PolyKybd https://github.com/thpoll83/qmk_firmware fwlog
git -C fwlog log --first-parent --format='%h %ad %s' --date=short -40
```

The blobless clone has the commit messages only and finishes well inside five minutes.
Compare the tree's version with the version the last host release names (the host notes
say which firmware to pair with). The firmware release list itself still needs the user,
or an attach with push access. (2026-11-25: this found firmware 1.13.36 with a stack
write and three split-frame bounds fixes past 1.13.34, after an earlier answer of
"nothing to release".) Do not run `git reset --hard origin/<default>` in a checkout that
holds a feature branch to read the range: the auto-mode classifier denies it. Use
`git show origin/<default>:<path>` or `git worktree add --detach <dir> origin/<default>`.

Gather the commits per version with the `polykybd-release-notes` mechanics (bump
commits are the boundaries: `chore: bump firmware version to X.Y.Z [skip ci]` /
`chore: bump host version to X.Y.Z [skip ci]`; pull commit bodies + the relevant
`CLAUDE.md` "Investigations" write-ups for the real mechanism).

## 2. Draft the notes — release voice (differs from `polykybd-release-notes`)

Apply these four rules on top of the base skill's per-version gathering:

1. **Newest version first.** Reverse-chronological: lead with the most recent version,
   older ones below. (The plain notes skill defaults oldest-first; a *release* leads
   with what's new.)
2. **THREE TIERS, not two.** Sort every interval in the range into one of these, and
   give it the weight the tier says — this is the rule the whole format hangs on:
   - **Customer-facing** (a feature, a fix an owner would notice, anything that changes
     what the keyboard or the app does for them) → its own `## X.Y.Z — theme <emoji>`
     section with 2–5 bullets. This is where the detail goes.
   - **Everything else that is still real** (a developer tool, an internal artifact that
     had drifted, a minor UI slip) → **collapse to a minimum**: a section with **no
     emoji** and one short paragraph, or a single bullet. The published `v0.19.1` does
     exactly this for its lesser entries.
   - **Pure maintenance** (docs, refactors, CI, test-only, dependency and version
     plumbing) → **no section at all**; fold the numbers into the single trailing
     "Plus maintenance releases 0.9.x–0.9.y 🧹" line. The versions still increment;
     you are trimming the *notes*, not renumbering.
     ⚠️ **Build that line from the version list, not from memory.** List every version
     in the range (the auto-bump commits, or the tags), mark each one as given a section
     or folded, and check that every folded version appears in the line. A host draft
     (2026-10-10) folded 1.16.3–1.16.5, 1.16.7 and 1.16.9 but left out 1.16.10–1.16.11,
     and the user had to add them. A gap in the line reads as versions that never
     existed.
     ⚠️ **The other way round too: a version number can be skipped.** Merges that land
     close together can end in one bump commit, so the tree went from 1.13.31 to
     1.13.34 and 1.13.32 and 1.13.33 never existed (firmware, 2026-11-24). Take the
     versions from the bump commits (`git log --format=%s <tag>..origin/<default> |
     grep -o 'version to [0-9.]*'`), not from a range, so the line names none that
     never existed.
   ⚠️ **Judge the interval by its DIFF, not by its commit subjects.** An interval whose
   log reads like docs can still carry a user-facing fix in the same merge — a clipped
   UI label and a stale preview stamp were both dropped into the maintenance line on the
   strength of their subject lines alone (2026-09-16), and both were things an owner
   would notice. Read the commit BODIES before consigning an interval to the 🧹 line.
3. ⚠️ **LESS IS MORE. One to two lines per bullet.** This rule has now been wrong in
   both directions on the same release (2026-09-16): first "concise, 1–3 tight bullets"
   produced something the user rejected as under-detailed, then the correction produced
   four- and five-line bullets and was rejected as "too much details overall". The
   published releases are the calibration — go and read the newest one before drafting.
   - A bullet is **one or two lines**. It names the change, what it does for the user,
     and the one load-bearing identifier or number (`cmd 30`, `protocol v9`, "reported
     39% at full brightness", "no log line").
   - **Keep the symptom, cut the forensics.** "The daemon died with no log line, taking
     the keyboard connection with it" earns its place — a reader recognises that. The
     COM error code, the crash-dump contents, the test that now guards it and the
     tap-hold constants do not; they belong in the commit and the docs.
   - A section may open with **one sub-headline sentence** before its bullets when the
     version has a theme worth naming. It is optional, not a slot to fill.
   - **A number must be one the user experiences** ("about 11 s instead of 50 s",
     "after 500 ms"). Test-rig statistics, such as replies lost in 100 reboots or
     milliseconds per fill report, stay in the commit (maintainer's edit, v1.9.9,
     2026-10-22).
   - **Word a privacy or security fix as what is now protected**, not as what leaked
     before ("keeps all location data out of the logs", v1.17.40).
   - **Inline ⚠️ only on something the reader must act on or could be bitten by.**
   If you cannot say it in two lines, the bullet is carrying development detail. Cut
   until it is the change and its consequence.
4. **Informative over funny.** A short theme + a single on-brand emoji is fine and
   matches past releases ("OS Shortcuts", "Glyph Script control", "Full Duplex Split
   Sync") — but don't force jokes or a punny "theme in quotes". Lead each line with
   what it does *for the user*.

Still **honest and correct**: when a change bumps `PROTOCOL_VERSION`, say so and note
that host and firmware must be updated **together** (the connect gate is exact-match) —
that's the one piece of deep detail a user genuinely needs.

Per-version shape (read the last published release for a full worked example):

```
## 0.9.NN — <short theme> <emoji>
<Optional single sentence naming the theme.>

- **<The change>** — what it does for the user, plus the one identifier or number.
- ⚠️ **<A caveat>** — what to watch for, in a line.

## 0.9.MM — <lesser thing, NO emoji>
One short paragraph. No bullets.

Plus maintenance releases 0.9.x–0.9.y 🧹
```

**Lead the whole body with the compatibility line**, before the first `##`: whether the
protocol moved, what that means for the other artifact, and — when it did move — which
published version of the sibling is behind and what the user loses by not updating both.
When the protocol did NOT move, say so explicitly and say the two can be updated
independently; that is the opposite of the usual advice and worth stating.

## 2b. WinCompose only — three things to do BEFORE the review gate

WinCompose needs manual prep the other two repos automate away. Do all three, then
include them in what you show the user at the review gate.

1. **Bump `<AssemblyVersion>` in `src/wincompose/wincompose.csproj`** if the release
   should carry a new number. There is no `bump-version.yml` here, so nothing does it
   for you. Everything downstream derives from it: `iscc` reads the built exe's version
   resource, which names `WinCompose-Setup-<ver>.exe`, and the workflow derives the zip
   name and the tag's expected assets from the same value. `AssemblyVersion` is 4-part
   (`0.9.16.0`); the release uses MAJOR.MINOR.REV.
2. ⚠️ **`Latest:` in `status.txt` is bumped AFTER the release is published, NOT
   here.** It is the one piece of release prep that must not land early, and this
   step used to say the opposite — which cost a real 20-minute window on 0.9.18
   (2026-09-07), where every install was told 0.9.18 existed before it did.
   `Updater.cs` reads that file from
   `raw.githubusercontent.com/thpoll83/wincompose/main/status.txt` — from **`main`,
   not from the releases** — and offers a download the moment `Latest` exceeds the
   running version. So merging the bump before publishing announces a release that
   is not there yet; the `Installer:`/`Portable:` URLs resolve `releases/latest`, so
   the user is not 404'd, they are quietly handed the version they already have,
   which is worse to diagnose. **The repo's own `RELEASE.md` step ④ has always said
   "once the release exists" — it is the authority here, and this skill contradicted
   it.**
   ⚠️ It still **fails silently in the other direction if you forget it entirely**:
   a stale value means every existing install never learns about the release, and no
   amount of testing the release itself can notice. So it is not optional, only
   later — land it as its own change after publishing, and say so at the review gate
   so the user knows a second small merge is coming.
   (PolyKybdHost's "Install WinCompose…" tray entry is unaffected — it always resolves
   `releases/latest` — so this breaks only for people who already have it installed.)
3. **Stage `PK-<version>.md`** on the `release-notes` branch, as for the other repos.

## 2d. Host only: a note about firmware behaviour needs a published firmware

⚠️ Host notes often name what the keyboard does (a legend, a key). Before a line claims
it, check that a published firmware contains the change:

```bash
gh api "repos/thpoll83/qmk_firmware/compare/<fw tag>...<merge sha of the qmk PR>" \
  --jq '"\(.status) ahead=\(.ahead_by) behind=\(.behind_by)"'
```

`behind` or `identical` means the tag contains it; `ahead` means it is not released yet.
For v1.41.5 (2026-12-22) this showed qmk#564 (₢ on Option+C for pt-BR) merged after
firmware 1.25.3, and the claim came out of the notes.

## 2e. Firmware: compare its characters with the font packs of the PUBLISHED host

⚠️ Do this before you propose which release goes first. The firmware image holds only the
resident fonts (24 of 249 in 1.29.6). The others are in the font packs of the host. A new
firmware with an older host draws `!` for every character that is new in the packs.

```bash
HOST=$(gh api repos/thpoll83/PolyKybdHost/releases/latest --jq .tag_name)
git -C /home/user/PolyKybdHost fetch origin "refs/tags/$HOST:refs/tags/$HOST"
git -C /home/user/qmk_firmware fetch origin PolyKybd
FW=$(git -C /home/user/qmk_firmware log -1 --first-parent --format=%H \
     --grep '^chore: bump firmware version' origin/PolyKybd)
git -C /home/user/qmk_firmware worktree add --detach <dir> "$FW"
/home/user/PolyKybdHost/.venv/bin/python \
  /home/user/polykybd-claude/.claude/skills/polykybd-github-release/pack_gaps.py \
  --qmk <dir> --host-ref "$HOST"
```

`$FW` is the commit that sets the newest version. `publish_release.py` puts the tag there, not on
the head of the branch. For an older prepared version, use the commit that sets that version.

- **`0 legends … have no font`** (exit 0): the packs do not decide the order.
- **Legends without a font** (exit 1): the host with the new packs goes first, and the firmware
  directly after it. **Before the host is published**, run the script for two more pairs. In
  both, `--host-ref` is the commit that sets the new host version (`chore: bump host version`):
  1. the new firmware (`--qmk <dir>` from above): what users have after both updates;
  2. the published firmware (`--qmk` = a worktree at its tag): what users have between the two.

  When one of them has legends without a font, publish neither. Put the missing characters
  into a pack first.
- **`TOO MANY`** (exit 1): the packs have more fonts than this firmware has room for
  (`FONTPACK_MAX_FONTS`: 255 before firmware 1.29.12, 384 since). The firmware refuses the pack
  that passes the limit, after its slot has been erased, and the host sends it again at every
  connect. The host must keep all font packs back from such a firmware
  (`_font_count_fits_device` in `poly_core.py`, host 1.45.0 and later). Check this before you
  publish a host whose packs have more fonts than the last release. On 2026-12-31 the packs had
  276 fonts, and nothing had reported it before (host#1413).
- **Exit 2**: the script could not tell. Correct the cause and run it again.
- Repeat the check when a pull request merges in either repo before the release is published.
- Give the user the publish command with the checked version: `--tag <TAG>`. Without it the
  script takes the newest prepared notes, which another session can have staged.

On 2026-12-26 the plan was firmware 1.29.6 first. The check finds 185 legends in 31 languages
(Hindi, Bangla, Nepali) that the packs of host 1.43.13 did not have. Host 1.43.17 went first.

## 2c. Host only: check the translations BEFORE the review gate

⚠️ `tests/i18n_test.py` passes with EMPTY translations, so a green `main` can
still show English strings inside the 19 translated menus. The 8 Clear Logs
strings and their plural from #391 reached v1.17.20 that way; they were found
only while preparing v1.17.21 (2026-10-16). On the release commit:

```bash
cd /home/user/PolyKybdHost
.venv/bin/python scripts/i18n_strings.py check      # "polyhost.pot is current."
mkdir -p /tmp/tr && .venv/bin/python .claude/skills/translate-ui-catalogs/list_untranslated.py /tmp/tr/msgids.json
```

Every language must report `0 empty`. Use `check`, not `update`: `update` rewrites
the `POT-Creation-Date` line in all 20 files even when nothing else changed. If
`check` exits 1, or any count is not 0, run the `translate-ui-catalogs` skill and merge its PR before you publish.
Name the result at the review gate ("0 untranslated in all 19 catalogs").

## 3. REVIEW GATE — get sign-off before creating anything

⚠️ **PASTE THE WHOLE NOTES INTO CHAT — RENDERED, NOT FENCED. A summary is not the gate.**
This step was performed as a metadata table plus a prose summary of what the notes
covered, with the files already staged — the user had to ask twice to see them
(2026-09-16). What they are approving is the **text**, so the text is what goes in the
message: every artifact's body in full, exactly as staged.

⚠️ **Write it as ordinary markdown in the message, NOT inside a ``` fence.** The chat
renders markdown, so an unfenced paste shows the headings, bold and emoji as the reader
will see them on GitHub, which is what they are judging. Fenced, they get the raw source
and have to decode it — tried both on the same release, and the rendered one was the one
that worked. Separate it from your own prose with a `---` rule above and below so the
boundary is obvious.

⚠️ **The gate comes BEFORE step 5's staging, not alongside it.** Step 5 says "write the
**approved** notes" — running its flow first and presenting afterwards inverts the one
hard rule this skill has. Nothing is written to `release-notes` until the user has
replied. If you have already staged by mistake, say so plainly and amend the branch
rather than letting the staged copy stand as the approved one.

Present to the user, in chat:
- the **full drafted notes for every artifact in the range** (fenced Markdown, not a
  description of them), and
- the **proposed metadata**: tag, release title, target branch, latest-flag, and
- **when the range carries a `PROTOCOL_VERSION` bump, the sibling artifact's newest
  PUBLISHED protocol** — because that decides whether this is one release or two
  (see the Protocol lockstep pitfall). Draft both sets of notes before the gate
  rather than after it; a paired release is the default, not an escalation.

Ask them to approve or edit. **Do not** create/push a tag or create/publish the
release until they explicitly approve. Fold in their edits (and re-show if the change
is substantial). This is the "review the notes before crafting the release" step and
it is not optional.

## 4. Get the release metadata / labels right

Two "label" systems matter here; both are inferable from previous releases
(`mcp__github__list_releases` / `list_pull_requests`).

### (a) Release title (the visible label on the release)
Convention from past releases: **`<tag> <short feature theme>`**, occasionally led by a
headline number.
- Firmware: `PolyKybd v0.9.23 Fantasy scripts` · `PolyKybd-fw-v0.9.18 OS Shortcuts` ·
  `PolyKybd-fw-v0.8.21: 143 New languages, Emoji/Lang layer unification`
- Host: `v0.9.16 Glyph Script control` · `v0.8.47 Background service & snappier Windows tray`
- WinCompose: `WinCompose 0.9.16 — the first PolyKybd build`

Pick the theme from the **headline feature** of the newest/most significant version in
the range; keep it to ~2–6 words. Confirm it in the review gate. Note: CI's fallback
titles are generic (`PolyKybd Firmware <tag>` / `PolyKybdHost <tag>`) — **always replace
them with a crafted title.**

### (b) Latest vs prerelease
Every past PolyKybd release is a full **latest** release (`prerelease:false`,
`draft:false`). Mark the release as latest; only use prerelease/draft if the user
explicitly says it's a preview.

### (c) `bump:*` PR labels — what set the version number (verify, don't re-apply)
The version you're about to release was produced **automatically at PR-merge time**:
`bump-version.yml` reads the merged PR's label and bumps the version —
`bump:major` → `bump:minor` → `bump:protocol`, else **patch** (default). So "the right
label" is a PR-time action that decides which version the release carries.
- **Trust the actual `FW_VERSION`/`PROTOCOL_VERSION` (or `_version.py`) in the tree.**
  In this repo, protocol PRs frequently bump `PROTOCOL_VERSION` **in-source** and
  *deliberately omit* `bump:protocol` (the label would double-bump). Don't second-guess
  a version that's already correct in-tree.
- **Ask the user for the version number before the last PR of the release merges.** The
  label of that PR then sets it: no label for a patch, which is the default, and
  `bump:minor` only for a feature an owner would call new. When the user wants a minor
  version and the PR has already merged as a patch, the number needs its own PR:
  - Firmware: `FW_VERSION` in `config.h`, label `bump:none`, with a full build and HIL run,
    as qmk#576 did for 1.28.0 (2026-12-23). Its subject was "Firmware version 1.28.0", so
    the `version to` search of step 2 does not find it: add such a version by hand.
  - Host: `polyhost/_version.py`, from a branch whose name starts with `bump/host-`.
    `bump-version.yml` counts such a PR as a version increase and adds none of its own.
    `bump:none` does not work here: the host workflow ignores it and increases the patch.
- If a protocol-breaking change appears to have shipped **without** the version
  reflecting it, **flag it to the user before cutting the release** — a wrong version
  can't be retro-fixed by relabeling after merge.

## 5. Create / publish the release (hand-off)

⚠️ **A release is created by PUBLISHING it (UI or `gh release create`), NOT by pushing a
tag.** This is the single most important fact, learned the hard way (2026-07):

- **Release tags land on the auto-bump `[skip ci]` commit** (`bump-version.yml` commits
  `chore: bump … version to X.Y.Z [skip ci]`). GitHub's `[skip ci]` **suppresses the
  `push:` (tag) workflow trigger**, so pushing `PolyKybd-fw-vX.Y.Z` / `vX.Y.Z` runs
  **nothing** — no build, no release. (Confirmed: every historical firmware release run
  is a `release: published` event; the host's tag-push workflow had *never* run.)
- The trigger that actually fires is **`release: published`** — i.e. the user creates &
  publishes the release in the GitHub UI (or `gh release create`). That's how releases
  have always been made here.

### This environment's constraints
- ✅ **Can** push to a normal branch → so you **can** stage the notes file on the
  `release-notes` branch.
- ❌ **Cannot** push tags — the session git proxy returns **403 on `refs/tags/*`**.
- ❌ **Cannot** create/publish a release — no `gh` CLI, and the GitHub MCP has no
  create-/edit-release tool.

So the release itself is **always a user hand-off**. Your job: stage the notes, then give
the user a one-liner to publish.

### The `release-notes` branch (how crafted notes reach CI)
Both `release.yml` workflows fire on **`release: published`** (and on a tag push, which is
normally dead). They fetch **`<TAG>.md` from the root of the unprotected `release-notes`
branch** (`gh api …/contents/<TAG>.md?ref=release-notes`). If present, CI applies the
**first line `# <title>`** as the release title and the rest as the body — via
**`gh release edit`** when the release already exists (the UI-publish case) or
`gh release create` when it doesn't. If absent, it leaves the user's notes / auto-generates.

**Lifecycle: one file per tag, never overwritten or deleted.** `PolyKybd-fw-vX.Y.Z.md`
(firmware) / `vX.Y.Z.md` (host) / `PK-X.Y.Z.md` (wincompose) is written once; the next
release adds a new file. The branch is an accumulating changelog archive — don't reuse
or clear old files.

⚠️ **If you ever create the `release-notes` branch from scratch, do NOT make it an
orphan.** It holds only `.md` files, so `git checkout --orphan` / a parentless
`commit-tree` is the obvious move — and in **wincompose it breaks every build**.
`language.csproj` runs GitVersion (MsBuild 5.6.10), which walks **every local branch**
to infer a feature branch's parent; a branch sharing no ancestor makes `FindMergeBase`
return null, which GitVersion dereferences:

    ERROR An unexpected error occurred:
    System.NullReferenceException: Object reference not set to an instance of an object.
       at GitVersion.Commit..ctor(Commit innerCommit)
       at GitVersion.GitRepository.<FindMergeBase>b__0()

⚠️ **`main` keeps building green**, because a branch that matches a GitVersion branch
config never takes the inherit-from-parent path — so this looks like "PR builds are
broken" and hides its own cause (cost a full debug round, 2026-08). Root the branch on
the repo's initial commit instead, which costs nothing and leaves the content identical:

    ROOT=$(git rev-list --max-parents=0 origin/<default>)
    NEW=$(git commit-tree <tree> -p "$ROOT" -m "…")
    git branch -f release-notes "$NEW" && git push --force-with-lease origin release-notes

### Recommended flow (near hands-off)
⚠️ **Firmware: ask the release gate before step 2.** A file on `release-notes` makes the release
publishable, for the user's command and for the Publish button. On 2026-12-31 the notes of 1.31.0
were pushed one minute after the merge, and the user published 90 seconds later. So push them only
when the gate accepts the commit that gets the tag. The gate script runs from a web session:

```bash
cd <qmk checkout at that commit>
GH_TOKEN=$(gh auth token) REPO=thpoll83/qmk_firmware SHA=<full sha> \
  python3 keyboards/polykybd/dev/tools/require_fwapply_run.py; echo "exit $?"
```

- **Exit 0**: the release run will pass this gate, also when the apply run of the merge is still
  running. A merge that changes only the version is covered by the green run of the merge before it
  (1.31.0: accepted through `fe3dba64`).
- **Exit 1**: do step 3 first, then step 2.

The host notes have no such condition.

1. Write the approved notes to a file whose **first line is `# <crafted title>`** and the
   rest is the body.
2. Stage it on the `release-notes` branch as `<TAG>.md` and push (use an isolated
   worktree so your working checkout is untouched; the branch already exists with a
   README — keep existing files):
   ```bash
   cd <repo>; git fetch origin release-notes
   wt=$(mktemp -d); git worktree add "$wt" release-notes
   cp <approved-notes> "$wt/<TAG>.md"          # <TAG> = PolyKybd-fw-v0.9.44  or  v0.9.26
   git -C "$wt" add "<TAG>.md" && git -C "$wt" commit -m "release notes: <TAG>"
   git -C "$wt" push -u origin release-notes
   git worktree remove --force "$wt"
   ```
3. ⚠️ **Firmware, when the gate said no: wait until the merge commit's apply run is green.**
   The `Firmware apply round-trip (split72)` job of the merge's *Build and HIL Test* push
   run must have finished green. A release published before that fails its first gate
   and stays without files. v1.23.2 (2026-12-21) was published about 7 minutes after the
   merge, and the apply job finished about 30 minutes after it, because the rig queue was
   long. Recovery: wait for that run, then
   `gh api -X POST repos/thpoll83/qmk_firmware/actions/runs/<release run>/rerun-failed-jobs`.
   No dispatch is needed, and the user does not publish again. If that merge run went red
   or never started, waiting does not help: dispatch *Build and HIL Test* on the merge
   commit with `tier: fwapply` (`docs/releases.md`), and once it is green re-run the
   release run, or hand over the publish command if nothing was published yet.
   ```bash
   # <merge sha>: the full 40-character sha of the merge commit (not the bump commit)
   gh api "repos/thpoll83/qmk_firmware/actions/runs?head_sha=<merge sha>" \
     --jq '.workflow_runs[]|select(.name=="Build and HIL Test")|.status+" "+(.conclusion//"-")+" "+.html_url'
   ```
4. **Hand the user the single publish command** (you can't publish yourself). Each repo
   ships **`scripts/publish_release.py`** — one OS-independent command (stdlib-only, works
   on Windows/macOS/Linux):
   ```
   python scripts/publish_release.py            # publish
   python scripts/publish_release.py --dry-run  # preview title+body, change nothing
   ```
   It auto-detects the repo and publishes the **newest prepared `<TAG>.md` on the
   `release-notes` branch** — the branch is the source of truth for what's ready, so it's
   robust to the version auto-bump every PR merge causes (the tree drifts ahead of the
   prepared release; the branch does not). `--tag <TAG>` targets a specific prepared tag.
   It creates+publishes via the GitHub API; firmware publishing fires `release: published`
   → CI builds and attaches `.bin`/`.uf2`/`.plyx` (the last is the DOOM engine pack).
   Auth: `GH_TOKEN`/
   `GITHUB_TOKEN` or `gh auth token`. Tell the user to run it in each repo after you've
   staged the notes. ⚠️ **Merging the notes/tooling PR bumps the version past the prepared
   one** — that's expected; the script still publishes the prepared tag from the branch.
   - ⚠️ **But if a PR merges between staging and publishing, re-read the staged NOTES,
     not just the tag.** The drift above is benign when nothing else changed. It is not
     when the merged PR changed the story: a firmware release was staged as
     `PolyKybd-fw-v0.10.0.md` saying *"the released `.bin` here is the stock 125 MHz
     build"*, then a `bump:minor` PR made 200 MHz the default and moved the tree to
     0.11.0 — leaving prose that was flatly wrong for a tag that would never ship
     (2026-08-05). Restage under the new tag and fix any cross-references (the host
     notes named the firmware version too). `prepared_tags()` sorts by version *tuple*,
     so the superseded file is never auto-picked — but it stays on the branch, so
     **never `--tag` a prepared-but-superseded version.**
   - **Alternatives** (if they prefer): the GitHub UI — Draft a new release → pick the tag →
     leave the body **empty** → Publish; CI's `release: published` run then fills the
     crafted title+notes from the branch (`gh release edit`) and, for firmware, attaches
     assets. (A typed body is overwritten by the branch file — it's the source of truth.)

5. **WinCompose only: after the user confirms the release is published, bump
   `Latest:` in `status.txt`** and land it (see step 2b for why it cannot go earlier).
   Nothing else reminds you, the release looks perfect without it, and the people it
   fails are exactly the ones who already have WinCompose installed.

**Always also deliver** the approved notes in chat as a ready-to-paste Markdown block + a
one-line metadata summary (`tag / title / target branch / latest`), so the user can
review/paste regardless of path.

### Verify after the user publishes
Confirm with `mcp__github__get_release_by_tag` (title/body/assets) and, for firmware,
`mcp__github__actions_list` (`release.yml` run succeeded, `event: release`). ⚠️ For firmware,
the asset list must be non-empty about 5 minutes after publishing (`.bin`, `.bin.sig`,
`.uf2`, `.plyx`). A published release with notes and `"assets": []` means `release.yml`
refused at a gate before uploading. v1.9.1 and v1.9.2 both went out like that, and the
host updater then shows "no flashable .bin". Read the failed step's log. **A host release never
has attached files**: the app updates itself from the source archive of the tag. Check only its
title, notes and release run, and do not tell the user to wait for files (2026-12-24 and
2026-12-26, wrong both times). For the
firmware-apply gate, follow `qmk_firmware/keyboards/polykybd/docs/build/releases.md` → *Recovery
when it refuses*. A re-run of the release run attaches the files to the release that is
already published. A 404 means it wasn't published yet — a **pushed tag alone never creates the release** (see the `[skip ci]`
note above).

## Pitfalls
- **A pushed tag does NOT publish a release** — `[skip ci]` on the bump commit kills the
  tag-push trigger. Releases are made by **publishing** (`release: published`). Never tell
  the user "I pushed the tag, it's releasing" — it isn't.
- **You cannot publish from this environment** — no tag push (proxy 403), no release API.
  Always hand the user the `gh release create` one-liner or the UI step; verify afterward.
- **Keep the notes file name == the tag exactly** — `release-notes/<TAG>.md` must match the
  published tag, or CI silently skips the crafted notes.
- **The crafted-notes file is the source of truth** — on `release: published`, CI
  **overwrites** the release body/title from the branch file (via `gh release edit`). If the
  user wants their own UI-typed body, don't also stage a notes file for that tag.
- **In-tree version ≠ released version** — anchor "since the last release" on the GitHub
  release, not the newest bump commit.
- **Don't hand-attach firmware binaries** — CI builds and uploads them; a manually
  uploaded stale `.bin` gets clobbered or conflicts with the CI build.
- **Skipping maintenance versions is about the NOTES only** — the numbers still
  increment through them. Don't renumber or imply they don't exist; fold them into a
  single "plus maintenance releases" line if the user asks.
- **Protocol lockstep — a `PROTOCOL_VERSION` bump in the range means you cut BOTH
  releases, not just write a sentence in the notes.** Before drafting, read the
  sibling artifact's newest *published* release (`mcp__github__list_releases`) and
  check the `__protocol__` / `PROTOCOL_VERSION` at that tag.
  - ⚠️ **The in-tree versions being in lockstep does NOT mean the releases are**, and
    that is the check that fails. On 2026-09-09 firmware `PolyKybd` and host `main`
    both said protocol 17 while the newest published host (v0.14.18) was still 16 —
    so the existing "bump `__protocol__` in lockstep" note was satisfied and a
    firmware-only release would still have shipped protocol 17 to users whose host
    could not drive it.
  - ⚠️ **Nothing downstream catches it, because the connect gate is NOT exact-match**
    — this pitfall claimed it was, for a long time. The host connects to any protocol
    `>= MIN_SUPPORTED_PROTOCOL` and gates each feature through `FEATURE_MIN_PROTOCOL`,
    so an old host pairs with new firmware and silently leaves the new features off.
    That is quieter than a refusal, and worse.
  - **Publish the host first**, then the firmware: the host is the side that has to
    understand the new protocol, and a user who updates in that order is never
    holding firmware their app cannot drive.
- **No git tags in the firmware tree** — releases are the GitHub Releases API; history
  boundaries are the `bump firmware/host version` commits (see `polykybd-release-notes`).
- **WinCompose: `status.txt` has a wrong value in BOTH directions, and they need
  opposite timing** — see step 2b. Left stale, existing installs never learn about the
  release and nothing about the release looks wrong. Bumped too early, they are told
  about a release that does not exist and are handed the previous version instead. The
  order is: publish, then bump.
- **WinCompose: a published release whose build failed cannot be fixed by re-running it.**
  A re-run of the `release` job replays the workflow file **from that tag's commit**, so
  it reproduces the same failure. Fix the workflow on `main`, then **Actions → Release →
  Run workflow with the `tag` input set** to the published tag — that builds and attaches
  the assets to the existing release. (Its notes are unaffected either way:
  `publish_release.py` sets title/body over the API, independent of CI.)
- Keep the model identifier out of everything pushed (commit messages, release body).
