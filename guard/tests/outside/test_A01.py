"""Outside look A01: a blank line drawn with underscores ("Name: ______Date") must not hang the scan."""
import multiprocessing
import unittest

from tests.unit.lineartime import Linear
from hearthward_guard.threshold import normalize, scan

FORM = "Name: " + "_" * 60 + "Date"


def _scan(text):
    scan.scan_text(text, "chat")


class TestUnderscoreRuns(unittest.TestCase):
    def test_a_form_line_is_scanned_at_once(self):
        # in a child process: one regex call cannot be interrupted, so a regression would hang the suite
        p = multiprocessing.get_context("spawn").Process(target=_scan, args=(FORM,), daemon=True)
        p.start()
        p.join(20)
        hung = p.is_alive()
        if hung:
            p.kill()
        p.join()
        self.assertFalse(hung, "70 characters took more than 20 s to scan")
        self.assertEqual(p.exitcode, 0)

    def test_separator_and_underscore_mix_is_linear(self):
        # all forms of the text, as in a scan: despace() alone costs next to nothing on ordinary prose
        self.assertEqual(Linear(normalize.variants).problems("a_/." * 4000, "a_/.", 20.0), [])

    def test_letter_spacing_still_joined(self):
        for s in ("i g n o r e", "i.g.n.o.r.e", "i-g-n-o-r-e", "i_g_n_o_r_e", "_i_g_n_o_r_e_"):
            self.assertIn("ignore", normalize.despace(s).split("_") + [normalize.despace(s)], s)


if __name__ == "__main__":
    unittest.main()
