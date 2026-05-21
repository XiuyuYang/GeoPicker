# -*- coding: utf-8 -*-
"""
Real Maya verification: run user workflow, dump outliner, save viewport PNG.
Output dir: %TEMP%/GeoPicker_verify/
"""
from __future__ import print_function
import sys
import os
import tempfile
import traceback
import time

ROOT = r"d:\Work\GeoPicker"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

for mod in list(sys.modules.keys()):
    if mod.startswith("core.") or mod.startswith("ui.") or mod.startswith("plugins.") or mod == "geopicker":
        try:
            del sys.modules[mod]
        except Exception:
            pass

import maya.cmds as cmds
import maya.mel as mel

OUT_DIR = os.path.join(tempfile.gettempdir(), "GeoPicker_verify")
if not os.path.isdir(OUT_DIR):
    os.makedirs(OUT_DIR)

LOG_LINES = []


def log(msg):
    LOG_LINES.append(msg)
    print(msg)


def save_viewport(name):
    path = os.path.join(OUT_DIR, name + ".png").replace("\\", "/")
    try:
        cmds.refresh(force=True)
        cmds.playblast(
            frame=cmds.currentTime(q=True),
            format="image",
            compression="png",
            viewer=False,
            showOrnaments=True,
            percent=100,
            quality=100,
            width=1280,
            height=720,
            filename=path.replace(".png", ""),
        )
        if os.path.isfile(path):
            return path
        alt = path.replace(".png", "") + ".png"
        if os.path.isfile(alt):
            return alt
    except Exception as e:
        log("SCREENSHOT_FAIL:%s:%s" % (name, e))
    return None


def outliner_tree():
    lines = []
    assemblies = cmds.ls(assemblies=True, long=True) or []
    def walk(node, indent):
        if not cmds.objExists(node):
            return
        try:
            nt = cmds.nodeType(node)
        except Exception:
            nt = "?"
        vis = "?"
        try:
            vis = cmds.getAttr(node + ".visibility")
        except Exception:
            pass
        ref = ""
        try:
            if cmds.referenceQuery(node, isNodeReferenced=True):
                ref = " [REF]"
        except Exception:
            pass
        lines.append("  " * indent + node + " (" + nt + ") vis=" + str(vis) + ref)
        children = cmds.listRelatives(node, children=True, fullPath=True) or []
        for c in children:
            walk(c, indent + 1)
    for a in assemblies:
        if a.split("|")[-1] in ("persp", "top", "front", "side"):
            continue
        walk(a, 0)
    return lines


def snapshot(label):
    log("--- SNAPSHOT: " + label + " ---")
    tree = outliner_tree()
    for ln in tree:
        log(ln)
    refs = [r for r in (cmds.ls(type="reference") or []) if "shared" not in r]
    log("REFERENCES: " + repr(refs))
    news = [n for n in (cmds.ls(type="transform", long=True) or []) if n.split("|")[-1].endswith("_new")]
    log("NEW_NODES: " + repr(news))
    prev = cmds.ls("_GeoPicker_Preview*", long=True) or []
    log("PREVIEW_NODES: " + repr(prev))
    png = save_viewport(label)
    log("SCREENSHOT: " + repr(png))
    return tree


report = {"steps": [], "ok": True, "out_dir": OUT_DIR}

try:
    cmds.file(new=True, force=True)
    snapshot("01_empty_scene")

    top = cmds.group(empty=True, name="TopGroup")
    ma = cmds.polySphere(name="meshA", r=1)[0]
    mb = cmds.polyCube(name="meshB")[0]
    cmds.parent(ma, top)
    cmds.parent(mb, top)
    src_a = cmds.ls(ma, long=True)[0]
    src_b = cmds.ls(mb, long=True)[0]
    snapshot("02_assets_created")

    from core.plugin_loader import load_plugins
    from core.preview_manager import PreviewManager
    from core.replace_manager import ReplaceManager

    plugins = load_plugins(os.path.join(ROOT, "plugins"))
    poly = [p for p in plugins if p["meta"]["id"] == "maya_polyreduce"][0]
    hou = [p for p in plugins if p["meta"]["id"] == "houdini_fbx"]

    work = os.path.join(OUT_DIR, "work")
    if not os.path.isdir(work):
        os.makedirs(work)

    fbx_a = poly["module"].generate_simplified(src_a, work, {"percentage": 40})
    fbx_b = None
    if hou and hou[0]["module"].is_available():
        fbx_b = hou[0]["module"].generate_simplified(src_b, work, {"percentage": 40})
    else:
        fbx_b = poly["module"].generate_simplified(src_b, work, {"percentage": 70})

    pm = PreviewManager()
    pm.cleanup_scene()

    cmds.select(src_a, replace=True)
    pm.preview(fbx_a, src_a)
    snapshot("03_preview_meshA_polyreduce")

    pm.preview(fbx_b, src_b)
    snapshot("04_preview_meshB_houdini_or_poly")

    new_b = ReplaceManager().replace(fbx_b, src_b)
    snapshot("05_after_replace_meshB")

    pm.remove_preview_after_replace()
    snapshot("06_after_remove_preview_post_B")

    cmds.select(src_a, replace=True)
    pm.preview(fbx_a, src_a)
    snapshot("07_preview_meshA_again")

    new_a = ReplaceManager().replace(fbx_a, src_a)
    pm.remove_preview_after_replace()
    snapshot("08_final_after_replace_meshA")

    checks = {
        "meshA_new_exists": cmds.objExists("|TopGroup|meshA_new"),
        "meshB_new_exists": cmds.objExists("|TopGroup|meshB_new"),
        "no_preview_transform": not bool(cmds.ls("|_GeoPicker_Preview", long=True)),
        "no_geopicker_ref": not bool([
            r for r in (cmds.ls(type="reference") or [])
            if "GeoPicker" in r
        ]),
        "meshA_new_visible": False,
        "meshB_new_visible": False,
    }
    for n in ("|TopGroup|meshA_new", "|TopGroup|meshB_new"):
        if cmds.objExists(n):
            try:
                checks[n.split("|")[-1] + "_visible"] = bool(cmds.getAttr(n + ".visibility"))
            except Exception:
                pass

    log("CHECKS: " + repr(checks))
    report["checks"] = checks
    for k, v in checks.items():
        if not v and "visible" in k or k.endswith("_exists") or k.startswith("no_"):
            if k.startswith("no_") and v:
                continue
            if not k.startswith("no_") and v:
                continue
    for k, v in checks.items():
        if k.startswith("no_"):
            if not v:
                report["ok"] = False
        elif k.endswith("_exists") or k.endswith("_visible"):
            if not v:
                report["ok"] = False

    report["new_a"] = new_a
    report["new_b"] = new_b

except Exception:
    report["ok"] = False
    report["traceback"] = traceback.format_exc()
    log(traceback.format_exc())

log_path = os.path.join(OUT_DIR, "verify_log.txt")
with open(log_path, "w") as f:
    f.write("\n".join(LOG_LINES))

report["log_path"] = log_path
print("VERIFY_REPORT:" + repr(report))
print("OUT_DIR:" + OUT_DIR)
