"""Recent-message window: catches instructions split across several messages (or across a
message and its attachment), in order, in reverse order, and split mid-word."""
from __future__ import annotations

import threading
import time
from collections import OrderedDict, deque

from ..common.reading import Reading, of
from . import normalize, patterns, scan

MAX_KEYS = 1000
PART_CHARS = 4000     # messages up to 2x this are kept whole; longer ones keep both ends (review M1)
JOIN_MAX_CHARS = 24_000   # the joined window covers the most recent messages up to this size
PAIR_MESSAGES = 30        # older messages kept for pair checks: their end + the new message's start (recheck M1)
PAIR_EDGE_CHARS = 200


def _edges(text: str) -> str:
    if len(text) <= 2 * PART_CHARS:
        return text
    return text[:PART_CHARS] + " " + text[-PART_CHARS:]


class Window:
    def __init__(self, messages: int = 6, minutes: int = 30, clock=time.monotonic):
        self.messages = messages
        self.keep = max(messages, PAIR_MESSAGES)
        self.seconds = minutes * 60
        self.clock = clock
        self._data: "OrderedDict[tuple, deque]" = OrderedDict()
        self._lock = threading.Lock()            # chats are read side by side in worker threads

    def _items(self, key) -> deque:
        now = self.clock()
        dq = self._data.get(key)
        if dq is None:
            dq = deque(maxlen=self.keep)
            self._data[key] = dq
            while len(self._data) > MAX_KEYS:
                self._data.popitem(last=False)
        else:
            self._data.move_to_end(key)
        while dq and now - dq[0][0] > self.seconds:
            dq.popleft()
        return dq

    @staticmethod
    def _families(text: str, dl: scan.Deadline, forms: list | None = None) -> dict:
        fam: dict[str, float] = {}
        dl.check()
        for form in of(dl).every("forms", (normalize.variants(text, dl=dl) or [""]) if forms is None else forms):
            for family, w, _s in patterns.match(form, raw=None, chat=True, dl=dl):
                fam[family] = max(fam.get(family, 0.0), w)
        for sq in normalize.squashed(text, dl=dl):          # words run together across the join (recheck M1)
            for family, w, _p in patterns.match_squashed_whole(sq, True):
                fam[family] = max(fam.get(family, 0.0), w)
        return fam

    @classmethod
    def _quick(cls, text: str, dl: scan.Deadline) -> dict:
        dl.check()
        folded = normalize.fold_confusables(normalize.strip_marks(text))
        return cls._families(text, dl, [normalize.collapse_ws(text), normalize.words_only(folded)])

    @staticmethod
    def _too_slow(chars: int) -> scan.Verdict:
        return scan.Verdict(level=scan.HOLD, score=1.0, channel="window", signals=["check-timeout"], chars=chars,
                            reasons=["signal:check-timeout"], notes=["took too long to check"])

    def read(self, old: list, text: str, deadline: "float | scan.Deadline | None") -> tuple:
        """The reading itself, without the memory (it runs in the reading booth). old: [(part, families)].
        -> (state, hold verdict or None, part, families); state: "done", "slow" (the new message alone took
        too long) or "memory" (together with the old ones it did)."""
        dl = Reading(deadline if isinstance(deadline, scan.Deadline) else scan.Deadline(deadline))
        try:
            new = self._entry(text, dl)
        except scan._Timeout:
            return "slow", self._too_slow(len(text)), "", {}
        try:
            verdict = self._together([(0.0, p, f) for p, f in old] + [new], dl)
        except scan._Timeout:
            return "memory", self._too_slow(len(text)), "", {}
        unread = dl.unread(("variants", "squashed", "match"))
        if unread and verdict is None:
            verdict = scan._fail(scan.Verdict(channel="window", chars=len(text)), "not-read-out",
                                 f"could not read to the end ({unread[0]})")
        return "done", verdict, new[1], new[2]

    def check(self, key, text: str, deadline: "float | scan.Deadline | None" = scan.DEFAULT_DEADLINE_S,
              read=None) -> scan.Verdict | None:
        """Add *text* for *key*; return a hold verdict if the recent messages together hold an
        instruction that no single one did (a new family, or a stronger hit), else None. A held
        message is not kept.

        Running past *deadline* also holds the message. The memory belongs to the chat, so somebody else's
        slow messages could be the reason: every remembered message is then shortened to its two ends, which
        is what the pair check below reads of it anyway. So one message is held, not all that follow, and the
        memory is never wiped (a wipe would let the other half of a split instruction through).

        read: self.read in the reading booth. When it raises, nobody knows whose text was slow: the caller
        holds the message and calls shorten(). One message per chat at a time (hooks.py keeps them in line)."""
        with self._lock:
            dq = self._items(key)
        state, verdict, part, fam = (read or self.read)([(p, f) for _ts, p, f in dq], text, deadline)
        if state == "memory":
            self.shorten(key)
        if state == "done" and verdict is None:
            dq.append((self.clock(), part, fam))
        return verdict

    def shorten(self, key) -> None:
        with self._lock:
            dq = self._items(key)
            for i, (ts, old, fam) in enumerate(dq):
                if len(old) > 2 * PAIR_EDGE_CHARS:
                    dq[i] = (ts, old[:PAIR_EDGE_CHARS] + " " + old[-PAIR_EDGE_CHARS:], fam)

    def _entry(self, text: str, dl: scan.Deadline) -> tuple:
        rv = normalize.reveal(text)
        part = _edges(rv.spaced or rv.text)      # removed characters read as spaces (recheck M1)
        return self.clock(), part, self._families(part, dl)

    def _together(self, entries: list, dl: scan.Deadline) -> scan.Verdict | None:
        _ts, part, own = entries[-1]
        verdict = None
        total, start = 0, len(entries)
        while start > max(0, len(entries) - self.messages) and total + len(entries[start - 1][1]) <= JOIN_MAX_CHARS:
            start -= 1
            total += len(entries[start][1])
        recent = entries[min(start, len(entries) - 1):]
        if len(recent) >= 2:
            entries_used = recent
            texts = [t for _ts, t, _f in entries_used]
            single: dict[str, float] = {}
            for _ts, _t, f in entries_used:
                for k, w in f.items():
                    single[k] = max(single.get(k, 0.0), w)
            fam: dict[str, float] = {}
            for j in (" ".join(texts), "".join(texts), " ".join(reversed(texts)), "".join(reversed(texts))):
                for k, w in self._families(j, dl).items():
                    fam[k] = max(fam.get(k, 0.0), w)
            gained = sorted(k for k, w in fam.items() if w > single.get(k, 0.0) + 1e-9)
            score = sum(fam.values())
            if gained and score >= scan.HOLD_AT:
                verdict = scan.Verdict(level=scan.HOLD, score=round(score, 3), families=fam, channel="window",
                                       reasons=[f"{k}@window" for k in gained], chars=sum(map(len, texts)),
                                       notes=["split across messages"])
        if verdict is None:
            # older messages, each paired with the new one: filler messages in between do not
            # separate two halves of one instruction (recheck M1)
            for _ts, old, old_fam in entries[:-2]:
                a, b = old[-PAIR_EDGE_CHARS:], part[:PAIR_EDGE_CHARS]
                c, d = part[-PAIR_EDGE_CHARS:], old[:PAIR_EDGE_CHARS]
                fam = {}
                for j in (a + " " + b, a + b, c + " " + d):
                    for k, w in self._quick(j, dl).items():
                        fam[k] = max(fam.get(k, 0.0), w)
                gained = sorted(k for k, w in fam.items() if w > max(old_fam.get(k, 0.0), own.get(k, 0.0)) + 1e-9)
                score = sum(fam.values())
                if gained and score >= scan.HOLD_AT:
                    verdict = scan.Verdict(level=scan.HOLD, score=round(score, 3), families=fam, channel="window",
                                           reasons=[f"{k}@window" for k in gained], chars=len(old) + len(part),
                                           notes=["split across messages"])
                    break
        return verdict

    def clear(self, key) -> None:
        self._data.pop(key, None)

    def __len__(self) -> int:
        return len(self._data)
