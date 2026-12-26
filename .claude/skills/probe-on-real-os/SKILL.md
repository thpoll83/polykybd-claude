---
name: probe-on-real-os
description: Answer a question about a real Windows or macOS by running a small script on a GitHub runner from a temporary branch and workflow, when the container (Linux) cannot answer it and the maintainer should not have to test it by hand. Use for "does Windows accept this layout / registry value / API call", "what does this key type on macOS 26", "does the host switch the layout on Windows 11", "dump every layout of the system", "is this a fault of ours or of the system", or before a host change that depends on how an OS behaves. Has a workflow template and a Windows helper that presses keys into another program's window. NOT for the normal host tests (host-tests.yml runs them on all three systems), NOT for the keyboard hardware (the HIL rig, debug-firmware-on-rig), and NOT for anything that needs a real user account, a UAC prompt or a sign-out.
---

# Probe a real Windows or macOS

The container is Linux. GitHub's runners are real Windows and macOS machines that are thrown
away after the job, so a script can install, remove and restart there without a risk. From 15 to
25 December 2026, 8 temporary workflows with 35 runs answered questions about keyboard layouts
this way. They found two faults of the host that no unit test showed.

Files beside this one: `probe.yml` (workflow template) and `win_typing.py` (Windows: a window in
another process, key presses, the typed text).

## 1. Before you start

- **Ask the maintainer for the temporary branch.** The session cannot delete a remote branch
  (`CLAUDE.md` → *The web session*). One yes covers one branch.
- **Write down the question and what each answer means for the change.** A probe that prints
  "OK" answers nothing when it fails.
- **Look for the answer first** in `docs/layout-findings.md` (what each system types, the tested
  builds) and `docs/investigations/cldr-keyboard/proposals/route-b-feasibility.md` (installing
  layouts).

| Runner | What it is | Note |
|---|---|---|
| `windows-2025` | Windows **Server** 2025, build 26100, x64 | not Windows 11: one layout and one Khmer key differ |
| `windows-11-arm` | Windows 11 25H2, build 26200, ARM | the only Windows 11. x64 programs run emulated |
| `macos-15`, `macos-26` | Apple chip | |
| `macos-15-intel`, `macos-26-intel` | Intel | often no machine is free: the job ends as "cancelled" after about 15 minutes |

Print the build number at the start of every probe and record it with the result
(`sys.getwindowsversion()`, `sw_vers`). GitHub updates the images.

## 2. The branch and the workflow

```bash
cd /home/user/PolyKybdHost
git worktree add -b <session-branch>-probe <dir> origin/main     # or the branch with the change
mkdir -p <dir>/tmp_probe
S=/home/user/polykybd-claude/.claude/skills/probe-on-real-os
cp $S/probe.yml <dir>/.github/workflows/tmp-probe.yml
cp $S/win_typing.py <dir>/tmp_probe/
```

- **Use `on: push` with the exact branch name.** `workflow_dispatch` works only for a workflow
  that is on the default branch.
- **No secrets and `permissions: contents: read`.** Pin the actions like the other workflows.
- Put only the machines in the matrix that the question is about.
- **Never open a PR from this branch and never merge it.** What proved useful goes into a
  normal branch as a test or a script.
- Start each commit message with `Temporary:`, so that nobody takes the branch for lost work.

## 3. The script

- **One case per machine.** Windows keeps state between cases. In one job, the first new layout
  worked and the second one failed. That looked like a property of the layouts, until each case
  ran on its own machine. The cause was `ctfmon.exe`, which reads the numbers of the installed
  layouts once (`docs/layout-findings.md`).
- **Also run the cases in another order**, and one case twice, before you name a cause.
- **Test against another program's window** when daily use does the same. The host's own process
  can see a new layout that other programs do not see. `win_typing.py` does this.
- **Do not wait a fixed time.** `foreground()` waits until the window has the focus (on
  `windows-11-arm` a "Microsoft account" window covers it first), and `typed()` waits until the
  text has not changed for 2.5 seconds.
- **Print a line per check** (`RESULT OK <what> <value>` or `RESULT FAIL <what> <value> want
  <value>`), and leave with the number of failures as the exit code.
- **Print UTF-8.** The console of the Windows runner uses cp1252. `PYTHONIOENCODING: utf-8` is in
  the template; use `encoding="utf-8"` for every file.
- **x64 Python on `windows-11-arm`** (`architecture: x64`), because PyQt5 has no ARM build. An
  x64 program sees less there than an ARM program does (it cannot load an ARM64 layout).

## 4. Run it and read it

Push, then read the run of that commit. A run takes 1 to 20 minutes.

```bash
R=repos/thpoll83/PolyKybdHost
gh api "$R/actions/runs?head_sha=$(git rev-parse HEAD)" \
  --jq '.workflow_runs[]|"\(.id) \(.name) \(.status) \(.conclusion)"'
gh api "$R/actions/runs/<run>/jobs" --jq '.jobs[]|"\(.id) \(.name) \(.conclusion)"'
gh api "$R/actions/jobs/<job>/logs" | grep -a "RESULT\|Error"
```

A push while a run is in progress does not stop it (the template has no `concurrency`), so
several versions can run beside each other. Cancel a run of your own that no longer matters:
macOS machines are few.

## 5. Record the result and clean up

1. Write the answer with the date, the runner, the build number and what was **not** tested:
   layouts in `docs/layout-findings.md`, other subjects in the doc of the subsystem.
2. Turn a fault that you found into a normal test in the host, where that is possible.
3. Copy a script that will be used again to its place on `main`, as
   `PolyKybdHost/scripts/dump_windows_layouts.py`.
4. Remove your worktree and give the maintainer the command that deletes the branch
   (`docs/branching.md` → *Giving the user commands that delete old branches*).

## Pitfalls

- **A runner is not a user's computer.** The account is an administrator without a UAC prompt,
  and there is no sign-out, no second user and no other keyboard software. Tell the maintainer
  which of these still needs a test on their PC.
- **A red run is not always a failed probe.** 8 of the 10 runs of `tmp-probe` were red. The script
  reports a difference with its exit code, so a red run can be the answer. Read the `RESULT` lines.
- **`LoadKeyboardLayout` leaves the layout loaded** until `UnloadKeyboardLayout`. The first
  version of `dump_windows_layouts.py` left about 200 layouts in the session. Before you hand a
  probe script to the maintainer, let it compare the list of loaded layouts before and after.
- **"The job was not acquired by Runner of type hosted"** is GitHub's capacity. Use the
  Apple chip runner when the question does not need Intel.
