# -*- coding: utf-8 -*-
from __future__ import print_function
import sys, os, tempfile, traceback
ROOT = r"d:\Work\GeoPicker"
sys.path.insert(0, ROOT)
for mod in list(sys.modules.keys()):
    if mod.startswith("core.") or mod.startswith("ui.") or mod.startswith("plugins."):
        try: del sys.modules[mod]
        except: pass

import maya.cmds as cmds
OUT = os.path.join(tempfile.gettempdir(), "GeoPicker_verify")
if not os.path.isdir(OUT):
    os.makedirs(OUT)

def capture(label):
    cmds.refresh(force=True)
    path = os.path.join(OUT, label + ".png")
    try:
        import maya.OpenMayaUI as omui
        from shiboken2 import wrapInstance
        from PySide2.QtWidgets import QWidget
        from PySide2.QtGui import QPixmap
        ptr = omui.MQtUtil.findControl("modelPanel4")
        if ptr:
            w = wrapInstance(int(ptr), QWidget)
            QPixmap.grabWidget(w).save(path)
    except Exception:
        pass
    return path if os.path.isfile(path) else None

def tree():
    lines = []
    for a in cmds.ls(assemblies=True, long=True) or []:
        if a.split("|")[-1] in ("persp","top","front","side"):
            continue
        def w(n, d):
            vis = cmds.getAttr(n+".visibility") if cmds.objExists(n) else "?"
            ref = ""
            try:
                if cmds.referenceQuery(n, isNodeReferenced=True):
                    ref = " REF"
            except: pass
            lines.append("  "*d + n + " vis=" + str(vis) + ref)
            for c in cmds.listRelatives(n, children=True, fullPath=True) or []:
                w(c, d+1)
        w(a, 0)
    return lines

def snap(label):
    t = tree()
    refs = [r for r in cmds.ls(type="reference") or [] if "shared" not in r and "GeoPicker" in r]
    news = [n for n in cmds.ls(type="transform", long=True) or [] if n.split("|")[-1].endswith("_new")]
    png = capture(label)
    print("SNAP|%s|refs=%s|new=%s|png=%s" % (label, refs, news, png))
    for ln in t:
        print(ln)

cmds.file(new=True, force=True)
top = cmds.group(empty=True, name="TopGroup")
ma = cmds.polySphere(name="meshA")[0]
mb = cmds.polyCube(name="meshB")[0]
cmds.parent(ma, top); cmds.parent(mb, top)
src_a = cmds.ls(ma, long=True)[0]
src_b = cmds.ls(mb, long=True)[0]
work = os.path.join(OUT, "work")
from core.plugin_loader import load_plugins
from core.preview_manager import PreviewManager
from core.replace_manager import ReplaceManager
plugins = load_plugins(os.path.join(ROOT, "plugins"))
poly = [p for p in plugins if p["meta"]["id"]=="maya_polyreduce"][0]
hou = [p for p in plugins if p["meta"]["id"]=="houdini_fbx"][0]
fbx_a = poly["module"].generate_simplified(src_a, work, {"percentage":40})
fbx_b = hou["module"].generate_simplified(src_b, work, {"percentage":40}) if hou["module"].is_available() else poly["module"].generate_simplified(src_b, work, {"percentage":70})
pm = PreviewManager()
snap("01_scene")
pm.preview(fbx_a, src_a)
snap("02_preview_A")
pm.preview(fbx_b, src_b)
snap("03_preview_B_same_slot")
new_b = ReplaceManager().replace(fbx_b, src_b)
snap("04_after_replace_B")
pm.remove_preview_after_replace()
snap("05_preview_removed_B")
pm.preview(fbx_a, src_a)
snap("06_preview_A_again")
new_a = ReplaceManager().replace(fbx_a, src_a)
pm.remove_preview_after_replace()
snap("07_final")
print("DONE new_a=%s new_b=%s" % (new_a, new_b))
