# -*- coding: utf-8 -*-
from __future__ import print_function
import sys, os, tempfile
ROOT = r"d:\Work\GeoPicker"
sys.path.insert(0, ROOT)
import maya.cmds as cmds
from core.preview_manager import PreviewManager
from core.plugin_loader import load_plugins

cmds.file(new=True, force=True)
mesh = cmds.polySphere(name="srcMesh")[0]
src = cmds.ls(mesh, long=True)[0]
work = os.path.join(tempfile.gettempdir(), "GeoPicker_replace_test")
plugins = load_plugins(os.path.join(ROOT, "plugins"))
poly = [p for p in plugins if p["meta"]["id"] == "maya_polyreduce"][0]
fbx = poly["module"].generate_simplified(src, work, {"percentage": 50})

pm = PreviewManager()
pm.preview(fbx, src)
pm.clear()
pm.cleanup_scene()

nodes = cmds.ls("*GeoPicker*", long=True) or []
print("AFTER_CLEAR:" + repr({
    "src_exists": cmds.objExists(src),
    "nodes": nodes,
    "refs": cmds.ls(type="reference") or [],
}))
