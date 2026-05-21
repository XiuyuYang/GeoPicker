# -*- coding: utf-8 -*-
"""
GeoPicker - Maya 2020 LOD Selection Tool
=========================================
Entry point. Run launch() from Maya Script Editor:

    import sys
    sys.path.insert(0, r"D:\\Work\\GeoPicker")
    import geopicker
    geopicker.launch()
"""

import sys
import os

TOOL_ROOT = os.path.dirname(os.path.abspath(__file__))


def _ensure_path():
    if TOOL_ROOT not in sys.path:
        sys.path.insert(0, TOOL_ROOT)


_ensure_path()

_dock_instance = None


def _dock_control_name():
    from ui.dock import GeoPickerDock
    return GeoPickerDock.TOOL_NAME + "WorkspaceControl"


def _find_dock_widget(control_name):
    """Recover the dock QWidget from an existing workspaceControl."""
    try:
        from shiboken2 import wrapInstance
        import maya.OpenMayaUI as omui
        from PySide2.QtWidgets import QWidget
        ptr = omui.MQtUtil.findControl(control_name)
        if ptr:
            w = wrapInstance(int(ptr), QWidget)
            if w and w.objectName() == "GeoPicker":
                return w
            # walk children — mixin may nest the dock widget
            for child in w.findChildren(QWidget):
                if child.objectName() == "GeoPicker":
                    return child
    except Exception:
        pass
    return None


def launch():
    """Launch or restore the GeoPicker dock panel."""
    global _dock_instance

    _ensure_path()

    import maya.cmds as cmds
    from ui.dock import GeoPickerDock

    control_name = _dock_control_name()

    if cmds.workspaceControl(control_name, exists=True):
        cmds.workspaceControl(control_name, edit=True, restore=True)
        if _dock_instance is None:
            _dock_instance = _find_dock_widget(control_name)
        if cmds.workspaceControl(control_name, exists=True):
            cmds.workspaceControl(control_name, edit=True, widthProperty="free")
        return _dock_instance

    _dock_instance = GeoPickerDock()
    _dock_instance.show(
        dockable=True,
        floating=False,
        area="right",
        allowedArea="right",
    )

    # Set widthProperty to 'free' so the panel resizes freely with the
    # Maya splitter and does not lock to a "preferred" remembered width.
    # Without this, widening the panel records a preferred width that Maya
    # then enforces, preventing the user from narrowing the panel again.
    if cmds.workspaceControl(control_name, exists=True):
        cmds.workspaceControl(control_name, edit=True, widthProperty="free")
    return _dock_instance


def close():
    """Close and destroy the GeoPicker dock panel."""
    global _dock_instance

    import maya.cmds as cmds
    control_name = _dock_control_name()

    # Run dock cleanup (preview refs, scriptJob, cache save) before deleting UI.
    if _dock_instance is None:
        _dock_instance = _find_dock_widget(control_name)
    if _dock_instance is not None:
        try:
            from PySide2.QtGui import QCloseEvent
            _dock_instance.closeEvent(QCloseEvent())
        except Exception:
            pass

    if cmds.workspaceControl(control_name, exists=True):
        cmds.deleteUI(control_name)

    _dock_instance = None
