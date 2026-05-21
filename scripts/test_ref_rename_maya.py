# -*- coding: utf-8 -*-
from __future__ import print_function
import sys, os, tempfile
import maya.cmds as cmds

ROOT = r"d:\Work\GeoPicker"
sys.path.insert(0, ROOT)
from core.plugin_loader import load_plugins

WORK = os.path.join(tempfile.gettempdir(), "GeoPicker_ref_rename_test")
if not os.path.isdir(WORK):
    os.makedirs(WORK)

for r in (cmds.ls(type="reference") or []):
    if "GeoPicker" in r or "refname" in r:
        try:
            cmds.file(r, removeReference=True)
        except Exception:
            pass
if cmds.objExists("_GeoPicker_Preview"):
    cmds.delete("_GeoPicker_Preview")

sphere = cmds.polySphere(name="refname_hi", r=1)[0]
long_node = cmds.ls(sphere, long=True)[0]
plugins = load_plugins(os.path.join(ROOT, "plugins"))
poly = [p for p in plugins if p["meta"]["id"] == "maya_polyreduce"][0]
fbx = poly["module"].generate_simplified(long_node, WORK, {"percentage": 50})

ref_nodes = cmds.file(
    fbx, reference=True, namespace="GeoPickerPreview",
    groupReference=False, returnNewNodes=True,
)
ref_node = [n for n in (ref_nodes or []) if cmds.nodeType(n) == "reference"][0]
roots = [n for n in (ref_nodes or []) if cmds.nodeType(n) == "transform"
         and not cmds.listRelatives(n, parent=True, fullPath=True)]
root = roots[0]
print("before root", root, "ref", ref_node)

try:
    root2 = cmds.rename(root, "_GeoPicker_Preview")
    print("after root", root2)
    print("world", not cmds.listRelatives(root2, parent=True, fullPath=True))
except Exception as e:
    print("rename root fail", e)

try:
    rn2 = cmds.rename(ref_node, "_GeoPicker_Preview")
    print("after ref", rn2)
except Exception as e:
    print("rename ref fail", e)
