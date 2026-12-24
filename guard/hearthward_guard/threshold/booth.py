"""The reading booth: texts written by strangers are read in a process of their own.

Python cannot break off a pattern search from outside, so a crafted text could keep the whole assistant
busy. A process can be ended at any moment. This module is the assistant's side; reader.py runs inside.

- Two readers at most, started when first needed and then kept; each reads one text at a time.
- One clock per text, waiting and starting included. When it runs out the reader is killed.
- A reader gets the text and the settings, nothing else: an emptied environment, no arguments with
  content, no open files. It may not start programs or open connections (reader.py).
- Its answer is JSON data. Only a well-formed answer to this very question counts (allow-only); a crash,
  silence, garbage or too long an answer raises Failed, and every caller HOLDS the text then.
"""
from __future__ import annotations

import atexit
import dataclasses
import json
import math
import os
import re
import secrets
import subprocess
import sys
import threading
import time

from . import scam, scan

READERS = 2
GRACE_S = 0.5                    # the reader's own clocks end first and name the reason; then it is killed
ANSWER_BYTES = 1_000_000         # plus twice the question: a longer answer is refused
_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reader.py")


class Failed(Exception):
    """The text was NOT read to its end. why: slow, busy, start, crashed, garbage, too-big, error, too-long, unread."""

    def __init__(self, why: str):
        super().__init__(why)
        self.why = why

    @property
    def slow(self) -> bool:
        return self.why in ("slow", "busy")


def _command() -> list[str]:
    # the real interpreter, not a venv's launcher (on Windows that one starts a second process)
    exe = getattr(sys, "_base_executable", "") or sys.executable
    return [exe, "-I", "-S", "-B", "-X", "utf8", _FILE]


def _environment() -> dict:
    # Windows starts nothing without the first; some Pythons on Linux do not find their own library without the second
    name = "SYSTEMROOT" if os.name == "nt" else "LD_LIBRARY_PATH"
    value = os.environ.get(name)
    return {name: value} if value else {}


class _Reader:
    """One process. Used by one thread at a time (the queue in Booth sees to it)."""

    def __init__(self):
        self.proc: subprocess.Popen | None = None

    def start(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            return
        self.end()
        kw = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
        try:
            self.proc = subprocess.Popen(_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL, env=_environment(),
                                         cwd=os.path.abspath(os.sep), **kw)
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            raise Failed("start") from e

    @staticmethod
    def kill(proc) -> None:
        try:
            if os.name != "nt" and proc.returncode is None:
                os.killpg(proc.pid, 9)           # its own group: with everything it started
        except OSError:
            pass
        try:
            proc.kill()
        except OSError:
            pass

    def end(self) -> None:
        proc, self.proc = self.proc, None
        if proc is None:
            return
        self.kill(proc)
        for pipe in (proc.stdin, proc.stdout):
            try:
                pipe.close()
            except (OSError, ValueError):
                pass
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            pass

    def ask(self, question: bytes, left: float) -> bytes:
        """The answer line. The reader is ended on every failure, so nothing old can be read later."""
        t0 = time.monotonic()
        self.start()
        proc, late = self.proc, threading.Event()

        def stop():
            late.set()
            self.kill(proc)
        timer = threading.Timer(max(0.0, left - (time.monotonic() - t0)), stop)
        timer.daemon = True
        timer.start()
        most, line = ANSWER_BYTES + 2 * len(question), b""
        try:
            proc.stdin.write(question)
            proc.stdin.flush()
            line = proc.stdout.readline(most)
        except (OSError, ValueError):
            pass
        finally:
            timer.cancel()
            timer.join()                         # after this the clock cannot hit the next text's reader
            if late.is_set() or not line.endswith(b"\n"):
                self.end()
        if late.is_set():
            raise Failed("slow")
        if not line.endswith(b"\n"):
            raise Failed("too-big" if len(line) >= most else "crashed")
        return line


_LANE = threading.local()


def for_strangers() -> None:
    """Start of a thread that reads strangers' messages (hooks.py, its own pool)."""
    _LANE.strangers = True


class Booth:
    def __init__(self, readers: int = READERS):
        self.readers = readers
        self._reset()

    def _reset(self) -> None:
        self._pid = os.getpid()
        self._all = [_Reader() for _ in range(self.readers)]
        self._free = set(range(self.readers))
        self._change = threading.Condition()
        self.trouble = ""                        # why the reading process fails, "" since the last good answer

    def _take(self, end: float) -> int:
        """Strangers' messages get the first reader only. Everything else takes any free one, so a flood of
        slow messages from strangers cannot keep the owner waiting; the second starts on need."""
        usable = range(1 if getattr(_LANE, "strangers", False) else self.readers)
        with self._change:
            if not self._change.wait_for(lambda: any(i in self._free for i in usable),
                                         max(0.0, end - time.monotonic())):
                raise Failed("busy")
            i = next(i for i in usable if i in self._free)
            self._free.remove(i)
            return i

    def _give_back(self, i: int) -> None:
        with self._change:
            self._free.add(i)
            self._change.notify_all()

    def ask(self, op: str, args: list, limit: float, check):
        """Let a reader do *op*. check(answer) -> the value, or raises: anything unexpected is no answer."""
        if self._pid != os.getpid():             # a fork of the assistant must not share the parent's pipes
            self._reset()
        end = time.monotonic() + limit + GRACE_S
        number = secrets.randbits(60)
        question = json.dumps({"n": number, "op": op, "args": args, "limit": limit}).encode("ascii") + b"\n"
        i = self._take(end)
        reader, good = self._all[i], False
        try:
            line = reader.ask(question, end - time.monotonic())
            try:
                a = json.loads(line, parse_constant=_refuse)
                _need(type(a) is dict and a.get("n") == number and type(a["n"]) is int)
                if set(a) == {"n", "error"}:
                    good = True                  # it says itself that it could not read the text
                    raise Failed("error")
                _need(set(a) == {"n", "answer"})
                value = check(a["answer"])
            except (ValueError, TypeError, KeyError, IndexError, OverflowError, RecursionError) as e:
                raise Failed("garbage") from e
            good, self.trouble = True, ""
            return value
        except Failed as e:
            if not e.slow and e.why != "error":
                self.trouble = e.why
            raise
        finally:
            if not good:
                reader.end()
            self._give_back(i)

    def close(self) -> None:
        if self._pid == os.getpid():
            for r in self._all:
                r.end()


SHARED = Booth()                 # one for the whole program: started once and kept
atexit.register(SHARED.close)


# ---------------------------------------------------------------------- answers: allow-only
def _refuse(_c):
    raise ValueError("not a number")


def _need(ok: bool) -> None:
    if not ok:
        raise ValueError("unexpected answer")


def _texts(v, most: int = 100_000) -> list:
    _need(type(v) is list and len(v) <= most and all(type(s) is str for s in v))
    return v


def _weights(v) -> dict:
    _need(type(v) is dict and len(v) <= 1000 and all(type(w) in (int, float) and 0 <= w <= 1 for w in v.values()))
    return v


_FIELDS = {f.name for f in dataclasses.fields(scan.Verdict)}


def verdict(a, chars: int | None = None) -> scan.Verdict:
    _need(type(a) is dict and set(a) == _FIELDS)
    _need(a["level"] in (scan.PASS, scan.WEAK, scan.HOLD) and a["content_level"] in (scan.PASS, scan.WEAK, scan.HOLD))
    _need(type(a["score"]) in (int, float) and math.isfinite(a["score"]) and a["score"] >= 0)
    _need(a["level"] == scan.HOLD or a["score"] < scan.HOLD_AT)
    _need(type(a["read"]) is bool and (a["read"] or a["level"] == scan.HOLD))     # "read to the end" must be said
    _need(type(a["chars"]) is int and chars in (None, a["chars"]))
    _need(type(a["channel"]) is str and type(a["sha"]) is str)
    _weights(a["families"])
    for k in ("reasons", "signals", "notes", "snippets"):
        _texts(a[k])
    return scan.Verdict(**a)


def failed_verdict(e: Failed, channel: str, chars: int = 0) -> scan.Verdict:
    """The hold for a text that no reader finished, with the true reason."""
    v = scan.Verdict(channel=channel, chars=chars)
    if e.why == "busy":
        return scan._fail(v, "check-timeout", "had to wait too long, other messages were being checked")
    if e.slow:
        return scan._fail(v, "check-timeout", "took too long to check")
    return scan._fail(v, "check-error", f"could not check, the checking process failed: {e.why}")


def probe(limit: float = 5.0) -> str:
    """One harmless text through the booth: "" = it works (or is only busy), else why not."""
    try:
        v = SHARED.ask("scan_text", ["hello", "chat", 100], limit, verdict)
    except Failed as e:
        return "" if e.why == "busy" else e.why
    if v.level != scan.PASS:                     # an answer in good form, but the rules fail on every text
        SHARED.trouble = "even a harmless word is held"
        return SHARED.trouble
    return ""


# ---------------------------------------------------------------------- what callers use
def scan_text(text, channel: str, max_chars: int, limit: float) -> scan.Verdict:
    if not isinstance(text, str) or len(text) > max_chars:
        return scan.scan_text(text, channel, max_chars, limit)     # held without reading
    sha = scan.text_sha(text)

    def check(a):
        v = verdict(a, len(text))
        _need(v.sha == sha)                                        # about this very text
        return v
    try:
        return SHARED.ask("scan_text", [text, channel, max_chars], limit, check)
    except Failed as e:
        return failed_verdict(e, channel, len(text))


def scan_many(parts: list, max_chars: int, limit: float) -> scan.Verdict:
    sent = [[c, t if isinstance(t, str) else None] for c, t in parts]        # None: "not text", held
    chars = sum(len(t) for _c, t in sent if t is not None)
    try:
        return SHARED.ask("scan_many", [sent, max_chars], limit, lambda a: verdict(a, chars))
    except Failed as e:
        return failed_verdict(e, "mixed", chars)


def window(old: list, text: str, messages: int, limit: float) -> tuple:
    """Window.read in the booth: raises Failed."""
    def check(a):
        _need(type(a) is list and len(a) == 4 and a[0] in ("done", "slow", "memory") and type(a[2]) is str)
        v = None if a[1] is None else verdict(a[1])
        _need(a[0] == "done" or v is not None)
        _need(v is None or v.level == scan.HOLD)
        return a[0], v, a[2], _weights(a[3])
    return SHARED.ask("window", [old, text, messages], limit, check)


def reveal(text: str, limit: float) -> tuple:
    """(readable text, hidden texts): raises Failed."""
    def check(a):
        _need(type(a) is list and len(a) == 2 and type(a[0]) is str)
        return a[0], _texts(a[1])
    return SHARED.ask("reveal", [text], limit, check)


def model_text(texts: list, limit: float) -> tuple:
    def check(a):
        return tuple(_texts(a)) if len(_texts(a)) == 2 else _need(False)
    return SHARED.ask("model_text", [texts], limit, check)


def tidy_picture_text(text: str, most: int, limit: float) -> str:
    def check(a):
        _need(type(a) is list and len(a) == 2 and type(a[0]) is str and len(a[0]) <= most and type(a[1]) is bool)
        return a
    out, read = SHARED.ask("tidy", [text, most], limit, check)
    if not read:
        raise Failed("too-long")
    return out


def assess(text: str, limit: float) -> scam.Assessment:
    def check(a):
        _need(type(a) is dict and set(a) == {"level", "categories", "indicators", "unread"} and a["level"] in scam.LEVELS)
        _need(set(_texts(a["categories"])) <= set(scam.ORDER))
        _need(type(a["indicators"]) is dict and all(type(n) is int for n in a["indicators"].values()))
        _texts(a["unread"])
        return scam.Assessment(**a)
    found = SHARED.ask("assess", [text], limit, check)
    if found.unread:                             # not read to the end: no "nothing found" may come of it
        raise Failed("unread")
    return found


_REPLY_SWITCHES = ("strip_invisible", "withhold_secrets", "block_media_directives", "block_markdown_images",
                   "block_query_links")


def filter_reply(text: str, cfg, context: str, limit: float) -> tuple:
    """output.filter_reply in the booth: (new text or None, notes). Raises Failed."""
    settings = {k: bool(getattr(cfg, k)) for k in _REPLY_SWITCHES}
    settings["safe_link_hosts"] = list(cfg.safe_link_hosts)
    settings["id_patterns"] = [[rx.pattern, rx.flags & ~re.UNICODE] for rx in cfg.id_patterns]

    def check(a):
        _need(type(a) is list and len(a) == 3 and (a[0] is None or type(a[0]) is str))
        _need(a[2] == scan.text_sha(text))
        return a[0], _texts(a[1])
    return SHARED.ask("filter_reply", [text, settings, context], limit, check)
