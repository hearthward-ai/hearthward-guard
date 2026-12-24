"""Outside look C02: the owner's hold notice must not freeze the gateway on a long dotted run."""
from __future__ import annotations

import time
import unittest

from tests.unit import fakes
from hearthward_guard.common import messages


class TestDottedRun(unittest.TestCase):
    def test_hold_notice_for_a_long_dotted_message_is_quick(self):
        g, gw = fakes.make_guard(), fakes.Gateway()
        t0 = time.perf_counter()
        r = fakes.dispatch(g, fakes.ev(fakes.ATTACK + " " + "a." * 16_000), gw)
        took = time.perf_counter() - t0
        self.assertEqual(r["action"], "skip")
        self.assertTrue(any(c == "owner-dm" for c, _t in gw.sent()))
        self.assertLess(took, 4.0)

    def test_domains_are_still_defused(self):
        self.assertEqual(messages.defuse("see docs.example.com now", 200), "see docs[.]example[.]com now")
        long = ".".join(["a"] * 30) + ".com"
        self.assertTrue(messages.defuse(long, 200).endswith("a[.]a[.]com"))


if __name__ == "__main__":
    unittest.main()
