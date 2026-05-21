# -*- coding: utf-8 -*-
from __future__ import print_function
import sys
import os
import traceback
import tempfile

ROOT = r"d:\Work\GeoPicker"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import maya.cmds as cmds

for mod in list(sys.modules.keys()):
    if mod.startswith("core."):
        try:
            del sys.modules[mod]
        except Exception:
            pass

cmds.file(new=True, force=True)
mesh = cmds.polySphere(name="srcMesh", r=1)[0]
src = cmds.ls(mesh, long=True)[0]
td = tempfile.gettempdir()
work = os.path.join(td, "GeoPicker_replace_test")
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
    info["refs_before"] = [
        r for r in (cmds.ls(type="reference") or [])
        if "GeoPicker" in r or "Preview" in r
    ]
    info["preview_root"] = pm._ref_root

    pm.clear()
    pm.cleanup_scene()
    info["refs_after_clear"] = [
        r for r in (cmds.ls(type="reference") or [])
        if "GeoPicker" in r or "Preview" in r
    ]

    rm = ReplaceManager()
    new = rm.replace(fbx, src)
    info["new"] = new
    info["refs_after"] = [
        r for r in (cmds.ls(type="reference") or [])
        if "GeoPicker" in r or "Preview" in r
    ]
    info["ok"] = new is not None and not info["refs_after"]
except Exception:
    info["traceback"] = traceback.format_exc()
    info["ok"] = False

print("REPLACE_PREVIEW_TEST:" + repr(info))
