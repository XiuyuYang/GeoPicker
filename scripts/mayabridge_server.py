# -*- coding: utf-8 -*-
"""
SoftBridge server — paste this entire file into Maya's Script Editor
(Python tab) and execute it once.  It starts a background TCP thread
listening on port 50012.

All client code runs on the Maya MAIN thread via executeDeferred
(required for workspaceControl / Qt UI).

Protocol:
  - Client sends: <python_code>\n
  - Server replies: {"result": <value_or_null>, "logs": "<printed_output>", "error": "<msg_or_null>"}\n
"""
from __future__ import print_function
import sys
import socket
import threading
import traceback
import json
import time

_BRIDGE_PORT = 50012
_bridge_server = None
_MAX_WAIT_SEC = 600.0


def _run_on_main_thread(code, capture):
    """Execute client code on Maya UI thread."""
    import maya.utils
    import io

    state = {"done": False, "result": None, "error": None}

    def _job():
        old_stdout = sys.stdout
        old_stderr = sys.stderr
        sys.stdout = capture
        sys.stderr = capture
        try:
            try:
                state["result"] = eval(code, {"__builtins__": __builtins__})
            except SyntaxError:
                exec(code, {"__builtins__": __builtins__})
                state["result"] = "OK"
        except Exception:
            state["error"] = traceback.format_exc()
        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr
            state["done"] = True

    maya.utils.executeDeferred(_job)

    deadline = time.time() + _MAX_WAIT_SEC
    while time.time() < deadline:
        if state["done"]:
            break
        time.sleep(0.05)

    if not state["done"]:
        state["error"] = "Timeout waiting for Maya main thread ({0}s)".format(
            _MAX_WAIT_SEC
        )

    return state["result"], state["error"]


def _handle(conn):
    try:
        buf = b""
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            buf += chunk
            if buf.endswith(b"\n"):
                break
        code = buf.decode("utf-8").strip()

        import sys
        if sys.version_info[0] < 3:
            try:
                from cStringIO import StringIO as _CaptureIO
            except ImportError:
                from StringIO import StringIO as _CaptureIO
        else:
            from io import StringIO as _CaptureIO
        capture = _CaptureIO()
        result, error = _run_on_main_thread(code, capture)
        logs = capture.getvalue()
        if not isinstance(logs, type(u"")):
            try:
                logs = logs.decode("utf-8", "replace")
            except Exception:
                logs = unicode(logs) if sys.version_info[0] < 3 else str(logs)  # noqa: F821

        resp = {"result": result, "logs": logs}
        if error:
            resp["error"] = error

        payload = json.dumps(resp, ensure_ascii=False) + "\n"
        conn.sendall(payload.encode("utf-8"))
    except Exception:
        pass
    finally:
        try:
            conn.close()
        except Exception:
            pass


def _serve(srv):
    while True:
        try:
            conn, _ = srv.accept()
        except Exception:
            break
        t = threading.Thread(target=_handle, args=(conn,))
        t.daemon = True
        t.start()


if _bridge_server is not None:
    try:
        _bridge_server.close()
    except Exception:
        pass

_bridge_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
_bridge_server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
_bridge_server.bind(("127.0.0.1", _BRIDGE_PORT))
_bridge_server.listen(5)

_t = threading.Thread(target=_serve, args=(_bridge_server,))
_t.daemon = True
_t.start()

print("[SoftBridge] Server started on port {0} (main-thread exec)".format(_BRIDGE_PORT))
