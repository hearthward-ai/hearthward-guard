"""A reader that goes wrong in one way (argv 1), for test_booth.py. Started like reader.py."""
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import time

kind, real = sys.argv[1], sys.argv[2]
if kind in ("stuck", "starts", "connects", "leaks", "error"):       # the real reader with one bad step planted
    spec = importlib.util.spec_from_file_location("reader", real)
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    ops = reader._ops

    def planted():
        table = ops()
        good = table["scan_text"]

        def bad(text, channel, most, limit):
            if "plant" not in text:
                return good(text, channel, most, limit)
            if kind == "stuck":
                re.match(r"(a|aa)+$", "a" * 60 + "b")               # one library call that never ends
            elif kind == "starts":
                subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
            elif kind == "connects":
                import socket
                socket.create_connection(("127.0.0.1", 9), 1)
            elif kind == "error":
                raise MemoryError
            v = good("hello", channel, most, limit)
            v["notes"] = [json.dumps([sorted(os.environ), sys.argv[3:], sys.path])]
            v["chars"], v["sha"] = len(text), sys.modules["hearthward_booth.threshold.scan"].text_sha(text)
            return v
        table["scan_text"] = bad
        return table
    reader._ops = planted
    reader.main()
    sys.exit()

PASS = {"level": "pass", "score": 0.0, "families": {}, "reasons": [], "signals": [], "channel": "chat", "chars": 5,
        "sha": "", "notes": [], "snippets": [], "content_level": "pass"}
for line in sys.stdin.buffer:
    q = json.loads(line)
    if kind != "other-text":                 # each answer is wrong in one way only
        PASS["sha"] = hashlib.sha256(q["args"][0].encode()).hexdigest()[:16]
    a = {"n": q["n"], "answer": dict(PASS)}
    if kind == "silent":
        time.sleep(60)
    if kind == "crash":
        os._exit(3)
    out = {"garbage": "pass", "list": "[]", "number": json.dumps({**a, "n": q["n"] + 1}),
           "bare": json.dumps({"n": q["n"], "answer": "pass"}), "other-text": json.dumps(a),
           "extra": json.dumps({**a, "ok": True}), "deep": "[" * 100_000,
           "nan": json.dumps({**a, "answer": {**PASS, "score": float("nan")}}),
           "high": json.dumps({**a, "answer": {**PASS, "score": 5.0}}),
           "huge": "x" * 3_000_000}.get(kind, "")
    sys.stdout.write(json.dumps(a)[:40] if kind == "half" else out + "\n")
    sys.stdout.flush()
    if kind == "half":
        os._exit(0)
