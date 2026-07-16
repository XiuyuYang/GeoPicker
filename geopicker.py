# -*- coding: utf-8 -*-
"""
GeoPicker - Maya 2020 LOD Selection Tool
=========================================
Entry point (Maya Script Editor, Python tab):

    execfile(r"d:\\Work\\GeoPicker\\geopicker.py")

Or:

    import sys
    sys.path.insert(0, r"d:\\Work\\GeoPicker")
    import geopicker
    geopicker.reload_and_launch()
"""
from __future__ import print_function

import sys
import os


def _resolve_tool_root():
    """Works with execfile() in Script Editor (no reliable __file__) and import."""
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


TOOL_ROOT = _resolve_tool_root()
if isinstance(TOOL_ROOT, bytes):
    TOOL_ROOT = TOOL_ROOT.decode(sys.getfilesystemencoding() or "mbcs")
BUILD_ID = "2026-05-21-compact-en"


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
    from ui import GeoPickerDock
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
    reload_and_launch so Python 2.7 picks up new ui/core code).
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
    from ui import GeoPickerDock

    try:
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
                from ui import GeoPickerDock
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
        from ui import GeoPickerDock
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



# ======================================================================
# core/path_utils.py
# ======================================================================

"""Shared path / name helpers for plugins and managers."""
import os
import sys


def as_text_path(path):
    """Decode filesystem path to unicode/str for Maya Py2/Py3."""
    if path is None:
        return path
    try:
        text_type = unicode  # noqa: F821  Py2
    except NameError:
        text_type = str
    if isinstance(path, text_type):
        return path
    enc = sys.getfilesystemencoding() or "utf-8"
    try:
        return path.decode(enc, "replace")
    except Exception:
        return text_type(path)


def safe_node_filename(node_name):
    """Outliner short name -> filesystem-safe stem."""
    short = (node_name or "").split("|")[-1]
    try:
        text_type = unicode  # noqa: F821
    except NameError:
        text_type = str
    if not isinstance(short, text_type):
        short = as_text_path(short)
    return u"".join(
        c if (c.isalnum() or c in u"_-") else u"_" for c in short
    )


def restore_maya_selection(saved_sel):
    """Restore a previously captured selection list; clear if empty."""
    import maya.cmds as cmds

    try:
        existing = [n for n in (saved_sel or []) if cmds.objExists(n)]
        if existing:
            cmds.select(existing, replace=True, noExpand=True)
        else:
            cmds.select(clear=True)
    except Exception:
        pass


def ensure_dir(path):
    path = as_text_path(path)
    if path and not os.path.isdir(path):
        os.makedirs(path)
    return path


# ======================================================================
# core/export_utils.py
# ======================================================================

"""Shared mesh export helpers for plugin FBX output."""

# Single preview DAG root used in exported FBX and in-scene reference.
PREVIEW_ROOT_NAME = "_GeoPicker_Preview"
_PREVIEW_TRANSFORM = PREVIEW_ROOT_NAME


def freeze_source_for_external_tool(source_node):
    """
    Duplicate source_node, bake world transform into vertices (freeze),
    return temp root for export to Houdini / other tools.
    Caller must delete the returned node when done.
    """
    import maya.cmds as cmds

    if not source_node or not cmds.objExists(source_node):
        return None
    dupes = cmds.duplicate(source_node, returnRootsOnly=True)
    if not dupes:
        return None
    return freeze_root_at_source_world(dupes[0], source_node)


def freeze_root_at_source_world(root, source_node):
    """
    Bake source_node world pose into mesh vertices; leave root at origin.
    Preview/replace should NOT apply xform again after this.
    """
    import maya.cmds as cmds

    if not root or not cmds.objExists(root):
        return root
    if not source_node or not cmds.objExists(source_node):
        return root

    try:
        if cmds.listRelatives(root, parent=True, fullPath=True):
            root = cmds.parent(root, world=True)[0]
        t = cmds.xform(source_node, query=True, worldSpace=True, translation=True)
        r = cmds.xform(source_node, query=True, worldSpace=True, rotation=True)
        s = cmds.xform(source_node, query=True, worldSpace=True, scale=True)
        cmds.xform(root, worldSpace=True, translation=t)
        cmds.xform(root, worldSpace=True, rotation=r)
        cmds.xform(root, worldSpace=True, scale=s)
        cmds.makeIdentity(
            root,
            apply=True,
            translate=True,
            rotate=True,
            scale=True,
            jointOrient=True,
        )
    except Exception as e:
        cmds.warning(
            "[GeoPicker] freeze_root_at_source_world failed: {0}".format(e)
        )
    return root


def flatten_preview_export_root(root, name=None):
    """
    Collapse duplicate hierarchy so FBX has one transform root (PREVIEW_ROOT_NAME)
    with mesh shapes parented directly underneath — no extra pCube1/group levels.
    """
    import maya.cmds as cmds

    if name is None:
        name = PREVIEW_ROOT_NAME
    if not root or not cmds.objExists(root):
        return root
    root = cmds.ls(root, long=True)[0]
    try:
        if cmds.listRelatives(root, parent=True, fullPath=True):
            root = cmds.parent(root, world=True)[0]
    except Exception:
        pass

    # Bake child local TRS into vertices before collapsing shapes onto root.
    for child in (
        cmds.listRelatives(root, allDescendents=True, type="transform", fullPath=True)
        or []
    ):
        if not cmds.objExists(child):
            continue
        try:
            cmds.makeIdentity(
                child,
                apply=True,
                translate=True,
                rotate=True,
                scale=True,
                jointOrient=True,
            )
        except Exception:
            pass

    # Avoid rename collision with an in-scene preview root.
    if cmds.objExists(name) or cmds.objExists("|" + name):
        try:
            existing = cmds.ls("|" + name, long=True) or cmds.ls(name, long=True) or []
            for ex in existing:
                if ex == root or not cmds.objExists(ex):
                    continue
                # Only delete non-referenced export leftovers, never live refs.
                try:
                    if cmds.referenceQuery(ex, isNodeReferenced=True):
                        continue
                except Exception:
                    pass
                try:
                    cmds.delete(ex)
                except Exception:
                    pass
        except Exception:
            pass
    try:
        root = cmds.rename(root, name)
    except Exception as e:
        cmds.warning(
            "[GeoPicker] flatten: rename to {0} failed: {1}".format(name, e)
        )

    mesh_shapes = (
        cmds.listRelatives(
            root, allDescendents=True, type="mesh", fullPath=True
        )
        or []
    )
    if not mesh_shapes:
        return root

    for shape in mesh_shapes:
        if not cmds.objExists(shape):
            continue
        try:
            # Keep world position (do NOT use relative=True).
            cmds.parent(shape, root, shape=True, absolute=True)
        except Exception:
            try:
                cmds.parent(shape, root, shape=True)
            except Exception:
                pass

    for child in (
        cmds.listRelatives(root, children=True, type="transform", fullPath=True)
        or []
    ):
        if not cmds.objExists(child):
            continue
        if cmds.listRelatives(child, shapes=True, type="mesh", fullPath=True):
            continue
        try:
            cmds.delete(child)
        except Exception:
            pass
    return root


# ======================================================================
# core/cache_manager.py
# ======================================================================

"""
GeoPicker - Cache Manager
=========================
Persists LOD generation results (FBX paths) across Maya sessions.
Stores a JSON index alongside the FBX files in the shared work directory.

Format:
    cache_index.json  ->  {node_long_name: {plugin_id: fbx_path, ...}, ...}
"""

import json
import os


class CacheManager(object):
    """Maps source-node long names to plugin FBX paths, backed by disk."""

    INDEX_FILE = "cache_index.json"

    def __init__(self, work_dir):
        self._work_dir = work_dir
        self._cache = {}   # {node_long_name: {plugin_id: fbx_path}}
        self._load()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get(self, node_long_name, plugin_id):
        """Return cached fbx_path if the file exists on disk, else None."""
        entry = self._cache.get(node_long_name)
        if not entry:
            return None
        path = entry.get(plugin_id)
        if path and os.path.isfile(path):
            return path
        return None

    def resolve_fbx(self, node_long_name, plugin_id):
        """
        Find a cached FBX for *node_long_name*, also matching renamed *_new*
        nodes and short-name aliases (Outliner name without full path).
        """
        if not node_long_name:
            return None
        path = self.get(node_long_name, plugin_id)
        if path:
            return path
        short = node_long_name.split("|")[-1]
        if short.endswith("_new"):
            path = self._get_by_short_name(short[:-4], plugin_id)
            if path:
                return path
        return self._get_by_short_name(short, plugin_id)

    def _get_by_short_name(self, short_name, plugin_id):
        """Match cache entries by exact Outliner short name only.

        Ambiguous short names (multiple long paths) return None — never guess.
        """
        if not short_name:
            return None
        hits = []
        for key, plugins in self._cache.items():
            if key.split("|")[-1] != short_name:
                continue
            path = plugins.get(plugin_id)
            if path and os.path.isfile(path):
                hits.append(path)
        if len(hits) == 1:
            return hits[0]
        return None

    def set(self, node_long_name, plugin_id, fbx_path):
        """Add or overwrite a single plugin result for a node."""
        if node_long_name not in self._cache:
            self._cache[node_long_name] = {}
        self._cache[node_long_name][plugin_id] = fbx_path

    def save(self):
        """Write the full cache index to disk."""
        if not os.path.isdir(self._work_dir):
            try:
                os.makedirs(self._work_dir)
            except Exception:
                return
        idx_path = os.path.join(self._work_dir, self.INDEX_FILE)
        try:
            with open(idx_path, "w") as fh:
                json.dump(self._cache, fh, indent=2)
        except Exception:
            pass

    def clear(self):
        """Delete every cached FBX file and the index. Leaves non-FBX files."""
        for entry in self._cache.values():
            for fbx_path in entry.values():
                try:
                    if os.path.isfile(fbx_path):
                        os.remove(fbx_path)
                except Exception:
                    pass
        self._cache = {}
        idx_path = os.path.join(self._work_dir, self.INDEX_FILE)
        try:
            if os.path.isfile(idx_path):
                os.remove(idx_path)
        except Exception:
            pass

    def node_count(self):
        return len(self._cache)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _load(self):
        """Load cache_index.json and discard entries whose FBX files are gone."""
        idx_path = os.path.join(self._work_dir, self.INDEX_FILE)
        if not os.path.isfile(idx_path):
            return
        try:
            with open(idx_path, "r") as fh:
                data = json.load(fh)
            valid = {}
            for node, plugins in data.items():
                valid_plugins = {
                    pid: p for pid, p in plugins.items()
                    if os.path.isfile(p)
                }
                if valid_plugins:
                    valid[node] = valid_plugins
            self._cache = valid
        except Exception:
            self._cache = {}


# ======================================================================
# core/lod_manager.py
# ======================================================================

"""
GeoPicker - LOD Manager
========================
Builds generation tasks (source_node × plugin) and runs them in parallel.

Maya / MEL plugins use mayapy subprocesses.
External plugins (Houdini) use prepare_job → subprocess → finalize_job.
"""

import json
import os
import subprocess
import sys
import time


# Task status constants
QUEUED  = "queued"
RUNNING = "running"
DONE    = "done"
FAILED  = "failed"

DEFAULT_MAX_WORKERS = 4
_NO_WINDOW = 0x08000000


def find_mayapy():
    """Locate mayapy next to the running Maya binary."""
    candidates = []
    try:
        bindir = os.path.dirname(sys.executable)
        if os.name == "nt":
            candidates.append(os.path.join(bindir, "mayapy.exe"))
        candidates.append(os.path.join(bindir, "mayapy"))
    except Exception:
        pass
    loc = os.environ.get("MAYA_LOCATION") or ""
    if loc:
        if os.name == "nt":
            candidates.append(os.path.join(loc, "bin", "mayapy.exe"))
        candidates.append(os.path.join(loc, "bin", "mayapy"))
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


def export_source_fbx(source_node, fbx_path):
    """
    Duplicate + freeze source mesh and export as FBX for mayapy workers.
    Returns True on success.
    """
    import maya.cmds as cmds

    fbx_path = as_text_path(fbx_path)
    ensure_dir(os.path.dirname(fbx_path))
    if not cmds.pluginInfo("fbxmaya", query=True, loaded=True):
        cmds.loadPlugin("fbxmaya")
    try:
        import maya.mel as mel
        mel.eval("FBXExportShowUI -v false;")
    except Exception:
        pass

    saved_sel = cmds.ls(selection=True, long=True) or []
    temp = None
    try:
        temp = freeze_source_for_external_tool(source_node)
        if not temp:
            return False
        temp = flatten_preview_export_root(temp)
        cmds.select(temp, replace=True)
        cmds.file(
            fbx_path,
            force=True,
            type="FBX export",
            exportSelected=True,
            preserveReferences=False,
        )
        return os.path.isfile(fbx_path)
    except Exception as e:
        cmds.warning("[GeoPicker] export_source_fbx failed: {0}".format(e))
        return False
    finally:
        if temp and cmds.objExists(temp):
            try:
                cmds.delete(temp)
            except Exception:
                pass
        restore_maya_selection(saved_sel)


def _plugin_runner(meta):
    """Return runner type: mayapy (default) or external."""
    runner = (meta or {}).get("runner") or "mayapy"
    runner = str(runner).lower()
    if runner not in ("mayapy", "external"):
        runner = "mayapy"
    return runner


def _max_workers():
    raw = os.environ.get("GEOPICKER_MAX_WORKERS", "")
    try:
        n = int(raw) if raw else DEFAULT_MAX_WORKERS
    except Exception:
        n = DEFAULT_MAX_WORKERS
    if n < 1:
        n = 1
    if n > 16:
        n = 16
    return n


class GenerationTask(object):
    """Represents one simplification job: one mesh × one plugin."""

    def __init__(self, plugin_id, plugin_name, source_node, work_dir, options=None,
                 runner="mayapy", module=None, plugin_path=None):
        self.plugin_id   = plugin_id
        self.plugin_name = plugin_name
        self.source_node = source_node
        self.work_dir    = work_dir
        self.options     = options or {}
        self.runner      = runner
        self.module      = module
        self.plugin_path = plugin_path
        self.status      = QUEUED
        self.fbx_path    = None
        self.error       = None
        # runtime (filled by LodManager)
        self._proc       = None
        self._result_path = None
        self._job        = None
        self._phase      = None  # preparing | running | finalizing


class LodManager(object):
    """
    Orchestrates parallel generation.

    Usage (non-blocking UI):
        mgr = LodManager(work_dir, task_done_cb=..., all_done_cb=...)
        mgr.build(batch_list, plugins, options=...)
        mgr.start()
        while not mgr.poll():
            cmds.evalDeferred(...)  # or sleep

    Usage (blocking):
        mgr.build(...); mgr.run()
    """

    def __init__(self, work_dir, task_done_cb=None, all_done_cb=None):
        self._work_dir     = work_dir
        self._task_done_cb = task_done_cb
        self._all_done_cb  = all_done_cb
        self._queue        = []   # GenerationTask list (compat: was [(task,fn),...])
        self._batch        = []
        self._pending      = []
        self._active       = []
        self._started      = False
        self._finished     = False
        self._src_fbx      = {}   # source_node -> fbx path
        self._max_workers  = _max_workers()
        self._mayapy       = None
        self._worker_py    = os.path.join(TOOL_ROOT, "plugins", "_mayapy_worker.py")

    def build(self, batch_list, plugins, options=None):
        self._queue = []
        self._batch = []
        self._pending = []
        self._active = []
        self._started = False
        self._finished = False
        self._src_fbx = {}

        for item in batch_list:
            entry = {
                "source_node": item["long_name"],
                "short_name":  item["short_name"],
                "tasks":       {},
            }
            stem = safe_node_filename(item["long_name"])
            for p in plugins:
                meta = p["meta"]
                pid = meta["id"]
                # Per-task options copy. _output_stem keeps mayapy outputs unique
                # even when the imported FBX root is renamed _GeoPicker_Preview.
                task_opts = dict(options or {})
                task_opts["_output_stem"] = stem
                task = GenerationTask(
                    plugin_id   = pid,
                    plugin_name = meta["name"],
                    source_node = item["long_name"],
                    work_dir    = self._work_dir,
                    options     = task_opts,
                    runner      = _plugin_runner(meta),
                    module      = p["module"],
                    plugin_path = getattr(p["module"], "__file__", None),
                )
                entry["tasks"][pid] = task
                self._queue.append(task)
            self._batch.append(entry)

        return self

    # ------------------------------------------------------------------
    # Public run API
    # ------------------------------------------------------------------

    def start(self):
        """Prepare inputs and launch first wave of workers (main thread)."""
        if self._started:
            return
        self._started = True
        self._finished = False
        self._pending = list(self._queue)
        self._active = []

        # Export shared source FBX for mayapy tasks
        for task in self._queue:
            if task.runner != "mayapy":
                continue
            src = task.source_node
            if src in self._src_fbx:
                continue
            safe = safe_node_filename(src)
            fbx = os.path.join(self._work_dir, u"{0}__src.fbx".format(safe))
            if not export_source_fbx(src, fbx):
                # Mark all mayapy tasks for this source as failed
                for t in self._queue:
                    if t.source_node == src and t.runner == "mayapy":
                        t.status = FAILED
                        t.error = u"Failed to export source FBX"
                        self._fire_done(t)
                self._pending = [
                    t for t in self._pending
                    if not (t.source_node == src and t.runner == "mayapy")
                ]
                continue
            self._src_fbx[src] = fbx

        # Prepare external jobs (Maya cmds on main thread)
        still = []
        for task in self._pending:
            if task.status in (DONE, FAILED):
                continue
            if task.runner == "external":
                try:
                    prep = getattr(task.module, "prepare_job", None)
                    if not callable(prep):
                        raise RuntimeError("external plugin missing prepare_job()")
                    task._job = prep(task.source_node, task.work_dir, task.options)
                    if not task._job:
                        raise RuntimeError("prepare_job returned nothing")
                except Exception as e:
                    task.status = FAILED
                    task.error = repr(e)
                    self._fire_done(task)
                    continue
            still.append(task)
        self._pending = still

        self._launch_available()

    def poll(self):
        """
        Collect finished workers, finalize external jobs, launch more.
        Returns True when the whole batch is finished.
        """
        if self._finished:
            return True
        if not self._started:
            self.start()

        still_active = []
        for task in self._active:
            proc = task._proc
            if proc is not None and proc.poll() is None:
                still_active.append(task)
                continue
            # process finished (or was None)
            self._collect_task(task)
        self._active = still_active

        self._launch_available()

        if not self._pending and not self._active:
            self._finished = True
            if self._all_done_cb:
                try:
                    self._all_done_cb()
                except Exception:
                    pass
            return True
        return False

    def run(self):
        """Blocking parallel run (slider regen / scripts)."""
        self.start()
        while not self.poll():
            time.sleep(0.05)
            try:
                from PySide2 import QtWidgets
                QtWidgets.QApplication.processEvents()
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _launch_available(self):
        while self._pending and len(self._active) < self._max_workers:
            task = self._pending.pop(0)
            if task.status in (DONE, FAILED):
                continue
            try:
                if task.runner == "mayapy":
                    self._start_mayapy(task)
                else:
                    self._start_external(task)
                self._active.append(task)
            except Exception as e:
                task.status = FAILED
                task.error = repr(e)
                self._fire_done(task)

    def _start_mayapy(self, task):
        if self._mayapy is None:
            self._mayapy = find_mayapy()
        if not self._mayapy:
            raise RuntimeError("mayapy not found (check Maya bin/)")
        if not os.path.isfile(self._worker_py):
            raise RuntimeError("missing worker: {0}".format(self._worker_py))
        src_fbx = self._src_fbx.get(task.source_node)
        if not src_fbx or not os.path.isfile(src_fbx):
            raise RuntimeError("source FBX missing for {0}".format(task.source_node))

        plugin_path = task.plugin_path
        if not plugin_path or not os.path.isfile(plugin_path):
            raise RuntimeError("plugin path missing for {0}".format(task.plugin_id))

        jobs_dir = ensure_dir(os.path.join(self._work_dir, "_jobs"))
        safe = safe_node_filename(task.source_node)
        stem = "{0}_{1}".format(task.plugin_id, safe)
        options_path = os.path.join(jobs_dir, stem + "_opts.json")
        result_path = os.path.join(jobs_dir, stem + "_result.json")
        for p in (options_path, result_path):
            try:
                if os.path.isfile(p):
                    os.remove(p)
            except Exception:
                pass

        with open(options_path, "w") as f:
            f.write(json.dumps(task.options or {}))

        task.status = RUNNING
        task._result_path = result_path
        task._phase = "running"
        creationflags = _NO_WINDOW if os.name == "nt" else 0
        task._proc = subprocess.Popen(
            [
                self._mayapy,
                self._worker_py,
                TOOL_ROOT,
                plugin_path,
                src_fbx,
                task.work_dir,
                options_path,
                result_path,
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=creationflags,
        )
        self._notify(task)

    def _start_external(self, task):
        job = task._job or {}
        cmd = job.get("cmd")
        if not cmd:
            raise RuntimeError("external job missing cmd")
        env = job.get("env")
        task.status = RUNNING
        task._phase = "running"
        creationflags = _NO_WINDOW if os.name == "nt" else 0
        kwargs = {
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "creationflags": creationflags,
        }
        if env is not None:
            kwargs["env"] = env
        task._proc = subprocess.Popen(cmd, **kwargs)
        self._notify(task)

    def _collect_task(self, task):
        proc = task._proc
        out = err = ""
        code = -1
        if proc is not None:
            try:
                out_b, err_b = proc.communicate()
                code = proc.returncode
                out = out_b.decode("utf-8", "replace") if out_b else ""
                err = err_b.decode("utf-8", "replace") if err_b else ""
            except Exception as e:
                task.status = FAILED
                task.error = "communicate: {0}".format(repr(e))
                self._fire_done(task)
                return

        if task.runner == "mayapy":
            payload = None
            if task._result_path and os.path.isfile(task._result_path):
                try:
                    with open(task._result_path, "r") as f:
                        payload = json.loads(f.read())
                except Exception:
                    payload = None
            if payload and payload.get("ok") and payload.get("fbx_path"):
                fbx = as_text_path(payload["fbx_path"])
                if os.path.isfile(fbx):
                    task.fbx_path = fbx
                    task.status = DONE
                else:
                    task.status = FAILED
                    task.error = u"FBX missing: {0}".format(fbx)
            else:
                task.status = FAILED
                msg = (payload or {}).get("error") if payload else None
                task.error = msg or ("mayapy exit %s\n%s\n%s" % (code, out[:400], err[:400]))
            self._fire_done(task)
            return

        # external: require success then finalize on main thread
        if code != 0:
            task.status = FAILED
            task.error = "external exit %s\n%s\n%s" % (code, out[:400], err[:400])
            self._fire_done(task)
            return
        ok_token = (task._job or {}).get("ok_token")
        if ok_token and ok_token not in out:
            task.status = FAILED
            task.error = "external missing ok_token\n%s\n%s" % (out[:400], err[:400])
            self._fire_done(task)
            return
        try:
            fin = getattr(task.module, "finalize_job", None)
            if not callable(fin):
                raise RuntimeError("external plugin missing finalize_job()")
            fbx = fin(task._job)
            fbx = as_text_path(fbx)
            if not fbx or not os.path.isfile(fbx):
                raise RuntimeError("finalize_job did not return FBX")
            task.fbx_path = fbx
            task.status = DONE
        except Exception as e:
            task.status = FAILED
            task.error = repr(e)
        self._fire_done(task)

    def _notify(self, task):
        if self._task_done_cb:
            try:
                self._task_done_cb(task)
            except Exception:
                pass

    def _fire_done(self, task):
        self._notify(task)

    # ------------------------------------------------------------------
    # Accessors (compat)
    # ------------------------------------------------------------------

    @property
    def batch(self):
        return self._batch

    @property
    def all_tasks(self):
        return list(self._queue)

    @property
    def total_count(self):
        return len(self._queue)

    @property
    def done_count(self):
        return sum(1 for t in self._queue if t.status in (DONE, FAILED))


# ======================================================================
# core/selection_watcher.py
# ======================================================================

"""
GeoPicker - Selection Watcher
==============================
Monitors Maya's selection via scriptJob.
Builds an ordered batch list of mesh transform nodes.

Batch ordering follows the Maya Outliner (top-to-bottom DAG order) by using
a depth-first recursive traversal through listRelatives(children=True) rather
than listRelatives(allDescendents=True), which does not guarantee DAG order.
"""

class SelectionWatcher(object):
    """
    Listens for Maya selection changes and calls on_change_cb
    with (batch_list, status_msg) each time selection updates.

    batch_list = [{"long_name": str, "short_name": str}, ...]
    """

    def __init__(self, on_change_cb):
        self._cb = on_change_cb
        self._job_id = None
        self._batch_list = []

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(self):
        """Register the Maya scriptJob."""
        import maya.cmds as cmds
        if self._job_id is not None:
            return
        self._job_id = cmds.scriptJob(
            event=["SelectionChanged", self._on_selection_changed],
            protected=False,
        )

    def stop(self):
        """Unregister the Maya scriptJob."""
        import maya.cmds as cmds
        if self._job_id is not None:
            try:
                if cmds.scriptJob(exists=self._job_id):
                    cmds.scriptJob(kill=self._job_id, force=True)
            except Exception:
                pass
            self._job_id = None

    def refresh(self):
        """Force a re-evaluation of the current selection."""
        self._on_selection_changed()

    @property
    def batch_list(self):
        return list(self._batch_list)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _on_selection_changed(self):
        """Handle selection change event."""
        self._batch_list, msg = self._build_batch()
        self._cb(self._batch_list, msg)

    def _build_batch(self):
        """
        Collect all mesh transforms from the current Maya selection,
        preserving the Outliner top-to-bottom (DAG) order.

        Rules:
          - If a selected node IS a mesh transform → include it directly.
          - If a selected node is a group → recursively collect descendant
            mesh transforms in DAG (child) order matching the Outliner.
        Returns (list_of_dicts, status_msg).
        """
        import maya.cmds as cmds
        sel = cmds.ls(selection=True, long=True) or []

        if not sel:
            return [], u"Select a mesh in Maya"

        # If EVERY selected node is a GeoPicker-internal node (preview ref,
        # originals group, etc.) treat this as an "internal" selection and
        # preserve the existing batch list unchanged.  This avoids clearing
        # the batch when the preview reference is programmatically selected.
        non_internal = [
            n for n in sel
            if "_GeoPickerPreview" not in n and "_GeoPicker_" not in n
        ]
        if not non_internal and self._batch_list:
            return list(self._batch_list), u""  # empty msg = don't update status

        seen = set()
        mesh_nodes = []

        for node in sel:
            # Skip GeoPicker internal nodes at the top-selection level too.
            if "_GeoPickerPreview" in node or "_GeoPicker_" in node:
                continue
            if node.split("|")[-1] == "_GeoPicker_Preview":
                continue
            self._collect_meshes_dag_order(node, seen, mesh_nodes)

        if not mesh_nodes:
            return [], u"Selection has no processable mesh"

        batch = [
            {
                "long_name":  n,
                "short_name": n.split("|")[-1],
            }
            for n in mesh_nodes
        ]

        if len(batch) == 1:
            msg = u"1 model selected"
        else:
            msg = u"{0} models selected".format(len(batch))

        return batch, msg

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _collect_meshes_dag_order(self, node, seen, result):
        """
        Recursively collect mesh-transform nodes under `node` in Outliner
        (DAG child) order: depth-first, following listRelatives(children=True)
        which returns children in the order they appear in the DAG.

        - If `node` itself is a mesh transform → add it and stop.
        - Otherwise recurse into its direct children in order.
        - GeoPicker internal nodes are always skipped.
        """
        import maya.cmds as cmds

        if "_GeoPickerPreview" in node or "_GeoPicker_" in node:
            return
        if node.split("|")[-1] == "_GeoPicker_Preview":
            return

        # Is this node a mesh shape? Promote to its transform.
        try:
            if cmds.nodeType(node) == "mesh":
                parents = cmds.listRelatives(node, parent=True, fullPath=True) or []
                if parents:
                    self._collect_meshes_dag_order(parents[0], seen, result)
                return
        except Exception:
            pass

        # Is this node a visible mesh transform?
        shapes = cmds.listRelatives(
            node, shapes=True, type="mesh", fullPath=True
        ) or []
        shapes = [
            s for s in shapes
            if not cmds.getAttr("{0}.intermediateObject".format(s))
        ]
        if shapes:
            if node not in seen:
                seen.add(node)
                result.append(node)
            return

        # Not a mesh — recurse into children in DAG order
        children = cmds.listRelatives(
            node, children=True, type="transform", fullPath=True
        ) or []
        for child in children:
            self._collect_meshes_dag_order(child, seen, result)


# ======================================================================
# core/plugin_loader.py
# ======================================================================

"""
GeoPicker - Plugin Loader
==========================
Scans the plugins/ directory, dynamically loads each module,
validates the interface, and returns a list of usable plugin descriptors.

Plugin requirements:
  - PLUGIN_META dict with at least "id" and "name" keys
  - optional PLUGIN_META["runner"]: "mayapy" (default) or "external"
  - mayapy: generate_simplified(source_node, work_dir, options=None) -> FBX path
  - external: prepare_job(...) + finalize_job(job); optional generate_simplified fallback
  - is_available() optional; assumed True if missing
"""

import os
import sys
import imp
import traceback

import maya.cmds as cmds


def _to_bytes_path(path):
    """
    imp.load_source() in Python 2 requires a byte-string path.
    Encode unicode paths using the filesystem encoding.
    """
    if isinstance(path, bytes):
        return path
    return path.encode(sys.getfilesystemencoding() or "mbcs")

REQUIRED_META_KEYS = ["id", "name"]
REQUIRED_FUNCTIONS = ["generate_simplified"]


def load_plugins(plugin_dir):
    """
    Scan plugin_dir and load all valid plugins.

    Returns a list of dicts:
        {
            "meta":   PLUGIN_META dict from the module,
            "module": the loaded Python module object
        }
    """
    plugins = []

    if not os.path.isdir(plugin_dir):
        cmds.warning("[GeoPicker] Plugin directory not found: {0}".format(plugin_dir))
        return plugins

    py_files = sorted([
        f for f in os.listdir(plugin_dir)
        if f.endswith(".py") and not f.startswith("_")
    ])

    if not py_files:
        cmds.warning("[GeoPicker] No plugin files found in: {0}".format(plugin_dir))
        return plugins

    for filename in py_files:
        module_name = "geopicker_plugin_{0}".format(filename[:-3])
        filepath = os.path.join(plugin_dir, filename)

        # ---- Load module ----
        try:
            module = imp.load_source(module_name, _to_bytes_path(filepath))
        except Exception:
            cmds.warning(
                "[GeoPicker] Failed to import plugin '{0}':\n{1}".format(
                    filename, traceback.format_exc()
                )
            )
            continue

        # ---- Validate PLUGIN_META ----
        if not hasattr(module, "PLUGIN_META"):
            cmds.warning(
                "[GeoPicker] Plugin '{0}' is missing PLUGIN_META — skipped.".format(filename)
            )
            continue

        meta = module.PLUGIN_META
        if not isinstance(meta, dict):
            cmds.warning(
                "[GeoPicker] Plugin '{0}' PLUGIN_META is not a dict — skipped.".format(filename)
            )
            continue

        missing_keys = [k for k in REQUIRED_META_KEYS if k not in meta]
        if missing_keys:
            cmds.warning(
                "[GeoPicker] Plugin '{0}' PLUGIN_META missing keys {1} — skipped.".format(
                    filename, missing_keys
                )
            )
            continue

        # ---- Validate required functions ----
        runner = str((meta or {}).get("runner") or "mayapy").lower()
        if runner == "external":
            need = ["prepare_job", "finalize_job"]
        else:
            need = list(REQUIRED_FUNCTIONS)
        missing_fns = [
            fn for fn in need
            if not hasattr(module, fn) or not callable(getattr(module, fn))
        ]
        if missing_fns:
            cmds.warning(
                "[GeoPicker] Plugin '{0}' missing functions {1} — skipped.".format(
                    filename, missing_fns
                )
            )
            continue

        # ---- Check availability ----
        if hasattr(module, "is_available"):
            try:
                available = module.is_available()
            except Exception:
                cmds.warning(
                    "[GeoPicker] Plugin '{0}' is_available() raised an exception — skipped.".format(
                        filename
                    )
                )
                continue
        else:
            available = True

        if not available:
            print("[GeoPicker] Plugin '{0}' reports not available — skipped.".format(
                meta["name"]
            ))
            continue

        existing_ids = [p["meta"]["id"] for p in plugins]
        if meta["id"] in existing_ids:
            print("[GeoPicker] Plugin '{0}' has duplicate id '{1}' — skipped.".format(
                meta["name"], meta["id"]
            ))
            continue

        plugins.append({"meta": meta, "module": module})
        print("[GeoPicker] Loaded plugin: {0} v{1}".format(
            meta["name"], meta.get("version", "?")
        ))

    print("[GeoPicker] Total plugins loaded: {0}".format(len(plugins)))
    return plugins


# ======================================================================
# core/preview_manager.py
# ======================================================================

"""
GeoPicker - Preview Manager
============================
One persistent preview slot: exactly one DAG transform |_GeoPicker_Preview
(file reference GeoPickerPreviewRef). FBX export is flattened so the root
has mesh shapes directly underneath (no pCube1/group nesting).

- Plugin switch: unloadReference + loadReference on GeoPickerPreviewRef (same DAG name).
- FBX already contains world offset from export; preview never parents or xforms the node.
- Navigate away / queue end: hide (unload), do not delete the slot.
- Dock close: full cleanup only.
"""

import os


_PREVIEW_NAMESPACE = ":"
_PREVIEW_REF_NAME = "GeoPickerPreviewRef"


def _cmds():
    import maya.cmds
    return maya.cmds


class PreviewManager(object):

    def __init__(self):
        self._ref_node   = None
        self._ref_root   = None
        self._prev_path  = None
        self._prev_source = None
        self._hidden_src = None
        self._hidden_vis_was  = None
        self._hidden_lock_was = None

    def preview(self, fbx_path, source_node):
        """Load/swap preview FBX and select |_GeoPicker_Preview for wireframe."""
        if not os.path.isfile(fbx_path):
            _cmds().warning(
                "[GeoPicker] Preview: FBX not found: {0}".format(fbx_path)
            )
            return

        ref_node = self._resolve_ref_node()
        self._restore_source_visibility()

        if ref_node:
            self._ensure_reference_loaded(ref_node)
            if self._needs_reference_reload(fbx_path, source_node):
                self._swap_reference(fbx_path, source_node, ref_node)
            else:
                self._ref_node = ref_node
                self._ref_root = self._resolve_preview_dag_root()
                self._finish_preview_setup(source_node)
        else:
            self._create_reference(fbx_path, source_node)

    def hide(self):
        """Unload preview and restore source visibility; keep the preview slot."""
        saved_sel = _cmds().ls(selection=True, long=True) or []
        try:
            self._hide_internal()
        finally:
            restore_maya_selection(saved_sel)

    def destroy(self, restore_source=False):
        """
        Full remove: unload + remove reference, delete |_GeoPicker_Preview,
        orphan shaders, reset state. Dock close / replace / cleanup.

        restore_source=True: show the mesh that preview hid (close / Cleanup).
        restore_source=False: leave it hidden (replace already moved it aside).
        """
        if restore_source:
            self._restore_source_visibility()
        else:
            self.discard_hidden_source_tracking()
        for ref_node in self._collect_preview_reference_nodes():
            PreviewManager._remove_reference_node(ref_node)
        # Extra purge: named refs that may not appear in collect()
        for ref_name in ("GeoPickerPreviewRef", "GeoPickerPreviewRefRN"):
            if not _cmds().objExists(ref_name):
                continue
            try:
                if _cmds().nodeType(ref_name) != "reference":
                    continue
            except Exception:
                continue
            PreviewManager._remove_reference_node(ref_name)
        self._remove_stale_preview_transforms(None)
        for node in (_cmds().ls(_PREVIEW_TRANSFORM + "*", long=True) or []):
            if not node or not _cmds().objExists(node):
                continue
            try:
                if _cmds().nodeType(node) != "transform":
                    continue
            except Exception:
                continue
            try:
                if _cmds().referenceQuery(node, isNodeReferenced=True):
                    continue
            except Exception:
                pass
            leaf = node.split("|")[-1].split(":")[-1]
            if leaf == "GeoPickerReplaceMesh":
                continue
            try:
                _cmds().delete(node)
            except Exception:
                pass
        for node in _cmds().ls("|_GeoPicker_Preview", long=True) or []:
            try:
                _cmds().delete(node)
            except Exception:
                pass
        PreviewManager._cleanup_orphan_preview_shaders()
        self._reset_state()

    # Alias for any remaining callers of the old clear() name.
    clear = destroy

    def cleanup_scene(self):
        """Launch / reset: drop duplicate refs only, keep one slot if possible."""
        refs = self._collect_preview_reference_nodes()
        if len(refs) > 1:
            keep = refs[0]
            self._remove_duplicate_preview_references(keep=keep)

    def take_preview_mesh_for_replace(self, fbx_path):
        """
        Duplicate the live preview mesh for permanent replace.
        Unloads the file reference so the preview slot can load the next FBX.
        Returns long name of duplicated root, or None.
        """
        ref_node = self._resolve_ref_node()
        if not ref_node:
            return None
        if not PreviewManager._reference_points_to(ref_node, fbx_path):
            return None

        self._ensure_reference_loaded(ref_node)
        ref_root = self._resolve_preview_dag_root()
        if not ref_root or not _cmds().objExists(ref_root):
            return None

        try:
            dup = _cmds().duplicate(
                ref_root, returnRootsOnly=True, renameChildren=True
            )
        except Exception as e:
            _cmds().warning(
                "[GeoPicker] Replace: duplicate preview failed: {0}".format(e)
            )
            return None
        if not dup:
            return None

        new_root = dup[0]
        leaf = new_root.split("|")[-1].split(":")[-1]
        if PreviewManager._is_preview_transform_name(leaf):
            renamed = None
            for candidate in (
                "GeoPickerReplaceMesh",
                "GeoPickerReplaceMesh_tmp",
                "GeoPickerReplaceMesh_{0}".format(int(os.getpid()) % 100000),
            ):
                try:
                    renamed = _cmds().rename(new_root, candidate)
                    break
                except Exception:
                    continue
            if not renamed:
                try:
                    _cmds().delete(new_root)
                except Exception:
                    pass
                _cmds().warning(
                    "[GeoPicker] Replace: could not rename duplicated preview"
                )
                return None
            new_root = renamed
        # Source was hidden for preview; keep it hidden for replace finalize.
        # Tracking is cleared so destroy() does not restore visibility early.
        self.discard_hidden_source_tracking()
        self.destroy()
        return new_root

    def discard_hidden_source_tracking(self):
        """Clear preview hide state without changing scene visibility."""
        self._hidden_src      = None
        self._hidden_vis_was  = None
        self._hidden_lock_was = None

    # ------------------------------------------------------------------
    # Preview load / swap
    # ------------------------------------------------------------------

    @staticmethod
    def _norm_fbx_path(path):
        if not path:
            return ""
        return os.path.normcase(os.path.normpath(path))

    def _needs_reference_reload(self, fbx_path, source_node):
        """True when the preview ref must load a different mesh or FBX file."""
        if not self._prev_path and not self._prev_source:
            return True
        if self._prev_source != source_node:
            return True
        return self._norm_fbx_path(self._prev_path) != self._norm_fbx_path(
            fbx_path
        )

    def _create_reference(self, fbx_path, source_node):
        """Create the single preview reference (first use only)."""
        existing = self._collect_preview_reference_nodes()
        if len(existing) == 1:
            self._swap_reference(fbx_path, source_node, existing[0])
            return
        if len(existing) > 1:
            keep = existing[0]
            self._remove_duplicate_preview_references(keep=keep)
            self._swap_reference(fbx_path, source_node, keep)
            return

        kwargs = dict(
            reference=True,
            namespace=_PREVIEW_NAMESPACE,
            groupReference=False,
            mergeNamespacesOnClash=False,
            returnNewNodes=True,
            ignoreVersion=True,
        )
        try:
            ref_nodes = _cmds().file(
                fbx_path, referenceNode=_PREVIEW_REF_NAME, **kwargs
            )
        except Exception:
            ref_nodes = _cmds().file(fbx_path, **kwargs)

        ref_node = None
        for n in (ref_nodes or []):
            if _cmds().nodeType(n) == "reference":
                ref_node = n
                break
        if not ref_node:
            ref_node = self._resolve_ref_node()
        if not ref_node:
            _cmds().warning("[GeoPicker] Preview: could not create reference.")
            return

        self._ref_node = ref_node
        self._enforce_canonical_preview_root(ref_node)
        self._remove_stale_preview_transforms(ref_node)
        self._ref_root = self._resolve_preview_dag_root()
        if not self._ref_root:
            _cmds().warning(
                "[GeoPicker] Preview: no _GeoPicker_Preview in FBX."
            )
            return

        self._prev_path = fbx_path
        self._prev_source = source_node
        self._finish_preview_setup(source_node)

    def _swap_reference(self, fbx_path, source_node, ref_node):
        """Unload then load the same reference — reuse |_GeoPicker_Preview slot."""
        self._remove_stale_preview_transforms(ref_node)
        try:
            _cmds().file(unloadReference=ref_node)
        except Exception:
            pass
        self._remove_stale_preview_transforms(ref_node)
        try:
            _cmds().file(
                fbx_path,
                loadReference=ref_node,
                ignoreVersion=True,
                prompt=False,
            )
        except Exception as e:
            _cmds().warning(
                "[GeoPicker] Preview: loadReference failed: {0}".format(e)
            )
            return

        self._ref_node = self._resolve_ref_node() or ref_node
        self._enforce_canonical_preview_root(self._ref_node)
        self._remove_stale_preview_transforms(self._ref_node)
        self._ref_root = self._resolve_preview_dag_root()
        if not self._ref_root:
            _cmds().warning(
                "[GeoPicker] Preview: _GeoPicker_Preview missing after swap."
            )
            return

        self._prev_path = fbx_path
        self._prev_source = source_node
        self._finish_preview_setup(source_node)

    def _finish_preview_setup(self, source_node):
        if not self._ref_root or not _cmds().objExists(self._ref_root):
            return
        self._set_preview_visibility(self._ref_root, True)
        # World pose is baked into FBX at export; never parent/xform the preview node.
        self._apply_cyan_shader(self._ref_root)
        self._clear_preview_override(self._ref_root)
        self._hide_source(source_node)
        self._select_preview_root()

    def _select_preview_root(self):
        """Select preview transform so wireframe is visible in the viewport."""
        root = self._ref_root
        if not root or not _cmds().objExists(root):
            root = self._resolve_preview_dag_root()
            if root:
                self._ref_root = root
        if not root or not _cmds().objExists(root):
            return
        try:
            _cmds().select(root, replace=True, noExpand=True)
        except Exception:
            pass

    def _remove_stale_preview_transforms(self, keep_ref_node=None):
        """Delete orphan _GeoPicker_Preview* transforms outside the active ref."""
        allowed = set()
        if keep_ref_node and _cmds().objExists(keep_ref_node):
            try:
                allowed = set(
                    _cmds().referenceQuery(
                        keep_ref_node, nodes=True, dagPath=True
                    ) or []
                )
            except Exception:
                pass
        for node in (_cmds().ls(_PREVIEW_TRANSFORM + "*", long=True) or []):
            if not node or not _cmds().objExists(node):
                continue
            try:
                if _cmds().nodeType(node) != "transform":
                    continue
            except Exception:
                continue
            if node in allowed:
                continue
            try:
                if keep_ref_node and _cmds().referenceQuery(
                    node, isNodeReferenced=True
                ):
                    refn = _cmds().referenceQuery(node, referenceNode=True)
                    if refn == keep_ref_node:
                        continue
            except Exception:
                pass
            try:
                _cmds().delete(node)
            except Exception:
                pass

    def _enforce_canonical_preview_root(self, ref_node):
        """Keep the preview DAG name exactly _GeoPicker_Preview (not ...1)."""
        if not ref_node:
            return
        try:
            nodes = _cmds().referenceQuery(
                ref_node, nodes=True, dagPath=True
            ) or []
        except Exception:
            return
        targets = []
        for n in nodes:
            if not n or not _cmds().objExists(n):
                continue
            try:
                if _cmds().nodeType(n) != "transform":
                    continue
            except Exception:
                continue
            leaf = n.split("|")[-1].split(":")[-1]
            if PreviewManager._is_preview_transform_name(leaf):
                targets.append(n)
        if not targets:
            return
        primary = sorted(targets, key=lambda p: p.count("|"))[0]
        leaf = primary.split("|")[-1].split(":")[-1]
        if leaf == _PREVIEW_TRANSFORM:
            self._ref_root = primary
            return
        try:
            short_parent = primary.rsplit("|", 1)[0]
            if short_parent and short_parent != primary:
                new_path = _cmds().rename(
                    primary, "{0}|{1}".format(short_parent, _PREVIEW_TRANSFORM)
                )
            else:
                new_path = _cmds().rename(primary, _PREVIEW_TRANSFORM)
            self._ref_root = new_path
        except Exception:
            try:
                self._ref_root = _cmds().rename(primary, _PREVIEW_TRANSFORM)
            except Exception:
                self._ref_root = primary
        for extra in targets:
            if extra != self._ref_root and _cmds().objExists(extra):
                try:
                    _cmds().delete(extra)
                except Exception:
                    pass

    def _hide_internal(self):
        self._restore_source_visibility()
        ref_node = self._resolve_ref_node()
        if ref_node and _cmds().objExists(ref_node):
            root = self._resolve_preview_dag_root()
            if root:
                self._set_preview_visibility(root, False)
            try:
                _cmds().file(unloadReference=ref_node)
            except Exception:
                pass
        self._ref_root = None
        self._ref_node = None
        self._prev_path = None
        self._prev_source = None

    @staticmethod
    def _ensure_reference_loaded(ref_node):
        if not ref_node or not _cmds().objExists(ref_node):
            return
        try:
            loaded = _cmds().referenceQuery(ref_node, isLoaded=True)
            if not loaded:
                _cmds().file(loadReference=ref_node)
        except Exception:
            try:
                _cmds().file(loadReference=ref_node)
            except Exception:
                pass

    @staticmethod
    def _set_preview_visibility(root, visible):
        if not root or not _cmds().objExists(root):
            return
        attr = "{0}.visibility".format(root)
        try:
            _cmds().setAttr(attr, bool(visible))
        except Exception:
            pass
        for child in (
            _cmds().listRelatives(root, allDescendents=True, fullPath=True) or []
        ):
            try:
                _cmds().setAttr("{0}.visibility".format(child), bool(visible))
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Reference discovery
    # ------------------------------------------------------------------

    def _collect_preview_reference_nodes(self):
        found = []
        for r in (_cmds().ls(type="reference") or []):
            short = r.split("|")[-1]
            if short in ("shared", "_shared"):
                continue
            has_preview = False
            try:
                nodes = _cmds().referenceQuery(
                    r, nodes=True, dagPath=True
                ) or []
                for n in nodes:
                    if not n:
                        continue
                    leaf = n.split("|")[-1].split(":")[-1]
                    if PreviewManager._is_preview_transform_name(leaf):
                        has_preview = True
                        break
            except Exception:
                pass
            if not has_preview and self._is_geopicker_preview_reference(short):
                has_preview = True
            if has_preview:
                found.append(r)
        return found

    def _remove_duplicate_preview_references(self, keep=None):
        for r in self._collect_preview_reference_nodes():
            if keep and r == keep:
                continue
            PreviewManager._remove_reference_node(r)

    @staticmethod
    def _reference_points_to(ref_node, fbx_path):
        if not ref_node or not fbx_path:
            return False
        try:
            loaded = _cmds().referenceQuery(
                ref_node, filename=True, withoutCopyNumber=True
            )
        except Exception:
            try:
                loaded = _cmds().referenceQuery(ref_node, filename=True)
            except Exception:
                return False
        if not loaded:
            return False
        return (
            os.path.normcase(os.path.normpath(loaded))
            == os.path.normcase(os.path.normpath(fbx_path))
        )

    @staticmethod
    def _remove_reference_node(ref_node):
        if not ref_node or not _cmds().objExists(ref_node):
            return
        try:
            _cmds().file(unloadReference=ref_node)
        except Exception:
            pass
        try:
            _cmds().file(ref_node, removeReference=True)
        except Exception:
            pass
        if _cmds().objExists(ref_node):
            try:
                if _cmds().nodeType(ref_node) == "reference":
                    _cmds().lockNode(ref_node, lock=False)
                    _cmds().delete(ref_node)
            except Exception:
                pass

    def _resolve_ref_node(self):
        if self._ref_node and _cmds().objExists(self._ref_node):
            if _cmds().nodeType(self._ref_node) == "reference":
                return self._ref_node

        refs = self._collect_preview_reference_nodes()
        if len(refs) == 1:
            return refs[0]
        if len(refs) > 1:
            keep = refs[0]
            self._remove_duplicate_preview_references(keep=keep)
            return keep

        for name in (_PREVIEW_REF_NAME, _PREVIEW_REF_NAME + "RN"):
            if _cmds().objExists(name) and _cmds().nodeType(name) == "reference":
                return name
        return None

    def _resolve_preview_dag_root(self):
        ref_node = self._resolve_ref_node()
        if not ref_node:
            for node in (_cmds().ls(_PREVIEW_TRANSFORM, long=True) or []):
                if _cmds().nodeType(node) == "transform":
                    return node
            return None

        self._ensure_reference_loaded(ref_node)
        try:
            nodes = _cmds().referenceQuery(
                ref_node, nodes=True, dagPath=True
            ) or []
        except Exception:
            try:
                nodes = _cmds().referenceQuery(ref_node, nodes=True) or []
            except Exception:
                nodes = []

        matches = []
        for n in nodes:
            if not n or not _cmds().objExists(n):
                continue
            try:
                if _cmds().nodeType(n) != "transform":
                    continue
            except Exception:
                continue
            leaf = n.split("|")[-1].split(":")[-1]
            if PreviewManager._is_preview_transform_name(leaf):
                matches.append(n)

        if not matches:
            for node in (_cmds().ls(_PREVIEW_TRANSFORM, long=True) or []):
                if _cmds().nodeType(node) == "transform":
                    return node
            return None

        for n in matches:
            leaf = n.split("|")[-1].split(":")[-1]
            if leaf == _PREVIEW_TRANSFORM:
                return n

        def _depth(path):
            return path.count("|")

        matches.sort(key=_depth)
        return matches[0]

    def _reset_state(self):
        self._ref_node  = None
        self._ref_root  = None
        self._prev_path = None
        self._prev_source = None

    @staticmethod
    def _is_preview_transform_name(leaf):
        """Only the canonical preview root — not pCube1 children under it."""
        if not leaf:
            return False
        if leaf == _PREVIEW_TRANSFORM:
            return True
        # Maya duplicate suffix when name collides in scene (not in FBX).
        if leaf.startswith(_PREVIEW_TRANSFORM) and leaf[len(_PREVIEW_TRANSFORM):].isdigit():
            return True
        return False

    @staticmethod
    def _is_geopicker_preview_reference(short_name):
        if not short_name:
            return False
        if short_name == _PREVIEW_REF_NAME:
            return True
        if "GeoPickerPreview" in short_name or "GeoPickerPrev" in short_name:
            return True
        return False

    @staticmethod
    def _cleanup_orphan_preview_shaders():
        keep = ("_GeoPickerPreviewShader", "_GeoPickerPreviewSG")
        for node in (_cmds().ls("_GeoPickerPreview*", long=True) or []):
            short = node.split("|")[-1]
            if short in keep:
                continue
            if short.startswith("_GeoPickerPreview"):
                try:
                    _cmds().delete(node)
                except Exception:
                    pass

    # ------------------------------------------------------------------
    # Source visibility / xform
    # ------------------------------------------------------------------

    def _hide_source(self, source_node):
        if not source_node or not _cmds().objExists(source_node):
            return
        attr = "{0}.visibility".format(source_node)
        try:
            self._hidden_lock_was = bool(_cmds().getAttr(attr, lock=True))
            self._hidden_vis_was  = bool(_cmds().getAttr(attr))
            if self._hidden_lock_was:
                _cmds().setAttr(attr, lock=False)
            _cmds().setAttr(attr, False)
            if self._hidden_lock_was:
                _cmds().setAttr(attr, lock=True)
            self._hidden_src = source_node
        except Exception as e:
            _cmds().warning(
                "[GeoPicker] Preview: could not hide source {0}: {1}".format(
                    source_node, e
                )
            )

    def _restore_source_visibility(self):
        if not self._hidden_src:
            return
        attr = "{0}.visibility".format(self._hidden_src)
        try:
            if _cmds().objExists(self._hidden_src):
                if self._hidden_lock_was:
                    _cmds().setAttr(attr, lock=False)
                if self._hidden_vis_was is not None:
                    _cmds().setAttr(attr, bool(self._hidden_vis_was))
                if self._hidden_lock_was:
                    _cmds().setAttr(attr, lock=True)
        except Exception:
            pass
        finally:
            self._hidden_src      = None
            self._hidden_vis_was  = None
            self._hidden_lock_was = None

    @staticmethod
    def _apply_cyan_shader(root):
        shader_name = "_GeoPickerPreviewShader"
        sg_name     = "_GeoPickerPreviewSG"

        if not _cmds().objExists(shader_name):
            shader = _cmds().shadingNode(
                "lambert", asShader=True, name=shader_name
            )
            sg = _cmds().sets(
                renderable=True,
                noSurfaceShader=True,
                empty=True,
                name=sg_name,
            )
            _cmds().connectAttr(
                "{0}.outColor".format(shader),
                "{0}.surfaceShader".format(sg),
                force=True,
            )
            _cmds().setAttr(
                "{0}.color".format(shader), 0.30, 0.62, 0.95, type="double3"
            )
        else:
            sg = sg_name

        meshes = _cmds().listRelatives(
            root, allDescendents=True, type="mesh", fullPath=True
        ) or []
        for mesh in meshes:
            try:
                _cmds().sets(mesh, edit=True, forceElement=sg)
            except Exception:
                pass

    @staticmethod
    def _clear_preview_override(root):
        """Preview is normal selectable geometry (no reference/template override)."""
        nodes = [root] + (
            _cmds().listRelatives(root, allDescendents=True, fullPath=True) or []
        )
        for n in nodes:
            if not _cmds().objExists(n):
                continue
            try:
                _cmds().setAttr("{0}.overrideEnabled".format(n), 0)
            except Exception:
                pass


# ======================================================================
# core/replace_manager.py
# ======================================================================

"""
GeoPicker - Replace Manager
============================
Replaces a source mesh with the simplified FBX version:

  1. Wrap everything in a Maya undo chunk so Ctrl+Z reverses it.
  2. Promote the live preview reference when it matches the chosen FBX,
     otherwise import the FBX (not as a reference).
  3. Match position / rotation / scale from the original.
  4. Move the original under a hidden group "_GeoPicker_Originals"
     preserving its full sub-hierarchy and naming.
  5. Rename the new root to  <original_short_name>_new.
  6. Re-parent the new root to wherever the original lived in the DAG.
"""

import os

_ORIGINALS_GROUP = "_GeoPicker_Originals"
_NEW_SUFFIX      = "_new"
_IMPORT_NAMESPACE = "_GeoPickerImport"


def _cmds():
    import maya.cmds
    return maya.cmds


class ReplaceManager(object):

    def __init__(self, preview_mgr=None):
        # Prefer the dock's PreviewManager so hidden-source tracking is shared.
        self._preview_mgr = preview_mgr

    def _pm(self):
        if self._preview_mgr is not None:
            return self._preview_mgr
        return PreviewManager()

    def replace(self, fbx_path, source_node):
        if not os.path.isfile(fbx_path):
            _cmds().warning(
                "[GeoPicker] Replace: FBX not found: {0}".format(fbx_path)
            )
            return None

        if not _cmds().objExists(source_node):
            short = source_node.split("|")[-1]
            alts = _cmds().ls(short, long=True) or []
            if len(alts) == 1:
                source_node = alts[0]
            else:
                _cmds().warning(
                    "[GeoPicker] Replace: source node gone or ambiguous: {0}".format(
                        source_node
                    )
                )
                return None

        saved_sel = _cmds().ls(selection=True, long=True) or []
        short_name = source_node.split("|")[-1]
        # If the source already ends with _new (artist naming), keep that name
        # for the replacement instead of producing foo_new_new.
        if short_name.endswith(_NEW_SUFFIX):
            new_name = short_name
        else:
            new_name = short_name + _NEW_SUFFIX
        orig_parent = self._get_parent(source_node)
        pm = self._pm()

        _cmds().undoInfo(
            openChunk=True, chunkName="GeoPicker_Replace_{0}".format(short_name)
        )
        try:
            new_root = None
            try:
                new_root = pm.take_preview_mesh_for_replace(fbx_path)
            except Exception as e:
                _cmds().warning(
                    "[GeoPicker] Replace: take preview failed: {0}".format(e)
                )
                new_root = None

            if not new_root:
                # Restore source visibility before discarding the preview slot.
                try:
                    pm._restore_source_visibility()
                except Exception:
                    pass
                try:
                    pm.destroy()
                except Exception:
                    pass
                new_root = self._import_fbx_root(fbx_path)

            if not new_root:
                _cmds().warning(
                    "[GeoPicker] Replace: no root found in imported FBX."
                )
                try:
                    pm._restore_source_visibility()
                except Exception:
                    pass
                self._restore_selection_after_replace(saved_sel, source_node, None)
                return None

            final_node = self._finalize_replacement(
                new_root, source_node, new_name, orig_parent
            )
            try:
                pm.destroy()
            except Exception:
                pass
            self._restore_selection_after_replace(
                saved_sel, source_node, final_node
            )
            return final_node

        except Exception as e:
            _cmds().warning("[GeoPicker] Replace error: {0}".format(e))
            try:
                pm._restore_source_visibility()
            except Exception:
                pass
            self._restore_selection_after_replace(saved_sel, source_node, None)
            return None

        finally:
            _cmds().undoInfo(closeChunk=True)

    # ------------------------------------------------------------------
    # Promote preview / import
    # ------------------------------------------------------------------

    @staticmethod
    def _restore_selection_after_replace(saved_sel, source_node, final_node):
        """Restore selection without viewFit (no camera jump)."""
        try:
            src_short = source_node.split("|")[-1]
            replaced_sel = []
            for n in saved_sel:
                if n == source_node or n.endswith("|" + src_short):
                    if final_node and _cmds().objExists(final_node):
                        replaced_sel.append(final_node)
                elif _cmds().objExists(n):
                    replaced_sel.append(n)
            if replaced_sel:
                _cmds().select(replaced_sel, replace=True, noExpand=True)
        except Exception:
            pass

    def _import_fbx_root(self, fbx_path):
        ns = self._unique_namespace(_IMPORT_NAMESPACE)
        before = set(_cmds().ls(long=True))
        _cmds().file(
            fbx_path,
            i=True,
            type="FBX export",
            ignoreVersion=True,
            mergeNamespacesOnClash=False,
            namespace=ns,
            reference=False,
            returnNewNodes=True,
        )
        after = set(_cmds().ls(long=True))
        new_nodes = list(after - before)
        roots = self._find_imported_roots(ns, new_nodes)
        if not roots:
            return None
        return roots[0]

    # ------------------------------------------------------------------
    # Finalize placement
    # ------------------------------------------------------------------

    def _finalize_replacement(self, new_root, source_node, new_name, orig_parent):
        # World pose is baked into FBX; only reparent/rename/shade here.
        orig_grp = self._ensure_originals_group()
        _cmds().setAttr("{0}.visibility".format(source_node), False)
        try:
            _cmds().parent(source_node, orig_grp)
        except Exception as e:
            _cmds().warning(
                "[GeoPicker] Replace: could not parent original: {0}".format(e)
            )

        try:
            new_root = _cmds().rename(new_root, new_name)
        except Exception as e:
            _cmds().warning("[GeoPicker] Replace: rename failed: {0}".format(e))

        self._assign_default_lambert(new_root)
        ReplaceManager._ensure_node_visible(new_root)

        try:
            cur_par_list = (
                _cmds().listRelatives(new_root, parent=True, fullPath=True) or []
            )
            cur_par = cur_par_list[0] if cur_par_list else None
            if orig_parent and _cmds().objExists(orig_parent):
                if cur_par != orig_parent:
                    new_root = _cmds().parent(new_root, orig_parent)[0]
            else:
                if cur_par is not None:
                    new_root = _cmds().parent(new_root, world=True)[0]
            ls_result = _cmds().ls(new_root, long=True)
            if ls_result:
                new_root = ls_result[0]
        except Exception as e:
            _cmds().warning(
                "[GeoPicker] Replace: reparent failed: {0}".format(e)
            )
            ls_result = _cmds().ls(new_root, long=True)
            if ls_result:
                new_root = ls_result[0]

        result = _cmds().ls(new_root, long=True)
        return result[0] if result else new_root

    @staticmethod
    def _ensure_node_visible(node):
        if not node or not _cmds().objExists(node):
            return
        nodes = [node] + (
            _cmds().listRelatives(node, allDescendents=True, fullPath=True) or []
        )
        for n in nodes:
            if not _cmds().objExists(n):
                continue
            attr = "{0}.visibility".format(n)
            try:
                if _cmds().getAttr(attr, lock=True):
                    _cmds().setAttr(attr, lock=False)
                _cmds().setAttr(attr, True)
            except Exception:
                pass

    @staticmethod
    def _assign_default_lambert(root):
        """Use Maya default lambert1 via initialShadingGroup (not preview cyan)."""
        if not root or not _cmds().objExists(root):
            return
        sg = "initialShadingGroup"
        if not _cmds().objExists(sg):
            sg = "lambert1SG"
        meshes = (
            _cmds().listRelatives(root, allDescendents=True, type="mesh", fullPath=True)
            or []
        )
        for mesh in meshes:
            try:
                _cmds().sets(mesh, edit=True, forceElement=sg)
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Root discovery
    # ------------------------------------------------------------------

    @staticmethod
    def _find_imported_roots(namespace, new_nodes):
        prefer = _PREVIEW_TRANSFORM
        roots = []
        for n in new_nodes:
            if not n or not _cmds().objExists(n):
                continue
            if _cmds().nodeType(n) != "transform":
                continue
            leaf = n.split("|")[-1].split(":")[-1]
            if leaf != prefer and not leaf.startswith(prefer):
                continue
            try:
                if _cmds().referenceQuery(n, isNodeReferenced=True):
                    continue
            except Exception:
                pass
            roots.append(n)
        if roots:
            return roots

        if namespace:
            try:
                ns_roots = _cmds().ls(
                    "{0}:*".format(namespace), assemblies=True, long=True
                ) or []
                ns_roots = [
                    n for n in ns_roots
                    if _cmds().nodeType(n) == "transform"
                ]
                if ns_roots:
                    return ns_roots
            except Exception:
                pass
        return []

    # ------------------------------------------------------------------
    # Misc
    # ------------------------------------------------------------------

    @staticmethod
    def _get_parent(node):
        parents = _cmds().listRelatives(node, parent=True, fullPath=True)
        return parents[0] if parents else None

    @staticmethod
    def _ensure_originals_group():
        if not _cmds().objExists(_ORIGINALS_GROUP):
            grp = _cmds().group(empty=True, name=_ORIGINALS_GROUP, world=True)
            _cmds().setAttr("{0}.visibility".format(grp), False)
            _cmds().setAttr("{0}.visibility".format(grp), lock=True)
        return _ORIGINALS_GROUP

    @staticmethod
    def _unique_namespace(base):
        ns = base
        counter = 0
        while _cmds().namespace(exists=ns):
            counter += 1
            ns = "{0}{1}".format(base, counter)
        return ns


# ======================================================================
# Script Editor entry (replaces former launch.py)
# ======================================================================

def reload_and_launch():
    """
    Kill old jobs/UI, purge .pyc, reload modules, open the dock.
    Maya Script Editor:

        execfile(r"d:\\Work\\GeoPicker\\geopicker.py")
    """
    import traceback
    import maya.cmds as cmds

    root = _resolve_tool_root()
    if isinstance(root, bytes):
        root = root.decode(sys.getfilesystemencoding() or "mbcs")
    if root not in sys.path:
        sys.path.insert(0, root)

    # 1. Kill old GeoPicker scriptJobs
    try:
        for job_str in cmds.scriptJob(listJobs=True) or []:
            if "selection_watcher" in job_str or "GeoPicker" in job_str \
                    or "SelectionWatcher" in job_str:
                try:
                    job_id = int(job_str.split(":")[0].strip())
                    if cmds.scriptJob(exists=job_id):
                        cmds.scriptJob(kill=job_id, force=True)
                        print("[GeoPicker] Killed scriptJob: " + str(job_id))
                except Exception:
                    pass
    except Exception:
        pass

    # 2. Close previous UI
    for name in (
        "GeoPicker",
        "GeoPickerWorkspaceControl",
        "GeoPickerWorkspaceControlWorkspaceControl",
    ):
        if cmds.workspaceControl(name, exists=True):
            try:
                cmds.deleteUI(name)
                print("[GeoPicker] Deleted workspaceControl: " + name)
            except Exception:
                pass
    try:
        import __main__
        __main__.geopicker_dock = None
    except Exception:
        pass
    try:
        import geopicker as gp
        gp._dock_instance = None
        gp.close()
        print("[GeoPicker] Closed previous panel instance")
    except Exception:
        pass

    # 3. Delete .pyc so Maya loads fresh source
    for dirpath, _dirnames, filenames in os.walk(root):
        for fname in filenames:
            if fname.endswith(".pyc"):
                try:
                    os.remove(os.path.join(dirpath, fname))
                except Exception:
                    pass

    # 4. Force-reload modules
    for mod in list(sys.modules.keys()):
        if mod in ("geopicker", "ui") or mod.startswith("plugins."):
            del sys.modules[mod]

    # 5. Launch (fresh import — caller should use the returned module)
    try:
        import geopicker
        geopicker._dock_instance = None
        geopicker.launch(force_new=True)
        bid = getattr(geopicker, "BUILD_ID", "unknown")
        print("[GeoPicker] Launch OK build=" + str(bid))
        print("[GeoPicker] Panel recreated (force_new)")
        return geopicker
    except Exception:
        traceback.print_exc()
        raise


if __name__ == "__main__":
    reload_and_launch()
