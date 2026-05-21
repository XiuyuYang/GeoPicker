# -*- coding: utf-8 -*-
from __future__ import print_function
import sys, os, tempfile, traceback
ROOT = r"d:\Work\GeoPicker"
sys.path.insert(0, ROOT)
import maya.cmds as cmds

cmds.file(new=True, force=True)
mesh = cmds.polySphere(name="srcMesh")[0]
src = cmds.ls(mesh, long=True)[0]
work = os.path.join(tempfile.gettempdir(), "GeoPicker_replace_test")
from core.plugin_loader import load_plugins
plugins = load_plugins(os.path.join(ROOT, "plugins"))
poly = [p for p in plugins if p["meta"]["id"] == "maya_polyreduce"][0]
fbx = poly["module"].generate_simplified(src, work, {"percentage": 50})

ns = "_GeoPickerImport"
counter = 0
while cmds.namespace(exists=ns):
    counter += 1
    ns = "_GeoPickerImport{0}".format(counter)

before = set(cmds.ls(long=True))
cmds.file(fbx, i=True, type="FBX export", ignoreVersion=True,
          mergeNamespacesOnClash=False, namespace=ns, returnNewNodes=True)
after = set(cmds.ls(long=True))
new_nodes = list(after - before)
info = {
    "fbx": fbx,
    "ns": ns,
    "new_nodes_count": len(new_nodes),
    "new_transforms": [n for n in new_nodes if cmds.nodeType(n) == "transform"],
    "ns_assemblies": cmds.ls(ns + ":*", assemblies=True, long=True) or [],
    "ns_all": cmds.ls(ns + ":*", long=True) or [],
    "preview_ls": cmds.ls("_GeoPicker_Preview", long=True) or [],
}
print("REPLACE_DEBUG:" + repr(info))
