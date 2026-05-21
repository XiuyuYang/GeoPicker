# -*- coding: utf-8 -*-
from __future__ import print_function
import sys, os, tempfile
ROOT = r"d:\Work\GeoPicker"
sys.path.insert(0, ROOT)
import maya.cmds as cmds
from core.replace_manager import ReplaceManager
from core.plugin_loader import load_plugins

cmds.file(new=True, force=True)
mesh = cmds.polySphere(name="srcMesh")[0]
src = cmds.ls(mesh, long=True)[0]
work = os.path.join(tempfile.gettempdir(), "GeoPicker_replace_test")
plugins = load_plugins(os.path.join(ROOT, "plugins"))
poly = [p for p in plugins if p["meta"]["id"] == "maya_polyreduce"][0]
fbx = poly["module"].generate_simplified(src, work, {"percentage": 50})

ns = "_GeoPickerImport"
before = set(cmds.ls(long=True))
cmds.file(fbx, i=True, type="FBX export", ignoreVersion=True,
          mergeNamespacesOnClash=False, namespace=ns, returnNewNodes=True)
after = set(cmds.ls(long=True))
new_nodes = list(after - before)
roots = ReplaceManager._find_imported_roots(ns, before, new_nodes)
print("FIND_ROOTS:" + repr({
    "roots": roots,
    "new_nodes": new_nodes,
    "no_parent": [
        n for n in new_nodes
        if cmds.nodeType(n) == "transform"
        and not (cmds.listRelatives(n, parent=True) or [])
    ],
}))
