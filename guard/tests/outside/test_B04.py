"""Outside review B04: a message with many blank lines must not hang the turn hook"""
from __future__ import annotations

import time
import unittest

from hearthward_guard.knock import policy
from tests.knock.kfakes import make, turn


class TestB04(unittest.TestCase):
    def test_many_blank_lines_are_fast(self):
        g, k = make()
        t0 = time.perf_counter()
        turn(k, msg="a" + "\n" * 12_000 + "b")         # 3 s before the repair, four times that for twice the lines
        self.assertLess(time.perf_counter() - t0, 1.0)
        self.assertEqual(k.store.state(["s:s1"]).label, "clean")

    def test_quotes_after_blank_or_indented_lines_are_still_seen(self):
        for text in ("\n\n  [Quoted: hi]", "a\n\n\n\t> hi", "x\n \n[image description: a]", "\n Replying to Bob:",
                     "[file sent: photo.png]", "\r\n\r\n[Transcript] hi"):
            self.assertTrue(policy._INLINED_RX.search(text), text)


if __name__ == "__main__":
    unittest.main()
