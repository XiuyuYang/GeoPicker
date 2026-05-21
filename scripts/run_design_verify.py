# -*- coding: utf-8 -*-
"""
Run GeoPicker design compliance verification in Maya (SoftBridge 50012).

verify: exit 0 and temp/design_verify_report.json summary.fail == 0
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
    ap.add_argument("--timeout", type=float, default=300)
    args = ap.parse_args()

    script = os.path.join(ROOT, "scripts", "design_verify_maya.py")
    esc = script.replace("\\", "\\\\")
    cmd = "exec(compile(open(r'{0}').read(), r'{0}', 'exec'))".format(esc)

    client = os.path.join(ROOT, "scripts", "client.py")
    print("[design] Maya {0}:{1} ...".format(args.host, args.port))
    proc = subprocess.Popen(
        [sys.executable, client, "--host", args.host,
         "--port", str(args.port), "--timeout", str(args.timeout), "--cmd", cmd],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    out, err = proc.communicate()
    text = out.decode("utf-8", errors="replace") + "\n" + err.decode(
        "utf-8", errors="replace")
    if err:
        sys.stderr.write(err.decode("utf-8", errors="replace"))

    report = None
    for line in text.splitlines():
        if line.startswith("DESIGN_JSON:"):
            report = json.loads(line[len("DESIGN_JSON:"):])
            break

    report_path = os.path.join(ROOT, "temp", "design_verify_report.json")
    if report is None and os.path.isfile(report_path):
        with open(report_path, "r") as f:
            report = json.load(f)

    if report is None:
        print("[design] FAIL: no report")
        print(text[-4000:])
        sys.exit(1)

    print("[design] Report: {0}".format(report_path))
    print("")

    def _out(msg):
        line = msg + "\n"
        try:
            if hasattr(sys.stdout, "buffer"):
                sys.stdout.buffer.write(line.encode("utf-8", errors="replace"))
            else:
                print(msg)
        except Exception:
            print(repr(msg)[:200])

    for r in report.get("requirements", []):
        st = r.get("status", "?").upper()
        _out("  [{0}] {1} | {2}".format(st, r.get("id"), r.get("id")))
        if r.get("detail"):
            _out("         {0}".format(r.get("detail")))

    if report.get("deviations"):
        _out("")
        _out("  --- deviations from GEOPICKER_PLAN (not failures) ---")
        for d in report["deviations"]:
            _out("  [DEV] {0}".format(d.get("id")))
            _out("         {0}".format(d.get("detail", "")))

    s = report.get("summary", {})
    print("")
    print("[design] pass={0} fail={1} skip={2} deviation={3}".format(
        s.get("pass", 0), s.get("fail", 0),
        s.get("skip", 0), s.get("deviation", 0)))

    if report.get("ok"):
        print("[design] COMPLIANT (required checks passed)")
        sys.exit(0)
    print("[design] NON-COMPLIANT")
    sys.exit(1)


if __name__ == "__main__":
    main()
