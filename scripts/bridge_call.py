# -*- coding: utf-8 -*-
"""
bridge_call — sandbox-side client for bridge_daemon.

Drops a request into bridge_io/inbox/ and polls bridge_io/outbox/ for the
matching response. Prints result to stdout, errors to stderr.

Usage (from inside Claude's sandbox, i.e. repo mounted at /sessions/.../mnt/GeoPicker):

    # send code to Maya
    python3 scripts/bridge_call.py maya "cmds.ls(sl=True)"

    # run multi-line / exec
    python3 scripts/bridge_call.py maya - <<'PY'
    import maya.cmds as cmds
    print(cmds.ls(type='mesh'))
    PY

    # screenshot — saves to bridge_io/outbox/<id>.png and prints the host path
    python3 scripts/bridge_call.py shot

    # screenshot with explicit filename (relative paths go under outbox/)
    python3 scripts/bridge_call.py shot latest.png

    # health check
    python3 scripts/bridge_call.py ping
"""
from __future__ import print_function

import json
import os
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
IO_DIR = os.path.join(ROOT, "bridge_io")
INBOX = os.path.join(IO_DIR, "inbox")
OUTBOX = os.path.join(IO_DIR, "outbox")

DEFAULT_TIMEOUT = 60.0
POLL = 0.15


def _ensure_dirs():
    for d in (INBOX, OUTBOX):
        if not os.path.isdir(d):
            os.makedirs(d)


def _atomic_write_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, path)


def call(req, timeout=DEFAULT_TIMEOUT):
    _ensure_dirs()
    req_id = req.setdefault("id", uuid.uuid4().hex)
    req_path = os.path.join(INBOX, req_id + ".req.json")
    res_path = os.path.join(OUTBOX, req_id + ".res.json")
    _atomic_write_json(req_path, req)

    deadline = time.time() + timeout
    while time.time() < deadline:
        if os.path.exists(res_path):
            # small delay in case rename is mid-flight
            try:
                with open(res_path, "r") as f:
                    res = json.load(f)
                try:
                    os.remove(res_path)
                except OSError:
                    pass
                return res
            except ValueError:
                time.sleep(POLL)
                continue
        time.sleep(POLL)

    # timeout — best-effort cleanup
    try:
        os.remove(req_path)
    except OSError:
        pass
    raise RuntimeError("bridge_call: timed out after {0}s waiting for daemon. "
                       "Is bridge_daemon.py running on the Windows host?".format(timeout))


def _read_code_arg(code_arg):
    if code_arg == "-":
        return sys.stdin.read()
    return code_arg


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)

    cmd = sys.argv[1]
    if cmd == "maya":
        if len(sys.argv) < 3:
            sys.exit("usage: bridge_call.py maya <code|->")
        code = _read_code_arg(sys.argv[2])
        res = call({"type": "maya", "code": code})
        if res.get("logs"):
            sys.stderr.write(res["logs"])
        if not res.get("ok"):
            sys.stderr.write("ERROR: {0}\n".format(res.get("error")))
            sys.exit(1)
        result = res.get("result")
        if result is not None:
            print(result if isinstance(result, str) else json.dumps(result, ensure_ascii=False))

    elif cmd == "shot":
        path = sys.argv[2] if len(sys.argv) >= 3 else None
        req = {"type": "shot"}
        if path:
            req["path"] = path
        res = call(req, timeout=30)
        if not res.get("ok"):
            sys.stderr.write("ERROR: {0}\n".format(res.get("error")))
            sys.exit(1)
        # result is the Windows path; also print sandbox path for convenience
        host_path = res.get("result")
        sandbox_path = _host_to_sandbox(host_path) if host_path else None
        print(json.dumps({"host_path": host_path, "sandbox_path": sandbox_path}, ensure_ascii=False))

    elif cmd == "ping":
        res = call({"type": "ping"}, timeout=5)
        print(json.dumps(res, ensure_ascii=False, indent=2))

    else:
        sys.exit("unknown command: {0}".format(cmd))


def _host_to_sandbox(host_path):
    """Best-effort Windows path -> sandbox mount path for this repo."""
    if not host_path:
        return None
    # If the daemon wrote into our OUTBOX, translate directly using our own root.
    # Normalise separators.
    hp = host_path.replace("\\", "/")
    # find last occurrence of "bridge_io/outbox"
    marker = "bridge_io/outbox"
    idx = hp.lower().find(marker)
    if idx >= 0:
        rel = hp[idx + len(marker):].lstrip("/")
        return os.path.join(OUTBOX, rel)
    return None


if __name__ == "__main__":
    main()
