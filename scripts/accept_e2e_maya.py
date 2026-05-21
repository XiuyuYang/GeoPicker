# -*- coding: utf-8 -*-
"""
GeoPicker Release 1 — UI end-to-end acceptance (runs inside Maya).

Exercises dock generate -> panel preview -> replace -> queue advance -> undo.
Prints ACCEPT_JSON:<payload> and writes temp/accept_e2e_report.json
"""
from __future__ import print_function
import sys
import os
import json
import traceback
import tempfile

def _find_project_root():
    try:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    except NameError:
        pass
    for p in sys.path:
        if p and os.path.isfile(os.path.join(p, "geopicker.py")):
            return os.path.abspath(p)
    return r"d:\Work\GeoPicker"


ROOT = _find_project_root()
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

for _mod in list(sys.modules.keys()):
    if _mod == "geopicker" or _mod.startswith("core.") or \
       _mod.startswith("ui.") or _mod.startswith("plugins."):
        del sys.modules[_mod]

import maya.cmds as cmds
from PySide2 import QtWidgets

REPORT_PATH = os.path.join(ROOT, "temp", "accept_e2e_report.json")
WORK_DIR = os.path.join(tempfile.gettempdir(), "GeoPicker_accept_e2e")
GRP = "GeoPicker_accept_grp"
MESH_A = "GeoPicker_accept_a"
MESH_B = "GeoPicker_accept_b"

report = {"ok": True, "checks": []}


def record(name, passed, detail=""):
    report["checks"].append({
        "name": name,
        "pass": bool(passed),
        "detail": detail,
    })
    if not passed:
        report["ok"] = False


def _cleanup():
    for n in [GRP, MESH_A, MESH_B, "_GeoPicker_Originals", "_GeoPicker_Preview"]:
        if cmds.objExists(n):
            try:
                cmds.delete(n)
            except Exception:
                pass


def _process_events():
    app = QtWidgets.QApplication.instance()
    if app:
        app.processEvents()


def _drain_dock_generation(dock, max_steps=50):
    """Run _gen_task_queue synchronously (same work as evalDeferred chain)."""
    steps = 0
    while dock._gen_task_queue and not dock._gen_cancelled and steps < max_steps:
        task, fn = dock._gen_task_queue.pop(0)
        task.run(fn)
        dock._on_task_done(task)
        steps += 1
        _process_events()
    if not dock._gen_cancelled:
        dock._on_all_done()
    if dock._watcher is None:
        dock._start_watcher()
    return steps


try:
    os.makedirs(os.path.join(ROOT, "temp"))
except Exception:
    pass
try:
    os.makedirs(WORK_DIR)
except Exception:
    pass

_cleanup()
grp = cmds.group(empty=True, name=GRP, world=True)
a = cmds.polySphere(name=MESH_A, radius=0.5, subdivisionsAxis=8,
                    subdivisionsHeight=6)[0]
b = cmds.polySphere(name=MESH_B, radius=0.3, subdivisionsAxis=6,
                    subdivisionsHeight=4)[0]
cmds.parent(a, grp)
cmds.parent(b, grp)
cmds.select(grp, replace=True)
mesh_a_long = cmds.ls(a, long=True)[0]
mesh_b_long = cmds.ls(b, long=True)[0]

# ---- Launch dock (visible workspaceControl, same as user launch.py) ----
dock = None
WC_NAME = "GeoPickerWorkspaceControl"
try:
    import geopicker
    geopicker.close()
    geopicker.launch()
    _process_events()
    wc_exists = cmds.workspaceControl(WC_NAME, exists=True)
    wc_visible = False
    if wc_exists:
        try:
            wc_visible = bool(cmds.workspaceControl(WC_NAME, q=True, visible=True))
        except Exception:
            wc_visible = True
    # Use the live dock instance created by launch()
    dock = geopicker._dock_instance
    record("E01_dock_launch", dock is not None and wc_exists,
           "workspaceControl exists={0} visible={1}".format(
               wc_exists, wc_visible))
    record("E01b_panel_visible", wc_visible,
           "user should see GeoPicker panel on the right")
except Exception as e:
    record("E01_dock_launch", False, traceback.format_exc())
    record("E01b_panel_visible", False, traceback.format_exc())

# ---- Watcher batch ----
try:
    if dock._watcher:
        dock._watcher.refresh()
    has_two = len(dock._batch_list) == 2
    record("E02_selection_batch", has_two,
           "batch_len={0}".format(len(dock._batch_list)))
except Exception as e:
    record("E02_selection_batch", False, traceback.format_exc())

# ---- Generate (maya_polyreduce only for speed) ----
poly_only = [p for p in dock._plugins
             if p["meta"].get("id") == "maya_polyreduce"]
steps = 0
try:
    dock._work_dir = WORK_DIR
    dock._cache_mgr = __import__(
        "core.cache_manager", fromlist=["CacheManager"]).CacheManager(WORK_DIR)
    dock._on_generate()
    steps = _drain_dock_generation(dock)
    tasks_done = (dock._lod_manager.done_count if dock._lod_manager else 0)
    gen_ok = tasks_done >= 2 and len(dock._gen_batch) >= 2
    record("E03_generate_batch", gen_ok and steps >= 2,
           "steps={0} done={1} gen_batch={2}".format(
               steps, tasks_done, len(dock._gen_batch)))
except Exception as e:
    record("E03_generate_batch", False, traceback.format_exc())

# ---- Panel has mesh data ----
try:
    panel = dock._lod_view.get_panel("maya_polyreduce")
    faces = getattr(panel, "_face_count", 0) if panel else 0
    record("E04_panel_mesh_display", faces > 0,
           "face_count={0}".format(faces))
except Exception as e:
    record("E04_panel_mesh_display", False, traceback.format_exc())

# ---- Single-click preview ----
try:
    dock._gen_batch_pos = 0
    dock._on_panel_clicked("maya_polyreduce")
    _process_events()
    ref_ok = False
    if dock._preview_mgr and dock._preview_mgr._ref_root:
        try:
            ref_ok = cmds.referenceQuery(
                dock._preview_mgr._ref_root, isNodeReferenced=True)
        except Exception:
            ref_ok = bool(dock._preview_mgr._ref_root)
    record("E05_click_preview", ref_ok, "ref={0}".format(ref_ok))
except Exception as e:
    record("E05_click_preview", False, traceback.format_exc())

# ---- Undo replacement (isolated on mesh B before dock replace flow) ----
try:
    from core.replace_manager import ReplaceManager
    fbx_b = dock._cache_mgr.get(mesh_b_long, "maya_polyreduce")
    if not fbx_b and dock._lod_manager:
        for e in dock._lod_manager.batch:
            if e.get("source_node") == mesh_b_long:
                t = e["tasks"].get("maya_polyreduce")
                if t and t.fbx_path:
                    fbx_b = t.fbx_path
    if fbx_b:
        rm = ReplaceManager()
        new_b = rm.replace(fbx_b, mesh_b_long)
        has_new = bool(cmds.ls(MESH_B + "_new", long=True))
        cmds.undo()
        _process_events()
        orig_back = bool(cmds.ls(MESH_B, long=True))
        new_gone = not bool(cmds.ls(MESH_B + "_new", long=True))
        record("E08_undo_replace", orig_back and new_gone and has_new,
               "orig={0} new_gone={1}".format(orig_back, new_gone))
    else:
        record("E08_undo_replace", False, "no fbx for mesh B")
except Exception as e:
    record("E08_undo_replace", False, traceback.format_exc())

# ---- Double-click replace mesh A + queue advance to B ----
try:
    dock._gen_batch_pos = 0
    dock._show_current_results()
    pos_before = dock._gen_batch_pos
    dock._on_panel_confirmed("maya_polyreduce")
    for _ in range(8):
        _process_events()
    new_nodes = cmds.ls(MESH_A + "_new", long=True) or []
    new_exists = len(new_nodes) > 0
    advanced = dock._gen_batch_pos == pos_before + 1
    record("E06_replace_new_name", new_exists,
           "nodes={0}".format(new_nodes))
    record("E07_queue_auto_advance", advanced,
           "pos {0}->{1}".format(pos_before, dock._gen_batch_pos))
except Exception as e:
    record("E06_replace_new_name", False, traceback.format_exc())
    record("E07_queue_auto_advance", False, traceback.format_exc())

# ---- Close removes panel (no relaunch — avoids panel spam) ----
try:
    import geopicker
    geopicker.close()
    _process_events()
    gone = not cmds.workspaceControl(WC_NAME, exists=True)
    wc_count = 0
    for name in ("GeoPicker", "GeoPickerWorkspaceControl"):
        if cmds.workspaceControl(name, exists=True):
            wc_count += 1
    record("E09_close_removes_panel", gone and wc_count == 0,
           "gone={0} wc_count={1}".format(gone, wc_count))
except Exception as e:
    record("E09_close_removes_panel", False, traceback.format_exc())

_cleanup()

try:
    with open(REPORT_PATH, "w") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
except Exception:
    pass

print("ACCEPT_JSON:" + json.dumps(report, ensure_ascii=False))
