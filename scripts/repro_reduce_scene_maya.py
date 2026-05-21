# -*- coding: utf-8 -*-
"""Reproduce ReduceScene.mb last-item double-click via dock API."""
from __future__ import print_function
import sys
import os
import traceback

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


def tree():
    lines = []
    for a in cmds.ls(assemblies=True, long=True) or []:
        if a.split("|")[-1] in ("persp", "top", "front", "side"):
            continue

        def w(n, d):
            vis = cmds.getAttr(n + ".visibility") if cmds.objExists(n) else "?"
            ref = ""
            try:
                if cmds.referenceQuery(n, isNodeReferenced=True):
                    ref = " REF"
            except Exception:
                pass
            lines.append("  " * d + n + " vis=" + str(vis) + ref)
            for c in cmds.listRelatives(n, children=True, fullPath=True) or []:
                w(c, d + 1)

        w(a, 0)
    return lines


def snap(label):
    refs = [r for r in cmds.ls(type="reference") or [] if "GeoPicker" in r]
    news = [
        n
        for n in cmds.ls(type="transform", long=True) or []
        if n.split("|")[-1].endswith("_new")
    ]
    prev = cmds.ls("|_GeoPicker_Preview", long=True) or []
    print("SNAP|%s|refs=%s|new=%s|preview=%s" % (label, refs, news, prev))
    for ln in tree():
        print(ln)


if not os.path.isfile(SCENE):
    print("MISSING_SCENE", SCENE)
else:
    cmds.file(SCENE, open=True, force=True)
    snap("00_opened")

    import geopicker

    geopicker._dock_instance = None
    dock = geopicker.launch(force_new=True)
    snap("01_dock")

    cmds.select("group1", replace=True)
    from core.selection_watcher import SelectionWatcher

    w = SelectionWatcher(lambda b, m: None)
    batch, msg = w._build_batch()
    print("BATCH_FROM_SEL", batch, msg)
    if not batch or len(batch) < 2:
        print("WARN need 2+ meshes in selection; trying all mesh transforms")
        meshes = [
            n
            for n in cmds.ls(type="transform", long=True) or []
            if cmds.listRelatives(n, shapes=True, fullPath=True)
            and not n.endswith("_new")
            and "_GeoPicker" not in n
        ]
        print("MESH_CANDIDATES", meshes[:10])

    dock._plugins = geopicker._dock_instance._plugins if geopicker._dock_instance else dock._plugins
    from core.plugin_loader import load_plugins

    dock._plugins = load_plugins(os.path.join(ROOT, "plugins"))
    dock._init_managers()

    # mimic generate: build gen_batch from watcher batch
    w2 = SelectionWatcher(dock._on_selection_changed)
    batch2, msg2 = w2._build_batch()
    print("BATCH2", batch2)
    if not batch2:
        cmds.warning("No batch from scene selection")
    else:
        dock._gen_batch = list(batch2)
        dock._gen_batch_pos = 0
        dock._batch_list = list(batch2)
        import tempfile

        work = os.path.join(tempfile.gettempdir(), "GeoPicker_reduce_repro")
        if not os.path.isdir(work):
            os.makedirs(work)
        from core.lod_manager import LodManager

        dock._lod_manager = LodManager(work)
        dock._lod_manager.build(dock._gen_batch, dock._plugins, options={"percentage": 50})
        dock._lod_manager.run()
        snap("02_generated")

        poly_id = "maya_polyreduce"
        for pos in range(len(dock._gen_batch)):
            dock._gen_batch_pos = pos
            src = dock._gen_batch[pos]["long_name"]
            fbx = dock._fbx_for_current(poly_id)
            print("ITEM", pos, src, fbx)
            if not fbx:
                print("SKIP no fbx")
                continue
            dock._preview_mgr.preview(fbx, src)
            snap("03_preview_pos_%d" % pos)
            dock._on_panel_confirmed(poly_id)
            snap("04_after_confirm_pos_%d" % pos)

        print("FINAL gen_batch_pos=%s len=%s" % (dock._gen_batch_pos, len(dock._gen_batch)))
        print("DONE")
