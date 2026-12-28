# Branching (all PolyKybd repos)

Merged 2026-10-10 from `qmk_firmware/keyboards/polykybd/BRANCHING.md` and
`PolyKybdHost/docs/branching.md`. The prose is unchanged.

## Branching (all PolyKybd repos)

- **Give every branch a name that hints at its content** (a short descriptive slug, e.g. `claude/fix-slave-layer-after-fw-apply`, not just the auto-generated `claude/<random-scientist>-<id>`) so the branch list reads as a changelog.
- **Always start new work on a FRESH branch cut from the updated default branch — never keep committing to a branch whose PR has already merged.** Once a PR is merged, that branch is done: `git fetch origin PolyKybd` then `git checkout -b claude/<new-slug> origin/PolyKybd` for the next change. Cherry-pick only the still-unmerged commits onto the fresh branch if needed. This keeps each PR a clean, focused diff against the current default (**`PolyKybd`** here; `main` in the host/rig repos) and avoids a new PR accidentally re-including already-merged commits. The one exception is a session's designated branch that must keep its name: [*Reusing a squash-merged branch when a force push is refused*](#reusing-a-squash-merged-branch-when-a-force-push-is-refused).
- ⚠️ **A cross-repo feature can leave one repo with commits PUSHED and NO PR — and
  nothing surfaces it.** A PolyKybd feature routinely spans 4–6 repos (firmware,
  host, docs, rig, AdafruitGFX, hardware), and every "is everything saved?" check
  passes on the repo you forgot: the branch is committed, pushed, in sync with its
  upstream, and `git status` is clean. Only the *absence of a PR* is wrong, and no
  local command looks for that. On 2026-08-22 the legend-size work had four PRs open
  and reviewed while **AdafruitGFX** sat on two pushed commits with none — one of them
  the `fontconvert -o` sign fix that the whole `latinbig` relocation depends on. It
  was found only because the user asked whether anything was left to open.
  **Sweep every repo before calling cross-repo work done** — `git status` is not the
  check; commits-ahead-of-default plus "does a PR exist for this branch" is. Run a
  `git fetch` in each repo first (below), then confirm a PR exists for every repo that
  prints:
  ```bash
  seen=0
  for e in qmk_firmware:PolyKybd PolyKybdHost:main polykybd-docs:main \
           polykybd-ctnd:main Adafruit-GFX-Library:master PolyKybd:master; do
      r=/home/user/${e%%:*}; d=origin/${e##*:}
      [ -d "$r/.git" ] || continue
      git -C "$r" fetch -q --no-recurse-submodules origin \
          || { echo "!! $(basename "$r"): fetch failed - NOT inspected"; continue; }
      git -C "$r" rev-parse --verify -q "$d" >/dev/null \
          || { echo "!! $(basename "$r"): $d missing"; continue; }
      seen=$((seen+1))
      n=$(git -C "$r" rev-list --count "$d"..HEAD)
      [ "$n" != 0 ] && echo "$(basename $r): $n commit(s) ahead of ${d#origin/} — PR?"
  done
  [ "$seen" = 6 ] || echo "!! inspected only $seen/6 repos — result is NOT trustworthy"
  ```
  ⚠️ **Three ways the obvious version of this loop FAILS OPEN — it prints nothing,
  which reads identically to "all clean".** All three were hit writing it (2026-08-24):
  - **`~` is `/root`, not `/home/user`** — `$HOME` is root's in this container, so a
    `~/qmk_firmware` path matches no repo and the loop skips all six in silence. Use
    absolute `/home/user/...`, and keep the `seen` counter so a zero-repo sweep is
    loud rather than reassuring.
  - **`origin/HEAD` is UNSET in every clone**, so auto-detecting the default via
    `git symbolic-ref refs/remotes/origin/HEAD` yields nothing and any `|| origin/main`
    fallback silently reports 0 for the firmware (default `PolyKybd`) and AdafruitGFX
    (`master`). Hence the explicit `repo:default` table.
  - **Without the fetch, stale remote refs cry WOLF the other way** — right after a
    merge, an un-fetched repo still shows the merged branch as ahead of its old
    `origin/main`. That direction is at least visible; the first two are not.
    ⚠️ **A FAILED fetch is a fourth mode, and it is the one that reads as inspected.**
    It cannot fake a clean result — measured, not reasoned: a stale `origin/<default>`
    is *behind* the true remote, so `$d..HEAD` can only count the same or MORE, never
    fewer (post-merge it reports 1 where a fresh ref reports 0). But the repo is then
    compared against unknown-age data while still incrementing `seen`, which is
    precisely what that counter exists to prevent — hence the `|| continue` on the
    fetch, so an unreachable repo trips the `seen` guard instead of passing quietly.
  - ⚠️ **A FIFTH mode, and it is the loop's own blind spot: `$d..HEAD` inspects only
    the branch that happens to be CHECKED OUT.** Anything pushed to another branch is
    invisible, so standing on a merged branch makes the sweep print a clean board for
    a repo that has work sitting on a different one. Measured 2026-09-01: the loop
    reported all six repos clean while this repo's `claude/firmware-feature-gaps-jvp9hz`
    was 13 commits ahead — found only because that branch was restarted for unrelated
    reasons. (Benign in the event: the commits were superseded, their content already
    on `PolyKybd`. But the sweep could not have told me that either way.)
  - ⚠️ **Do NOT "fix" it by sweeping every remote `claude/**` branch — measured, that
    is unusable.** A squash- or merge-merged branch reads as ahead of the default
    forever, so across the five repos there are **525** `claude/*` branches, **95**
    read as "ahead", and only **3** of those had an open PR. A ~95% false-positive
    rate is a check nobody will read twice.
    ```bash
    # what the numbers came from — per repo, count branches vs branches "ahead"
    for b in $(git -C "$r" for-each-ref --format='%(refname:short)' 'refs/remotes/origin/claude/*'); do
        [ "$(git -C "$r" rev-list --count "$d".."$b")" != 0 ] && echo "$b"
    done
    ```
    **So "commits ahead" cannot answer this question at all, on one branch or on all
    of them — the only reliable signal is whether a PR EXISTS**, which is a GitHub
    query and not a git one. That is what this note already prescribes and what the
    loop never implemented; the loop is a cheap prompt to go and check, never a clean
    bill of health. Treat a silent sweep as "nothing obvious on the branch I am
    standing on", nothing more.


## Testing several open PRs together

When the user wants to try several unmerged PRs at once, give them the merge to
run in their own checkout, not a combined branch: the session cannot delete a
remote branch (the proxy refuses it), so a pushed `test/...` branch stays for good.

```bash
git fetch origin main <branch-a> <branch-b> <branch-c>
git checkout -B <name>-test origin/main
git merge --no-edit origin/<branch-a> origin/<branch-b> origin/<branch-c>
```

Before handing it over, run the same one-step merge in a detached scratch worktree
(`git worktree add --detach /tmp/combined origin/main`), merge the branches one at a
time in a second checkout, and compare the two trees (`git diff <one-step>
<step-by-step>` must be empty). Then run each PR's own tests on the combined tree and
remove the worktree. PolyKybdHost, 2026-11-05: five branches, one command, identical
trees, 338 tests of the five PRs passing together.

## Landing a stacked PR

The orphaned-merge post-mortem (#244/#245) is below, under *More branching rules*.
Two more rules came out of landing #324 → #325 here (2026-10-01):

- ⚠️ **GitHub does NOT retarget the stacked PR when its base merges** — only when the
  base BRANCH is deleted, and merged branches are kept here (the web session's git
  proxy cannot delete one). #325 still read `feature/status-idle-plasma-word` more
  than 20 minutes after #324 merged. Retarget it yourself
  (`update_pull_request base=PolyKybd`), and only merge once `base.ref` reads
  `PolyKybd`.
- **After a SQUASH merge, merging `PolyKybd` into the stacked branch conflicts in every
  file the base PR touched**, because the squash commit is unrelated history. The
  stacked branch already contains the base PR's last head, so the test per file is:

  ```bash
  git diff <base PR's last head> origin/PolyKybd -- <file>   # empty => keep ours
  ```

  Empty means nothing else landed in that file, so the branch's version is right
  (`git checkout --ours`). A non-empty diff is the part to carry over by hand: here
  only `config.h` differed, by the `FW_VERSION` auto-bump. Then confirm
  `git diff --stat origin/PolyKybd` shows exactly the stacked PR's own
  additions/deletions (+374/−104 for #325) before pushing.
- **A stacked PR that is ONE commit on your own branch: rebase it instead.** Skip the
  per-file merge and move the commit:

  ```bash
  git rebase --onto origin/PolyKybd <base PR's last head> <stacked branch>
  diff <(git diff <base PR's last head> <old stacked head>) <(git diff HEAD~1 HEAD) && echo PATCH-SAME
  git push --force-with-lease=<stacked branch>:<old stacked head> origin HEAD:<stacked branch>
  ```

  ⚠️ **Prove it by the PATCH, not the tree.** The default has usually moved past the
  base PR, so `git diff <old stacked head> HEAD` lists every unrelated merge and fails on
  a perfect rebase. Host #328 after #327's squash (2026-10-09): the tree check failed on
  #329/#330's files, and the patch compare was identical.
- **Squashing a branch full of merges before review**: build the squash beside the
  branch and prove it is the tested code before replacing it.

  ```bash
  git checkout -B tmp origin/PolyKybd
  git merge --squash <branch> && git commit      # reuse the feature commit's message
  git diff --quiet <branch> HEAD && echo TREE-SAME
  git push --force-with-lease=<branch>:<old head sha> origin HEAD:<branch>
  ```

  If the squash itself conflicts (a stacked branch over a rewritten base),
  `git read-tree -u --reset <old head>` writes the exact tested tree. Done three times on
  2026-10-09 (#370, host #327, host #328); each result was byte-identical to the head CI
  had tested.


Extracted from `CLAUDE.md` 2026-09-14. The prose is unchanged; only heading levels
and relative links were adjusted to suit a standalone file.

## More branching rules, with worked examples

- **Give every branch a name that hints at its content.** When creating a branch, append a short, descriptive slug describing the change (e.g. `claude/fix-firmware-update-menu-daemon-mode`, not just the auto-generated `claude/<random-scientist>-<id>`). The random scientist/id suffix from Claude Code on the web is auto-assigned server-side and can't always be overridden mid-session, but whenever a branch name is chosen by us, make it self-explanatory so the branch list reads as a changelog.
- **Always start new work on a FRESH branch cut from the updated default branch — never keep committing to a branch whose PR has already merged.** Once a PR is merged, that branch is done: `git fetch origin <default>` (and for the next piece of work `git checkout -b claude/<new-slug> origin/<default>`). Cherry-pick only the still-unmerged commits onto the fresh branch if needed. This keeps each PR a clean, focused diff against the current default (`main` for host/rig, `PolyKybd` for the firmware) and avoids a new PR accidentally re-including already-merged commits. The one exception is a session's designated branch that must keep its name: [*Reusing a squash-merged branch when a force push is refused*](#reusing-a-squash-merged-branch-when-a-force-push-is-refused).
  - ⚠️ **Violating this is INVISIBLE — a push to a branch whose PR has already
    merged SUCCEEDS and orphans the commit.** git reports an ordinary fast-forward,
    GitHub shows nothing (a merged PR does not reopen, update, or list the new
    commit), and the work is simply not in `main` and not in any PR. It is easy to
    hit without meaning to: the window is "the PR merged while you were still
    working", not "you deliberately reused an old branch" — that is exactly how
    the CLAUDE.md commit from #168 was stranded (2026-08-17, recovered as #171).
    The one check, worth running before reporting any push as done:
    `git merge-base --is-ancestor <sha> origin/main` (and `git log --oneline
    --merges -5 origin/main` to see whether your PR's merge already went in).
    Recovery is the restart above: `git checkout -B <branch> origin/<default>`,
    cherry-pick the orphan, `git push --force-with-lease`, open a NEW PR — expect
    an add/add conflict if another PR touched the same region meanwhile.
- ⚠️ **A CLAUDE.md conflict is one of TWO kinds, and telling them apart matters —
  the second one deletes your work silently if you resolve it the usual way.**
  This file is append-heavy and every branch adds notes at the same anchors, so
  conflicts here are routine (two in 90 minutes on 2026-08-18):
  - **Addition beside addition** — main and your branch each inserted a new note
    at the same anchor. Keep BOTH; put main's first so the diff against main
    stays minimal.
  - **Supersession** — main's PR *implemented* something and rewrote the note
    that said it was impossible (`Browser-URL matching is LOCAL-ONLY` → `…DOES
    cross machines`, #173). Main's version wins **outright**; keeping both ships
    a file that contradicts itself. Verify you contributed nothing to that region
    first — `git show <base>:CLAUDE.md | grep -c "<phrase>"` against your branch
    proves it is inherited, not yours.
  - ⚠️ **After resolving, grep each of your notes back by name.** Taking one side
    wholesale also deletes anything of yours that merely *shared the conflict
    block* — git reports a clean merge, the file has no markers, and the loss is
    invisible. That happened on 2026-08-18: a supersession block also contained
    two unrelated new notes, and "take theirs" removed them. The check is
    `for pat in "<note phrase>" …; do grep -c "$pat" CLAUDE.md; done` — one line,
    and the only thing standing between you and silently dropped work.
    ⚠️ Grep **prose**, not a phrase containing markup: this file wraps identifiers
    in backticks, so a pattern typed as `crash_summary() puts the crash counts`
    scores 0 against a line reading ``` `crash_summary()` puts the crash counts ```
    — a false "note lost" scare mid-resolution (2026-08-18). Pick a distinctive
    run of plain words, or include the backticks.
  - ⚠️ **The same grep-back is the check for a SCRIPTED edit, not just a merge —
    and there it catches a different cause.** Editing this file with a
    `s.replace(anchor, new)` drops whatever sits between the two when the
    replacement does not repeat the anchor's opening lines verbatim: python does
    exactly what it was told, nothing errors, and the file reads fine because the
    surviving text still forms a sentence. That is how a line vanished on
    2026-09-01 — the anchor began *"bot) does not re-raise it…"* and the
    replacement began one line lower, so that clause was silently deleted from a
    note being extended, not rewritten. Assert the anchor count before writing
    (`assert s.count(anchor) == 1`), then grep each note back by name afterwards.
    The merge case and this one share nothing but the remedy, which is the reason
    to state it once for both.


- ⚠️ **Parallel overlay PRs in PolyKybdHost conflict in the same three places
  after each squash merge** (about ten times on 2026-11-03/04, while 14 overlay
  PRs merged one after another):
  - `polyhost/res/overlay-mapping.poly.yaml` and
    `tests/handler/active_window_test.py`: each PR appends its mapping entry and
    its routing test at the same spot. Addition beside addition: keep both.
  - `polyhost/res/locale/*.po` and `polyhost.pot`: a branch that ran
    `i18n_strings.py update` conflicts with main on the `POT-Creation-Date`
    header line only. Take the newer date, then check `i18n_strings.py check`
    reports the template current.
    When both sides changed strings, the line references conflict too, in all 20 files.
    Do not merge them by hand. In a merge of main into the branch, keep the branch's files
    (`git checkout --ours -- <files>`; in a rebase or cherry-pick the branch's files are
    `--theirs`). Run `i18n_strings.py update`, then `list_untranslated.py`
    (`translate-ui-catalogs` skill), and fill the empty entries from
    `git show origin/main:<file>` (2026-12-25, 0 empty entries in 19 languages after it).
    An entry that main only corrected is not empty and is not listed. Read those in
    `git diff -I '^#' $(git merge-base HEAD origin/main) origin/main -- '*.po'` and copy them.
    ⚠️ In a rebase write `REBASE_HEAD` for `HEAD`, in a cherry-pick `CHERRY_PICK_HEAD`. `HEAD`
    already contains main there, and the command prints nothing.
  - ⚠️ **Two apps on one process name are NOT addition beside addition.** Ghidra
    and Minecraft Java both run in `java`/`javaw`; each PR gave those entries its
    own `titles-startswith` map, and keeping both sides would have produced two
    maps under one key. Merge them into one map (Minecraft and CodeBrowser keys
    side by side), anchor single branches (`&minecraft_java_branch`) rather than
    the whole map, and add a test that routes both titles (PolyKybdHost#492).
  - After merging one PR, re-read the next PR's `mergeable_state`: it reads
    `unknown` for a few seconds, then `dirty` when the merge just made it
    conflict.

## Giving the user commands that delete old branches

The session cannot delete a remote branch, so the user runs the commands. Before you write
them, list for every branch how many commits the default branch does not have, and its PRs:

```bash
r=PolyKybdHost; def=main; pat='feature/<session-branch>*'
git ls-remote https://github.com/thpoll83/$r "refs/heads/$pat" | while read -r sha ref; do
  b=${ref#refs/heads/}
  ahead=$(gh api "repos/thpoll83/$r/compare/$def...$sha" --jq .ahead_by) &&
    prs=$(gh api "repos/thpoll83/$r/pulls?state=all&head=thpoll83:$b" \
          --jq '[.[]|"#\(.number) \(.state)"]|join(" ")') &&
    echo "$b $sha ahead=$ahead $prs" || echo "$b NOT CHECKED"
done
```

- `ahead=0`: everything is in the default branch, also when the PR reads "closed" (a stacked
  PR whose commits came in with another one).
- `ahead` above 0: read those commits in that repo (`git -C /home/user/<repo> fetch origin
  <default> <branch>`, then `git -C /home/user/<repo> log --oneline origin/<default>..<sha>`)
  and tell the user what they are. On 2026-12-26 this was 4 of 29 branches, all with
  temporary test files. A squash-merged branch is also ahead: compare its content.
- Leave out the branch the session still works on, the branch of every open PR, and every
  branch that reads `NOT CHECKED`.
- Run the list again directly before you give the commands: another session can have pushed.
- The user is on Windows: give PowerShell, and push to the URL so that the folder does not
  matter: `git push https://github.com/thpoll83/<repo> --delete <branch-1> <branch-2>`.

## Worked example: a merged PR whose work never reached `main` (2026-09-19)

The rule in `CLAUDE.md` says a **push** to a merged branch orphans the commit.
A **merge** does it too, and the stated check does not fire, because nothing was
pushed.

Two stacked PRs, eight seconds apart:

```
15:37:09  #244 merged -> main
15:37:17  #245 merged -> claude/mac-duplicate-host-icons-phqu7w
```

#245 was based on #244's branch. GitHub retargets a stacked PR to the base's own
base only when the base BRANCH is deleted (see Preventing it) — not on the merge,
and not within eight seconds, so #245 merged into a
branch that was itself already merged and closed. **Both PRs read "merged".**
Neither GitHub nor git reported anything wrong. None of #245's work was on
`main`:

```bash
$ git merge-base --is-ancestor b98445b origin/main
b98445b: NOT ON MAIN
$ git cat-file -e origin/main:polyhost/util/filelock.py
filelock.py: ABSENT from main
```

### Why the obvious fix is wrong

The orphan branch was cut before PR #243, so `git diff --stat origin/main
origin/<orphan>` showed **606 deletions** of work that had landed meanwhile —
the idle-timeout feature, `command_ids.py`, `poly_kybd.py`, two version bumps.
Merging it would have reverted all of that to recover 558 lines. By the time an
orphan is noticed it is nearly always too stale to merge.

### The recovery

The orphaned PR's own diff is recoverable exactly, because its base head is on
`main` already:

```bash
git checkout -B <new-branch> origin/main
git diff <pr-base-head> <pr-head> | git apply --3way
```

Here `git diff 45e5bce b98445b` reproduced exactly the 8 files and 558/53 GitHub
had shown for #245, and the 3-way apply kept main's newer `CLAUDE.md` sections
from #243 and #244 rather than reverting them.

⚠️ **Verify against the WORKING TREE, not `HEAD`.** `git apply` stages without
committing, so `git diff <pr-head> HEAD` compares against the branch point and
reads as total content loss — a minute of panic, every time. The right form
takes no second ref:

```bash
git diff <pr-head> -- <the PR's files>      # expect output only where main moved
```

Then grep every note back by name, both directions — the re-landed PR's and the
ones `main` gained while it was orphaned. A 3-way apply that quietly dropped one
side looks identical to one that did not.

The whole procedure, including how to tell an orphan from a PR that simply has
not merged, is the **`re-land-orphaned-pr`** skill.

### Preventing it

Merge the base. Retarget the stacked PR to the default branch yourself
(`update_pull_request base=main`, or *Edit* next to the PR title). Check that its
`base.ref` reads the default branch, then merge it. Merging both inside a minute
is the whole bug.

⚠️ **Do not wait for GitHub to retarget it.** GitHub moves a PR off its base
only when the base BRANCH is deleted, and this repo keeps merged branches (the
web session's git proxy cannot delete one either). On 2026-10-01 #300 merged at
13:48, and #301 still read `feature/brave-einstein-p706yi` minutes later; it was
retargeted by hand. A rule that says "wait for `base.ref` to change" waits
forever here.

⚠️ **A stacked PR also gets no CodeQL until it targets `main`** — see
`review-conventions.md`. ⚠️ The retarget alone does not start CodeQL either: the
workflow runs on `opened`, `synchronize` and `reopened`, and a retarget is `edited`.
It runs on the first push after the retarget. Merge the latest `main` into the branch
(its version-bump commit is enough) and push; never push an empty commit for it.
PolyKybdHost#921 (2026-11-16) had no "Analyze Python" run for an hour after the
retarget; the merge of main's 1.27.1 bump started it. Expect a first round of
findings after that push, and budget for it before the merge.

### After a squash-merged base: merging `main` into the stacked branch

Squashing the base PR puts unrelated history on `main`, so merging `main` into the
stacked branch conflicts in every file the base PR touched. The stacked branch already
contains the base PR's last head, so decide each file by what ELSE landed in it:

```bash
git diff <base PR's last head> origin/main -- <file>   # empty => keep ours
```

Empty means only the base PR changed the file and the branch's version is right
(`git checkout --ours`); anything else is the part to carry over by hand. Then check
that `git diff --stat origin/main` shows exactly the stacked PR's own
additions/deletions before pushing. Seen on the firmware's #324 → #325 (2026-10-01):
seven conflicted files, of which only `config.h` differed, by the version auto-bump,
and the result matched the PR's +374/−104.

### Reusing a session's designated branch after its PR merged

The session instructions can name a branch that must keep its name. First find out
how its PR was merged, because only a squash needs the workaround below:

```bash
git fetch origin <default> "+refs/heads/<branch>:refs/remotes/origin/<branch>"   # stop if it fails
git merge-base --is-ancestor origin/<branch> origin/<default> && echo "merge commit: no force push needed"
```

- **Merge commit (`yes`):** the old branch head is an ancestor of the default branch.
  Cut the branch from the default branch and push normally, which is a fast-forward:
  `git checkout -B <branch> origin/<default>`, commit, `git push -u origin <branch>`,
  then open a NEW pull request. Check this first. On 2026-11-21 a host session assumed
  a force push was needed after merging #995 with a merge commit. It pushed the new
  work to a second branch name, then the classifier refused the force push, and the
  work sat on the wrong branch until the plain push was tried (host#1008).
- **Squash (`no`):** the old head is not an ancestor. Use the next section.

### Reusing a squash-merged branch when a force push is refused

This is an exception to the fresh-branch rule for one case only: the session
instructions name a designated branch that must keep its name, and its PR was
squash-merged. Its history is then not an ancestor of the default branch, so resetting
it needs a force push, and the auto-mode classifier refused that push (2026-11-09, qmk
`ccr-…` after #420). A merge commit that takes the default branch's tree, with both
heads as parents, makes the branch a descendant of both without a force push:

```bash
git fetch origin <default> &&
  git fetch origin "+refs/heads/<branch>:refs/remotes/origin/<branch>"   # stop if either fails
git status --short                                  # nothing unrelated staged or modified
git log --oneline origin/<branch>..<branch>         # local commits not pushed: keep them first
git log -p origin/<default>..origin/<branch>        # every change here must already be in <default>
M=$(git commit-tree "origin/<default>^{tree}" -p origin/<branch> -p origin/<default> \
      -m "Merge <default> into the branch") && git checkout -B <branch> "$M"
```

The merge keeps the default branch's tree and discards every other difference, so
check the last log: a squash-merged commit's change is in `<default>`, an unmerged one
is not, and `git diff --stat` cannot tell them apart when both sides changed a file.
Then commit the new work, push normally, and open a NEW pull request; the old one is
merged and does not pick up the commits. Its diff shows only the new work (qmk#421).

### A stacked PR that is ONE commit on your own branch: rebase it instead

When the stacked branch is yours and carries a single commit, skip the per-file merge
and move the commit:

```bash
git rebase --onto origin/main <base PR's last head> <stacked branch>
diff <(git diff <base PR's last head> <old stacked head>) <(git diff HEAD~1 HEAD) && echo PATCH-SAME
git push --force-with-lease=<stacked branch>:<old stacked head> origin HEAD:<stacked branch>
```

⚠️ **Prove it by the PATCH, not the tree.** `main` has usually moved past the base PR by
then, so `git diff <old stacked head> HEAD` lists every unrelated merge and fails even
on a perfect rebase. #328 after #327's squash (2026-10-09): the tree check failed on
#329/#330's files, and the patch compare was identical.

### Squashing a branch full of merges before review

Build the squash beside the branch and prove it is the tested code before replacing it:

```bash
git checkout -B tmp origin/main
git merge --squash <branch> && git commit      # reuse the feature commit's message
git diff --quiet <branch> HEAD && echo TREE-SAME
git push --force-with-lease=<branch>:<old head sha> origin HEAD:<branch>
```

If the squash itself conflicts (a stacked branch over a rewritten base),
`git read-tree -u --reset <old head>` writes the exact tested tree, and the commit then
holds precisely that. Done three times on 2026-10-09 (#327, #328, qmk#370); each result
was byte-identical to the head CI had tested.

## The full rules, moved from CLAUDE.md on 2026-11-12

`CLAUDE.md` keeps a one-line version of each rule below and links here.

### Branching

- **Start every piece of work on a fresh branch cut from the updated default branch**
  (table above), with a name that says what it is. Once a PR is merged its branch is
  done. A push to it succeeds and orphans the commit. The one exception is a session's
  designated branch that must keep its name: `docs/branching.md` → *Reusing a
  squash-merged branch when a force push is refused*.
- ⚠️ **A cross-repo feature can leave one repo with commits pushed and NO PR.** Every
  local check passes on that repo. "Commits ahead" cannot answer it either, since a
  squash-merged branch shows as ahead forever. Only a GitHub query for an existing PR
  can. The `cross-repo-pr-sweep` skill runs it.
- ⚠️ **A merged badge is not proof the work reached the default branch.** Confirm by
  content: every file the PR changed must match on `origin/<default>`
  (`git diff <pr-head> origin/<default> -- <its files>`; `git cat-file -e` for a file it
  added). `git merge-base --is-ancestor <head> origin/<default>` answers only for a merge
  commit, because a squash-merged head is never an ancestor. A stacked PR merged within a
  minute of its base merges into the base's branch: the base reaches the default, the
  stacked PR's content does not. Recovery is the `re-land-orphaned-pr` skill (in PolyKybdHost).
- ⚠️ **A stacked PR is NOT retargeted when its base merges.** GitHub does that only
  when the base branch is deleted, and merged branches are kept here. Retarget it
  yourself (`update_pull_request base=<default>`), then merge it.
- ⚠️ **A CLAUDE.md merge conflict is either addition beside addition (keep both) or
  supersession (the newer version replaces the older one completely).** After resolving,
  grep each of your notes back by name. Taking the whole of one side silently deletes
  anything that shared the conflict block. ⚠️ **Supersession runs both ways: the
  default branch may have PRUNED the section you edited**, so neither side can be taken
  whole. Resolve the conflicting section only, and never by replacing the file: taking
  the newer file whole drops every edit the branch made elsewhere, and
  `git diff origin/<default>` then shows just the one change you re-applied, which reads
  as confirmation. Diff against your own pre-merge commit as well as against the default.
  ⚠️ **A grep-back COUNT is not an answer in either direction.** Read the matched line:
  a note that shares a substring with the one that was deleted keeps the count non-zero,
  and your own bad pattern makes a surviving note read as lost. Three 0s in a row on
  host#354 were all bad patterns of mine (missing backticks around `` `prerelease` ``, a
  phrase that spanned a line break, a lower-case search for an upper-case word).
  Search one short distinctive substring, and know the expected count before you run it.

Worked examples, the sweep's fail-open modes and stacked-PR recovery:
[`docs/branching.md`](branching.md).
