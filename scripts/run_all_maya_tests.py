# -*- coding: utf-8 -*-
"""Run Maya bridge E2E test from repo root."""
from __future__ import print_function
import sys
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLIENT = os.path.join(ROOT, "scripts", "client.py")
TESTS = ["e2e_user_sequence_maya.py"]

failed = []
for t in TESTS:
    print("=" * 60)
    print("RUN " + t)
    cmd = [
        sys.executable,
        CLIENT,
        "--timeout",
        "300",
        "--cmd",
        "import os; ROOT=r'%s'; execfile(os.path.join(ROOT, 'scripts', '%s'))"
        % (ROOT, t),
    ]
    if subprocess.call(cmd) != 0:
        failed.append(t)

print("=" * 60)
if failed:
    print("SUITE FAILED: " + ", ".join(failed))
    sys.exit(1)
print("SUITE OK")
