# -*- coding: utf-8 -*-
"""
GeoPicker - Maya 2020 LOD Selection Tool
=========================================
Entry point. In Maya Script Editor run launch.py (recommended):

    import sys, os
    sys.path.insert(0, r"D:\\Work\\GeoPicker")
    execfile(os.path.join(r"D:\\Work\\GeoPicker", "launch.py"))
"""

import sys
import os

TOOL_ROOT = os.path.dirname(os.path.abspath(__file__))
BUILD_ID = "2026-05-21-preview-wireframe"


def _ensure_path():
    if TOOL_ROOT not in sys.path:
        sys.path.insert(0, TOOL_ROOT)


_ensure_path()

_dock_instance = None
_launch_in_progress = False

_ALL_CONTROL_NAMES = (
    "GeoPicker",
    "GeoPickerWorkspaceControl",
    "GeoPickerWorkspaceControlWorkspaceControl",
)


def _dock_control_name():
    from ui.dock import GeoPickerDock
    return GeoPickerDock.TOOL_NAME + "WorkspaceControl"


def _find_dock_widget(control_name):
    try:
        from shiboken2 import wrapInstance
        import maya.OpenMayaUI as omui
        from PySide2.QtWidgets import QWidget
        ptr = omui.MQtUtil.findControl(control_name)
        if ptr:
            w = wrapInstance(int(ptr), QWidget)
            if w and w.objectName() == "GeoPicker":
                return w
            for child in w.findChildren(QWidget):
                if child.objectName() == "GeoPicker":
                    return child
    except Exception:
        pass
    return None


def _delete_legacy_workspace_controls(keep_control_name):
    import maya.cmds as cmds
    for name in _ALL_CONTROL_NAMES:
        if name == keep_control_name:
            continue
        if cmds.workspaceControl(name, exists=True):
            try:
                cmds.deleteUI(name)
            except Exception:
                pass


def _is_main_thread():
    try:
        import threading
        return threading.current_thread().name == "MainThread"
    except Exception:
        return True


def launch(force_new=False):
    """
    Show exactly one GeoPicker dock panel.
    Must be called from Maya Script Editor (main UI thread).

    force_new: always destroy and recreate the Qt panel (required after
    launch.py reload so Python 2.7 picks up new ui/core code).
    """
    global _launch_in_progress, _dock_instance

    if not _is_main_thread():
        import maya.cmds as cmds
        cmds.warning(
            "[GeoPicker] launch() must run in Maya Script Editor, not background threads."
        )
        return _dock_instance

    if _launch_in_progress:
        return _dock_instance

    _launch_in_progress = True
    try:
        return _launch_impl(force_new=force_new)
    finally:
        _launch_in_progress = False


def _launch_impl(force_new=False):
    global _dock_instance

    _ensure_path()

    import maya.cmds as cmds
    from ui.dock import GeoPickerDock

    try:
        from core.preview_manager import PreviewManager
        PreviewManager().cleanup_scene()
    except Exception:
        pass

    control_name = _dock_control_name()

    if force_new:
        for name in _ALL_CONTROL_NAMES:
            if cmds.workspaceControl(name, exists=True):
                try:
                    cmds.deleteUI(name)
                except Exception:
                    pass
        if _dock_instance is not None:
            try:
                from PySide2.QtGui import QCloseEvent
                _dock_instance.closeEvent(QCloseEvent())
            except Exception:
                pass
            try:
                _dock_instance.deleteLater()
            except Exception:
                pass
        _dock_instance = None
        try:
            import __main__
            __main__.geopicker_dock = None
        except Exception:
            pass

    # ---- Reuse live panel (restore only — no re-attach / no re-tab) ----
    if (not force_new) and cmds.workspaceControl(control_name, exists=True):
        widget = _find_dock_widget(control_name)
        if widget is not None:
            try:
                widget._generate_btn.isEnabled()
            except (RuntimeError, AttributeError):
                widget = None
        if widget is not None:
            _dock_instance = widget
            try:
                widget._init_managers()
            except Exception:
                pass
            try:
                from ui.dock import GeoPickerDock
                GeoPickerDock._ensure_docked_to_channel_box(control_name)
            except Exception:
                pass
            try:
                import __main__
                __main__.geopicker_dock = _dock_instance
            except Exception:
                pass
            return _dock_instance
        try:
            cmds.deleteUI(control_name)
        except Exception:
            pass

    _delete_legacy_workspace_controls(control_name)

    if _dock_instance is not None:
        try:
            from PySide2.QtGui import QCloseEvent
            _dock_instance.closeEvent(QCloseEvent())
        except Exception:
            pass
        try:
            _dock_instance.deleteLater()
        except Exception:
            pass
        _dock_instance = None

    _dock_instance = GeoPickerDock()
    _dock_instance.show(
        dockable=True,
        floating=False,
        area="right",
        allowedArea="right",
        retain=True,
    )

    try:
        from ui.dock import GeoPickerDock
        GeoPickerDock._ensure_docked_to_channel_box(control_name)
    except Exception:
        pass

    try:
        import __main__
        __main__.geopicker_dock = _dock_instance
    except Exception:
        pass

    return _dock_instance


def close():
    """Close and destroy the GeoPicker dock panel."""
    global _dock_instance, _launch_in_progress

    import maya.cmds as cmds
    control_name = _dock_control_name()

    if _dock_instance is None:
        _dock_instance = _find_dock_widget(control_name)

    if _dock_instance is not None:
        try:
            from PySide2.QtGui import QCloseEvent
            _dock_instance.closeEvent(QCloseEvent())
        except Exception:
            pass
        try:
            _dock_instance.close()
            _dock_instance.deleteLater()
        except Exception:
            pass

    for name in _ALL_CONTROL_NAMES:
        if cmds.workspaceControl(name, exists=True):
            try:
                cmds.deleteUI(name)
            except Exception:
                pass

    _delete_legacy_workspace_controls(None)
    try:
        import __main__
        if getattr(__main__, "geopicker_dock", None) is _dock_instance:
            __main__.geopicker_dock = None
    except Exception:
        pass
    _dock_instance = None
    _launch_in_progress = False


def emergency_cleanup():
    """Kill all GeoPicker workspace controls (run if Maya UI spams panels)."""
    close()
