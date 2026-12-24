"""Was the text read to its end? That is worked out here, never assumed.

One Reading goes along with one text. Rule code (threshold/normalize, decode, scan, scam and the reply filter)
may not cut, count or stop by itself: it asks the Reading. What stopped early, on purpose or by mistake, is then
in unread(), and the caller holds the text and says why. tests/unit/test_reading.py goes through the source and
allows only what is known to read everything."""
from __future__ import annotations

import functools
import inspect

RULES: set = set()               # names of all functions marked with @rule


class Reading:
    def __init__(self, clock=None):
        self._clock = clock
        self._open: dict = {}    # what was begun and has not come to its end
        self._ended: set = set()
        self._short: list = []

    def check(self) -> None:
        """Raises when the time is up."""
        if self._clock is not None:
            self._clock.check()

    def begin(self, name: str) -> None:
        self._open[name] = self._open.get(name, 0) + 1

    def end(self, name: str) -> None:
        if not self._open.get(name):
            raise RuntimeError("an end without a beginning")
        self._open[name] -= 1
        self._ended.add(name)

    def every(self, name: str, things):
        """Go through all of them. The end is noted only when the last one was taken: a loop that is left
        early (break, return, a counter) stays open and counts as not read."""
        self.begin(name + ", in a loop")
        for x in things:
            self.check()
            yield x
        self.end(name + ", in a loop")

    def cut(self, name: str, text, most: int):
        """The only way to read just a part: it is noted, so the text will be held."""
        if len(text) > most:
            self.short(name)
        return text[:most]

    def short(self, name: str) -> None:
        if name not in self._short:
            self._short.append(name)

    def unread(self, must=()) -> list:
        """Names of what did not come to its end. *must*: rules that have to have reported."""
        return self._short + [n for n, k in self._open.items() if k] + [n for n in must if n not in self._ended]


def of(clock) -> Reading:
    return clock if isinstance(clock, Reading) else Reading(clock)


def rule(fn):
    """Marks a function(text, ..., dl) that looks through a text: its beginning and end go into the Reading."""
    name = fn.__name__
    RULES.add(name)

    @functools.wraps(fn)
    def run(*args, dl=None, **kw):
        rd = of(dl)
        rd.begin(name)
        out = fn(*args, dl=rd, **kw)
        if not inspect.isgenerator(out):         # a generator has not read anything yet
            rd.end(name)
        return out
    return run


def shown(text, most: int):
    """Shortened for a notice or a log only. Never use the result to decide anything."""
    return text[:most]
