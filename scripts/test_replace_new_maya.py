# -*- coding: utf-8 -*-
from __future__ import print_function
import sys, os, tempfile, traceback
ROOT = r"d:\Work\GeoPicker"
sys.path.insert(0, ROOT)
import maya.cmds as cmds

cmds.file(new=True, force=True)
top = cmds.group(empty=True, name="TopGroup")
m = cmds.polySphere(name="meshA")[0]
cmds.parent(m, top)
src = cmds.ls(m, long=True)[0]
work = os.path.join(tempfile.gettempdir(), "gp_debug_replace")
if not os.path.isdir(work):
    os.makedirs(work)

for mod in list(sys.modules.keys()):
    if mod.startswith("core."):
        try:
            del sys.modules[mod]
        except Exception:
            pass

from core.plugin_loader import load_plugins
from core.preview_manager import PreviewManager
from core.replace_manager import ReplaceManager

plugins = load_plugins(os.path.join(ROOT, "plugins"))
poly = [p for p in plugins if p["meta"]["id"] == "maya_polyreduce"][0]
fbx = poly["module"].generate_simplified(src, work, {"percentage": 50})

info = {"fbx": fbx, "src": src}
try:
    pm = PreviewManager()
    pm.preview(fbx, src)
    new = ReplaceManager().replace(fbx, src)
    info["new"] = new
    info["ok"] = bool(new) and new.endswith("_new")
except Exception:
    info["traceback"] = traceback.format_exc()
    info["ok"] = False

info["assemblies"] = cmds.ls(assemblies=True, long=True) or []
info["new_nodes"] = [n for n in (cmds.ls(type="transform", long=True) or []) if n.split("|")[-1].endswith("_new")]
info["preview"] = cmds.ls("_GeoPicker_Preview", long=True) or []
info["refs"] = [r for r in (cmds.ls(type="reference") or []) if "GeoPicker" in r]
print("REPLACE_NEW_TEST:" + repr(info))
