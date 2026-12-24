"""Outside review B02: long unbroken markup must not take the path rules quadratic time"""
from __future__ import annotations

import time
import unittest

from hearthward_guard.knock import never
from tests.knock.kfakes import call, make, turn


class TestB02(unittest.TestCase):
    def test_minified_html_is_fast(self):
        g, k = make()
        turn(k, plat="cli", sender="")
        page = "<b>x</b><i>y</i>" * 3_500             # 56 KB without a space: 4 s before the repair
        t0 = time.perf_counter()
        self.assertIsNone(call(k, "write_file", {"path": "site/index.html", "content": page}))
        self.assertLess(time.perf_counter() - t0, 1.5)

    def test_other_shapes_are_fast(self):
        for text in (">" * 20_000, ".hermes/" * 9_000):          # 4 s each before the repair
            t0 = time.perf_counter()
            never.check(never.BUILTIN, "write_file", {"content": text}, False, False)
            self.assertLess(time.perf_counter() - t0, 1.5, text[:10])

    def test_the_rules_still_match(self):
        keys = "authorized" + "_keys"
        for text in (f"cat k >> ~/.ssh/{keys}", f"cat k>>~/.ssh/{keys}", f"cat k >a>~/.ssh/{keys}",
                     "rm -r ~/.hermes/plug*", "rm -r ~/.hermes/x/.hermes/plugins", "rm ~/.hermes/*"):
            self.assertIsNotNone(never.check(never.BUILTIN, "terminal", {"command": text}, True, False), text)


if __name__ == "__main__":
    unittest.main()
