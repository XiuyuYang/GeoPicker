# -*- coding: utf-8 -*-
from __future__ import print_function
import sys, os, tempfile, traceback
ROOT = r"d:\Work\GeoPicker"
sys.path.insert(0, ROOT)
for mod in list(sys.modules.keys()):
    if mod.startswith("core."):
        try:
            del sys.modules[mod]
        except Exception:
            pass

import maya.cmds as cmds
cmds.file(new=True, force=True)
top = cmds.group(empty=True, name="TopGroup")
m = cmds.polySphere(name="meshH")[0]
cmds.parent(m, top)
src = cmds.ls(m, long=True)[0]
work = os.path.join(tempfile.gettempdir(), "GeoPicker_focus_test")
if not os.path.isdir(work):
    os.makedirs(work)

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
    info["preview_before"] = cmds.ls("_GeoPicker_Preview*", long=True)
    new = ReplaceManager().replace(fbx, src)
    info["new"] = new
    info["sel"] = cmds.ls(sl=True, long=True)
    info["preview_after"] = cmds.ls("_GeoPicker_Preview*", long=True) + cmds.ls(
        "_GeoPickerPreview*", long=True
    )
    info["refs"] = [r for r in (cmds.ls(type="reference") or []) if "GeoPicker" in r]
    info["ok"] = (
        new is not None
        and info["preview_after"] == []
        and info["refs"] == []
        and new in (info["sel"] or [])
    )
except Exception:
    info["traceback"] = traceback.format_exc()
    info["ok"] = False

print("REPLACE_FOCUS_TEST:" + repr(info))
