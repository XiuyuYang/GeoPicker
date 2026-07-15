# -*- coding: utf-8 -*-
"""
GeoPicker - Main Dock Panel
============================
workspaceControl docked to the Channel Box area.
Milestone B: selection watcher + generation queue + plugin panels.
"""

import os
import sys
import tempfile

import maya.cmds as cmds
from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
from PySide2 import QtWidgets, QtCore, QtGui

from core.cache_manager import CacheManager

# Decode __file__ using the filesystem encoding so Chinese paths work on Windows
_dock_file = __file__
if isinstance(_dock_file, bytes):
    _dock_file = _dock_file.decode(sys.getfilesystemencoding() or "mbcs")
TOOL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(_dock_file)))

# ---- Colour palette ----
# We deliberately do NOT paint a custom dock-wide background.  Maya's own
# panel colour (~#444) shows through and the tool blends with the rest of
# the UI.  Only the small "card" surfaces (header strip, plugin panels) get
# a slight tint so they read as containers.
_BG_HEADER       = "rgba(0,0,0,40)"        # ~16% black tint over Maya panel
_BG_FIELD        = "rgba(0,0,0,55)"
_BG_BTN          = "rgba(255,255,255,12)"  # subtle button raise
_BG_BTN_HOVER    = "rgba(255,255,255,24)"
_BG_PANEL_CARD   = "rgba(0,0,0,40)"        # plugin card body
_BG_PANEL_HOT    = "rgba(59,138,255,30)"   # selected card body
_FG_MAIN         = "#dcdcdc"
_FG_DIM          = "#9aa0a8"
_FG_FAINT        = "#6b7079"
_FG_WARN         = "#e0a262"
_FG_OK           = "#7bcf99"
_FG_ERR          = "#e06b6b"
_ACCENT          = "#3b8aff"
_ACCENT_HOVER    = "#4f96ff"
_SEP             = "rgba(255,255,255,20)"

# Status chip colours for the progress strip (one chip per mesh)
_CHIP_QUEUED   = "rgba(255,255,255,40)"
_CHIP_CURRENT  = _ACCENT
_CHIP_DONE     = "#5fa372"
_CHIP_FAILED   = "#c45656"
_CHIP_PENDING  = "rgba(255,255,255,40)"


class _StatusLabel(QtWidgets.QLabel):
    def set_ok(self, text):
        self.setText(text)
        self.setStyleSheet("color: {0}; font-size: 11px;".format(_FG_OK))

    def set_warn(self, text):
        self.setText(text)
        self.setStyleSheet("color: {0}; font-size: 11px;".format(_FG_WARN))

    def set_dim(self, text):
        self.setText(text)
        self.setStyleSheet("color: {0}; font-size: 11px;".format(_FG_DIM))

    def set_info(self, text):
        self.setText(text)
        self.setStyleSheet("color: {0}; font-size: 11px;".format(_FG_MAIN))


def _fmt_count(n):
    """Format integer with thousands separator (Py2/Py3 compatible)."""
    try:
        return u"{0:,}".format(int(n))
    except Exception:
        return u"{0}".format(n)


# ======================================================================
# Mesh-progress strip — one coloured chip per mesh in the batch
# ======================================================================

class _ProgressStrip(QtWidgets.QWidget):
    """
    Renders a horizontal row of N small rounded chips, each representing
    one mesh in the current batch.  Status comes from outside via
    set_states(list_of_strings) where each string is one of:
        'pending'  — unstarted / pure queue
        'queued'   — generating in queue (light blue)
        'current'  — currently being reviewed by the user (cyan)
        'done'     — replacement applied
        'failed'   — generation failed
    """

    def __init__(self, parent=None):
        super(_ProgressStrip, self).__init__(parent)
        self._states = []
        self.setFixedHeight(14)
        self._chip_h = 8

    # ------------------------------------------------------------------

    def set_states(self, states):
        self._states = list(states)
        self.update()

    def clear(self):
        self._states = []
        self.update()

    # ------------------------------------------------------------------

    def paintEvent(self, event):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        p.setPen(QtCore.Qt.NoPen)

        n = len(self._states)
        if n == 0:
            p.end(); return

        w = self.width()
        # 4 px gap between chips, chips fill available width
        gap = 4
        total_gap = gap * (n - 1)
        chip_w = max(6, int((w - total_gap) / float(n)))
        x = 0
        y = (self.height() - self._chip_h) // 2

        colours = {
            "pending": _CHIP_PENDING,
            "queued":  _ACCENT,
            "current": _CHIP_CURRENT,
            "done":    _CHIP_DONE,
            "failed":  _CHIP_FAILED,
        }
        for st in self._states:
            colour = colours.get(st, _CHIP_PENDING)
            p.setBrush(QtGui.QColor(colour))
            p.drawRoundedRect(x, y, chip_w, self._chip_h, 2, 2)
            x += chip_w + gap
        p.end()


class GeoPickerDock(MayaQWidgetDockableMixin, QtWidgets.QWidget):

    TOOL_NAME = "GeoPicker"

    def workspace_control_name(self):
        return self.TOOL_NAME + "WorkspaceControl"

    def show(self, dockable=True, area="right", floating=False,
             allowedArea=None, retain=True):
        """
        Dock via MayaQWidgetDockableMixin, then pin beside Channel Box.
        tabToControl runs only while the control is still floating (once).
        """
        if allowedArea is None:
            allowedArea = "right"
        control_name = self.workspace_control_name()

        if cmds.workspaceControl(control_name, exists=True):
            if self._workspace_has_panel(control_name):
                self._ensure_docked_to_channel_box(control_name)
                return
            try:
                cmds.deleteUI(control_name)
            except Exception:
                pass

        super(GeoPickerDock, self).show(
            dockable=True,
            area=area,
            floating=False,
            allowedArea=allowedArea,
            retain=retain,
        )

        if cmds.workspaceControl(control_name, exists=True):
            try:
                cmds.workspaceControl(
                    control_name,
                    edit=True,
                    label="GeoPicker",
                )
            except Exception:
                pass
            self._process_ui_events()
            self._ensure_docked_to_channel_box(control_name)
            self._process_ui_events()
            if self._is_floating(control_name):
                self._ensure_docked_to_channel_box(control_name)

    @staticmethod
    def _process_ui_events():
        try:
            from PySide2 import QtWidgets
            app = QtWidgets.QApplication.instance()
            if app:
                app.processEvents()
        except Exception:
            pass

    @staticmethod
    def _is_floating(control_name):
        try:
            return bool(cmds.workspaceControl(control_name, q=True, floating=True))
        except Exception:
            return True

    @staticmethod
    def _ensure_docked_to_channel_box(control_name):
        """
        Pin panel to the right column (Attribute Editor / Channel Box stack).
        Only runs placement while floating==True (avoids panel spam).
        """
        if not cmds.workspaceControl(control_name, exists=True):
            return

        if not GeoPickerDock._is_floating(control_name):
            try:
                cmds.workspaceControl(
                    control_name,
                    edit=True,
                    visible=True,
                    restore=True,
                )
            except Exception:
                pass
            return

        try:
            cmds.workspaceControl(
                control_name,
                edit=True,
                floating=False,
                visible=True,
                restore=True,
            )
        except Exception:
            pass

        # Same vertical stack as Channel Box in Maya 2020 (AE tab works reliably).
        for target in ("AttributeEditor", "ChannelBox"):
            if not cmds.workspaceControl(target, exists=True):
                continue
            try:
                cmds.workspaceControl(
                    control_name,
                    edit=True,
                    tabToControl=[target, -1],
                )
                if not GeoPickerDock._is_floating(control_name):
                    return
            except Exception:
                pass

        try:
            cmds.workspaceControl(
                control_name,
                edit=True,
                dockToMainWindow=["right", 1],
            )
        except Exception:
            pass

    def _workspace_has_panel(self, control_name):
        try:
            import maya.OpenMayaUI as omui
            from shiboken2 import wrapInstance
            from PySide2.QtWidgets import QWidget
            ptr = omui.MQtUtil.findControl(control_name)
            if not ptr:
                return False
            host = wrapInstance(int(ptr), QWidget)
            if not host:
                return False
            if host is self:
                return True
            for child in host.findChildren(QWidget):
                if child is self:
                    return True
        except Exception:
            pass
        return False

    def __init__(self, parent=None):
        super(GeoPickerDock, self).__init__(parent=parent)
        self.setObjectName(self.TOOL_NAME)
        self.setWindowTitle("GeoPicker")
        self.setMinimumWidth(420)
        # No custom background — let Maya's native palette show through so
        # the tool blends with the rest of the UI.  We only set the text
        # colour as a default.
        self.setStyleSheet("color: {0};".format(_FG_MAIN))

        self._plugins        = []
        self._batch_list     = []       # watcher's current scene mesh list (mutable)
        self._current_idx    = 0        # display position in _batch_list (not used for processing)
        self._lod_manager    = None
        self._watcher        = None
        self._preview_mgr    = None
        self._replace_mgr    = None
        self._suppress_watcher   = False  # suppress watcher callbacks during internal ops
        self._suppress_by_deferred = False  # deferred restore pending; block outer finally
        self._user_sel       = []        # last known user Maya selection (restored after ops)
        self._replaced_nodes = set()     # long_names of nodes created by Replace (ignored by watcher)

        # Shared work directory — created once, never deleted on close.
        # FBX files and cache_index.json persist here across Maya sessions.
        self._work_dir = os.path.join(tempfile.gettempdir(), "GeoPicker_work")
        if not os.path.isdir(self._work_dir):
            try:
                os.makedirs(self._work_dir)
            except Exception:
                pass

        # Persistent LOD cache (loaded from disk at startup)
        self._cache_mgr = CacheManager(self._work_dir)

        # Processing queue — set at generation time, never reordered by the watcher.
        # _gen_batch[_gen_batch_pos] is always the item currently being reviewed.
        # long_name entries are updated in-place after a replacement.
        self._gen_batch      = []       # [{"long_name": str, "short_name": str}, ...]
        self._gen_batch_pos  = 0        # current queue position

        # Non-blocking generation task queue ([(task, fn), ...]).
        # Populated in _on_generate; drained one item per evalDeferred tick.
        self._gen_task_queue  = []
        self._gen_cancelled   = False   # set True in closeEvent to abort chain

        # The Maya selection active when the user clicked "Generate".
        # Usually the top-level group (e.g. |TestGroup).  Used as the
        # Maya selection captured when the user clicked Generate.
        self._gen_sel         = []

        # Deferred auto-navigation target (-1 = none pending)
        self._pending_nav_pos = -1
        self._last_replace_node = None
        self._confirm_busy = False
        self._block_preview_click = False
        # After last-item replace finishes, ignore further panel preview clicks
        # (stray Qt Release / accidental click must not reload |_GeoPicker_Preview).
        self._queue_finished = False

        # Global simplification percentage (applied to all plugins)
        self._percentage     = 10.0

        # Debounce timer: auto-regenerate current item after slider settles
        self._regen_timer = QtCore.QTimer(self)
        self._regen_timer.setSingleShot(True)
        self._regen_timer.timeout.connect(self._regen_current_item)

        self._build_ui()
        self._load_plugins()
        self._start_watcher()
        self._init_managers()

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------

    def closeEvent(self, event):
        self._regen_timer.stop()
        # Abort any in-flight non-blocking generation chain
        self._gen_cancelled = True
        self._gen_task_queue = []
        # Stop selection watcher
        self._stop_watcher()
        # Clear preview reference
        if self._preview_mgr is not None:
            try:
                self._preview_mgr.clear()
            except Exception:
                pass
        # Call cleanup on every loaded plugin module
        for p in self._plugins:
            module = p.get("module")
            if module and hasattr(module, "cleanup"):
                try:
                    module.cleanup(self._work_dir)
                except Exception:
                    pass
        # Save cache index to disk so results persist across Maya sessions.
        try:
            self._cache_mgr.save()
        except Exception:
            pass
        # Remove intermediate files (OBJ, hipnc, temp scripts) but keep
        # FBX outputs and cache_index.json so the cache stays valid.
        try:
            if os.path.isdir(self._work_dir):
                keep_exts = {".fbx", ".json"}
                for fname in os.listdir(self._work_dir):
                    if os.path.splitext(fname)[1].lower() not in keep_exts:
                        try:
                            os.remove(os.path.join(self._work_dir, fname))
                        except Exception:
                            pass
        except Exception:
            pass
        super(GeoPickerDock, self).closeEvent(event)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 8)
        root.setSpacing(8)

        # ==============================================================
        # Header strip — rounded card containing model name, mesh stats,
        # Header: selection status + action buttons (生成 / 清理).
        # ==============================================================
        header_card = QtWidgets.QFrame()
        header_card.setObjectName("HeaderCard")
        header_card.setStyleSheet(
            "QFrame#HeaderCard {{ background: {bg}; border-radius: 6px;"
            " border: 1px solid {sep}; }}".format(bg=_BG_HEADER, sep=_SEP)
        )
        header_card.setFixedHeight(40)
        hdr = QtWidgets.QHBoxLayout(header_card)
        hdr.setContentsMargins(12, 4, 8, 4)
        hdr.setSpacing(8)

        self._model_label = QtWidgets.QLabel(u"未选择模型")
        self._model_label.setStyleSheet(
            "font-weight: 600; font-size: 12px; color: {0};".format(_FG_MAIN)
        )
        self._model_label.setMaximumWidth(180)
        hdr.addWidget(self._model_label)

        # combined "70,200 △ · 12 mesh" stats label
        self._stats_label = QtWidgets.QLabel(u"")
        self._stats_label.setStyleSheet(
            "color: {0}; font-size: 11px;".format(_FG_DIM)
        )
        hdr.addWidget(self._stats_label)

        hdr.addStretch()

        # Generate (cyan, primary)
        self._generate_btn = QtWidgets.QPushButton(u"生成")
        self._generate_btn.setEnabled(False)
        self._generate_btn.setFixedHeight(28)
        self._generate_btn.setFixedWidth(58)
        self._generate_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self._generate_btn.setStyleSheet(
            "QPushButton {{"
            "  background:{a}; color:white; border:none; border-radius:4px;"
            "  font-weight:600; font-size:11px;"
            "}}"
            "QPushButton:hover {{ background:{ah}; }}"
            "QPushButton:disabled {{ background:{bg}; color:{f}; }}".format(
                a=_ACCENT, ah=_ACCENT_HOVER, bg=_BG_BTN, f=_FG_FAINT
            )
        )
        self._generate_btn.clicked.connect(self._on_generate)
        hdr.addWidget(self._generate_btn)

        # 清理: cache + Originals group + plugin temps
        self._cleanup_btn = QtWidgets.QPushButton(u"清理")
        self._cleanup_btn.setFixedHeight(28)
        self._cleanup_btn.setFixedWidth(52)
        self._cleanup_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self._cleanup_btn.setToolTip(
            u"清除 FBX 缓存、_GeoPicker_Originals，以及插件产生的临时文件"
        )
        self._cleanup_btn.setStyleSheet(
            "QPushButton {{"
            "  background:{bg}; color:{fg}; border:1px solid {bd};"
            "  border-radius:4px; font-size:11px;"
            "}}"
            "QPushButton:hover {{ background:{bh}; }}".format(
                bg=_BG_BTN, bh=_BG_BTN_HOVER, fg=_FG_MAIN, bd=_SEP
            )
        )
        self._cleanup_btn.clicked.connect(self._on_cleanup)
        hdr.addWidget(self._cleanup_btn)

        root.addWidget(header_card)

        # ==============================================================
        # Ratio slider row
        # ==============================================================
        ratio_row = QtWidgets.QHBoxLayout()
        ratio_row.setContentsMargins(2, 0, 2, 0)
        ratio_row.setSpacing(8)

        ratio_lbl = QtWidgets.QLabel(u"简化比例")
        ratio_lbl.setStyleSheet("color: {0}; font-size: 11px;".format(_FG_DIM))
        ratio_row.addWidget(ratio_lbl)

        self._ratio_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self._ratio_slider.setRange(1, 100)
        self._ratio_slider.setValue(10)
        self._ratio_slider.setToolTip(u"设定简化百分比 (1–100%)，调整后自动重新生成当前模型")
        self._ratio_slider.setStyleSheet(
            "QSlider::groove:horizontal {{ height: 4px; background: {bg};"
            " border-radius: 2px; }}"
            "QSlider::handle:horizontal {{ width: 14px; height: 14px;"
            " margin: -5px 0; background: {a}; border-radius: 7px;"
            " border: none; }}"
            "QSlider::sub-page:horizontal {{ background: {a};"
            " border-radius: 2px; }}".format(bg=_BG_FIELD, a=_ACCENT)
        )
        self._ratio_slider.valueChanged.connect(self._on_ratio_changed)
        ratio_row.addWidget(self._ratio_slider, 1)

        self._ratio_label = QtWidgets.QLabel(u"10%")
        self._ratio_label.setStyleSheet(
            "color: {0}; font-size: 11px; font-weight: 600; min-width: 36px;".format(_FG_MAIN)
        )
        self._ratio_label.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        ratio_row.addWidget(self._ratio_label)

        root.addLayout(ratio_row)

        # ==============================================================
        # Mesh-progress strip — coloured chips, one per mesh
        # ==============================================================
        strip_row = QtWidgets.QHBoxLayout()
        strip_row.setContentsMargins(2, 0, 2, 0)
        strip_row.setSpacing(8)

        self._progress_strip = _ProgressStrip()
        strip_row.addWidget(self._progress_strip, 1)

        self._counter_label = QtWidgets.QLabel(u"")
        self._counter_label.setStyleSheet(
            "color: {0}; font-size: 10px; min-width: 36px;".format(_FG_DIM)
        )
        self._counter_label.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        strip_row.addWidget(self._counter_label)

        root.addLayout(strip_row)

        # ---- Hidden legacy widgets (still referenced by old code paths) ----
        # All of these are parented to `self` so they're not free-floating
        # top-level windows.  A QWidget without a parent that is later made
        # visible appears as its own popup — that was the source of the
        # rogue progress dialog the user reported.
        self._status_label = _StatusLabel(self)
        self._status_label.set_dim(u"请在 Maya 中选择模型")
        self._status_label.hide()

        # Header navigation buttons (still wired but hidden in the new UI).
        self._prev_btn = self._nav_button(u"◀")
        self._prev_btn.setParent(self)
        self._next_btn = self._nav_button(u"▶")
        self._next_btn.setParent(self)
        self._prev_btn.setEnabled(False)
        self._next_btn.setEnabled(False)
        self._prev_btn.clicked.connect(self._go_prev)
        self._next_btn.clicked.connect(self._go_next)
        self._prev_btn.hide()
        self._next_btn.hide()

        # ==============================================================
        # Plugin panel area
        # ==============================================================
        from ui.lod_view import LodView
        self._lod_view = LodView(self)
        self._lod_view.panel_clicked.connect(self._on_panel_clicked)
        self._lod_view.panel_confirmed.connect(self._on_panel_confirmed)
        root.addWidget(self._lod_view, 1)

        # ==============================================================
        # Footer
        # ==============================================================
        footer = QtWidgets.QHBoxLayout()
        footer.setContentsMargins(2, 2, 2, 0)
        footer.setSpacing(4)
        try:
            import geopicker as _gp_mod
            _build = getattr(_gp_mod, "BUILD_ID", "dev")
        except Exception:
            _build = "dev"
        ftr_left = QtWidgets.QLabel(u"GeoPicker " + _build)
        ftr_left.setStyleSheet("color: {0}; font-size: 10px;".format(_FG_FAINT))
        footer.addWidget(ftr_left)
        footer.addStretch()
        self._footer_src = QtWidgets.QLabel(u"")
        self._footer_src.setStyleSheet("color: {0}; font-size: 10px;".format(_FG_FAINT))
        footer.addWidget(self._footer_src)
        root.addLayout(footer)

    # ------------------------------------------------------------------
    # Plugin loading
    # ------------------------------------------------------------------

    def _load_plugins(self):
        plugin_dir = os.path.join(TOOL_ROOT, "plugins")
        try:
            from core.plugin_loader import load_plugins
            self._plugins = load_plugins(plugin_dir)
        except Exception as e:
            cmds.warning("[GeoPicker] Plugin loader error: {0}".format(e))
            self._plugins = []

        if self._plugins:
            self._lod_view.build_panels(self._plugins)
            self._status_label.set_dim(u"请在 Maya 中选择模型")
        else:
            self._status_label.set_warn(u"未找到插件，请检查 plugins/ 目录")

    # ------------------------------------------------------------------
    # Manager init
    # ------------------------------------------------------------------

    def _init_managers(self):
        try:
            from core.preview_manager import PreviewManager
            self._preview_mgr = PreviewManager()
        except Exception as e:
            cmds.warning("[GeoPicker] PreviewManager init error: {0}".format(e))

        try:
            from core.replace_manager import ReplaceManager
            self._replace_mgr = ReplaceManager(self._preview_mgr)
        except Exception as e:
            cmds.warning("[GeoPicker] ReplaceManager init error: {0}".format(e))

    # ------------------------------------------------------------------
    # Selection watcher
    # ------------------------------------------------------------------

    def _start_watcher(self):
        try:
            from core.selection_watcher import SelectionWatcher
            self._watcher = SelectionWatcher(self._on_selection_changed)
            self._watcher.start()
            self._watcher.refresh()
        except Exception as e:
            cmds.warning("[GeoPicker] SelectionWatcher error: {0}".format(e))

    def _stop_watcher(self):
        if self._watcher is not None:
            self._watcher.stop()
            self._watcher = None

    def _on_selection_changed(self, batch_list, msg):
        # Ignore callbacks that fire during preview clear / replace / navigation —
        # those operations manipulate Maya scene nodes and can trigger selection
        # changes that would incorrectly reset batch_list and current_idx.
        if self._suppress_watcher:
            return

        # Ignore selections that are entirely GeoPicker-replaced nodes (_new meshes).
        # The watcher already filters _GeoPickerPreview / _GeoPicker_ nodes;
        # this handles the permanently imported replacement meshes.
        if msg and batch_list and self._replaced_nodes:
            try:
                raw_sel = cmds.ls(selection=True, long=True) or []
                if raw_sel and all(n in self._replaced_nodes for n in raw_sel):
                    return
            except Exception:
                pass

        # Guard against "Internal C++ object already deleted" when the dock
        # is in the process of being closed but a deferred scriptJob fires.
        try:
            # Snapshot before overwrite — old/new compare needs the previous list.
            old_batch = list(self._batch_list or [])
            self._batch_list = batch_list

            # _current_idx tracks position in _batch_list for fallback display.
            # When _gen_batch is active, _gen_batch_pos is the authoritative
            # processing position — don't let the watcher touch it.
            if not self._gen_batch:
                old_nodes = set(b["long_name"] for b in old_batch)
                new_nodes = set(b["long_name"] for b in batch_list)
                if old_nodes != new_nodes:
                    self._current_idx = 0
                    self._gen_batch = []
                    self._gen_batch_pos = 0
                    self._queue_finished = False
                else:
                    if 0 <= self._current_idx < len(batch_list):
                        pass  # idx still valid
                    elif batch_list:
                        self._current_idx = 0
                # Clamp
                if batch_list:
                    self._current_idx = min(self._current_idx, len(batch_list) - 1)

            # Remember the live Maya selection — only for genuine user selections.
            # When msg="" the watcher returned the existing batch unchanged because
            # only GeoPicker-internal nodes (preview ref, originals group) are
            # selected; updating _user_sel in that case would overwrite the real
            # user selection (TestGroup) with an internal node path that will be
            # gone before deferred navigation runs.
            if batch_list and msg:
                self._user_sel = cmds.ls(selection=True, long=True) or []

            has_sel    = len(batch_list) > 0
            has_plugin = len(self._plugins) > 0

            self._generate_btn.setEnabled(has_sel and has_plugin)

            # msg 为空字符串时表示这是 GeoPicker 内部节点的选择（如预览引用），
            # 批次列表已被原样保留，无需更新状态栏避免覆盖现有提示
            if msg:
                if has_sel:
                    self._status_label.set_ok(msg)
                else:
                    self._status_label.set_dim(msg)

            # Auto-navigate: when exactly one mesh is selected and it exists
            # in the current processing queue, jump to that item's results.
            # Only applies when a queue is active and the selection was a
            # genuine user action (msg != "").
            # The actual navigation is deferred because _show_current_results()
            # temporarily imports FBX data (via load_fbx_mesh) which changes
            # Maya's selection and could cause re-entrant watcher callbacks.
            if msg and self._gen_batch and len(batch_list) == 1:
                selected_node = batch_list[0]["long_name"]
                for i, item in enumerate(self._gen_batch):
                    if item["long_name"] == selected_node:
                        if i != self._gen_batch_pos:
                            self._pending_nav_pos = i
                            cmds.evalDeferred(self._do_deferred_nav)
                        break

            # When not actively generating, show cached LOD results for the
            # current selection.  load_fbx temporarily imports Maya nodes, so
            # we suppress the watcher and schedule a deferred selection restore
            # (same pattern as _advance_queue) to keep the user's selection intact.
            if msg and batch_list and not self._gen_batch:
                self._suppress_watcher = True
                self._suppress_by_deferred = True
                try:
                    self._show_from_cache()
                except Exception:
                    self._suppress_by_deferred = False
                    self._suppress_watcher = False
                else:
                    cmds.evalDeferred(
                        self._deferred_restore_and_release, lowestPriority=True
                    )

            self._refresh_header()
        except RuntimeError:
            # Widget was deleted while this deferred callback was queued.
            pass

    # ------------------------------------------------------------------
    # Ratio slider
    # ------------------------------------------------------------------

    def _on_ratio_changed(self, value):
        """Update global percentage and auto-regenerate current item after debounce."""
        self._percentage = float(value)
        try:
            self._ratio_label.setText(u"{0}%".format(value))
        except RuntimeError:
            return
        # Only trigger regen if there are existing results to refresh
        if self._lod_manager is not None and self._batch_list:
            self._regen_timer.start(800)

    def _regen_current_item(self):
        """Re-generate all plugin panels for the current queue item with the new percentage."""
        if self._lod_manager is None or not self._gen_batch:
            return
        if self._gen_batch_pos >= len(self._gen_batch):
            return
        main_batch = self._lod_manager.batch
        if not main_batch:
            return

        # Don't snapshot/restore the selection here — load_fbx_mesh and the
        # plugin generators preserve it on their own.
        self._stop_watcher()

        current_item = self._gen_batch[self._gen_batch_pos]
        target_name = current_item["long_name"]  # used to match main_batch entry by name
        work_dir = self._lod_manager._work_dir
        n_plugins = len(self._plugins)

        try:
            self._lod_view.reset_all()
        except Exception:
            pass
        try:
            self._generate_btn.setEnabled(False)
            self._status_label.set_info(u"重新生成… (0/{0})".format(n_plugins))
        except RuntimeError:
            pass

        from core.lod_manager import LodManager

        _done = [0]

        def on_task(task):
            _done[0] += 1
            pct = int(100.0 * _done[0] / n_plugins) if n_plugins else 100
            try:
                self._status_label.set_info(
                    u"重新生成… ({0}/{1})".format(_done[0], n_plugins)
                )
            except RuntimeError:
                pass
            panel = self._lod_view.get_panel(task.plugin_id)
            if panel:
                panel.set_status(task.status)
                if task.status == "done" and task.fbx_path:
                    panel.load_fbx(task.fbx_path)
                elif task.status == "failed":
                    panel.set_error(task.error or u"失败")
            try:
                QtWidgets.QApplication.processEvents()
            except Exception:
                pass

        options = {"percentage": self._percentage}
        mini_mgr = LodManager(work_dir, task_done_cb=on_task, all_done_cb=None)
        mini_mgr.build([current_item], self._plugins, options=options)

        try:
            mini_mgr.run()
        finally:
            # Copy task results back into the matching main_batch entry.
            # Match by source_node name rather than by index because _batch_list
            # and main_batch may have diverged in ordering after a replace+watcher cycle.
            mini_batch = mini_mgr.batch
            if mini_batch:
                main_idx = None
                for i, e in enumerate(main_batch):
                    if e.get("source_node") == target_name:
                        main_idx = i
                        break
                if main_idx is not None:
                    main_batch[main_idx]["tasks"] = mini_batch[0]["tasks"]

            # Selection is preserved by load_fbx_mesh / replace_manager;
            # nothing to do here.
            self._start_watcher()

        n_failed = sum(1 for t in mini_mgr.all_tasks if t.status == "failed")
        try:
            self._generate_btn.setEnabled(bool(self._batch_list and self._plugins))
            if n_failed:
                self._status_label.set_warn(u"重新生成完成，{0} 个失败".format(n_failed))
            else:
                self._status_label.set_ok(u"重新生成完成")
        except RuntimeError:
            pass

    # ------------------------------------------------------------------
    # Header navigation
    # ------------------------------------------------------------------

    def _refresh_header(self):
        # Decide which list / position to use as the authoritative source.
        if self._gen_batch:
            batch = self._gen_batch
            pos   = min(self._gen_batch_pos, len(batch) - 1) if batch else 0
        else:
            batch = self._batch_list
            pos   = min(self._current_idx, len(batch) - 1) if batch else 0

        n = len(batch)

        # ---- Model name + stats ----
        if n == 0:
            self._model_label.setText(u"未选择模型")
            self._stats_label.setText(u"")
            self._counter_label.setText(u"")
            self._footer_src.setText(u"")
            self._progress_strip.clear()
            self._prev_btn.setEnabled(False)
            self._next_btn.setEnabled(False)
            return

        item = batch[pos]
        name = item["short_name"]
        if len(name) > 22:
            name = name[:20] + u"…"
        self._model_label.setText(name)

        total_faces = self._batch_face_total()
        if total_faces > 0:
            stats = u"{0} △ · {1} mesh".format(_fmt_count(total_faces), n)
        else:
            stats = u"{0} mesh".format(n)
        self._stats_label.setText(stats)
        if total_faces > 0:
            self._footer_src.setText(u"src: {0} △".format(_fmt_count(total_faces)))
        else:
            self._footer_src.setText(u"")

        self._counter_label.setText(u"{0}/{1}".format(pos + 1, n))

        # ---- Progress strip states ----
        states = []
        for i in range(n):
            if self._gen_batch:
                # During / after generation, look up the task results.
                node_name = batch[i]["long_name"]
                st = self._chip_state_for(node_name)
                # Mark the currently-reviewed mesh in cyan
                if i == pos and st in ("done", "queued", "pending"):
                    st = "current"
                states.append(st)
            else:
                states.append("current" if i == pos else "pending")
        self._progress_strip.set_states(states)

        self._prev_btn.setEnabled(pos > 0)
        self._next_btn.setEnabled(pos < n - 1)

    def _batch_face_total(self):
        """Sum face counts across the active batch (uses Maya polyEvaluate).

        Returns 0 if the count cannot be determined.  Cached on each call
        because polyEvaluate is fast.
        """
        batch = self._gen_batch or self._batch_list
        if not batch:
            return 0
        total = 0
        try:
            for item in batch:
                node = item.get("long_name")
                if not node or not cmds.objExists(node):
                    continue
                try:
                    fc = cmds.polyEvaluate(node, face=True)
                    if isinstance(fc, int):
                        total += fc
                except Exception:
                    continue
        except Exception:
            return 0
        return total

    def _chip_state_for(self, node_name):
        """Map a queue node to a progress-strip chip state."""
        if self._lod_manager is None:
            return "pending"
        # Find the matching entry in lod_manager batch
        entry = None
        for e in self._lod_manager.batch:
            if e.get("source_node") == node_name:
                entry = e
                break
        if entry is None:
            return "pending"
        statuses = [t.status for t in entry.get("tasks", {}).values()]
        if not statuses:
            return "pending"
        if any(s == "failed" for s in statuses):
            return "failed"
        if all(s == "done" for s in statuses):
            return "done"
        if any(s == "running" for s in statuses):
            return "queued"
        if all(s == "queued" for s in statuses):
            return "pending"
        return "queued"

    def _go_prev(self):
        target_pos = (self._gen_batch_pos - 1) if self._gen_batch else (self._current_idx - 1)
        if target_pos < 0:
            return
        self._suppress_watcher = True
        try:
            self._clear_preview_and_selection()
            if self._gen_batch:
                self._gen_batch_pos = target_pos
            else:
                self._current_idx = target_pos
            self._refresh_header()
            self._show_current_results()
        finally:
            self._suppress_watcher = False

    def _go_next(self):
        if self._gen_batch:
            if self._gen_batch_pos >= len(self._gen_batch) - 1:
                return
            target_pos = self._gen_batch_pos + 1
        else:
            if self._current_idx >= len(self._batch_list) - 1:
                return
            target_pos = self._current_idx + 1
        self._suppress_watcher = True
        try:
            self._clear_preview_and_selection()
            if self._gen_batch:
                self._gen_batch_pos = target_pos
            else:
                self._current_idx = target_pos
            self._refresh_header()
            self._show_current_results()
        finally:
            self._suppress_watcher = False

    def _clear_preview_and_selection(self):
        """Hide preview for queue navigation; restore source visibility."""
        _prev = self._suppress_watcher
        self._suppress_watcher = True
        try:
            if self._preview_mgr is not None:
                try:
                    self._preview_mgr.hide()
                except Exception:
                    pass
            self._lod_view.set_panel_selected(None)
        finally:
            self._suppress_watcher = _prev  # restore, not unconditionally False

    def _collect_replaced_nodes_for_batch(self):
        """Gather all *_new nodes belonging to the active processing queue."""
        nodes = []
        seen = set()

        def _add(n):
            if not n or n in seen:
                return
            if not cmds.objExists(n):
                return
            seen.add(n)
            nodes.append(n)

        if self._last_replace_node:
            _add(self._last_replace_node)

        for entry in self._gen_batch or []:
            ln = entry.get("long_name") or ""
            short = entry.get("short_name") or ""
            if ln.endswith("_new"):
                _add(ln)
                continue
            if short:
                base = short.split(":")[-1]
                if not base.endswith("_new"):
                    base = base + "_new"
                parent = "|".join(ln.split("|")[:-1]) if "|" in ln else ""
                if parent:
                    _add(parent + "|" + base)
                for hit in cmds.ls("*{0}".format(base), long=True) or []:
                    if hit.split("|")[-1] == base:
                        _add(hit)

        return nodes

    def _finish_batch_queue(self):
        """
        Last queue item replaced: delete preview entirely and show *_new mesh.
        """
        _prev = self._suppress_watcher
        self._suppress_watcher = True
        try:
            if self._preview_mgr is not None:
                try:
                    self._preview_mgr.purge_preview_slot()
                except Exception:
                    pass
            self._lod_view.set_panel_selected(None)
            nodes = self._collect_replaced_nodes_for_batch()
            for n in nodes:
                try:
                    from core.replace_manager import ReplaceManager
                    ReplaceManager._ensure_node_visible(n)
                except Exception:
                    pass
            if nodes:
                pick = self._last_replace_node
                if not pick or not cmds.objExists(pick):
                    pick = nodes[-1]
                try:
                    cmds.select(pick, replace=True, noExpand=True)
                except Exception:
                    pass
            self._last_replace_node = None
            self._queue_finished = True
        finally:
            self._suppress_watcher = _prev

    def _show_current_results(self):
        """Refresh plugin panels to show results for the current queue item.

        Uses _gen_batch[_gen_batch_pos] as the current item and matches the
        lod_manager.batch entry by source_node name.
        When no active generation queue exists, falls back to cache display.
        """
        if not self._lod_manager or not self._gen_batch:
            self._show_from_cache()
            return
        if self._gen_batch_pos >= len(self._gen_batch):
            return
        target = self._gen_batch[self._gen_batch_pos]["long_name"]
        entry = None
        for e in self._lod_manager.batch:
            if e.get("source_node") == target:
                entry = e
                break
        if entry is None:
            return
        for pid, task in entry["tasks"].items():
            panel = self._lod_view.get_panel(pid)
            if panel is None:
                continue
            panel.set_status(task.status)
            if task.status == "done" and task.fbx_path:
                panel.load_fbx(task.fbx_path)
            elif task.status == "failed":
                panel.set_error(task.error or u"未知错误")

    # ------------------------------------------------------------------
    # Generation
    # ------------------------------------------------------------------

    def _on_generate(self):
        if not self._batch_list or not self._plugins:
            return

        # Capture current selection, but exclude GeoPicker internal nodes
        # (preview references, Originals group) that may be selected after a
        # panel click.  Fall back to _user_sel when the raw snapshot is empty
        # after filtering.
        raw_sel   = cmds.ls(selection=True, long=True) or []
        saved_sel = [n for n in raw_sel
                     if "_GeoPickerPreview" not in n
                     and "_GeoPicker_" not in n]
        if not saved_sel:
            saved_sel = [n for n in self._user_sel
                         if "_GeoPickerPreview" not in n
                         and "_GeoPicker_" not in n]

        # Pause the watcher for the entire duration of generation.
        self._stop_watcher()

        from core.lod_manager import LodManager
        self._lod_manager = LodManager(
            self._work_dir,
            task_done_cb = self._on_task_done,
            all_done_cb  = self._on_all_done,
        )
        options = {"percentage": self._percentage}
        self._lod_manager.build(self._batch_list, self._plugins, options=options)

        # Freeze the processing queue at generation time in DAG order.
        # This list is never reordered by the watcher; only long_name is
        # patched in-place after a replacement.
        self._gen_batch     = [dict(b) for b in self._batch_list]
        self._gen_batch_pos = 0
        self._queue_finished = False

        # Reset UI
        self._lod_view.reset_all()
        self._generate_btn.setEnabled(False)
        self._status_label.set_info(
            u"正在生成… (0/{0})".format(self._lod_manager.total_count)
        )
        self._refresh_header()

        self._gen_sel = saved_sel

        # Non-blocking: drain the task queue one item per evalDeferred tick so
        # the UI stays responsive and the user can interact with completed panels
        # while remaining tasks are still running.
        self._gen_cancelled  = False
        self._gen_saved_sel  = saved_sel
        self._gen_task_queue = list(self._lod_manager._queue)
        cmds.evalDeferred(self._run_next_gen_task)

    def _run_next_gen_task(self):
        """Deferred: run one generation task, update UI, schedule the next.

        Called via cmds.evalDeferred so the Maya event loop (and Qt repaint)
        gets a tick between tasks — the UI stays responsive and the user can
        single-click a completed panel while others are still generating.
        """
        if self._gen_cancelled or not self._gen_task_queue:
            # Queue empty or dock closed — finish up.
            if not self._gen_cancelled:
                self._on_all_done()
            # Selection is preserved by load_fbx_mesh / managers themselves.
            self._start_watcher()
            return

        task, fn = self._gen_task_queue.pop(0)
        task.run(fn)
        self._on_task_done(task)

        # Schedule the next task in the next event-loop tick.
        cmds.evalDeferred(self._run_next_gen_task)

    def _on_task_done(self, task):
        """Called after each task; update progress and panels."""
        if self._lod_manager is None:
            return

        done = self._lod_manager.done_count
        total = self._lod_manager.total_count
        try:
            self._status_label.set_info(
                u"正在生成… ({0}/{1})".format(done, total)
            )
        except RuntimeError:
            return

        # Persist result in the cache so it survives this generation session.
        if task.status == "done" and task.fbx_path:
            self._cache_mgr.set(task.source_node, task.plugin_id, task.fbx_path)

        # Update panels immediately when the completed task belongs to the
        # currently displayed queue item.  Tasks for non-current items are
        # stored in lod_manager.batch and loaded by _show_current_results()
        # when the user navigates to that item.
        if self._gen_batch and self._gen_batch_pos < len(self._gen_batch):
            current_node = self._gen_batch[self._gen_batch_pos]["long_name"]
            if task.source_node == current_node:
                self._lod_view.on_task_done(task)

        # Update the chip strip so artists can watch progress per-mesh.
        try:
            self._refresh_header()
        except Exception:
            pass

    def _on_all_done(self):
        total  = self._lod_manager.total_count if self._lod_manager else 0
        failed = sum(
            1 for t in (self._lod_manager.all_tasks if self._lod_manager else [])
            if t.status == "failed"
        )
        # Persist cache to disk so results survive Maya restarts.
        try:
            self._cache_mgr.save()
        except Exception:
            pass
        # Keep _gen_batch so the artist can review/replace and auto-advance
        # through the batch after generation finishes (Release 1 workflow).
        try:
            n = self._cache_mgr.node_count()
            if failed:
                self._status_label.set_warn(
                    u"完成，{0} 个任务失败（缓存 {1} 个模型）".format(failed, n)
                )
            else:
                self._status_label.set_ok(
                    u"全部完成，共 {0} 个结果（缓存 {1} 个模型）".format(total, n)
                )
            self._generate_btn.setEnabled(bool(self._batch_list and self._plugins))
            self._refresh_header()
        except RuntimeError:
            pass

    # ------------------------------------------------------------------
    # Panel events
    # ------------------------------------------------------------------

    def _flush_pending_queue_nav(self):
        """Apply deferred queue jump before preview so FBX matches selection."""
        if self._pending_nav_pos >= 0:
            self._do_deferred_nav()

    def _on_panel_clicked(self, plugin_id):
        """Single click: load FBX preview into Maya main viewport (cyan, non-selectable)."""
        if self._block_preview_click or self._confirm_busy or self._queue_finished:
            try:
                # Unhighlight only — do not clear Maya selection (finish may
                # have selected the final *_new mesh).
                self._lod_view.clear_panel_highlight()
            except Exception:
                pass
            return
        self._flush_pending_queue_nav()
        if self._preview_mgr is None:
            cmds.warning(u"[GeoPicker] PreviewManager 未初始化")
            return

        fbx_path    = self._fbx_for_current(plugin_id)
        source_node = self._source_node_for_current()

        if fbx_path is None:
            self._status_label.set_warn(u"该插件尚无生成结果")
            return

        if source_node is None:
            self._status_label.set_warn(u"找不到原始节点")
            return

        self._status_label.set_info(u"预览: {0}".format(plugin_id))

        # Suppress watcher during reference load; preview manager selects
        # |_GeoPicker_Preview when done so wireframe is visible in the viewport.
        self._suppress_watcher = True
        try:
            self._preview_mgr.preview(fbx_path, source_node)
        except Exception as e:
            import traceback
            cmds.warning(u"[GeoPicker] 预览错误: {0}".format(e))
            cmds.warning(traceback.format_exc())
            self._status_label.set_warn(u"预览失败: {0}".format(e))
        finally:
            self._suppress_watcher = False

    def _queue_length(self):
        if self._gen_batch:
            return len(self._gen_batch)
        if self._batch_list:
            return len(self._batch_list)
        return 0

    def _queue_position(self):
        if self._gen_batch:
            return self._gen_batch_pos
        return self._current_idx

    def _is_last_queue_item(self):
        n = self._queue_length()
        if n <= 0:
            return True
        return self._queue_position() >= n - 1

    def _on_panel_confirmed(self, plugin_id):
        """Double click: replace original mesh with chosen LOD, advance queue."""
        if self._confirm_busy or self._queue_finished:
            return
        if self._replace_mgr is None:
            cmds.warning(u"[GeoPicker] ReplaceManager 未初始化")
            return

        fbx_path    = self._fbx_for_current(plugin_id)
        source_node = self._source_node_for_current()

        if fbx_path is None:
            self._status_label.set_warn(u"该插件尚无生成结果")
            return
        if source_node is None:
            self._status_label.set_warn(u"找不到原始节点")
            return

        short = source_node.split("|")[-1]
        # Only skip replace when THIS session already replaced that node.
        # Do NOT key off the "_new" name alone — artists' originals may
        # already end with "_new", and those must still go through replace().
        already_replaced = (
            source_node in self._replaced_nodes
            or any(
                source_node == n or source_node.endswith("|" + n.split("|")[-1])
                for n in self._replaced_nodes
            )
        )
        if already_replaced:
            self._last_replace_node = source_node
            self._block_preview_click = True
            self._suppress_watcher = True
            try:
                if self._preview_mgr is not None:
                    self._preview_mgr.purge_preview_slot()
                if self._is_last_queue_item():
                    self._finish_batch_queue()
                    self._status_label.set_ok(u"所有模型已处理完毕")
                else:
                    self._advance_queue()
            finally:
                self._block_preview_click = False
                if not self._suppress_by_deferred:
                    self._suppress_watcher = False
            return

        self._confirm_busy = True
        self._block_preview_click = True
        self._suppress_watcher = True
        is_last = self._is_last_queue_item()
        hold_busy_for_deferred = False
        try:
            self._status_label.set_info(u"替换中: {0}…".format(short))
            try:
                new_node = self._replace_mgr.replace(fbx_path, source_node)
            except Exception as e:
                cmds.warning(u"[GeoPicker] 替换错误: {0}".format(e))
                self._status_label.set_warn(u"替换失败: {0}".format(e))
                return

            if not new_node:
                self._status_label.set_warn(u"替换失败，请检查 Script Editor")
                return

            self._last_replace_node = new_node
            if self._preview_mgr is not None:
                self._preview_mgr.purge_preview_slot()

            # Keep the replaced mesh selected so the viewport shows wireframe
            # (preview cyan is gone; without selection it looks like "no change").
            try:
                if cmds.objExists(new_node):
                    from core.replace_manager import ReplaceManager
                    ReplaceManager._ensure_node_visible(new_node)
                    cmds.select(new_node, replace=True, noExpand=True)
            except Exception:
                pass

            face_info = u""
            try:
                shapes = cmds.listRelatives(
                    new_node, shapes=True, type="mesh", fullPath=True
                ) or []
                fc = 0
                for s in shapes:
                    fc += int(cmds.polyEvaluate(s, face=True) or 0)
                if fc:
                    face_info = u" ({0} 面)".format(fc)
            except Exception:
                pass

            self._status_label.set_ok(
                u"已替换为 {0}{1}".format(new_node.split("|")[-1], face_info)
            )

            self._replaced_nodes.add(new_node)

            if self._gen_batch and self._gen_batch_pos < len(self._gen_batch):
                self._gen_batch[self._gen_batch_pos]["long_name"]  = new_node
                self._gen_batch[self._gen_batch_pos]["short_name"] = new_node.split("|")[-1]
            if self._lod_manager:
                for entry in self._lod_manager.batch:
                    if entry.get("source_node") == source_node:
                        entry["source_node"] = new_node
                        break

            if is_last:
                # Lock immediately so stray dblclick/click cannot re-enter before
                # deferred finish runs.
                self._queue_finished = True
                hold_busy_for_deferred = True

                def _deferred_last_finish():
                    try:
                        self._finish_batch_queue()
                        self._status_label.set_ok(u"所有模型已处理完毕")
                    finally:
                        self._confirm_busy = False
                        self._block_preview_click = False
                        self._deferred_restore_and_release()

                self._suppress_by_deferred = True
                cmds.evalDeferred(_deferred_last_finish, lowestPriority=True)
            else:
                self._advance_queue()
                self._block_preview_click = False
                # Advance refreshes panels; re-select replaced mesh for wireframe.
                try:
                    if new_node and cmds.objExists(new_node):
                        cmds.select(new_node, replace=True, noExpand=True)
                except Exception:
                    pass

        finally:
            if not hold_busy_for_deferred:
                self._confirm_busy = False
            if self._suppress_watcher and not self._suppress_by_deferred:
                self._suppress_watcher = False
            if not self._suppress_by_deferred:
                self._block_preview_click = False

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _fbx_for_current(self, plugin_id):
        """
        Return the FBX path for the given plugin_id and current queue item,
        or None if no result is available yet.

        Uses _gen_batch[_gen_batch_pos] as the authoritative current item so
        that the FBX lookup is never confused by the watcher rebuilding
        _batch_list in a different order after each replacement.
        When no active generation queue, falls back to the disk cache.
        """
        node = self._source_node_for_current()
        if node is None:
            return None
        if self._lod_manager is None or not self._gen_batch:
            return self._cache_mgr.resolve_fbx(node, plugin_id)
        if self._gen_batch_pos >= len(self._gen_batch):
            return None
        target = self._gen_batch[self._gen_batch_pos]["long_name"]
        entry = None
        batch = self._lod_manager.batch
        if self._gen_batch_pos < len(batch):
            entry = batch[self._gen_batch_pos]
            if entry.get("source_node") != target:
                entry = None
        if entry is None:
            for e in batch:
                if e.get("source_node") == target:
                    entry = e
                    break
        if entry is None:
            return self._cache_mgr.resolve_fbx(node, plugin_id)
        task = entry["tasks"].get(plugin_id)
        if task is None or task.status != "done":
            return self._cache_mgr.resolve_fbx(node, plugin_id)
        if task.fbx_path and os.path.isfile(task.fbx_path):
            return task.fbx_path
        return self._cache_mgr.resolve_fbx(node, plugin_id)

    def _source_node_for_current(self):
        """Return the long_name of the current queue item's source node."""
        if self._gen_batch and self._gen_batch_pos < len(self._gen_batch):
            return self._gen_batch[self._gen_batch_pos].get("long_name")
        # Fallback to watcher's batch_list when no active generation queue
        if self._batch_list and 0 <= self._current_idx < len(self._batch_list):
            return self._batch_list[self._current_idx].get("long_name")
        return None

    def _do_deferred_nav(self):
        """Deferred: navigate to the pending queue position.

        Called via evalDeferred from _on_selection_changed so that the
        navigation (which temporarily imports FBX via load_fbx_mesh) happens
        after the current watcher callback finishes — avoiding re-entrant
        Maya selection changes.
        """
        pos = self._pending_nav_pos
        self._pending_nav_pos = -1
        if pos < 0 or not self._gen_batch or pos >= len(self._gen_batch):
            return
        self._suppress_watcher = True
        try:
            self._clear_preview_and_selection()
            self._gen_batch_pos = pos
            self._show_current_results()
            self._refresh_header()
        except RuntimeError:
            pass
        finally:
            self._suppress_watcher = False

    def _deferred_restore_and_release(self):
        """Low-priority deferred callback: release suppress after queue advance."""
        self._suppress_by_deferred = False
        self._suppress_watcher = False

    def _advance_queue(self):
        """Move to the next queue item, or signal completion when finished."""
        if self._gen_batch:
            next_pos = self._gen_batch_pos + 1
            if next_pos < len(self._gen_batch):
                self._suppress_watcher = True
                try:
                    # Unhighlight cards only — do not clear Maya selection.
                    # After replace we want the new *_new mesh to stay selected
                    # so the viewport keeps showing wireframe.
                    self._lod_view.clear_panel_highlight()
                    self._gen_batch_pos = next_pos
                    self._refresh_header()
                    self._show_current_results()
                finally:
                    self._suppress_by_deferred = True
                    cmds.evalDeferred(
                        self._deferred_restore_and_release,
                        lowestPriority=True,
                    )
                self._status_label.set_info(
                    u"请选择 {0} 的简化版本".format(
                        self._gen_batch[next_pos]["short_name"]
                    )
                )
                return
        elif self._batch_list:
            next_idx = self._current_idx + 1
            if next_idx < len(self._batch_list):
                self._suppress_watcher = True
                try:
                    # Unhighlight cards only — keep Maya selection for feedback.
                    self._lod_view.clear_panel_highlight()
                    self._current_idx = next_idx
                    self._refresh_header()
                    self._show_from_cache()
                finally:
                    self._suppress_by_deferred = True
                    cmds.evalDeferred(
                        self._deferred_restore_and_release,
                        lowestPriority=True,
                    )
                self._status_label.set_info(
                    u"请选择 {0} 的简化版本".format(
                        self._batch_list[next_idx]["short_name"]
                    )
                )
                return

        if not self._confirm_busy:
            self._finish_batch_queue()
            self._suppress_by_deferred = True
            cmds.evalDeferred(
                self._deferred_restore_and_release, lowestPriority=True
            )
            self._status_label.set_ok(u"所有模型已处理完毕")

    def _show_from_cache(self):
        """Display cached LOD results for the current batch_list item.

        Preserves the panel highlight across redraws (clear_selection=False)
        so a watcher-triggered cache redraw never silently deselects the
        panel the user just clicked.
        """
        if not self._batch_list or not self._plugins:
            self._lod_view.reset_all(clear_selection=False)
            return
        idx = min(self._current_idx, len(self._batch_list) - 1)
        item = self._batch_list[idx]
        node = item["long_name"]
        self._lod_view.reset_all(clear_selection=False)
        any_cached = False
        for p in self._plugins:
            pid = p["meta"]["id"]
            fbx_path = self._cache_mgr.get(node, pid)
            panel = self._lod_view.get_panel(pid)
            if panel is None:
                continue
            if fbx_path:
                panel.set_status("done")
                panel.load_fbx(fbx_path)
                any_cached = True
        try:
            if any_cached:
                self._status_label.set_ok(u"已选择: {0}".format(item["short_name"]))
            else:
                self._status_label.set_dim(u"未找到缓存，请先点击生成")
        except RuntimeError:
            pass

    def _on_cleanup(self):
        """
        Full cleanup:
          - unload preview slot
          - delete |_GeoPicker_Originals (and children)
          - clear FBX disk cache + plugin temp files in work_dir
          - reset panels / queue UI state
        Does not delete permanent *_new replacement meshes.
        """
        _prev = self._suppress_watcher
        self._suppress_watcher = True
        try:
            # Preview reference / DAG
            if self._preview_mgr is not None:
                try:
                    self._preview_mgr.clear()
                except Exception:
                    pass

            # Hidden originals group from replace
            for name in ("|_GeoPicker_Originals", "_GeoPicker_Originals"):
                if not cmds.objExists(name):
                    continue
                try:
                    cmds.delete(name)
                except Exception as e:
                    cmds.warning(
                        u"[GeoPicker] 清理 Originals 失败: {0}".format(e)
                    )

            # Disk cache index + cached FBX paths
            try:
                self._cache_mgr.clear()
            except Exception:
                pass

            # Per-plugin cleanup hooks (polyreduce / houdini temps)
            for p in self._plugins:
                module = p.get("module")
                if module and hasattr(module, "cleanup"):
                    try:
                        module.cleanup(self._work_dir)
                    except Exception:
                        pass

            # Sweep entire work_dir (FBX, OBJ, MTL, py, json, …)
            try:
                if os.path.isdir(self._work_dir):
                    for fname in os.listdir(self._work_dir):
                        fpath = os.path.join(self._work_dir, fname)
                        if not os.path.isfile(fpath):
                            continue
                        try:
                            os.remove(fpath)
                        except Exception:
                            pass
            except Exception:
                pass

            # Reset queue / UI so we don't point at deleted cache
            self._gen_batch = []
            self._gen_batch_pos = 0
            self._queue_finished = False
            self._last_replace_node = None
            self._replaced_nodes = set()
            self._gen_cancelled = True
            self._gen_task_queue = []
            self._lod_view.reset_all()
            try:
                self._progress_strip.clear()
            except Exception:
                pass
            try:
                self._status_label.set_dim(u"已清理（缓存 / Originals / 临时文件）")
            except RuntimeError:
                pass
        finally:
            self._suppress_watcher = _prev

    @staticmethod
    def _nav_button(text):
        btn = QtWidgets.QPushButton(text)
        btn.setFixedSize(26, 22)
        btn.setStyleSheet(
            "QPushButton {{ background: {bg}; color: {fg}; border: 1px solid {sep};"
            " border-radius: 3px; font-size: 12px; }}"
            "QPushButton:hover {{ background: {bh}; }}"
            "QPushButton:disabled {{ color: {ff}; border-color: {sep}; }}".format(
                bg=_BG_BTN, bh=_BG_BTN_HOVER, fg=_FG_MAIN,
                ff=_FG_FAINT, sep=_SEP
            )
        )
        return btn
