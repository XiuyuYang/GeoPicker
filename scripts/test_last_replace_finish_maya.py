# -*- coding: utf-8 -*-
from __future__ import print_function
import sys, os, tempfile, traceback
ROOT = r"d:\Work\GeoPicker"
sys.path.insert(0, ROOT)
for mod in list(sys.modules.keys()):
    if mod.startswith("core.") or mod.startswith("ui."):
        try:
            del sys.modules[mod]
        except Exception:
            pass

import maya.cmds as cmds
cmds.file(new=True, force=True)
top = cmds.group(empty=True, name="TopGroup")
m = cmds.polySphere(name="lastMesh")[0]
cmds.parent(m, top)
src = cmds.ls(m, long=True)[0]
work = os.path.join(tempfile.gettempdir(), "GeoPicker_last_test")
from core.plugin_loader import load_plugins
from core.preview_manager import PreviewManager
from core.replace_manager import ReplaceManager
plugins = load_plugins(os.path.join(ROOT, "plugins"))
poly = [p for p in plugins if p["meta"]["id"] == "maya_polyreduce"][0]
fbx = poly["module"].generate_simplified(src, work, {"percentage": 50})

info = {}
try:
    pm = PreviewManager()
    pm.preview(fbx, src)
    new = ReplaceManager().replace(fbx, src)
    pm.remove_preview_after_replace()
    new_vis = cmds.getAttr(new + ".visibility") if new else None
    preview_left = cmds.ls("|_GeoPicker_Preview", long=True)
    refs = [r for r in (cmds.ls(type="reference") or []) if "GeoPicker" in r]
    info = {
        "new": new,
        "new_vis": new_vis,
        "preview_left": preview_left,
        "refs": refs,
        "ok": new and new_vis == 1 and not preview_left and not refs,
    }
except Exception:
    info["traceback"] = traceback.format_exc()
    info["ok"] = False
print("LAST_REPLACE_TEST:" + repr(info))
