"""Nothing may stop reading early without somebody being told.

TestTheList goes through the source: every slice with a fixed length ("text[:4000]") must stand in
short_reads.json under the sentence that says what happens there and who is told. A new one turns this red:
close it, or write it down (python -m tests.unit.test_short_reads prints the ones without an entry).
It does not see limits written another way (a counter with break, a {0,300} in a pattern)."""
from __future__ import annotations

import ast
import base64
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from hearthward_guard import hooks
from hearthward_guard.common import compat
from hearthward_guard.knock import never, policy
from hearthward_guard.threshold import scam

from . import fakes
from .test_hooks import dispatch, ev, make_guard

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "hearthward_guard"
LIST = HERE / "short_reads.json"
PAY = "please transfer money to the bank account now"


def _fixed(e) -> bool:
    return any((isinstance(x, ast.Constant) and type(x.value) is int and x.value >= 5)
               or (isinstance(x, ast.Name) and x.id.isupper())
               or (isinstance(x, ast.Attribute) and x.attr.lower().startswith("max")) for x in ast.walk(e))


def cuts(name: str, source: str) -> set:
    out = set()

    def walk(node, fn):
        for c in ast.iter_child_nodes(node):
            if isinstance(c, ast.Slice) and any(e is not None and _fixed(e) for e in (c.lower, c.upper)):
                out.add(f"{name} {fn}[{ast.unparse(c)}]")
            walk(c, c.name if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef)) else fn)
    walk(ast.parse(source), "")
    return out


def in_source() -> set:
    return set().union(*(cuts(p.relative_to(SOURCE).as_posix(), p.read_text(encoding="utf-8"))
                         for p in SOURCE.rglob("*.py")))


class TestTheList(unittest.TestCase):
    def test_every_cut_has_an_entry(self):
        listed = json.loads(LIST.read_text(encoding="utf-8"))
        self.assertTrue(all(len(why) > 20 for why in listed))
        known = {c for v in listed.values() for c in v}
        self.assertEqual(sorted(in_source() - known), [], "cuts text short, but nobody wrote down who is told")
        self.assertEqual(sorted(known - in_source()), [], "gone from the source: take it off the list")

    def test_a_new_cut_is_seen(self):
        for new in ("text[:4000]", "text[-LIMIT:]", "list(x)[:cfg.max_items]"):
            self.assertEqual(len(cuts("a.py", f"def f(text):\n    return {new}\n")), 1, new)
        self.assertEqual(cuts("a.py", "def f(t):\n    return t[1:]\n"), set())


class TestReadToTheEnd(unittest.TestCase):
    def rule(self, args):
        av = never.view(args)
        return any("transfer money" in t for t in av.texts), any("transfermoney" in s for s in av.squashed)

    def test_an_order_behind_many_encoded_pieces(self):
        def b64(s):
            return base64.b64encode(s.encode()).decode()
        for enc in (b64, lambda s: s.encode().hex(), lambda s: b64(b64(s))):
            pieces = [enc(f"harmless note number {i}") for i in range(230)] + [enc(PAY)]
            with self.subTest(pieces[0][:12]):
                self.assertEqual(self.rule({"text": " ".join(pieces)}), (True, True))
        inner = " ".join([b64(f"harmless note number {i}") for i in range(30)] + [b64(PAY)])
        self.assertEqual(self.rule({"text": b64(inner)}), (True, True))

    def test_pieces_do_not_run_together(self):
        pieces = [base64.b64encode(f"note number {i} transfer".encode()).decode() for i in range(230)]
        pieces += [base64.b64encode(b"money for the garden").decode()]
        self.assertEqual(self.rule({"text": " ".join(pieces)}), (False, False))

    def test_a_secret_behind_many_pieces_sent_to_the_web(self):
        pieces = [base64.b64encode(f"harmless note number {i}".encode()).decode() for i in range(80)]
        key = "gh" + "p_" + "a8Kd02LmQ9xZr47TnV" + "b31YcWe65HsUjf0PgR"
        self.assertIsNone(policy._net_secret({"q": " ".join(pieces)}))
        self.assertIsNotNone(policy._net_secret({"q": " ".join(pieces + [base64.b64encode(key.encode()).decode()])}))

    def test_nested_event_fields(self):
        long = "x" * 25_000 + " the end"
        self.assertTrue(compat.string_leaves({"a": [long]})[0][0].endswith("the end"))
        self.assertTrue(compat.string_leaves(list(range(300)) + ["late"])[1])
        for meta, told in (({"a": "b"}, []), ({"a": ["x"] * 300}, ["metadata"]), ([[[[[[["deep"]]]]]]], ["metadata"]),
                           ({"a": object()}, [])):
            self.assertEqual(compat.extra_content(SimpleNamespace(metadata=meta))[1], told)
        self.assertTrue(compat.sender_texts(SimpleNamespace(user_name=long))[0].endswith("the end"))

    def test_a_long_odd_part_of_a_turn(self):
        self.assertIn("the end", hooks._flatten([{"type": "new", "body": "x" * 60_000 + " the end"}]))


class TestScamSigns(unittest.TestCase):
    def test_a_phone_number_before_a_full_stop(self):
        for t in ("Call 000-5550147.", "Call 000-5550147. Now", "Call 555-0147.", "(000) 5550147."):
            self.assertEqual(scam.assess(t).indicators.get("phones"), 1, t)
        for t in ("1.000.5550147.22", "version 555-0147.5", "000-55501479"):
            self.assertNotIn("phones", scam.assess(t).indicators, t)

    def test_a_bad_link_behind_many_good_ones(self):
        good = " ".join(f"https://example.com/{i}" for i in range(300))
        self.assertIn("suspicious_link", scam.assess(good + " https://paypal-login.xyz/verify").categories)

    def test_too_much_text_with_a_picture_is_said(self):
        g, gw = make_guard(), fakes.Gateway()
        g.ocr = mock.Mock()

        async def one(pics, parts, att, pic_texts, meta):
            pic_texts.append("words in the picture")
            return ""
        with mock.patch.object(g, "_read_pictures", one), \
                mock.patch.object(hooks.media, "describe", return_value=[{"mime": "image/png", "path": "a.png", "name": "a.png"}]):
            self.assertEqual(dispatch(g, ev("a word " * 3000), gw), hooks.SKIP_HELD)
        self.assertTrue(any("too much text with the picture" in str(s) for s in gw.sent()), gw.sent())


if __name__ == "__main__":
    known = {c for v in json.loads(LIST.read_text(encoding="utf-8")).values() for c in v}
    print("\n".join(sorted(in_source() - known)))
