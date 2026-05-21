# -*- coding: utf-8 -*-
from __future__ import print_function
import os
import tempfile
OUT = os.path.join(tempfile.gettempdir(), "GeoPicker_verify")
if not os.path.isdir(OUT):
    os.makedirs(OUT)

import maya.cmds as cmds
cmds.refresh(force=True)

saved = []
try:
    import maya.OpenMayaUI as omui
    from shiboken2 import wrapInstance
    from PySide2.QtWidgets import QWidget
    from PySide2.QtGui import QPixmap
    for panel in ("modelPanel4", "modelPanel1", "modelPanel2", "modelPanel3"):
        ptr = omui.MQtUtil.findControl(panel)
        if not ptr:
            continue
        w = wrapInstance(int(ptr), QWidget)
        if not w:
            continue
        pix = QPixmap.grabWidget(w)
        path = os.path.join(OUT, "viewport_%s.png" % panel)
        pix.save(path)
        if os.path.isfile(path):
            saved.append(path)
            break
except Exception as e:
    print("QT_CAPTURE_FAIL:" + str(e))

if not saved:
    try:
        img = os.path.join(OUT, "playblast").replace("\\", "/")
        cmds.playblast(
            completeFilename=img + ".png",
            format="image",
            compression="png",
            viewer=False,
            offScreen=True,
            framePadding=0,
            percent=100,
            quality=100,
            widthHeight=(1280, 720),
        )
        if os.path.isfile(img + ".png"):
            saved.append(img + ".png")
    except Exception as e:
        print("PLAYBLAST_FAIL:" + str(e))

print("CAPTURED:" + repr(saved))
