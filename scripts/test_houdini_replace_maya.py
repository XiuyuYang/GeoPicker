# -*- coding: utf-8 -*-
from __future__ import print_function
import sys, os, tempfile, traceback
ROOT = r"d:\Work\GeoPicker"
sys.path.insert(0, ROOT)
import maya.cmds as cmds

for mod in list(sys.modules.keys()):
    if mod.startswith("core.") or mod.startswith("plugins."):
        try:
            del sys.modules[mod]
        except Exception:
            pass

from core.plugin_loader import load_plugins
from core.preview_manager import PreviewManager
from core.replace_manager import ReplaceManager

cmds.file(new=True, force=True)
top = cmds.group(empty=True, name="TopGroup")
m = cmds.polySphere(name="houMesh")[0]
cmds.parent(m, top)
src = cmds.ls(m, long=True)[0]
work = os.path.join(tempfile.gettempdir(), "GeoPicker_hou_test")
if not os.path.isdir(work):
    os.makedirs(work)

plugins = load_plugins(os.path.join(ROOT, "plugins"))
hou = [p for p in plugins if p["meta"]["id"] == "houdini_fbx"]
info = {"hou_available": bool(hou)}
if not hou:
    print("HOUDINI_REPLACE_TEST:" + repr(info))
    sys.exit(0)

mod = hou[0]["module"]
if not mod.is_available():
    print("HOUDINI_REPLACE_TEST:" + repr({"skip": "houdini not available"}))
    sys.exit(0)

try:
    fbx = mod.generate_simplified(src, work, {"percentage": 30})
    pm = PreviewManager()
    pm.preview(fbx, src)
    new = ReplaceManager().replace(fbx, src)
    pm.remove_preview_after_replace()
    info.update({
        "fbx": fbx,
        "new": new,
        "ok": bool(new and new.endswith("_new")),
        "preview": cmds.ls("_GeoPicker_Preview", long=True),
        "refs": [r for r in cmds.ls(type="reference") or [] if "GeoPicker" in r],
    })
except Exception:
    info["traceback"] = traceback.format_exc()
    info["ok"] = False
print("HOUDINI_REPLACE_TEST:" + repr(info))
