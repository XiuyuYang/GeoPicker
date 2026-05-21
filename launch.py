# -*- coding: utf-8 -*-
"""
GeoPicker dev launcher — run inside Maya Script Editor.

Reloads modules, cleans old scriptJobs / workspaceControls, then launches.
"""
from __future__ import print_function
import sys
import os
import maya.cmds as cmds

_ROOT = os.path.dirname(os.path.abspath(__file__))
if isinstance(_ROOT, bytes):
    _ROOT = _ROOT.decode(sys.getfilesystemencoding() or "mbcs")

if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

# ---- 1. Kill old GeoPicker scriptJobs ----
try:
    for _job_str in cmds.scriptJob(listJobs=True) or []:
        if "selection_watcher" in _job_str or "GeoPicker" in _job_str \
                or "SelectionWatcher" in _job_str:
            try:
                _job_id = int(_job_str.split(":")[0].strip())
                if cmds.scriptJob(exists=_job_id):
                    cmds.scriptJob(kill=_job_id, force=True)
                    print("[GeoPicker] Killed scriptJob: " + str(_job_id))
            except Exception:
                pass
except Exception:
    pass

# ---- 2. Remove old workspaceControls ----
for _name in ["GeoPicker", "GeoPickerWorkspaceControl",
              "GeoPickerWorkspaceControlWorkspaceControl"]:
    if cmds.workspaceControl(_name, exists=True):
        cmds.deleteUI(_name)
        print("[GeoPicker] Removed: " + _name)

# ---- 3. Delete .pyc so Maya loads fresh source ----
for _dirpath, _dirnames, _filenames in os.walk(_ROOT):
    for _fname in _filenames:
        if _fname.endswith(".pyc"):
            try:
                os.remove(os.path.join(_dirpath, _fname))
            except Exception:
                pass

# ---- 4. Force-reload GeoPicker modules ----
for _mod in list(sys.modules.keys()):
    if _mod == "geopicker" or _mod.startswith("core.") or \
       _mod.startswith("ui.") or _mod.startswith("plugins."):
        del sys.modules[_mod]

# ---- 5. Launch ----
import geopicker
geopicker.launch()
