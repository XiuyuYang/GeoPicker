# -*- coding: utf-8 -*-
from __future__ import print_function
import sys
import os
import tempfile
import maya.cmds as cmds

ROOT = r"d:\Work\GeoPicker"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.plugin_loader import load_plugins

WORK = os.path.join(tempfile.gettempdir(), "GeoPicker_ref_name_test")
if not os.path.isdir(WORK):
    os.makedirs(WORK)

def cleanup():
    for r in (cmds.ls(type="reference") or []):
        if "GeoPicker" in r or "Shared" not in r:
            try:
                if cmds.referenceQuery(r, isLoaded=True):
                    cmds.file(r, removeReference=True)
            except Exception:
                pass
    if cmds.objExists("_GeoPicker_Preview"):
        cmds.delete("_GeoPicker_Preview")

cleanup()
sphere = cmds.polySphere(name="refname_hi", r=1)[0]
long_node = cmds.ls(sphere, long=True)[0]
plugins = load_plugins(os.path.join(ROOT, "plugins"))
poly = [p for p in plugins if p["meta"]["id"] == "maya_polyreduce"][0]
fbx = poly["module"].generate_simplified(long_node, WORK, {"percentage": 50})

# Test A: groupReference=False
ref_nodes = cmds.file(
    fbx,
    reference=True,
    namespace="GeoPickerPreview",
    groupReference=False,
    returnNewNodes=True,
)
ref_node = [n for n in (ref_nodes or []) if cmds.nodeType(n) == "reference"][0]
transforms = [n for n in (ref_nodes or []) if cmds.nodeType(n) == "transform"]
print("A ref_node", ref_node)
print("A transforms", transforms[:5])
for t in transforms:
    p = cmds.listRelatives(t, parent=True, fullPath=True)
    print("  ", t, "parent", p)

cmds.file(ref_node, removeReference=True)
cleanup()

# Test B: renameReference
try:
    ref_nodes = cmds.file(
        fbx,
        reference=True,
        namespace="GeoPickerPreview",
        groupReference=False,
        renameReference="_GeoPicker_Preview",
        returnNewNodes=True,
    )
    ref_node = [n for n in (ref_nodes or []) if cmds.nodeType(n) == "reference"][0]
    print("B ref_node", ref_node)
except Exception as e:
    print("B failed", e)

cleanup()
print("done")
