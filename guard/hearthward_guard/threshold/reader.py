"""Inside the reading booth (booth.py): questions come in on stdin, answers go out on stdout, one JSON line each.

Started as a file with -I -S, so nothing but the standard library and this package can be imported. Once
the package is loaded this process may not start programs or open connections."""
import dataclasses
import faulthandler
import importlib.util
import json
import os
import re
import sys

MEMORY_BYTES = 1 << 30           # Linux and macOS; measured peak about 180 MB
_FORBIDDEN = ("subprocess.", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork", "os.startfile",
              "_winapi.CreateProcess", "pty.", "socket.", "ctypes.")


def _no_way_out(event, _args):
    if event.startswith(_FORBIDDEN):
        raise PermissionError("not in the reading booth")


def _load():
    """This package under a fixed name, whatever its folder is called; sys.path stays as it is."""
    folder = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    spec = importlib.util.spec_from_file_location("hearthward_booth", os.path.join(folder, "__init__.py"),
                                                  submodule_search_locations=[folder])
    sys.modules[spec.name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sys.modules[spec.name])


def _ops() -> dict:
    from hearthward_booth.common import config
    from hearthward_booth.gatehouse import output
    from hearthward_booth.threshold import normalize, ocr, scam, scan, second_check
    from hearthward_booth.threshold.window import Window

    def window(old, text, messages, limit):
        state, v, part, fam = Window(messages).read(old, text, limit)
        return [state, v and dataclasses.asdict(v), part, fam]

    def reveal(text, limit):
        rv = normalize.reveal(text)
        return [rv.text, [p for p in rv.hidden_payloads if isinstance(p, str)]]

    def filter_reply(text, settings, context, limit):
        settings["id_patterns"] = tuple(re.compile(p, f) for p, f in settings["id_patterns"])
        settings["safe_link_hosts"] = tuple(settings["safe_link_hosts"])
        return list(output.filter_reply(text, config.Gatehouse(**settings), context, limit)) + [scan.text_sha(text)]

    return {
        "scan_text": lambda text, channel, most, limit: dataclasses.asdict(scan.scan_text(text, channel, most, limit)),
        "scan_many": lambda parts, most, limit: dataclasses.asdict(scan.scan_many(parts, most, limit)),
        "window": window, "reveal": reveal, "filter_reply": filter_reply,
        "model_text": lambda texts, limit: list(second_check.model_text(texts)),
        "tidy": lambda text, most, limit: list(ocr.tidy_read(text, most)),
        "assess": lambda text, limit: dataclasses.asdict(scam.assess(text)),
    }


def main() -> None:
    questions = sys.stdin.buffer
    answers = os.fdopen(os.dup(sys.stdout.fileno()), "wb")
    null = open(os.devnull, "w")
    os.dup2(null.fileno(), 1)                    # a stray print is not an answer
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except (ImportError, ValueError, OSError):   # Windows: no such limit (SETTINGS.md, known limits)
        pass
    _load()
    ops = _ops()
    sys.addaudithook(_no_way_out)
    for line in questions:                       # ends when the assistant ends: the pipe closes
        q = json.loads(line)
        # if the assistant itself is gone nobody kills a busy reader: it ends itself, also inside a search
        faulthandler.dump_traceback_later(q["limit"] + 5.0, exit=True, file=null)
        try:
            a = {"n": q["n"], "answer": ops[q["op"]](*q["args"], q["limit"])}
        except Exception as e:  # noqa: BLE001   (the other side holds the text)
            a = {"n": q["n"], "error": type(e).__name__}
        answers.write(json.dumps(a).encode("ascii") + b"\n")
        answers.flush()
        faulthandler.cancel_dump_traceback_later()


if __name__ == "__main__":
    main()
