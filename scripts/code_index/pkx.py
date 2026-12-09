#!/usr/bin/env python3
"""Query the code index of qmk_firmware (fw), PolyKybdHost (host) and polykybd-ctnd (ctnd).

    pkx.py status                     index commit and the files changed since
    pkx.py sym REGEX [--repo R]       where a symbol is defined, with its signature
    pkx.py outline PATH               the symbols of one file
    pkx.py files REGEX                files whose path or summary matches
    pkx.py callers NAME               direct callers (fw: exact; host, ctnd: by name)
    pkx.py callees NAME               what a function calls (fw only)
    pkx.py impact NAME [--depth N]    transitive callers up to the entry points (fw)
    pkx.py stack [NAME] [--top N]     stack frame bytes per function (fw)
    pkx.py importers MODULE           modules that import MODULE (host, ctnd)
    pkx.py pre FILE.c [--lines A-B]   the file with its macros expanded (fw)
    pkx.py fetch                      download the index the CI built (code-index branch)
    pkx.py build [--repo R]           build the index from the working tree
    pkx.py setup [--check] [TASK ...] check the programs pre/build/test need; install missing ones

The first query fetches the index when there is none. docs/code-index.md
explains the files and when the index is stale.
"""

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tools  # noqa: E402

HERE = Path(__file__).resolve().parent
WORK = Path(os.environ.get("PK_WORKSPACE", "/home/user"))
CACHE = Path(os.environ.get("PK_INDEX_CACHE", Path.home() / ".cache" / "pk-code-index"))
REPOS = {"fw": "qmk_firmware", "host": "PolyKybdHost", "ctnd": "polykybd-ctnd"}
# The Python repos: symbols, calls by name and imports (build_index.index_py).
PY_KEYS = ("host", "ctnd")
BRANCH = "code-index"
LOCAL_REF = f"refs/pk-code-index/{BRANCH}"
ROOT_MARK = "@ROOT@"
# Functions QMK or ChibiOS call by name: an `impact` chain that ends here reaches the device.
ENTRY_HINT = re.compile(r"(_kb|_user|_task|_init|_irq|_handler|_cb|_callback|"
                        r"^main$|^raw_hid_receive|^process_record)")


def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(1)


def src_dir(key):
    return WORK / REPOS[key]


def idx_dir(key):
    return CACHE / REPOS[key]


def _exec(argv, **kw):
    """Run a program. Every caller passes a list argv built in this file from fixed
    program names (git, qmk, the compiler of a compile_commands entry, this
    Python) plus paths and names from the user's own command line; no shell runs."""
    # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit
    return subprocess.run(argv, **kw)


def git(key, *args, check=True):
    r = _exec(["git", "-C", str(src_dir(key)), *args], capture_output=True, text=True)
    if check and r.returncode:
        die(f"git {' '.join(args)} failed in {REPOS[key]}:\n{r.stderr.strip()}")
    return r.stdout


def fetch(key, quiet=False):
    if not src_dir(key).is_dir():
        return False
    # The download runs git: install it first, or say why it is missing.
    missing = tools.ensure(tools.needs("query"))
    if missing:
        die(f"[pkx] downloading the index needs git: {missing['git']}")
    # A private ref, not FETCH_HEAD: another fetch in the same checkout can
    # replace FETCH_HEAD before the archive below reads it.
    r = _exec(["git", "-C", str(src_dir(key)), "fetch", "-q", "--depth=1",
               "--no-write-fetch-head", "origin", f"+{BRANCH}:{LOCAL_REF}"],
              capture_output=True, text=True)
    if r.returncode:
        if not quiet:
            print(f"[pkx] {REPOS[key]}: no {BRANCH} branch on origin ({r.stderr.strip()})."
                  f" Run `pkx.py build --repo {key}`.", file=sys.stderr)
        return False
    out = idx_dir(key)
    tmp = Path(tempfile.mkdtemp(dir=CACHE.parent if CACHE.parent.exists() else None))
    arch = _exec(["git", "-C", str(src_dir(key)), "archive", LOCAL_REF],
                 capture_output=True, check=True)
    with tarfile.open(fileobj=io.BytesIO(arch.stdout)) as tf:
        tf.extractall(tmp, filter="data")
    root = str(src_dir(key))
    for cc in (tmp / "compile_commands").glob("*.json") if (tmp / "compile_commands").is_dir() else []:
        cc.write_text(cc.read_text(encoding="utf-8").replace(ROOT_MARK, root), encoding="utf-8")
    if out.exists():
        shutil.rmtree(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp.rename(out)
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    if not quiet:
        print(f"[pkx] {REPOS[key]}: index of {meta['commit'][:10]} ({meta['created']})",
              file=sys.stderr)
    return True


def ensure(key):
    if (idx_dir(key) / "meta.json").exists():
        return True
    CACHE.mkdir(parents=True, exist_ok=True)
    return fetch(key)


def rows(key, name):
    path = idx_dir(key) / name
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return [line.rstrip("\n").split("\t") for line in f if not line.startswith("#")]


def keys_for(arg):
    keys = [arg] if arg else list(REPOS)
    return [k for k in keys if ensure(k)]


# ----------------------------------------------------------------- commands

def current_blobs(key, paths):
    """Path -> blob sha of the working tree, like build_index.git_files()."""
    out = git(key, "ls-files", "-s", "-z", "--", *paths) if paths else ""
    blobs = {}
    for rec in filter(None, out.split("\0")):
        meta, p = rec.split("\t", 1)
        blobs[p] = meta.split()[1]
    mod = filter(None, git(key, "ls-files", "-m", "-o", "-z", "--exclude-standard", "--",
                           *paths).split("\0"))
    mod = [p for p in set(mod) if (src_dir(key) / p).is_file()]
    if mod:
        blobs.update(zip(mod, git(key, "hash-object", "--", *mod).split()))
    # A file deleted without `git rm` is still in ls-files.
    return {p: b for p, b in blobs.items() if (src_dir(key) / p).is_file()}


def stale_files(key):
    indexed = {r[0]: r[1] for r in rows(key, "files.tsv")}
    scope = json.loads((idx_dir(key) / "meta.json").read_text(encoding="utf-8"))["scope"]
    now = current_blobs(key, scope)
    suffix = tuple({Path(p).suffix for p in indexed})
    now = {p: b for p, b in now.items() if p.endswith(suffix)}
    changed = sorted(p for p in indexed if p in now and now[p] != indexed[p])
    added = sorted(p for p in now if p not in indexed)
    removed = sorted(p for p in indexed if p not in now)
    return changed, added, removed


def cmd_status(a):
    for key in keys_for(a.repo):
        meta = json.loads((idx_dir(key) / "meta.json").read_text(encoding="utf-8"))
        changed, added, removed = stale_files(key)
        head = git(key, "rev-parse", "HEAD").strip()
        print(f"{REPOS[key]}: index of {meta['commit'][:10]} ({meta['created']}), "
              f"HEAD {head[:10]}, {meta['stats']}")
        for label, lst in (("changed", changed), ("new", added), ("deleted", removed)):
            if lst:
                print(f"  {label} since index: {' '.join(lst)}")
        if not (changed or added or removed):
            print("  index matches the working tree")


def cmd_sym(a):
    rx = re.compile(a.regex)
    for key in keys_for(a.repo):
        for r in rows(key, "symbols.tsv"):
            name = r[0]
            if rx.search(name) and (not a.kind or r[1] == a.kind):
                print(f"{key}\t" + "\t".join(c for c in r if c))


def cmd_outline(a):
    path = a.path
    for key in keys_for(a.repo):
        root = str(src_dir(key)) + "/"
        p = path[len(root):] if path.startswith(root) else path
        hits = [r for r in rows(key, "symbols.tsv") if r[2].rsplit(":", 1)[0] == p]
        info = [r for r in rows(key, "files.tsv") if r[0] == p]
        if info:
            print(f"{p}  {info[0][2]} lines  {info[0][3]}")
        for r in hits:
            if key == "fw":
                print(f"  {r[2].rsplit(':', 1)[1]:>5} {r[1]:<9} {r[0]} {r[4]}")
            else:
                print(f"  {r[2].rsplit(':', 1)[1]:>5} {r[1]:<6} {r[0]}{r[3] if r[1] != 'class' else ' ' + r[3]}"
                      + (f"  # {r[4]}" if r[4] else ""))


def cmd_files(a):
    rx = re.compile(a.regex, re.I)
    for key in keys_for(a.repo):
        for r in rows(key, "files.tsv"):
            if rx.search(r[0]) or rx.search(r[3] if len(r) > 3 else ""):
                print(f"{r[0]}\t{r[2]}\t{r[3] if len(r) > 3 else ''}")


def fw_graph():
    """Call graph keyed by (name, definition), so two static functions with one name
    stay apart. A callee with several definitions (a weak default and its override)
    is an edge to each."""
    by_callee, by_caller, defs = defaultdict(list), defaultdict(list), defaultdict(set)
    for r in rows("fw", "callgraph.tsv"):
        caller, cdef, callee, tdef, site, var, via = (r + [""] * 7)[:7]
        if via:
            var = f"{var} via {via}"
        defs[caller].add(cdef)
        by_caller[(caller, cdef)].append((callee, tdef, site, var))
        for d in (tdef.split(";") if tdef else [""]):
            defs[callee].add(d)
            by_callee[(callee, d)].append((caller, cdef, site, var))
    return by_callee, by_caller, defs


def ids_for(name, defs):
    """`name` or `name@file:line` -> the graph nodes it means."""
    if "@" in name:
        n, d = name.split("@", 1)
        ds = defs.get(n, ())
        hits = [x for x in ds if x == d] or [x for x in ds if x.startswith(d)]
        return [(n, x) for x in hits] or [(n, d)]
    return sorted((name, d) for d in defs.get(name, {""}))


def checkout_paths(files):
    """The paths in `files` that git can search: relative, inside the checkout.

    fnptr_errors.tsv can name `(all)` (a whole variant failed: the default
    search covers it) and absolute paths outside the checkout (SDK headers),
    which make `git grep` refuse the whole command.
    """
    return sorted(f for f in files
                  if f and f != "(all)" and not os.path.isabs(f)
                  and not os.path.normpath(f).startswith(".."))


def stored_here(query, ids, defs, static, stored):
    """True when the function `stored` (fnptr.tsv: `name`, or `name@file` for a
    static one) is a function `query` (`name` or `name@file[:line]`) means.

    `ids` are the graph nodes of the query, `defs` the graph definitions and
    `static` the (name, file:line) rows of static.tsv. A static function needs no
    graph edge to be found: static.tsv names its definition.
    """
    bare, _, want = query.partition("@")
    name, _, f = stored.partition("@")
    if name != bare:
        return False
    if not want and not f:
        return True   # a global function's store for a bare name
    sdefs = [loc for n, loc in static if n == bare and
             (not want or loc == want or loc.startswith(want + ":"))]
    gdefs = [d for n, d in ids if d in defs.get(n, ()) and (n, d) not in static]
    if not sdefs and not gdefs:
        # Nothing known about the query: show the stores of the name, but only
        # the file's own when both name a file. A store has no definition line,
        # so it cannot confirm `name@file:line` without static.tsv or the graph.
        if not (want and f):
            return True
        wfile, _, wline = want.partition(":")
        return f == wfile and not wline
    if f:
        return f in {loc.rpartition(":")[0] for loc in sdefs}
    return bool(gdefs)


def other_refs(name, edges, files=None, extra=()):
    """Count source references that are not calls in the graph (pointers, tables).

    Searches `files` when given, else the firmware and QMK core sources, and
    the paths in `extra`.
    """
    paths = sorted(files) if files is not None else [
        f":(glob){d}/**/*.{x}" for d in ("keyboards/polykybd", "modules/polykybd",
                                         "quantum", "tmk_core") for x in ("c", "h")]
    # Literal: a path from fnptr_errors.tsv must not act as pathspec magic
    # (an exclusion) on the default search.
    paths += [f":(literal){p}" for p in extra if p not in paths]
    if not paths:
        return []
    out = git("fw", "grep", "-n", "-w", "-e", name, "--", *paths, check=False)
    sites = {s for *_, s, _ in edges}
    refs = []
    for line in out.splitlines():
        f, ln, text = line.split(":", 2)
        if f"{f}:{ln}" in sites or re.match(r"\s*(//|\*)", text):
            continue
        if re.search(rf"\b{re.escape(name)}\s*\(", text) and not re.search(r"[=,{]\s*&?" + re.escape(name) + r"\b\s*[,;}]", text):
            continue  # a call or the definition/declaration
        refs.append(f"{f}:{ln}: {text.strip()}")
    return refs


def cmd_callers(a):
    if a.repo in (None, "fw") and ensure("fw"):
        by_callee, _, defs = fw_graph()
        ids = ids_for(a.name, defs)
        edges = []
        for node in ids:
            label = f"\t[{node[0]}@{node[1]}]" if len(ids) > 1 else ""
            for caller, cdef, site, var in sorted(by_callee.get(node, [])):
                edges.append((caller, cdef, site, var))
                print(f"fw\t{caller}\t{site}\t{var}{label}")
        bare = a.name.split("@", 1)[0]
        static = {tuple(r[:2]) for r in rows("fw", "static.tsv")} \
            if (idx_dir("fw") / "static.tsv").exists() else set()
        stores = [r for r in rows("fw", "fnptr.tsv") if stored_here(a.name, ids, defs, static, r[1])]
        for slot, _fn, where, var in stores:
            print(f"fw\tstored in {slot} at {where}\t{var}")
        what = "non-call reference(s), e.g. function pointers or tables"
        # Search the sources again for other references (a function returned as
        # a callback) and the files clang could not parse, minus the stores
        # already shown. The builder writes fnptr_errors.tsv also without stores.
        bad = set()
        for r in rows("fw", "fnptr_errors.tsv") \
                if (idx_dir("fw") / "fnptr_errors.tsv").exists() else []:
            bad.add(r[1])   # the translation unit and every file with a clang error
            bad.update(r[3].split() if len(r) > 3 else [])
        refs = other_refs(bare, edges, extra=checkout_paths(bad))
        if (idx_dir("fw") / "fnptr.tsv").exists():
            shown = {r[2] for r in stores}
            refs = [r for r in refs if ":".join(r.split(":", 2)[:2]) not in shown]
            what = "non-call reference(s) not in the stores above"
        if refs:
            print(f"fw\t{len(refs)} {what}:")
            for r in refs:
                print(f"fw\t  {r}")
        if not (edges or stores or refs):
            print(f"# fw: no caller, store or reference of {a.name}"
                  + ("" if bare in defs else " (the name is not in the call graph; "
                                             "check the spelling with `pkx.py sym`)"))
        for note in fnptr_notes():
            print(note)
    tail = a.name.split(".")[-1]
    for key in PY_KEYS:
        if a.repo not in (None, key) or not ensure(key):
            continue
        for callee, caller, site in rows(key, "calls.tsv"):
            if callee == a.name or callee.endswith("." + tail) or callee == tail:
                print(f"{key}\t{caller}\t{site}\t{callee}")


def cmd_callees(a):
    ensure("fw") or die("no firmware index")
    _, by_caller, defs = fw_graph()
    for node in ids_for(a.name, defs):
        for callee, tdef, site, var in sorted(by_caller.get(node, []), key=lambda e: e[2]):
            print(f"{site}\t{callee}\t{tdef}\t{var}")


def fnptr_notes():
    """Lines that say where the firmware index misses pointer targets."""
    notes = []
    meta = idx_dir("fw") / "meta.json"
    stats = json.loads(meta.read_text(encoding="utf-8")).get("stats", {}) if meta.exists() else {}
    if stats.get("fnptr_resolved") is False:
        notes.append("# this index was built without libclang: calls through function "
                     "pointers have no targets and no stores are listed")
    elif "edges" in stats and "fnptr_resolved" not in stats:
        notes.append("# this index was built by an older build_index.py: calls through "
                     "function pointers can have no targets; run `pkx.py build`")
    if (idx_dir("fw") / "fnptr_errors.tsv").exists():
        n = len(rows("fw", "fnptr_errors.tsv"))
        notes.append(f"# clang could not parse {n} translation unit(s) fully (fnptr_errors.tsv): "
                     f"a call through a pointer can have more targets than listed")
    return notes


def cmd_impact(a):
    ensure("fw") or die("no firmware index")
    by_callee, _, defs = fw_graph()
    start = ids_for(a.name, defs)
    seen = {n: 0 for n in start}
    frontier, roots = list(start), set()
    for depth in range(1, a.depth + 1):
        nxt = []
        for node in frontier:
            callers = by_callee.get(node, [])
            if not callers:
                roots.add(node)
            for caller, cdef, site, var in callers:
                cid = (caller, cdef)
                if cid not in seen:
                    seen[cid] = depth
                    nxt.append(cid)
                    print(f"{'  ' * depth}{caller}  ({cdef or '?'}) -> {node[0]} at {site} [{var}]")
        frontier = nxt
    # The last level was not expanded: only a node with no callers is a root there.
    roots |= {n for n in frontier if not by_callee.get(n)}
    cut = [n for n in frontier if by_callee.get(n)]
    names = sorted({n[0] for n in seen if ENTRY_HINT.search(n[0])})
    print(f"# {len(seen) - len(start)} functions reach {a.name}. Each is printed once, on the "
          f"first route found; `pkx.py callers` lists every caller of one function.")
    print(f"# no direct caller (an entry point, or a pointer call with no known target): "
          f"{', '.join(sorted({r[0] for r in roots if r not in start})) or '-'}")
    if names:
        print(f"# entry points / hooks on the way: {', '.join(names)}")
    if cut:
        print(f"# stopped at depth {a.depth} with {len(cut)} functions that have callers; "
              f"raise --depth to go further")
    for note in fnptr_notes():
        print(note)


def cmd_stack(a):
    ensure("fw") or die("no firmware index")
    data = rows("fw", "stack.tsv")
    if a.name:
        for r in data:
            if r[0] == a.name:
                print("\t".join(r))
        return

    def size(r):
        m = re.search(r"=(\d+)", r[2])
        return int(m.group(1)) if m else 0
    for r in sorted(data, key=size, reverse=True)[:a.top]:
        print("\t".join(r))


def cmd_importers(a):
    keys = [k for k in ([a.repo] if a.repo else PY_KEYS) if ensure(k)]
    keys or die("no Python index (host, ctnd)")
    want = a.module

    def hit(path):
        return path == want or path.startswith(want + ".")
    for key in keys:
        for mod, target, names, at in rows(key, "imports.tsv"):
            # `from pkg import a, b` is stored as target pkg, names "a,b": each name
            # is a module or an attribute of pkg.
            if hit(target) or any(hit(f"{target}.{n}") for n in names.split(",") if n):
                print(f"{key}\t{mod}\t{at}\t{target}{(' : ' + names) if names else ''}")


def compiler_usable(cc, cwd=None):
    """True when the compile command's compiler can run here. A relative path with
    a folder in it is resolved from cwd, the folder the command runs in."""
    if os.path.dirname(cc):
        cc = os.path.join(cwd or os.getcwd(), cc)
        return os.path.isfile(cc) and os.access(cc, os.X_OK)
    return shutil.which(cc) is not None


GENERATED = re.compile(r"\.build/obj_[^/]+/src")


def local_args(args, cwd=None):
    """A compile command recorded on another machine (the CI container has the
    toolchain in /opt/qmk) for this machine: the compiler of the same name on PATH,
    and no absolute include folder that does not exist here. The local compiler
    adds its own system include folders. cwd is the folder the command runs in."""
    out, i = [], 0

    def gone(d):
        # A generated-header folder is written by `qmk compile`: keep it.
        return not os.path.isdir(d) and not GENERATED.search(d)
    while i < len(args):
        x = args[i]
        if x in ("-isystem", "-I", "-idirafter") and i + 1 < len(args) \
                and args[i + 1].startswith("/") and gone(args[i + 1]):
            i += 2
            continue
        m = re.match(r"-(?:isystem|I|idirafter)(/.+)", x)
        if m and gone(m.group(1)):
            i += 1
            continue
        out.append(x)
        i += 1
    if out and os.path.dirname(out[0]) and not compiler_usable(out[0], cwd):
        local = shutil.which(os.path.basename(out[0]))
        if local:
            # Absolute: the compiler runs in the entry's directory, and a relative
            # PATH entry would name another file there.
            local = os.path.abspath(local)
            print(f"[pkx] the index was built with {out[0]}; using {local}", file=sys.stderr)
            out[0] = local
    return out


def qmk_env(src):
    """The environment for a qmk call: QMK_HOME and the folder of the qmk program."""
    env = dict(os.environ, QMK_HOME=str(src))
    q = tools.qmk_path()
    if q:
        env["PATH"] = os.path.dirname(q) + os.pathsep + env.get("PATH", "")
    return env


def cmd_pre(a):
    sys.path.insert(0, str(HERE))
    from build_index import C_VARIANTS
    if a.variant not in C_VARIANTS:
        die(f"[pkx] unknown variant {a.variant}; choose from {', '.join(C_VARIANTS)}")
    lo, hi = 0, 10 ** 9
    if a.lines:
        m = re.fullmatch(r"(\d+)-(\d+)", a.lines)
        if not m:
            die(f"[pkx] --lines takes FIRST-LAST, for example 10-40, not {a.lines}")
        lo, hi = int(m.group(1)), int(m.group(2))
    ensure("fw") or die("no firmware index")
    src = src_dir("fw")
    f = os.path.relpath(os.path.abspath(a.file), src) if os.path.isabs(a.file) or \
        Path(a.file).exists() and not a.file.startswith("keyboards") else a.file
    cc = idx_dir("fw") / "compile_commands" / f"{a.variant}.json"
    db = json.loads(cc.read_text(encoding="utf-8"))
    entry = next((e for e in db if e["file"] == f or e["file"].endswith("/" + f)), None)
    if entry is None:
        die(f"{f} is not a translation unit of {a.variant}. Headers: run `pre` on a .c that includes it.")
    sys.path.insert(0, str(HERE))
    from build_index import entry_args
    args = entry_args(entry)
    if entry["file"] in args:
        args = args[:args.index(entry["file"]) + 1]
    drop = {"-o", "-MF", "-MT", "-MQ"}
    clean, skip = [], False
    for x in args:
        if skip:
            skip = False
            continue
        if x in drop:
            skip = True
            continue
        if x in ("-MD", "-MMD", "-MP", "-c") or x.startswith("-Wa,"):
            continue
        clean.append(x)
    if not os.path.isdir(entry["directory"]):
        die(f"[pkx] the compile command's directory {entry['directory']} does not exist. "
            f"Fetch the index again: `pkx.py fetch --repo fw`.")
    clean = local_args(clean, entry["directory"])
    if not compiler_usable(clean[0], entry["directory"]):
        if not os.path.basename(clean[0]).startswith("arm-none-eabi-"):
            die(f"[pkx] pre needs {clean[0]}, and the ARM toolchain does not provide it")
        # Neither the recorded compiler nor one of the same name on PATH: install it.
        missing = tools.ensure(["arm-gcc"])
        clean = local_args(clean, entry["directory"])
        if not compiler_usable(clean[0], entry["directory"]):
            die(f"[pkx] pre needs {clean[0]}: "
                f"{missing.get('arm-gcc', 'arm-none-eabi-gcc is installed, but not this compiler')}")
        if "arm-gcc" in missing:
            # The compiler runs, but the install reported an error: show it.
            print(f"[pkx] warning: installing the ARM toolchain failed "
                  f"({missing['arm-gcc']}); using {clean[0]}", file=sys.stderr)
    # The generated headers (info_config.h ...) are written by the build: only a
    # command that reads them needs qmk.
    generated = GENERATED.search(" ".join(clean))
    missing = tools.ensure(["qmk"]) if generated else {}
    if "qmk" in missing:
        print(f"[pkx] warning: qmk is missing ({missing['qmk']}); the generated headers "
              f"are not rebuilt", file=sys.stderr)
    elif generated:
        # An up-to-date build takes about 3 s; make rewrites stale or missing headers.
        cmd = ["qmk", "compile", "-kb", f"polykybd/{a.variant}", "-km", "default"]
        for e in C_VARIANTS[a.variant]:
            cmd += ["-e", e]
        print(f"[pkx] {' '.join(cmd)}", file=sys.stderr)
        b = _exec(cmd, cwd=src, env=qmk_env(src), capture_output=True, text=True)
        if b.returncode:
            print(f"[pkx] warning: the build failed, the generated headers may be "
                  f"missing or old:\n{b.stdout}{b.stderr}", file=sys.stderr)
    r = _exec(clean + ["-E", "-Wno-error"], cwd=entry["directory"], capture_output=True, text=True)
    if r.returncode:
        die(r.stderr)
    cur, ln, last = None, 0, None
    target = entry["file"]
    for line in r.stdout.splitlines():
        m = re.match(r'# (\d+) "([^"]+)"', line)
        if m:
            ln, cur = int(m.group(1)), m.group(2)
            continue
        if cur and (cur == target or cur.endswith("/" + target)) and lo <= ln <= hi:
            if line.strip():
                if last is not None and ln != last + 1:
                    print(f"/* {ln} */")
                print(line)
                last = ln
        ln += 1


def cmd_fetch(a):
    CACHE.mkdir(parents=True, exist_ok=True)
    for key in ([a.repo] if a.repo else REPOS):
        fetch(key)


def cmd_build(a):
    from build_index import PARTIAL
    if a.repo:
        if not src_dir(a.repo).is_dir():
            die(f"[pkx] no {REPOS[a.repo]} checkout at {src_dir(a.repo)}")
        keys = [a.repo]
    else:
        # Without --repo, build every repo that is checked out. Decide before the
        # first build, so a missing checkout never stops the run half way.
        keys = [k for k in REPOS if src_dir(k).is_dir()]
        for k in REPOS:
            if k not in keys:
                print(f"[pkx] no {REPOS[k]} checkout at {src_dir(k)}: skipped", file=sys.stderr)
        keys or die("[pkx] no checkout to build")
    for key in keys:
        if key != "fw":
            task = "build-host"
        elif a.variants is not None and not [v for v in a.variants.split(",") if v]:
            # The variant list as build_index.py reads it is empty: no call graph,
            # so no qmk, ARM compiler or libclang.
            task = "build-fw-symbols"
        else:
            task = "build-fw"
        missing = tools.ensure(tools.needs(task))
        if "libclang" in missing:
            print(f"[pkx] warning: libclang is missing ({missing.pop('libclang')}); calls "
                  f"through function pointers stay unresolved", file=sys.stderr)
        if missing:
            die("[pkx] cannot build the " + REPOS[key] + " index:\n" +
                "\n".join(f"  {n}: {why}" for n, why in missing.items()))
        cmd = [sys.executable, str(HERE / "build_index.py"), "--repo", REPOS[key],
               "--src", str(src_dir(key)), "--out", str(idx_dir(key))]
        if key == "fw" and a.variants is not None:
            cmd += ["--variants", a.variants]
        # Only a build with a call graph runs qmk: only then its folder goes first on PATH.
        env = qmk_env(src_dir(key)) if task == "build-fw" else dict(os.environ)
        r = _exec(cmd, env=env, stdout=subprocess.DEVNULL)
        if r.returncode not in (0, PARTIAL):
            die(f"[pkx] building the {REPOS[key]} index failed (exit {r.returncode})")
        if r.returncode == PARTIAL:
            print("[pkx] some translation units failed: see callgraph_failed.tsv. "
                  "Their calls are missing from the graph.", file=sys.stderr)
        if key == "fw":
            for cc in (idx_dir(key) / "compile_commands").glob("*.json"):
                cc.write_text(cc.read_text(encoding="utf-8").replace(ROOT_MARK, str(src_dir(key))),
                              encoding="utf-8")
        print(f"[pkx] built {idx_dir(key)}", file=sys.stderr)


def cmd_setup(a):
    bad = [t for t in a.tasks if t not in tools.NEEDS]
    if bad:
        die(f"unknown task {', '.join(bad)}; choose from {', '.join(tools.NEEDS)}")
    sys.exit(tools.report(a.tasks or list(tools.NEEDS),
                          install_missing=False if a.check else None))


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, *args, repo=True):
        p = sub.add_parser(name)
        for spec in args:
            p.add_argument(*spec[0], **spec[1])
        if repo:
            p.add_argument("--repo", choices=list(REPOS))
        p.set_defaults(fn=fn)
        return p

    add("status", cmd_status)
    add("sym", cmd_sym, (["regex"], {}), (["--kind"], {"help": "function, macro, struct, method, class ..."}))
    add("outline", cmd_outline, (["path"], {}))
    add("files", cmd_files, (["regex"], {}))
    add("callers", cmd_callers, (["name"], {}))
    add("callees", cmd_callees, (["name"], {}), repo=False)
    add("impact", cmd_impact, (["name"], {}), (["--depth"], {"type": int, "default": 6}), repo=False)
    add("stack", cmd_stack, (["name"], {"nargs": "?"}), (["--top"], {"type": int, "default": 20}),
        repo=False)
    add("importers", cmd_importers, (["module"], {}), (["--repo"], {"choices": list(PY_KEYS)}),
        repo=False)
    add("pre", cmd_pre, (["file"], {}), (["--variant"], {"default": "split72"}),
        (["--lines"], {"help": "A-B, source line range"}), repo=False)
    add("fetch", cmd_fetch)
    add("setup", cmd_setup, (["tasks"], {"nargs": "*", "metavar": "TASK",
                                          "help": ", ".join(tools.NEEDS)}),
        (["--check"], {"action": "store_true", "help": "report only, install nothing"}),
        repo=False)
    add("build", cmd_build, (["--variants"], {"help": "fw: comma list, empty = no call graph"}))
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        pass
