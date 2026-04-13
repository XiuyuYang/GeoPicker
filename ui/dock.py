# -*- coding: utf-8 -*-
"""
GeoPicker - Main Dock Panel
============================
workspaceControl docked to the Channel Box area.
Milestone B: selection watcher + generation queue + plugin panels.
"""

import os
import shutil
import sys
import tempfile

import maya.cmds as cmds
from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
from PySide2 import QtWidgets, QtCore, QtGui

# Decode __file__ using the filesystem encoding so Chinese paths work on Windows
_dock_file = __file__
if isinstance(_dock_file, bytes):
    _dock_file = _dock_file.decode(sys.getfilesystemencoding() or "mbcs")
TOOL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(_dock_file)))

# ---- Colour palette ----
_BG_DARK         = "#2b2b2b"
_BG_PANEL        = "#3a3a3a"
_FG_MAIN         = "#dddddd"
_FG_DIM          = "#888888"
_FG_WARN         = "#e09050"
_FG_OK           = "#80c080"
_ACCENT          = "#4a90d9"
_BTN_GREEN       = "#4a7c4e"
_BTN_GREEN_HOVER = "#5a9c5e"
_SEP             = "#444444"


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


class GeoPickerDock(MayaQWidgetDockableMixin, QtWidgets.QWidget):

    TOOL_NAME = "GeoPicker"

    def __init__(self, parent=None):
        super(GeoPickerDock, self).__init__(parent=parent)
        self.setObjectName(self.TOOL_NAME)
        self.setWindowTitle("GeoPicker")
        self.setMinimumWidth(300)
        self.setStyleSheet(
            "background: {0}; color: {1};".format(_BG_DARK, _FG_MAIN)
        )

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
        # preferred restore target so that _restore_user_sel() always
        # ends up back at the group even after individual meshes are
        # replaced and moved to _GeoPicker_Originals.
        self._gen_sel         = []

        # Deferred auto-navigation target (-1 = none pending)
        self._pending_nav_pos = -1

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
                    work_dir = None
                    if self._lod_manager and hasattr(
                            self._lod_manager, "_work_dir"):
                        work_dir = self._lod_manager._work_dir
                    if work_dir:
                        module.cleanup(work_dir)
                except Exception:
                    pass
        # Full cleanup of the work directory (FBX, OBJ, temp scripts, etc.)
        try:
            work_dir = None
            if self._lod_manager and hasattr(self._lod_manager, "_work_dir"):
                work_dir = self._lod_manager._work_dir
            if work_dir and os.path.isdir(work_dir):
                shutil.rmtree(work_dir, ignore_errors=True)
        except Exception:
            pass
        super(GeoPickerDock, self).closeEvent(event)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(5)

        # ---- Header ----
        hdr = QtWidgets.QHBoxLayout()
        hdr.setSpacing(4)

        self._model_label = QtWidgets.QLabel(u"未选择模型")
        self._model_label.setStyleSheet(
            "font-weight: bold; font-size: 12px; color: {0};".format(_FG_MAIN)
        )
        # Elide long names
        self._model_label.setMaximumWidth(160)
        self._model_label.setWordWrap(False)
        hdr.addWidget(self._model_label)

        self._counter_label = QtWidgets.QLabel("")
        self._counter_label.setStyleSheet(
            "color: {0}; font-size: 11px;".format(_FG_DIM)
        )
        hdr.addWidget(self._counter_label)

        hdr.addStretch()

        self._prev_btn = self._nav_button(u"◀")
        self._next_btn = self._nav_button(u"▶")
        self._prev_btn.setEnabled(False)
        self._next_btn.setEnabled(False)
        self._prev_btn.clicked.connect(self._go_prev)
        self._next_btn.clicked.connect(self._go_next)
        hdr.addWidget(self._prev_btn)
        hdr.addWidget(self._next_btn)

        root.addLayout(hdr)

        # ---- Progress bar ----
        self._progress_bar = QtWidgets.QProgressBar()
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._progress_bar.setFixedHeight(5)
        self._progress_bar.setTextVisible(False)
        self._progress_bar.setVisible(False)
        self._progress_bar.setStyleSheet(
            "QProgressBar {{ background: {bg}; border: none; border-radius: 2px; }}"
            "QProgressBar::chunk {{ background: {a}; border-radius: 2px; }}".format(
                bg=_BG_PANEL, a=_ACCENT
            )
        )
        root.addWidget(self._progress_bar)

        # ---- Action bar ----
        act = QtWidgets.QHBoxLayout()
        act.setSpacing(6)

        self._status_label = _StatusLabel()
        self._status_label.set_dim(u"请在 Maya 中选择含子模型的顶层节点")
        act.addWidget(self._status_label, 1)

        self._generate_btn = QtWidgets.QPushButton(u"生成")
        self._generate_btn.setEnabled(False)
        self._generate_btn.setFixedHeight(26)
        self._generate_btn.setFixedWidth(56)
        self._generate_btn.setStyleSheet(
            "QPushButton {{"
            "  background:{g}; color:white; border-radius:4px; font-weight:bold;"
            "}}"
            "QPushButton:hover {{ background:{gh}; }}"
            "QPushButton:disabled {{ background:#3a3a3a; color:#555; }}".format(
                g=_BTN_GREEN, gh=_BTN_GREEN_HOVER
            )
        )
        self._generate_btn.clicked.connect(self._on_generate)
        act.addWidget(self._generate_btn)

        root.addLayout(act)

        # ---- Ratio slider ----
        ratio_row = QtWidgets.QHBoxLayout()
        ratio_row.setSpacing(6)

        ratio_lbl = QtWidgets.QLabel(u"简化比例:")
        ratio_lbl.setStyleSheet("color: {0}; font-size: 11px;".format(_FG_DIM))
        ratio_row.addWidget(ratio_lbl)

        self._ratio_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self._ratio_slider.setRange(1, 100)
        self._ratio_slider.setValue(10)
        self._ratio_slider.setToolTip(u"设定简化百分比 (1–100%)，调整后自动重新生成当前模型")
        self._ratio_slider.setStyleSheet(
            "QSlider::groove:horizontal {{ height: 4px; background: {bg};"
            " border-radius: 2px; }}"
            "QSlider::handle:horizontal {{ width: 12px; height: 12px; margin: -4px 0;"
            " background: {a}; border-radius: 6px; }}"
            "QSlider::sub-page:horizontal {{ background: {a};"
            " border-radius: 2px; }}".format(bg=_BG_PANEL, a=_ACCENT)
        )
        self._ratio_slider.valueChanged.connect(self._on_ratio_changed)
        ratio_row.addWidget(self._ratio_slider, 1)

        self._ratio_label = QtWidgets.QLabel(u"10%")
        self._ratio_label.setStyleSheet(
            "color: {0}; font-size: 11px; min-width: 30px;".format(_FG_MAIN)
        )
        self._ratio_label.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        ratio_row.addWidget(self._ratio_label)

        root.addLayout(ratio_row)

        # ---- Separator ----
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet("color: {0};".format(_SEP))
        root.addWidget(sep)

        # ---- Plugin panel area (LodView) ----
        # Lazy import to avoid circular deps at module load time
        from ui.lod_view import LodView
        self._lod_view = LodView(self)
        self._lod_view.panel_clicked.connect(self._on_panel_clicked)
        self._lod_view.panel_confirmed.connect(self._on_panel_confirmed)
        root.addWidget(self._lod_view, 1)

        # ---- Footer ----
        footer = QtWidgets.QLabel("GeoPicker  v1.0-RC")
        footer.setAlignment(QtCore.Qt.AlignRight)
        footer.setStyleSheet("color: #444; font-size: 10px;")
        root.addWidget(footer)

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
            self._status_label.set_dim(u"请在 Maya 中选择含子模型的顶层节点")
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
            self._replace_mgr = ReplaceManager()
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

        # Guard against "Internal C++ object already deleted" when the dock
        # is in the process of being closed but a deferred scriptJob fires.
        try:
            self._batch_list = batch_list

            # _current_idx tracks position in _batch_list for fallback display.
            # When _gen_batch is active, _gen_batch_pos is the authoritative
            # processing position — don't let the watcher touch it.
            if not self._gen_batch:
                old_nodes = set(b["long_name"] for b in (self._batch_list or []))
                new_nodes = set(b["long_name"] for b in batch_list)
                if old_nodes != new_nodes:
                    self._current_idx = 0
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
            # gone by the time _restore_user_sel() is called.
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

        saved_sel = cmds.ls(selection=True, long=True) or []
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
            self._progress_bar.setValue(0)
            self._progress_bar.setVisible(True)
            self._status_label.set_info(u"重新生成… (0/{0})".format(n_plugins))
        except RuntimeError:
            pass

        from core.lod_manager import LodManager

        _done = [0]

        def on_task(task):
            _done[0] += 1
            pct = int(100.0 * _done[0] / n_plugins) if n_plugins else 100
            try:
                self._progress_bar.setValue(pct)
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

            try:
                self._progress_bar.setValue(100)
            except RuntimeError:
                pass

            try:
                existing = [n for n in saved_sel if cmds.objExists(n)]
                if existing:
                    cmds.select(existing, replace=True)
                else:
                    cmds.select(clear=True)
            except Exception:
                pass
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
        # When a processing queue is active, use _gen_batch / _gen_batch_pos
        # as the authoritative source so the header is never confused by the
        # watcher rebuilding _batch_list in a different order.
        if self._gen_batch:
            n   = len(self._gen_batch)
            pos = self._gen_batch_pos
            if pos >= n:
                self._model_label.setText(u"全部完成")
                self._counter_label.setText(u"({0}/{0})".format(n))
                self._prev_btn.setEnabled(pos > 0)
                self._next_btn.setEnabled(False)
                return
            item = self._gen_batch[pos]
            name = item["short_name"]
            if len(name) > 22:
                name = name[:20] + u"…"
            self._model_label.setText(name)
            self._counter_label.setText(u"({0}/{1})".format(pos + 1, n))
            self._prev_btn.setEnabled(pos > 0)
            self._next_btn.setEnabled(pos < n - 1)
            return

        # No active queue — fall back to watcher's batch_list
        n = len(self._batch_list)
        if n == 0:
            self._model_label.setText(u"未选择模型")
            self._counter_label.setText("")
            self._prev_btn.setEnabled(False)
            self._next_btn.setEnabled(False)
        else:
            item = self._batch_list[self._current_idx]
            name = item["short_name"]
            if len(name) > 22:
                name = name[:20] + u"…"
            self._model_label.setText(name)
            self._counter_label.setText(
                u"({0}/{1})".format(self._current_idx + 1, n)
            )
            self._prev_btn.setEnabled(self._current_idx > 0)
            self._next_btn.setEnabled(self._current_idx < n - 1)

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
            self._restore_user_sel()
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
            self._restore_user_sel()
            self._suppress_watcher = False

    def _restore_user_sel(self):
        """Re-select the user's original nodes.

        Priority order:
          1. _gen_sel  — the selection active when Generate was clicked
                         (usually the top-level group, always valid after replacements)
          2. _user_sel — last recorded genuine user selection
          3. Fallback  — first still-existing node in gen_batch or batch_list

        Internal operations (FBX import, reference load/remove, mesh replace)
        change Maya's selection as side effects.  By queuing this restore as a
        low-priority deferred call we ensure the watcher ends up with the
        correct state once all deferred events have fired.
        """
        try:
            # Priority 1: generation-time selection (top-level group)
            if self._gen_sel:
                existing = [n for n in self._gen_sel if cmds.objExists(n)]
                if existing:
                    cmds.select(existing, replace=True)
                    return

            # Priority 2: last recorded user selection
            existing = [n for n in self._user_sel if cmds.objExists(n)]
            if existing:
                cmds.select(existing, replace=True)
                return

            # Priority 3: first still-existing node in gen_batch (select its parent)
            for item in (self._gen_batch or self._batch_list):
                ln = item.get("long_name")
                if ln and cmds.objExists(ln):
                    parents = cmds.listRelatives(ln, parent=True, fullPath=True)
                    target = parents[0] if parents else ln
                    cmds.select(target, replace=True)
                    return
        except Exception:
            pass

    def _clear_preview_and_selection(self):
        """Clear the Maya preview reference and deselect all panels."""
        _prev = self._suppress_watcher
        self._suppress_watcher = True
        try:
            if self._preview_mgr is not None:
                try:
                    self._preview_mgr.clear()
                except Exception:
                    pass
            self._lod_view.set_panel_selected(None)
        finally:
            self._suppress_watcher = _prev  # restore, not unconditionally False

    def _show_current_results(self):
        """Refresh plugin panels to show results for the current queue item.

        Uses _gen_batch[_gen_batch_pos] as the current item and matches the
        lod_manager.batch entry by source_node name.
        """
        if not self._lod_manager or not self._gen_batch:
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
        # after filtering so _restore_user_sel() always targets a real asset.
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
        # Use system temp dir to avoid Chinese path issues with FBX exporter
        work_dir = os.path.join(tempfile.gettempdir(), "GeoPicker_work")
        if not os.path.isdir(work_dir):
            os.makedirs(work_dir)

        self._lod_manager = LodManager(
            work_dir,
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

        # Reset UI
        self._lod_view.reset_all()
        self._generate_btn.setEnabled(False)
        self._progress_bar.setValue(0)
        self._progress_bar.setVisible(True)
        self._status_label.set_info(
            u"正在生成… (0/{0})".format(self._lod_manager.total_count)
        )
        self._refresh_header()

        # Snapshot the group selection for _restore_user_sel priority target.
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
            # Restore selection and restart watcher regardless.
            try:
                existing = [n for n in self._gen_saved_sel if cmds.objExists(n)]
                if existing:
                    cmds.select(existing, replace=True)
                else:
                    cmds.select(clear=True)
            except Exception:
                pass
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
            self._progress_bar.setValue(int(100.0 * done / total) if total else 0)
            self._status_label.set_info(
                u"正在生成… ({0}/{1})".format(done, total)
            )
        except RuntimeError:
            return

        # Update panels immediately when the completed task belongs to the
        # currently displayed queue item.  Tasks for non-current items are
        # stored in lod_manager.batch and loaded by _show_current_results()
        # when the user navigates to that item.
        if self._gen_batch and self._gen_batch_pos < len(self._gen_batch):
            current_node = self._gen_batch[self._gen_batch_pos]["long_name"]
            if task.source_node == current_node:
                self._lod_view.on_task_done(task)

    def _on_all_done(self):
        total  = self._lod_manager.total_count if self._lod_manager else 0
        failed = sum(
            1 for t in (self._lod_manager.all_tasks if self._lod_manager else [])
            if t.status == "failed"
        )
        try:
            self._progress_bar.setValue(100)
            if failed:
                self._status_label.set_warn(
                    u"完成，{0} 个任务失败".format(failed)
                )
            else:
                self._status_label.set_ok(
                    u"全部完成，共 {0} 个结果".format(total)
                )
            self._generate_btn.setEnabled(bool(self._batch_list and self._plugins))
            self._refresh_header()
        except RuntimeError:
            pass

    # ------------------------------------------------------------------
    # Panel events
    # ------------------------------------------------------------------

    def _on_panel_clicked(self, plugin_id):
        """Single click: load FBX preview into Maya main viewport (cyan, non-selectable)."""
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

        self._suppress_watcher = True
        try:
            self._preview_mgr.preview(fbx_path, source_node)
            # 成功：在 Maya 中选中预览引用根节点，让艺术家可以检查它
            ref_root = self._preview_mgr._ref_root
            if ref_root and cmds.objExists(ref_root):
                try:
                    cmds.select(ref_root, replace=True)
                except Exception:
                    pass
            # 释放 suppress — 即将触发的 SelectionChanged 事件会被
            # SelectionWatcher._build_batch 内的 non_internal 过滤器拦截，
            # 返回现有 batch 不变（空 msg），不会清空批次列表
            self._suppress_watcher = False
        except Exception as e:
            cmds.warning(u"[GeoPicker] 预览错误: {0}".format(e))
            self._status_label.set_warn(u"预览失败: {0}".format(e))
            # 预览失败：恢复用户选择并释放 suppress
            self._restore_user_sel()
            self._suppress_watcher = False

    def _on_panel_confirmed(self, plugin_id):
        """Double click: replace original mesh with chosen LOD, advance queue."""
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

        self._suppress_watcher = True
        try:
            # Clear preview reference first
            if self._preview_mgr is not None:
                try:
                    self._preview_mgr.clear()
                except Exception:
                    pass

            self._status_label.set_info(u"替换中: {0}…".format(source_node.split("|")[-1]))
            try:
                new_node = self._replace_mgr.replace(fbx_path, source_node)
            except Exception as e:
                cmds.warning(u"[GeoPicker] 替换错误: {0}".format(e))
                self._status_label.set_warn(u"替换失败: {0}".format(e))
                return

            if not new_node:
                self._status_label.set_warn(u"替换失败，请检查 Script Editor")
                return

            self._status_label.set_ok(
                u"已替换为 {0}".format(new_node.split("|")[-1])
            )

            # Update batch references to point to the new node name.
            # This prevents the selection-watcher from treating the renamed node
            # as a "new" mesh and resetting _current_idx back to 0 when
            # _restore_user_sel() re-selects the parent group.
            # Update the processing queue entry so subsequent regen and
            # FBX lookups target the correct (renamed) node.
            if self._gen_batch and self._gen_batch_pos < len(self._gen_batch):
                self._gen_batch[self._gen_batch_pos]["long_name"]  = new_node
                self._gen_batch[self._gen_batch_pos]["short_name"] = new_node.split("|")[-1]
            if self._lod_manager:
                # Match by old source_node name so lod_manager.batch stays in
                # sync regardless of its current ordering.
                for entry in self._lod_manager.batch:
                    if entry.get("source_node") == source_node:
                        entry["source_node"] = new_node
                        break

            # Advance to next item.
            # _advance_queue releases _suppress_watcher and restores selection
            # in its own finally block.
            self._advance_queue()

        finally:
            # Release suppress only when _advance_queue did NOT schedule a
            # deferred restore.  If _suppress_by_deferred is True, the deferred
            # callback will release suppress after FBX import callbacks settle.
            if self._suppress_watcher and not self._suppress_by_deferred:
                self._suppress_watcher = False
                self._restore_user_sel()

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
        """
        if self._lod_manager is None or not self._gen_batch:
            return None
        if self._gen_batch_pos >= len(self._gen_batch):
            return None
        target = self._gen_batch[self._gen_batch_pos]["long_name"]
        entry = None
        for e in self._lod_manager.batch:
            if e.get("source_node") == target:
                entry = e
                break
        if entry is None:
            return None
        task = entry["tasks"].get(plugin_id)
        if task is None or task.status != "done":
            return None
        return task.fbx_path

    def _source_node_for_current(self):
        """Return the long_name of the current queue item's source node."""
        if self._gen_batch and self._gen_batch_pos < len(self._gen_batch):
            return self._gen_batch[self._gen_batch_pos].get("long_name")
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
        """Low-priority deferred callback: restore user selection then release suppress.

        Scheduled via cmds.evalDeferred(lowestPriority=True) so it runs AFTER all
        FBX-import deferred callbacks that Maya queues as side effects of
        cmds.file(i=True).  Those callbacks may change the Maya selection; by
        running last we ensure the watcher sees the correct selection (TestGroup)
        rather than an import side-effect node (e.g. the newly created _new mesh).
        """
        self._suppress_by_deferred = False
        try:
            self._restore_user_sel()
        finally:
            self._suppress_watcher = False

    def _advance_queue(self):
        """Move to the next queue item, or signal completion when finished.

        Uses _gen_batch / _gen_batch_pos as the authoritative queue so the
        advance is immune to _batch_list being reordered by the watcher.
        """
        next_pos = self._gen_batch_pos + 1
        if next_pos < len(self._gen_batch):
            self._suppress_watcher = True
            try:
                self._lod_view.set_panel_selected(None)
                self._gen_batch_pos = next_pos
                self._refresh_header()
                self._show_current_results()
            finally:
                # Schedule deferred restore so it fires AFTER Maya's FBX-import
                # deferred callbacks (which often re-select the imported node).
                self._suppress_by_deferred = True
                cmds.evalDeferred(self._deferred_restore_and_release,
                                  lowestPriority=True)
            self._status_label.set_info(
                u"请选择 {0} 的简化版本".format(
                    self._gen_batch[next_pos]["short_name"]
                )
            )
        else:
            # All items processed.
            self._suppress_by_deferred = True
            cmds.evalDeferred(self._deferred_restore_and_release,
                              lowestPriority=True)
            self._status_label.set_ok(u"所有模型已处理完毕")

    @staticmethod
    def _nav_button(text):
        btn = QtWidgets.QPushButton(text)
        btn.setFixedSize(26, 22)
        btn.setStyleSheet(
            "QPushButton {{ background: {bg}; color: {fg}; border: 1px solid {sep};"
            " border-radius: 3px; font-size: 12px; }}"
            "QPushButton:hover {{ background: #444; }}"
            "QPushButton:disabled {{ color: #444; border-color: #333; }}".format(
                bg=_BG_PANEL, fg=_FG_MAIN, sep=_SEP
            )
        )
        return btn
