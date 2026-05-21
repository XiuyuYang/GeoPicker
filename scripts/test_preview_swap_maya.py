# -*- coding: utf-8 -*-
from __future__ import print_function
import sys
import os
import traceback
import tempfile

ROOT = r"d:\Work\GeoPicker"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import maya.cmds as cmds

for mod in list(sys.modules.keys()):
    if mod.startswith("core."):
        try:
            del sys.modules[mod]
        except Exception:
            pass

cmds.file(new=True, force=True)
mesh = cmds.polyTorus(name="pTorus1")[0]
src = cmds.ls(mesh, long=True)[0]
td = tempfile.gettempdir()
fbx_a = os.path.join(td, "gp_test_a.fbx")
fbx_b = os.path.join(td, "gp_test_b.fbx")

def export_fbx(path, name):
    dup = cmds.duplicate(mesh, rr=True)[0]
    dup = cmds.rename(dup, name)
    cmds.select(dup, replace=True)
    cmds.file(path, force=True, type="FBX export", es=True)
    cmds.delete(dup)

export_fbx(fbx_a, "_GeoPicker_Preview")
export_fbx(fbx_b, "_GeoPicker_Preview")

info = {}
try:
    from core.preview_manager import PreviewManager
    from core.replace_manager import ReplaceManager

    pm = PreviewManager()
    pm.cleanup_scene()
    pm.preview(fbx_a, src)
    info["r1"] = pm._ref_root
    info["nrefs1"] = len(pm._collect_preview_reference_nodes())
    pm.preview(fbx_b, src)
    info["r2"] = pm._ref_root
    info["nrefs2"] = len(pm._collect_preview_reference_nodes())
    info["same_ref_node"] = pm._ref_node
    info["r2_no_null"] = (
        info["r2"] is not None and "null" not in info["r2"].lower()
    )
    pm.clear()
    pm.cleanup_scene()
    new = ReplaceManager().replace(fbx_b, src)
    info["replace"] = new
    info["ok"] = (
        info["nrefs1"] == 1 and info["nrefs2"] == 1 and info["r2_no_null"]
        and new is not None
    )
except Exception:
    info["traceback"] = traceback.format_exc()
    info["ok"] = False

print("PREVIEW_SWAP_TEST:" + repr(info))
