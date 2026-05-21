# -*- coding: utf-8 -*-
from __future__ import print_function
import sys, os, tempfile, traceback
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

try:
    new = ReplaceManager().replace(fbx, src)
    print("REPLACE_STEPS ok=" + repr(new))
except Exception:
    traceback.print_exc()
