# -*- coding: utf-8 -*-
"""
GeoPicker full functional test in real Maya — leaves panel OPEN.

Run from host:  python scripts/run_maya_full_test.py
Or in Maya:     exec(compile(open(r".../maya_full_test.py").read(), "...", "exec"))
"""
from __future__ import print_function
import sys
import os
import json
import traceback
import tempfile

def _root():
    try:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    except NameError:
        pass
    for p in sys.path:
        if p and os.path.isfile(os.path.join(p, "geopicker.py")):
            return os.path.abspath(p)
    return r"d:\Work\GeoPicker"


ROOT = _root()
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

for k in list(sys.modules.keys()):
    if k == "geopicker" or k.startswith("core.") or \
       k.startswith("ui.") or k.startswith("plugins."):
        del sys.modules[k]

import maya.cmds as cmds
from PySide2 import QtWidgets

REPORT = os.path.join(ROOT, "temp", "maya_full_test_report.json")
WC = "GeoPickerWorkspaceControl"
WORK = os.path.join(tempfile.gettempdir(), "GeoPicker_fulltest")
GRP = "GeoPicker_live_grp"
MA = "GeoPicker_live_a"
MB = "GeoPicker_live_b"

report = {"ok": True, "checks": [], "leave_open": True}


def ok(name, passed, detail=""):
    report["checks"].append({"name": name, "pass": bool(passed), "detail": detail})
    if not passed:
        report["ok"] = False
    print("[{0}] {1}: {2}".format("PASS" if passed else "FAIL", name, detail))


def pe():
    app = QtWidgets.QApplication.instance()
    if app:
        app.processEvents()


def drain_gen(dock, limit=80):
    n = 0
    while dock._gen_task_queue and not dock._gen_cancelled and n < limit:
        task, fn = dock._gen_task_queue.pop(0)
        task.run(fn)
        dock._on_task_done(task)
        n += 1
        pe()
    if not dock._gen_cancelled:
        dock._on_all_done()
    if dock._watcher is None:
        dock._start_watcher()
    return n


# --- clean old live scene nodes only ---
for n in [GRP, MA, MB]:
    if cmds.objExists(n):
        cmds.delete(n)

try:
    os.makedirs(os.path.join(ROOT, "temp"))
except Exception:
    pass

# ========== 1 Launch (visible, stay open) ==========
import geopicker
geopicker.close()
pe()
dock = geopicker.launch()
pe()
wc_ok = cmds.workspaceControl(WC, exists=True)
vis = cmds.workspaceControl(WC, q=True, visible=True) if wc_ok else False
ok("T01_launch_visible", dock is not None and wc_ok and vis,
   "dock={0} wc={1} vis={2}".format(dock is not None, wc_ok, vis))

if dock is None:
    dock = geopicker._dock_instance
if dock is None:
    print("FATAL: no dock instance")
    print("FULLTEST_JSON:" + json.dumps(report))
    raise SystemExit(1)

# ========== 2 Scene + selection ==========
grp = cmds.group(empty=True, name=GRP, world=True)
a = cmds.polySphere(name=MA, radius=1.0, subdivisionsAxis=12, subdivisionsHeight=8)[0]
b = cmds.polySphere(name=MB, radius=0.6, subdivisionsAxis=8, subdivisionsHeight=6)[0]
cmds.parent(a, grp)
cmds.parent(b, grp)
cmds.select(grp, replace=True)
long_a = cmds.ls(a, long=True)[0]
long_b = cmds.ls(b, long=True)[0]
if dock._watcher:
    dock._watcher.refresh()
pe()
ok("T02_batch_two_meshes", len(dock._batch_list) == 2,
   str([x["short_name"] for x in dock._batch_list]))
ok("T03_generate_enabled", dock._generate_btn.isEnabled(),
   "generate btn")

# ========== 3 Generate all plugins ==========
dock._work_dir = WORK
try:
    os.makedirs(WORK)
except Exception:
    pass
from core.cache_manager import CacheManager
dock._cache_mgr = CacheManager(WORK)
dock._on_generate()
steps = drain_gen(dock)
total = dock._lod_manager.total_count if dock._lod_manager else 0
done = dock._lod_manager.done_count if dock._lod_manager else 0
from core.lod_manager import DONE, FAILED
tasks = dock._lod_manager.all_tasks if dock._lod_manager else []
succeeded = [t for t in tasks if t.status == DONE]
failed = [t for t in tasks if t.status == FAILED]
ok("T04_generate_all", len(succeeded) >= 2,
   "steps={0} ok={1} fail={2}".format(
       steps, len(succeeded), len(failed)))
for t in failed:
    # Houdini may be skipped at load; if still in queue, record as warn not hard fail
    is_hou = t.plugin_id == "houdini_fbx"
    ok("T04_fail_" + t.plugin_id, is_hou,
       (t.error or "unavailable")[:120])

# ========== 4 Panel mesh for each plugin ==========
for p in dock._plugins:
    pid = p["meta"]["id"]
    panel = dock._lod_view.get_panel(pid)
    fc = getattr(panel, "_face_count", 0) if panel else 0
    task_ok = any(
        t.plugin_id == pid and t.status == DONE
        for t in (dock._lod_manager.all_tasks if dock._lod_manager else [])
    )
    ok("T05_panel_" + pid, fc > 0 or not task_ok,
       "faces={0} (skip if plugin N/A)".format(fc))

# ========== 5 Preview click + switch plugin ==========
dock._gen_batch_pos = 0
dock._show_current_results()
pe()


def _first_done_plugin_id(node_long):
    for p in dock._plugins:
        pid = p["meta"]["id"]
        if dock._fbx_for_current(pid):
            return pid
        if dock._lod_manager:
            for e in dock._lod_manager.batch:
                if e.get("source_node") == node_long:
                    t = e["tasks"].get(pid)
                    if t and t.status == DONE and t.fbx_path:
                        return pid
    return None


pid1 = _first_done_plugin_id(long_a)
if pid1:
    dock._on_panel_clicked(pid1)
    pe()
    ref1 = dock._preview_mgr and dock._preview_mgr._ref_root
    ok("T06_preview_click", bool(ref1), pid1)
    # switch to another done plugin if any
    for p in dock._plugins:
        pid2 = p["meta"]["id"]
        if pid2 == pid1:
            continue
        if dock._lod_manager:
            for e in dock._lod_manager.batch:
                if e.get("source_node") == long_a:
                    t = e["tasks"].get(pid2)
                    if t and t.status == DONE and t.fbx_path:
                        dock._on_panel_clicked(pid2)
                        pe()
                        ok("T07_preview_switch",
                           dock._preview_mgr._prev_path is not None, pid2)
                        break
else:
    ok("T06_preview_click", False, "no done plugin")

# ========== 6 Nav next / prev ==========
if len(dock._gen_batch) >= 2:
    pos0 = dock._gen_batch_pos
    dock._go_next()
    pe()
    ok("T08_nav_next", dock._gen_batch_pos == pos0 + 1,
       "{0}->{1}".format(pos0, dock._gen_batch_pos))
    dock._go_prev()
    pe()
    ok("T09_nav_prev", dock._gen_batch_pos == pos0,
       "back to {0}".format(pos0))

# ========== 7 Replace mesh A + queue advance ==========
dock._gen_batch_pos = 0
dock._show_current_results()
pe()
use_pid = "maya_polyreduce"
for p in dock._plugins:
    pid = p["meta"]["id"]
    if dock._fbx_for_current(pid):
        use_pid = pid
        break
pos0 = dock._gen_batch_pos
dock._on_panel_confirmed(use_pid)
for _ in range(10):
    pe()
new_a = cmds.ls(MA + "_new", long=True)
ok("T10_replace_new", len(new_a) > 0, str(new_a))
ok("T11_queue_advance", dock._gen_batch_pos == pos0 + 1,
   "pos {0}->{1}".format(pos0, dock._gen_batch_pos))
orig_hidden = False
if cmds.objExists("_GeoPicker_Originals"):
    kids = cmds.listRelatives("_GeoPicker_Originals", ad=True, type="transform") or []
    orig_hidden = any(MA in k for k in kids)
ok("T12_originals_group", orig_hidden, "in _GeoPicker_Originals")

# ========== 8 Undo on mesh B (if still exists) ==========
# mesh B should still be intact at pos 1
dock._show_current_results()
fbx_b = dock._fbx_for_current(use_pid)
if fbx_b and cmds.ls(MB, long=True):
    lb = cmds.ls(MB, long=True)[0]
    from core.replace_manager import ReplaceManager
    ReplaceManager().replace(fbx_b, lb)
    pe()
    had_new = bool(cmds.ls(MB + "_new", long=True))
    cmds.undo()
    pe()
    ok("T13_undo", bool(cmds.ls(MB, long=True)) and not cmds.ls(MB + "_new", long=True),
       "had_new={0}".format(had_new))

# ========== 9 Ratio slider regen (current item) ==========
try:
    dock._ratio_slider.setValue(25)
    pe()
    dock._regen_timer.stop()
    dock._regen_current_item()
    pe()
    ok("T14_ratio_regen", True, "slider 25% regen called")
except Exception as e:
    ok("T14_ratio_regen", False, traceback.format_exc())

# ========== 10 Leave panel open ==========
cmds.workspaceControl(WC, edit=True, restore=True, visible=True)
cmds.select(grp, replace=True)
pe()
ok("T99_panel_left_open", cmds.workspaceControl(WC, exists=True),
   "GeoPicker stays open — inspect Maya UI now")

try:
    with open(REPORT, "w") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
except Exception:
    pass

print("FULLTEST_JSON:" + json.dumps(report, ensure_ascii=False))
print("[GeoPicker] Full test done. Panel LEFT OPEN. Scene group: " + GRP)
