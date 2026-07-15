# -*- coding: utf-8 -*-
"""
GeoPicker - LOD Manager
========================
Builds and runs the generation task queue (source_node × plugin).
Tasks execute serially in the main thread for Maya stability.
"""

import os

# Task status constants
QUEUED  = "queued"
RUNNING = "running"
DONE    = "done"
FAILED  = "failed"


class GenerationTask(object):
    """Represents one simplification job: one mesh × one plugin."""

    def __init__(self, plugin_id, plugin_name, source_node, work_dir, options=None):
        self.plugin_id   = plugin_id
        self.plugin_name = plugin_name
        self.source_node = source_node   # long Maya node name
        self.work_dir    = work_dir
        self.options     = options or {}
        self.status      = QUEUED
        self.fbx_path    = None          # set on success
        self.error       = None          # set on failure

    def run(self, generate_fn):
        """Execute generate_fn and update status."""
        self.status = RUNNING
        try:
            fbx_path = generate_fn(self.source_node, self.work_dir, self.options)
            if not fbx_path:
                raise RuntimeError(u"插件未返回任何路径")
            # Py2 maya paths are often str (mbcs); Py3 uses str (unicode).
            try:
                text_type = unicode  # noqa: F821  (Py2)
            except NameError:
                text_type = str
            if not isinstance(fbx_path, text_type):
                import sys
                enc = sys.getfilesystemencoding() or "utf-8"
                try:
                    fbx_path = fbx_path.decode(enc, "replace")
                except Exception:
                    fbx_path = text_type(fbx_path)
            elif not isinstance(fbx_path, str):
                fbx_path = unicode(fbx_path)
            if not os.path.isfile(fbx_path):
                raise RuntimeError(
                    u"插件未返回有效 FBX 路径，得到: {0}".format(repr(fbx_path))
                )
            self.fbx_path = fbx_path
            self.status   = DONE
        except Exception as e:
            self.error  = repr(e)
            self.status = FAILED


class LodManager(object):
    """
    Orchestrates the full generation queue.

    Usage:
        mgr = LodManager(work_dir,
                         task_done_cb=my_cb,
                         all_done_cb=my_done)
        mgr.build(batch_list, plugins)
        mgr.run()
    """

    def __init__(self, work_dir, task_done_cb=None, all_done_cb=None):
        self._work_dir      = work_dir
        self._task_done_cb  = task_done_cb   # callable(task)
        self._all_done_cb   = all_done_cb    # callable()
        self._queue         = []             # [(task, generate_fn), ...]
        self._batch         = []             # [{source_node, short_name, tasks}, ...]

    # ------------------------------------------------------------------
    # Build
    # ------------------------------------------------------------------

    def build(self, batch_list, plugins, options=None):
        """
        Populate the task queue.

        batch_list: [{"long_name": str, "short_name": str}, ...]
        plugins:    [{"meta": dict, "module": module}, ...]
        options:    dict passed to each plugin's generate_simplified(), e.g. {"percentage": 10.0}
        """
        self._queue = []
        self._batch = []

        for item in batch_list:
            entry = {
                "source_node": item["long_name"],
                "short_name":  item["short_name"],
                "tasks":       {},
            }
            for p in plugins:
                pid = p["meta"]["id"]
                task = GenerationTask(
                    plugin_id   = pid,
                    plugin_name = p["meta"]["name"],
                    source_node = item["long_name"],
                    work_dir    = self._work_dir,
                    options     = options or {},
                )
                entry["tasks"][pid] = task
                self._queue.append((task, p["module"].generate_simplified))
            self._batch.append(entry)

        return self

    # ------------------------------------------------------------------
    # Run
    # ------------------------------------------------------------------

    def run(self):
        """Execute all tasks serially, firing callbacks after each."""
        for task, fn in self._queue:
            task.run(fn)
            if self._task_done_cb:
                try:
                    self._task_done_cb(task)
                except Exception:
                    pass

        if self._all_done_cb:
            try:
                self._all_done_cb()
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Accessors
    # ------------------------------------------------------------------

    @property
    def batch(self):
        """List of batch entries, each with per-plugin task dict."""
        return self._batch

    @property
    def all_tasks(self):
        return [t for t, _ in self._queue]

    @property
    def total_count(self):
        return len(self._queue)

    @property
    def done_count(self):
        return sum(1 for t in self.all_tasks if t.status in (DONE, FAILED))

    @property
    def progress_pct(self):
        if not self._queue:
            return 0
        return int(100.0 * self.done_count / self.total_count)
