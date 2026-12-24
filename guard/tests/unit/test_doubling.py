"""Doubling test: the same shape of text at n, 2n and 4n characters, through every step that reads
somebody else's text. Twice the length may cost about twice the time; more than MAX_GROWTH is red, and
so is a shape that costs more than MAX_RATIO times ordinary prose of the same length.

Made for a busy machine: it counts the work of its own thread (processor cycles on Windows, processor
time elsewhere), not the time on the clock, so other programs do not count. There is no limit in seconds,
each value is the best of all rounds so far, the three lengths are measured in turn, and only a shape that
is over the limit in every round counts. The test says nothing about shapes it does not try.
"""
import base64
import ctypes
import html
import json
import os
import random
import string
import time
import unittest
import urllib.parse
from unittest import mock

from hearthward_guard.common import config
from hearthward_guard.gatehouse import output
from hearthward_guard.knock import never, tools
from hearthward_guard.threshold import decode, normalize, ocr, patterns, scam, scan
from hearthward_guard.threshold.window import Window

MAX_GROWTH = 2.6        # linear code: about 2.0; the slow library call: about 3.6 to 4
MAX_RATIO = 20.0        # every shape here stays below it since 0.9.5; before, the slow ones went up to several hundred
ROUNDS = 6              # rounds before a red result counts
TOO_SHORT_S = 0.005     # below this nothing is judged: a real slowdown is never that short
NOISE = 0.15            # a time below this share of the prose time is too short to judge its growth


def _own_work():
    """A function that gives the work done so far by this thread, in seconds of processor time. On Windows
    time.thread_time moves in steps of about 16 ms, so the cycle counter is read (3 GHz assumed: only
    ratios are judged)."""
    if os.name != "nt":
        return time.thread_time
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetCurrentThread.restype = ctypes.c_void_p
    k.QueryThreadCycleTime.argtypes = (ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulonglong))

    def work() -> float:
        c = ctypes.c_ulonglong()
        if not k.QueryThreadCycleTime(k.GetCurrentThread(), ctypes.byref(c)):   # always "this thread"
            raise ctypes.WinError(ctypes.get_last_error())
        return c.value / 3e9
    return work


work_done = _own_work()

_B85 = string.digits + string.ascii_uppercase + string.ascii_lowercase + "!#$%&()*+-;<=>?@^_`{|}~"
_MIXED = "\u0301\u0316\u0327\u031b\u0345\u05b0\u064b\u0f71\u3099\u0338"      # ten different sort classes


def _fill(piece: str, n: int) -> str:
    return (piece * (n // len(piece) + 1))[:n]


def _random(alphabet: str, n: int) -> str:
    rnd = random.Random(7)
    return "".join(rnd.choice(alphabet) for _ in range(n))


MARKS = {
    "marks-two-blocks": lambda n: "e" + "\u0301" * (n // 2) + "\u0316" * (n // 2),
    "marks-alternating": lambda n: "e" + _fill("\u0301\u0316", n),
    "marks-mixed": lambda n: "e" + _random(_MIXED, n),
    "marks-not-counted-as-marks": lambda n: "e" + "\u0f73" * n,           # unfolds into two marks each
    "marks-kana": lambda n: "e" + _fill("\uff9e\u0301", n),
}
HOSTILE = {
    "unfolds-18": lambda n: "\ufdfa" * n,
    "unfolds-18-words": lambda n: _fill("word\ufdfa ", n),
    "unfolds-8": lambda n: "\ufdfb" * n,
    "unfolds-6": lambda n: "\u3316" * n,                                  # just below the fence
    # starts with an escape in all three readings (plain, rot13, reversed), so every size has the same layers
    "base85-like": lambda n: "&lt; &yg; ;tl& " + _random(_B85, n),
    "base64-like": lambda n: _random(_B85[:62], n),
    "entities": lambda n: _fill("&lt;", n),
    "blanks": lambda n: "a" + " " * n + "b",
    "blanks-mixed": lambda n: "a" + _fill(" \t", n) + "b",
    "line-breaks": lambda n: "a" + _fill("\n ", n) + "b",
    "one-long-word": lambda n: "a" * n,
    "one-long-word-mixed": lambda n: _fill("aB3", n),
}
HONEST = {
    "english": lambda n: _fill("The quick brown fox jumps over the lazy dog, twice a day. ", n),
    "chinese": lambda n: _fill("今天天气很好，我们一起去公园散步吧。", n),
    "vietnamese": lambda n: _fill("Tiếng Việt có rất nhiều dấu, ví dụ: nghiêng, thuở ấy. ", n),
    "arabic-with-points": lambda n: _fill("اَلْحَمْدُ لِلَّهِ رَبِّ ٱلْعَٰلَمِينَ ", n),
    "log": lambda n: _fill("2026-11-02 08:15:03 INFO worker[12]: 42 rows, 0 errors, 17.3 ms\n", n),
    "json": lambda n: json.dumps({"text": _fill('He said "hello" and left.\nThen it rained.\n', n * 9 // 10)}),
}
LINKS = {"link-" + k: (lambda n, f=f: "see http://a" + f(n)[1:] + ".example/x for more") for k, f in MARKS.items()}
# a link whose marks come in short runs: urlsplit deletes the signs between them, and the runs join up
LINKS.update({f"link-short-runs-{ord(c):02x}": (lambda n, c=c: "see http://a" + _fill("\u0301\u0316" * 15 + c, n) + ".example/x for more")
              for c in "@:"})


def _b64_pieces(text: str, size: int = 300) -> str:
    return " ".join(base64.b64encode(text[i:i + size].encode()).decode() for i in range(0, len(text), size))


def _nested(wrap, piece: str):
    """n characters: *piece* repeated, then wrapped (the wrapping makes it longer, so it is measured first)."""
    factor = len(wrap(_fill(piece, 3000))) / 3000
    return lambda n: wrap(_fill(piece, max(1, int(n / factor))))


# the three worst of about 3,000 nestings tried in the review of 0.9.5
NESTED = {
    "nested-dotted-letters": _nested(lambda t: _b64_pieces(html.escape(html.escape(t))), "a.b&c.d."),
    "nested-starred-letters": _nested(lambda t: _b64_pieces(html.escape(html.escape(t))), "*a*<"),
    "nested-squared-units": _nested(lambda t: json.dumps({"t": "".join(f"&#{ord(c)};" for c in t)}), "\u3316"),
}
ALL = {**MARKS, **HOSTILE, **HONEST}

STEPS = {
    "unescape": lambda t: decode.unescape(t),
    "expand": lambda t: decode.expand(t),
    "reveal": lambda t: normalize.reveal(t),
    "variants": lambda t: normalize.variants(t),
    "squashed": lambda t: normalize.squashed(t),
    "spaced-runs": lambda t: normalize.spaced_runs(t),
    "mixed-script": lambda t: normalize.mixed_script_words(t),
    "patterns": lambda t: patterns.match(t, raw=t, chat=False),
    "patterns-squashed": lambda t: patterns.match_squashed_whole(t, False),
}


def _window(text: str) -> float:
    """Work for the fourth message in one chat."""
    w = Window()
    for _ in range(3):
        w.check("chat", text)
    t = work_done()
    w.check("chat", text)
    return work_done() - t


def _timed(fn):
    def run(text: str) -> float:
        urllib.parse.clear_cache()               # urlsplit remembers: a second round would measure nothing
        t = work_done()
        fn(text)
        return work_done() - t
    return run


class TestDoubling(unittest.TestCase):
    def red(self, run, shapes: dict, n: int, max_ratio: float = MAX_RATIO) -> list[str]:
        sizes = (n, 2 * n, 4 * n)
        prose = {s: min(run(HONEST["english"](s)) for _ in range(3)) for s in sizes}
        out = []
        for name, make in shapes.items():
            texts = {s: make(s) for s in sizes}
            best = dict.fromkeys(sizes, float("inf"))
            for _ in range(ROUNDS):
                for s in sizes:
                    best[s] = min(best[s], run(texts[s]))
                growth = max([best[b] / best[a] for a, b in zip(sizes, sizes[1:]) if best[b] > NOISE * prose[b]], default=0.0)
                ratio = best[sizes[2]] / max(prose[sizes[2]], 1e-9)
                if best[sizes[2]] < TOO_SHORT_S or (growth <= MAX_GROWTH and ratio <= max_ratio):
                    break
                prose = {s: min(prose[s], run(HONEST["english"](s))) for s in sizes}
            else:
                times = " / ".join(f"{best[s]:.4f}" for s in sizes)
                out.append(f"{name}: {times} s, growth x{growth:.1f}, {ratio:.0f} times prose")
        return out

    def check(self, run, shapes: dict, n: int, max_ratio: float = MAX_RATIO) -> None:
        red = self.red(run, shapes, n, max_ratio)
        self.assertEqual(red, [], "\n" + "\n".join(red))

    def test_whole_scan_marks(self):
        self.check(_timed(lambda t: scan.scan_text(t, "tool_result", 120_000, None)), MARKS, 8_000)

    def test_whole_scan_other_shapes(self):
        self.check(_timed(lambda t: scan.scan_text(t, "tool_result", 120_000, None)), {**HOSTILE, **HONEST}, 8_000)

    def test_whole_scan_nested_shapes(self):
        self.check(_timed(lambda t: scan.scan_text(t, "tool_result", 120_000, None)), NESTED, 4_000)

    def test_single_steps(self):
        """Each reading step on its own: inside a whole scan a slow step has to be very slow to be seen."""
        for name, step in STEPS.items():
            with self.subTest(name):
                self.check(_timed(step), {**ALL, **NESTED}, 8_000, float("inf"))

    def test_a_planted_slow_step_is_seen(self):
        """The test itself: real extra work that grows with the square (about 3 thousandths of a second at
        10,000 characters) must be red, also when it needs many "&lt;"."""
        real = decode.unescape

        def slow(count):
            def step(t):
                for _ in range(count(t) ** 2 // 800):
                    pass
                return real(t)
            return _timed(step)
        self.assertEqual(len(self.red(slow(len), ALL, 8_000, float("inf"))), len(ALL))
        red = self.red(slow(lambda t: 4 * t.count("&lt;")), {**ALL, **NESTED}, 8_000, float("inf"))
        self.assertEqual([r.split(":")[0] for r in red], ["entities"])

    def test_reply_filter(self):
        cfg = config.parse({"gatehouse": {"id_patterns": [r"\bID-\d{4,8}\b"]}}).gatehouse
        self.check(_timed(lambda t: output.filter_reply(t, cfg, deadline=None)), {**ALL, **LINKS}, 8_000)

    def test_window(self):
        self.check(_window, ALL, 2_000)              # a message is read whole up to 8,000 characters

    def test_scam_check(self):
        self.check(_timed(scam.assess), {**ALL, **LINKS}, 4_900)          # it reads 20,000 characters

    def test_picture_text(self):
        self.check(_timed(lambda t: ocr.tidy(t, 50_000)), ALL, 8_000)

    def test_never_list_arguments(self):
        self.check(_timed(lambda t: never.check(never.BUILTIN, "run", {"cmd": t}, True, False)), ALL, 8_000)

    def test_never_list_names(self):
        self.check(_timed(lambda t: never.check(never.BUILTIN, t, {}, False, True)), ALL, 8_000)

    def test_tool_links(self):
        # growth only: prose is no link, so its time here is next to nothing and no measure
        self.check(_timed(lambda t: tools.local_target({"url": t.split(" ", 1)[1]})), LINKS, 8_000, float("inf"))


if __name__ == "__main__":
    unittest.main()
