# -*- coding: utf-8 -*-
"""Verify last queue item on ReduceScene.mb (dock UI flow)."""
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
WORK = os.path.join(tempfile.gettempdir(), "GeoPicker_reduce_verify")
POLY = "maya_polyreduce"


def snap(tag):
    refs = [r for r in cmds.ls(type="reference") or [] if "GeoPicker" in r]
    prev = cmds.ls("|_GeoPicker_Preview", long=True) or []
    news = [
        n
        for n in cmds.ls(type="transform", long=True) or []
        if n.split("|")[-1].endswith("_new")
    ]
    vis = {}
    for n in news:
        vis[n] = cmds.getAttr(n + ".visibility")
    print("SNAP|%s|refs=%s|preview=%s|news=%s|vis=%s" % (tag, refs, prev, news, vis))


cmds.file(SCENE, open=True, force=True)
cmds.select("group1", replace=True)
snap("opened")

import geopicker

geopicker._dock_instance = None
dock = geopicker.launch(force_new=True)
from core.selection_watcher import SelectionWatcher

batch, msg = SelectionWatcher(lambda b, m: None)._build_batch()
dock._batch_list = list(batch)
if not os.path.isdir(WORK):
    os.makedirs(WORK)

from core.lod_manager import LodManager

dock._lod_manager = LodManager(WORK)
dock._lod_manager.build(dock._batch_list, dock._plugins, options={"percentage": 50})
dock._gen_batch = [dict(b) for b in dock._batch_list]
dock._gen_batch_pos = 0
dock._lod_manager.run()
snap("generated")

# item 1
dock._on_panel_clicked(POLY)
snap("preview_1")
dock._on_panel_confirmed(POLY)
snap("after_1")

# item 2 (last)
dock._on_panel_clicked(POLY)
snap("preview_2")
# simulate duplicate Qt confirm (old bug)
dock._on_panel_confirmed(POLY)
dock._on_panel_confirmed(POLY)
snap("after_2_double_confirm")

ok = (
    not [r for r in cmds.ls(type="reference") or [] if "GeoPicker" in r]
    and not cmds.ls("|_GeoPicker_Preview", long=True)
    and len([n for n in cmds.ls(type="transform", long=True) or [] if n.endswith("_new")]) >= 2
)
print("REDUCE_SCENE_LAST_ITEM_OK=" + str(bool(ok)))
print("BUILD=" + getattr(geopicker, "BUILD_ID", "?"))
print("gen_batch_pos=%s" % dock._gen_batch_pos)
