"""Resolve firmware calls through function pointers, for build_index.py.

gcc's call graph has an "(indirect)" edge for each call through a pointer and
no edge to the function that runs. This module parses each translation unit
with libclang and gives every pointer a "slot":

    field:<struct>.<field>    the pointer is a struct field (ops tables, cmd->fn)
    var:<name>                a global variable or a global array
    local:<function>.<name>   a local variable
    param:<function>#<index>  a function parameter (callbacks)

A static function or file-scope variable gets `@<file>` after its name, so two
static functions with the same name in different files have separate slots.

It records where each function's address is stored into a slot (initializers,
assignments, arguments) and which slot each indirect call reads. An indirect
call then gets an edge to every function stored in its slot. A slot that is
filled from another slot (a parameter passed on, a field copied into a
variable) takes the other slot's functions too. The result is a superset: a
call through io->press lists every function ever stored in that field.
"""

import ctypes
import os
import sys
from collections import defaultdict

try:
    import clang.cindex as ci
except ImportError:  # reported by build_index.py
    ci = None

K = ci.CursorKind if ci else None


_OK = None


def available():
    """True when the binding imports and its native library loads."""
    global _OK
    if _OK is None:
        try:
            _OK = ci is not None and ci.Index.create() is not None
        except Exception:   # libclang.so missing or wrong version
            _OK = False
    return _OK


def _strip(c):
    """Skip parens, implicit casts, casts and `*`/`&` around an expression."""
    while c is not None:
        kids = list(c.get_children())
        if c.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.CSTYLE_CAST_EXPR,
                      K.COMPOUND_LITERAL_EXPR) and kids:
            c = kids[-1]
        elif c.kind == K.UNARY_OPERATOR and kids and _op(c) in ("*", "&"):
            c = kids[0]
        else:
            return c
    return c


def _op(c):
    toks = [t.spelling for t in c.get_tokens()]
    return toks[0] if toks else ""


ALIASES = {}   # "anon@file:line" -> typedef name, filled while parsing


def _rel(path):
    """`path` relative to PK_SRC_ROOT, normalized (`./r.c` and `r.c` are one file)."""
    root = os.environ.get("PK_SRC_ROOT", "")
    path = os.path.normpath(path)
    if not root:
        return path
    root = os.path.normpath(root).rstrip("/") + "/"
    return path[len(root):] if root != "/" and path.startswith(root) else path


def _name(d):
    """d's name, with `@<file>` when it has internal linkage (static)."""
    if d.linkage == ci.LinkageKind.INTERNAL:
        # A static declaration in a header names the file of the definition.
        d = d.get_definition() or d
        if d.location.file is not None:
            return f"{d.spelling}@{_rel(d.location.file.name)}"
    return d.spelling


def _record_name(t):
    """A stable name for the struct a field belongs to (the typedef for an anonymous one)."""
    shown = None
    while True:
        if t.kind == ci.TypeKind.POINTER:
            t = t.get_pointee()
        elif t.kind in (ci.TypeKind.CONSTANTARRAY, ci.TypeKind.INCOMPLETEARRAY):
            t = t.element_type
        elif t.kind == ci.TypeKind.ELABORATED:
            t = t.get_named_type()
        elif t.kind == ci.TypeKind.TYPEDEF:
            shown = shown or t.get_typedef_name()
            nxt = t.get_declaration().underlying_typedef_type
            if nxt.kind in (ci.TypeKind.POINTER,):
                shown = None
            t = nxt
        else:
            break
    decl = t.get_canonical().get_declaration()
    tag = decl.spelling if decl is not None else ""
    if tag and "(unnamed" not in tag and "(anonymous" not in tag:
        return tag
    loc = decl.location if decl is not None else None
    key = f"anon@{_rel(loc.file.name)}:{loc.line}" if loc is not None and loc.file else "anon"
    if shown:
        ALIASES[key] = shown
    return key


def slot_of(expr):
    """The slot an lvalue / callee expression reads, or None."""
    e = _strip(expr)
    if e is None:
        return None
    if e.kind == K.ARRAY_SUBSCRIPT_EXPR:
        kids = list(e.get_children())
        return slot_of(kids[0]) if kids else None
    if e.kind == K.MEMBER_REF_EXPR:
        kids = list(e.get_children())
        if not kids:
            return None
        return f"field:{_record_name(kids[0].type)}.{e.spelling}"
    if e.kind == K.DECL_REF_EXPR and e.referenced is not None:
        d = e.referenced
        if d.kind == K.PARM_DECL:
            fn = d.semantic_parent
            if fn is not None and fn.kind == K.FUNCTION_DECL:
                for i, a in enumerate(fn.get_arguments()):
                    if a == d:
                        return f"param:{_name(fn)}#{i}"
            return None
        if d.kind == K.VAR_DECL:
            if d.semantic_parent is not None and d.semantic_parent.kind == K.FUNCTION_DECL:
                return f"local:{_name(d.semantic_parent)}.{d.spelling}"
            return f"var:{_name(d)}"
    return None


def _value(expr):
    """('fn', name) for a function address, ('slot', s) for a pointer read, else None."""
    e = _strip(expr)
    if e is None:
        return None
    if e.kind == K.DECL_REF_EXPR and e.referenced is not None and \
            e.referenced.kind == K.FUNCTION_DECL:
        return ("fn", _name(e.referenced))
    if e.kind == K.CONDITIONAL_OPERATOR:
        kids = list(e.get_children())
        vals = [_value(k) for k in kids[1:]]
        vals = [v for v in vals if v]
        return ("many", vals) if vals else None
    s = slot_of(e)
    return ("slot", s) if s else None


def _is_fnptr(t):
    t = t.get_canonical()
    while t.kind in (ci.TypeKind.CONSTANTARRAY, ci.TypeKind.INCOMPLETEARRAY):
        t = t.element_type.get_canonical()
    return t.kind == ci.TypeKind.POINTER and \
        t.get_pointee().get_canonical().kind in (ci.TypeKind.FUNCTIONPROTO,
                                                 ci.TypeKind.FUNCTIONNOPROTO)


def _holds_fnptr(t):
    """Whether a value of type `t` can hold a function pointer, at any depth."""
    t = t.get_canonical()
    if t.kind in (ci.TypeKind.CONSTANTARRAY, ci.TypeKind.INCOMPLETEARRAY):
        return _holds_fnptr(t.element_type)
    if t.kind == ci.TypeKind.RECORD:
        return any(_holds_fnptr(f.type) for f in t.get_fields())
    return _is_fnptr(t)


class Collector:
    def __init__(self, root):
        self.root = root.rstrip("/") + "/"
        self.sources = set()   # (slot, kind, value, where)
        # (file:line:column, function, slot, callee column, (first line, last line,
        # first column) of the outermost expression around the call, and the line
        # and column where gcc reports the outermost call around it)
        self.sites = set()
        self.fn = ""
        self.stmt = None
        self.anchor = None

    def where(self, c, col=False):
        loc = c.location
        if loc is None:
            return ""
        if loc.file is None:
            return ""
        f = loc.file.name
        if f.startswith(self.root):
            f = f[len(self.root):]
        w = f"{os.path.normpath(f)}:{loc.line}"
        return f"{w}:{loc.column}" if col else w

    def add(self, slot, val, c):
        if not slot or not val:
            return
        if val[0] == "many":
            for v in val[1]:
                self.add(slot, v, c)
            return
        self.sources.add((slot, val[0], val[1], self.where(c)))

    def init_list(self, il, slot_prefix_type=None, var_slot=None):
        """Walk an initializer list; record functions stored in fields or array cells."""
        t = il.type.get_canonical()
        if not _holds_fnptr(t):
            return   # a data table: reading the tokens of thousands of rows takes minutes
        kids = list(il.get_children())
        if t.kind == ci.TypeKind.RECORD:
            fields = list(t.get_fields())
            names = [f.spelling for f in fields]
            rec = _record_name(il.type)
            pos = 0
            inner = None   # (fields, index, record) after a `.a.b = x` designator
            for k in kids:
                # libclang lists the children in source order. A designated
                # child (`.b = fb`) names its field; a positional one takes the
                # field after the previous one, as in C. After `.a.b = x`, the
                # next positional value goes to the field after a.b, then after a.
                path = _designator(k)
                if not path and inner and inner[1] + 1 < len(inner[0]):
                    inner = (inner[0], inner[1] + 1, inner[2])
                    g = inner[0][inner[1]]
                    self.init_value(k, f"field:{inner[2]}.{g.spelling}", g.type)
                    continue
                inner = None
                if path and path[0] in names:
                    pos = names.index(path[0])
                if pos >= len(fields):
                    break
                f, frec = fields[pos], rec
                for name in path[1:]:   # `.inner.fn = x` stores into inner's field fn
                    subs = list(f.type.get_canonical().get_fields())
                    sub = [g.spelling for g in subs]
                    if name not in sub:
                        break
                    frec, f = _record_name(f.type), subs[sub.index(name)]
                    inner = (subs, sub.index(name), frec)
                self.init_value(k, f"field:{frec}.{f.spelling}", f.type)
                pos += 1
        elif t.kind in (ci.TypeKind.CONSTANTARRAY, ci.TypeKind.INCOMPLETEARRAY):
            et = t.element_type
            for k in kids:
                path = _designator(k)
                if path and et.get_canonical().kind == ci.TypeKind.RECORD:
                    # `[1].fn = f` stores f in field fn of the element.
                    f, frec = None, _record_name(et)
                    fields = list(et.get_canonical().get_fields())
                    for name in path:
                        sub = [g.spelling for g in fields]
                        if name not in sub:
                            f = None
                            break
                        if f is not None:
                            frec = _record_name(f.type)
                        f = fields[sub.index(name)]
                        fields = list(f.type.get_canonical().get_fields())
                    if f is not None:
                        self.init_value(k, f"field:{frec}.{f.spelling}", f.type)
                    continue
                self.init_value(k, var_slot, et)

    def init_value(self, k, slot, ftype):
        ks = _strip(k)
        if ks is not None and ks.kind == K.INIT_LIST_EXPR:
            self.init_list(ks, var_slot=slot)
        elif slot and _is_fnptr(ftype):
            self.add(slot, _value(k), k)

    def visit(self, c):
        for ch in c.get_children():
            self.node(ch)

    def node(self, c):
        if self.stmt is None and c.kind.is_expression():
            # gcc can report a call inside a multiline expression at the line
            # where the outermost expression starts. Record where it starts and ends.
            self.stmt = (c.extent.start.line, c.extent.end.line, c.extent.start.column)
            try:
                self._node(c)
            finally:
                self.stmt = None
            return
        self._node(c)

    def _node(self, c):
        k = c.kind
        if k == K.FUNCTION_DECL and c.is_definition():
            outer, self.fn = self.fn, c.spelling
            self.visit(c)
            self.fn = outer
            return
        if k == K.VAR_DECL:
            kids = list(c.get_children())
            init = kids[-1] if kids else None
            slot = slot_of_decl(c)
            if init is not None:
                ini = _strip(init)
                if ini is not None and ini.kind == K.INIT_LIST_EXPR:
                    self.init_list(ini, var_slot=slot)
                elif _is_fnptr(c.type):
                    self.add(slot, _value(init), init)
        elif k == K.BINARY_OPERATOR and _assign_op(c):
            kids = list(c.get_children())
            if len(kids) == 2 and _is_fnptr(kids[0].type):
                self.add(slot_of(kids[0]), _value(kids[1]), c)
            elif len(kids) == 2:
                rhs = _strip(kids[1])
                if rhs is not None and rhs.kind == K.INIT_LIST_EXPR:
                    self.init_list(rhs, var_slot=slot_of(kids[0]))
        elif k == K.CALL_EXPR and self.anchor is None:
            # gcc reports every call in the callee or the arguments of a call at
            # that call: `a(b(c()))` three times at `a`, `get()(x)` twice at `get`.
            self.anchor = _gcc_pos(c)
            try:
                self._node(c)
            finally:
                self.anchor = None
            return
        elif k == K.CALL_EXPR:
            kids = list(c.get_children())
            ref = c.referenced
            if ref is not None and ref.kind == K.FUNCTION_DECL:
                for i, a in enumerate(c.get_arguments()):
                    if _is_fnptr(a.type):
                        self.add(f"param:{_name(ref)}#{i}", _value(a), a)
            elif kids:
                # Every indirect call, also in QMK core: its target can be our code.
                slot = slot_of(kids[0])
                if slot is None and _value(kids[0]) is not None:
                    # `(flag ? a : b)(x)`: a slot of its own for this call, which
                    # gets the functions and slots of both arms.
                    slot = f"expr:{self.where(c, col=True)}"
                    self.add(slot, _value(kids[0]), c)
                slot = slot or "?"
                # gcc reports `(s->fn)(x)` at `s`, the start of the callee inside
                # the parentheses; clang's call starts at `(`. Keep both columns.
                callee = _strip(kids[0])
                ccol = callee.extent.start.column if callee is not None else 0
                lines = (self.stmt or ()) + (self.anchor or ())
                self.sites.add((self.where(c, col=True), self.fn, slot, ccol, lines))
                for i, a in enumerate(c.get_arguments()):
                    if _is_fnptr(a.type):
                        # resolve() passes it on to parameter i of each target.
                        self.add(f"args:{slot}#{i}", _value(a), a)
        self.visit(c)


def _gcc_pos(call):
    """(line, column) where gcc's call graph reports `call`.

    gcc reports a call at the start of its callee: `s->fn(x)` at `s`, `d(x)` at
    `d`. A callee in parentheses it reports at the operator inside them:
    `(s->fn)(x)` at `->`, `(*fp)(x)` at `*`.
    """
    kids = list(call.get_children())
    e, paren = (kids[0] if kids else call), False
    while e.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR, K.CSTYLE_CAST_EXPR):
        paren = paren or e.kind == K.PAREN_EXPR
        ch = list(e.get_children())
        if not ch:
            break
        e = ch[-1]
    loc = e.extent.start
    if paren and e.kind == K.MEMBER_REF_EXPR:
        toks = list(e.get_tokens())
        if len(toks) >= 2 and toks[-2].spelling in ("->", "."):
            loc = toks[-2].location
    return (loc.line, loc.column)


def _designator(k):
    """['inner', 'fn'] for a `.inner.fn = x` initializer, [] for a positional one."""
    toks = [x.spelling for x in k.get_tokens()]
    path, i = [], 0
    if toks and toks[0] == "[":   # `[1].fn = f`: skip the array index
        depth = 0
        for i, x in enumerate(toks):
            depth += (x == "[") - (x == "]")
            if depth == 0:
                break
        i += 1
    while i + 1 < len(toks) and toks[i] == ".":
        path.append(toks[i + 1])
        i += 2
    return path if i < len(toks) and toks[i] == "=" else []


_BINOP = []


def _binop(c):
    """The operator of a binary operator cursor (`=`, `+`), or None when the
    libclang library has no clang_getCursorBinaryOperatorKind (before 17)."""
    if not _BINOP:
        lib = ci.conf.lib
        try:
            kind, spell = lib.clang_getCursorBinaryOperatorKind, \
                lib.clang_getBinaryOperatorKindSpelling
        except AttributeError:
            _BINOP.append(None)
        else:
            kind.argtypes, kind.restype = [ci.Cursor], ctypes.c_int
            spell.argtypes, spell.restype = [ctypes.c_int], ci._CXString
            spell.errcheck = ci._CXString.from_result
            _BINOP.append(lambda x: spell(kind(x)))
    return _BINOP[0](c) if _BINOP[0] else None


def _assign_op(c):
    kids = list(c.get_children())
    if len(kids) != 2:
        return False
    op = _binop(c)
    if op is not None:
        return op == "="   # also inside a macro, where the tokens below are wrong
    toks = [t.spelling for t in c.get_tokens()]
    lhs = list(kids[0].get_tokens())
    return len(toks) > len(lhs) and toks[len(lhs)] == "="


def slot_of_decl(d):
    if d.semantic_parent is not None and d.semantic_parent.kind == K.FUNCTION_DECL:
        return f"local:{_name(d.semantic_parent)}.{d.spelling}"
    return f"var:{_name(d)}"


def clang_args(entry):
    """The gcc command of a compile_commands entry, made usable for libclang."""
    if "arguments" in entry:
        args = list(entry["arguments"])
    else:
        import shlex
        args = shlex.split(entry["command"])
    # Only the source file goes (`./r.c` and `r.c` are the same file); options
    # after it (qmk appends gcc's -isystem dirs and predefined macros there) are kept.
    d = entry.get("directory", "")
    src = os.path.normpath(os.path.join(d, entry["file"]))
    for i, a in enumerate(args[1:], 1):
        if not a.startswith("-") and os.path.normpath(os.path.join(d, a)) == src:
            del args[i]
            break
    out, skip = ["--target=thumbv6m-none-eabi", "-w", "-Wno-error"], False
    drop_next = {"-o", "-MF", "-MT", "-MQ"}
    for a in args[1:]:
        if skip:
            skip = False
            continue
        if a in drop_next:
            skip = True
            continue
        if a.startswith(("-mcpu", "-mthumb", "-mno-", "-Wl,", "-Wa,", "-fno-builtin-printf", "-M")) \
                or a in ("-c",):
            continue
        out.append(a)
    return out


def parse_tu(entry, root, scope):
    idx = ci.Index.create()
    try:
        tu = idx.parse(os.path.join(entry["directory"], entry["file"]),
                       args=clang_args(entry),
                       options=0)
    except ci.TranslationUnitLoadError as e:
        return set(), set(), {"__error__": str(e)}
    os.environ["PK_SRC_ROOT"] = root
    col = Collector(root)
    col.visit(tu.cursor)
    out = dict(ALIASES)
    errs = [d for d in tu.diagnostics if d.severity >= ci.Diagnostic.Error]
    if errs:
        # clang rejects some GCC-only code; the declarations it drops are missing here.
        out["__diag__"] = f"{len(errs)} clang error(s), first: {errs[0].spelling} at {col.where(errs[0])}"
        # The files that hold the rejected code, headers included.
        out["__diag_files__"] = " ".join(sorted({col.where(d).rpartition(":")[0] for d in errs} - {""}))
    return col.sources, col.sites, out


def _worker(args):
    entry, root, scope = args
    # The compile command's relative -I and -include paths start at its directory.
    os.chdir(entry["directory"])
    return parse_tu(entry, root, scope)


def resolve(db, root, scope, jobs=None):
    """Parse every TU of a compile database. Returns (targets, sites, sources, errors).

    targets: slot -> {function}, closed over slot-to-slot copies.
    sites:   {(file:line:column, function, slot, callee column, (first line, last line,
              first column) of the outermost expression around the call)} of every
              indirect call.
    sources: {(slot, kind, value, where)} as recorded.
    errors:  [(translation unit, message, files with clang errors)].
    """
    import concurrent.futures
    sources, sites, errors, aliases = set(), set(), [], {}
    with concurrent.futures.ProcessPoolExecutor(jobs or os.cpu_count() or 2) as pool:
        for (src, st, al), e in zip(pool.map(_worker, [(e, root, scope) for e in db]), db):
            sources |= src
            sites |= st
            files = al.pop("__diag_files__", "")
            for key in ("__error__", "__diag__"):
                if key in al:
                    errors.append((e["file"], al.pop(key), files))
            aliases.update(al)

    def named(slot):
        for key, name in aliases.items():
            slot = slot.replace(key + ".", name + ".")
        return slot
    sources = {(named(a), b, named(c) if b == "slot" else c, d) for a, b, c, d in sources}
    sites = {(a, b, named(c), d, e) for a, b, c, d, e in sites}
    direct = defaultdict(set)
    copies = defaultdict(set)
    passed = defaultdict(set)   # (call slot, index) -> {(kind, value)} of indirect-call arguments
    for slot, kind, value, _ in sources:
        if slot.startswith("args:"):
            call, _, i = slot[5:].rpartition("#")
            passed[(call, i)].add((kind, value))
        elif kind == "fn":
            direct[slot].add(value)
        elif kind == "slot":
            copies[slot].add(value)

    def close(slot):
        """The functions stored in `slot` or in any slot copied into it."""
        out, seen, todo = set(), {slot}, [slot]
        while todo:   # no recursion: a long chain of copies cannot overflow the stack
            s = todo.pop()
            out |= direct.get(s, set())
            for other in copies.get(s, ()):
                if other not in seen:
                    seen.add(other)
                    todo.append(other)
        return out

    def close_all():
        return {slot: close(slot) for slot in set(direct) | set(copies) |
                {s for _, _, s, _, _ in sites} | {c for c, _ in passed}}
    # An argument of an indirect call goes to that parameter of every target.
    # A new parameter value can add targets to another call, so repeat.
    while True:
        targets, grew = close_all(), False
        for (call, i), vals in passed.items():
            for fn in targets.get(call, ()):
                for kind, value in vals:
                    into = direct if kind == "fn" else copies
                    if value not in into[f"param:{fn}#{i}"]:
                        into[f"param:{fn}#{i}"].add(value)
                        grew = True
        if not grew:
            return targets, sites, sources, errors


if __name__ == "__main__":
    import json
    db = json.load(open(sys.argv[1], encoding="utf-8"))
    root = sys.argv[2]
    only = sys.argv[3] if len(sys.argv) > 3 else None
    if only:
        db = [e for e in db if e["file"].endswith(only)]
    t, s, src, err = resolve(db, root, ("keyboards/polykybd/", "modules/polykybd/"))
    for where, fn, slot, _, _ in sorted(s):
        print(f"{where}\t{fn}\t{slot}\t{','.join(sorted(t.get(slot, ()))) or '-'}")
    print(len(err), "errors", err, file=sys.stderr)
