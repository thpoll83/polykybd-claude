# Code index

The code index lists definitions, callers, the functions that reach a given
function and a one-line summary of each file, in small TSV files. A session
reads those lines instead of whole source files. It covers qmk_firmware
(`keyboards/polykybd/`, `modules/polykybd/`), PolyKybdHost (`polyhost/`,
`scripts/`, `tools/`, `tests/`) and polykybd-ctnd (`station/`, `tests/`,
`scripts/`, `perf/`, `hardware/`). The two Python repos have the same files and
queries; `--repo host` or `--repo ctnd` picks one.

## How to use it

```bash
P=/home/user/polykybd-claude/scripts/code_index/pkx.py
python3 $P status                    # index commit, files changed since then
python3 $P sym '^poly_state_'        # definitions with signatures (every repo)
python3 $P outline keyboards/polykybd/lib/system/state.c
python3 $P files 'overlay'           # paths and one-line file summaries
python3 $P callers poly_state_touch  # direct callers with call sites
python3 $P callees raw_hid_receive_kb
python3 $P impact poly_state_touch   # transitive callers up to the QMK hooks
python3 $P stack --top 20            # largest stack frames (RAM)
python3 $P importers polyhost.device.cmd_composer
python3 $P pre keyboards/polykybd/lib/hid/hid_com.c --lines 2200-2240
python3 $P setup --check             # the programs pre, build and the tests need
```

The first query downloads the index from the repo's `code-index` branch into
`~/.cache/pk-code-index/<repo>/`. `pkx.py fetch` downloads it again. The
queries need only git and Python.

`pre` and `build` check the programs they need and install the missing ones
(`scripts/code_index/tools.py`): git, universal-ctags, the ARM toolchain
(`gcc-arm-none-eabi`, `libnewlib-arm-none-eabi`) with apt, and `qmk` and
`libclang==18.1.1` with pip, into the Python that runs `pkx.py`. apt runs as root
or with `sudo -n`. When pip refuses an externally managed Python (PEP 668), the
install runs again with `--break-system-packages`; set `PK_NO_INSTALL=1` to stop
that. `pre` installs the ARM toolchain only when the compiler in the
compile command, and one of the same name on `PATH`, are both missing.
`pkx.py setup [TASK ...]` installs every program a task can use, for the tasks
`query`, `pre`, `build-fw`, `build-fw-symbols` (`build --variants ""`), `build-host`
and `test`. For `pre` that is the ARM toolchain and qmk, also when `pre` itself
would not need them. `--check` or `PK_NO_INSTALL=1` only reports.

1. Before you read source to find a symbol, its callers or a file's purpose, ask
   `pkx.py`. Then read only the lines it points to.
2. Before you change a firmware function's behaviour or signature, run `impact`
   on it. It lists the functions that reach it, up to `--depth` (default 6). Each
   function is printed once, on the first route found, so `impact` is a list of
   affected functions, not of every route. `callers` gives every direct caller
   of one function.
3. Run `status` first in a branch with changes. It lists the files that differ
   from the indexed snapshot: the default branch for a fetched index, the
   working tree of that moment for a local build. Entries for those files are
   out of date. `pkx.py build --repo fw` (about 3 minutes), `--repo host` or
   `--repo ctnd` (5 s each)
   rebuilds the index from the working tree. Without `--repo`, `build` builds
   every repo that is checked out and skips the others.
4. ⚠️ `pkx.py build --repo fw --variants ""` (5 s) builds symbols only. It
   replaces the cached index with one that has no firmware call graph, stack
   data or compile database. `callers` and `callees` then list no firmware
   calls, `impact` reports zero callers, `stack` prints nothing and `pre` fails.
   Run a full build or `pkx.py fetch` before you use them.
5. Two static functions with the same name are separate nodes. When a name
   has several definitions, `callers` labels each `name@file:line`, and
   `impact name@file:line` follows one of them.

## What each command can miss

- **Firmware calls through a function pointer** are resolved by
  `scripts/code_index/fnptr.py` with libclang. Each pointer gets a slot:
  `field:<struct>.<field>`, `var:<name>`, `local:<function>.<name>` or
  `param:<function>#<index>`. A static function or file-scope variable has
  `@<file>` after its name (`param:apply@lib/a.c#0`), and so does a stored
  static function in `fnptr.tsv`. A call through a slot gets an edge to every
  function stored in that slot anywhere: in a table initializer, an assignment,
  or an argument. A function passed as an argument to a call through a pointer
  is stored in `args:<slot>#<index>` and reaches parameter `<index>` of each
  function in that slot. A call through `(flag ? a : b)` gets a slot of its own,
  `expr:<file>:<line>:<column>`, with the targets of both arms. The edge's last
  column names the slot (`via field:hid_cmd_t.fn`). `callers` also prints where the function is stored
  (`stored in field:hid_cmd_t.fn at hid_com.c:2166`). The edges are a superset:
  a call through `io->press` lists every function ever stored in that field.
  gcc reports a call in the callee or the arguments of another call at that
  outer call: in `c->wr(dst, c->rd(src))` both pointer calls are at `c->wr`,
  so each gets the targets of both. The match uses the call site and the caller's name,
  not the translation unit: a pointer call in a file that several translation
  units include gets the targets of all of them (none in the firmware on
  2026-12-06).
- **An indirect call with no target** keeps the callee `(indirect)`. On
  2026-12-05 three remain: `USBConfig.sof_cb` (QMK never sets it), the core1
  entry point (passed to the hardware) and the DOOM pack's `init` (read from the
  loaded pack image).
- **`doom_pack_api_t` fields resolve to the firmware's own stubs** (`stub_false`,
  `stub_void`). The functions that run when a pack is loaded are in the pack
  image, which is built separately and not indexed.
- **clang rejects some GCC-only code.** `fnptr_errors.tsv` lists each
  translation unit with clang errors and the files that hold them (AVR `asm` in
  `lib8tion/trig8.h`, `_Alignas` in QMK's USB endpoint table). Function
  addresses stored in the rejected code are missing, so a pointer call can have
  more targets than the graph lists; `impact` and `callers` say so below their result.
  `callers` also lists the references that `git grep` finds in the firmware
  and QMK core sources and in those files, except calls and the stores it
  already printed (for example a function returned as a callback).
- **The call graph has only the calls that gcc compiled.** Code behind a
  build option the two variants do not set has no edges. A translation unit
  that failed to compile is listed in `callgraph_failed.tsv`. `build_index.py`
  then exits with status 3, so the workflow does not publish that index.
  `pkx.py build` keeps the index, prints a warning and exits 0. A missing
  edge is not proof that a call does not exist.
- **The firmware call graph is per variant.** The `variants` column is `all`,
  `split72` or `split42`. split72 is built in the shipping shape
  (`POLYKYBD_DOOM_PACK=yes`), like the CI. Code behind other build options
  (`POLYKYBD_HIL`, the DOOM monolith) is not in the graph.
- **Python calls (host, ctnd) are matched by name**, not by type. `callers foo` lists every
  call whose last name part is `foo`, from any class.
- **Generated data is not in the firmware symbols**: `fonts/generated/` and the
  DOOM engine port (`doom/engine/`). They are in the call graph.

## The files

Firmware (`qmk_firmware`):

| file | one row per |
|---|---|
| `files.tsv` | file: path, git blob, lines, first comment line that is not license text |
| `symbols.tsv` | ctags definition: name, kind, file:line, scope, signature or type |
| `callgraph.tsv` | call site: caller, caller def, callee, callee def(s), call site, variants, pointer slot (empty for a direct call) |
| `stack.tsv` | function: def, frame bytes per variant (`static` = fixed size) |
| `fnptr.tsv` | function address stored in a pointer slot: slot, function, where, variants |
| `fnptr_errors.tsv` | translation unit with clang errors: variant, file, first error, files with errors |
| `static.tsv` | static function: name, def (for `callers name@file:line`) |
| `compile_commands/<variant>.json` | the compile database, for clangd and `pre` |

The call graph comes from gcc's `-fcallgraph-info=su,da`. Each translation unit
is compiled a second time with inlining off, so a call that gcc compiles keeps
its edge even when the optimized build inlines it. Edges are kept when the caller, the call site or the callee is in our
code, so QMK core calling a `_kb` hook is in the graph. A callee with two
definitions (a weak QMK default and our override) lists both. A static function
is reached by a direct call only from its own translation unit. A call through
a pointer reaches it from any file.

Python (`PolyKybdHost`, `polykybd-ctnd`):

| file | one row per |
|---|---|
| `files.tsv` | file: path, git blob, lines, first docstring line |
| `symbols.tsv` | class, function, method: qualified name, kind, file:line, signature, first docstring line |
| `calls.tsv` | call: callee expression (`self.hid.send`), calling function, call site |
| `imports.tsv` | import: module, imported module, names, file:line |

`meta.json` has the source commit, the scope and the row counts.

## How it is built

`scripts/code_index/build_index.py` builds the index. The workflow
`.github/workflows/code-index.yml` in qmk_firmware, PolyKybdHost and polykybd-ctnd runs it
on every push to the default branch that changes the indexed folders, and
force-pushes the result as one commit to the `code-index` branch. The branch
holds no history and triggers no other workflow.

- ⚠️ A change to `build_index.py` does not re-run any of the workflows. After it
  merges, run each one it changes: `gh api -X POST
  repos/thpoll83/<repo>/actions/workflows/code-index.yml/dispatches -f ref=<default>`
  works from a web session (PolyKybdHost run 47638318792). A change only to the
  firmware call graph (`fnptr.py`, `edge_rows`) leaves the host index byte-identical:
  for #71 the builders before and after it and the CI run built the same files from
  host commit 162a28c.
- ⚠️ The firmware workflow builds both variants with `qmk compile --compiledb`
  and needs universal-ctags and the libclang Python package. The job installs
  both and fails if libclang does not load. A local `pkx.py build` installs what
  is missing (above). libclang goes into the Python that runs `pkx.py`, because
  the build runs with that interpreter: with the qmk venv first on `PATH` that is
  the venv's `python3`, which has no libclang in the session image. When libclang
  cannot be installed, the build warns and leaves every pointer call as
  `(indirect)`; `impact` and `callers` say so on such an index (`fnptr_resolved`
  in `meta.json`).
- `pre` on a fetched index: the CI container records its compiler as
  `/opt/qmk/bin/arm-none-eabi-gcc` (gcc 15) with include folders under `/opt/qmk`.
  `pre` then uses the `arm-none-eabi-gcc` on `PATH` (gcc 13 in the session image)
  and drops the include folders that do not exist; the local compiler adds its own.
- ⚠️ `qmk compile --compiledb` cleans `.build/` first. After a firmware
  `pkx.py build`, `.build/` holds only split42. `pre` runs an
  incremental build of its variant first: about 3 s when it is up to date,
  40 s for a variant that is not built.
- `qmk compile --compiledb` also writes `compile_commands.json` in the
  checkout. The build puts back the file that was there before, or removes the
  new one if there was none.
- The tests run with `python3 -m unittest scripts/code_index/test_build_index.py`
  (needs git, gcc and nm: `pkx.py setup test`; the libclang tests skip without
  libclang).
