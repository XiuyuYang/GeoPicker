# -*- coding: utf-8 -*-
"""
End-to-end GeoPicker flow test in Maya (TopGroup hierarchy).
Run via: execfile(ROOT/scripts/test_full_flow_maya.py)
"""
from __future__ import print_function
import sys
import os
import tempfile
import traceback

ROOT = r"d:\Work\GeoPicker"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

for mod in list(sys.modules.keys()):
    if mod.startswith("core.") or mod.startswith("ui.") or mod.startswith("plugins."):
        try:
            del sys.modules[mod]
        except Exception:
            pass

import maya.cmds as cmds

def _scene_snapshot():
    return {
        "assemblies": cmds.ls(assemblies=True, long=True) or [],
        "new_nodes": [
            n for n in (cmds.ls(type="transform", long=True) or [])
            if n.split("|")[-1].endswith("_new")
        ],
        "preview": cmds.ls("_GeoPicker_Preview", long=True) or [],
        "preview_all": cmds.ls("_GeoPicker_Preview*", long=True) or [],
        "refs": [
            r for r in (cmds.ls(type="reference") or [])
            if "GeoPicker" in r or "Preview" in r
        ],
        "replace_mesh": cmds.ls("GeoPickerReplaceMesh", long=True) or [],
    }


def _fail(results, name, msg):
    results.append((name, False, msg))


def _ok(results, name, msg=""):
    results.append((name, True, msg))


results = []
work = os.path.join(tempfile.gettempdir(), "GeoPicker_full_flow_test")
if not os.path.isdir(work):
    os.makedirs(work)

try:
    cmds.file(new=True, force=True)
    top = cmds.group(empty=True, name="TopGroup")
    ma = cmds.polySphere(name="meshA", r=1)[0]
    mb = cmds.polyCube(name="meshB")[0]
    cmds.parent(ma, top)
    cmds.parent(mb, top)
    src_a = cmds.ls(ma, long=True)[0]
    src_b = cmds.ls(mb, long=True)[0]

    from core.plugin_loader import load_plugins
    from core.preview_manager import PreviewManager
    from core.replace_manager import ReplaceManager

    plugins = load_plugins(os.path.join(ROOT, "plugins"))
    poly = [p for p in plugins if p["meta"]["id"] == "maya_polyreduce"][0]

    fbx_a = poly["module"].generate_simplified(src_a, work, {"percentage": 40})
    fbx_b = poly["module"].generate_simplified(src_b, work, {"percentage": 70})
    if not fbx_a or not fbx_b:
        _fail(results, "T01_generate_fbx", "fbx generation failed")
    else:
        _ok(results, "T01_generate_fbx")

    pm = PreviewManager()
    pm.cleanup_scene()

    # --- preview A ---
    pm.preview(fbx_a, src_a)
    root1 = pm._ref_root
    snap1 = _scene_snapshot()
    if root1 and "_GeoPicker_Preview" in root1.split("|")[-1]:
        _ok(results, "T02_preview_a_root", root1)
    else:
        _fail(results, "T02_preview_a_root", str(root1))
    if len(snap1["refs"]) == 1:
        _ok(results, "T03_one_ref_after_preview_a")
    else:
        _fail(results, "T03_one_ref_after_preview_a", str(snap1["refs"]))

    # --- swap to B on same slot ---
    pm.preview(fbx_b, src_b)
    root2 = pm._ref_root
    if root2 and root1 == root2:
        _ok(results, "T04_same_preview_root_on_swap", root2)
    else:
        _fail(results, "T04_same_preview_root_on_swap", "r1=%s r2=%s" % (root1, root2))
    if len(pm._collect_preview_reference_nodes()) == 1:
        _ok(results, "T05_one_ref_after_swap")
    else:
        _fail(results, "T05_one_ref_after_swap", str(pm._collect_preview_reference_nodes()))

    # --- replace B -> meshB_new ---
    new_b = ReplaceManager().replace(fbx_b, src_b)
    snap_after_b = _scene_snapshot()
    if new_b and new_b.endswith("_new") and "TopGroup" in new_b:
        _ok(results, "T06_replace_b_new_node", new_b)
    else:
        _fail(results, "T06_replace_b_new_node", str(new_b))
    if not snap_after_b["preview"] and not snap_after_b["refs"]:
        _ok(results, "T07_no_preview_after_replace_b")
    else:
        _fail(results, "T07_no_preview_after_replace_b", repr(snap_after_b))
    if not snap_after_b["replace_mesh"]:
        _ok(results, "T08_no_replace_temp_mesh")
    else:
        _fail(results, "T08_no_replace_temp_mesh", str(snap_after_b["replace_mesh"]))
    if new_b in snap_after_b["new_nodes"]:
        _ok(results, "T09_new_in_outliner")
    else:
        _fail(results, "T09_new_in_outliner", str(snap_after_b["new_nodes"]))
    if cmds.objExists(new_b):
        try:
            vis = cmds.getAttr(new_b + ".visibility")
            if vis:
                _ok(results, "T10_new_visible")
            else:
                _fail(results, "T10_new_visible", "visibility=0")
        except Exception as e:
            _fail(results, "T10_new_visible", str(e))
    else:
        _fail(results, "T10_new_visible", "node missing")

    # --- preview A again on meshA (new ref after replace) ---
    pm.preview(fbx_a, src_a)
    if len(pm._collect_preview_reference_nodes()) == 1:
        _ok(results, "T11_preview_after_replace_creates_ref")
    else:
        _fail(results, "T11_preview_after_replace_creates_ref", str(pm._collect_preview_reference_nodes()))

    # --- replace A (last item simulation) ---
    new_a = ReplaceManager().replace(fbx_a, src_a)
    pm.remove_preview_after_replace()
    snap_final = _scene_snapshot()
    if new_a and new_a.endswith("_new"):
        _ok(results, "T12_replace_a_new_node", new_a)
    else:
        _fail(results, "T12_replace_a_new_node", str(new_a))
    if not snap_final["preview"] and not snap_final["refs"]:
        _ok(results, "T13_final_no_preview")
    else:
        _fail(results, "T13_final_no_preview", repr(snap_final))
    news = snap_final["new_nodes"]
    if len(news) >= 2:
        _ok(results, "T14_two_new_nodes", str(news))
    else:
        _fail(results, "T14_two_new_nodes", str(news))

except Exception:
    _fail(results, "T00_exception", traceback.format_exc())

passed = sum(1 for r in results if r[1])
failed = [r for r in results if not r[1]]
print("FULL_FLOW_TEST: passed=%d/%d" % (passed, len(results)))
for name, ok, msg in results:
    print("  %s %s %s" % ("PASS" if ok else "FAIL", name, msg))
if failed:
    print("FAILED:" + repr(failed))
    sys.exit(1)
print("ALL_PASS")
