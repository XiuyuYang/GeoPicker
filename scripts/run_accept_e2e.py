# -*- coding: utf-8 -*-
"""Run Release 1 UI E2E acceptance inside Maya (SoftBridge 50012)."""
from __future__ import print_function
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=50012)
    ap.add_argument("--timeout", type=float, default=600)
    args = ap.parse_args()

    script = os.path.join(ROOT, "scripts", "accept_e2e_maya.py")
    esc = script.replace("\\", "\\\\")
    cmd = "exec(compile(open(r'{0}').read(), r'{0}', 'exec'))".format(esc)
    client = os.path.join(ROOT, "scripts", "client.py")

    print("[accept-e2e] Maya {0}:{1} ...".format(args.host, args.port))
    proc = subprocess.Popen(
        [sys.executable, client, "--host", args.host,
         "--port", str(args.port), "--timeout", str(args.timeout), "--cmd", cmd],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    out, err = proc.communicate()
    text = out.decode("utf-8", errors="replace") + "\n" + err.decode(
        "utf-8", errors="replace")
    if err:
        sys.stderr.write(err.decode("utf-8", errors="replace"))

    report = None
    for line in text.splitlines():
        if line.startswith("ACCEPT_JSON:"):
            report = json.loads(line[len("ACCEPT_JSON:"):])
            break

    path = os.path.join(ROOT, "temp", "accept_e2e_report.json")
    if report is None and os.path.isfile(path):
        with open(path, "r") as f:
            report = json.load(f)

    if report is None:
        print("[accept-e2e] FAIL: no report")
        sys.exit(1)

    print("[accept-e2e] Report: {0}".format(path))
    for c in report.get("checks", []):
        mark = "PASS" if c.get("pass") else "FAIL"
        line = "  [{0}] {1}".format(mark, c.get("name"))
        try:
            if hasattr(sys.stdout, "buffer"):
                sys.stdout.buffer.write((line + "\n").encode("utf-8", errors="replace"))
            else:
                print(line)
        except Exception:
            print(repr(c.get("name")))
        if c.get("detail"):
            d = "         {0}".format(c.get("detail"))
            try:
                if hasattr(sys.stdout, "buffer"):
                    sys.stdout.buffer.write(d.encode("utf-8", errors="replace") + b"\n")
                else:
                    print(d)
            except Exception:
                pass

    if report.get("ok"):
        print("[accept-e2e] RELEASE 1 E2E PASSED")
        sys.exit(0)
    print("[accept-e2e] RELEASE 1 E2E FAILED")
    sys.exit(1)


if __name__ == "__main__":
    main()
