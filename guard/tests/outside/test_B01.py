"""Outside review B01: a line of dashes after an everyday word must not hang the password rule"""
from __future__ import annotations

import time
import unittest

from hearthward_guard.knock import never
from tests.knock.kfakes import call, is_ask, make, turn


class TestB01(unittest.TestCase):
    def test_dashes_after_an_everyday_word_are_fast(self):
        for n in (50, 5_000):                         # before the repair 50 dashes take seconds, 80 take minutes
            for text in ("# update " + "-" * n, "set" + "-_" * n, "reset" + "-a" * n):
                t0 = time.perf_counter()
                never.check(never.BUILTIN, "terminal", {"command": text}, True, False)
                self.assertLess(time.perf_counter() - t0, 1.0, (text[:12], n))

    def test_a_heading_with_a_rule_goes_to_the_normal_card(self):
        g, k = make()
        turn(k, plat="cli", sender="")
        self.assertTrue(is_ask(call(k, "terminal", {"command": "printf 'Update\n" + "-" * 50 + "\n' > a.txt"})))

    def test_the_rule_still_matches(self):
        for text in ("reset the password", "change my wi-fi password", "set a new-ish device pin",
                     "update his bank card pin"):
            self.assertIsNotNone(never.check(never.BUILTIN, "terminal", {"command": text}, True, False), text)


if __name__ == "__main__":
    unittest.main()
