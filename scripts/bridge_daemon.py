# -*- coding: utf-8 -*-
"""
Bridge daemon — runs on the user's Windows host.

Bridges a file-based "mailbox" (used by Claude's sandbox) to:
  - Maya SoftBridge server (127.0.0.1:50012)
  - mss screenshot of the monitor containing Maya
  - simple ping/health

Directory layout (relative to repo root):
    bridge_io/
        inbox/     # request files <id>.req.json (written by client)
        outbox/    # response files <id>.res.json / <id>.png

Usage (on Windows host):
    python scripts/bridge_daemon.py

Request JSON schema (written to inbox):
    {
        "id": "<uuid>",
        "type": "maya" | "shot" | "ping",
        "code": "<python>",     # maya only
        "timeout": 30,          # maya only, optional
        "path": "<png path>"    # shot only, optional. absolute or relative to outbox
    }

Response JSON schema (written to outbox as <id>.res.json):
    {
        "id": "<uuid>",
        "ok": true|false,
        "type": "maya"|"shot"|"ping",
        "result": <any>,        # maya: bridge result; shot: output png path
        "logs": "<string>",     # maya: captured stdout/stderr
        "error": "<string>|null"
    }

Python 3 recommended (mss prefers py3). Atomic writes via os.replace so the
sandbox never reads a half-written file.
"""
from __future__ import print_function

import json
import os
import socket
import sys
import time
import traceback

try:
    import queue as _queue  # py3
except ImportError:
    import Queue as _queue  # py2

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
IO_DIR = os.path.join(ROOT, "bridge_io")
INBOX = os.path.join(IO_DIR, "inbox")
OUTBOX = os.path.join(IO_DIR, "outbox")

MAYA_HOST = "127.0.0.1"
MAYA_PORT = 50012

POLL_INTERVAL = 0.2


# ---------- helpers ----------

def log(msg):
    sys.stdout.write("[bridge-daemon] {0}\n".format(msg))
    sys.stdout.flush()


def ensure_dirs():
    for d in (INBOX, OUTBOX):
        if not os.path.isdir(d):
            os.makedirs(d)


def atomic_write(path, data, binary=False):
    tmp = path + ".tmp"
    mode = "wb" if binary else "w"
    encoding = None if binary else "utf-8"
    if binary:
        with open(tmp, mode) as f:
            f.write(data)
    else:
        with open(tmp, mode, encoding=encoding) as f:
            f.write(data)
    os.replace(tmp, path)


def write_response(req_id, payload):
    atomic_write(
        os.path.join(OUTBOX, req_id + ".res.json"),
        json.dumps(payload, ensure_ascii=False),
    )


# ---------- handlers ----------

def handle_maya(req):
    code = req.get("code", "")
    timeout = float(req.get("timeout", 30))
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(timeout)
        s.connect((MAYA_HOST, MAYA_PORT))
        s.sendall((code.strip() + "\n").encode("utf-8"))
        buf = b""
        while True:
            chunk = s.recv(4096)
            if not chunk:
                break
            buf += chunk
            if buf.endswith(b"\n"):
                break
        s.close()
        resp = json.loads(buf.decode("utf-8"))
        return {
            "ok": resp.get("error") is None,
            "result": resp.get("result"),
            "logs": resp.get("logs", ""),
            "error": resp.get("error"),
        }
    except Exception:
        return {
            "ok": False,
            "result": None,
            "logs": "",
            "error": traceback.format_exc(),
        }


def handle_shot(req, req_id):
    try:
        import mss
        import mss.tools
    except ImportError:
        return {
            "ok": False,
            "result": None,
            "logs": "",
            "error": "mss not installed on host — run: pip install mss",
        }

    # Reuse monitor-finding logic from screenshot_maya.py
    maya_rect = None
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        result = [None]

        def enum_cb(hwnd, lparam):
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value
                if "Maya" in title and "Autodesk" in title:
                    rect = wintypes.RECT()
                    user32.GetWindowRect(hwnd, ctypes.byref(rect))
                    result[0] = (rect.left, rect.top, rect.right, rect.bottom)
            return True

        EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_int, ctypes.c_int)
        user32.EnumWindows(EnumWindowsProc(enum_cb), 0)
        maya_rect = result[0]
    except Exception:
        maya_rect = None

    # Determine output path
    out_path = req.get("path")
    if not out_path:
        out_path = os.path.join(OUTBOX, req_id + ".png")
    elif not os.path.isabs(out_path):
        out_path = os.path.join(OUTBOX, out_path)

    try:
        with mss.mss() as sct:
            monitors = sct.monitors[1:]
            if not monitors:
                raise RuntimeError("no monitors detected")
            target = None
            if maya_rect:
                mx, my = maya_rect[0], maya_rect[1]
                for mon in monitors:
                    if (mon["left"] <= mx < mon["left"] + mon["width"]
                            and mon["top"] <= my < mon["top"] + mon["height"]):
                        target = mon
                        break
            if target is None:
                target = monitors[1] if len(monitors) > 1 else monitors[0]
            shot = sct.grab(target)
            # write to tmp, then rename atomically
            tmp_path = out_path + ".tmp"
            mss.tools.to_png(shot.rgb, shot.size, output=tmp_path)
            os.replace(tmp_path, out_path)
        return {"ok": True, "result": out_path, "logs": "", "error": None}
    except Exception:
        return {"ok": False, "result": None, "logs": "",
                "error": traceback.format_exc()}


def handle_ping(req):
    # also try to reach Maya
    maya_ok = False
    maya_err = None
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(2.0)
        s.connect((MAYA_HOST, MAYA_PORT))
        s.sendall(b"True\n")
        buf = b""
        while True:
            chunk = s.recv(4096)
            if not chunk:
                break
            buf += chunk
            if buf.endswith(b"\n"):
                break
        s.close()
        maya_ok = True
    except Exception as e:
        maya_err = str(e)

    return {
        "ok": True,
        "result": {
            "daemon": "alive",
            "pid": os.getpid(),
            "maya_bridge": "ok" if maya_ok else "down",
            "maya_error": maya_err,
        },
        "logs": "",
        "error": None,
    }


# ---------- main loop ----------

def dispatch(req_path):
    try:
        with open(req_path, "r", encoding="utf-8") as f:
            req = json.load(f)
    except Exception:
        log("failed to read {0}: {1}".format(req_path, traceback.format_exc()))
        try:
            os.remove(req_path)
        except Exception:
            pass
        return

    req_id = req.get("id") or os.path.splitext(os.path.basename(req_path))[0].replace(".req", "")
    rtype = req.get("type", "maya")

    log("-> {0} [{1}]".format(rtype, req_id))
    try:
        if rtype == "maya":
            res = handle_maya(req)
        elif rtype == "shot":
            res = handle_shot(req, req_id)
        elif rtype == "ping":
            res = handle_ping(req)
        else:
            res = {"ok": False, "result": None, "logs": "",
                   "error": "unknown type: {0}".format(rtype)}
    except Exception:
        res = {"ok": False, "result": None, "logs": "",
               "error": traceback.format_exc()}

    res["id"] = req_id
    res["type"] = rtype
    try:
        write_response(req_id, res)
    finally:
        try:
            os.remove(req_path)
        except Exception:
            pass

    status = "ok" if res.get("ok") else "ERR"
    log("<- {0} [{1}] {2}".format(rtype, req_id, status))


def main():
    ensure_dirs()
    log("watching {0}".format(INBOX))
    log("writing to {0}".format(OUTBOX))
    log("maya bridge target: {0}:{1}".format(MAYA_HOST, MAYA_PORT))
    try:
        while True:
            try:
                # sort by mtime so older requests go first
                entries = []
                for name in os.listdir(INBOX):
                    if name.endswith(".req.json"):
                        p = os.path.join(INBOX, name)
                        try:
                            entries.append((os.path.getmtime(p), p))
                        except OSError:
                            pass
                entries.sort()
                for _, p in entries:
                    dispatch(p)
            except Exception:
                log("loop error: " + traceback.format_exc())
            time.sleep(POLL_INTERVAL)
    except KeyboardInterrupt:
        log("stopped.")


if __name__ == "__main__":
    main()
