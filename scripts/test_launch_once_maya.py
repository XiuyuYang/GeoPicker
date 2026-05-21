# -*- coding: utf-8 -*-
"""One-shot launch smoke (main thread). Prints LAUNCH_TEST:<dict>"""
from __future__ import print_function
import sys
import traceback

ROOT = r"d:\Work\GeoPicker"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import maya.cmds as cmds

info = {"ok": False}
try:
    import geopicker
    geopicker.emergency_cleanup()
    dock = geopicker.launch()
    wc = "GeoPickerWorkspaceControl"
    wc_count = 0
    for name in ("GeoPicker", "GeoPickerWorkspaceControl"):
        if cmds.workspaceControl(name, exists=True):
            wc_count += 1
    info["dock"] = dock is not None
    info["wc_exists"] = bool(cmds.workspaceControl(wc, exists=True))
    info["wc_count"] = wc_count
    info["plugins"] = len(getattr(dock, "_plugins", []) or []) if dock else 0
    info["layout"] = dock.layout().count() if dock and dock.layout() else 0
    info["ok"] = (
        info["dock"] and info["wc_exists"] and info["wc_count"] == 1
        and info["plugins"] >= 1 and info["layout"] > 0
    )
except Exception:
    info["traceback"] = traceback.format_exc()

print("LAUNCH_TEST:" + repr(info))
