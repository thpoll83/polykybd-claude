# CLAUDE.md: shared rules for all PolyKybd repos

This repo holds the rules and the cross-repo skills for every PolyKybd repo. Attach it to
every session and every environment.

## Which file to follow

1. **This file** loads at every session start and holds the rules for all repos.
2. **Each repo's rules are in `docs/repos/<repo>.md` here** (table below). The repo's own
   `CLAUDE.md` only points there. Read that file before you build, edit, review or
   release anything in the repo. For that repo it takes priority over this file.
3. **The docs a rules file links** hold the detail. Read the linked doc before changing
   that subsystem.
4. **`.claude/rules/*.md`** (path-scoped) load only when the Read tool opens a matching
   file, not through `cat`/`sed`. They add to a rules file and never replace one.
5. **Skills** load from every attached repo, from the repo root `.claude/skills/` only (a
   skill in a subdirectory does not load).
6. **A new rule** for one repo goes in its `docs/repos/<repo>.md`. A rule for all repos
   goes here as one line, with the detail in a linked doc. A multi-step procedure goes in
   a skill.

If this repo is missing, the rules are missing too. ⚠️ **A read-only `add_repo` does not
attach it**: its CLAUDE.md and skills never load. Attach with `access: "push"`, clone to
`/home/user/polykybd-claude`, then call `register_repo_root`. When the push attach is
refused: [`docs/web-session.md`](docs/web-session.md) → *When the push attach is refused*.

| dir under `/home/user` | default branch | what it is | rules |
|---|---|---|---|
| `qmk_firmware` | `PolyKybd` | firmware (QMK fork, `keyboards/polykybd/`) | [qmk_firmware.md](docs/repos/qmk_firmware.md) |
| `PolyKybdHost` | `main` | host app (Python, PyQt5) | [PolyKybdHost.md](docs/repos/PolyKybdHost.md) |
| `polykybd-ctnd` | `main` | RPi4 hardware-in-the-loop rig + CI runner | [polykybd-ctnd.md](docs/repos/polykybd-ctnd.md) |
| `polykybd-docs` | `main` | public site www.polykybd.org (Astro Starlight) | [polykybd-docs.md](docs/repos/polykybd-docs.md) |
| `PolyKybd` | `master` | hardware: KiCad boards, OpenSCAD/build123d parts | [PolyKybd.md](docs/repos/PolyKybd.md) |
| `Adafruit-GFX-Library` | `master` | `fontconvert`, generates the firmware's font headers | [Adafruit-GFX-Library.md](docs/repos/Adafruit-GFX-Library.md) |
| `wincompose` | `main` | WinCompose fork, Unicode input on Windows | [wincompose.md](docs/repos/wincompose.md) |
| `gnome-wayland-winreader` | `main` | GNOME Shell extension reporting the focused window | none |
| `polykybd-telemetry-data` | `main` | daily telemetry export and dashboard (private) | [cloudflare.md](docs/cloudflare.md) |
| `polykybd-costing` | `main` | cost model and unannounced rig hardware notes (private) | none |
| `polykybd-claude` | `main` | this repo | this file |

All repos are `thpoll83/<dir>`.

## Reading code

⚠️ Before you read qmk_firmware, PolyKybdHost or polykybd-ctnd source to find a
definition, its callers or a file's purpose, query the code index:
`python3 /home/user/polykybd-claude/scripts/code_index/pkx.py` (`sym`, `outline`,
`callers`, `impact`, `stack`, `pre`). Run `impact` before changing a firmware function.
Commands and limits: [`docs/code-index.md`](docs/code-index.md).

## The web session

Each rule has its incident and full text in [`docs/web-session.md`](docs/web-session.md).

- You cannot push tags, create or edit a release, delete a remote branch or create a
  repo (403). For a release, stage the notes and hand the user
  `python scripts/publish_release.py`. Create no scratch branch unless the user agrees.
- `gh api` (REST) works for reads and for PR writes: merge, labels, comments, job
  re-runs. GraphQL and `gh pr`/`gh issue` are refused. Merge with
  `gh api -X PUT repos/<o>/<r>/pulls/<n>/merge -f sha=<sha> -f merge_method=merge`,
  where `<sha>` is the full 40 characters of `.head.sha`, read fresh. A sha typed from
  memory gives `409 Head branch was modified`.
- ⚠️ A `git push` inside a script can really push from here, also with an empty or wrong
  token. Before you run a deploy or release script to test it, block `push`
  (`docs/web-session.md` → *Running a deploy script to test it*).
- ⚠️ The clone is shallow, and `git merge-base` then returns an empty string, not an
  error. Check `git rev-parse --is-shallow-repository`; fix with
  `git fetch origin --unshallow --no-recurse-submodules`.
- ⚠️ The checkout can be behind what this session pushed, or reset. Before you conclude
  work is missing: `git fetch origin <branch> && git log --oneline HEAD..FETCH_HEAD`.
  This holds for this repo too: `git -C /home/user/polykybd-claude fetch origin main`
  before you call a rule out of date, then `git merge --ff-only origin/main`. ⚠️ Never
  `git checkout origin/main -- .` (`docs/web-session.md` → *Updating a checkout*).
- ⚠️ A task that names a commit can be out of date. Before you start, list what the
  default branch has since then (works in a shallow clone):
  `gh api repos/<o>/<r>/compare/<sha>...<default> --jq '.commits[].commit.message'`.
- ⚠️ An `add_repo` clone fetches only the default branch, so a pushed branch reads as
  unpushed. Check `git ls-remote origin refs/heads/<branch>`, then
  `git config --add remote.origin.fetch '+refs/heads/<branch>:refs/remotes/origin/<branch>'`
  (`--add`, and no `*` wildcard).
- ⚠️ A transient 500 is not a capability limit. Retry in a later turn.
- "This is not a judgement against Bash. Repeat the identical Bash call once now" is not a
  refusal: send the same call again, unchanged, once (`docs/web-session.md`). Never repeat
  a call after a real refusal.
- Before the first commit in each repo: `git config user.email noreply@anthropic.com &&
  git config user.name Claude`.
- ⚠️ The shell is zsh: a file pattern without a match stops the whole command. Quote
  `--include='*.py'` and similar (`docs/web-session.md` → *The shell is zsh*).
- ⚠️ A `pkill -f` / `pgrep -f` pattern matches the shell that runs it. Run
  `pgrep -af <name>` as its own command, then `kill <PID>`.
- ⚠️ A background command stops at 30 min (2 h max). Detach a longer job with
  `setsid nohup` and wait on its log with a separate `until` loop.
- ⚠️ A worktree from an earlier session can sit at an old commit. Check the exit code of
  `git worktree add` and `git -C <wt> log -1` before you use one. Never `git checkout`
  in a main checkout another session left on its branch: add a worktree.
- Chromium is installed headless (`/opt/pw-browsers/chromium`): look at rendered output.

## Branching

Detail and worked examples: [`docs/branching.md`](docs/branching.md).

- Start every piece of work on a fresh branch from the updated default branch. A merged
  branch is done; a push to it orphans the commit.
- ⚠️ A session's designated branch whose PR was merged with a merge commit needs no force
  push: `git checkout -B <branch> origin/<default>`, then push normally. Only a squash
  needs the workaround (`docs/branching.md` → *Reusing a session's designated branch*).
- ⚠️ A cross-repo feature can leave one repo with commits pushed and no PR. Only a GitHub
  query finds it: the `cross-repo-pr-sweep` skill.
- ⚠️ A merged badge is not proof the work reached the default branch. Check its changes
  on `origin/<default>` by content. `git merge-base --is-ancestor` answers only for a
  merge commit: a squash-merged head is never an ancestor. Recovery: the
  `re-land-orphaned-pr` skill.
- ⚠️ A stacked PR is not retargeted when its base merges. Retarget it yourself.
- ⚠️ In a merge conflict on a rules file, resolve the conflicting section only, never by
  taking a whole side. Then grep each of your notes back by a short distinct substring.

## Code review

How to request each reviewer, their quotas, and how to read what they posted: the
`triage-pr-review` skill. Load it right after you open a PR. Long form:
[`docs/review-conventions.md`](docs/review-conventions.md).

- ⚠️ Review traffic belongs on the PR, not in the chat. Tell the user only a declined
  finding (one line, with why), a blocker, and the end state.
- ⚠️ Do not leave a PR unreviewed (maintainer's rule, 2026-11-25). Ask CodeRabbit and
  Sourcery first; when their quotas are used up, ask Revix and J-Bot by hand.
- ⚠️ A green board is not a review. Read the PR's reviews and each one's `commit_id`. On a
  host PR that changes Python, read `github-advanced-security[bot]` comments too: a green
  CodeQL check can still have findings.
- Verify every AI reviewer finding against the code. Fix the true ones. Decline the
  false ones on the thread with the counter-evidence.
- ⚠️ Name the check you ran, not a stronger one ("read the code" is not "ran the test").
  Look up a job's normal duration before calling it stuck.
- ⚠️ Verify your own correction as hard as the finding: its claim is often wider than its
  behaviour. Re-derive any tally from the API before writing it down.
- ⚠️ A push cancels the PR's running CI and CodeRabbit's running review. Do not push while
  a run whose result is still needed is running (maintainer's rule, 2026-12-17): keep the
  fix uncommitted (`git stash push -u -m <why> -- <files>`), because the stop hook asks to
  push a committed one at every turn end. Merge the base only when it conflicts, in the
  same push as the next fixes.
  Detail: `docs/review-conventions.md` → *A push cancels CI*.
- A missing CI run on one platform does not block a merge, a failed one does. The
  platform the change is about must be green (maintainer's rule, 2026-12-23):
  `docs/review-conventions.md` → *A platform run that is missing*.
- ⚠️ Raise a new limit (cap, bound, size) with the maintainer before writing it. Say the
  number, what it counts and what it is measured against. Prefer a value the system
  already defines.
- ⚠️ After renaming a symbol or changing a signature, grep the docs and rules files.
- Security-scanner findings: the `verify-security-finding` skill, and record every
  disposition in `polykybd-ctnd/docs/SECURITY_AUDIT.md`.

## Writing style

Write docs pages, rules files, skills, PR bodies and review replies in plain, technical
English that a non-native reader can follow (maintainer's rule, 2026-10-15).

- **No idioms, metaphors or insider slang.** Write the plain verb: load-bearing →
  required; lands → is written to; wins → takes priority; lives in → is in; carries →
  has. The full word list is in [`docs/repos/polykybd-docs.md`](docs/repos/polykybd-docs.md)
  → *Writing style*.
- **No rhetorical questions.** State the point.
- **Explain with one small example first** when you answer the maintainer: one key in all
  its states, or a before/after table of a few rows. Then give the general rule, short.
  Long technical answers without an example had to be asked again (2026-12-23).
- **Cut what the reader does not act on**: design rationale, older-version history, how a
  render was made, and text that repeats the same page.
- Real technical terms (CRC, magic number, backpressure) and product names stay.
- Give times to the maintainer in Vienna time (`TZ=Europe/Vienna date`). GitHub, the rig
  and the container report UTC (maintainer's rule, 2026-12-17).
- A README says nothing about CI or bot coverage. Point security reports to `SECURITY.md`.
- ⚠️ This repo is public. Rig hardware the maintainer has not announced is not named in
  any public text: READMEs, docs pages, rules files, skills, commit messages, PR bodies.
  Code and code comments may name it. Its notes are in the private `polykybd-costing`
  repo.
- ⚠️ Settle public wording with the maintainer before pushing it to several repos. Ask
  before a push, comment or text change across repos (maintainer's feedback, 2026-11-21).

## Display artwork

- ⚠️ Rasterize every display image for its target pixel grid: one stroke width in whole
  pixels, edges on pixel boundaries, checked at 8x. A large render scaled down and
  thresholded is never the shipped bitmap (maintainer's rule, 2026-12-17). Steps:
  [`docs/display-artwork.md`](docs/display-artwork.md).
- ⚠️ Before you change what a keycap shows, or what the host previews, selects or imports for
  a layout, read [`docs/glyph-decisions.md`](docs/glyph-decisions.md): the decisions, the
  reasons, the CLDR sources and the checks. Record a new decision there.

## Files kept byte-identical across repos

Nothing in CI compares these copies. Change one, copy it to the others, and run
`bash /home/user/polykybd-claude/.claude/skills/check-mirrored-artifacts/check_mirrors.sh`.

| file | copies | what drift breaks |
|---|---|---|
| `iso_lang_country.py` (frozen and full: no new entry) | qmk `keyboards/polykybd/lang/`, host `polyhost/services/`, ctnd `station/` | host and rig decode the wrong languages on firmware below protocol 46 |
| `publish_release.py` | qmk, host, wincompose `scripts/` | a release gate missing in one copy (tests: host `tests/scripts/publish_release_test.py`) |
| `publish-release.yml` | qmk, host `.github/workflows/` | the Flasher app's Publish runs different steps per repo |
| `noto-fonts.yaml`, `fontpack_render_settings.json`, `lang_flags.json` | qmk (canonical) → host | the host's font dialogs pre-fill wrong values |
| `quantum/keycodes.h` | qmk → host `polyhost/res/` | the layout editor shows wrong keycode names |
| `lang_sets.json` (append-only) | qmk `keyboards/polykybd/lang/` → host `polyhost/res/` | the host shows the wrong language names for a set it thinks it knows |
| `os_layouts.yaml` | qmk `keyboards/polykybd/lang/` → host `tests/input/data/` | the host selects another layout than the one the legends are checked against |
| `regional_flags.py` (flag designs) | qmk `keyboards/polykybd/fonts/` → host `polyhost/services/regional_flag_designs.py` | the tray draws other flags than the keyboard; then run host `scripts/build_flag_icons.py` |

⚠️ A generated file whose generator input no longer exists fails silently. Re-run the
generator (`--check` where one exists).

## Releases

The `polykybd-github-release` skill drives a release. Detail: [`docs/releases.md`](docs/releases.md).

- Every repo releases by publishing a GitHub Release, never by pushing a tag. Tags:
  firmware `PolyKybd-fw-vX.Y.Z`, host `vX.Y.Z`, wincompose `PK-X.Y.Z`.
- ⚠️ Read the published releases before you write any version:
  `gh api repos/<owner>/<repo>/releases/latest --jq .tag_name`.
- ⚠️ The version increase is label-driven and read at merge. PATCH is the default;
  `bump:minor` only for a feature an owner would call new. Add the label right after
  opening (`gh api -X POST repos/<o>/<r>/issues/<n>/labels -f 'labels[]=<label>'` adds it
  and keeps the others; `-X PUT` replaces the whole list, `hil-extended` included), and
  read the labels back minutes later: a labeler can overwrite them.
- ⚠️ A `PROTOCOL_VERSION` increase means both firmware and host get released. Publish
  the host first. The same holds when the firmware draws characters that the font packs of the
  published host do not have (`pack_gaps.py`, release skill, step 2e).
- ⚠️ One protocol number per release (maintainer, 2027-01-01). When `main` already has a higher
  `PROTOCOL_VERSION` than the published firmware, a new change uses that same number. Plan the
  changes of one release together: `docs/releases.md` → *Protocol numbers*.
- ⚠️ A docs PR ships when it merges. A page about new behaviour waits for the release, or
  names the version that gets published.
- ⚠️ A host change that depends on a firmware version's drawing waits until that firmware
  is released. Naming the version is not enough: users on the published firmware get the
  broken drawing (`docs/releases.md`).
