# What costs context

Every attached repo's `CLAUDE.md` loads in full at session start, and an `@path` import
loads too. A linked doc, a path-scoped rule and a skill cost nothing until used. So the
repo `CLAUDE.md` files are pointers, and `polykybd-claude/CLAUDE.md` keeps one line per
rule. Shrinking a rules file: the `prune-claude-md` skill.

## Where shared content can live

⚠️ **A shared `CLAUDE-SHARED.md` imported by both repos would NOT reduce context.**
Claude Code's memory docs say it twice: *"imported files still load and enter the
context window at launch"*, and *"Splitting into `@path` imports helps organization
but doesn't reduce context, since imported files load at launch."* The same is true
of a `.claude/rules/` file with no `paths:` frontmatter. So single-sourcing the text
fixes **drift** and buys nothing in tokens — worth knowing before the idea is
proposed again, because it is an obvious-looking saving that is not one.

- **The prize is small in any case — measured 2026-09-10.** Across the three
  sections headed *"(all PolyKybd repos)"*, only **2,975 B** is byte-identical
  between `qmk_firmware` and `PolyKybdHost`: the docstring-coverage rule, the
  verify-an-AI-finding rule and the green-board rule. Everything else under those
  headings has diverged into genuinely repo-specific material (qmk's
  inherited-upstream scanner note means nothing in the host repo; the host's
  Sourcery `nosemgrep` note means nothing in the firmware), and the two branching
  rules are the same rules written twice in different words.
- ⚠️ **A shared file also has nowhere safe to live.** It must sit inside a repo to
  be version-controlled, and then a session that attached only the OTHER repo cannot
  resolve it — the same silent absence that left `mutation-test-suite` unreachable
  from host-only sessions and the five `keyboards/**/.claude/skills/` skills
  invisible. The docs add a second silent failure: an import resolving outside the
  working directory raises a one-time approval dialog, and *"If you decline, the
  imports stay disabled and the dialog doesn't appear again."*
- ✅ **What DOES reduce context**, in increasing order of saving: a `docs/*.md` file
  read on demand; a **path-scoped rule** (`.claude/rules/*.md` with `paths:`
  frontmatter), which loads only when Claude reads a matching file; and a **skill**,
  which costs nothing at all until it is invoked. The docs are explicit — *"If an
  entry is a multi-step procedure or only matters for one part of the codebase, move
  it to a skill or a path-scoped rule instead."* **Path-scoped rules now exist** (qmk 7, host 6, ctnd 3, PolyKybd 1, as of
  2026-10-10), and they are the home for anything that only matters while
  editing one directory.
- **Block-level HTML comments are STRIPPED before injection**, so `<!-- … -->` in a
  CLAUDE.md costs nothing — usable for maintainer notes, or as machine-readable
  fences round a block that is meant to stay identical across repos.
- ⚠️ **Both files are still past the documented target of "under 200 lines", and
  that is the standing argument for EXTRACTION over adding.** Measured 2026-09-10,
  before and after a deliberate pass: qmk **6,178 -> 2,296 lines (485 -> 176 KB)**,
  host **3,198 -> 1,623 (266 -> 136 KB)**. Nothing was deleted — eighteen subsystems
  moved WHOLE into `docs/` (host) or `keyboards/polykybd/*.md` (firmware), plus the
  reviewer forensics into the `triage-pr-review` skill, each leaving a pointer that
  carries only the rules binding code outside its own file. The notes are
  measurements nobody can re-derive, so the trade is size against re-derivability;
  extraction settles it without giving anything up. `/doctor` proposes trims, and
  `claudeMdExcludes` skips a file wholesale if one is ever in the way.
- ⚠️ **A move RE-BASES every relative path in the moved text, and a LINK is the half
  that breaks silently.** Same hardcoded-`../`-depth trap the five relocated skills
  hit, except prose is worse than a script: nothing runs it, so nothing fails.
  Measured this pass — moving the font-pack notes from the repo root to
  `keyboards/polykybd/` turned `](../../../AdafruitGFX/CLAUDE.md)` into a link at
  `keyboards/AdafruitGFX/`. Check the files you touched, never the tree (an upstream
  fork has thousands of `.md`):
  ```bash
  python3 - <<'EOF'
  import pathlib, re
  for f in list(pathlib.Path("keyboards/polykybd").glob("*.md")) + [pathlib.Path("CLAUDE.md")]:
      for m in re.finditer(r'\]\(([^)#][^)]*)\)', f.read_text()):
          t = m.group(1)
          if not t.startswith(("http", "#")) and not (f.parent / t).exists():
              print(f, "->", t, "=>", (f.parent / t).resolve())
  EOF
  ```
  ⚠️ A path into a **sibling repo** resolves outside the checkout and always reports
  missing in a session that did not attach it — read the RESOLVED path, not the
  exists() bit.



## The repo rules moved here (2026-11-12)

Every session attaches all repos, so every repo's `CLAUDE.md` loaded at every start,
109,349 B in total, while a session works in one to three repos. Each repo's rules moved
verbatim to `docs/repos/<repo>.md` in this repo, and the repo's `CLAUDE.md` became a
pointer that says to read that file before building, editing, reviewing or releasing.
`polykybd-claude/CLAUDE.md` went from 22,664 B to one line per rule (10,672 B), and the
full text of its web-session, branching, review and release sections was appended to
the matching doc in `docs/`. After the move, all `CLAUDE.md` files together are 13.7 KB.

The cost of the move: a session reads a repo's rules only when it follows the pointer,
and a reviewer bot that reads the repo's `CLAUDE.md` as context sees only the pointer.
