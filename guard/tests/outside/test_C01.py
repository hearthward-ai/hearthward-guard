"""Outside look C01: a tool result with a long run of "<" must not stall the tool-result hook."""
from __future__ import annotations

import time
import unittest

from tests.unit import fakes
from hearthward_guard.common import messages


class TestBracketRun(unittest.TestCase):
    def test_long_bracket_run_in_a_tool_result_is_quick(self):
        g = fakes.make_guard()
        t0 = time.perf_counter()
        out = g.on_transform_tool_result(tool_name="web", args={}, result="see " + "<" * 24_000)
        self.assertIn("<" * 24_000, out)
        self.assertLess(time.perf_counter() - t0, 2.0)

    def test_fence_lookalikes_are_still_defused(self):
        for run in ("<<<", "<" * 9, "\u300a\u300a\u300a"):
            for word in ("end", "tool-output", "released", "untrusted"):
                self.assertEqual(messages.defuse_fences(f"a {run} {word} x"), f"a \u00b7\u00b7 {word} x")
        self.assertEqual(messages.defuse_fences("cout << x; cat <<EOF"), "cout << x; cat <<EOF")


if __name__ == "__main__":
    unittest.main()
