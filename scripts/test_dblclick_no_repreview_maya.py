# -*- coding: utf-8 -*-
"""Ensure double-click replace is not undone by trailing click preview reload."""
from __future__ import print_function
import sys
import os
import tempfile

ROOT = r"d:\Work\GeoPicker"
sys.path.insert(0, ROOT)
for mod in list(sys.modules.keys()):
    if mod == "geopicker" or mod.startswith("core.") or mod.startswith("ui."):
        try:
            del sys.modules[mod]
        except Exception:
            pass

import maya.cmds as cmds

SCENE = u"C:/Users/45556/OneDrive/\u6587\u6863/maya/projects/default/scenes/ReduceScene.mb"
WORK = os.path.join(tempfile.gettempdir(), "GeoPicker_dblclick_test")

cmds.file(SCENE, open=True, force=True)
cmds.select("group1", replace=True)

import geopicker

geopicker._dock_instance = None
dock = geopicker.launch(force_new=True)
from core.selection_watcher import SelectionWatcher

batch, _ = SelectionWatcher(lambda b, m: None)._build_batch()
dock._batch_list = list(batch)
from core.lod_manager import LodManager

if not os.path.isdir(WORK):
    os.makedirs(WORK)
dock._lod_manager = LodManager(WORK)
dock._lod_manager.build(dock._batch_list, dock._plugins, options={"percentage": 50})
dock._lod_manager.run()
dock._gen_batch = [dict(b) for b in dock._batch_list]
dock._gen_batch_pos = 0
poly = "maya_polyreduce"

# first item
dock._on_panel_clicked(poly)
dock._on_panel_confirmed(poly)

# second item: preview then confirm + simulate stray click
dock._gen_batch_pos = 1
dock._on_panel_clicked(poly)
dock._on_panel_confirmed(poly)
dock._on_panel_clicked(poly)

refs = [r for r in cmds.ls(type="reference") or [] if "GeoPicker" in r]
prev = cmds.ls("|_GeoPicker_Preview", long=True) or []
news = [n for n in cmds.ls(type="transform", long=True) or [] if n.endswith("_new")]
ok = (not refs) and (not prev) and (len(news) >= 2)
print("DBLCLICK_NO_REPREVIEW_OK=" + str(ok))
print("refs=%s preview=%s news=%s build=%s" % (refs, prev, news, geopicker.BUILD_ID))
