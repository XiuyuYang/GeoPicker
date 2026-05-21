# -*- coding: utf-8 -*-
from __future__ import print_function
import sys, os, tempfile
import maya.cmds as cmds

ROOT = r"d:\Work\GeoPicker"
sys.path.insert(0, ROOT)
from core.plugin_loader import load_plugins

WORK = os.path.join(tempfile.gettempdir(), "GeoPicker_clean_ref")
if not os.path.isdir(WORK):
    os.makedirs(WORK)

for r in (cmds.ls(type="reference") or []):
    if "GeoPicker" in r or "refname" in r or "prev_test" in r:
        try:
            cmds.file(r, removeReference=True)
        except Exception:
            pass
for n in (cmds.ls(type="transform") or []):
    if "_GeoPicker" in n:
        try:
            cmds.delete(n)
        except Exception:
            pass

sphere = cmds.polySphere(name="refname_hi", r=1)[0]
long_node = cmds.ls(sphere, long=True)[0]
plugins = load_plugins(os.path.join(ROOT, "plugins"))
poly = [p for p in plugins if p["meta"]["id"] == "maya_polyreduce"][0]
fbx = poly["module"].generate_simplified(long_node, WORK, {"percentage": 50})
print("fbx", fbx)

ref_nodes = cmds.file(
    fbx, reference=True, namespace="GeoPickerPreview",
    groupReference=False, returnNewNodes=True,
)
for n in (ref_nodes or []):
    if cmds.nodeType(n) == "transform":
        p = cmds.listRelatives(n, parent=True, fullPath=True)
        print("transform", n, "parent", p)
