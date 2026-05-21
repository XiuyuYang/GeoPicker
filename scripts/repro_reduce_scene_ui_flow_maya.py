# -*- coding: utf-8 -*-
"""User-like flow: generate, replace #1, preview #2, double-click #2."""
from __future__ import print_function
import sys
import os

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


def snap(label):
    refs = [r for r in cmds.ls(type="reference") or [] if "GeoPicker" in r]
    news = [
        n
        for n in cmds.ls(type="transform", long=True) or []
        if n.split("|")[-1].endswith("_new")
    ]
    prev = cmds.ls("|_GeoPicker_Preview", long=True) or []
    vis = {}
    for n in news:
        vis[n] = cmds.getAttr(n + ".visibility")
    print(
        "SNAP|%s|pos=%s|refs=%s|preview=%s|news=%s|vis=%s"
        % (label, dock._gen_batch_pos, refs, prev, news, vis)
    )


cmds.file(SCENE, open=True, force=True)
cmds.select("group1", replace=True)

import geopicker

geopicker._dock_instance = None
dock = geopicker.launch(force_new=True)

from core.selection_watcher import SelectionWatcher

w = SelectionWatcher(dock._on_selection_changed)
batch, msg = w._build_batch()
dock._batch_list = list(batch)
dock._on_generate()

# _on_generate uses evalDeferred; drain until tasks exist
import time

deadline = time.time() + 120.0
while time.time() < deadline:
    if dock._lod_manager and dock._lod_manager.done_count >= dock._lod_manager.total_count:
        break
    time.sleep(0.2)
snap("after_generate")

poly = "maya_polyreduce"
# item 1: preview + confirm
dock._on_panel_clicked(poly)
snap("after_preview_1")
dock._on_panel_confirmed(poly)
snap("after_replace_1")

# item 2: preview + confirm (user workflow)
dock._on_panel_clicked(poly)
snap("after_preview_2")
dock._on_panel_confirmed(poly)
snap("after_replace_2_final")

print("gen_batch", dock._gen_batch)
