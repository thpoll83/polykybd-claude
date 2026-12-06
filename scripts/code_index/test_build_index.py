"""Tests for build_index.py. Run: python3 -m unittest scripts/code_index/test_build_index.py"""
import shutil
import subprocess  # nosec B404: runs gcc on the fixed fixture files below
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_index as bi  # noqa: E402

FIXTURE = {
    # a.c has its own static helper; b.c has the global one that c.c calls.
    "a.c": "static void helper(void) {}\nvoid from_a(void) { helper(); }\n",
    "b.c": "void helper(void) {}\n",
    "c.c": "extern void helper(void);\nvoid from_c(void) { helper(); }\n",
}


@unittest.skipUnless(shutil.which("gcc"), "gcc not installed")
class StaticCalleeTest(unittest.TestCase):
    def test_global_call_does_not_reach_a_static_of_the_same_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            defs, statics, calls = {}, set(), []
            for name, text in FIXTURE.items():
                (Path(tmp) / name).write_text(text)
                # The argv is a fixed list; only the fixture file name varies.
                # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit
                subprocess.run(["gcc", "-O0", "-fno-inline", "-fcallgraph-info=su,da",
                                "-c", name], cwd=tmp, check=True)  # nosec B603 B607
                ci = (Path(tmp) / name).with_suffix(".ci").read_text()
                nodes, edges = bi.parse_ci(ci, tmp)
                for title, (fn, loc, is_def, _) in nodes.items():
                    if is_def:
                        defs.setdefault(fn, set()).add(loc)
                        if bi.is_static(title):
                            statics.add((fn, loc))
                for s, t, _ in edges:
                    tn = nodes[t]
                    calls.append((nodes[s][0], tn[0], tn[1] if tn[2] else ""))
        got = {caller: bi.callee_defs(callee, tl, defs, statics)
               for caller, callee, tl in calls}
        self.assertEqual(got["from_a"], ["a.c:1"])
        self.assertEqual(got["from_c"], ["b.c:1"])


if __name__ == "__main__":
    unittest.main()
