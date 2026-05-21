# -*- coding: utf-8 -*-
"""
Run GeoPicker smoke test via Maya SoftBridge (port 50012).

verify: exit 0 and temp/smoke_report.json has "ok": true

Usage:
    python scripts/run_smoke.py
    python scripts/run_smoke.py --port 50012
"""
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
    ap.add_argument("--timeout", type=float, default=120)
    args = ap.parse_args()

    smoke_path = os.path.join(ROOT, "scripts", "smoke_in_maya.py")
    smoke_path_esc = smoke_path.replace("\\", "\\\\")
    # compile(..., path) sets __file__ inside the executed module body
    cmd = (
        "exec(compile(open(r'{0}').read(), r'{0}', 'exec'))".format(smoke_path_esc)
    )

    client = os.path.join(ROOT, "scripts", "client.py")
    print("[smoke] Connecting Maya at {0}:{1}...".format(args.host, args.port))
    proc = subprocess.Popen(
        [sys.executable, client, "--host", args.host,
         "--port", str(args.port), "--timeout", str(args.timeout),
         "--cmd", cmd],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    out, err = proc.communicate()
    out_text = out.decode("utf-8", errors="replace")
    err_text = err.decode("utf-8", errors="replace")
    if err_text:
        sys.stderr.write(err_text)
    # Maya bridge logs and SMOKE_JSON may arrive on stderr
    text = out_text + "\n" + err_text

    report = None
    for line in text.splitlines():
        if line.startswith("SMOKE_JSON:"):
            report = json.loads(line[len("SMOKE_JSON:"):])
            break

    report_path = os.path.join(ROOT, "temp", "smoke_report.json")
    if report is None and os.path.isfile(report_path):
        with open(report_path, "r") as f:
            report = json.load(f)

    if report is None:
        print("[smoke] FAIL: no report (Maya output below)")
        print(text)
        sys.exit(1)

    print("[smoke] Report: {0}".format(report_path))
    for chk in report.get("checks", []):
        mark = "PASS" if chk.get("pass") else "FAIL"
        print("  [{0}] {1}: {2}".format(
            mark, chk.get("name"), chk.get("detail", "")))

    if report.get("ok"):
        print("[smoke] ALL PASSED")
        sys.exit(0)
    print("[smoke] FAILED")
    sys.exit(1)


if __name__ == "__main__":
    main()
