# -*- coding: utf-8 -*-
"""
GeoPicker launcher — run inside Maya Script Editor (Python tab).

Reloads modules, cleans old scriptJobs / workspaceControls, then launches.
This is the only supported entry point.
"""
from __future__ import print_function
import sys
import os
import maya.cmds as cmds


def _resolve_tool_root():
    """Works with execfile() in Script Editor (no __file__) and normal import."""
    try:
        root = os.path.dirname(os.path.abspath(__file__))
        if os.path.isfile(os.path.join(root, "geopicker.py")):
            return root
    except NameError:
        pass
    for p in sys.path:
        if not p:
            continue
        p = os.path.abspath(p)
        if os.path.isfile(os.path.join(p, "geopicker.py")):
            return p
    return r"d:\Work\GeoPicker"


_ROOT = _resolve_tool_root()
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

# ---- 2. Close GeoPicker UI (workspaceControl + floating Qt windows) ----
for _name in ["GeoPicker", "GeoPickerWorkspaceControl",
              "GeoPickerWorkspaceControlWorkspaceControl"]:
    if cmds.workspaceControl(_name, exists=True):
        try:
            cmds.deleteUI(_name)
            print("[GeoPicker] Deleted workspaceControl: " + _name)
        except Exception:
            pass
try:
    import __main__
    __main__.geopicker_dock = None
except Exception:
    pass
try:
    import geopicker as _gp
    _gp._dock_instance = None
    _gp.close()
    print("[GeoPicker] Closed previous panel instance")
except Exception:
    pass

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
import traceback
try:
    import geopicker
    geopicker._dock_instance = None
    geopicker.launch(force_new=True)
    _bid = getattr(geopicker, "BUILD_ID", "unknown")
    print("[GeoPicker] Launch OK build=" + str(_bid))
    print("[GeoPicker] Panel recreated (force_new) — check right-side dock")
except Exception:
    traceback.print_exc()
    raise
