# -*- coding: utf-8 -*-
"""Run maya_full_test.py in Maya; panel stays open after test."""
from __future__ import print_function
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=50012)
    ap.add_argument("--timeout", type=float, default=900)
    args = ap.parse_args()

    script = os.path.join(ROOT, "scripts", "maya_full_test.py")
    esc = script.replace("\\", "\\\\")
    cmd = "exec(compile(open(r'{0}').read(), r'{0}', 'exec'))".format(esc)
    client = os.path.join(ROOT, "scripts", "client.py")

    print("[fulltest] Running in Maya (panel will stay open)...")
    proc = subprocess.Popen(
        [sys.executable, client, "--port", str(args.port),
         "--timeout", str(args.timeout), "--cmd", cmd],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    out, err = proc.communicate()
    text = out.decode("utf-8", errors="replace") + "\n" + err.decode(
        "utf-8", errors="replace")
    sys.stderr.write(err.decode("utf-8", errors="replace"))

    report = None
    for line in text.splitlines():
        if line.startswith("FULLTEST_JSON:"):
            report = json.loads(line[len("FULLTEST_JSON:"):])
            break

    path = os.path.join(ROOT, "temp", "maya_full_test_report.json")
    if report is None and os.path.isfile(path):
        with open(path, "r") as f:
            report = json.load(f)

    fails = [c for c in (report or {}).get("checks", []) if not c.get("pass")]
    print("")
    for c in (report or {}).get("checks", []):
        mark = "PASS" if c.get("pass") else "FAIL"
        print("  [{0}] {1}".format(mark, c.get("name")))
        if c.get("detail"):
            try:
                print("        {0}".format(c.get("detail")[:200]))
            except UnicodeEncodeError:
                print("        (detail omitted — see maya_full_test_report.json)")

    if report and report.get("ok"):
        print("\n[fulltest] ALL PASSED — GeoPicker panel should be visible in Maya")
        return 0
    print("\n[fulltest] FAILED ({0} checks)".format(len(fails)))
    return 1


if __name__ == "__main__":
    sys.exit(main())
