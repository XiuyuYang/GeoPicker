# -*- coding: utf-8 -*-
"""Simulate dock double-click on last queue item via _finish_batch_queue."""
from __future__ import print_function
import sys, os, tempfile, traceback
ROOT = r"d:\Work\GeoPicker"
sys.path.insert(0, ROOT)
for mod in list(sys.modules.keys()):
    if mod == "geopicker" or mod.startswith("core.") or mod.startswith("ui."):
        try: del sys.modules[mod]
        except: pass

import maya.cmds as cmds
OUT = os.path.join(tempfile.gettempdir(), "GeoPicker_verify")
work = os.path.join(OUT, "dock_work")
if not os.path.isdir(work):
    os.makedirs(work)

cmds.file(new=True, force=True)
top = cmds.group(empty=True, name="TopGroup")
m = cmds.polySphere(name="onlyMesh")[0]
cmds.parent(m, top)
src = cmds.ls(m, long=True)[0]

import geopicker
geopicker._dock_instance = None
dock = geopicker.launch(force_new=True)
from core.plugin_loader import load_plugins
plugins = load_plugins(os.path.join(ROOT, "plugins"))
poly = [p for p in plugins if p["meta"]["id"]=="maya_polyreduce"][0]
fbx = poly["module"].generate_simplified(src, work, {"percentage":50})

dock._gen_batch = [{"long_name": src, "short_name": "onlyMesh"}]
dock._gen_batch_pos = 0
dock._plugins = plugins
dock._lod_manager = None
dock._last_replace_node = None

# simulate panel confirm
dock._suppress_watcher = True
try:
    new = dock._replace_mgr.replace(fbx, src)
    dock._last_replace_node = new
    dock._preview_mgr.remove_preview_after_replace()
    dock._finish_batch_queue()
finally:
    dock._suppress_watcher = False

refs = [r for r in cmds.ls(type="reference") or [] if "GeoPicker" in r]
news = [n for n in cmds.ls(type="transform", long=True) or [] if n.endswith("_new")]
prev = cmds.ls("|_GeoPicker_Preview", long=True)
vis = cmds.getAttr("|TopGroup|onlyMesh_new.visibility") if cmds.objExists("|TopGroup|onlyMesh_new") else None
print("DOCK_LAST:" + repr({
    "new": new,
    "refs": refs,
    "preview": prev,
    "news": news,
    "onlyMesh_new_vis": vis,
    "build": getattr(geopicker, "BUILD_ID", "?"),
}))
