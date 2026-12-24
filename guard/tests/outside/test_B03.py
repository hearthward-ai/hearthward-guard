"""Outside review B03: a git command with many options must not hang the fetch check"""
from __future__ import annotations

import time
import unittest

from hearthward_guard.knock import tools


class TestB03(unittest.TestCase):
    def test_many_git_options_are_fast(self):
        for n in (25, 5_000):                         # before the repair each extra option doubles the time
            for opt in ("-c ", "--no-pager "):
                cmd = {"command": "git " + opt * n + "x"}
                t0 = time.perf_counter()
                tools.fetches(cmd)
                tools.fetch_outputs(cmd)
                self.assertLess(time.perf_counter() - t0, 1.0, (opt, n))

    def test_git_fetches_are_still_seen(self):
        for cmd in ("git clone https://x.example/a.git", "git -C src pull", "git -c a.b=c --no-pager fetch",
                    "git --git-dir=/x -c a.b=c -C d clone git@h:a/b.git out"):
            self.assertTrue(tools.fetches({"command": cmd}), cmd)
        self.assertIn("out", tools.fetch_outputs({"command": "git -c a.b=c -C d clone git@h:a/b.git out"}))
        self.assertFalse(tools.fetches({"command": "git -C src --no-pager log"}))


if __name__ == "__main__":
    unittest.main()
