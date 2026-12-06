"""Tests for build_index.py. Run: python3 -m unittest scripts/code_index/test_build_index.py"""
import shutil
import subprocess
import sys
import tempfile
import unittest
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


class ResolvedAtTest(unittest.TestCase):
    # file:line -> [(slot, targets, function, clang call column, callee column,
    #                (first, last) line of the outermost expression)]
    R = {"x.c:5": [("field:ops.a", ["fa"], "run", 33, 33, (5, 5)),
                   ("field:ops.b", ["fb"], "run", 43, 43, (5, 5))],
         "x.c:6": [("field:ops.a", ["fa"], "run2", 34, 36, (6, 6))],
         "x.c:7": [("field:ops.a", ["fa"], "mixed", 5, 5, (7, 7))],
         "x.c:8": [("field:ops.b", ["fb"], "mixed", 9, 9, (7, 8))],
         "x.c:10": [("var:a", ["fa"], "outer", 9, 9, (9, 11))],
         "x.c:11": [("var:b", ["fb"], "outer", 9, 9, (9, 11))],
         "x.c:25": [("var:c", ["fc"], "long", 9, 9, (20, 26))],
         "x.c:30": [("var:d", ["fd"], "long", 9, 9, (30, 30))]}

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
}


@unittest.skipUnless(fnptr.available(), "libclang not installed")
class StaticSlotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in STATIC_FIXTURE.items():
                (Path(tmp) / name).write_text(text)
            db = [{"directory": tmp, "file": n, "arguments": ["gcc", "-c", n]}
                  for n in STATIC_FIXTURE]
            cls.targets, cls.sites, cls.sources, _ = fnptr.resolve(db, tmp, "", jobs=1)

    def test_static_parameters_of_two_files_are_separate(self):
        self.assertEqual(self.targets["param:apply@a.c#0"], {"cb@a.c"})
        self.assertEqual(self.targets["param:apply@b.c#0"], {"cb@b.c"})

    def test_a_global_function_keeps_its_plain_slot(self):
        self.assertEqual(self.targets["param:run#0"], {"cb@a.c"})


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
           "  walk(f3)); }\n",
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

    def test_site_has_the_lines_of_the_outermost_expression(self):
        # return sum(1,\n 2 +\n walk(f3));  walk is on line 26, sum starts on 24.
        lines = {s[4] for s in self.sites if s[1] == "multi"}
        self.assertEqual(lines, {(24, 26)})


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


if __name__ == "__main__":
    unittest.main()
