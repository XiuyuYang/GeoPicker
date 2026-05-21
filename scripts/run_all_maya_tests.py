# -*- coding: utf-8 -*-
"""Run all Maya bridge tests from repo root."""
from __future__ import print_function
import sys
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLIENT = os.path.join(ROOT, "scripts", "client.py")
TESTS = [
    "test_replace_new_maya.py",
    "test_preview_under_top_maya.py",
    "test_full_flow_maya.py",
]

failed = []
for t in TESTS:
    path = os.path.join(ROOT, "scripts", t)
    print("=" * 60)
    print("RUN " + t)
    cmd = [sys.executable, CLIENT, "--timeout", "180",
           "--cmd", "import os; ROOT=r'%s'; execfile(os.path.join(ROOT, 'scripts', '%s'))" % (ROOT, t)]
    r = subprocess.call(cmd)
    if r != 0:
        failed.append(t)

print("=" * 60)
if failed:
    print("SUITE FAILED: " + ", ".join(failed))
    sys.exit(1)
print("SUITE OK: all tests passed")
