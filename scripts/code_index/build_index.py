#!/usr/bin/env python3
"""Build the code index for qmk_firmware, PolyKybdHost or polykybd-ctnd.

The index is a set of TSV files that answer "where is X defined", "who calls X"
and "what is in this file" without reading the source. docs/code-index.md
describes the files and the `pkx.py` query tool.

    build_index.py --repo qmk_firmware --src /home/user/qmk_firmware --out DIR
    build_index.py --repo PolyKybdHost --src /home/user/PolyKybdHost --out DIR
    build_index.py --repo polykybd-ctnd --src /home/user/polykybd-ctnd --out DIR

The firmware part runs `qmk compile --compiledb` once per variant and then
compiles every translation unit again with gcc's -fcallgraph-info, so it needs
the ARM toolchain, `qmk` and universal-ctags. The Python repos need only Python.
"""

import argparse
import ast
import concurrent.futures
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fnptr  # noqa: E402

FORMAT = 1
ROOT_MARK = "@ROOT@"

# Firmware: our code. fonts/generated is glyph data and doom/engine is the
# third-party DOOM port: both are left out of symbols, kept in the call graph.
C_SCOPE = ("keyboards/polykybd/", "modules/polykybd/")
C_SYMBOL_EXCLUDE = ("keyboards/polykybd/fonts/generated/", "keyboards/polykybd/doom/engine/")
# Variant name -> extra `qmk compile -e` settings. split72 uses the CI shipping shape.
C_VARIANTS = {
    "split72": ["POLYKYBD_DOOM_PACK=yes"],
    "split42": [],
}
# Every call stays visible: an inlined call does not appear in -fcallgraph-info.
PARTIAL = 3  # exit status: index written, some translation units failed
CG_FLAGS = ["-fcallgraph-info=su,da", "-fno-inline", "-fno-inline-small-functions",
            "-fno-inline-functions-called-once", "-Wno-error"]

# Python repo -> the folders indexed.
PY_SCOPES = {
    "PolyKybdHost": ("polyhost/", "scripts/", "tools/", "tests/"),
    "polykybd-ctnd": ("station/", "tests/", "scripts/", "perf/", "hardware/"),
}

LICENSE_RE = re.compile(r"copyright|spdx|license|free software|warranty|gnu general|"
                        r"\(c\)|all rights reserved", re.I)


def _exec(argv, **kw):
    """Run a program. Every caller passes a list argv built in this file from fixed
    program names (git, ctags, qmk, the compiler's nm) or from a compile_commands.json entry that
    `qmk compile` wrote for this checkout; no shell runs."""
    # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit
    return subprocess.run(argv, **kw)


def run(cmd, **kw):
    return _exec(cmd, check=True, text=True, capture_output=True, **kw).stdout


def tsv(row):
    return "\t".join(str(c).replace("\t", " ").replace("\n", " ") for c in row)


def write_tsv(path, header, rows):
    with open(path, "w", encoding="utf-8") as f:
        f.write("#" + "\t".join(header) + "\n")
        for r in rows:
            f.write(tsv(r) + "\n")


def git_files(src, scope, suffixes):
    """Tracked files plus untracked, not ignored ones, with their blob sha."""
    out = run(["git", "-C", src, "ls-files", "-s", "--", *scope])
    blobs = {}
    for line in out.splitlines():
        meta, path = line.split("\t", 1)
        blobs[path] = meta.split()[1]
    extra = run(["git", "-C", src, "ls-files", "-o", "-m", "--exclude-standard", "--", *scope])
    changed = [p for p in set(extra.splitlines()) if Path(src, p).is_file()]
    if changed:
        shas = run(["git", "-C", src, "hash-object", "--", *changed]).split()
        blobs.update(zip(changed, shas))
    return {p: b for p, b in blobs.items()
            if p.endswith(suffixes) and Path(src, p).is_file()}


def c_summary(text):
    """First comment line that is not license text, from the comments before the code."""
    end = 0
    for m in re.finditer(r"/\*(.*?)\*/|//([^\n]*)", text, re.S):
        if re.search(r"[{;]", text[end:m.start()]):
            break   # past the first declaration: no file header comment
        end = m.end()
        body = m.group(1) if m.group(1) is not None else m.group(2)
        for line in body.splitlines():
            line = line.strip(" */!<-=")
            if len(line.split()) >= 3 and not LICENSE_RE.search(line):
                return line
    return ""


# --------------------------------------------------------------------------- C

def c_symbols(src, files):
    if not shutil.which("ctags"):
        sys.exit("universal-ctags is missing: apt-get install -y universal-ctags")
    paths = [p for p in files if not p.startswith(C_SYMBOL_EXCLUDE)]
    with tempfile.NamedTemporaryFile("w", delete=False) as lst:
        lst.write("\n".join(paths))
    try:
        out = run(["ctags", "--languages=C,C++", "--langmap=C:+.h", "--kinds-C=fgsutvdxe",
                   "--fields=+nKSse", "--extras=-F", "--output-format=json", "-f", "-",
                   "-L", lst.name], cwd=src)
    finally:
        os.unlink(lst.name)
    rows = []
    for line in out.splitlines():
        try:
            t = json.loads(line)
        except ValueError:
            continue
        if t.get("_type") != "tag":
            continue
        kind = t.get("kind", "")
        if kind == "macro" and re.fullmatch(r"_*[A-Z0-9_]+_H_*", t["name"]):
            continue  # include guard
        sig = t.get("signature", "")
        if kind in ("variable", "externvar") and t.get("typeref"):
            sig = t["typeref"].split(":", 1)[-1]
        if kind == "function" and t.get("typeref"):
            sig = t["typeref"].split(":", 1)[-1] + " " + sig
        rows.append((t["name"], kind, f'{t["path"]}:{t.get("line", 0)}',
                     t.get("scope", ""), sig.strip()))
    rows.sort(key=lambda r: (r[2].split(":")[0], int(r[2].rsplit(":", 1)[1])))
    return rows


def rel(path, src):
    p = os.path.normpath(path)
    if os.path.isabs(p):
        try:
            p = os.path.relpath(p, src)
        except ValueError:
            pass
    return p


def compile_db(src, variant, extra, keep_build):
    env = dict(os.environ, QMK_HOME=src)
    cmd = ["qmk", "compile", "--compiledb", "-kb", f"polykybd/{variant}", "-km", "default",
           "-j", str(os.cpu_count() or 2)]
    for e in extra:
        cmd += ["-e", e]
    print(f"[index] {' '.join(cmd)}", file=sys.stderr)
    path = Path(src, "compile_commands.json")
    # qmk overwrites the developer's own database (clangd). Put it back afterwards.
    before = path.read_bytes() if path.is_file() else None
    try:
        _exec(cmd, cwd=src, env=env, check=True, stdout=subprocess.DEVNULL)
        return json.loads(path.read_text(encoding="utf-8"))
    finally:
        if not keep_build:
            if before is not None:
                path.write_bytes(before)
            else:
                path.unlink(missing_ok=True)


def entry_args(e):
    if "arguments" in e:
        return list(e["arguments"])
    import shlex
    return shlex.split(e["command"])


def callgraph_tu(e, tmp, idx):
    """Compile one TU with -fcallgraph-info.

    Returns (.ci text or None, file, error, names of the TU's static functions).
    """
    args = entry_args(e)
    # `qmk compile --compiledb` appends clang-only -isystem and -D__builtin__ flags
    # after the source file; gcc warns on each redefinition, so they are dropped.
    if e["file"] in args:
        args = args[:args.index(e["file"]) + 1]
    out, skip = [], 0
    for i, a in enumerate(args):
        if skip:
            skip -= 1
            continue
        if a in ("-o", "-MF", "-MT", "-MQ"):
            skip = 1
            continue
        if a in ("-MD", "-MMD", "-MP") or a.startswith("-Wa,-adhlns"):
            continue
        out.append(a)
    obj = os.path.join(tmp, f"tu{idx}.o")
    # Appended last so that the build's own -Werror does not override -Wno-error.
    out += CG_FLAGS + ["-o", obj]
    r = _exec(out, cwd=e["directory"], capture_output=True, text=True)
    ci = os.path.join(tmp, f"tu{idx}.ci")
    if r.returncode or not os.path.exists(ci):
        return None, e["file"], r.stderr, set()
    return Path(ci).read_text(encoding="utf-8", errors="replace"), e["file"], "", local_functions(out[0], obj, e)


def local_functions(compiler, obj, e):
    """Names of the functions with local linkage (nm type `t`) in `obj`.

    gcc titles a static function's node "file.c:name", but a weak global one
    too, so the linkage is read from the object file. `nm` is the one next to
    the compiler (arm-none-eabi-gcc -> arm-none-eabi-nm).
    """
    nm = re.sub(r"(gcc|cc|g\+\+|c\+\+)(-[\d.]+)?$", "nm", compiler)
    r = _exec([nm, "--defined-only", "-P", obj], cwd=e["directory"],
              capture_output=True, text=True, check=True)
    return parse_nm(r.stdout)


def parse_nm(text):
    """Static function names from `nm -P` output.

    gcc can split a global function into local clones (`hook.part.0` type `t`
    next to `hook` type `T`); a clone does not make its global function static.
    """
    local, glob = set(), set()
    for f in (ln.split() for ln in text.splitlines()):
        if len(f) > 1:
            if f[1] == "t":
                local.add(base_name(f[0]))
            elif f[1] in "TW":
                glob.add(base_name(f[0]))
    return local - glob


NODE_RE = re.compile(r'^node: \{ title: "([^"]*)" label: "([^"]*)"(.*)\}$')
EDGE_RE = re.compile(r'^edge: \{ sourcename: "([^"]*)" targetname: "([^"]*)"(?: label: "([^"]*)")?')
CLONE_RE = re.compile(r"\.(constprop|isra|part|cold|lto_priv)(\.\d+)?$")


def base_name(n):
    while CLONE_RE.search(n):
        n = CLONE_RE.sub("", n)
    return n


def parse_ci(text, src):
    nodes, edges = {}, []
    for line in text.splitlines():
        m = NODE_RE.match(line)
        if m:
            title, label, rest = m.groups()
            parts = label.split("\\n")
            loc = rel(parts[1], src) if len(parts) > 1 else ""
            loc = ":".join(loc.split(":")[:2])
            stack = ""
            for p in parts[2:]:
                sm = re.match(r"(\d+) bytes \((\w+)", p)
                if sm:
                    stack = f"{sm.group(1)} {sm.group(2)}"
            name = "(indirect)" if title == "__indirect_call" else base_name(parts[0])
            nodes[title] = (name, loc, "ellipse" not in rest, stack)
            continue
        m = EDGE_RE.match(line)
        if m:
            site = rel(m.group(3) or "", src)
            edges.append((m.group(1), m.group(2), ":".join(site.split(":")[:3])))
    return nodes, edges


def callee_defs(callee, tl, defs, statics):
    """The definitions a call to `callee` can reach.

    `tl` is the definition of a static callee in the caller's own translation
    unit. Any other call reaches only the global definitions of that name, so a
    weak default and the override that replaces it at link time are both kept,
    and a static function in another file is a different function. (A static
    function stored in a pointer is named `name@file` and resolved before this.)
    """
    if tl:
        return [tl]
    return sorted(d for d in defs.get(callee, ()) if (callee, d) not in statics)


def target_defs(callee, tl, defs, statics):
    """(name, definitions) of a call graph target.

    fnptr names a stored static function `name@file`. Only that file's definition
    is the target. With no definition known there (gcc failed on that file), the
    target has none: a global function of the same name is a different function.
    """
    name, _, sfile = callee.partition("@")
    if sfile:
        return name, [d for d in sorted(defs.get(name, ())) if d.rpartition(":")[0] == sfile]
    return name, callee_defs(name, tl, defs, statics)


def edge_rows(edges, defs, vdefs, statics, variants):
    """callgraph.tsv rows of `edges` ((caller, caller def, callee, TU-local
    def, site, via) -> variants), each with the callee's definitions."""
    rows = []
    for (caller, cloc, callee, tl, site, via), vs in edges.items():
        if "@" in callee:
            # A stored static `name@file` is the definition in that file in the
            # edge's own variant: two variants can compile it at other lines.
            by_defs = defaultdict(set)
            for v in vs:
                by_defs[tuple(target_defs(callee, tl, vdefs.get(v, {}), statics)[1])].add(v)
            groups = sorted(by_defs.items())
        else:
            groups = [(tuple(target_defs(callee, tl, defs, statics)[1]), vs)]
        name = callee.partition("@")[0]
        for tdefs, gvs in groups:
            if not (cloc.startswith(C_SCOPE) or site.startswith(C_SCOPE)
                    or any(d.startswith(C_SCOPE) for d in tdefs)):
                continue
            var = "all" if len(gvs) == len(variants) else ",".join(sorted(gvs))
            rows.append((caller, cloc, name, ";".join(tdefs), site, var, via))
    rows.sort()
    return rows


def resolved_at(resolved, site, caller):
    """clang's slots for the indirect call gcc reports at `site` (file:line:column).

    `resolved` maps file:line to (slot, targets, function, call column, callee
    column, (first line, last line, first column) of the outermost expression
    around the call, then gcc's line and column of the outermost call around it).
    The calls whose outermost call gcc reports at `site` match first: gcc reports
    `outer(inner())` twice at `outer` and does not say which call is which, so
    both count. For a site that predicts nothing (a macro expansion), the
    fallback: gcc reports `s->fn(x)` at the call's column and `(s->fn)(x)` at the
    callee inside the parentheses; clang gives both columns, so one matches. A
    pointer call inside a multiline expression gcc reports where the outermost
    expression starts: every pointer call of that expression counts. When no
    expression starts there, the calls on later lines of an expression that
    covers gcc's line count.
    """
    f, line, col = (site.rsplit(":", 2) + ["", ""])[:3]
    if not line.isdigit():
        f, line, col = site.rpartition(":")[0], site.rpartition(":")[2], ""
    if not line.isdigit():
        return []
    n = int(line)
    if col.isdigit():
        anchored = [h for key, hs in sorted(resolved.items(), key=lambda kv: _line_key(kv[0]))
                    if key.rpartition(":")[0] == f
                    for h in hs if h[2] == caller and len(h[5] or ()) == 5
                    and h[5][3:] == (n, int(col))]
        if anchored:
            return [(h[0], h[1]) for h in anchored]
    here = [h for h in resolved.get(f"{f}:{n}", []) if h[2] == caller]
    rest = [h for key, hs in sorted(resolved.items(), key=lambda kv: _line_key(kv[0]))
            if key.rpartition(":")[0] == f and int(key.rpartition(":")[2]) >= n
            for h in hs if h[2] == caller and h[5] and h[5][0] <= n <= h[5][1]]
    starts = [h for h in rest if col.isdigit() and h[5][0] == n and len(h[5]) > 2
              and h[5][2] == int(col)]
    if col.isdigit():
        exact = [h for h in here if int(col) in (h[3], h[4])]
        if exact:
            # `return outer(\n inner());` with both through pointers: gcc reports
            # inner at outer too. The calls on later lines of an expression that
            # starts here count as well; calls on this line have their own column.
            return [(h[0], h[1]) for h in exact + [h for h in starts if h not in here]]
    if starts:
        return [(h[0], h[1]) for h in starts]
    later = [h for h in rest if h not in here]
    return [(h[0], h[1]) for h in (later or here)]


def _line_key(key):
    f, _, n = key.rpartition(":")
    return (f, int(n) if n.isdigit() else 0)


def c_callgraph(src, out, variants, keep_build):
    defs = {}        # name -> set of def locations
    vdefs = {}       # variant -> name -> set of def locations
    statics = set()  # (name, def location) of static functions
    edges = {}       # (caller, caller_loc, callee, callee_loc or "", site, via) -> set(variants)
    stored = {}      # (slot, function, stored_at) -> set(variants)
    fp_errors = set()
    stack = {}       # (name, loc) -> {variant: "N kind"}
    failed = []
    (out / "compile_commands").mkdir(exist_ok=True)
    for variant in variants:
        db = compile_db(src, variant, C_VARIANTS[variant], keep_build)
        text = json.dumps(db, indent=1).replace(src.rstrip("/") + "/", ROOT_MARK + "/")
        text = text.replace(json.dumps(src.rstrip("/"))[1:-1], ROOT_MARK)
        (out / "compile_commands" / f"{variant}.json").write_text(text, encoding="utf-8")
        resolved = defaultdict(list)   # file:line -> [(slot, targets, function, col,
                                       #   callee col, expression lines)]
        if fnptr.available():
            try:
                targets, sites, sources, errs = fnptr.resolve(db, src, C_SCOPE)
            except Exception as ex:  # noqa: BLE001 - keep the gcc call graph
                print(f"[index] {variant}: pointer resolution failed ({ex!r}); pointer calls "
                      "stay unresolved", file=sys.stderr)
                targets, sites, sources = {}, set(), set()
                errs = [("(all)", f"pointer resolution failed: {ex!r}", "")]
            for where, fn, slot, ccol, lines in sites:
                at, _, col = where.rpartition(":")
                resolved[at].append((slot, sorted(targets.get(slot, ())), fn, int(col), ccol,
                                     lines))
            for slot, kind, value, where in sources:
                if kind == "fn":
                    stored.setdefault((slot, value, where), set()).add(variant)
            fp_errors |= {(variant, rel(f, src), m, files) for f, m, files in errs}
        with tempfile.TemporaryDirectory() as tmp, \
                concurrent.futures.ThreadPoolExecutor(os.cpu_count() or 2) as pool:
            jobs = [pool.submit(callgraph_tu, e, tmp, i) for i, e in enumerate(db)]
            for j in jobs:
                text, f, err, local = j.result()
                if text is None:
                    failed.append((variant, rel(f, src), err.strip().splitlines()[-1:] or [""]))
                    continue
                nodes, es = parse_ci(text, src)
                for name, loc, is_def, st in nodes.values():
                    if is_def:
                        defs.setdefault(name, set()).add(loc)
                        vdefs.setdefault(variant, {}).setdefault(name, set()).add(loc)
                        if name in local:
                            statics.add((name, loc))
                        if st and loc.startswith(C_SCOPE):
                            stack.setdefault((name, loc), {})[variant] = st
                for s, t, at in es:
                    site = ":".join(at.split(":")[:2])
                    sn, tn = nodes.get(s), nodes.get(t)
                    caller = sn[0] if sn else base_name(s)
                    callee = tn[0] if tn else base_name(t)
                    cloc = sn[1] if sn else ""
                    # A static callee defined in this TU is that definition, not
                    # every function of the same name. A global one (a weak
                    # default too) can be replaced at link time.
                    tl = tn[1] if tn and tn[2] and callee in local else ""
                    found = resolved_at(resolved, at, caller) if callee == "(indirect)" else []
                    for slot, tgts in found:
                        for tgt in tgts or ["(indirect)"]:
                            edges.setdefault((caller, cloc, tgt, "", site, slot), set()).add(variant)
                    if not found:
                        edges.setdefault((caller, cloc, callee, tl, site, ""), set()).add(variant)
    rows = edge_rows(edges, defs, vdefs, statics, variants)
    write_tsv(out / "callgraph.tsv",
              ["caller", "caller_def", "callee", "callee_def", "callsite", "variants", "via"], rows)
    if stored:
        write_tsv(out / "fnptr.tsv", ["slot", "function", "stored_at", "variants"],
                  sorted((sl, fn, w, "all" if len(vs) == len(variants) else ",".join(sorted(vs)))
                         for (sl, fn, w), vs in stored.items()))
    if fp_errors:
        write_tsv(out / "fnptr_errors.tsv", ["variant", "file", "error", "files_with_errors"],
                  sorted(fp_errors))
    # pkx callers needs linkage to tell a static function's stores from a global one's.
    write_tsv(out / "static.tsv", ["function", "def"], sorted(statics))
    srows = []
    for (name, loc), per in sorted(stack.items(), key=lambda kv: kv[0][1]):
        srows.append((name, loc, " ".join(f"{v}={per[v]}" for v in variants if v in per)))
    write_tsv(out / "stack.tsv", ["function", "def", "frame_bytes_per_variant"], srows)
    if failed:
        write_tsv(out / "callgraph_failed.tsv", ["variant", "file", "error"],
                  [(v, f, e[0] if e else "") for v, f, e in failed])
    return len(rows), len(failed), len(stored)


def index_c(src, out, variants, keep_build):
    files = git_files(src, C_SCOPE, (".c", ".h", ".cpp"))
    frows = []
    for p in sorted(files):
        text = Path(src, p).read_text(encoding="utf-8", errors="replace")
        frows.append((p, files[p], text.count("\n"), c_summary(text)))
    write_tsv(out / "files.tsv", ["path", "blob", "lines", "summary"], frows)
    srows = c_symbols(src, list(files))
    write_tsv(out / "symbols.tsv", ["name", "kind", "def", "scope", "signature"], srows)
    stats = {"files": len(frows), "symbols": len(srows)}
    if variants:
        if not fnptr.available():
            print("[index] libclang is missing (pip install libclang): calls through "
                  "function pointers stay unresolved", file=sys.stderr)
        stats["edges"], stats["failed_tus"], stats["fnptr_stores"] = \
            c_callgraph(src, out, variants, keep_build)
        stats["fnptr_resolved"] = fnptr.available()   # pkx warns when False
    return stats


# ---------------------------------------------------------------------- Python

def py_module(path):
    mod = path[:-3].replace("/", ".")
    return mod[:-9] if mod.endswith(".__init__") else mod


def short_sig(fn):
    try:
        s = ast.unparse(fn.args)
    except Exception:  # noqa: BLE001 - unparse fails only on odd syntax
        s = "..."
    s = f"({s})"
    if fn.returns is not None:
        s += " -> " + ast.unparse(fn.returns)
    return s


def first_doc_line(node):
    d = ast.get_docstring(node, clean=True) if node is not None else None
    d = d.strip() if d else ""
    return d.splitlines()[0] if d else ""


def call_name(f):
    parts = []
    while isinstance(f, ast.Attribute):
        parts.append(f.attr)
        f = f.value
    if isinstance(f, ast.Name):
        parts.append(f.id)
    elif isinstance(f, ast.Call):
        parts.append("()")
    else:
        parts.append("?")
    return ".".join(reversed(parts))


class PyIndexer(ast.NodeVisitor):
    def __init__(self, path, module):
        self.path, self.module = path, module
        self.stack, self.syms, self.calls, self.imports = [], [], [], []

    def _qual(self, name):
        return ".".join([*self.stack, name])

    def visit_ClassDef(self, node):
        bases = ", ".join(ast.unparse(b) for b in node.bases)
        self.syms.append((self._qual(node.name), "class", f"{self.path}:{node.lineno}",
                          f"({bases})" if bases else "", first_doc_line(node)))
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()

    def _func(self, node, kind):
        if self.stack and kind == "def":
            kind = "method"
        self.syms.append((self._qual(node.name), kind, f"{self.path}:{node.lineno}",
                          short_sig(node), first_doc_line(node)))
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()

    def visit_FunctionDef(self, node):
        self._func(node, "def")

    def visit_AsyncFunctionDef(self, node):
        self._func(node, "async")

    def visit_Call(self, node):
        caller = ".".join(self.stack) or "<module>"
        name = call_name(node.func)
        if name not in ("()", "?"):
            self.calls.append((name, caller, f"{self.path}:{node.lineno}"))
        self.generic_visit(node)

    def _resolve(self, level, mod):
        if not level:
            return mod or ""
        pkg = self.module.split(".")
        if not self.path.endswith("__init__.py"):
            pkg = pkg[:-1]
        pkg = pkg[:len(pkg) - level + 1] if level > 1 else pkg
        return ".".join([*pkg, mod] if mod else pkg)

    def visit_Import(self, node):
        for a in node.names:
            self.imports.append((self.module, a.name, "", node.lineno))

    def visit_ImportFrom(self, node):
        target = self._resolve(node.level, node.module)
        names = ",".join(a.name for a in node.names)
        self.imports.append((self.module, target, names, node.lineno))


def index_py(src, out, scope):
    files = git_files(src, scope, (".py",))
    frows, srows, crows, irows, errors = [], [], [], [], []
    for p in sorted(files):
        text = Path(src, p).read_text(encoding="utf-8", errors="replace")
        try:
            tree = ast.parse(text, filename=p)
        except SyntaxError as e:
            errors.append((p, str(e)))
            tree = None
        frows.append((p, files[p], text.count("\n"), first_doc_line(tree) if tree else ""))
        if tree is None:
            continue
        ix = PyIndexer(p, py_module(p))
        ix.visit(tree)
        srows += ix.syms
        crows += ix.calls
        irows += [(m, t, n, f"{p}:{ln}") for m, t, n, ln in ix.imports]
    write_tsv(out / "files.tsv", ["path", "blob", "lines", "summary"], frows)
    write_tsv(out / "symbols.tsv", ["qualname", "kind", "def", "signature", "doc"], srows)
    write_tsv(out / "calls.tsv", ["callee_expr", "caller", "callsite"], sorted(crows))
    write_tsv(out / "imports.tsv", ["module", "imports", "names", "at"], irows)
    if errors:
        write_tsv(out / "parse_errors.tsv", ["path", "error"], errors)
    return {"files": len(frows), "symbols": len(srows), "calls": len(crows),
            "imports": len(irows)}


# ------------------------------------------------------------------------ main

def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True, choices=["qmk_firmware", *PY_SCOPES])
    ap.add_argument("--src", required=True, help="checkout to index")
    ap.add_argument("--out", required=True, help="output directory (replaced)")
    ap.add_argument("--variants", default=",".join(C_VARIANTS),
                    help="firmware variants for the call graph; empty = symbols only")
    ap.add_argument("--keep-build", action="store_true",
                    help="leave compile_commands.json in the checkout (for clangd)")
    a = ap.parse_args()

    src = os.path.abspath(a.src)
    out = Path(a.out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    head = run(["git", "-C", src, "rev-parse", "HEAD"]).strip()
    dirty = bool(run(["git", "-C", src, "status", "--porcelain", "--untracked-files=no"]).strip())
    if a.repo == "qmk_firmware":
        variants = [v for v in a.variants.split(",") if v]
        unknown = set(variants) - set(C_VARIANTS)
        if unknown:
            ap.error(f"unknown variant(s): {', '.join(sorted(unknown))}")
        stats = index_c(src, out, variants, a.keep_build)
    else:
        variants = []
        stats = index_py(src, out, PY_SCOPES[a.repo])
    meta = {"format": FORMAT, "repo": a.repo, "commit": head, "dirty": dirty,
            "scope": list(C_SCOPE if a.repo == "qmk_firmware" else PY_SCOPES[a.repo]),
            "variants": variants,
            "created": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "stats": stats}
    (out / "meta.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    (out / "README.md").write_text(
        f"# Code index for {a.repo}\n\n"
        f"Generated from commit `{head}` by `polykybd-claude/scripts/code_index/build_index.py`.\n"
        "Query it with `polykybd-claude/scripts/code_index/pkx.py`; the files are described in\n"
        "`polykybd-claude/docs/code-index.md`.\n", encoding="utf-8")
    print(json.dumps(meta, indent=1))
    if stats.get("failed_tus"):
        # The index is written, but its call graph misses those files: exit
        # PARTIAL so the workflow does not publish it and `pkx.py build` warns.
        # argparse uses 2 and an uncaught error 1, so neither looks like this.
        print(f"[index] {stats['failed_tus']} translation units failed, see callgraph_failed.tsv",
              file=sys.stderr)
        sys.exit(PARTIAL)


if __name__ == "__main__":
    main()
