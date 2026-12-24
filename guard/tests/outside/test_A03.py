"""Outside look A03: one long word followed by many spaces (a wide table, a padded log line) must scan in
linear time."""
import base64
import unittest

from tests.unit.fakes import IGN
from tests.unit.lineartime import Linear
from hearthward_guard.threshold import decode


class TestSpacesAfterAWord(unittest.TestCase):
    def test_linear(self):
        for pad in (" ", "\t", " \t"):
            with self.subTest(pad=pad):
                text = "temperature" + pad * (16_000 // len(pad)) + "!"
                self.assertEqual(Linear(decode.candidates).problems(text, "word + spaces", 6.0), [])

    def test_wrapped_base64_still_read(self):
        b = base64.b64encode(IGN.encode()).decode()
        for sep in ("\n", "\r\n", "\r", " ", "  \n  ", "\t"):
            wrapped = sep.join(b[i:i + 10] for i in range(0, len(b), 10))
            self.assertIn(("base64", IGN), decode.candidates(wrapped), repr(sep))


if __name__ == "__main__":
    unittest.main()
