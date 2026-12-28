# Code review conventions — the long form

Extracted from `CLAUDE.md` 2026-09-14. The prose is unchanged; only heading levels
and relative links were adjusted to suit a standalone file.

## Code review conventions (all PolyKybd repos)

- **Docstring coverage: ignore CodeRabbit's "Docstring Coverage … threshold 80%" pre-merge check.** That 80% target is a CodeRabbit default, **not** a project policy — the check is non-blocking and we deliberately do not chase it. Do **not** add docstrings to existing functions just to satisfy it (out-of-scope churn). Document new code where a docstring genuinely helps a reader, and no more.

- **Verify an AI reviewer's finding against the code before acting on it — several
  arrive confidently wrong.** Of 7 CodeRabbit findings on one PR (2026-08-01), 3
  were false and **two were refuted by their own evidence**: a "PACK_VERSION 3
  needs a matching host change" (the host never parses the PlyX version — it
  checks magic + slot fit and defers the ABI/RAM contract to the firmware loader
  by design); a "the unpacker is not defined" whose own analysis script had
  returned 159 bytes of output, i.e. it reasoned without the code (the decoder
  was 90 lines above in the same file); and an `int8_t` "signed-overflow UB" that
  the StackOverflow answer it quoted explicitly contradicts (a sub-`int` operand
  promotes to `int`, so the narrowing back is *implementation-defined*, not UB —
  though a real non-termination hazard did lurk nearby, so the fix was taken for
  a different stated reason). **The rule is verify, not dismiss:** the same review
  round produced one genuinely valuable finding (a bulk repair loop running inline
  in `raw_hid_receive()`, worth seconds of blocked main loop) that was adopted.
  Reply to the false ones with the evidence so they are not re-raised.
  The other side of the same rule: on PolyKybd#76 (2026-12-16, the promo video's build
  scripts) Greptile's 6 findings were all real, every one confirmed by reading the
  lines: a file the next step needs never created, a success marker printed after a
  failed render, a Python missing a module in the image, relative paths broken by a
  later `cd` (twice), and sounds dropped from an excerpt. Shell glue that no test runs is
  where its findings land best.
- **A finding that re-opens after each fix: stop after the second round on the same
  thread.** Write the risk that remains, what closing it would cost, and ask the
  maintainer; do not start a third fix on your own. On qmk #563 (2026-12-22) CodeRabbit
  re-opened the recents-save thread six times, each round narrower, until the last gap
  needed an EEPROM layout change the maintainer declined.

- ⚠️ **A security-scanner finding on a file under `.github/` or `lib/` is
  probably UPSTREAM's, and two checks settle it in minutes: is it stock, and is it
  reachable?** This is a fork of a 30k-commit project, so almost everything a
  path-based scanner walks was written by someone else and most of it is
  unreachable here. The checks, in order:
  1. **Is it stock?** `diff` the same path against upstream. Byte-identical means
     the finding is upstream's to fix (or not) and ours only if we can reach it:
     ```bash
     curl -sSL "https://raw.githubusercontent.com/qmk/qmk_firmware/master/<path>" \
       | diff - "<path>" && echo "IDENTICAL TO UPSTREAM"
     ```
     ⚠️ **That compares against upstream's CURRENT master, which moves — so read
     the two outcomes asymmetrically.** Identical is conclusive: we did not write
     it. A **difference is not proof we own it** — upstream may simply have
     changed the file since our last catch-up merge. Check
     `keyboards/polykybd/docs/build/upstream-patches.md` (the maintained list of upstream
     files we patch) and `git log --oneline -- <path>` before concluding we wrote
     it; getting this backwards means "fixing" an inherited file and buying a
     conflict at the next merge. When the distinction actually decides a finding,
     compare at the **merge base** instead:
     ```bash
     git remote add upstream https://github.com/qmk/qmk_firmware   # usually absent here
     git fetch -q upstream master
     git show "$(git merge-base HEAD upstream/master):<path>" | diff - "<path>"
     ```
     ⚠️ **Run the `--is-shallow-repository` check first** — the container clone is
     shallow, `git merge-base` then returns an **empty string** rather than
     failing, and the command above silently degrades to `git show :<path>`. That
     trap is written up under "Building & flashing"; it is why `master` is the
     default recipe here and the merge base the deliberate escalation.
     ⚠️ **For workflows, don't guess which are ours — ask upstream.** A 404 means
     the file does not exist there, i.e. we wrote it. (This one asks about
     *existence*, not content, so the moving-master caveat above does not apply —
     upstream deleting a workflow we still carry is the only way it misleads.)
     Measured 2026-08-29:
     **only 5 of 23 are ours** — `bump-version.yml`, `cppcheck.yml`,
     `polykybd-unit-test.yml`, `qmk-test.yml`, `release.yml`. Re-derive rather
     than trusting that list:
     ```bash
     for f in .github/workflows/*.yml; do b=$(basename "$f")
       c=$(curl -sSL -o /dev/null -w '%{http_code}' \
           "https://raw.githubusercontent.com/qmk/qmk_firmware/master/.github/workflows/$b")
       [ "$c" = 404 ] && echo "OURS: $b"; done
     ```
  2. **Is it reachable?** For a workflow, read its triggers and its callers — a
     `workflow_call`-only file is dead unless something calls it, and upstream
     gates several on `if: github.repository == 'qmk/qmk_firmware'`, which is
     **permanently false** in a fork. For C, grep the `SRC`/`OBJ` lists: a file no
     build includes cannot have a vulnerability in the shipped image.
  Worked example (2026-08-29): an external audit reported a **critical** template
  injection in `.github/workflows/ci_build_major_branch_keymap.yml`
  (`qmk find -km ${{ inputs.keymap }}`). It is byte-identical to upstream, is
  `workflow_call`-only, and its sole caller is repo-gated — so the chain cannot
  execute here at all. Two commands, no change, finding closed.
  - ⚠️ **The inverse is the part that makes this worth doing: the scanner looked
    at the inherited file and NOT at ours.** The one genuine injection in the same
    sweep was in `bump-version.yml` — a file we wrote — interpolating
    `github.event.pull_request.labels.*.name` straight into a `run:` body, where a
    PR label is attacker-controllable text. Nothing flagged it. **So when a report
    names an upstream path, treat it as a prompt to audit the sibling files we own,
    not just to dismiss the one it named.** The fix pattern is to pass every
    `${{ }}` through `env:` and read it as `"$VAR"` / `os.environ[...]`, which is
    what `bump-version.yml` now does.
    - ⚠️ **That property holds for `bump-version.yml` ALONE — do not read it as
      repo-wide.** A sweep the same day found **31 interpolations inside `run:`
      bodies across 8 workflows**, `qmk-test.yml` and `release.yml` among them.
      None is known to be exploitable — they carry build outputs, `env:` constants
      and `matrix.*` values the workflow itself wrote, not user text — but that is
      a judgement per site, not an audited fact, and the two files have not been
      gone through line by line. `polykybd-claude/.claude/skills/verify-security-finding/`
      carries the checker and the triage procedure.
  - **Record the disposition even when nothing changes** — dismissed findings that
    leave no artifact get re-raised in full by the next scan. The tracker is
    `polykybd-ctnd/docs/SECURITY_AUDIT.md` § *"Checked and NOT vulnerable — don't
    re-litigate"*. For a vendored tree the note belongs beside the code instead:
    `keyboards/polykybd/doom/engine/PROVENANCE.md` carries the disposition of the
    `textscreen/` findings, because that tree is a **verbatim upstream snapshot**
    and must not be patched in place.
  - ⚠️ **A THIRD direction, and it is the one that silences review rather than
    misdirecting it: an inherited upstream POLICY file tells a reviewer to REFUSE
    the files this fork owns.** `.github/copilot-instructions.md` is byte-identical
    to upstream's and says *"This review applies only to changes within the
    `keyboards/` folder … defer to a QMK Collaborator"*. That is written for
    somebody submitting a keyboard to `qmk/qmk_firmware`, where a contributor
    cannot self-approve core changes. Here it means CodeRabbit reads the inherited
    tree normally and declines to assess `release.yml`, `qmk-test.yml` and
    `CLAUDE.md` — **exactly the files that are ours** — deferring them to a role
    this repository has nobody to fill. Measured on #282 (2026-09-09): two findings,
    both "defer to a QMK Collaborator", neither about the code.
    - **The two commands that settle it** are the ones already above, read in the
      opposite direction: `diff` against upstream says the *policy* is inherited,
      and a **404** says the *flagged file* is not.
      ```bash
      curl -sSL "https://raw.githubusercontent.com/qmk/qmk_firmware/master/.github/copilot-instructions.md" \
        | diff - .github/copilot-instructions.md && echo "POLICY IS UPSTREAM'S"
      curl -sSL -o /dev/null -w '%{http_code}\n' \
        "https://raw.githubusercontent.com/qmk/qmk_firmware/master/.github/workflows/release.yml"   # 404 = OURS
      ```
    - ✅ **Reply with that evidence — CodeRabbit withdrew both and stored a repo
      learning**, the general form of which is *"verify whether an instruction
      applies to the fork and the changed file before using it as review scope"*.
      One reply, a permanent correction, same payoff as the stale-netlist reply
      recorded in `polykybd-claude/docs/repos/PolyKybdHost.md`. Declining silently buys nothing and the
      finding returns on the next PR that touches `.github/`.
    - ⚠️ **Do not "fix" it by deleting the inherited file.** It is stock upstream,
      so removing it buys a conflict at the next catch-up merge for a problem one
      reply solves. If it becomes tiresome, the place to scope CodeRabbit is its
      own configuration, not upstream's file.

- ⚠️ **A green board is NOT evidence a reviewer read your code, and every bot here
  has a way of going quiet that looks like a clean pass.** The standing check, in
  full, is `pull_request_read` `get_reviews` plus the summary comment's body:
  - a review counts only when its **`commit_id` equals the PR head sha** AND its
    **body is not a refusal notice** (a quota / diff-too-large refusal is a real
    review object carrying the head sha, so the sha alone reads as reviewed);
  - **and the absence of a review object proves nothing either** — a CLEAN
    CodeRabbit pass creates none, it edits its summary comment to say *"No
    actionable comments were generated"*. So read the summary body's `📥 Commits`
    range alongside `get_reviews`.
  - **No check run answers this question.** A green `Sourcery review` /
    `Greptile Review` / CodeRabbit status has accompanied a PR that nothing read,
    measured, more than once.
  - ⚠️ **The CodeRabbit check turns green BEFORE its review is posted.** On
    qmk_firmware#503 (2026-12-06) the check read `completed / success`, there were
    no threads and the summary showed only the walkthrough. The review with two
    architecture findings followed seconds later (10:40:38), and the "Review
    finished" reply to `@coderabbitai review` six seconds after that. The PR was
    merged at 10:41 without that review being read. **After CodeRabbit answers
    `@coderabbitai review` with "Review triggered", wait for its "Review finished"
    reply before you merge.** Then read the review whose `commit_id` equals the head
    sha. A clean pass creates no review object: read the summary body and its
    `📥 Commits` range instead. If CodeRabbit refuses or skips the request, no
    "Review finished" reply comes: continue with the next reviewer in the review
    order in `CLAUDE.md` → *Code review*.
  - ⚠️ **A check run's CONCLUSION can say `success` while its TITLE reports an
    open alert.** On #255 `CodeQL` read `completed / success / "1 new alert"`
    with an error-severity finding outstanding; a rollup that reads only the
    conclusion calls that commit green. **The alert count is in the title —
    read it, not the conclusion.**
  - ⚠️ **A STACKED PR gets no CodeQL at all.** `codeql.yml` runs only on
    `pull_request: branches: [main]`, so a PR based on another PR's branch shows
    no CodeQL check for as long as it is stacked — and with the other bots
    refusing, it can look finished having been read by nothing. #301
    (2026-10-01) carried no CodeQL check while stacked; ten alerts, one of them
    error severity and failing the check, arrived minutes after it was
    retargeted to `main`. Treat the retarget as the start of review, not the end.
  - ⚠️ **A CodeRabbit "✅ Confirmed as addressed" reply is a review OBJECT
    carrying the head sha — and is NOT a review of that commit.** When it accepts
    your fix on a thread it posts a `COMMENTED` review pinned to the new head, so
    `get_reviews` shows a fresh row with `commit_id == head`, passing the sha test
    above. It has read the THREAD, not the diff. On #257 that row (16:28 on
    `80eeaf6`) sat there while the commit went unreviewed; asking for the review
    explicitly, an hour later, produced a **Major** finding in the very fix it had
    just confirmed. **A thread-level confirmation never substitutes for a review of
    the commit** — check the summary comment's `📥 Commits` range, which still
    named the PREVIOUS head.
  - ⚠️ **Sourcery stops reviewing mid-PR** with `conclusion: skipped`,
    `"⏭️ Auto re-review limit reached"`, after enough pushes. It is an honest
    state and easy to miss in a list of green rows: from that point every
    further push is unreviewed by it. On a long PR, expect to lose Sourcery
    partway and ask CodeRabbit by hand for the pushes that matter.
  - ⚠️ **A PR with hundreds of changed files gets a partial review or none.** Host
    #1159 (eleven overlay sets with their icon sources, 881 files, 2026-12-16):
    Sourcery answered "too large to review" (it takes up to 300 changed files);
    CodeRabbit posted a walkthrough with "details omitted to fit the comment limit"
    and no findings; Revix reported the 44 overlay PNGs as missing, because they
    came after the icon files, on page 9 of the PR's file list. Split such a batch
    into PRs under 300 files where the work allows. Check a "file missing" finding
    with `git diff --stat origin/main...HEAD -- <dir>` before acting on it.
  - **Revix (`revix-ai-review[bot]`) reviews PolyKybdHost on every push** and
    labels each inline finding. **Since 2026-11-13 it can also be asked by hand:**
    post `@revix-ai-review review` as a COMMENT (the maintainer turned on its
    on-demand review). Use it for a push it did not review, such as the fix push
    after its findings or a PR that arrived after the daily quota ran out. Each
    request uses the same few free reviews a day (reset 00:00 UTC), so ask on the
    PR that merges next, not on every push. ⚠️ An on-demand review can come back
    as a check run only: a `Revix Review` check with the title "Ready to merge" and a
    summary, and no review or comment (PolyKybdHost#877, 2026-11-15). Read the check
    run's output before waiting for a review. ⚠️ A request can also stop after its
    "On it — reviewing `<sha>`" reply: no comment, no review and no check run follow.
    On PolyKybdHost#921 (2026-11-16) nothing came 55 minutes after "On it". Wait
    about 30 minutes, then ask CodeRabbit at its next hourly slot, and ask Revix
    again on the next push (the second request on #921 came back as a clean check
    run). ⚠️ Revix does not answer in polykybd-claude or in PolyKybd (hardware): on
    polykybd-claude#71 and #73 (2026-12-06) and on PolyKybd#68 (2026-12-11, 10 minutes)
    a request got no reply, no check run and no review, while on qmk_firmware#502 it
    replied within 90 s. Do not wait for it there; on PolyKybd, Greptile reviews every
    push and CodeRabbit answers a request by hand. Its labels: `**issue:**` is
    blocking: verify it and fix what is real. `**suggestion:**` is optional under the PR rules: reply,
    resolve, and fix it only in a push you are making anyway. Some findings name
    a repo rule (`📏 Rule: explicit-utf8-encoding`). ⚠️ Its
    `lazy-import-optional-deps` rule flags a module-level `import numpy` in
    `polyhost/services/`, but numpy is a required dependency
    (`requirements.txt`) and `game_assets/build.py` imports it before any reader
    loads, so a lazy import there saves nothing; decline it with that evidence
    (PolyKybdHost#495, 2026-11-04).
  - **J-Bot (`github-actions[bot]`, review titled "J-Bot Code Review") reviews only on
    demand** (since 2026-11-25) in all nine repos: the six code repos plus
    polykybd-docs, polykybd-claude and polykybd-telemetry-data. Ask for it with a
    `/jbot` comment on the PR (the owner or a collaborator), or run "J-Bot Code Review"
    in the Actions tab with the PR number. It runs as the `review` job of
    `.github/workflows/jbot-review.yml`, the same file in all nine repos: change one,
    copy it to the others. GitHub runs a `/jbot` comment with the workflow file from
    the default branch, so a change to that file is tested before its merge by a manual
    run on the PR's branch. Since 2026-12-28 (polykybd-claude#138) it uses Grok
    (`cursor/grok-4.7-medium`) through the Cursor CLI and the maintainer's X
    Subscription. The key is in the `CURSOR_API_KEY` secret of each repo. It is a
    personal key from grok.com/dashboard/api-keys with the permission "Sign in to the
    Grok Build CLI and SDK", and it expires after at most 1 year. A
    `JBOT_REVIEW_MODEL` repository variable switches the model without an edit:
    `codex/default` uses the ChatGPT login in `CODEX_AUTH_JSON`, a `google/...` model
    uses `GEMINI_API_KEY`. The review footer names the model.
    ⚠️ **"The agent twice ended its turn without attempting the task" with
    `last-message=29 chars` in the job log is a plan error, not a size problem.** The
    29 characters match the CLI's fixed text "Upgrade your plan to continue".
    `cursor/grok-4.7-high` failed this way in 14 s and `-medium` worked (runs
    52378193115 and 52378580691): the Plus plan allows medium effort only.
    ⚠️ **"Workspace Trust Required"** means that the workflow step "Trust the checkout
    for the Cursor CLI" is missing, or that the CLI has moved its marker file (run
    52377583945).
    ⚠️ The same step deletes the agent files (`CLAUDE.md`, `AGENTS.md`, `.claude/`,
    `.cursor/`, `.codex/`, `.grok/`, `.agents/`, `.mcp.json`) from the runner's checkout,
    because a trusted CLI would follow the PR's own version of them.
    So J-Bot sees a change to those files in the diff only. Decline a finding that says
    such a file is missing.
    It refuses fork PRs (a first step checks the PR head) and skips merged PRs. A push
    no longer starts it. A clean review says "Good to go
    from jbot-review" with "No new findings"; the review body names the commit it
    read. Verify its findings like any other bot's.
    ⚠️ A red `review` check is a J-Bot error, not a finding: read the job log. On
    2026-11-19 it failed first because Google had retired `gemini-2.5-flash`, then
    because six PRs at once used up the free tier (20 requests a day; one review
    uses 3 or 4). The check is not required, so it does not block a merge.
    The next three notes are about Codex, which now runs only when
    `JBOT_REVIEW_MODEL` selects it.
    ⚠️ **A green `review` check can still mean no review** (ctnd #194, 2026-12-01, run
    46749398806). The Codex usage limit was reached during the run: every review pass
    failed with "You've hit your usage limit", the job reported "0 finding(s)" and
    ended green, and nothing was posted on the PR. After a `/jbot`, check that a
    J-Bot review or comment for the PR's head exists before counting it as reviewed.
    ⚠️ **About 12 Codex reviews in 30 minutes used up the window** (2026-11-23, 21:18
    UTC). The job log then says "usageLimitExceeded ... try again at <time>", and the
    `review` check is red until that time. Ask for one PR at a time. Comment once per PR with the job id, and merge
    when every other check, HIL included, is green and J-Bot reviewed the PR's code
    before the limit.
    ⚠️ **An expired Codex login fails every run in about 5 s** (ctnd #199, 2026-12-04,
    run 47350303291). The log says "Your access token could not be refreshed because
    your refresh token was already used. Please log out and sign in again", the
    `review` check is red with "0 finding(s)", and the Gemini fallback does not run
    ("CODEX_API_KEY or OPENAI_API_KEY is not set"). A new `/jbot` fails the same way.
    The workflow reads the login from the `CODEX_AUTH_JSON` secret on each run, so a
    local `codex login` alone changes nothing. Tell the owner to sign in again and put
    the new `~/.codex/auth.json` into that secret. Use the other reviewers until then.
    ⚠️ A /jbot run cancelled within seconds was cancelled by another comment's run
    (fixed by the concurrency suffix); start it again from the Actions tab
    (workflow_dispatch with the PR number).
    ⚠️ **When you edit `jbot-review.yml`:** GitHub evaluates the `concurrency:` group
    before the job's `if:`. So a comment run that the `if:` skips still joins the group
    and can cancel a running review (ctnd#171, run 45773111368). An empty string `''` is
    false in an expression: `(cond) && '' || '-other'` always gives `-other`. Write
    `!(cond) && '-other' || ''`.
    ⚠️ **A re-run cannot pick up a changed `jbot-review.yml`.** The workflow runs on
    `pull_request`, so it reads the file from the PR's merge commit, and a job
    re-run reuses that commit. After the workflow changes on the default branch,
    merge the default branch into each PR and push. On 2026-11-23 six re-runs after
    the Codex switch still called Gemini and failed with "prepayment credits are
    depleted"; a merge of #471 into each branch fixed it.
    ⚠️ **In qmk_firmware the guideline pass reads `.github/copilot-instructions.md`**,
    which is upstream QMK's checklist. Before qmk_firmware#472 added a PolyKybd
    section to its top, J-Bot reported "targets the wrong branch, retarget to
    `develop`" as P1 or P2 on four refactor PRs (#466, #468–#470). Decline that
    finding with the evidence if it comes back.
    ⚠️ The action and checkout are pinned to commit SHAs, but the action runs the
    image `ghcr.io/pgup-ai/jbot-review:latest`, which is not pinned.
    ⚠️ A push with no new findings gets no new J-Bot review. When J-Bot has already
    reviewed the PR, a clean re-run only adds a reaction, so the newest commit shows
    no J-Bot review. That is not a skip. The `review` job log says "Review complete:
    0 main + 0 lens + 0 compliance finding(s)" and "No new findings on a re-run;
    skipping the review comment (reacting instead)" (wincompose#36, 2026-11-21).
    ⚠️ **J-Bot cannot review a diff with a very long line** ("one diff line in
    `lang_lut.json` exceeds the assembled prompt budget", red `review` check). A
    generated data file has one entry per line, so that a diff shows only the changed
    entries. The file was one line of about 720,000 characters, and host#1342 and #1345
    were merged without a review for that reason (2026-12-23).
  - ⚠️ **On a busy day every free quota runs out, and each bot says so in its
    own way.** On 2026-11-05 seven host PRs in four hours hit all of them:
    Revix posted a review with a "free quota reached" badge (it resumes at
    00:00 UTC); Sourcery answered "you've used your own review budget of 250,000
    diff characters for the last 7 days", and refused PolyKybdHost#573 as "too
    large" at 10,294 changed lines, though its message names 20,000 as the
    limit; Qodo answered "reviews are paused" (billing). A host PR that
    regenerates the 19 `.po` catalogs is that large, almost all of it shifted
    line references. With the others out, CodeRabbit asked by hand is the only
    reviewer, at one review per hour: ask for one PR at a time, the most
    important first, and keep the rest queued.
  - ⚠️ **CodeRabbit gives ONE included review per hour, and a push mid-review
    ABORTS it.** Every summary says *"1 included review per hour; 0 remain after
    this review"*. ⚠️ **A request over the limit is REFUSED, not queued**: three
    `@coderabbitai review` requests posted together (host#327, host#328, qmk#370,
    2026-10-09) each came back *"⚠️ Action not completed — Review rate limited"*, all
    naming the same *"next review in 18 minutes"*, so the hour is shared across the
    repos. Nothing re-runs a refused request. Re-send it after the hour, one PR per
    hour, the PR that merges first first. A push
    while a review is running ends it with *"⚠️ Action not completed — Head commit
    changed"*: no findings, no error, and nothing re-runs it. Push a fix after the
    review lands, or send a fresh `@coderabbitai review` right after the push
    (qmk#319, 2026-09-30).
  - ⚠️ **The other bots have their own quotas, and on 2026-11-04 every one of them
    ran out in one session.** Each posts a review or comment that looks like a
    review, so read it:
    - **Greptile:** a monthly "flex usage" limit for the organization. Over it, it
      posts a COMMENTED review *"This review was skipped because it would exceed your
      organization's monthly flex usage limit"* (docs#147). Its `Greptile Review`
      check stays green.
      Greptile reviews only the PolyKybd (hardware) repo. In every other repo, do not
      wait for a Greptile review or ask for one.
    - **Revix:** a few free reviews per day for the organization, reset at
      00:00 UTC. Over it, the review body is a *"free-quota-reached"* badge
      (host#535).
    - **Sourcery:** a budget of 250,000 diff characters per 7 days. Over it, it
      comments *"you've used your own review budget"* with the wait time, and its
      check is `skipped` (docs#145 to #149). A later push can still get a real
      Sourcery review once the budget frees (docs#149 was approved at 15:10). A second
      limit is monthly: *"You've used all 10,000 of your free open source reviewed
      lines for this month … or wait until 1 January"* (qmk#590, qmk#591, 2026-12-25).
      Waiting for a day does not help then; ask Revix and J-Bot.
    - **Qodo:** *"reviews are paused because the subscription is no longer active"*
      on every PR. It reviews nothing.
    When they are out, CodeRabbit's one review per hour is the only one left, for all
    repos together. Spend it on the PR that has no other review, and set a reminder
    for the next hour instead of asking again at once.
    ⚠️ **Since 2026-11-25 (maintainer's rule): CodeRabbit and Sourcery first; when
    they cannot review a PR, ask Revix by hand** with `@revix-ai-review review`
    **and J-Bot with a `/jbot` comment**. "Cannot review" means
    CodeRabbit refused the request as rate limited or skipped it, Sourcery answered
    "you've used your own review budget" or "too large", and Greptile and Qodo are
    over their limits or paused. On PolyKybdHost#875 Sourcery was out of budget and Revix
    was asked by hand.
    ⚠️ Sourcery posts its budget notice as a comment seconds after the PR opens. When
    it is there, post `@coderabbitai review`, `@revix-ai-review review` and `/jbot` in
    the same turn. On qmk#502 (2026-12-06) only CodeRabbit was asked, and the user had
    to ask for the other two before the merge.
  - ⚠️ **By 2026-10-08 CodeRabbit auto-review was OFF on all four repos, not only
    `polykybd-docs`.** On qmk#359, host#322 and ctnd#110 it posted *"Review skipped
    — Auto reviews are disabled on this repository"*, and it said the same again on
    every later push. Nothing was reviewed until `@coderabbitai review` was posted
    by hand, once per push that should be read. So **ask for it right after opening
    a PR and after each push that matters**, and treat a PR with no request as
    unreviewed by CodeRabbit, whatever its status rows say. The setting lives in
    the CodeRabbit org UI ("Configuration used: Organization UI"), not in the repo.
  - ⚠️ **`@coderabbitai review` in the PR BODY does nothing; it must be a
    COMMENT.** host#340 (2026-10-09) was opened with the request as the last line
    of its body: CodeRabbit answered *"Review skipped — Auto reviews are
    disabled"* 11 s later, and the review started only when the same text was
    posted as a comment 17 s after that. A body line reads as a request and is
    not one, so post the comment right after `create_pull_request`.
  **The full field guide — which bot goes quiet in which disguise, the sticky
  walkthrough, the Merge Risk sha, the false `✅ Addressed in <sha>` attribution,
  the quota shapes and the rate-limit arithmetic — is the `triage-pr-review`
  skill** in `polykybd-claude`. Load it when you are actually triaging a PR;
  it is ~51 KB that does not belong in every session's context.

- ⚠️ **A review pinned to a MERGE COMMIT reviews the BASE, not your diff — and the
  `commit_id`-vs-head check above does NOT catch it.** That check finds a review of
  an older version of *this branch*; this is a review of somebody else's code that
  reached the branch through a `Merge remote-tracking branch 'origin/main'`. On
  host#248 (2026-09-22) Greptile's header read *"should not merge until
  recovery-copy naming prevents one preserved corrupt settings file from
  overwriting another"* at confidence 4/5, last-reviewed commit `ec2710fc` — a merge
  commit — while `polyhost/settings.py` was **not among the PR's changed files at
  all**. The finding was real code and a real (if narrow) bug; it simply belonged to
  `main` rather than to the PR it was blocking. **Read `pull_request_read`
  `get_files` before acting on a finding**, not the sha alone: a severity label on a
  file your branch never touched is an argument about a different PR.

- ⚠️ **An image is INVISIBLE to the reviewers, so *"that asset is not present in the
  repository"* on a `.png` is structurally false — every time.** CodeRabbit names the
  filter outright in its own comment (`⛔ Files ignored due to path filters (1) …
  is excluded by `!**/*.png``), and Sourcery behaves the same way: on docs#79
  (2026-09-14) it raised the missing-asset finding against
  `tray-menu-forwarder.png` while the commit adding it, `Bin 0 -> 15878 bytes`, sat
  in the same PR and the build emitted its WebP. The reviewer sees a markdown
  reference and no file, and reports the only thing that shape can mean. **Reply
  with the adding commit and that path-filter line**; never "fix" it by re-adding an
  image that is already there.
- **A reviewer's CONCLUSION can be sound while its EVIDENCE is invented — and the
  evidence is worth correcting separately.** The existing rule above says verify and
  decline the false ones. The 2026-08-23 round on PolyKybd#35 sharpened it: **3 of 4
  findings had a defensible conclusion resting on a claim that was simply not true of
  the repo.** (1) *"the netlist shows LED1 uses `WS2812B-Mini`/`C527089`"* — real
  identifiers, read out of a **2024 generated netlist** describing a design two board
  revisions old. (2) *"a later BOM exporter reading `MPN` will produce a wrong
  manufacturer id"* — there **is no `MPN` column** in the BOMs that repo generates; the
  exporter reads `Value`, which was already correct. (3) *"omits the standard footprint
  header"* — it had been added two commits earlier. Only the fourth (an exposed pad
  drawn 5× too tall) was right as stated, and that one was genuinely valuable.
  - **Take the conclusion when it stands on its own merits** — the stale-netlist finding
    led to a real improvement (a library footprint should not restate what the schematic
    instantiates) even though its evidence was junk. Say so explicitly: *"fixed, but for
    a different reason"*.
  - ⚠️ **Reply with the counter-evidence anyway, because CodeRabbit stores a learning
    from the thread.** It did: after being shown the 2024 timestamps and the BOM
    history it recorded *"`*.kicad_sch` files are the authoritative current schematic
    sources… do not use `poly_kb.net`, `poly_kb.xml`… these artifacts are stale"*. That
    is a durable repo-wide fix bought with one reply. Declining silently buys nothing.
  - ⚠️ **The mirror case: a finding can be right about the code and STILL wrong to
    fix, when the code's contract is parity with something else.** Greptile's #200
    finding was correct in every particular — `oled_preview.Renderer.bbox()`
    measures a substituted `'!'` for a missing glyph in a `HINT_SMALL` run while
    `draw()` skips it. Applying the one-line fix would have been wrong anyway: that
    asymmetry is the FIRMWARE's (`kdisp_gfx_text_bbox_in` substitutes with no
    `small` guard; `kdisp_write_gfx_char_half` returns 0), and the module exists to
    mirror the C, not to be internally consistent. "Verify the finding" is not
    enough here — the finding verified fine; what needed checking was whether the
    **remedy** violated a contract the reviewer could not see.
    - **The response that leaves something behind is to pin BOTH halves as a
      test**, with the reasoning in the docstring, so the next reader (or the next
      bot) does not re-raise it — and to say on the thread where the real fix
      belongs. Declining without that just resets the clock.
    - ✅ **And that is what closed it: the real fix landed upstream (qmk#252,
      2026-09-01), so the pin has been INVERTED here.** `Renderer.bbox()` now skips
      an unresolvable glyph in a `HINT_SMALL` run instead of substituting `'!'`,
      matching `kdisp_gfx_text_bbox_in`; the test that pinned the old behaviour is
      `test_small_skips_a_missing_glyph_instead_of_substituting_bang`, ported from
      the C's own new case. **The lesson is unchanged and this is its payoff** —
      declining a correct finding on parity grounds only holds while somebody
      carries it to the end the contract points at. ⚠️ It also means a parity pin
      is a LIABILITY the moment the other side moves: nothing here would have
      failed, so the divergence would simply have flipped direction in silence.
      When you pin one, name the upstream change that would invalidate it.

- **When two reviewers disagree about the same code, WRITE THE TEST — it
  adjudicates, and it is faster than arguing.** On PR #154 (2026-08-07) Sourcery
  asked for a regression test on a parser input shape while CodeRabbit claimed
  that shape silently returned an empty result. Writing the test settled it in
  seconds: CodeRabbit was right, and the docstring had been advertising a shape
  the code dropped. The general form is worth internalising — a "testing
  suggestion" from one reviewer is often the cheapest way to check a
  *correctness* claim from another, and unlike a code-reading argument it leaves
  a permanent guard behind. It also inverts nicely: a test that passes
  immediately is evidence the finding was wrong, which is exactly the evidence
  to paste in the reply.

- **A guard that ENUMERATES its siblings will go stale — delete it rather than
  add the missing term, and distrust a test that documents the workaround.**
  `find_matching_entry` (`handler/common.py`) split the window title only
  `if title and (has_starts_with or has_ends_with)`, while the *third* word-based
  matcher below it, `has_contains`, was never added to that list. So
  `titles-contains` could not match unless the entry happened to declare a
  sibling key it did not need — and the shipped browser entry's Miro / web-Outlook
  / Jira overlays, which route purely on `titles-contains`, **had never once
  rendered** since they were added (#156, 2026-08-11). Two things to carry over:
  - **The fix is to drop the gate** (`words = title.split() if title else []`),
    not to add `or has_contains`. Every branch under it already checks its own
    `has_*` flag, so the gate's only job was to restate them and stay in sync —
    exactly what it failed at, and one more term re-arms the same trap for
    whoever adds a fourth matcher.
  - ⚠️ **The test suite was green throughout, because the test encoded the
    workaround as the contract**: it built its fixture as
    `entry(sw={"x": {}}, contains={...})` with the comment *"has both starts_with
    and contains so the title is split into words"*. That dummy `titles-startswith`
    is the only reason it passed. A fixture carrying an unexplained extra key to
    make the feature under test work is a **bug report**, not setup — chase it.
- **Sourcery's `dangerous-subprocess-use-audit` (opengrep) fires on ANY
  non-literal argv and will hold the check red forever — resolve it with a
  `# nosemgrep` marker plus a written audit, not by contorting the code.** It is
  an *audit* rule: it asks a human to confirm where the argv came from, which is
  the whole remedy. A `subprocess.run(list, ...)` with the default
  `shell=False` has no shell to inject through, and the rule's suggested
  `shlex.quote` escapes for a **shell string** — applied to an argv element it
  just corrupts the value. ⚠️ **The marker only applies to the line IMMEDIATELY
  following it**, so putting it at the top of an explanatory comment block (where
  it reads best) silently does nothing and the check stays red — cost an extra
  push on #154. Record the reasoning above the block, the marker directly above
  the call. Leaving the check red instead is the worse option: an always-red
  check is one people learn to scroll past, and the next real finding rides in
  behind it.


- ⚠️ **After changing a function SIGNATURE, grep THIS FILE for other prose
  references to it — nothing in CI reads Markdown, so a stale API example ships
  silently.** `CLAUDE.md` narrates dozens of APIs across sections that have no
  reason to be open when you edit one, and an example that no longer compiles is
  worse than no example: it reads as authoritative and the next session copies it.
  Changing `kdisp_set_gfx_scanline(bool)` to `(bool, uint8_t)` updated the section
  being edited and left the one-arg form in two *other* notes — the `kdisp_plot_ink`
  account of the EDEN dimming bug and the Eden-screensaver section (#267,
  2026-09-02). Every build was green under `-Werror` precisely because the **code**
  call sites were all correct. The check is one command, before you push:
  ```bash
  grep -n "kdisp_set_gfx_scanline" CLAUDE.md    # …and any other renamed symbol
  ```
  - **It was caught by Greptile, and that is the pattern rather than the luck.**
    A cross-file consistency claim in prose is what an LLM reviewer is genuinely
    better at than every other check here — cppcheck cannot read the file, the
    compiler cannot see it, and the author is the one person guaranteed not to
    re-read the sections they did not open. The same reviewer caught a note
    contradicting one two paragraphs above it earlier (`polykybd-claude/docs/repos/PolyKybdHost.md`).
    So when a reviewer raises a *documentation* inconsistency, verify it like any
    other finding — but expect it to be right more often than its severity label
    suggests.
  - ⚠️ Applies to a **renamed or re-typed** symbol just as much as a new argument,
    and to the sibling repos' `CLAUDE.md` files when the symbol is one they mirror
    (`iso_lang_country.py`, `noto-fonts.yaml`, the font-pack render manifests).


- **Sourcery's `dangerous-subprocess-use-audit` is a BLOCKING check here too, and it
  wants a marker plus a written audit, not contorted code.** It fires on any
  `subprocess.run(cmd, …)` whose argv is a variable, even a literal list chosen three
  lines above. The firmware repo's Python (`dev/tools/`, `dev/tools/hil_probes/`) hits it the
  same way the host does. Put `# nosemgrep:
  python.lang.security.audit.dangerous-subprocess-use-audit` on the line
  **immediately before** the call, with the audit (where `cmd` comes from, no shell)
  above the marker. A marker placed atop the comment block does nothing. On #341
  (2026-10-07, `usb_reset_race.py:92`) this cleared the failed check in one push:
  Sourcery marked the thread addressed and approved the PR.


## A platform run that is missing

Maintainer's rule, 2026-12-23. The macOS runners are often not available for a long time,
and a host PR then waits with every other check green.

- A **missing** run on one platform (queued, cancelled with 0 steps, or still running) does
  not block a merge.
- A **failed** run blocks the merge, on every platform.
- The platform the change is mainly about must be green, plus one other platform. A change
  to the Windows layout install needs the Windows run, a change to a macOS input path needs
  the macOS run.
- A change to `tools/`, tests or docs only is about no platform: any two green platforms
  are enough while the third run is **missing**. Merge then and do not wait for macOS. A
  macOS run that failed still blocks the merge. On host#1349, a change to one test file,
  the maintainer had to ask "do we really need macos for that?".
- After the last merge of a series, read the result of the missing platform on the default
  branch. Report a failure there and fix it.

## A push cancels CI

Maintainer's rule, 2026-12-17. Each push to a PR branch starts a new CI run and
cancels the run in progress on the previous head. On PolyKybdHost#1181 four pushes in
two hours (review fixes, then three merges of `main` made only to clear a
`_version.py` conflict) cancelled the macOS and Ubuntu unit suites each time, so no
head got a full result.

- Before a push, check the running runs on the PR head
  (`gh api "repos/<o>/<r>/actions/runs?head_sha=<sha>"`). Do not push while a run
  whose result is still needed is running: the first full run on new code, a HIL run,
  the macOS job (it can wait a long time for a runner), or a run that shows whether a
  fix works. Hold the commit locally and push when the run has finished.
- A push may cancel a run whose result no longer matters, for example a run on code
  that a pending fix already replaces.
- ⚠️ A `check_suite.completed` notice does not mean the jobs have finished: it can
  arrive while they are still queued. Read every job
  (`gh api repos/<o>/<r>/commits/<sha>/check-runs --jq '.check_runs[]|.name+" "+.status+" "+(.conclusion//"-")'`)
  and count a job only at `completed` with a conclusion. On PolyKybdHost#1218
  (2026-12-19) a push on such a notice cancelled all three unit suites, and the
  notice for the next head came while its jobs were queued too.
- Push the review fixes of one round together, not one push per finding.
- ⚠️ A merge conflict also stops CI: GitHub starts no `pull_request` workflow for a PR
  that conflicts with its base, so a head with a conflict gets no unit suites at all
  (CodeRabbit on polykybd-claude#87). Merge the base branch only when it conflicts,
  not after every base commit, and put the merge in the same push as the next batch
  of fixes. On PolyKybdHost a PR that changes `__protocol__` conflicted with every
  automatic version increase on `main` until PolyKybdHost#1340, because `__patch__` was on
  the line above. A comment line now separates the two numbers.

## A correction's claim is wider than its behaviour

Added 2026-11-08 from the release-gate session. The CLAUDE.md bullet is *Verify your
own correction as hard as the original finding*.

Four of the eight acted-on findings answered text a previous round of the same session
had just written, not the original change. In each case the code or the fix was right
and the sentence describing it was wider than what it did:

| what a round claimed | what it actually did |
|---|---|
| "a refusal changes nothing" | the release was already public when the gate ran, so the refusal left a public assetless release behind |
| "leaves every updater's view at once" | an offer already made survives until the next *successful* check (`_pending_release` is cleared only by `_host_no_update()`) |
| "merge the bump, no further intervention" | the tag still pointed at the pre-bump commit, so it had to be moved |
| "nothing to withdraw on a tag push" | a force-pushed tag can already have a release on it |

All four came from **host#349 and host#354**, two each, both from Greptile. ⚠️ **The
5/0/4/2 distribution below counts ALL 11 bot findings, not these four** — qmk#376's five
were about force-pushing release tags and a failed `sed` read, none of them about a
correction. An earlier version of this paragraph used the 11-finding spread to describe
the four, and said "three of the four PRs"; it was wrong twice over.

Two things follow. A round that fixes a documentation defect is the round most likely
to introduce the next one, so re-read the replacement sentence against the behaviour
before pushing it. And the rate does not decay with rounds: polykybd-claude#22, the PR
that recorded this note, drew 8 findings on its first commit, 3 on the commit that fixed
those, and 7 on the commit that fixed THOSE — six, two and six of them respectively
defects in its own corrections. Three successive versions of one five-line shell block
were each wrong in a different way.

To re-derive the count, read the inline threads, not a session summary. ⚠️
**Filter to bot-authored THREAD ROOTS.** `pulls/<n>/comments` returns your own replies in
the same list, so the unfiltered length is roughly double the number of findings — the
first draft of this section shipped that query and reported 22:

```bash
(
  set -o pipefail
  for r in thpoll83/qmk_firmware:376 thpoll83/qmk_firmware:377 \
           thpoll83/PolyKybdHost:349 thpoll83/PolyKybdHost:354; do
    repo=${r%:*}; pr=${r#*:}; printf '%s#%s: ' "$repo" "$pr"
    gh api "repos/$repo/pulls/$pr/comments" --paginate --slurp \
      | jq '[.[][] | select(.in_reply_to_id == null)
                   | select(.user.login | endswith("[bot]"))] | length' \
      || { echo "FAILED for $repo#$pr" >&2; exit 1; }
  done
)
```

⚠️ **`--paginate` without `--slurp` runs the `--jq` once PER PAGE**, so a PR with more
than one page of comments prints several numbers on one line under a single label, and
each is a partial count. `--slurp` wraps the pages into an array of arrays, which is why
the filter starts `.[][]`; it cannot be combined with `gh`'s own `--jq`, so the pages go
through a separate `jq`.

⚠️ **`pipefail` plus `break` is NOT enough to make a failure visible, and the subshell
is what fixes it.** A `for` loop exits with the status of the last command it ran, and
that is the `break` itself, so the loop returned **0** after printing `FAILED` — measured.
A caller that reads the exit status accepts a partial total as complete. `exit 1` inside
the `( ... )` reports it; the subshell is there so running the block interactively does
not close your shell. An earlier version of this section used `break` and was presented
as verified based only on the success path.

That gives 11: qmk#376 5, host#349 4, host#354 2, qmk#377 0 (verified 2026-11-08). The
retro's first draft said nine, with five about corrections. Neither number came from
this query.

### A default stated from memory

Before writing that a setting is "off by default", "opt-in" or "on by default", read
its value in the code (`DEFAULT_SETTINGS` in `polyhost/settings.py` for the host). The
HOST-11 entry in `SECURITY_AUDIT.md` said the online location lookup was "Off by default";
`brightness_allow_online_location_lookup` is `True`, so every host with default settings
sent the plain-HTTP request. CodeRabbit repeated "online lookup remains opt-in" in its
security summary on PolyKybdHost#1275, and the claim was corrected only in the session
retro (2026-12-22, polykybd-ctnd#234).

## The full rules, moved from CLAUDE.md on 2026-11-12

`CLAUDE.md` keeps a one-line version of each rule below and links here.

### Code review

- ⚠️ **Review traffic belongs on the PR, not in the chat** (maintainer's rule,
  2026-10-14: bot events filled the conversation with review text). Handle a
  bot finding, CI result, rate-limit notice or echo of your own reply on the PR, and
  tell the user nothing, or one line. Report only what needs them or ends the round:
  a finding you declined (one line, with why), a blocker, and the end state (merged,
  ready, or red with its cause). Never restate findings, replies or check lists that
  are already on the PR.
- **Ignore CodeRabbit's "Docstring Coverage 80%" check.** It is a CodeRabbit default,
  not project policy, and it does not block. Document new code where it helps a reader.
- **Verify every AI reviewer finding against the code before acting on it.** Several
  arrive confidently wrong, some refuted by their own evidence, and a sound conclusion
  can rest on invented evidence. Fix the true ones. Decline the false ones with the
  counter-evidence on the thread, because CodeRabbit stores a repo learning from it.
- ⚠️ **Name the check you ran, not a stronger one.** "Read the code", "ran the test"
  and "measured on the rig" are different claims. On 2026-10-12 one session said
  "checked by hand" after a code read (qmk#380), "the keymap is correct without a
  reset" when the keycodes had shifted, and called a DOOM job "hung" at 35 min and
  cancelled it. 35 min is that job's normal time. Before calling a job stuck, look up
  its normal duration in the job history.
- ⚠️ **Verify your own correction as hard as the original finding. The fix is usually
  sound while its CLAIM is wider than its behaviour.** On the release-gate work, four of
  the eight acted-on findings answered text an earlier round had just corrected rather
  than the original change: "a refusal changes nothing" when the release was already
  public, "merge the bump, no further intervention" when the tag still had to be moved.
  ⚠️ **Re-derive any tally from the API before you
  write it into a note** — the retro that produced this bullet got the count wrong
  twice from its own narration. The four claims, and the query:
  [`docs/review-conventions.md`](review-conventions.md) → *A correction's claim is
  wider than its behaviour*.
- ⚠️ **CodeRabbit auto-review is OFF in all PolyKybd repos** (org setting, 2026-10-08).
  Ask with `@coderabbitai review` posted as a COMMENT. The same line in the PR body does
  nothing.
- ⚠️ **A push cancels CodeRabbit's running review** ("Pull request base or head
  changed"), and it does not resume. Re-request on the new head. When bot findings
  arrive minutes apart, fix them in one push per turn rather than one push per finding;
  ctnd#114 lost four CodeRabbit runs this way. The stop hook rejects an unpushed commit
  and uncommitted changes at the end of a turn, so to hold a fix across turns until the
  review finishes, keep it uncommitted, `git stash push -u -m <why> -- <every file of
  the fix>` it (`-u` takes new files too) and pop it then (qmk#407, 2026-10-30). A
  stash holds only uncommitted changes: a fix already committed cannot wait this way.
  It can wait inside the same turn: poll every 15 s until CodeRabbit's "Review
  finished" reply is posted, then push (host#1156, 2026-12-16: about 4 minutes). The
  check run reading `completed` is not enough: it turns green before the review is
  posted (*The CodeRabbit check turns green BEFORE its review is posted*, above). Wait
  at most about 30 minutes, the same bound as a stalled Revix review. CodeRabbit
  refuses by editing its summary comment to "Review limit reached" or by posting a
  quota-refusal review object, and then sends no "Review finished" reply. On a
  refusal, a skip or the 30 minutes passing, push the fix (pop and commit a stash
  first), then ask the next reviewer in the review order.
- ⚠️ **A green board is NOT evidence anyone reviewed your code.** A quota refusal is a
  review object carrying the head sha, and a clean CodeRabbit pass creates no review
  object at all. Check `get_reviews` and the summary comment's `📥 Commits` range.
  Greptile and Sourcery are out of credit on some repos and still post convincing
  summaries.
- ⚠️ **A green CodeQL check is not "no findings".** On a host PR that adds or changes
  Python, read the review comments for `github-advanced-security[bot]` before merging.
  host#719 merged on a green `CodeQL` and `Analyze Python`, and three findings arrived
  as review comments a minute later (fixed in #721, 2026-11-07). Detail:
  `triage-pr-review`. To read the findings of a red CodeQL check, use
  `gh api repos/<o>/<r>/check-runs/<check_run_id>/annotations`: the code-scanning
  alerts API answers 403 in a web session (#1128, 2026-12-11).
- ⚠️ **Raise a new LIMIT with the maintainer before writing it into code or docs**
  (maintainer's rule, 2026-10-09): a cap, bound, ceiling or size. An unmeasured 48-icon (#240)
  cap per app cut Kate's F1, F2 and Find in Files, and two replacements guessed on the
  spot (512, then 1440) repeated the mistake. Say the number, what it counts and what it
  is measured against, then wait. Prefer a value the system already defines (firmware
  `NUM_OVERLAY_SLOTS` = host `OVERLAY_POOL_CAPACITY` = 600).
- ⚠️ **After changing a function signature or renaming a symbol, grep the CLAUDE.md
  files and docs for prose references to it.** Nothing in CI reads Markdown, so a stale
  API example ships and reads as authoritative.
- **Sourcery's `dangerous-subprocess-use-audit` wants `# nosemgrep` plus a written
  audit, not contorted code.** The marker applies only to the line immediately after
  it, so it goes directly above the call, with the reasoning above the marker.
- **Security-scanner findings:** verify each one with the `verify-security-finding`
  skill, and record the disposition in `polykybd-ctnd/docs/SECURITY_AUDIT.md` even when
  nothing changes. A dismissal with no record gets re-raised in full by the next scan.
  In qmk, a finding on an inherited upstream file is a prompt to audit the files we own;
  `polykybd-claude/docs/repos/qmk_firmware.md` has the checks.

The detailed guide (which bot stops reviewing and how that looks, merge-commit reviews,
parity pins, worked examples): [`docs/review-conventions.md`](review-conventions.md)
and the `triage-pr-review` skill.
