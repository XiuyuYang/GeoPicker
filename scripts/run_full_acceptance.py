# -*- coding: utf-8 -*-
"""
Run full_acceptance_maya.py in Maya + host screenshots + summary.

  python scripts/run_full_acceptance.py
"""
from __future__ import print_function
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    script = os.path.join(ROOT, "scripts", "full_acceptance_maya.py")
    esc = script.replace("\\", "\\\\")
    cmd = "exec(compile(open(r'{0}').read(), r'{0}', 'exec'))".format(esc)
    client = os.path.join(ROOT, "scripts", "client.py")

    print("[acceptance] Running full feature test in Maya (new scene)...")
    proc = subprocess.Popen(
        [sys.executable, client, "--port", "50012", "--timeout", "900", "--cmd", cmd],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    out, err = proc.communicate()
    text = out.decode("utf-8", errors="replace") + err.decode("utf-8", errors="replace")
    sys.stderr.write(err.decode("utf-8", errors="replace"))

    path = os.path.join(ROOT, "temp", "full_acceptance_report.json")
    report = None
    for line in text.splitlines():
        if line.startswith("ACCEPTANCE_JSON:"):
            try:
                report = json.loads(line[len("ACCEPTANCE_JSON:"):])
            except Exception:
                pass
            break
    if report is None and os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as f:
            report = json.load(f)
    # Also parse PASS/FAIL lines from Maya stdout when JSON truncated
    if report is None:
        report = {"ok": True, "features": []}
        for line in text.splitlines():
            if line.startswith("[PASS]") or line.startswith("[FAIL]"):
                parts = line.split(":", 1)
                head = parts[0]
                fid = head.split("]", 1)[-1].strip()
                passed = head.startswith("[PASS]")
                detail = parts[1].strip() if len(parts) > 1 else ""
                report["features"].append({
                    "id": fid, "title": fid, "pass": passed, "detail": detail,
                })
                if not passed:
                    report["ok"] = False

    # Host screenshot of Maya window (UI chrome)
    shot_script = os.path.join(ROOT, "scripts", "screenshot_maya.py")
    host_shot = os.path.join(ROOT, "temp", "acceptance_shots", "HOST_maya_window.png")
    if os.path.isfile(shot_script):
        try:
            subprocess.call(
                [sys.executable, shot_script, host_shot],
                cwd=ROOT,
            )
            if report is not None:
                report.setdefault("screenshots", {})["HOST_maya_window"] = {
                    "path": host_shot,
                    "exists": os.path.isfile(host_shot),
                }
        except Exception as e:
            print("[acceptance] Host screenshot skipped:", e)

    print("")
    print("=" * 60)
    print("GeoPicker Full Acceptance Report")
    print("=" * 60)
    passed = failed = 0
    for f in (report or {}).get("features", []):
        mark = "PASS" if f.get("pass") else "FAIL"
        if f.get("pass"):
            passed += 1
        else:
            failed += 1
        title = f.get("title", "")
        try:
            if isinstance(title, bytes):
                title = title.decode("utf-8", "replace")
        except NameError:
            pass
        print("  [{0}] {1} — {2}".format(mark, f.get("id"), title))
        if f.get("detail") and not f.get("pass"):
            print("        {0}".format(str(f.get("detail"))[:180]))

    print("")
    print("Outliner snapshots: temp/full_acceptance_report.json -> outliner_snapshots")
    print("Viewport shots:     temp/acceptance_shots/")
    print("Maya cmd log:       temp/acceptance_maya_cmd.log")
    if report and report.get("screenshots"):
        for tag, info in report["screenshots"].items():
            if isinstance(info, dict) and info.get("exists"):
                print("  screenshot [{0}]: {1}".format(tag, info.get("path")))

    print("")
    print("Summary: {0} passed, {1} failed, overall={2}".format(
        passed, failed,
        "OK" if report and report.get("ok") else "FAILED"))

    return 0 if report and report.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
