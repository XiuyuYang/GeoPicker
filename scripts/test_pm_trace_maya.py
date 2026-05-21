# -*- coding: utf-8 -*-
from __future__ import print_function
import sys, os, tempfile
import maya.cmds as cmds

ROOT = r"d:\Work\GeoPicker"
sys.path.insert(0, ROOT)
from core.plugin_loader import load_plugins
from core.preview_manager import PreviewManager

WORK = os.path.join(tempfile.gettempdir(), "GeoPicker_pm_trace")
if not os.path.isdir(WORK):
    os.makedirs(WORK)

for r in (cmds.ls(type="reference") or []):
    if "GeoPicker" in r or "refname" in r or "prev_test" in r:
        try:
            cmds.file(r, removeReference=True)
        except Exception:
            pass
from core.preview_manager import PreviewManager as PM
PM()._remove_stale_preview_nodes()

print("before ls", cmds.ls("_GeoPicker_Preview", long=True))

sphere = cmds.polySphere(name="prev_test_hi", r=1)[0]
long_node = cmds.ls(sphere, long=True)[0]
plugins = load_plugins(os.path.join(ROOT, "plugins"))
poly = [p for p in plugins if p["meta"]["id"] == "maya_polyreduce"][0]
fbx = poly["module"].generate_simplified(long_node, WORK, {"percentage": 50})

pm = PreviewManager()
pm.preview(fbx, long_node)
print("after preview root", pm._ref_root)
print("after ls", cmds.ls("_GeoPicker_Preview", long=True))
for n in (cmds.ls("_GeoPicker_Preview", long=True) or []):
    print("  node", n, "ref?", end=" ")
    try:
        print(cmds.referenceQuery(n, isNodeReferenced=True))
    except Exception as e:
        print("err", e)
