# -*- coding: utf-8 -*-
"""
GeoPicker - LOD View
=====================
Scroll area containing all PluginPanel widgets in a FlowLayout.
One PluginPanel is created per plugin and reused across batch items.
"""

from PySide2 import QtCore, QtWidgets

from ui.flow_layout  import FlowLayout
from ui.plugin_panel import PluginPanel
from core.lod_manager import QUEUED, RUNNING, DONE, FAILED

_BG = "transparent"   # let Maya's native panel colour show through


class LodView(QtWidgets.QScrollArea):
    """
    Hosts N PluginPanel widgets (one per plugin) in a FlowLayout.
    Exposes signals forwarded from individual panels.
    """

    panel_clicked   = QtCore.Signal(str)   # plugin_id
    panel_confirmed = QtCore.Signal(str)   # plugin_id

    def __init__(self, parent=None):
        super(LodView, self).__init__(parent)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        # No background — defer to Maya's native palette.
        self.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        self.viewport().setStyleSheet("background: transparent;")

        self._container = QtWidgets.QWidget()
        self._container.setStyleSheet("background: transparent;")
        self._flow = FlowLayout(h_spacing=12, v_spacing=12)
        self._container.setLayout(self._flow)
        self.setWidget(self._container)

        self._panels = {}   # plugin_id → PluginPanel

    # ------------------------------------------------------------------
    # Panel management
    # ------------------------------------------------------------------

    def build_panels(self, plugins):
        """
        Create (or recreate) one PluginPanel per plugin entry.
        plugins = [{"meta": dict, "module": module}, ...]
        """
        # Remove existing panels
        while self._flow.count():
            item = self._flow.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()
        self._panels.clear()

        for p in plugins:
            meta = p["meta"]
            pid  = meta["id"]
            panel = PluginPanel(
                plugin_id      = pid,
                plugin_name    = meta.get("name",    pid),
                plugin_version = meta.get("version", ""),
                parent         = self._container,
            )
            panel.clicked.connect(self._on_panel_clicked)
            panel.confirmed.connect(self._on_panel_confirmed)
            self._flow.addWidget(panel)
            self._panels[pid] = panel

        self._container.adjustSize()

    def reset_all(self, clear_selection=True):
        """Reset every panel to QUEUED state.

        clear_selection: when False, leaves each panel's PREVIEW highlight
        untouched.  Callers that just want to refresh status/mesh content
        (e.g. selection-change cache redraw) pass False so the user's
        active preview pick is not silently dropped.
        """
        for panel in self._panels.values():
            panel.set_status(QUEUED)
            if clear_selection:
                panel.set_selected(False)
            panel.reset()

    # ------------------------------------------------------------------
    # Task result handling
    # ------------------------------------------------------------------

    def on_task_done(self, task):
        """Called by dock after each GenerationTask completes."""
        panel = self._panels.get(task.plugin_id)
        if panel is None:
            return
        panel.set_status(task.status)
        if task.status == DONE and task.fbx_path:
            panel.load_fbx(task.fbx_path)
        elif task.status == FAILED:
            panel.set_error(task.error or u"未知错误")

    def set_panel_selected(self, plugin_id):
        for pid, panel in self._panels.items():
            panel.set_selected(pid == plugin_id)
        if plugin_id is None:
            self._clear_maya_selection()

    def clear_panel_highlight(self):
        """Unhighlight plugin cards without touching Maya selection."""
        for panel in self._panels.values():
            panel.set_selected(False)

    @staticmethod
    def _clear_maya_selection():
        """No plugin card selected — keep Maya selection empty."""
        try:
            import maya.cmds as cmds
            cmds.select(clear=True)
        except Exception:
            pass

    def get_panel(self, plugin_id):
        """Return the PluginPanel for the given plugin_id, or None."""
        return self._panels.get(plugin_id)

    # ------------------------------------------------------------------
    # Signal forwarders
    # ------------------------------------------------------------------

    def _on_panel_clicked(self, plugin_id):
        self.set_panel_selected(plugin_id)
        self.panel_clicked.emit(plugin_id)

    def _on_panel_confirmed(self, plugin_id):
        self.panel_confirmed.emit(plugin_id)
