"""Tests for build_index.py. Run: python3 -m unittest scripts/code_index/test_build_index.py"""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_index as bi  # noqa: E402
import fnptr  # noqa: E402
import pkx  # noqa: E402

FIXTURE = {
    # a.c: its own static helper, and a weak hook that it calls itself.
    "a.c": "static void helper(void) {}\nvoid from_a(void) { helper(); }\n"
           "__attribute__((weak)) void hook(void) {}\nvoid core(void) { hook(); }\n",
    # b.c: the global helper, and the hook that overrides a.c's weak one.
    "b.c": "void helper(void) {}\nvoid hook(void) {}\n",
    # c.c: calls the global helper and hook from outside.
    "c.c": "extern void helper(void);\nextern void hook(void);\n"
           "void from_c(void) { helper(); }\nvoid user(void) { hook(); }\n",
}


@unittest.skipUnless(shutil.which("gcc") and shutil.which("nm"), "gcc or nm not installed")
class CalleeDefsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        defs, statics, calls = {}, set(), []
        with tempfile.TemporaryDirectory() as tmp:
            for i, (name, text) in enumerate(FIXTURE.items()):
                (Path(tmp) / name).write_text(text)
                entry = {"directory": tmp, "file": name, "arguments": ["gcc", "-O0", "-c", name]}
                ci, _, err, local = bi.callgraph_tu(entry, tmp, i)
                assert ci is not None, err
                nodes, edges = bi.parse_ci(ci, tmp)
                for fn, loc, is_def, _ in nodes.values():
                    if is_def:
                        defs.setdefault(fn, set()).add(loc)
                        if fn in local:
                            statics.add((fn, loc))
                for s, t, _ in edges:
                    callee, loc, is_def, _ = nodes[t]
                    tl = loc if is_def and callee in local else ""
                    calls.append((nodes[s][0], callee, tl))
        cls.got = {caller: bi.callee_defs(callee, tl, defs, statics)
                   for caller, callee, tl in calls}

    def test_static_call_stays_in_its_file(self):
        self.assertEqual(self.got["from_a"], ["a.c:1"])

    def test_global_call_does_not_reach_a_static_of_the_same_name(self):
        self.assertEqual(self.got["from_c"], ["b.c:1"])

    def test_call_to_a_weak_function_reaches_the_override(self):
        # gcc titles the weak hook "a.c:hook" like a static one; nm says W.
        self.assertEqual(self.got["core"], ["a.c:3", "b.c:2"])
        self.assertEqual(self.got["user"], ["a.c:3", "b.c:2"])



class ParseNmTest(unittest.TestCase):
    def test_a_local_clone_does_not_make_its_global_function_static(self):
        nm = ("hook T 0 10\nhook.part.0 t 10 4\nhelper t 20 4\n"
              "only_clone.constprop.0 t 30 4\nweak_hook W 40 4\n")
        self.assertEqual(bi.parse_nm(nm), {"helper", "only_clone"})


class TargetDefsTest(unittest.TestCase):
    DEFS = {"helper": {"a.c:3", "b.c:7"}}
    STATICS = {("helper", "a.c:3")}

    def test_static_target_takes_its_own_file(self):
        self.assertEqual(bi.target_defs("helper@a.c", "", self.DEFS, self.STATICS),
                         ("helper", ["a.c:3"]))

    def test_static_target_without_a_definition_has_none(self):
        # gcc failed on c.c: the global helper in b.c is another function.
        self.assertEqual(bi.target_defs("helper@c.c", "", self.DEFS, self.STATICS),
                         ("helper", []))

    def test_plain_target_takes_the_global_definitions(self):
        self.assertEqual(bi.target_defs("helper", "", self.DEFS, self.STATICS),
                         ("helper", ["b.c:7"]))


class EdgeRowsTest(unittest.TestCase):
    def test_static_target_takes_the_definition_of_each_variant(self):
        # split72 and split42 compile the static cb in s.c at other lines.
        s = "keyboards/polykybd/s.c"
        vdefs = {"v1": {"cb": {f"{s}:3"}}, "v2": {"cb": {f"{s}:9"}}}
        defs = {"cb": {f"{s}:3", f"{s}:9"}}
        statics = {("cb", f"{s}:3"), ("cb", f"{s}:9")}
        edges = {("run", f"{s}:1", f"cb@{s}", "", f"{s}:2", "var:p"): {"v1"},
                 ("go", f"{s}:5", f"cb@{s}", "", f"{s}:6", "var:p"): {"v1", "v2"}}
        rows = bi.edge_rows(edges, defs, vdefs, statics, ["v1", "v2"])
        self.assertEqual(rows, [("go", f"{s}:5", "cb", f"{s}:3", f"{s}:6", "v1", "var:p"),
                                ("go", f"{s}:5", "cb", f"{s}:9", f"{s}:6", "v2", "var:p"),
                                ("run", f"{s}:1", "cb", f"{s}:3", f"{s}:2", "v1", "var:p")])


class ResolvedAtTest(unittest.TestCase):
    # file:line -> [(slot, targets, function, clang call column, callee column,
    #                (first line, last line, first column) of the outermost expression)]
    R = {"x.c:5": [("field:ops.a", ["fa"], "run", 33, 33, (5, 5, 12)),
                   ("field:ops.b", ["fb"], "run", 43, 43, (5, 5, 12))],
         "x.c:6": [("field:ops.a", ["fa"], "run2", 34, 36, (6, 6, 12))],
         "x.c:7": [("field:ops.a", ["fa"], "mixed", 5, 5, (7, 7, 5))],
         "x.c:8": [("field:ops.b", ["fb"], "mixed", 9, 9, (7, 8, 13))],
         "x.c:10": [("var:a", ["fa"], "outer", 9, 9, (9, 11, 12))],
         "x.c:11": [("var:b", ["fb"], "outer", 9, 9, (9, 11, 12))],
         "x.c:25": [("var:c", ["fc"], "long", 9, 9, (20, 26, 12))],
         "x.c:30": [("var:d", ["fd"], "long", 9, 9, (30, 30, 12))],
         # return outer(a(),\n b());  outer is a direct call at column 12.
         "x.c:40": [("var:a", ["fa"], "same", 18, 18, (40, 41, 12))],
         "x.c:41": [("var:b", ["fb"], "same", 9, 9, (40, 41, 12))],
         # return outer(\n inner());  both through pointers, outer at column 12.
         "x.c:50": [("var:outer", ["fo"], "nested", 12, 12, (50, 51, 12))],
         "x.c:51": [("var:inner", ["fi"], "nested", 9, 9, (50, 51, 12))],
         # return 1 + a(\n b(1));  gcc reports both at a (70:16), the outermost
         # call; the expression starts at 70:12.
         "x.c:70": [("var:a", ["fa"], "anch", 16, 16, (70, 71, 12, 70, 16))],
         "x.c:71": [("var:b", ["fb"], "anch", 9, 9, (70, 71, 12, 70, 16))],
         # (s->fn)(1) + a(2);  gcc reports the first call at -> (75:14).
         "x.c:75": [("field:s.fn", ["ff"], "par", 12, 13, (75, 75, 12, 75, 14)),
                    ("var:a", ["fa"], "par", 25, 25, (75, 75, 12, 75, 25))],
         # s->a(1) + s->b(2);  one expression on one line, each call its own column.
         "x.c:60": [("field:ops.a", ["fa"], "sum", 5, 5, (60, 60, 5)),
                    ("field:ops.b", ["fb"], "sum", 17, 17, (60, 60, 5))]}

    def test_two_calls_on_one_line_get_their_own_slot(self):
        self.assertEqual(bi.resolved_at(self.R, "x.c:5:33", "run"), [("field:ops.a", ["fa"])])
        self.assertEqual(bi.resolved_at(self.R, "x.c:5:43", "run"), [("field:ops.b", ["fb"])])

    def test_gcc_column_inside_parentheses(self):
        # (s->a)(1): clang's call starts at 34, gcc reports the callee at 36.
        self.assertEqual(bi.resolved_at(self.R, "x.c:6:36", "run2"), [("field:ops.a", ["fa"])])

    def test_mixed_line_does_not_take_the_previous_call(self):
        # x->a(); printf("%d",\n x->b());  gcc reports b at printf (7:13).
        self.assertEqual(bi.resolved_at(self.R, "x.c:7:5", "mixed"), [("field:ops.a", ["fa"])])
        self.assertEqual(bi.resolved_at(self.R, "x.c:7:13", "mixed"), [("field:ops.b", ["fb"])])

    def test_calls_in_a_multiline_expression_keep_every_slot(self):
        # return outer(\n a(1),\n b(2));  gcc reports both at line 9.
        both = [("var:a", ["fa"]), ("var:b", ["fb"])]
        self.assertEqual(bi.resolved_at(self.R, "x.c:9:12", "outer"), both)

    def test_a_call_many_lines_into_the_expression(self):
        # gcc reports c() at line 20, where the expression starts; c() is on line
        # 25. d() on line 30 is another statement and does not count.
        self.assertEqual(bi.resolved_at(self.R, "x.c:20:12", "long"), [("var:c", ["fc"])])

    def test_same_line_and_later_calls_of_one_expression(self):
        # gcc reports a() and b() at outer (40:12): both slots count.
        both = [("var:a", ["fa"]), ("var:b", ["fb"])]
        self.assertEqual(bi.resolved_at(self.R, "x.c:40:12", "same"), both)

    def test_pointer_call_around_a_pointer_call_on_the_next_line(self):
        both = [("var:outer", ["fo"]), ("var:inner", ["fi"])]
        self.assertEqual(bi.resolved_at(self.R, "x.c:50:12", "nested"), both)

    def test_calls_of_one_expression_on_one_line_keep_their_own_slot(self):
        self.assertEqual(bi.resolved_at(self.R, "x.c:60:5", "sum"), [("field:ops.a", ["fa"])])
        self.assertEqual(bi.resolved_at(self.R, "x.c:60:17", "sum"), [("field:ops.b", ["fb"])])

    def test_gcc_position_of_the_outermost_call(self):
        both = [("var:a", ["fa"]), ("var:b", ["fb"])]
        self.assertEqual(bi.resolved_at(self.R, "x.c:70:16", "anch"), both)

    def test_gcc_position_of_a_parenthesized_member_call(self):
        self.assertEqual(bi.resolved_at(self.R, "x.c:75:14", "par"), [("field:s.fn", ["ff"])])
        self.assertEqual(bi.resolved_at(self.R, "x.c:75:25", "par"), [("var:a", ["fa"])])

    def test_other_function(self):
        self.assertEqual(bi.resolved_at(self.R, "x.c:5:33", "other"), [])


STATIC_FIXTURE = {
    # Two files each have a static apply() and a static cb(); a.c also passes
    # its cb to a global run().
    "a.c": "static int cb(int x) { return x; }\n"
           "static int apply(int (*f)(int)) { return f(1); }\n"
           "int run(int (*f)(int));\n"
           "int go_a(void) { return apply(cb) + run(cb); }\n",
    "b.c": "static int cb(int x) { return -x; }\n"
           "static int apply(int (*f)(int)) { return f(2); }\n"
           "int go_b(void) { return apply(cb); }\n",
    # hcb is declared static in a header and defined after its address is taken.
    "c.h": "static int hcb(int x);\n",
    "c.c": "#include \"c.h\"\n"
           "int run(int (*f)(int));\n"
           "int go_c(void) { return run(hcb); }\n"
           "static int hcb(int x) { return x; }\n",
}


@unittest.skipUnless(fnptr.available(), "libclang not installed")
class StaticSlotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in STATIC_FIXTURE.items():
                (Path(tmp) / name).write_text(text)
            # c.c is listed as ./c.c: its static functions are still named @c.c.
            db = [{"directory": tmp, "file": f"./{n}" if n == "c.c" else n,
                   "arguments": ["gcc", "-c", n]}
                  for n in STATIC_FIXTURE if n.endswith(".c")]
            cls.targets, cls.sites, cls.sources, _ = fnptr.resolve(db, tmp, "", jobs=1)

    def test_static_parameters_of_two_files_are_separate(self):
        self.assertEqual(self.targets["param:apply@a.c#0"], {"cb@a.c"})
        self.assertEqual(self.targets["param:apply@b.c#0"], {"cb@b.c"})

    def test_a_global_function_keeps_its_plain_slot(self):
        self.assertEqual(self.targets["param:run#0"], {"cb@a.c", "hcb@c.c"})

    def test_static_declared_in_a_header_is_named_by_its_definition(self):
        self.assertIn("hcb@c.c", self.targets["param:run#0"])


SLOT_FIXTURE = {
    "s.c": "struct in { int (*fn)(int); };\n"
           "struct out { int n; struct in inner; };\n"
           "struct ops { int (*a)(int); };\n"
           "int f1(int x) { return x; }\n"
           "int f2(int x) { return x; }\n"
           "int f3(int x) { return x; }\n"
           "struct out o = { .inner.fn = f1 };\n"
           "struct ops *cur;\n"
           "void set(void) { *cur = (struct ops){ .a = f2 }; }\n"
           "int each(int (*cb)(int)) { return cb(1); }\n"
           "int (*walk)(int (*)(int)) = each;\n"
           "int go(void) { return walk(f3); }\n"
           "struct two { int (*p)(int); int (*q)(int); };\n"
           "struct wrap { struct two t; int (*r)(int); };\n"
           "int f4(int x) { return x; }\n"
           "int f5(int x) { return x; }\n"
           "struct wrap w = { .t.p = f4, f5 };\n"
           "#ifdef AFTER\n"
           "int (*opt)(int) = f1;\n"
           "#else\n"
           "int (*opt)(int) = f2;\n"
           "#endif\n"
           "int sum(int a, int b);\n"
           "int multi(void) { return sum(1,\n"
           "  2 +\n"
           "  walk(f3)); }\n"
           "int (*cond_a)(int) = f1;\n"
           "int (*cond_b)(int) = f2;\n"
           "int pick(int k) { return (k ? cond_a : cond_b)(0); }\n"
           "struct cell { int (*h)(int); };\n"
           "struct cell arr[2] = { [1].h = f3 };\n"
           "union leaf { int n; int (*u)(int); };\n"
           "struct tree { int n; union leaf leaves[2]; };\n"
           "struct tree trees[1] = { { 1, { { 0 }, { .u = f4 } } } };\n",
}


@unittest.skipUnless(fnptr.available(), "libclang not installed")
class SlotSourcesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in SLOT_FIXTURE.items():
                (Path(tmp) / name).write_text(text)
            db = [{"directory": tmp, "file": n, "command": f"gcc -c {n} -DAFTER"} for n in SLOT_FIXTURE]
            cls.targets, cls.sites, _, cls.errors = fnptr.resolve(db, tmp, "", jobs=1)

    def test_command_only_entry_parses(self):
        self.assertEqual(self.errors, [])

    def test_nested_designator(self):
        self.assertEqual(self.targets.get("field:in.fn"), {"f1"})

    def test_compound_literal_assignment(self):
        self.assertEqual(self.targets.get("field:ops.a"), {"f2"})

    def test_positional_value_after_a_nested_designator(self):
        self.assertEqual(self.targets.get("field:two.p"), {"f4"})
        self.assertEqual(self.targets.get("field:two.q"), {"f5"})

    def test_options_after_the_source_file_are_kept(self):
        self.assertEqual(self.targets.get("var:opt"), {"f1"})

    def test_argument_of_an_indirect_call_reaches_the_target_parameter(self):
        self.assertEqual(self.targets.get("var:walk"), {"each"})
        self.assertEqual(self.targets.get("param:each#0"), {"f3"})

    def test_conditional_callee_gets_both_arms(self):
        slots = {s[2] for s in self.sites if s[1] == "pick"}
        self.assertEqual(len(slots), 1)
        self.assertEqual(self.targets.get(slots.pop()), {"f1", "f2"})

    def test_designated_array_element_field(self):
        self.assertEqual(self.targets.get("field:cell.h"), {"f3"})

    def test_a_function_pointer_in_an_array_and_a_union_inside_a_table(self):
        self.assertEqual(self.targets.get("field:leaf.u"), {"f4"})

    def test_a_table_without_function_pointers_is_not_read(self):
        text = ("struct row { int a; const char *s; };\n"
                "struct row data[2][2] = { { { 1, \"x\" }, { .a = 2 } } };\n"
                "struct op { int a; int (*fn)(int); };\n"
                "int f(int x) { return x; }\n"
                "struct op ops[2] = { { 1, f }, { .fn = f } };\n")
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "t.c").write_text(text)
            entry = {"directory": tmp, "file": "t.c", "arguments": ["gcc", "-c", "t.c"]}
            with unittest.mock.patch.object(fnptr, "_designator", wraps=fnptr._designator) as read:
                fnptr.parse_tu(entry, tmp, "")
        self.assertEqual({call.args[0].extent.start.line for call in read.call_args_list}, {5})

    def test_site_has_the_lines_of_the_outermost_expression(self):
        # return sum(1,\n 2 +\n walk(f3));  walk is on line 26, sum starts on 24.
        # gcc reports walk at sum, the outermost call around it (24:26).
        lines = {s[4] for s in self.sites if s[1] == "multi"}
        self.assertEqual(lines, {(24, 26, 26, 24, 26)})


GCC_POS_FIXTURE = (
    'struct s { int (*fn)(int); };\n'
    'int (*a)(int); int (*b)(int); int (*c)(int);\n'
    'int (*fp)(int); int (*arr[2])(int); int (*(*get)(void))(int);\n'
    'int d(int); int k;\n'
    'int t1(struct s *s, struct s v) {\n'
    '    k = a(b(c(1)));\n'
    '    k = (*fp)(1);\n'
    '    k = v.fn(1);\n'
    '    k = s->fn(2);\n'
    '    k = arr[k](3);\n'
    '    k = get()(4);\n'
    '    k = d(a(5));\n'
    '    k = k ? a(6) : b(7);\n'
    '    k = a(1) + d(b(2));\n'
    '    k = s\n'
    '        ->fn(3);\n'
    '    k = 1 + a(\n'
    '        b(1));\n'
    '    return (s->fn)(b(1));\n'
    '}\n'
    '#define STORE(v, e) ((v) = (e))\n'
    'void m(void) { STORE(fp, d); }\n'
)


@unittest.skipUnless(fnptr.available() and shutil.which("gcc"), "libclang or gcc not installed")
class GccPosTest(unittest.TestCase):
    """Each pointer call's predicted position is where gcc reports it."""

    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "g.c").write_text(GCC_POS_FIXTURE)
            db = [{"directory": tmp, "file": "g.c", "command": "gcc -c g.c"}]
            cls.targets, cls.sites, _, cls.errors = fnptr.resolve(db, tmp, "", jobs=1)
            subprocess.run(["gcc", "-O0", "-c", "-fcallgraph-info=su,da", "g.c"],
                           cwd=tmp, check=True)
            text = (Path(tmp) / "g.ci").read_text()
        cls.gcc = sorted((int(ln), int(col)) for ln, col in re.findall(
            r'targetname: "__indirect_call" label: "g\.c:(\d+):(\d+)"', text))

    def test_every_pointer_call_has_gcc_position(self):
        self.assertEqual(self.errors, [])
        self.assertEqual(len(self.gcc), 19)
        self.assertEqual(sorted(s[4][3:] for s in self.sites), self.gcc)

    def test_assignment_inside_a_macro_is_a_store(self):
        self.assertEqual(self.targets.get("var:fp"), {"d"})


class OtherRefsTest(unittest.TestCase):
    """`callers` searches the files clang could not parse, wherever they are."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        for rel, text in {"lib/lib8tion/trig8.h": "static fn_t t = cb;\n",
                          "quantum/q.c": "fn_t q = cb;\n"}.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text, encoding="utf-8")
        for args in (["init", "-q"], ["add", "-A"]):
            subprocess.run(["git", "-C", str(root), *args], check=True)
        cls.saved = pkx.src_dir
        pkx.src_dir = lambda key: root

    @classmethod
    def tearDownClass(cls):
        pkx.src_dir = cls.saved
        cls.tmp.cleanup()

    def test_a_header_outside_the_default_paths(self):
        refs = pkx.other_refs("cb", [], {"lib/lib8tion/trig8.h"})
        self.assertEqual(refs, ["lib/lib8tion/trig8.h:1: static fn_t t = cb;"])

    def test_no_files_means_no_search(self):
        self.assertEqual(pkx.other_refs("cb", [], set()), [])

    def test_default_paths(self):
        self.assertEqual(pkx.other_refs("cb", []), ["quantum/q.c:1: fn_t q = cb;"])

    def test_default_paths_and_extra_files(self):
        refs = pkx.other_refs("cb", [], extra=["lib/lib8tion/trig8.h"])
        self.assertEqual(sorted(refs), ["lib/lib8tion/trig8.h:1: static fn_t t = cb;",
                                        "quantum/q.c:1: fn_t q = cb;"])

    def test_an_extra_path_is_not_pathspec_magic(self):
        refs = pkx.other_refs("cb", [], extra=[":(exclude)quantum/q.c", "lib/lib8tion/trig8.h"])
        self.assertEqual(sorted(refs), ["lib/lib8tion/trig8.h:1: static fn_t t = cb;",
                                        "quantum/q.c:1: fn_t q = cb;"])


class FnptrNotesTest(unittest.TestCase):
    def notes(self, stats, errors):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "meta.json").write_text(json.dumps({"stats": stats}))
            if errors:
                (root / "fnptr_errors.tsv").write_text("split72\ta.c\terr\ta.c\n")
            saved, pkx.idx_dir = pkx.idx_dir, lambda key: root
            try:
                return pkx.fnptr_notes()
            finally:
                pkx.idx_dir = saved

    def test_index_without_libclang(self):
        notes = self.notes({"fnptr_resolved": False}, False)
        self.assertEqual(len(notes), 1)
        self.assertIn("without libclang", notes[0])

    def test_parse_errors(self):
        notes = self.notes({"fnptr_resolved": True}, True)
        self.assertEqual(len(notes), 1)
        self.assertIn("could not parse 1 translation unit", notes[0])

    def test_index_from_an_older_builder(self):
        notes = self.notes({"edges": 10}, False)
        self.assertEqual(len(notes), 1)
        self.assertIn("older build_index.py", notes[0])

    def test_complete_index(self):
        self.assertEqual(self.notes({"fnptr_resolved": True}, False), [])


class CheckoutPathsTest(unittest.TestCase):
    def test_drops_all_marker_and_paths_outside_the_checkout(self):
        self.assertEqual(pkx.checkout_paths({"(all)", "/usr/include/x.h", "../y.h",
                                             "a.c", ""}), ["a.c"])


class StoredHereTest(unittest.TestCase):
    # The graph knows only the global helper in b.c; a.c has a static helper
    # with no graph edge.
    DEFS = {"helper": {"b.c:7"}}
    STATIC = {("helper", "a.c:3")}

    def here(self, query, stored):
        ids = pkx.ids_for(query, self.DEFS)
        return pkx.stored_here(query, ids, self.DEFS, self.STATIC, stored)

    def test_bare_query_finds_a_static_store_without_edges(self):
        self.assertTrue(self.here("helper", "helper@a.c"))
        self.assertTrue(self.here("helper", "helper"))

    def test_file_query_without_a_graph_node(self):
        self.assertTrue(self.here("helper@a.c", "helper@a.c"))
        self.assertFalse(self.here("helper@a.c", "helper"))

    def test_global_query_skips_the_static_store(self):
        self.assertTrue(self.here("helper@b.c:7", "helper"))
        self.assertFalse(self.here("helper@b.c:7", "helper@a.c"))

    def test_other_name(self):
        self.assertFalse(self.here("helper", "other"))

    def test_file_query_skips_another_file_store_when_nothing_is_known(self):
        self.assertFalse(self.here("helper@c.c", "helper@d.c"))
        self.assertTrue(self.here("helper@c.c", "helper@c.c"))
        # The store has no definition line: nothing confirms line 4.
        self.assertFalse(self.here("helper@c.c:4", "helper@c.c"))

    def test_line_query_skips_a_static_at_another_line(self):
        # static.tsv has helper at a.c:3: helper@a.c:4 is another function.
        self.assertFalse(self.here("helper@a.c:4", "helper@a.c"))
        self.assertTrue(self.here("helper@a.c:3", "helper@a.c"))

    def test_bare_query_finds_a_global_store_without_a_graph_node(self):
        # cb: a static in a.c is known, the global cb has no edge (it calls
        # nothing and is only called through a pointer).
        ids = pkx.ids_for("cb", {})
        self.assertTrue(pkx.stored_here("cb", ids, {}, {("cb", "a.c:3")}, "cb"))


@unittest.skipUnless(shutil.which("gcc"), "gcc not installed")
class LocalArgsTest(unittest.TestCase):
    """A compile command recorded in the CI container (/opt/qmk) runs here."""

    def test_missing_compiler_and_include_folders(self):
        args = ["/opt/qmk/bin/gcc", "-mthumb", "-isystem", "/opt/qmk/include",
                "-isystem/opt/qmk/include-fixed", "-I/opt/qmk/x", "-Ikeyboards/polykybd",
                "-I", "lib/chibios", "-isystem", "/usr", "-I/tmp", "a.c"]
        self.assertEqual(pkx.local_args(args),
                         [shutil.which("gcc"), "-mthumb", "-Ikeyboards/polykybd", "-I",
                          "lib/chibios", "-isystem", "/usr", "-I/tmp", "a.c"])

    def test_missing_generated_folder_is_kept(self):
        # qmk compile writes it: pre needs the argument to know it must build.
        gen = "/no/such/qmk/.build/obj_polykybd_split72_default/src"
        args = ["-I" + gen, "-I", gen, "a.c"]
        self.assertEqual(pkx.local_args(args), args)

    def test_present_compiler_is_kept(self):
        gcc = shutil.which("gcc")
        self.assertEqual(pkx.local_args([gcc, "-c", "a.c"]), [gcc, "-c", "a.c"])

    def test_unknown_compiler_is_kept(self):
        args = ["/opt/none/bin/no-such-cc-xyz", "a.c"]
        self.assertEqual(pkx.local_args(args), args)


import tools  # noqa: E402


class ToolsEnsureTest(unittest.TestCase):
    def setUp(self):
        self.present = {"a"}
        self.installed = []
        self.saved = (tools.TOOLS, tools.install)
        tools.TOOLS = {n: (lambda n=n: n in self.present, [n], None) for n in ("a", "b")}

        def fake_install(name):
            self.installed.append(name)
            self.present.add(name)
            return None
        tools.install = fake_install

    def tearDown(self):
        tools.TOOLS, tools.install = self.saved

    def test_installs_only_the_missing_tool(self):
        self.assertEqual(tools.ensure(["a", "b", "b"], install_missing=True), {})
        self.assertEqual(self.installed, ["b"])

    def test_report_only(self):
        missing = tools.ensure(["a", "b"], install_missing=False)
        self.assertEqual(list(missing), ["b"])
        self.assertEqual(self.installed, [])

    def test_env_switch(self):
        saved = os.environ.get("PK_NO_INSTALL")
        os.environ["PK_NO_INSTALL"] = "1"
        try:
            self.assertEqual(list(tools.ensure(["b"])), ["b"])
        finally:
            if saved is None:
                del os.environ["PK_NO_INSTALL"]
            else:
                os.environ["PK_NO_INSTALL"] = saved
        self.assertEqual(self.installed, [])

    def test_failed_install_is_reported(self):
        tools.install = lambda name: "E: Unable to locate package b"
        self.assertEqual(tools.ensure(["b"], install_missing=True),
                         {"b": "E: Unable to locate package b"})


class AptTest(unittest.TestCase):
    """_apt runs `apt-get update` only after a failed install, and never runs as a
    user that can neither be root nor use sudo."""

    def setUp(self):
        self.calls = []
        self.saved = (tools._run, tools.os.geteuid, tools.shutil.which)
        tools.os.geteuid = lambda: 0
        tools.shutil.which = lambda n: "/usr/bin/" + n

    def tearDown(self):
        tools._run, tools.os.geteuid, tools.shutil.which = self.saved

    def fake_run(self, results):
        def run(argv, **kw):
            self.calls.append(argv)
            return subprocess.CompletedProcess(argv, results.pop(0), "", "E: failed")
        return run

    def test_update_after_failed_install(self):
        tools._run = self.fake_run([100, 0, 0])
        self.assertIsNone(tools._apt(["universal-ctags"]))
        self.assertEqual([c[1] for c in self.calls], ["install", "update", "install"])

    def test_no_update_when_install_works(self):
        tools._run = self.fake_run([0])
        self.assertIsNone(tools._apt(["git"]))
        self.assertEqual(len(self.calls), 1)

    def test_sudo_when_not_root(self):
        tools.os.geteuid = lambda: 1000
        tools._run = self.fake_run([0])
        tools._apt(["git"])
        self.assertEqual(self.calls[0][:3], ["sudo", "-n", "apt-get"])

    def test_pip_runs_outside_working_directory(self):
        # python -m pip imports from its working directory first.
        cwds = []

        def run(argv, **kw):
            cwds.append(kw.get("cwd"))
            return subprocess.CompletedProcess(argv, 0, "", "")
        tools._run = run
        self.assertIsNone(tools._pip("libclang"))
        self.assertEqual(cwds, [os.path.dirname(os.path.abspath(tools.__file__))])

    def test_no_root_no_sudo(self):
        tools.os.geteuid = lambda: 1000
        tools.shutil.which = lambda n: None if n == "sudo" else "/usr/bin/" + n
        tools._run = self.fake_run([])
        self.assertIn("not root", tools._apt(["git"]))
        self.assertEqual(self.calls, [])


class EnsureIndexTest(unittest.TestCase):
    """Every download (a query with no cached index, `pkx.py fetch`) checks git
    before it runs git."""

    def setUp(self):
        self.order = []
        self.saved = (pkx.idx_dir, pkx.src_dir, pkx._exec, tools.ensure, pkx.CACHE)
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "src").mkdir()
        pkx.CACHE = root / "cache"
        pkx.idx_dir = lambda key: root / "cache" / key
        pkx.src_dir = lambda key: root / "src"
        # git fetch fails: fetch() then returns False without touching the cache.
        pkx._exec = lambda argv, **kw: self.order.append("git") or \
            subprocess.CompletedProcess(argv, 1, "", "no branch")

    def tearDown(self):
        pkx.idx_dir, pkx.src_dir, pkx._exec, tools.ensure, pkx.CACHE = self.saved
        self.tmp.cleanup()

    def git_present(self):
        tools.ensure = lambda names, install_missing=None: self.order.append(list(names)) or {}

    def git_missing(self):
        tools.ensure = lambda names, install_missing=None: {"git": "no apt-get"}

    def test_query_checks_git_before_download(self):
        self.git_present()
        pkx.ensure("fw")
        self.assertEqual(self.order, [["git"], "git"])

    def test_query_missing_git_stops_before_download(self):
        self.git_missing()
        with self.assertRaises(SystemExit):
            pkx.ensure("fw")
        self.assertEqual(self.order, [])

    def test_fetch_command_checks_git(self):
        import argparse
        self.git_missing()
        with self.assertRaises(SystemExit):
            pkx.cmd_fetch(argparse.Namespace(repo="fw"))
        self.assertEqual(self.order, [])

    def test_cached_index_needs_no_check(self):
        (Path(self.tmp.name) / "cache" / "fw").mkdir(parents=True)
        (Path(self.tmp.name) / "cache" / "fw" / "meta.json").write_text("{}")
        tools.ensure = lambda names, install_missing=None: self.fail("checked tools")
        self.assertTrue(pkx.ensure("fw"))


class QmkPathTest(unittest.TestCase):
    """qmk installed by pip --user (PIP_USER=1) is in the user scripts folder."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.saved = (tools.shutil.which, tools.QMK_VENV, tools.sysconfig.get_path)
        tools.shutil.which = lambda name: None
        tools.QMK_VENV = root / "venv"
        tools.sysconfig.get_path = lambda name, scheme=None: \
            str(root / ("user" if scheme else "default"))
        self.user = root / "user"
        self.user.mkdir()

    def tearDown(self):
        tools.shutil.which, tools.QMK_VENV, tools.sysconfig.get_path = self.saved
        self.tmp.cleanup()

    def test_user_scripts_folder(self):
        qmk = self.user / "qmk"
        qmk.write_text("#!/bin/sh\n")
        qmk.chmod(0o755)
        self.assertEqual(tools.qmk_path(), str(qmk))

    def test_not_found(self):
        self.assertIsNone(tools.qmk_path())

    def test_relative_path_entry_made_absolute(self):
        qmk = self.user / "qmk"
        qmk.write_text("#!/bin/sh\n")
        qmk.chmod(0o755)
        tools.shutil.which = lambda name: "user/qmk"
        saved = os.getcwd()
        os.chdir(self.tmp.name)
        try:
            self.assertEqual(tools.qmk_path(), str(qmk))
        finally:
            os.chdir(saved)

    def test_venv_before_path(self):
        # As before tools.py: a qmk earlier on PATH does not replace the venv's one.
        venv = tools.QMK_VENV / "qmk"
        venv.parent.mkdir()
        venv.write_text("#!/bin/sh\n")
        venv.chmod(0o755)
        other = self.user / "qmk"
        other.write_text("#!/bin/sh\n")
        other.chmod(0o755)
        tools.shutil.which = lambda name: str(other)
        self.assertEqual(tools.qmk_path(), str(venv))


class PreCompilerTest(unittest.TestCase):
    """pre runs the compiler the compile command names when it exists, and installs
    the ARM toolchain only when neither it nor one of the same name on PATH exists."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "idx" / "compile_commands").mkdir(parents=True)
        (root / "src").mkdir()
        self.cc = root / "bin" / "fake-cc"
        self.cc.parent.mkdir()
        self.cc.write_text('#!/bin/sh\nprintf \'# 1 "a.c"\\nint a;\\n\'\n')
        self.cc.chmod(0o755)
        self.root = root
        self.ensured = []
        self.saved = (pkx.ensure, pkx.src_dir, pkx.idx_dir, tools.ensure)
        pkx.ensure = lambda key: True
        pkx.src_dir = lambda key: root / "src"
        pkx.idx_dir = lambda key: root / "idx"
        tools.ensure = lambda names, install_missing=None: \
            self.ensured.append(list(names)) or {n: "not installed" for n in names}

    def tearDown(self):
        pkx.ensure, pkx.src_dir, pkx.idx_dir, tools.ensure = self.saved
        self.tmp.cleanup()

    def run_pre(self, compiler, extra=()):
        db = [{"directory": str(self.root / "src"), "file": "a.c",
               "arguments": [compiler, *extra, "-c", "a.c"]}]
        (self.root / "idx" / "compile_commands" / "split72.json").write_text(json.dumps(db))
        import argparse
        pkx.cmd_pre(argparse.Namespace(file="a.c", variant="split72", lines=None))

    def test_recorded_compiler_needs_no_install(self):
        self.run_pre(str(self.cc))
        self.assertEqual(self.ensured, [])

    def test_generated_headers_need_qmk(self):
        # qmk is missing (the fake ensure installs nothing): pre warns and still runs.
        self.run_pre(str(self.cc), ["-I.build/obj_polykybd_split72_default/src"])
        self.assertEqual(self.ensured, [["qmk"]])

    def test_relative_compiler_resolved_from_entry_directory(self):
        # "tools/fake-cc" exists in the entry's directory, not in pkx's working
        # directory: pre checks the file it runs, and installs nothing.
        rel = self.root / "src" / "tools" / "fake-cc"
        rel.parent.mkdir()
        rel.write_bytes(self.cc.read_bytes())
        rel.chmod(0o755)
        saved_cwd = os.getcwd()
        os.chdir(self.root)
        try:
            self.run_pre("tools/fake-cc")
        finally:
            os.chdir(saved_cwd)
        self.assertEqual(self.ensured, [])

    def test_missing_relative_compiler_uses_path(self):
        # "tools/fake-cc" does not exist in the entry's directory: pre uses the
        # compiler of the same name on PATH, and installs nothing.
        saved = os.environ["PATH"]
        os.environ["PATH"] = f"{self.cc.parent}{os.pathsep}{saved}"
        try:
            self.run_pre("tools/fake-cc")
        finally:
            os.environ["PATH"] = saved
        self.assertEqual(self.ensured, [])

    def test_install_error_shown_when_compiler_appears(self):
        # apt reports an error, but the compiler is there afterwards: pre runs it
        # and prints the error.
        cc = self.root / "late" / "arm-none-eabi-fake-cc"
        cc.parent.mkdir()
        cc.write_bytes(self.cc.read_bytes())
        saved = os.environ["PATH"]

        def ensure(names, install_missing=None):
            self.ensured.append(list(names))
            os.environ["PATH"] = f"{cc.parent}{os.pathsep}{saved}"
            cc.chmod(0o755)
            return {n: "E: dpkg was interrupted" for n in names}
        tools.ensure = ensure
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                self.run_pre("/no/such/arm-none-eabi-fake-cc")
        finally:
            os.environ["PATH"] = saved
        self.assertEqual(self.ensured, [["arm-gcc"]])
        self.assertIn("E: dpkg was interrupted", err.getvalue())

    def test_unknown_variant_installs_nothing(self):
        db = [{"directory": str(self.root / "src"), "file": "a.c",
               "arguments": [str(self.cc), "-I.build/obj_polykybd_x_default/src", "-c", "a.c"]}]
        (self.root / "idx" / "compile_commands" / "x.json").write_text(json.dumps(db))
        import argparse
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            pkx.cmd_pre(argparse.Namespace(file="a.c", variant="x", lines=None))
        self.assertEqual(self.ensured, [])

    def test_absolute_generated_folder_needs_qmk(self):
        gen = self.root / "src" / ".build" / "obj_polykybd_split72_default" / "src"
        self.run_pre(str(self.cc), [f"-I{gen}"])
        self.assertEqual(self.ensured, [["qmk"]])

    def test_bad_lines_installs_nothing(self):
        db = [{"directory": str(self.root / "src"), "file": "a.c",
               "arguments": ["/no/such/arm-none-eabi-fake-cc", "-c", "a.c"]}]
        (self.root / "idx" / "compile_commands" / "split72.json").write_text(json.dumps(db))
        import argparse
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            pkx.cmd_pre(argparse.Namespace(file="a.c", variant="split72", lines="10"))
        self.assertEqual(self.ensured, [])

    def test_recorded_compiler_not_executable(self):
        # The recorded path exists but cannot run: use the compiler of the same
        # name on PATH, and install nothing.
        rec = self.root / "rec" / "fake-cc"
        rec.parent.mkdir()
        rec.write_text("not a program")
        rec.chmod(0o644)
        saved = os.environ["PATH"]
        os.environ["PATH"] = f"{self.cc.parent}{os.pathsep}{saved}"
        try:
            self.run_pre(str(rec))
        finally:
            os.environ["PATH"] = saved
        self.assertEqual(self.ensured, [])

    def test_relative_path_entry_made_absolute(self):
        # A relative PATH entry is resolved from pkx's working directory, not the
        # entry's: the compiler that was checked is the one that runs.
        saved_path, saved_cwd = os.environ["PATH"], os.getcwd()
        os.chdir(self.root)
        os.environ["PATH"] = f"bin{os.pathsep}{saved_path}"
        try:
            args = pkx.local_args([str(self.root / "gone" / "fake-cc"), "-c", "a.c"])
        finally:
            os.environ["PATH"] = saved_path
            os.chdir(saved_cwd)
        self.assertEqual(args[0], str(self.cc))

    def test_missing_directory_installs_nothing(self):
        db = [{"directory": str(self.root / "gone"), "file": "a.c",
               "arguments": [str(self.root / "gone" / "no-such-cc"), "-c", "a.c"]}]
        (self.root / "idx" / "compile_commands" / "split72.json").write_text(json.dumps(db))
        import argparse
        with self.assertRaises(SystemExit):
            pkx.cmd_pre(argparse.Namespace(file="a.c", variant="split72", lines=None))
        self.assertEqual(self.ensured, [])

    def test_other_compiler_installs_nothing(self):
        # The ARM packages cannot provide a compiler of another name.
        with self.assertRaises(SystemExit):
            self.run_pre(str(self.root / "gone" / "clang-xyz"))
        self.assertEqual(self.ensured, [])

    def test_missing_compiler_installs_toolchain(self):
        with self.assertRaises(SystemExit):
            self.run_pre(str(self.root / "gone" / "arm-none-eabi-no-such-cc"))
        self.assertEqual(self.ensured, [["arm-gcc"]])


class BuildNeedsTest(unittest.TestCase):
    """build --variants "" (symbols only) needs no qmk, ARM compiler or libclang."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ensured = []
        self.saved = (pkx.src_dir, pkx.idx_dir, pkx._exec, tools.ensure)
        pkx.src_dir = lambda key: Path(self.tmp.name)
        pkx.idx_dir = lambda key: Path(self.tmp.name)
        self.envs = []
        pkx._exec = lambda argv, **kw: self.envs.append(kw.get("env")) or \
            subprocess.CompletedProcess(argv, 0)
        tools.ensure = lambda names, install_missing=None: self.ensured.append(list(names)) or {}

    def tearDown(self):
        pkx.src_dir, pkx.idx_dir, pkx._exec, tools.ensure = self.saved
        self.tmp.cleanup()

    def build(self, variants):
        import argparse
        pkx.cmd_build(argparse.Namespace(repo="fw", variants=variants))
        return self.ensured[-1]

    def test_missing_checkout_installs_nothing(self):
        import argparse
        pkx.src_dir = lambda key: Path(self.tmp.name) / "gone"
        with self.assertRaises(SystemExit):
            pkx.cmd_build(argparse.Namespace(repo="fw", variants=None))
        self.assertEqual(self.ensured, [])

    def test_unscoped_skips_missing_checkout(self):
        # No ctnd checkout: fw and host are built, ctnd is skipped before any build.
        import argparse
        pkx.src_dir = lambda key: Path(self.tmp.name) / ("gone" if key == "ctnd" else "")
        built = []
        pkx._exec = lambda argv, **kw: built.append(argv[argv.index("--repo") + 1]) or \
            subprocess.CompletedProcess(argv, 0)
        pkx.cmd_build(argparse.Namespace(repo=None, variants=""))
        self.assertEqual(built, ["qmk_firmware", "PolyKybdHost"])

    def test_unscoped_no_checkout(self):
        import argparse
        pkx.src_dir = lambda key: Path(self.tmp.name) / "gone"
        with self.assertRaises(SystemExit):
            pkx.cmd_build(argparse.Namespace(repo=None, variants=None))
        self.assertEqual(self.ensured, [])

    def test_symbols_only(self):
        self.assertEqual(self.build(""), ["git", "ctags"])
        self.assertEqual(self.build(","), ["git", "ctags"])

    def test_symbols_only_keeps_path(self):
        # No qmk runs: PATH stays as it is.
        saved = pkx.qmk_env
        pkx.qmk_env = lambda src: self.fail("qmk_env for a symbols-only build")
        try:
            self.build("")
        finally:
            pkx.qmk_env = saved
        self.assertEqual(self.envs[-1]["PATH"], os.environ["PATH"])

    def test_with_call_graph(self):
        self.assertEqual(self.build("split72"), tools.needs("build-fw"))
        self.assertEqual(self.build(None), tools.needs("build-fw"))



class PyIndexTest(unittest.TestCase):
    """A Python repo is indexed in its own folders: polykybd-ctnd's are station/,
    tests/, scripts/, perf/ and hardware/."""

    def test_ctnd_scope(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d, "src"), Path(d, "out")
            for p in ("station/hid.py", "tests/hid_test.py", "hardware/rig-hat/tools/a.py",
                      "docs/notes.py"):
                (src / p).parent.mkdir(parents=True, exist_ok=True)
                (src / p).write_text('"""One line."""\n\ndef f():\n    g()\n')
            subprocess.run(["git", "init", "-q", str(src)], check=True)
            subprocess.run(["git", "-C", str(src), "add", "-A"], check=True)
            subprocess.run(["git", "-C", str(src), "-c", "user.name=t", "-c", "user.email=t@t",
                            "commit", "-q", "-m", "x"], check=True)
            subprocess.run([sys.executable, str(Path(bi.__file__)), "--repo", "polykybd-ctnd",
                            "--src", str(src), "--out", str(out)],
                           check=True, stdout=subprocess.DEVNULL)
            files = [r.split("\t")[0] for r in (out / "files.tsv").read_text().splitlines()[1:]]
            self.assertEqual(files, ["hardware/rig-hat/tools/a.py", "station/hid.py",
                                     "tests/hid_test.py"])
            meta = json.loads((out / "meta.json").read_text())
            self.assertEqual(meta["scope"], list(bi.PY_SCOPES["polykybd-ctnd"]))
            self.assertIn("g\tf\tstation/hid.py:4", (out / "calls.tsv").read_text())


class PyQueryTest(unittest.TestCase):
    """callers and importers read every Python repo, or the one --repo names."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        for key, mod in (("host", "polyhost.hid"), ("ctnd", "station.hid")):
            (root / key).mkdir()
            (root / key / "calls.tsv").write_text(
                f"#callee_expr\tcaller\tcallsite\nself.send\t{key}_caller\t{key}/a.py:3\n")
            (root / key / "imports.tsv").write_text(
                f"#module\timports\tnames\tat\n{key}.user\t{mod}\tRawHID\t{key}/b.py:1\n")
        self.saved = (pkx.ensure, pkx.idx_dir)
        pkx.ensure = lambda key: key != "fw"
        pkx.idx_dir = lambda key: root / key

    def tearDown(self):
        pkx.ensure, pkx.idx_dir = self.saved
        self.tmp.cleanup()

    def run_cmd(self, fn, **kw):
        import argparse
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            fn(argparse.Namespace(**kw))
        return [line.split("\t")[0] for line in out.getvalue().splitlines()]

    def test_callers_every_python_repo(self):
        self.assertEqual(self.run_cmd(pkx.cmd_callers, name="send", repo=None), ["host", "ctnd"])

    def test_callers_one_repo(self):
        self.assertEqual(self.run_cmd(pkx.cmd_callers, name="send", repo="ctnd"), ["ctnd"])
        self.assertEqual(self.run_cmd(pkx.cmd_callers, name="send", repo="fw"), [])

    def test_importers(self):
        self.assertEqual(self.run_cmd(pkx.cmd_importers, module="station.hid", repo=None),
                         ["ctnd"])
        self.assertEqual(self.run_cmd(pkx.cmd_importers, module="station.hid", repo="host"), [])


if __name__ == "__main__":
    unittest.main()
