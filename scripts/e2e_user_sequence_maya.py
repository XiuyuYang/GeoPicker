# -*- coding: utf-8 -*-
"""
End-to-end test mirroring the user's manual sequence.
Prints E2E_STEP lines for each checkpoint (Outliner + refs + warnings).
"""
from __future__ import print_function
import sys
import os
import tempfile
import time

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
WORK = os.path.join(tempfile.gettempdir(), "GeoPicker_e2e_user")
POLY = "maya_polyreduce"
BUILD_EXPECT = "2026-05-21-cleanup-btn"


def outliner_state():
    refs = [r for r in cmds.ls(type="reference") or [] if "GeoPicker" in r]
    prev = cmds.ls("|_GeoPicker_Preview", long=True) or []
    news = sorted(
        [
            n
            for n in cmds.ls(type="transform", long=True) or []
            if n.split("|")[-1].endswith("_new")
        ]
    )
    vis = {}
    for n in news:
        try:
            vis[n] = cmds.getAttr(n + ".visibility")
        except Exception:
            vis[n] = "?"
    return {"refs": refs, "preview": prev, "news": news, "vis": vis}


def step(num, name, expect_fn):
    st = outliner_state()
    ok = bool(expect_fn(st))
    print(
        "E2E_STEP|%02d|%s|PASS=%s|refs=%s|preview=%s|news=%s|vis=%s"
        % (num, name, ok, st["refs"], st["preview"], st["news"], st["vis"])
    )
    return ok


def drain_deferred(max_ticks=80):
    try:
        import maya.utils
        for _ in range(max_ticks):
            maya.utils.processIdleEvents()
            time.sleep(0.05)
    except Exception:
        time.sleep(2.0)


results = []

if not os.path.isfile(SCENE):
    print("E2E_ABORT|scene_missing|" + SCENE)
else:
    cmds.file(SCENE, open=True, force=True)
    sel = "TopGroup" if cmds.objExists("TopGroup") else "group1"
    cmds.select(sel, replace=True)
    results.append(step(1, "open_scene_empty", lambda s: not s["refs"] and not s["preview"]))

    import geopicker

    geopicker._dock_instance = None
    dock = geopicker.launch(force_new=True)
    build = getattr(geopicker, "BUILD_ID", "")
    print("E2E_META|build=%s|expect=%s|sel=%s" % (build, BUILD_EXPECT, sel))
    results.append(build == BUILD_EXPECT)

    from core.selection_watcher import SelectionWatcher

    batch, msg = SelectionWatcher(lambda b, m: None)._build_batch()
    print("E2E_META|batch=%s|msg=%s" % (batch, msg))
    dock._batch_list = list(batch)
    n_items = len(batch)

    from core.lod_manager import LodManager

    if not os.path.isdir(WORK):
        os.makedirs(WORK)
    dock._lod_manager = LodManager(WORK)
    dock._lod_manager.build(dock._batch_list, dock._plugins, options={"percentage": 50})
    dock._gen_batch = [dict(b) for b in dock._batch_list]
    dock._gen_batch_pos = 0
    dock._lod_manager.run()
    results.append(
        step(2, "after_generate", lambda s: not s["refs"] and not s["preview"])
    )

    # --- Item 1: preview then double-click replace ---
    dock._gen_batch_pos = 0
    cmds.select(sel, replace=True)
    dock._lod_view.set_panel_selected(None)
    results.append(
        step(
            3,
            "no_panel_clears_selection",
            lambda s: len(cmds.ls(selection=True) or []) == 0,
        )
    )
    dock._on_panel_clicked(POLY)
    drain_deferred(20)
    fbx1 = dock._fbx_for_current(POLY)
    sel_has_preview = "_GeoPicker_Preview" in (
        (cmds.ls(selection=True, long=True) or [""])[0]
    )
    results.append(
        step(
            4,
            "item1_after_preview",
            lambda s: bool(s["refs"])
            and bool(s["preview"])
            and sel_has_preview,
        )
    )
    dock._on_panel_confirmed(POLY)
    drain_deferred(40)
    results.append(
        step(
            5,
            "item1_after_replace",
            lambda s: not s["refs"]
            and not s["preview"]
            and len(s["news"]) >= 1,
        )
    )

    if n_items < 2:
        print("E2E_ABORT|need_2_meshes")
    else:
        # --- Item 2 (last): preview then double-click ---
        dock._gen_batch_pos = 1
        dock._on_panel_clicked(POLY)
        drain_deferred(20)
        results.append(
            step(
                6,
                "item2_after_preview",
                lambda s: bool(s["refs"]) and bool(s["preview"]),
            )
        )
        dock._on_panel_confirmed(POLY)
        drain_deferred()
        # Simulate old Qt bug: stray click after confirm must NOT reload preview
        dock._on_panel_clicked(POLY)
        drain_deferred()
        results.append(
            step(
                7,
                "item2_after_confirm_no_repreview",
                lambda s: not s["refs"]
                and not s["preview"]
                and len(s["news"]) >= 2
                and all(v is True for v in s["vis"].values()),
            )
        )

    all_ok = all(results)
    print("E2E_RESULT|" + ("PASS" if all_ok else "FAIL") + "|steps=" + str(len(results)))
