# The web session's checkout: stale, behind, or reclaimed

_Moved verbatim from `PolyKybd/CLAUDE.md` on 2026-10-10._

⚠️ **`git fetch` your own branch before concluding that work is missing — the
container's checkout can sit BEHIND what this same session already pushed, or be
reclaimed outright.** Three forms, in rising order of nastiness. (1) The tree is one
commit old and perfectly self-consistent, so a round that *was* implemented, committed
and pushed reads as not done — `grep` finds none of its identifiers and the natural
"my scripted edit matched nothing" explanation is plausible enough to write up as a
lesson. It was wrong, and the whole round was rebuilt before `git push` rejected the
duplicate. (2) The same staleness silently invalidates the EXPERIMENT you run to check
a review finding: a Makefile finding was reproduced twice as *not* reproducing, because
the test exercised the old rule. (3) The container is reclaimed and the branch head is
not in the object store at all — `git log` shows an unrelated commit under your own
branch name. Three habits:

- `git fetch origin <branch> && git log --oneline HEAD..FETCH_HEAD` **before** starting
  work, and again before diagnosing anything as absent.
- Treat "work I remember doing has left no trace" as a *checkout* hypothesis first and a
  *code* hypothesis second. Absent work leaves no fingerprints; failed work leaves some.
- **Before reporting a finding as non-reproducing, confirm the code you just ran is the
  code the finding is about** — `git log --oneline -1` plus a grep for the quoted line.
  `git show <sha>:<path>` answering *"fatal: invalid object name"* for your own commit
  is the unambiguous version of the signal.

## Killing a process without killing your own shell

_Added 2026-10-10, from the PCB render session._

`pkill -f` and `pgrep -f` match the full command line of every process, including the
shell that is running them. The usual guard is a bracket in the pattern
(`pgrep -f "[b]lender"`): the regex `[b]lender` matches the text `blender` but not the
text `[b]lender`, so the pattern does not match itself. It only protects the pattern,
though. In `pgrep -f "[b]lender-5.1.2" | xargs kill` run beside a command that names
`/tmp/blender-5.1.2-linux-x64/blender`, the shell's own command line contains the plain
text, so it matches, and the shell kills itself with exit 144. The same happened with a
plain `pgrep -f blender-5.1.2-linux | xargs -r kill`. It happened twice in one session,
and `polykybd-docs` had recorded the `http.server` form of the same trap on 2026-10-01
and 2026-10-09.

The safe form is two commands: `pgrep -af <name> | grep -v pgrep` to list, then
`kill <PID>` with the numbers it printed.

## A worktree or checkout left by another session

_Added 2026-11-13, from the MIDI guide session._

Worktrees survive in the container between sessions, including ones under the
scratchpad. `git worktree add <path> origin/main` on a path that already exists fails
with `fatal: '<path>' already exists`, and a `| tail -1` after it hides the error. The
next command then runs in the old worktree. Here it was at `9079f1bd`, many merges
behind `origin/main`, and the icon-library pending list it produced was wrong. Check the
exit code, and run `git -C <wt> log --oneline -1` before you trust a worktree. To reuse
one, check `git -C <wt> status --porcelain` is empty and move it with
`git -C <wt> checkout --detach origin/main`.

The main checkouts (`/home/user/<repo>`) may be on another session's feature branch.
A `git checkout --detach origin/main` there moved `/home/user/PolyKybdHost` off
`feat/per-app-glyph-script`; `git reflog` showed the old branch and it was switched
back. Read code at another commit with `git show <ref>:<path>` or a worktree.

## A job started with `&` inside a foreground command

⚠️ A job started with a plain `&` inside a foreground Bash call is stopped when that
call returns, however short the job is. Its log just ends, with no result line. On
2026-11-16 the PolyKybdHost suite started as `( xvfb-run … > full.log 2>&1; echo EXIT
$? >> full.log ) &` stopped writing after 3 minutes; the same command as a background
Bash command (`run_in_background`) ran 6573 tests to the end. Start a job as a
background command, or detach it with `setsid nohup` as below.

## Jobs longer than a background command's time limit

A background Bash command is stopped when it reaches its `timeout`: 30 minutes when none
is given, 2 hours at most. A 2800 px Cycles render of a PCB took 45 to 62 minutes, so a
render started as a plain background command would have been killed partway through.

What worked:

```bash
# the job, detached from the tool call; its log records how it ended
setsid nohup bash -c "blender -b … > job.log 2>&1; echo EXIT \$? >> job.log" > /dev/null 2>&1 &
# a separate watcher, as a background command with an explicit timeout (ms)
until grep -q '^EXIT' job.log; do sleep 30; done; grep -E '^EXIT|Saved' job.log
```

Four watchers reached their limit that session while their renders kept running, and the
renders were picked up afterwards from `job.log`. When a watcher is stopped, check the
job with `pgrep -af` and the log's modification time before concluding it died.

⚠️ **A detached job does not keep the container alive.** On 2026-12-15 the container
restarted three times while it held only `setsid nohup` renders and no tracked job; each
restart killed them (uptime of a few minutes, no `blender` left, the outputs half done).
A render chain run as a tracked background command, with a `send_later` check-in that
restarts it if the container did reset, survived. Write such chains so they skip
finished outputs (`[ -f out.png ] || render ...`) and a restart costs only the render in
progress.

## Editing a script while bash runs it

⚠️ **bash reads a script as it runs, so editing the file mid-run changes or breaks the
rest of that run.** On 2026-12-16 `render/promo_work/scripts/day_tiles.sh` was edited
for a second machine while it rendered here; the running copy stopped with `line 42:
unexpected EOF while looking for matching '"'` after 5 of its 7 renders, and the chain
went on without them. A script that checks out a newer copy of itself (`git checkout`
in its first step) has the same trap. Either leave a running script alone (copy it,
edit the copy), or wrap the body so bash reads all of it first:

```bash
main() {
  ...the whole script...
}
main "$@"
exit
```

## Editing files while a test suite reads them

⚠️ **A long test run reads the files of the checkout while it runs, not a copy.** On
2026-12-25 the reference layouts of two languages were corrected during a run of the
firmware data tests. The run ended with 2 failures (`lb-LU`, `he-IL`) that came only from the
mix of old and new files. The same tests passed in a repeated run (1460 tests). Run a suite that takes
minutes in its own worktree at a commit, and keep editing in the main checkout. A result
from a tree that changed during the run is not valid, also when it is green.

A copy beside a data file has the same effect: `047-bn-in.yaml.bak` in `lang/lut/key_lut/`
was read after the edited file, and a check then seemed to miss a removed legend. Put copies
in the scratchpad.

## Heavy renders on the user's own machine

A render set that takes hours here can take minutes on the user's 32-core server, in the
`polykybd-render` image (`render/docker/`). On 2026-12-16 the promo's 7 sharp views,
15 close-ups and night layers took 30 minutes there against an estimated 3.5 hours here.
No folder of that machine was shared with the session, so the user ran one script there
(`render/promo_work/scripts/sharp78_server.sh`) and the results came back through git:

- The script checks out the branch, builds the image if it is missing, runs the renders
  as the user (`docker run --user "$(id -u):$(id -g)" -v "$PWD":/work`), and pushes the
  outputs to an **orphan branch** as tar parts under GitHub's 100 MB file limit
  (`tar ... | split -b 95m`). The session fetches it, `cat parts | tar x`, and compares
  one output with a local render of the same file before using the set.
- ⚠️ `tar` stores the file owner's user and group names; on a public repo that is the
  user's login on their machine. Pass `--owner=0 --group=0 --numeric-owner`, and leave
  logs out (`--exclude='*.log'`).
- ⚠️ This session cannot delete a remote branch it did not push to (`git push --delete`
  ends in "remote end hung up"); the user deletes it on github.com, Branches page.
- When the machine's git is logged in as another GitHub account, the user pushes with
  their own through gh for that one command, after `gh auth login -h github.com -p https
  --web` (an account gh has no token for cannot be `gh auth switch`ed to):
  `git -c credential.helper= -c credential.helper='!gh auth git-credential' push
  https://github.com/<owner>/<repo>.git <branch>` (the explicit HTTPS URL keeps an SSH
  `origin` from using the other account's key).
- The script must not report success when a render failed: check every expected output
  before printing the marker the publish step waits on (Greptile caught this on
  PolyKybd#76).

## Reading a Linux package's files without installing it

The Ubuntu archive is reachable through the proxy, so the files a package ships
(desktop entries, D-Bus service files, icons) can be read in the container before
code depends on them:

```bash
mkdir -p /tmp/pkg && cd /tmp/pkg
apt-get download gnome-terminal          # warns "unsandboxed as root": harmless
dpkg-deb -x gnome-terminal_*.deb x
find x -name '*.service' -o -name '*.desktop'
```

Name the package version as evidence in the PR. PolyKybdHost#578 (2026-11-05) read
`org.gnome.Terminal.service` from gnome-terminal 3.52.0-1ubuntu2 to confirm that its
`Exec=` is `/usr/libexec/gnome-terminal-server` before matching on it.

⚠️ **`apt-get install` puts no translation files on disk here.** The image drops
`/usr/share/locale` on install, so `libkf5configwidgets-data` installed cleanly and
left no `.mo` files. `apt-get download` + `dpkg-deb -x` keeps them. For a check of
UI translations, Ubuntu's `language-pack-gnome-<lang>-base` packages
(`zh-hans`, `zh-hant`; `pt` includes `pt_BR`) hold about 200 real catalogs per
language: GTK3 and the GNOME apps, beside KDE's `libkf5configwidgets-data` and
`libkf5xmlgui-data`. The proxy refuses `gitlab.gnome.org`, so the GNOME `.po`
sources cannot be fetched instead. PolyKybdHost#639 (2026-11-06) checked its
shortcut-label phrases against 4,219 such catalogs
(`tools/shortcut_lexicon_verify.py` says how).

## When the push attach is refused

On 2026-11-04 the auto-mode classifier refused `add_repo` with `access: "push"` for
this repo twice, with no reason given. `access: "read"` still worked: it gives an
anonymous clone at `/home/user/thpoll83/polykybd-claude`.

- Open a skill's `SKILL.md` from that clone with the Read tool and follow its steps
  yourself. Its skills are not available through the Skill tool.
- Nothing can be pushed from that clone. Write a change for this repo as a patch file
  in the scratchpad and give the user its path.
- The user can allow the attach. On 2026-11-05 the user asked for it directly and the
  same `add_repo` call succeeded; the patch was then applied as polykybd-claude#17.

## When resolving a review thread is refused

On 2026-11-07 the auto-mode classifier refused
`gh api -X POST repos/<owner>/<repo>/pulls/<n>/ccr/comments/<id>/resolve` as an
external write ("External System Writes"). The four threads on PolyKybdHost#683 were
finished: the maintainer had declined each finding and CodeRabbit had accepted.

- Reading threads works: `gh api repos/<owner>/<repo>/pulls/<n>/ccr/review_threads`
  lists each thread with `resolved` and its `comment_ids`.
- `mcp__github__resolve_review_thread` works, and is the route to use. On 2026-11-28 it
  resolved two CodeRabbit threads on qmk_firmware#494 (`PRRT_kwDOFzeU1s69BjxM`, `…BjxN`).
  Get the thread ID (`PRRT_…`) from `mcp__github__pull_request_read` with method
  `get_review_comments`.
- When neither works, list the open threads in your report and leave them to the user.
  An unresolved thread does not block a merge here.

## Updating a checkout to the remote branch

Update with `git fetch origin <branch> && git merge --ff-only origin/<branch>`. To read
one file without updating, use `git show origin/<branch>:<path>`.

Never run `git checkout origin/<branch> -- .` for this. It writes the remote's files into
the working tree and the index while HEAD stays behind, so `git status` shows the newer
files as staged changes. The auto-mode classifier then refuses `git reset --hard
origin/<branch>` as destructive (2026-11-28, polykybd-claude). What worked: `git stash
push`, then `git merge --ff-only origin/<branch>`. Compare the stash with
`git diff stash@{0} origin/<branch>` before you drop it.

## A task that names an old commit

On 2026-12-25 a task named a commit of Adafruit-GFX-Library, and #21 had merged the change
five days before, in another way than the task asked for. Compare the named commit with
the default branch first. Then tell the user what is already merged and where it differs
from the request. Do not revert merged work because the task describes another design: ask.

## Running a deploy script to test it

On 2026-12-25 the `doxygen` step of Adafruit-GFX-Library's CI was tested in the container
(Adafruit-GFX-Library#24). Its script runs `git push --force` to `gh-pages`. A
`git push --dry-run` to that branch gave no login error, with a made-up token in the URL
and with an empty one. So treat every push in a script as real.

Block `push` with a wrapper that comes first in `PATH`, and give the script its own copy
of the repo and its own `HOME`, because it can change the global git config:

```bash
T=$(mktemp -d); mkdir "$T/bin" "$T/home"
cat > "$T/bin/git" <<'EOF'
#!/bin/bash
for a in "$@"; do
  if [ "$a" = push ]; then echo "blocked: git $*" >&2; exit 128; fi
done
exec /usr/bin/git "$@"
EOF
chmod +x "$T/bin/git"
env HOME="$T/home" PATH="$T/bin:$PATH" bash <script>
```

The wrapper also blocks `git stash push`. It does not stop a script that calls
`/usr/bin/git` directly or writes with `gh api` or `curl`. Read the script for these
first. Afterwards compare `git ls-remote origin refs/heads/<branch>` with its value from
before the test.

## The GraphQL API is refused

`gh api graphql` returns HTTP 403 ("GitHub GraphQL is not available from Claude Code
sessions"), seen on 2026-11-21. Use REST instead. Review threads and their `resolved`
state: `gh api repos/<owner>/<repo>/pulls/<n>/ccr/review_threads`.

## The same change in several repos with one shell loop

On 2026-11-21 one loop committed a README change in seven repos. Two commands did
nothing in some repos, and the loop did not stop:

- `git add -A README.md readme.md` stages nothing when one of the two names does not
  exist in that repo. The commit then fails, and the push sends the old branch.
- `git diff --name-only HEAD~1 HEAD` is empty when `HEAD` is a merge commit, so a
  file name taken from it is empty.

Name each repo's file explicitly, and print each repo's new commit and its
`git ls-remote` value before you call the change done.

## "Repeat the identical Bash call once now"

In auto mode a Bash call can come back with "This is not a judgement against Bash. Repeat
the identical Bash call once now; it will be reviewed with the repository it runs in."
This is not a refusal: the review did not know the repository, so it did not count. Send
the same call again, unchanged, once. It came 30 times in one session (2026-12-20 to
2026-12-23), mostly for a command that changes into another repo and pushes there.

A refusal names a reason and does not ask for a repeat. Never repeat or rephrase a call
after a refusal.

## The shell is zsh

The Bash tool of a web session runs zsh (seen 2026-12). Three differences from bash stop a
command or change what it does. The first two stopped 61 commands in one session.

| You write | What zsh does | Write |
|---|---|---|
| `ls docs/doom*` with no such file | stops the whole command: `no matches found` | `ls docs \| grep doom`, or `docs/doom*(N)` |
| `grep -r x --include=*.py .` | the same, before grep starts | `--include='*.py'` |
| `f="a b"; cmd $f` | passes one argument `a b` | an array `f=(a b); cmd $f`, or `${=f}` |

A script file with `#!/bin/bash`, or `bash script.sh`, runs in bash as usual.

A variable does not survive to the next call. `$S/rel/x` with an unset `$S` names `/rel/x`, a path
at the root of the disk. Set the variable in every call.

## A job cancelled after 15 minutes with no log

On 2026-11-11 qmk#427's "PolyKybd unit tests" and the PR labeler both showed
`cancelled` after exactly 15 minutes (21:38:50 → 21:53:51). GitHub had never given
either job a runner. Three signs tell this apart from a cancelled test:

- the job's `runner_name` is empty (`gh api repos/<owner>/<repo>/actions/jobs/<id>`);
- its log returns `BlobNotFound` (HTTP 404), because no step ever ran;
- no step has a conclusion.

Re-run it once: `gh api -X POST repos/<owner>/<repo>/actions/runs/<run-id>/rerun-failed-jobs`
(the run id, not the job id). On qmk#427 the re-run got a runner and passed. This is
not the rig: a self-hosted HIL job that cannot start stays `queued` instead
(`polykybd-claude/docs/repos/qmk_firmware.md`).

## The full rules, moved from CLAUDE.md on 2026-11-12

`CLAUDE.md` keeps a one-line version of each rule below and links here.

### The web session: what it cannot do

- **You cannot push tags, create or edit a release, delete a remote branch, or create a
  repo.** The git proxy returns 403 on tag refs and branch deletes. There is no `gh`.
  For a release, stage the notes and hand the user `python scripts/publish_release.py`.
  To change a published release's text, hand the user a `gh release edit <tag> -R
  <owner>/<repo> --notes-file <file>` command (`PATCH .../releases/<id>` returns 403
  "Creating, editing, or deleting releases is not permitted", 2026-12-21). Hand it over
  only after every re-run of `release.yml` has finished: a re-run applies the staged
  `<TAG>.md` again and replaces the edited text. Read the published body afterwards.
  Don't create scratch branches you cannot clean up, unless the user agrees first and
  you give them the branch name to delete (the review-only draft in `triage-pr-review`).
- ⚠️ **The clone is SHALLOW, and `git merge-base` then returns an EMPTY STRING, not an
  error.** A diff against upstream or a tag-anchored range then gives a plausible wrong
  answer. Run `git rev-parse --is-shallow-repository` first;
  `git fetch origin --unshallow --no-recurse-submodules` fixes it.
- ⚠️ **The checkout can be BEHIND what this session pushed, or be reset when the
  container is reclaimed.** Nothing reports it. Before concluding that work is missing,
  or that a review finding does not reproduce: `git log --oneline -1`, then
  `git fetch origin <branch> && git log --oneline HEAD..FETCH_HEAD`. Work you remember
  doing that left no trace is a checkout problem first and a code problem second.
- ⚠️ **A transient 500 is not a capability limit.** `merge_pull_request` returned
  500 with an empty body four times in one session while every read worked, and the
  identical call succeeded first try two days later. The 403s above are the real limits
  and they name themselves. Retry in a later turn before telling the user this session
  type cannot do something.
- ⚠️ **An `add_repo` clone fetches ONLY the default branch, so `git push -u` leaves
  `@{u}` unresolvable and a pushed branch reads as unpushed.** The clone sets
  `remote.origin.fetch` to `+refs/heads/main:refs/remotes/origin/main` alone, so the push
  writes the tracking config with no `refs/remotes/origin/<branch>` to point at. `git
  status` then says "no upstream", `git rev-list @{u}..HEAD` fails, and a stop hook
  reports "1 unpushed commit and no remote branch" on a branch that is already on the
  remote. Confirm with `git ls-remote origin refs/heads/<branch>` against `git rev-parse
  HEAD` before believing it, then add a mapping for THAT branch and fetch it:
  `git config --add remote.origin.fetch
  '+refs/heads/<branch>:refs/remotes/origin/<branch>'` and
  `git fetch origin <branch>`. ⚠️ **`--add`, not a plain set**, which exits 5 with
  "cannot overwrite multiple values with a single value" once the key holds more than
  one refspec (measured). ⚠️ **Not a `*` wildcard either**: it makes every later
  `git fetch` and the documented `--unshallow` pull every branch, and qmk_firmware
  has over 500 `claude/*` branches.
- ⚠️ **Merge through the REST API; the sha must be the full 40 characters.** The
  `merge_pull_request` MCP tool is retired. This merged ctnd #199 and polykybd-claude #68
  (2026-12-07):

  ```bash
  sha=$(gh api repos/<o>/<r>/pulls/<n> --jq .head.sha)
  gh api -X PUT repos/<o>/<r>/pulls/<n>/merge -f sha="$sha" -f merge_method=merge
  ```

  The rest of this note was found with the MCP tool, whose `expectedHeadSha` is the same
  value. A sha rebuilt from an 8-character prefix returns `409 Head branch was modified` and
  merges nothing; a wrong length returns "The sha parameter must be exactly 40
  characters". Read `.head.sha` from `pull_request_read` for each merge rather than
  reusing a short sha from a commit listing. A full-length sha whose last characters
  were typed from memory gives the same 409, so the message does not point at the cause
  (PolyKybdHost#1030, 2026-11-25: `gh api repos/thpoll83/PolyKybdHost/pulls/1030 --jq
  .head.sha` gave the real value).
- **Chromium is installed headless** (`/opt/pw-browsers/chromium`, also through
  Playwright). Look at generated HTML, SVG and rendered pages instead of reasoning
  about the markup.
- **`gh api` works for reads** through the proxy, although the session says there is
  no `gh`. A wait for a check run or a review is a bash `until` loop over
  `gh api repos/<owner>/<repo>/commits/<sha>/check-runs` with a timeout, which is how
  a push can wait for CodeRabbit's one included review per hour to finish instead
  of cancelling it (2026-10-20). Re-running one job works:
  `gh api -X POST repos/<owner>/<repo>/actions/jobs/<job-id>/rerun` (the HIL job on
  qmk#404 after its ctnd test merged, 2026-10-24). Writes for a release or a tag stay
  untested.
- **Set the git identity before the first commit**: `git config user.email
  noreply@anthropic.com && git config user.name Claude` in each repo. The stop hook
  rejects an unpushed commit made with the user's address as "unverified" and asks
  for an amend (2026-10-20).
- ⚠️ **A `pkill -f` / `pgrep -f` pattern matches the shell that runs it, and kills it**
  (exit 144, and every step chained after it is lost). The `[x]yz` bracket pattern
  protects only the pattern argument: if the plain text appears anywhere else in the
  same command line, such as a path, the shell still matches. Run `pgrep -af <name>`
  as its own command, then `kill <PID>`.
- ⚠️ **A background command is stopped at its time limit: 30 minutes by default, 2 hours
  at most.** For a job that may run longer (a Blender render, a long build), detach the
  job itself (`setsid nohup bash -c '…; echo EXIT $? >> job.log' &`) and wait with a
  separate `until grep -q '^EXIT' job.log; do sleep 30; done` that has an explicit
  `timeout`. A stopped watcher then costs nothing, because the job keeps running.

Detail and the incidents behind these: [`docs/web-session.md`](web-session.md).
