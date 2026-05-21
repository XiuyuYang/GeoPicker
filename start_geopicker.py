# -*- coding: utf-8 -*-
"""
GeoPicker start — run once in Maya Script Editor (Python tab).
"""
from __future__ import print_function
import sys
import os
import traceback

def _resolve_tool_root():
    try:
        root = os.path.dirname(os.path.abspath(__file__))
        if os.path.isfile(os.path.join(root, "geopicker.py")):
            return root
    except NameError:
        pass
    for p in sys.path:
        if not p:
            continue
        p = os.path.abspath(p)
        if os.path.isfile(os.path.join(p, "geopicker.py")):
            return p
    return r"d:\Work\GeoPicker"


ROOT = _resolve_tool_root()
if isinstance(ROOT, bytes):
    ROOT = ROOT.decode(sys.getfilesystemencoding() or "mbcs")
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

try:
    import geopicker
    dock = geopicker.launch()
    import maya.cmds as cmds
    wc = "GeoPickerWorkspaceControl"
    floated = True
    if cmds.workspaceControl(wc, exists=True):
        try:
            floated = bool(cmds.workspaceControl(wc, q=True, floating=True))
        except Exception:
            pass
    ok = dock is not None and cmds.workspaceControl(wc, exists=True) and not floated
    print(
        "[GeoPicker] OK={0} dock={1} floating={2} (expect floating=False, "
        "panel tabbed near Attribute Editor)".format(ok, dock is not None, floated)
    )
except Exception:
    traceback.print_exc()
