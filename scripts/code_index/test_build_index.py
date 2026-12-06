"""Tests for build_index.py. Run: python3 -m unittest scripts/code_index/test_build_index.py"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_index as bi  # noqa: E402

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


if __name__ == "__main__":
    unittest.main()
