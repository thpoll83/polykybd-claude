# Code index

The code index answers "where is X defined", "who calls X", "what does a change
to X reach" and "what is in this file" from small TSV files, so a session does
not read whole source files to find out. It covers qmk_firmware
(`keyboards/polykybd/`, `modules/polykybd/`) and PolyKybdHost (`polyhost/`,
`scripts/`, `tools/`, `tests/`).

## How to use it

```bash
P=/home/user/polykybd-claude/scripts/code_index/pkx.py
python3 $P status                    # index commit, files changed since then
python3 $P sym '^poly_state_'        # definitions with signatures (both repos)
python3 $P outline keyboards/polykybd/lib/system/state.c
python3 $P files 'overlay'           # paths and one-line file summaries
python3 $P callers poly_state_touch  # direct callers with call sites
python3 $P callees raw_hid_receive_kb
python3 $P impact poly_state_touch   # transitive callers up to the QMK hooks
python3 $P stack --top 20            # largest stack frames (RAM)
python3 $P importers polyhost.device.cmd_composer
python3 $P pre keyboards/polykybd/lib/hid/hid_com.c --lines 2200-2240
```

The first query downloads the index from the repo's `code-index` branch into
`~/.cache/pk-code-index/<repo>/`. `pkx.py fetch` downloads it again.

1. Before you read source to find a symbol, its callers or a file's purpose, ask
   `pkx.py`. Then read only the lines it points to.
2. Before you change a firmware function's behaviour or signature, run `impact`
   on it. The output is the set of code paths that can see the change.
3. Run `status` first in a branch with changes. Entries for the files it lists
   describe the default branch, not your working tree. `pkx.py build --repo fw`
   (about 100 s) or `--repo host` (5 s) rebuilds the index from the working tree.
   `pkx.py build --repo fw --variants ""` skips the call graph (5 s).

## What each command can miss

- **Firmware calls through a function pointer** have no edge: the caller shows a
  call to `(indirect)`, and the target shows no caller. `callers` lists the
  non-call references (tables, assignments) it finds with `git grep` below the
  edges. A function in `impact`'s "no direct caller" line that is not a QMK hook
  is usually called this way.
- **The firmware call graph is per variant.** The last column is `all`,
  `split72` or `split42`. split72 is built in the shipping shape
  (`POLYKYBD_DOOM_PACK=yes`), like the CI. Code behind other build options
  (`POLYKYBD_HIL`, the DOOM monolith) is not in the graph.
- **Host calls are matched by name**, not by type. `callers foo` lists every
  call whose last name part is `foo`, from any class.
- **Generated data is not in the firmware symbols**: `fonts/generated/` and the
  DOOM engine port (`doom/engine/`). They are in the call graph.

## The files

Firmware (`qmk_firmware`):

| file | one row per |
|---|---|
| `files.tsv` | file: path, git blob, lines, first comment line that is not license text |
| `symbols.tsv` | ctags definition: name, kind, file:line, scope, signature or type |
| `callgraph.tsv` | call site: caller, caller def, callee, callee def(s), call site, variants |
| `stack.tsv` | function: def, frame bytes per variant (`static` = fixed size) |
| `compile_commands/<variant>.json` | the compile database, for clangd and `pre` |

The call graph comes from gcc's `-fcallgraph-info=su,da`. Each translation unit
is compiled a second time with inlining off, so every call in the source has an
edge. Edges are kept when the caller, the call site or the callee is in our
code, so QMK core calling a `_kb` hook is in the graph. A callee with two
definitions (a weak QMK default and our override) lists both.

Host (`PolyKybdHost`):

| file | one row per |
|---|---|
| `files.tsv` | file: path, git blob, lines, first docstring line |
| `symbols.tsv` | class, function, method: qualified name, kind, file:line, signature, first docstring line |
| `calls.tsv` | call: callee expression (`self.hid.send`), calling function, call site |
| `imports.tsv` | import: module, imported module, names, file:line |

`meta.json` has the source commit, the scope and the row counts.

## How it is built

`scripts/code_index/build_index.py` builds the index. The workflow
`.github/workflows/code-index.yml` in qmk_firmware and in PolyKybdHost runs it
on every push to the default branch that changes the indexed folders, and
force-pushes the result as one commit to the `code-index` branch. The branch
holds no history and triggers no other workflow.

- ⚠️ A change to `build_index.py` does not re-run either workflow. After it
  merges, the maintainer runs both from the Actions tab (`workflow_dispatch`).
- ⚠️ The firmware workflow builds both variants with `qmk compile --compiledb`
  and needs universal-ctags (installed in the job). A local `pkx.py build` needs
  `apt-get install -y universal-ctags` once per container.
- ⚠️ `qmk compile --compiledb` cleans `.build/` first. After a firmware
  `pkx.py build`, `.build/` holds only split42. `pre` rebuilds the variant it
  needs (40 s).
