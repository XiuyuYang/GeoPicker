# -*- coding: utf-8 -*-
"""
SoftBridge client — sends Python code to Maya's bridge server (port 50012).

Usage:
    python scripts/client.py --cmd "cmds.ls(sl=True)"
    python scripts/client.py --port 50012 --cmd "cmds.file(new=True, force=True)"
"""
import argparse
import json
import socket
import sys


def send(code, host="127.0.0.1", port=50012, timeout=30):
    """Send *code* to the bridge server; return (result, logs, error)."""
    msg = code.strip() + "\n"
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    s.connect((host, port))
    s.sendall(msg.encode("utf-8"))
    data = b""
    while True:
        chunk = s.recv(4096)
        if not chunk:
            break
        data += chunk
        if data.endswith(b"\n"):
            break
    s.close()
    resp = json.loads(data.decode("utf-8"))
    return resp.get("result"), resp.get("logs", ""), resp.get("error")


def main():
    ap = argparse.ArgumentParser(description="Send Python code to Maya bridge.")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=50012)
    ap.add_argument("--cmd", required=True, help="Python code to execute in Maya")
    ap.add_argument("--timeout", type=float, default=30)
    args = ap.parse_args()

    result, logs, error = send(args.cmd, args.host, args.port, args.timeout)
    if logs:
        sys.stderr.write(logs)
    if error:
        sys.stderr.write("ERROR: " + error + "\n")
        sys.exit(1)
    if result is not None:
        print(result)


if __name__ == "__main__":
    main()
