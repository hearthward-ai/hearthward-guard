"""The one door to unicodedata.normalize (and to urlsplit, which calls it on the host by itself).

Two kinds of short text make that library call very slow, and nothing can interrupt it while it runs:
1. a long run of mixed combining marks (accents): sorting the run takes time that grows with its square.
   A run is cut after MAX_MARKS, the limit of Unicode's own "stream-safe" text format (UAX #15); no
   language comes near it. Which characters continue a run is worked out from the Unicode data: every
   character whose decomposition consists of combining marks only, so also the few that do not count as
   marks themselves (three Tibetan vowel signs, the two half-width kana voice marks).
2. a character that unfolds into MAX_UNFOLD or more characters. It becomes a space: a space still
   separates words and is dropped where a rule reads the letters run together. Today these are U+FDFA
   and U+FDFB (Arabic religious phrases, 18 and 8 characters), also worked out from the data.

Only copies made for checking pass through here; the text that is handed on is not changed by it.
A test fails when any other file of the guard calls the library directly.
"""
from __future__ import annotations

import itertools
import re
import sys
import unicodedata
import urllib.parse

MAX_MARKS = 30
MAX_UNFOLD = 8


def _from_unicode_data() -> tuple[list[int], list[int]]:
    """(characters that continue a run of marks, characters that unfold into MAX_UNFOLD or more)."""
    marks, big = [], []
    for cp in range(0x80, sys.maxunicode + 1):
        ch = chr(cp)
        if unicodedata.combining(ch):
            marks.append(cp)
        elif unicodedata.decomposition(ch):
            d = unicodedata.normalize("NFKD", ch)
            if len(d) >= MAX_UNFOLD:
                big.append(cp)
            elif all(map(unicodedata.combining, d)):
                marks.append(cp)
    return marks, big


def _char_class(cps: list[int]) -> str:
    out, i = [], 0
    while i < len(cps):
        j = i
        while j + 1 < len(cps) and cps[j + 1] == cps[j] + 1:
            j += 1
        out.append(f"\\U{cps[i]:08x}-\\U{cps[j]:08x}")
        i = j + 1
    return "[" + "".join(out) + "]"


MARKS, UNFOLDING = _from_unicode_data()
_M = _char_class(MARKS)
_MARK_RX = re.compile(_M)
_LONG_RUN_RX = re.compile(f"({_M}{{{MAX_MARKS}}}){_M}+")
_UNFOLDING_RX = re.compile(_char_class(UNFOLDING))
_AUTHORITY_RX = re.compile(r"(?<=//)[^/?#]+")


def cut_marks(text: str) -> str:
    """Every run of combining marks cut after MAX_MARKS."""
    return text if text.isascii() else _LONG_RUN_RX.sub(r"\1", text)


def normalize(form: str, text: str) -> str:
    """unicodedata.normalize(form, text) in time that grows only with the length (see above)."""
    if text.isascii():
        return text
    if form in ("NFKC", "NFKD"):              # NFC and NFD do not unfold these characters
        text = _UNFOLDING_RX.sub(" ", text)
    return unicodedata.normalize(form, cut_marks(text))


def set_apart(text: str) -> str | None:
    """The text with a short word in place of the unfolding characters, or None if it has none. A blank (see
    normalize) is lost between single letters, and with it the border between two words; the real
    unfolding kept that border. So such a text is read in both ways."""
    if text.isascii() or not _UNFOLDING_RX.search(text):
        return None
    return re.sub(_UNFOLDING_RX.pattern + "+", " \u0644\u0644 ", text)


def normalize_shown(form: str, text: str) -> str:
    """The same, but unfolding characters stay as they are: for text that will be shown to a person, and
    for rules where a blank would change the meaning ("MEDIA:" right before a name)."""
    out, last = [], 0
    for m in _UNFOLDING_RX.finditer(text):
        out += [normalize(form, text[last:m.start()]), m.group(0)]
        last = m.end()
    return "".join(out) + normalize(form, text[last:])


def _few_marks(m: re.Match) -> str:
    """At most 4 x MAX_MARKS marks in the whole host part: urlsplit deletes "@" and ":" from it before it
    normalises, so many short runs would join up again into a long one."""
    n = itertools.count()
    return _MARK_RX.sub(lambda x: x.group(0) if next(n) < 4 * MAX_MARKS else "", cut_marks(m.group(0)))


def split_url(url: str) -> urllib.parse.SplitResult:
    """urllib.parse.urlsplit; only the host part is cut (a real host name never has such a run)."""
    if not url.isascii():
        url = re.sub(r"[\t\r\n]", "", url)         # urlsplit removes these too, and would join runs again
        url = _AUTHORITY_RX.sub(_few_marks, url, count=1)
    return urllib.parse.urlsplit(url)
