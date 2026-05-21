# -*- coding: utf-8 -*-
"""
Run accept_e2e_maya.py once in Maya (single bridge call, no polling loops).
"""
from __future__ import print_function
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "accept_e2e_maya.py")
CLIENT = os.path.join(ROOT, "scripts", "client.py")
REPORT = os.path.join(ROOT, "temp", "accept_e2e_report.json")


def main():
    esc = SCRIPT.replace("\\", "\\\\")
    cmd = "exec(compile(open(r'{0}').read(), r'{0}', 'exec'))".format(esc)
    print("[e2e] Single run in Maya (no retry loop)...")
    proc = subprocess.Popen(
        [sys.executable, CLIENT, "--timeout", "600", "--cmd", cmd],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=ROOT,
    )
    out, err = proc.communicate()
    text = (out + err).decode("utf-8", errors="replace")
    try:
        sys.stdout.buffer.write(text.encode("utf-8", errors="replace"))
    except Exception:
        sys.stdout.write(text.encode("ascii", errors="replace").decode("ascii"))

    if os.path.isfile(REPORT):
        import json
        with open(REPORT, "r", encoding="utf-8") as f:
            rep = json.load(f)
        passed = sum(1 for t in rep.get("tests", []) if t.get("pass"))
        failed = sum(1 for t in rep.get("tests", []) if not t.get("pass"))
        print("\n[e2e] Report: {0} passed, {1} failed".format(passed, failed))
        return 0 if failed == 0 else 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
