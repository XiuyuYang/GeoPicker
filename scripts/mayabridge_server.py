# -*- coding: utf-8 -*-
"""
SoftBridge server — paste this entire file into Maya's Script Editor
(Python tab) and execute it once.  It starts a background TCP thread
listening on port 50012.

Protocol:
  - Client sends: <python_code>\n
  - Server replies: {"result": <value_or_null>, "logs": "<printed_output>", "error": "<msg_or_null>"}\n

Running it a second time is safe — it kills the old server first.
"""
import sys
import socket
import threading
import traceback
import json

_BRIDGE_PORT = 50012
_bridge_server = None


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

        import io
        old_stdout = sys.stdout
        old_stderr = sys.stderr
        capture = io.StringIO()
        sys.stdout = capture
        sys.stderr = capture

        result = None
        error = None
        try:
            try:
                result = eval(code, {"__builtins__": __builtins__})
            except SyntaxError:
                exec(code, {"__builtins__": __builtins__})
                result = "OK"
        except Exception:
            error = traceback.format_exc()
        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr

        logs = capture.getvalue()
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


# ---- Stop old server if running ----
if _bridge_server is not None:
    try:
        _bridge_server.close()
    except Exception:
        pass

# ---- Start new server ----
_bridge_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
_bridge_server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
_bridge_server.bind(("127.0.0.1", _BRIDGE_PORT))
_bridge_server.listen(5)

_t = threading.Thread(target=_serve, args=(_bridge_server,))
_t.daemon = True
_t.start()

print("[SoftBridge] Server started on port {0}".format(_BRIDGE_PORT))
