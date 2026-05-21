# -*- coding: utf-8 -*-
"""
GeoPicker smoke test — execute inside Maya (Python 2.7).

Writes JSON report to temp/smoke_report.json and prints SMOKE_JSON:<payload>.
"""
from __future__ import print_function
import sys
import os
import json
import traceback
import tempfile

def _find_project_root():
    """Resolve GeoPicker root without relying on __file__ (exec() has none)."""
    try:
        _here = os.path.abspath(__file__)
        return os.path.dirname(os.path.dirname(_here))
    except NameError:
        pass
    for p in sys.path:
        if not p:
            continue
        candidate = os.path.join(p, "geopicker.py")
        if os.path.isfile(candidate):
            return os.path.abspath(p)
    return r"d:\Work\GeoPicker"


ROOT = _find_project_root()
if isinstance(ROOT, bytes):
    ROOT = ROOT.decode(sys.getfilesystemencoding() or "mbcs")

if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

for _mod in list(sys.modules.keys()):
    if _mod == "geopicker" or _mod.startswith("core.") or \
       _mod.startswith("ui.") or _mod.startswith("plugins."):
        del sys.modules[_mod]

import maya.cmds as cmds

try:
    from core.preview_manager import PreviewManager
    PreviewManager()._remove_stale_preview_nodes()
except Exception:
    pass

REPORT_PATH = os.path.join(ROOT, "temp", "smoke_report.json")
WORK_DIR = os.path.join(tempfile.gettempdir(), "GeoPicker_smoke_work")
TEST_MESH = "GeoPicker_smoke_sphere"

report = {"ok": True, "root": ROOT, "checks": []}


def record(name, passed, detail=""):
    report["checks"].append({
        "name": name,
        "pass": bool(passed),
        "detail": detail,
    })
    if not passed:
        report["ok"] = False


def _preview_refs_left():
    for r in (cmds.ls(type="reference") or []):
        short = r.split("|")[-1]
        if "GeoPickerPreview" in short:
            return True
    for n in (cmds.ls("_GeoPicker_Preview", long=True) or []):
        try:
            if cmds.referenceQuery(n, isNodeReferenced=True):
                return True
        except Exception:
            pass
        kids = cmds.listRelatives(n, children=True, fullPath=True) or []
        if kids:
            return True
    return False


try:
    os.makedirs(os.path.join(ROOT, "temp"))
except Exception:
    pass
try:
    os.makedirs(WORK_DIR)
except Exception:
    pass

# ---- cleanup prior test mesh ----
if cmds.objExists(TEST_MESH):
    cmds.delete(TEST_MESH)

# 1) Plugin loader
try:
    from core.plugin_loader import load_plugins
    plugins = load_plugins(os.path.join(ROOT, "plugins"))
    record("plugin_loader", len(plugins) >= 1,
           "loaded={0}".format(len(plugins)))
except Exception as e:
    record("plugin_loader", False, traceback.format_exc())

# 2) Maya PolyReduce generates FBX (explicit plugin — not Houdini)
fbx_path = None
smoke_mesh_long = None
poly_plugin = None
for p in plugins:
    if p["meta"].get("id") == "maya_polyreduce":
        poly_plugin = p
        break

try:
    sphere = cmds.polySphere(name=TEST_MESH, radius=1, subdivisionsAxis=8,
                             subdivisionsHeight=6)[0]
    smoke_mesh_long = cmds.ls(sphere, long=True)[0]
    if not poly_plugin:
        record("polyreduce_fbx", False, "maya_polyreduce plugin missing")
    else:
        fbx_path = poly_plugin["module"].generate_simplified(
            smoke_mesh_long, WORK_DIR, {"percentage": 50.0})
        record("polyreduce_fbx", fbx_path and os.path.isfile(fbx_path),
               fbx_path or "no path")
except Exception as e:
    record("polyreduce_fbx", False, traceback.format_exc())

# 3) Preview load + clear
if fbx_path and os.path.isfile(fbx_path) and smoke_mesh_long:
    try:
        from core.preview_manager import PreviewManager
        pm = PreviewManager()
        pm.preview(fbx_path, smoke_mesh_long)
        has_ref = _preview_refs_left()
        pm.clear()
        cleared = not _preview_refs_left()
        record("preview_clear", cleared and has_ref,
               "had_ref={0} cleared={1}".format(has_ref, cleared))
    except Exception as e:
        record("preview_clear", False, traceback.format_exc())
else:
    record("preview_clear", False, "skipped: no fbx")

# 4) Cache manager round-trip
if fbx_path and poly_plugin and smoke_mesh_long:
    try:
        from core.cache_manager import CacheManager
        cm = CacheManager(WORK_DIR)
        pid = poly_plugin["meta"]["id"]
        cm.set(smoke_mesh_long, pid, fbx_path)
        cm.save()
        got = cm.get(smoke_mesh_long, pid)
        record("cache_roundtrip", got == fbx_path,
               "got={0}".format(got))
    except Exception as e:
        record("cache_roundtrip", False, traceback.format_exc())
else:
    record("cache_roundtrip", False, "skipped: no fbx")

# 5) Dock closeEvent cleanup (no UI show — direct instance)
if fbx_path and os.path.isfile(fbx_path) and smoke_mesh_long:
    try:
        from ui.dock import GeoPickerDock
        from PySide2.QtGui import QCloseEvent
        dock = GeoPickerDock()
        dock._preview_mgr.preview(fbx_path, smoke_mesh_long)
        dock.closeEvent(QCloseEvent())
        watcher_stopped = (
            dock._watcher is None or dock._watcher._job_id is None)
        preview_gone = not _preview_refs_left()
        record("dock_close_cleanup", watcher_stopped and preview_gone,
               "watcher_stopped={0} preview_gone={1}".format(
                   watcher_stopped, preview_gone))
        dock.deleteLater()
    except Exception as e:
        record("dock_close_cleanup", False, traceback.format_exc())
else:
    record("dock_close_cleanup", False, "skipped: no fbx")

# ---- teardown test mesh ----
if cmds.objExists(TEST_MESH):
    cmds.delete(TEST_MESH)

# ---- write report ----
try:
    with open(REPORT_PATH, "w") as f:
        json.dump(report, f, indent=2)
except Exception:
    pass

print("SMOKE_JSON:" + json.dumps(report))
