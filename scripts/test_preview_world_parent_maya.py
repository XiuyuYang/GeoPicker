# -*- coding: utf-8 -*-
"""Verify preview root is at world, not under a user group."""
from __future__ import print_function
import sys
import os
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
grp = cmds.group(empty=True, name="group2")
mesh = cmds.polySphere(name="testSphere", r=1)[0]
cmds.parent(mesh, grp)
src = cmds.ls(mesh, long=True)[0]

td = tempfile.gettempdir()
work = os.path.join(td, "GeoPicker_world_test")
if not os.path.isdir(work):
    os.makedirs(work)

from core.plugin_loader import load_plugins
from core.preview_manager import PreviewManager

plugins = load_plugins(os.path.join(ROOT, "plugins"))
poly = [p for p in plugins if p["meta"]["id"] == "maya_polyreduce"][0]
fbx = poly["module"].generate_simplified(src, work, {"percentage": 50})

pm = PreviewManager()
pm.cleanup_scene()
pm.preview(fbx, src)
root = pm._ref_root
parents = cmds.listRelatives(root, parent=True, fullPath=True) or [] if root else []
ok = root is not None and len(parents) == 0 and "group2" not in root

print("PREVIEW_WORLD_TEST:" + repr({
    "ok": ok,
    "root": root,
    "parents": parents,
    "fbx": fbx,
}))
