#!/usr/bin/env python3
"""Query the code index of qmk_firmware (fw) and PolyKybdHost (host).

    pkx.py status                     index commit and the files changed since
    pkx.py sym REGEX [--repo R]       where a symbol is defined, with its signature
    pkx.py outline PATH               the symbols of one file
    pkx.py files REGEX                files whose path or summary matches
    pkx.py callers NAME               direct callers (fw: exact; host: by name)
    pkx.py callees NAME               what a function calls (fw only)
    pkx.py impact NAME [--depth N]    transitive callers up to the entry points (fw)
    pkx.py stack [NAME] [--top N]     stack frame bytes per function (fw)
    pkx.py importers MODULE           modules that import MODULE (host)
    pkx.py pre FILE.c [--lines A-B]   the file with its macros expanded (fw)
    pkx.py fetch                      download the index the CI built (code-index branch)
    pkx.py build [--repo R]           build the index from the working tree

The first query fetches the index when there is none. docs/code-index.md
explains the files and when the index is stale.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = Path(os.environ.get("PK_WORKSPACE", "/home/user"))
CACHE = Path(os.environ.get("PK_INDEX_CACHE", Path.home() / ".cache" / "pk-code-index"))
REPOS = {"fw": "qmk_firmware", "host": "PolyKybdHost"}
BRANCH = "code-index"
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


def git(key, *args, check=True):
    r = subprocess.run(["git", "-C", str(src_dir(key)), *args], capture_output=True, text=True)
    if check and r.returncode:
        die(f"git {' '.join(args)} failed in {REPOS[key]}:\n{r.stderr.strip()}")
    return r.stdout


def fetch(key, quiet=False):
    if not src_dir(key).is_dir():
        return False
    r = subprocess.run(["git", "-C", str(src_dir(key)), "fetch", "-q", "--depth=1", "origin",
                        BRANCH], capture_output=True, text=True)
    if r.returncode:
        if not quiet:
            print(f"[pkx] {REPOS[key]}: no {BRANCH} branch on origin ({r.stderr.strip()[:200]})."
                  f" Run `pkx.py build --repo {key}`.", file=sys.stderr)
        return False
    out = idx_dir(key)
    tmp = Path(tempfile.mkdtemp(dir=CACHE.parent if CACHE.parent.exists() else None))
    arch = subprocess.run(["git", "-C", str(src_dir(key)), "archive", "FETCH_HEAD"],
                          capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", str(tmp)], input=arch.stdout, check=True)
    root = str(src_dir(key))
    for cc in (tmp / "compile_commands").glob("*.json") if (tmp / "compile_commands").is_dir() else []:
        cc.write_text(cc.read_text().replace(ROOT_MARK, root))
    if out.exists():
        subprocess.run(["rm", "-rf", str(out)], check=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp.rename(out)
    meta = json.loads((out / "meta.json").read_text())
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
    out = git(key, "ls-files", "-s", "--", *paths) if paths else ""
    blobs = {}
    for line in out.splitlines():
        meta, p = line.split("\t", 1)
        blobs[p] = meta.split()[1]
    mod = git(key, "ls-files", "-m", "-o", "--exclude-standard", "--", *paths).split()
    mod = [p for p in set(mod) if (src_dir(key) / p).is_file()]
    if mod:
        blobs.update(zip(mod, git(key, "hash-object", "--", *mod).split()))
    return blobs


def stale_files(key):
    indexed = {r[0]: r[1] for r in rows(key, "files.tsv")}
    scope = json.loads((idx_dir(key) / "meta.json").read_text())["scope"]
    now = current_blobs(key, scope)
    suffix = tuple({Path(p).suffix for p in indexed})
    now = {p: b for p, b in now.items() if p.endswith(suffix)}
    changed = sorted(p for p in indexed if p in now and now[p] != indexed[p])
    added = sorted(p for p in now if p not in indexed)
    removed = sorted(p for p in indexed if p not in now)
    return changed, added, removed


def cmd_status(a):
    for key in keys_for(a.repo):
        meta = json.loads((idx_dir(key) / "meta.json").read_text())
        changed, added, removed = stale_files(key)
        head = git(key, "rev-parse", "HEAD").strip()
        print(f"{REPOS[key]}: index of {meta['commit'][:10]} ({meta['created']}), "
              f"HEAD {head[:10]}, {meta['stats']}")
        for label, lst in (("changed", changed), ("new", added), ("deleted", removed)):
            if lst:
                more = f" (+{len(lst) - 15} more)" if len(lst) > 15 else ""
                print(f"  {label} since index: {' '.join(lst[:15])}{more}")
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
    by_callee, by_caller = defaultdict(list), defaultdict(list)
    for r in rows("fw", "callgraph.tsv"):
        caller, cdef, callee, tdef, site, var = (r + [""] * 6)[:6]
        by_callee[callee].append((caller, cdef, site, var))
        by_caller[caller].append((callee, tdef, site, var))
    return by_callee, by_caller


def other_refs(name, edges):
    """Count source references that are not calls in the graph (pointers, tables)."""
    out = git("fw", "grep", "-n", "-w", "-e", name, "--", "keyboards/polykybd", "modules/polykybd",
              "quantum", "tmk_core", check=False)
    sites = {s for *_, s, _ in edges}
    refs = []
    for line in out.splitlines():
        f, ln, text = line.split(":", 2)
        if f"{f}:{ln}" in sites or re.match(r"\s*(//|\*)", text):
            continue
        if re.search(rf"\b{re.escape(name)}\s*\(", text) and not re.search(r"[=,{]\s*&?" + re.escape(name) + r"\b\s*[,;}]", text):
            continue  # a call or the definition/declaration
        refs.append(f"{f}:{ln}: {text.strip()[:100]}")
    return refs


def cmd_callers(a):
    if a.repo != "host" and ensure("fw"):
        by_callee, _ = fw_graph()
        edges = by_callee.get(a.name, [])
        for caller, cdef, site, var in sorted(edges):
            print(f"fw\t{caller}\t{site}\t{var}")
        refs = other_refs(a.name, edges)
        if refs:
            print(f"fw\t{len(refs)} non-call reference(s), e.g. function pointers or tables:")
            for r in refs[:10]:
                print(f"fw\t  {r}")
    if a.repo != "fw" and ensure("host"):
        tail = a.name.split(".")[-1]
        for callee, caller, site in rows("host", "calls.tsv"):
            if callee == a.name or callee.endswith("." + tail) or callee == tail:
                print(f"host\t{caller}\t{site}\t{callee}")


def cmd_callees(a):
    ensure("fw") or die("no firmware index")
    _, by_caller = fw_graph()
    for callee, tdef, site, var in sorted(by_caller.get(a.name, []), key=lambda e: e[2]):
        print(f"{site}\t{callee}\t{tdef}\t{var}")


def cmd_impact(a):
    ensure("fw") or die("no firmware index")
    by_callee, _ = fw_graph()
    seen, frontier, roots = {a.name: 0}, [a.name], set()
    for depth in range(1, a.depth + 1):
        nxt = []
        for fn in frontier:
            callers = by_callee.get(fn, [])
            if not callers:
                roots.add(fn)
            for caller, cdef, site, var in callers:
                if caller not in seen:
                    seen[caller] = depth
                    nxt.append(caller)
                    print(f"{'  ' * depth}{caller}  ({cdef or '?'}) -> {fn} at {site} [{var}]")
        frontier = nxt
    roots |= {f for f in frontier if by_callee.get(f)}
    entry = sorted(f for f in seen if ENTRY_HINT.search(f))
    print(f"# {len(seen) - 1} functions reach {a.name}; no direct caller "
          f"(an entry point, or called through a pointer: check `pkx.py callers`): "
          f"{', '.join(sorted(r for r in roots if r != a.name)) or '-'}")
    if entry:
        print(f"# entry points / hooks on the way: {', '.join(entry)}")
    if len(frontier) and a.depth:
        print(f"# stopped at depth {a.depth}; raise --depth to go further")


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
    ensure("host") or die("no host index")
    for mod, target, names, at in rows("host", "imports.tsv"):
        if target == a.module or target.startswith(a.module + ".") or \
                (names and f"{target}.{names}".startswith(a.module)):
            print(f"{mod}\t{at}\t{target}{(' : ' + names) if names else ''}")


def cmd_pre(a):
    ensure("fw") or die("no firmware index")
    src = src_dir("fw")
    f = os.path.relpath(os.path.abspath(a.file), src) if os.path.isabs(a.file) or \
        Path(a.file).exists() and not a.file.startswith("keyboards") else a.file
    cc = idx_dir("fw") / "compile_commands" / f"{a.variant}.json"
    db = json.loads(cc.read_text())
    entry = next((e for e in db if e["file"] == f or e["file"].endswith("/" + f)), None)
    if entry is None:
        die(f"{f} is not a translation unit of {a.variant}. Headers: run `pre` on a .c that includes it.")
    args = list(entry["arguments"])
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
    gen = re.search(r"\.build/obj_[^/]+/src", " ".join(clean))
    if gen and not (src / gen.group(0)).is_dir():
        # The generated headers (info_config.h ...) exist only after a build.
        sys.path.insert(0, str(HERE))
        from build_index import C_VARIANTS
        cmd = ["qmk", "compile", "-kb", f"polykybd/{a.variant}", "-km", "default"]
        for e in C_VARIANTS[a.variant]:
            cmd += ["-e", e]
        print(f"[pkx] {gen.group(0)} is missing, running {' '.join(cmd)}", file=sys.stderr)
        env = dict(os.environ, QMK_HOME=str(src))
        env["PATH"] = "/root/.qmk_venv/bin:" + env.get("PATH", "")
        subprocess.run(cmd, cwd=src, env=env, check=True, stdout=subprocess.DEVNULL)
    r = subprocess.run(clean + ["-E", "-Wno-error"], cwd=entry["directory"],
                       capture_output=True, text=True)
    if r.returncode:
        die(r.stderr[-2000:])
    lo, hi = 0, 10 ** 9
    if a.lines:
        lo, hi = (int(x) for x in a.lines.split("-"))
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
    keys = [a.repo] if a.repo else list(REPOS)
    for key in keys:
        cmd = [sys.executable, str(HERE / "build_index.py"), "--repo", REPOS[key],
               "--src", str(src_dir(key)), "--out", str(idx_dir(key))]
        if key == "fw" and a.variants is not None:
            cmd += ["--variants", a.variants]
        env = dict(os.environ)
        if key == "fw":
            env.setdefault("QMK_HOME", str(src_dir(key)))
            env["PATH"] = "/root/.qmk_venv/bin:" + env.get("PATH", "")
        subprocess.run(cmd, check=True, env=env, stdout=subprocess.DEVNULL)
        if key == "fw":
            for cc in (idx_dir(key) / "compile_commands").glob("*.json"):
                cc.write_text(cc.read_text().replace(ROOT_MARK, str(src_dir(key))))
        print(f"[pkx] built {idx_dir(key)}", file=sys.stderr)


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
    add("importers", cmd_importers, (["module"], {}), repo=False)
    add("pre", cmd_pre, (["file"], {}), (["--variant"], {"default": "split72"}),
        (["--lines"], {"help": "A-B, source line range"}), repo=False)
    add("fetch", cmd_fetch)
    add("build", cmd_build, (["--variants"], {"help": "fw: comma list, empty = no call graph"}))
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        pass
