# -*- coding: utf-8 -*-
"""Preview swap + replace with mesh under a top group (not world root)."""
from __future__ import print_function
import sys
import os
import tempfile
import traceback

ROOT = r"d:\Work\GeoPicker"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

for mod in list(sys.modules.keys()):
    if mod.startswith("core."):
        try:
            del sys.modules[mod]
        except Exception:
            pass

import maya.cmds as cmds

cmds.file(new=True, force=True)
top = cmds.group(empty=True, name="TopGroup")
mesh_a = cmds.polySphere(name="meshA", r=1)[0]
mesh_b = cmds.polyCube(name="meshB")[0]
cmds.parent(mesh_a, top)
cmds.parent(mesh_b, top)
src_a = cmds.ls(mesh_a, long=True)[0]
src_b = cmds.ls(mesh_b, long=True)[0]

work = os.path.join(tempfile.gettempdir(), "GeoPicker_top_test")
if not os.path.isdir(work):
    os.makedirs(work)

from core.plugin_loader import load_plugins
from core.preview_manager import PreviewManager
from core.replace_manager import ReplaceManager

plugins = load_plugins(os.path.join(ROOT, "plugins"))
poly = [p for p in plugins if p["meta"]["id"] == "maya_polyreduce"][0]

info = {}
try:
    fbx_a = poly["module"].generate_simplified(src_a, work, {"percentage": 40})
    fbx_b = poly["module"].generate_simplified(src_b, work, {"percentage": 70})

    pm = PreviewManager()
    pm.cleanup_scene()
    pm.preview(fbx_a, src_a)
    info["root1"] = pm._ref_root
    info["parent1"] = cmds.listRelatives(pm._ref_root, parent=True) or []
    info["refs1"] = len(pm._collect_preview_reference_nodes())

    pm.preview(fbx_b, src_b)
    info["root2"] = pm._ref_root
    info["same_root"] = (info["root1"] == info["root2"])
    info["refs2"] = len(pm._collect_preview_reference_nodes())
    try:
        info["file2"] = cmds.referenceQuery(
            pm._ref_node, filename=True, withoutCopyNumber=True
        )
    except Exception:
        info["file2"] = None

    rm = ReplaceManager()
    new_node = rm.replace(fbx_b, src_b)
    info["replace"] = new_node
    info["refs_after"] = len(pm._collect_preview_reference_nodes())
    info["preview_left"] = cmds.ls("|_GeoPicker_Preview", long=True)

    pm.hide()
    info["refs_hide"] = len(pm._collect_preview_reference_nodes())

    info["ok"] = (
        info["refs1"] == 1 and info["refs2"] == 1 and info["same_root"]
        and new_node is not None and "TopGroup" in new_node
    )
except Exception:
    info["traceback"] = traceback.format_exc()
    info["ok"] = False

print("PREVIEW_TOP_TEST:" + repr(info))
